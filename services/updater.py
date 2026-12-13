"""Selbst-Update der gebauten Anwendung über GitHub Releases.

Ablauf:
1. Neuestes Release über die GitHub-API abfragen und mit der eigenen Version vergleichen.
2. Die ZIP-Datei des Releases herunterladen und ihre SHA-256-Prüfsumme prüfen.
3. Neben den Programmordner entpacken ("<Ordner>.new", gleiches Laufwerk).
4. Ein PowerShell-Hilfsskript starten und die App beenden. Das Skript wartet auf das
   Ende der App, tauscht die Ordner (Sicherung "<Ordner>.old"), übernimmt die bereits
   heruntergeladenen FFmpeg-Programme und startet die neue Version. Bei Fehlern wird
   die Sicherung wiederhergestellt.

Automatische Prüfung und Installation gibt es nur in der gebauten exe (sys.frozen).
Beim Start mit "uv run" prüft nur der Menüpunkt "Hilfe → Nach Updates suchen" und
verweist auf die Release-Seite.

Der Updater löscht nur Ordner, die er selbst angelegt und mit UPDATER_MARKER
gekennzeichnet hat.
"""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.error
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from PySide6.QtCore import QObject, Signal

from version import __version__

GITHUB_REPO = "TomBenRu/yt_grabber"
RELEASES_API_URL = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
# Name der Release-Datei, die der Release-Workflow erzeugt
ASSET_NAME_TEMPLATE = "yt_grabber-{version}-windows.zip"
# Unterordner, die beim Update aus der alten Version übernommen werden
# (FFmpeg lädt static-ffmpeg beim ersten Start herunter – ca. 100 MB)
KEEP_SUBDIRS = [r"_internal\static_ffmpeg\bin"]

HTTP_TIMEOUT = 15  # Sekunden
USER_AGENT = "yt-grabber-updater"
INSTALL_LOG = Path(tempfile.gettempdir()) / "yt_grabber_update.log"
# Markierungsdatei in den vom Updater angelegten Ordnern "<Ordner>.new" und "<Ordner>.old".
# Nur markierte Ordner werden gelöscht – nie eine gleichnamige Sicherung des Benutzers.
UPDATER_MARKER = ".yt_grabber_updater"


class UpdateError(Exception):
    """Fehler beim Prüfen, Herunterladen oder Vorbereiten eines Updates."""


class UpdateCancelled(UpdateError):
    """Der Benutzer hat das Update abgebrochen."""


@dataclass(frozen=True)
class UpdateInfo:
    """Beschreibt ein verfügbares Release."""

    version: str  # ohne führendes "v", z. B. "0.2.0"
    notes: str  # Versionshinweise (Markdown)
    page_url: str  # Release-Seite auf GitHub
    asset_url: Optional[str]  # Download-URL der ZIP-Datei; None = kein passendes Asset
    asset_size: int
    sha256: Optional[str]  # von GitHub angegebene Prüfsumme (kleingeschrieben, hex)


# --------------------------------------------------------------------------- #
# Versionen
# --------------------------------------------------------------------------- #

def parse_version(text: str) -> Optional[tuple[int, ...]]:
    """Wandelt "v1.2.3" oder "1.2.3" in (1, 2, 3) um; None bei ungültigem Format."""
    parts = text.strip().lstrip("vV").split(".")
    if not parts or not all(p.isdigit() for p in parts):
        return None
    return tuple(int(p) for p in parts)


def is_newer(remote: str, local: str) -> bool:
    """True, wenn remote eine höhere Version als local ist (fehlende Stellen = 0)."""
    r, l = parse_version(remote), parse_version(local)
    if r is None or l is None:
        return False
    width = max(len(r), len(l))
    return r + (0,) * (width - len(r)) > l + (0,) * (width - len(l))


# --------------------------------------------------------------------------- #
# Umgebung
# --------------------------------------------------------------------------- #

def is_frozen() -> bool:
    """True in der mit PyInstaller gebauten exe."""
    return bool(getattr(sys, "frozen", False))


def can_install_updates() -> bool:
    """Updates lassen sich nur in der gebauten Windows-exe installieren."""
    return is_frozen() and sys.platform == "win32"


def app_dir() -> Path:
    """Programmordner der gebauten exe."""
    return Path(sys.executable).resolve().parent


def exe_name() -> str:
    """Dateiname der gebauten exe (z. B. "yt_grabber.exe")."""
    return Path(sys.executable).name


def _is_updater_dir(path: Path) -> bool:
    """True, wenn der Ordner vom Updater angelegt wurde (Markierungsdatei vorhanden)."""
    return (path / UPDATER_MARKER).is_file()


