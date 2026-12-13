# YouTube Grabber

Ein Windows-Programm mit grafischer Oberfläche zum Herunterladen von YouTube-Videos, aufgebaut auf [yt-dlp](https://github.com/yt-dlp/yt-dlp) und PySide6.

## Funktionen

- Videos in wählbarer Qualität herunterladen (bis zur besten verfügbaren Auflösung) oder nur den Ton
- Bild und Ton werden automatisch zu einer MP4-Datei zusammengefügt (FFmpeg wird beim ersten Start automatisch geladen)
- Warteschlange mit Fortschrittsanzeige; laufende Downloads lassen sich abbrechen (unvollständige Dateien werden gelöscht)
- Besteht die Bot-Prüfung von YouTube mithilfe der Cookies aus Ihrem Browser – wahlweise aus einem bestimmten Firefox-Profil
- Schont Ihr Konto: höchstens zwei Downloads gleichzeitig, Pausen zwischen den Starts, nur eine Anfrage pro Video
- Aktualisiert sich selbst über GitHub Releases (nach Rückfrage)

## Anforderungen und Risiken

**Kurz gefasst:**

- **Voraussetzungen:** Windows 10/11 (64 Bit), [Node.js](https://nodejs.org), Firefox (empfohlen) und ein Programmordner ohne Administratorrechte
- **Rechtliches:** Das Herunterladen verstößt in der Regel gegen die Nutzungsbedingungen von YouTube. Laden Sie nur Inhalte herunter, an denen Sie die Rechte haben oder deren Nutzung erlaubt ist.
- **Konto:** Sind Sie im Browser angemeldet, kann YouTube Ihr Konto sperren – verwenden Sie dann ein separates Konto in einem eigenen Firefox-Profil.
- **Technik:** Die Anwendung ist nicht signiert; Virenscanner oder SmartScreen können warnen.

Ausführlich: [Anforderungen und Risiken](resources/anforderungen_und_risiken.md) – derselbe Text steht im Programm unter *Hilfe → Anforderungen und Risiken*.

## Installation

1. [Node.js](https://nodejs.org) installieren (LTS-Version genügt).
2. Die neueste `yt_grabber-<version>-windows.zip` von der [Release-Seite](https://github.com/TomBenRu/yt_grabber/releases/latest) herunterladen.
3. In einen Ordner **ohne Administratorrechte** entpacken, z. B. `%LOCALAPPDATA%\yt_grabber` (nicht unter `C:\Programme` – dort können keine Updates installiert werden).
4. `yt_grabber.exe` starten. Beim ersten Start wird FFmpeg heruntergeladen (ca. 100 MB).

## Bedienung

1. YouTube-Adresse einfügen, Qualität wählen, **Download hinzufügen** klicken.
2. Die Dateien landen im Ordner *Downloads*.
3. Unter **Extras → Einstellungen** wählen Sie, aus welchem Browser (und bei Firefox aus welchem Profil) die YouTube-Cookies gelesen werden.

## Updates

Beim Start prüft das Programm, ob auf GitHub eine neuere Version vorliegt, und fragt nach, ob es sie installieren soll. Manuell: **Hilfe → Nach Updates suchen**. Das Programm lädt die neue Version, prüft ihre Prüfsumme, beendet sich und startet aktualisiert neu. Ihre Einstellungen und Downloads bleiben erhalten.

## Häufige Probleme

| Meldung | Ursache und Abhilfe |
|---|---|
| „Sign in to confirm you're not a bot“ oder „HTTP Error 429“ | YouTube drosselt Ihre Internetverbindung. Einige Stunden warten oder in den Einstellungen einen Browser bzw. ein Firefox-Profil mit YouTube-Anmeldung wählen (am besten ein separates Konto). |
| „No supported JavaScript runtime“ bzw. fehlende Formate | Node.js ist nicht installiert. |
| „Firefox-Profil nicht gefunden“ | Das in den Einstellungen gewählte Profil existiert nicht mehr – anderes Profil wählen. |
| Downloads funktionieren plötzlich nicht mehr | YouTube hat etwas geändert. Nach Updates suchen; eine neue Version mit aktuellem yt-dlp behebt das meist. |
| Update schlägt fehl | Das Protokoll steht in `%TEMP%\yt_grabber_update.log`. Häufigste Ursache: Programmordner ohne Schreibrechte. |

## Entwicklung

Voraussetzungen: [uv](https://docs.astral.sh/uv/) und Node.js. Die Python-Version (3.14) ist in `.python-version` festgelegt.

```bash
uv sync           # Abhängigkeiten installieren
uv run main.py    # Anwendung starten
```

Aufbau (MVVM):

| Ordner/Datei | Inhalt |
|---|---|
| `main.py` | Einstiegspunkt; `--self-test` prüft eine gebaute exe ohne Fenster |
| `models/` | Datenklassen |
| `services/` | Logik ohne Oberfläche: Downloads (`download_manager.py`), Selbst-Update (`updater.py`) |
| `viewmodels/` | Verbindung zwischen Logik und Oberfläche, Einstellungen |
| `views/` | Fenster und Dialoge (PySide6) |
| `utils/` | Hilfsfunktionen |
| `resources/` | Symbol und Hilfetexte (werden in die exe eingepackt) |
| `version.py` | Versionsnummer |

Weitere Hinweise für die Entwicklung stehen in [CLAUDE.md](CLAUDE.md).

### Neue Version veröffentlichen

1. Version in `version.py` **und** `pyproject.toml` anheben, dann `uv lock` ausführen.
2. Committen und pushen.
3. Tag setzen und pushen: `git tag v0.2.0 && git push origin v0.2.0`

Der Workflow [`.github/workflows/release.yml`](.github/workflows/release.yml) baut daraufhin die exe, prüft sie und veröffentlicht sie als Release. Installierte Programme bieten das Update beim nächsten Start an.
