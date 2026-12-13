"""Einstellungsdialog für YouTube Grabber."""

from typing import Optional

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

# Auswahl für den Cookie-Browser: (yt-dlp-Name, Anzeigename); "" = keine Cookies
COOKIE_BROWSER_CHOICES: list[tuple[str, str]] = [
    ("firefox", "Firefox (empfohlen)"),
    ("chrome", "Google Chrome"),
    ("edge", "Microsoft Edge"),
    ("brave", "Brave"),
    ("opera", "Opera"),
    ("vivaldi", "Vivaldi"),
    ("", "Keine Cookies verwenden"),
]


class SettingsDialog(QDialog):
    """Dialog zum Bearbeiten der Anwendungseinstellungen."""

    def __init__(self, cookie_browser: Optional[str], parent: Optional[QWidget] = None):
        """Initialisiert den Dialog mit dem aktuell eingestellten Cookie-Browser."""
        super().__init__(parent)

        self.setWindowTitle("Einstellungen")
        self.setMinimumWidth(460)

        self._setup_ui(cookie_browser or "")

    def _setup_ui(self, cookie_browser: str) -> None:
        """Richtet die UI-Komponenten ein."""
        layout = QVBoxLayout(self)

        # Browser-Auswahl
        self.browser_combo = QComboBox()
        for key, label in COOKIE_BROWSER_CHOICES:
            self.browser_combo.addItem(label, key)

        index = self.browser_combo.findData(cookie_browser)
        if index < 0:
            # Unbekannter Wert (z. B. manuell gesetzt) – trotzdem anzeigen
            self.browser_combo.addItem(cookie_browser, cookie_browser)
            index = self.browser_combo.count() - 1
        self.browser_combo.setCurrentIndex(index)

        form = QFormLayout()
        form.addRow("Cookies aus Browser:", self.browser_combo)
        layout.addLayout(form)

        # Erklärung
        hint = QLabel(
            "YouTube verlangt häufig eine Anmeldung, um Bots auszuschließen. "
            "Die App liest dafür die YouTube-Cookies aus dem gewählten Browser – "
            "Sie müssen dort bei YouTube angemeldet sein.\n\n"
            "Chrome, Edge und andere Chromium-Browser verschlüsseln ihre Cookies; "
            "das Auslesen schlägt unter Windows daher häufig fehl. "
            "Firefox funktioniert am zuverlässigsten."
        )
        hint.setWordWrap(True)
        hint.setStyleSheet("color: gray;")
        layout.addWidget(hint)

        # OK / Abbrechen
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def selected_cookie_browser(self) -> Optional[str]:
        """Gibt den gewählten Browser (yt-dlp-Name) zurück, oder None für keine Cookies."""
        return self.browser_combo.currentData() or None