def cleanup_after_update() -> None:
    """Entfernt Reste eines früheren Updates (Sicherung bzw. unvollständiger Download)."""
    if not can_install_updates():
        return
    for suffix in (".old", ".new"):
        leftover = app_dir().with_name(app_dir().name + suffix)
        if leftover.is_dir() and _is_updater_dir(leftover):
            shutil.rmtree(leftover, ignore_errors=True)


# --------------------------------------------------------------------------- #
# Prüfen
# --------------------------------------------------------------------------- #

def _http_get(url: str, accept: str):
    """Öffnet eine HTTPS-Verbindung (ohne persönliche Daten im User-Agent)."""
    request = urllib.request.Request(url, headers={"Accept": accept, "User-Agent": USER_AGENT})
    return urllib.request.urlopen(request, timeout=HTTP_TIMEOUT)


def fetch_latest_release(api_url: str = RELEASES_API_URL) -> UpdateInfo:
    """Fragt das neueste veröffentlichte Release ab (ohne Entwürfe und Vorabversionen)."""
    try:
        with _http_get(api_url, "application/vnd.github+json") as response:
            data = json.load(response)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise UpdateError("Es wurde noch kein Release veröffentlicht.") from e
        raise UpdateError(f"GitHub antwortet mit Fehler {e.code}.") from e
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise UpdateError(f"Keine Verbindung zu GitHub: {e}") from e
    except json.JSONDecodeError as e:
        raise UpdateError("Ungültige Antwort von GitHub.") from e

    version = str(data.get("tag_name", "")).lstrip("vV")
    if parse_version(version) is None:
        raise UpdateError(f"Unbekanntes Versionsformat: {data.get('tag_name')!r}")

    asset = next(
        (a for a in data.get("assets", [])
         if a.get("name") == ASSET_NAME_TEMPLATE.format(version=version)),
        None,
    )
    sha256 = None
    if asset and str(asset.get("digest", "")).startswith("sha256:"):
        sha256 = asset["digest"].split(":", 1)[1].lower()

    return UpdateInfo(
        version=version,
        notes=data.get("body") or "",
        page_url=data.get("html_url") or f"https://github.com/{GITHUB_REPO}/releases",
        asset_url=asset.get("browser_download_url") if asset else None,
        asset_size=int(asset.get("size", 0)) if asset else 0,
        sha256=sha256,
    )


def check_for_update(current: str = __version__, api_url: str = RELEASES_API_URL) -> Optional[UpdateInfo]:
    """Gibt das neueste Release zurück, falls es neuer als current ist, sonst None."""
    info = fetch_latest_release(api_url)
    return info if is_newer(info.version, current) else None


# --------------------------------------------------------------------------- #
# Herunterladen und Entpacken
# --------------------------------------------------------------------------- #

def download_update(
    info: UpdateInfo,
    target: Path,
    progress: Optional[Callable[[int, int], None]] = None,
    cancel: Optional[threading.Event] = None,
) -> Path:
    """Lädt die Release-ZIP nach target und prüft die SHA-256-Prüfsumme."""
    if not info.asset_url:
        raise UpdateError(
            f"Das Release {info.version} enthält keine Datei "
            f"{ASSET_NAME_TEMPLATE.format(version=info.version)}."
        )
    if not info.sha256:
        # Ohne Prüfsumme lässt sich die Datei nicht verifizieren – lieber abbrechen
        raise UpdateError("GitHub hat keine Prüfsumme für die Update-Datei geliefert.")

    digest = hashlib.sha256()
    done = 0
    try:
        with _http_get(info.asset_url, "application/octet-stream") as response, open(target, "wb") as f:
            total = int(response.headers.get("Content-Length") or info.asset_size or 0)
            while chunk := response.read(256 * 1024):
                if cancel is not None and cancel.is_set():
                    raise UpdateCancelled("Download abgebrochen.")
                f.write(chunk)
                digest.update(chunk)
                done += len(chunk)
                if progress:
                    progress(done, total)
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        target.unlink(missing_ok=True)
        raise UpdateError(f"Download fehlgeschlagen: {e}") from e
    except UpdateError:
        target.unlink(missing_ok=True)
        raise

    if digest.hexdigest() != info.sha256:
        target.unlink(missing_ok=True)
        raise UpdateError("Prüfsumme stimmt nicht – die heruntergeladene Datei ist beschädigt.")
    return target


def extract_update(zip_path: Path, dest: Path, exe_name: str) -> Path:
    """
    Entpackt die ZIP in den (bereits vorhandenen) Ordner dest und gibt den Ordner
    zurück, der exe_name enthält.

    Einträge, die aus dest hinauszeigen ("../", absolute Pfade), werden abgelehnt.
    """
    root = dest.resolve()

    try:
        with zipfile.ZipFile(zip_path) as archive:
            for member in archive.infolist():
                target = (root / member.filename).resolve()
                if not target.is_relative_to(root):
                    raise UpdateError(f"Unzulässiger Pfad in der Update-Datei: {member.filename}")
            archive.extractall(root)
    except zipfile.BadZipFile as e:
        raise UpdateError("Die Update-Datei ist kein gültiges ZIP-Archiv.") from e

    candidates = sorted(root.rglob(exe_name), key=lambda p: len(p.parts))
    if not candidates:
        raise UpdateError(f"{exe_name} wurde in der Update-Datei nicht gefunden.")
    return candidates[0].parent


