# CLAUDE.md

Dieses Dokument bietet Orientierung für Claude Code beim Arbeiten mit diesem Repository.

## Projektübersicht

"yt-grabber" ist ein YouTube-Downloader mit grafischer Oberfläche (PySide6), der intern yt-dlp verwendet. Es verwendet `pyproject.toml` für die Projektkonfiguration und erfordert Python >= 3.14. **uv** ist der Package-Manager für dieses Projekt.

Die Python-Version ist in `.python-version` auf **3.14** festgelegt: PyInstaller unterstützt Python 3.15 noch nicht (Build-Fehler `KeyError: 'LOAD_CONST_IMMORTAL'`). Erst anheben, wenn PyInstaller 3.15 unterstützt.

## Entwicklungsumgebung einrichten

```bash
# Abhängigkeiten installieren (mit uv)
uv sync

# Optional: .venv manuell aktivieren
.venv\Scripts\Activate.ps1      # Windows (PowerShell)
source .venv/Scripts/activate   # Windows (Git Bash)
source .venv/bin/activate       # Linux/Mac
```

## Projektbefehle

```bash
# Anwendung starten
uv run main.py

# yt-dlp aktualisieren (bei YouTube-Fehlern als Erstes versuchen)
uv lock --upgrade-package yt-dlp && uv sync

# Windows-exe bauen (Konfiguration: auto_py_to_exe_conf.json, Ausgabe: output/)
uv run auto-py-to-exe

# Tests ausführen (sobald vorhanden; pytest ist noch nicht installiert)
uv run pytest
```

`uv build` und `uv pip install -e .` funktionieren derzeit nicht: `pyproject.toml` hat kein `[build-system]`, und die Pakete liegen flach im Hauptverzeichnis. Die Anwendung wird direkt gestartet bzw. als exe verteilt.

## Architektur

MVVM-Aufbau, Einstiegspunkt ist `main.py`:

- `models/` – Datenklassen (`VideoInfo`)
- `services/` – Logik ohne UI: `DownloadManager` (yt-dlp, Download-Threads, Abbruch), `MetadataHandler`, `updater` (Selbst-Update über GitHub Releases)
- `viewmodels/` – `MainViewModel`: verbindet Services mit der UI, speichert Einstellungen per `QSettings`
- `views/` – PySide6-Fenster und -Dialoge (`MainWindow`, `DownloadItemWidget`, `SettingsDialog`, `UpdateDialog`, `DocumentDialog`)
- `utils/` – Hilfsfunktionen (URL-Prüfung, Dateinamen, Firefox-Profile, Pfade zu `resources/`)
- `resources/` – Symbol und Hilfetexte; wird in die exe eingepackt. `anforderungen_und_risiken.md` erscheint unter *Hilfe → Anforderungen und Risiken* und ist zugleich die ausführliche Fassung für die `README.md` – Änderungen nur dort vornehmen.
- `version.py` – Versionsnummer der App (`__version__`)

Downloads laufen in eigenen Threads; die Kommunikation mit der UI erfolgt über Qt-Signale.

## Releases und Selbst-Update

Die gebaute exe prüft beim Start das neueste GitHub-Release, lädt nach Rückfrage die ZIP-Datei (SHA-256 geprüft) und tauscht ihren Programmordner über ein PowerShell-Hilfsskript aus (Log: `%TEMP%\yt_grabber_update.log`). Beim Start mit `uv run` gibt es keine automatische Prüfung; *Hilfe → Nach Updates suchen* prüft und verweist auf die Release-Seite.

`yt_grabber.exe --self-test` lädt alle Module ohne Fenster und beendet sich (vom Workflow genutzt).

**Lokale Builds:** PyInstaller sammelt OpenSSL-DLLs aus dem `PATH` ein. Steht dort eine fremde OpenSSL (z. B. Gits `mingw64\bin` in Git Bash), scheitert `import ssl` in der exe. Vor dem Bauen Pythons `DLLs`-Ordner an den Anfang des `PATH` setzen (siehe Workflow) und mit `--self-test` prüfen.

Neue Version veröffentlichen:

1. Version in `version.py` **und** `pyproject.toml` anheben (z. B. `0.2.0`), dann `uv lock` ausführen (`uv.lock` enthält die Projektversion; sonst scheitert `uv sync --locked` im Workflow). Alles committen und pushen.
2. Tag setzen und pushen: `git tag v0.2.0 && git push origin v0.2.0`
3. Der Workflow `.github/workflows/release.yml` baut die exe und veröffentlicht `yt_grabber-0.2.0-windows.zip` als Release.

Die App muss in einem Ordner ohne Administratorrechte liegen (z. B. unter `%LOCALAPPDATA%`), sonst schlägt das Update fehl.

## Laufzeit-Voraussetzungen

- **Node.js** muss installiert sein: yt-dlp braucht eine JavaScript-Runtime für YouTube (`JS_RUNTIME` in `services/download_manager.py`).
- **Browser-Cookies**: Wegen der YouTube-Bot-Prüfung liest yt-dlp die Cookies aus einem Browser. Standard ist Firefox; Browser und Firefox-Profil sind unter *Extras → Einstellungen* wählbar. Ist ein Login nötig, ein separates Google-Konto in einem eigenen Firefox-Profil verwenden (Schutz des Hauptkontos vor Sperren).
- **Kontoschonung**: Höchstens `MAX_PARALLEL_DOWNLOADS` Downloads gleichzeitig, mit zufälliger Pause (`START_PAUSE_SECONDS`) zwischen den Starts (beides in `services/download_manager.py`).
- **FFmpeg** wird über `static-ffmpeg` beim ersten Start automatisch heruntergeladen.

## Wichtige Hinweise

- Alle Änderungen an der grundlegenden Architektur sollen vorher mit dem Benutzer abgesprochen werden
- Umfangreiche Aufgaben sollen in kleinere Teilschritte zerlegt werden
- Bei Bedarf sollen klärende Fragen gestellt werden
