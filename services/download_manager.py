"""Download-Manager für YouTube-Videos mit High-Quality (DASH) Support."""

import glob
import random
import re
import time
import uuid
import threading
from pathlib import Path
from typing import TYPE_CHECKING, Optional, cast

import yt_dlp
import yt_dlp.utils
import static_ffmpeg  # Automatisches Management der FFmpeg-Binaries

from PySide6.QtCore import QObject, Signal

if TYPE_CHECKING:
    # nur in den typeshed-Stubs vorhanden
    from yt_dlp import _Params
    from yt_dlp.extractor.common import _InfoDict

# Hinweis: Diese Klassen müssen in deinem Projektpfad vorhanden sein
from models.video_info import VideoInfo
from utils.file_helper import FileHelper
from utils.url_validator import UrlValidator

# Standard-Browser, aus dem yt-dlp die YouTube-Cookies liest (Umgehung der Bot-Prüfung).
# Voraussetzung: In diesem Browser ist man bei YouTube eingeloggt.
# Firefox ist unter Windows am zuverlässigsten (Chrome/Edge verschlüsseln ihre Cookies).
DEFAULT_COOKIE_BROWSER = "firefox"

# JavaScript-Runtime zum Lösen der YouTube-Challenges (Node.js muss installiert sein).
JS_RUNTIME = "node"

# Schonung des YouTube-Kontos: Viele gleichzeitige Anfragen wirken wie ein Bot.
# Höchstens so viele Downloads (inkl. Metadaten-Abfrage) laufen gleichzeitig ...
MAX_PARALLEL_DOWNLOADS = 2
# ... und zwischen zwei Download-Starts liegt ein zufälliger Abstand (Sekunden).
# Ein einzelner Download startet sofort.
START_PAUSE_SECONDS = (5.0, 10.0)

# Einzelstream vor dem Zusammenfügen, z. B. "Titel.f399.mp4" oder "Titel.f251-drc.webm"
_INTERMEDIATE_STREAM_RE = re.compile(r"\.f[0-9A-Za-z_-]+\.[0-9A-Za-z]+$")


