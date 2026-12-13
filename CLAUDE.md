# CLAUDE.md

Dieses Dokument bietet Orientierung für Claude Code beim Arbeiten mit diesem Repository.

## Projektübersicht

"yt-grabber" ist ein YouTube-Downloader mit grafischer Oberfläche (PySide6), der intern yt-dlp verwendet. Es verwendet `pyproject.toml` für die Projektkonfiguration und erfordert Python >= 3.14. **uv** ist der Package-Manager für dieses Projekt.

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
- `services/` – Logik ohne UI: `DownloadManager` (yt-dlp, Download-Threads, Abbruch), `MetadataHandler`
- `viewmodels/` – `MainViewModel`: verbindet Services mit der UI, speichert Einstellungen per `QSettings`
- `views/` – PySide6-Fenster und -Dialoge (`MainWindow`, `DownloadItemWidget`, `SettingsDialog`)
- `utils/` – Hilfsfunktionen (URL-Prüfung, Dateinamen)

Downloads laufen in eigenen Threads; die Kommunikation mit der UI erfolgt über Qt-Signale.

## Laufzeit-Voraussetzungen

- **Node.js** muss installiert sein: yt-dlp braucht eine JavaScript-Runtime für YouTube (`JS_RUNTIME` in `services/download_manager.py`).
- **Browser-Cookies**: Wegen der YouTube-Bot-Prüfung liest yt-dlp die Cookies aus einem Browser. Standard ist Firefox; Browser und Firefox-Profil sind unter *Extras → Einstellungen* wählbar. Ist ein Login nötig, ein separates Google-Konto in einem eigenen Firefox-Profil verwenden (Schutz des Hauptkontos vor Sperren).
- **Kontoschonung**: Höchstens `MAX_PARALLEL_DOWNLOADS` Downloads gleichzeitig, mit zufälliger Pause (`START_PAUSE_SECONDS`) zwischen den Starts (beides in `services/download_manager.py`).
- **FFmpeg** wird über `static-ffmpeg` beim ersten Start automatisch heruntergeladen.

## Wichtige Hinweise

- Alle Änderungen an der grundlegenden Architektur sollen vorher mit dem Benutzer abgesprochen werden
- Umfangreiche Aufgaben sollen in kleinere Teilschritte zerlegt werden
- Bei Bedarf sollen klärende Fragen gestellt werden