# --------------------------------------------------------------------------- #
# Installieren
# --------------------------------------------------------------------------- #

# PowerShell-Hilfsskript; läuft nach dem Beenden der App weiter.
_INSTALL_SCRIPT = r"""
param(
    [int]$ProcessId,
    [string]$AppDir,
    [string]$NewDir,
    [string]$ExeName,
    [string]$KeepSubdirs,
    [string]$Marker,
    [string]$LogFile
)
$ErrorActionPreference = 'Stop'
function Write-Log([string]$Message) {
    Add-Content -LiteralPath $LogFile -Value "$(Get-Date -Format s)  $Message" -Encoding UTF8
}
function Invoke-WithRetry([scriptblock]$Action) {
    # Virenscanner sperren frisch geschlossene Dateien oft kurz
    for ($i = 1; $i -le 15; $i++) {
        try { & $Action; return } catch { if ($i -eq 15) { throw }; Start-Sleep -Seconds 1 }
    }
}

$backup = "$AppDir.old"
$exe = Join-Path $AppDir $ExeName
try {
    Write-Log "Update gestartet: $NewDir -> $AppDir"
    Wait-Process -Id $ProcessId -Timeout 120 -ErrorAction SilentlyContinue
    if (Get-Process -Id $ProcessId -ErrorAction SilentlyContinue) {
        throw "Die Anwendung wurde nicht beendet."
    }

    if (Test-Path -LiteralPath $backup) {
        # Nur eine eigene, markierte Sicherung löschen – nie einen Ordner des Benutzers
        if (-not (Test-Path -LiteralPath (Join-Path $backup $Marker))) {
            throw "Der Ordner $backup existiert bereits und stammt nicht vom Updater."
        }
        Remove-Item -LiteralPath $backup -Recurse -Force
    }
    Invoke-WithRetry { Move-Item -LiteralPath $AppDir -Destination $backup }
    Set-Content -LiteralPath (Join-Path $backup $Marker) -Value 'Sicherung des Updaters' -Encoding UTF8

    try {
        Invoke-WithRetry { Move-Item -LiteralPath $NewDir -Destination $AppDir }
    } catch {
        Write-Log "Einsetzen fehlgeschlagen: $_ - stelle alte Version wieder her"
        if (Test-Path -LiteralPath $AppDir) { Remove-Item -LiteralPath $AppDir -Recurse -Force }
        Move-Item -LiteralPath $backup -Destination $AppDir
        Remove-Item -LiteralPath (Join-Path $AppDir $Marker) -Force -ErrorAction SilentlyContinue
        throw
    }

    foreach ($sub in ($KeepSubdirs -split ';' | Where-Object { $_ })) {
        $old = Join-Path $backup $sub
        $new = Join-Path $AppDir $sub
        if ((Test-Path -LiteralPath $old) -and -not (Test-Path -LiteralPath $new)) {
            New-Item -ItemType Directory -Force -Path (Split-Path $new -Parent) | Out-Null
            Move-Item -LiteralPath $old -Destination $new
            Write-Log "Übernommen: $sub"
        }
    }

    Write-Log "Update erfolgreich"
} catch {
    Write-Log "Update fehlgeschlagen: $_"
}

# Neue (oder wiederhergestellte) Version starten; die Sicherung räumt die App beim Start weg
if (Test-Path -LiteralPath $exe) {
    Start-Process -FilePath $exe -WorkingDirectory $AppDir
}
"""


def launch_installer(new_dir: Path, target_dir: Path, exe_name: str, pid: int) -> None:
    """
    Startet das Hilfsskript, das nach dem Beenden der App (pid) die Ordner tauscht.

    Die App muss sich danach selbst beenden.
    """
    script = Path(tempfile.gettempdir()) / "yt_grabber_update.ps1"
    # Windows PowerShell 5.1 erkennt UTF-8 nur mit BOM
    script.write_text(_INSTALL_SCRIPT, encoding="utf-8-sig")

    # CREATE_NO_WINDOW statt DETACHED_PROCESS: Ohne Konsole startet PowerShell nicht zuverlässig
    flags = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP  # type: ignore[attr-defined]
    subprocess.Popen(
        [
            "powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
            "-WindowStyle", "Hidden", "-File", str(script),
            "-ProcessId", str(pid),
            "-AppDir", str(target_dir),
            "-NewDir", str(new_dir),
            "-ExeName", exe_name,
            "-KeepSubdirs", ";".join(KEEP_SUBDIRS),
            "-Marker", UPDATER_MARKER,
            "-LogFile", str(INSTALL_LOG),
        ],
        creationflags=flags,
        close_fds=True,
        cwd=tempfile.gettempdir(),  # nicht im Programmordner, sonst wäre er gesperrt
    )


