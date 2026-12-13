# Anforderungen und Risiken

Bitte lesen Sie diese Hinweise, bevor Sie YouTube Grabber verwenden. Die Nutzung erfolgt auf eigenes Risiko.

## Systemvoraussetzungen

- **Windows 10 oder 11 (64 Bit).** Die fertige Anwendung gibt es nur für Windows.
- **Node.js** muss installiert sein ([nodejs.org](https://nodejs.org)). YouTube verlangt das Lösen von JavaScript-Aufgaben; ohne Node.js schlagen Downloads fehl oder es fehlen Formate.
- **Internetverbindung.** Beim ersten Start lädt die Anwendung FFmpeg herunter (ca. 100 MB), das zum Zusammenfügen von Bild und Ton nötig ist.
- **Ein Browser mit YouTube-Cookies.** Standard ist **Firefox**. Bei Chrome, Edge und anderen Chromium-Browsern scheitert das Auslesen der Cookies unter Windows häufig, weil diese Browser ihre Cookies verschlüsseln. Einstellbar unter *Extras → Einstellungen*.
- **Ein Programmordner ohne Administratorrechte**, z. B. unter `%LOCALAPPDATA%`. In `C:\Programme` können keine Updates installiert werden.

## Was das Programm tut

- **Herunterladen:** Videos werden mit [yt-dlp](https://github.com/yt-dlp/yt-dlp) von YouTube geladen und im Ordner *Downloads* gespeichert. Eine Liste der Downloads liegt in `Downloads\yt_grabber\library.json`.
- **Cookies:** Die Anwendung liest die YouTube-Cookies direkt aus dem gewählten Browser und schickt sie nur an YouTube. Sie speichert sie nicht und gibt sie nicht weiter.
- **Schonung:** Höchstens zwei Downloads laufen gleichzeitig, zwischen zwei Starts liegen einige Sekunden Pause, und jedes Video wird nur einmal bei YouTube abgefragt.
- **Updates:** Beim Start fragt die Anwendung bei GitHub nach einer neuen Version und installiert sie nur nach Ihrer Zustimmung.
- **Verbindungen:** Die Anwendung verbindet sich nur mit YouTube, mit GitHub (Update-Prüfung und Update-Download) und beim ersten Start mit dem Download-Server für FFmpeg. Es werden keine Nutzungsdaten gesammelt.
- **Einstellungen** liegen in der Windows-Registry unter `HKEY_CURRENT_USER\Software\yt_grabber`.

## Risiken

### Nutzungsbedingungen und Urheberrecht

- Die **Nutzungsbedingungen von YouTube** erlauben das Herunterladen nur dort, wo YouTube selbst eine Download-Funktion anbietet. Die Nutzung dieses Programms verstößt in der Regel dagegen.
- **Urheberrecht:** Laden Sie nur Inhalte herunter, an denen Sie die Rechte haben oder deren Nutzung erlaubt ist, z. B. eigene Videos oder Inhalte unter freier Lizenz. Ob eine Privatkopie zulässig ist, hängt vom Einzelfall und vom Land ab. In Deutschland ist umstritten, ob das Umgehen der YouTube-Verschlüsselung eine unzulässige Umgehung einer technischen Schutzmaßnahme ist (§ 95a UrhG); das Landgericht Hamburg hat dies im Verfahren um youtube-dl so eingestuft.
- Diese Hinweise sind **keine Rechtsberatung**.

### Ihr YouTube- bzw. Google-Konto

- Sind Sie im gewählten Browser bei YouTube **angemeldet**, laufen alle Anfragen über Ihr Konto. Downloads sind dann Ihrem Konto zuzuordnen.
- YouTube kann ein solches Konto **vorübergehend sperren** (Videos laden dann auch im Browser nicht mehr) oder in seltenen Fällen **dauerhaft schließen**. Betroffen wären Kanal, Playlists, Abos, Käufe und ein Premium-Abo. Ob weitere Google-Dienste betroffen sein können, ist nicht ausgeschlossen.
- **Empfehlung:** Verwenden Sie ein **separates Google-Konto** in einem **eigenen Firefox-Profil** (Profile verwalten unter `about:profiles`) und wählen Sie dieses Profil unter *Extras → Einstellungen* aus. Die Einstellung „Automatisch“ nimmt das zuletzt benutzte Profil – das kann Ihr Hauptkonto sein.
- Oft genügen die Cookies **ohne Anmeldung**. Melden Sie sich nur an, wenn YouTube es verlangt.

### Sperren durch YouTube

- Bei vielen Anfragen sperrt YouTube Ihre **Internetverbindung (IP-Adresse)** vorübergehend. Erkennbar an der Meldung „Sign in to confirm you're not a bot“ oder „HTTP Error 429“. Meist hilft es, einige Stunden zu warten.
- YouTube ändert seine Technik häufig. **Downloads können plötzlich nicht mehr funktionieren**, bis eine neue Version der Anwendung mit aktualisiertem yt-dlp erscheint.

### Technische Risiken

- Die Anwendung ist **nicht digital signiert**. Windows SmartScreen oder Virenscanner können beim Start oder beim Update warnen oder die Anwendung blockieren.
- Das **Update** ersetzt den kompletten Programmordner mithilfe eines PowerShell-Skripts. Eigene Dateien, die Sie im Programmordner abgelegt haben, gehen dabei verloren (Ihre Downloads und Einstellungen liegen woanders und bleiben erhalten). Schlägt ein Update fehl, wird die alte Version wiederhergestellt; Details stehen in `%TEMP%\yt_grabber_update.log`.
- Beim **Abbrechen** eines Downloads werden unvollständige Dateien gelöscht; ein abgebrochener Download beginnt beim nächsten Mal von vorn.
