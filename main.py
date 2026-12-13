"""YouTube Grabber - Main Entry Point."""
import os
import sys

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication


def main() -> int:
    """Startet die YouTube Grabber Anwendung."""
    app = QApplication(sys.argv)
    app.setApplicationName("YouTube Grabber")
    app.setOrganizationName("yt_grabber")
    app.setWindowIcon(QIcon(os.path.join(os.path.dirname(__file__), "resources", "main.ico")))

    # Stil setzen
    app.setStyle("Fusion")

    # Import hier, um zirkuläre Importe zu vermeiden
    from services.updater import cleanup_after_update
    from views.main_window import MainWindow

    # Sicherung bzw. Reste eines vorherigen Updates entfernen
    cleanup_after_update()

    window = MainWindow()
    window.setWindowIcon(QIcon(os.path.join(os.path.dirname(__file__), "resources", "main.ico")))
    window.show()

    return app.exec()


def self_test() -> int:
    """
    Lädt alle Module der Anwendung ohne Fenster und beendet sich.

    Prüft im Release-Workflow, ob die gebaute exe vollständig ist
    (z. B. passende OpenSSL-DLLs für ssl/yt-dlp, Qt-Plugins).
    """
    import ssl

    from yt_dlp.version import __version__ as ytdlp_version

    from utils.resources import resource_path
    from version import __version__
    from views.main_window import REQUIREMENTS_DOCUMENT, MainWindow  # noqa: F401 – importiert alle Programmteile

    # Mitgelieferte Dateien müssen in der exe enthalten sein
    missing = [name for name in ("main.ico", REQUIREMENTS_DOCUMENT) if not resource_path(name).is_file()]
    if missing:
        print(f"Selbsttest fehlgeschlagen: fehlende Dateien in resources/: {', '.join(missing)}")
        return 1

    print(f"Selbsttest ok: YouTube Grabber {__version__}, yt-dlp {ytdlp_version}, {ssl.OPENSSL_VERSION}")
    return 0


if __name__ == "__main__":
    sys.exit(self_test() if "--self-test" in sys.argv else main())