def prepare_update(
    info: UpdateInfo,
    progress: Optional[Callable[[int, int], None]] = None,
    cancel: Optional[threading.Event] = None,
) -> Path:
    """Lädt und entpackt das Update neben den Programmordner; gibt den neuen Ordner zurück."""
    target_dir = app_dir()
    # Gleiches Laufwerk wie der Programmordner, damit das Skript nur umbenennen muss
    staging = target_dir.with_name(target_dir.name + ".new")
    if staging.exists() and not _is_updater_dir(staging):
        raise UpdateError(
            f"Der Ordner {staging} existiert bereits und stammt nicht vom Updater. "
            "Bitte umbenennen oder entfernen."
        )

    with tempfile.TemporaryDirectory(prefix="yt_grabber_update_") as tmp:
        zip_path = download_update(info, Path(tmp) / "update.zip", progress, cancel)
        if cancel is not None and cancel.is_set():
            raise UpdateCancelled("Update abgebrochen.")
        try:
            if staging.exists():
                shutil.rmtree(staging)  # Rest eines früheren Versuchs (markiert)
            staging.mkdir()
            (staging / UPDATER_MARKER).write_text("Vom Updater angelegt – wird automatisch entfernt.\n", encoding="utf-8")
            new_dir = extract_update(zip_path, staging, exe_name())
        except PermissionError as e:
            # Meist fehlen Schreibrechte (z. B. unter C:\Programme)
            raise UpdateError(
                f"Keine Schreibrechte im Ordner {target_dir.parent}. Bitte die Anwendung "
                "in einen Ordner ohne Administratorrechte verschieben (z. B. unter "
                "%LOCALAPPDATA%)."
            ) from e

    if cancel is not None and cancel.is_set():
        shutil.rmtree(staging, ignore_errors=True)
        raise UpdateCancelled("Update abgebrochen.")
    return new_dir


# --------------------------------------------------------------------------- #
# Qt-Anbindung
# --------------------------------------------------------------------------- #

class UpdateManager(QObject):
    """Führt Prüfung und Download im Hintergrund aus und meldet Ergebnisse per Signal."""

    update_available = Signal(object, bool)  # UpdateInfo, manuell angestoßen
    no_update = Signal(bool)  # manuell angestoßen
    check_failed = Signal(str, bool)  # Fehlermeldung, manuell angestoßen
    download_progress = Signal(int, int)  # geladene Bytes, Gesamtgröße (0 = unbekannt)
    update_ready = Signal(str)  # Ordner mit der entpackten neuen Version
    update_failed = Signal(str)  # Fehlermeldung
    update_cancelled = Signal()  # vom Benutzer abgebrochen

    def __init__(self, api_url: str = RELEASES_API_URL):
        super().__init__()
        self.api_url = api_url
        self._cancel = threading.Event()

    def check(self, manual: bool = False) -> None:
        """Prüft im Hintergrund auf ein neues Release."""

        def worker() -> None:
            try:
                info = check_for_update(api_url=self.api_url)
            except UpdateError as e:
                self.check_failed.emit(str(e), manual)
                return
            if info:
                self.update_available.emit(info, manual)
            else:
                self.no_update.emit(manual)

        threading.Thread(target=worker, daemon=True).start()

    def download(self, info: UpdateInfo) -> None:
        """Lädt und entpackt das Update im Hintergrund."""
        self._cancel.clear()

        def worker() -> None:
            try:
                new_dir = prepare_update(info, self.download_progress.emit, self._cancel)
            except UpdateCancelled:
                self.update_cancelled.emit()
                return
            except UpdateError as e:
                self.update_failed.emit(str(e))
                return
            except Exception as e:  # unerwartet – App soll trotzdem weiterlaufen
                self.update_failed.emit(f"Unerwarteter Fehler: {e}")
                return
            self.update_ready.emit(str(new_dir))

        threading.Thread(target=worker, daemon=True).start()

    def cancel_download(self) -> None:
        """Bricht einen laufenden Update-Download ab."""
        self._cancel.set()

    @property
    def is_cancelled(self) -> bool:
        """True, wenn das laufende Update abgebrochen wurde."""
        return self._cancel.is_set()

    @staticmethod
    def install_and_quit(new_dir: str) -> None:
        """Startet das Hilfsskript; der Aufrufer beendet danach die App."""
        launch_installer(Path(new_dir), app_dir(), exe_name(), os.getpid())