class DownloadManager(QObject):
    """Download-Manager für YouTube-Videos mit automatischer FFmpeg-Einbindung."""

    # Signale für die UI
    progress_updated = Signal(str, float, float)  # task_id, progress (0-100), speed
    status_changed = Signal(str, str)  # task_id, status (z.B. 'initializing', 'downloading')
    download_finished = Signal(str, dict)  # task_id, metadata
    download_error = Signal(str, str)  # task_id, error_message
    info_extracted = Signal(str, object)  # task_id, VideoInfo

    def __init__(
        self,
        output_dir: Optional[Path] = None,
        max_workers: int = MAX_PARALLEL_DOWNLOADS,
        cookie_browser: Optional[str] = DEFAULT_COOKIE_BROWSER,
        cookie_profile: Optional[str] = None,
        start_pause: tuple[float, float] = START_PAUSE_SECONDS,
    ):
        super().__init__()

        # yt-dlp-Name des Browsers für Cookies (z. B. "firefox"); None = keine Cookies.
        # Wird bei jedem neuen Download gelesen, Änderungen gelten also sofort.
        self.cookie_browser = cookie_browser
        # Pfad zum Firefox-Profilordner; None = yt-dlp wählt das zuletzt benutzte Profil.
        # Wird nur für Firefox verwendet.
        self.cookie_profile = cookie_profile

        # Stellt sicher, dass FFmpeg im Pfad der Anwendung verfügbar ist.
        # Beim allerersten Start lädt dieses Paket die Binaries automatisch herunter.
        static_ffmpeg.add_paths()

        self.output_dir = output_dir or Path.home() / "Downloads"
        self.max_workers = max_workers
        self.start_pause = start_pause
        # Freie Download-Plätze und frühester Zeitpunkt für den nächsten Start
        self._slots = threading.BoundedSemaphore(max_workers)
        self._start_lock = threading.Lock()
        self._next_start = 0.0  # time.monotonic()
        self.active_downloads: dict[str, threading.Thread] = {}
        self.download_opts: dict[str, yt_dlp.YoutubeDL] = {}
        # Abbruch-Signal je Task; wird vom Worker-Thread im Fortschritts-Hook geprüft
        self._cancel_events: dict[str, threading.Event] = {}

        # Flag, um zu prüfen, ob FFmpeg bereits im System-Pfad registriert wurde
        self._ffmpeg_ready = False

    def add_download(self, url: str, quality: str = "best") -> str | None:
        """Fügt einen neuen Download hinzu und startet den Worker-Thread."""
        if not UrlValidator.is_valid_youtube_url(url):
            return None

        task_id = str(uuid.uuid4())
        normalized_url = UrlValidator.normalize_url(url)

        thread = threading.Thread(
            target=self._download_worker,
            args=(task_id, normalized_url, quality),
            daemon=True,
        )
        self.active_downloads[task_id] = thread
        self._cancel_events[task_id] = threading.Event()
        thread.start()

        return task_id

    def cancel_download(self, task_id: str) -> bool:
        """
        Fordert den Abbruch eines Downloads an.

        yt-dlp lässt sich nicht sofort stoppen: Der Worker bricht beim nächsten
        Fortschritts-Update ab bzw. startet den Download nach der
        Metadaten-Abfrage gar nicht erst.

        Returns:
            True, wenn der Task noch läuft und der Abbruch angefordert wurde.
        """
        event = self._cancel_events.get(task_id)
        if event is None:
            return False
        event.set()
        return True

    def _is_cancelled(self, task_id: str) -> bool:
        """Prüft, ob für den Task ein Abbruch angefordert wurde."""
        event = self._cancel_events.get(task_id)
        return event is not None and event.is_set()

    def _wait_for_slot(self, task_id: str) -> bool:
        """
        Wartet auf einen freien Download-Platz und den Mindestabstand zum letzten Start.

        Returns:
            True, wenn der Download starten darf (Platz ist dann belegt);
            False, wenn er währenddessen abgebrochen wurde (Platz ist frei).
        """
        cancel_event = self._cancel_events[task_id]

        # Freien Platz abwarten, dabei regelmäßig auf Abbruch prüfen
        while not self._slots.acquire(timeout=0.5):
            if cancel_event.is_set():
                return False

        # Startzeit reservieren: frühestens jetzt, sonst nach dem vorherigen Start + Pause
        with self._start_lock:
            now = time.monotonic()
            start_at = max(now, self._next_start)
            self._next_start = start_at + random.uniform(*self.start_pause)

        # Pause abwarten; event.wait kehrt bei Abbruch sofort zurück
        if cancel_event.wait(start_at - now) or cancel_event.is_set():
            self._slots.release()
            return False
        return True

    def _download_worker(self, task_id: str, url: str, quality: str) -> None:
        """Thread-Einstieg: wartet auf einen Platz, lädt herunter und räumt immer auf."""
        try:
            if not self._wait_for_slot(task_id):
                self.status_changed.emit(task_id, "cancelled")
                return
            try:
                self._run_download(task_id, url, quality)
            finally:
                self._slots.release()
        finally:
            self.active_downloads.pop(task_id, None)
            self.download_opts.pop(task_id, None)
            self._cancel_events.pop(task_id, None)

    def _run_download(self, task_id: str, url: str, quality: str) -> None:
        """Kern-Logik für den Download im Hintergrund."""

        # 1. FFmpeg Initialisierung (nur beim allerersten Aufruf nötig)
        if not self._ffmpeg_ready:
            self.status_changed.emit(task_id, "Preparing FFmpeg (Initial setup)...")
            static_ffmpeg.add_paths()  # Lädt Binaries falls nötig
            self._ffmpeg_ready = True

        # Gewähltes Firefox-Profil muss existieren. Kein stilles Ausweichen auf das
        # zuletzt benutzte Profil – das könnte das Hauptkonto statt des Zweitkontos sein.
        profile = self._firefox_profile()
        if profile and not Path(profile).is_dir():
            self.download_error.emit(
                task_id,
                f"Firefox-Profil nicht gefunden: {profile}\n"
                "Bitte unter Extras → Einstellungen ein anderes Profil wählen.",
            )
            return

        # Von yt-dlp angelegte Dateien (für das Aufräumen bei Abbruch)
        touched_files: set[str] = set()

        # 2. yt-dlp Optionen (Konfiguriert für DASH-Merging)
        ydl_opts: _Params = {
            **self._base_opts(),
            "format": self._get_format_selector(quality),
            "outtmpl": str(self.output_dir / "%(title)s.%(ext)s"),
            "merge_output_format": "mp4",  # Kombiniert Video/Audio zu MP4
            "progress_hooks": [self._make_progress_hook(task_id, touched_files)],
        }

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            self.download_opts[task_id] = ydl

            # 3. Metadaten abfragen – die einzige Anfrage an YouTube für dieses Video.
            #    Dieselben Daten werden anschließend für den Download verwendet.
            try:
                info = ydl.extract_info(url, download=False)
            except Exception as e:
                self.download_error.emit(task_id, f"Metadaten-Fehler: {e}")
                return
            if not info:
                self.download_error.emit(task_id, "Metadaten-Fehler: keine Daten erhalten")
                return

            video_info = self._to_video_info(info, url)
            self.info_extracted.emit(task_id, video_info)

            # Abbruch während der Metadaten-Abfrage: Download gar nicht erst starten
            if self._is_cancelled(task_id):
                self.status_changed.emit(task_id, "cancelled")
                return

            self.status_changed.emit(task_id, "downloading")

            try:
                # 4. Herunterladen ohne erneute Abfrage. Wie yt-dlp bei --load-info-json:
                #    Ergebnisse der ersten Format-Auswahl entfernen, dann erneut verarbeiten.
                clean_info = cast("_InfoDict", ydl.sanitize_info(info, remove_private_keys=True))
                info = ydl.process_ie_result(clean_info, download=True)

                if info:
                    # Finale Daten für das VideoInfo-Objekt
                    video_info.filename = ydl.prepare_filename(info)
                    video_info.filepath = str(self.output_dir / video_info.filename)
                    video_info.file_size = info.get("filesize", 0) or info.get("filesize_approx", 0)
                    video_info.status = "completed"
                    video_info.progress = 100.0

                    self.download_finished.emit(task_id, video_info.to_dict())
                    self.status_changed.emit(task_id, "completed")
                else:
                    self.download_error.emit(task_id, "Download fehlgeschlagen")

            except yt_dlp.utils.DownloadCancelled:
                self._remove_partial_files(touched_files)
                self.status_changed.emit(task_id, "cancelled")
            except Exception as e:
                self.download_error.emit(task_id, f"Fehler: {str(e)}")

    def _base_opts(self) -> "_Params":
        """Gemeinsame yt-dlp-Optionen für Metadaten-Abfrage und Download."""
        opts: _Params = {
            "quiet": True,
            "no_warnings": True,
            "js_runtimes": {JS_RUNTIME: {}},
        }
        if self.cookie_browser:
            profile = self._firefox_profile()
            opts["cookiesfrombrowser"] = (
                (self.cookie_browser, profile) if profile else (self.cookie_browser,)
            )
        return opts

    def _firefox_profile(self) -> Optional[str]:
        """Gewähltes Firefox-Profil (Ordnerpfad), nur wenn Firefox der Cookie-Browser ist."""
        if self.cookie_browser == "firefox" and self.cookie_profile:
            return self.cookie_profile
        return None

    def _get_format_selector(self, quality: str) -> str:
        """Erzwingt das Herunterladen von separaten Video- und Audiostreams."""
        # 'bestvideo+bestaudio' erlaubt Auflösungen > 720p
        quality_map = {
            "best": "bestvideo+bestaudio/best",
            "1440p": "bestvideo[height<=1440]+bestaudio/best[height<=1440]/best",
            "1080p": "bestvideo[height<=1080]+bestaudio/best[height<=1080]/best",
            "720p": "bestvideo[height<=720]+bestaudio/best[height<=720]/best",
            "480p": "bestvideo[height<=480]+bestaudio/best[height<=480]/best",
            "360p": "bestvideo[height<=360]+bestaudio/best[height<=360]/best",
            "audio": "bestaudio/best",
        }
        return quality_map.get(quality, "bestvideo+bestaudio/best")

    @staticmethod
    def _to_video_info(info: "_InfoDict", url: str) -> VideoInfo:
        """Erstellt ein VideoInfo-Objekt aus den von yt-dlp gelieferten Metadaten."""
        return VideoInfo(
            video_id=info.get("id", ""),
            title=info.get("title", "Unbekannt"),
            uploader=info.get("uploader", "Unbekannt"),
            upload_date=info.get("upload_date"),
            duration=info.get("duration", 0),
            thumbnail_url=info.get("thumbnail", ""),
            filename=f"{FileHelper.sanitize_filename(info.get('title', 'video'))}.mp4",
            quality="best",
            url=url,
            status="pending",
        )

    @staticmethod
    def _remove_partial_files(touched_files: set[str]) -> None:
        """
        Löscht die Zwischendateien eines abgebrochenen Downloads.

        Entfernt werden nur yt-dlp-Zwischendateien: *.part, Fragmente (*.part-FragN),
        Fragment-Status (*.ytdl) und bereits fertige Einzelstreams vor dem
        Zusammenfügen (*.f<format>.<ext>). Fertige Videodateien bleiben unangetastet.
        """
        candidates: set[Path] = set()
        for name in touched_files:
            path = Path(name)
            candidates.add(path.with_name(path.name + ".ytdl"))
            candidates.update(path.parent.glob(glob.escape(path.name) + "-Frag*"))
            if path.suffix == ".part" or _INTERMEDIATE_STREAM_RE.search(path.name):
                candidates.add(path)

        for path in candidates:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass  # z. B. noch gesperrt – Aufräumen ist nur Kosmetik

    def _make_progress_hook(self, task_id: str, touched_files: set[str]):
        """
        Erstellt den Hook für Fortschrittsanzeigen.

        Merkt sich zusätzlich in touched_files alle Dateien, die yt-dlp für diesen
        Task anlegt, damit sie bei einem Abbruch gelöscht werden können.
        """

        def progress_hook(d):
            for key in ("tmpfilename", "filename"):
                if d.get(key):
                    touched_files.add(d[key])

            # Offizieller Weg, einen laufenden yt-dlp-Download zu unterbrechen
            if self._is_cancelled(task_id):
                raise yt_dlp.utils.DownloadCancelled()

            if d["status"] == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate", 0)
                downloaded = d.get("downloaded_bytes", 0)
                if total > 0:
                    progress = (downloaded / total) * 100
                    speed = d.get("speed", 0) or 0
                    self.progress_updated.emit(task_id, progress, speed)
            elif d["status"] == "finished":
                self.progress_updated.emit(task_id, 100.0, 0)

        return progress_hook