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

from utils.browser_profiles import firefox_profiles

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

    def __init__(
        self,
        cookie_browser: Optional[str],
        cookie_profile: Optional[str],
        parent: Optional[QWidget] = None,
    ):
        """Initialisiert den Dialog mit Cookie-Browser und Firefox-Profil."""
        super().__init__(parent)

        self.setWindowTitle("Einstellungen")
        self.setMinimumWidth(520)

        # Zuletzt gewähltes Firefox-Profil; bleibt beim Wechsel des Browsers erhalten
        self._firefox_profile = cookie_profile or ""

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

        # Profil-Auswahl (nur Firefox)
        self.profile_combo = QComboBox()
        self.profile_combo.currentIndexChanged.connect(self._on_profile_changed)
        self.browser_combo.currentIndexChanged.connect(self._fill_profiles)
        self._fill_profiles()

        form = QFormLayout()
        form.addRow("Cookies aus Browser:", self.browser_combo)
        form.addRow("Firefox-Profil:", self.profile_combo)
        layout.addLayout(form)

        # Erklärung
        hint = QLabel(
            "Die App liest YouTube-Cookies aus dem gewählten Browser, um die "
            "Bot-Prüfung von YouTube zu bestehen. Oft genügen dafür die Cookies "
            "ohne Anmeldung.\n\n"
            "Falls YouTube eine Anmeldung verlangt: Verwenden Sie ein separates "
            "Google-Konto in einem eigenen Firefox-Profil (Profile verwalten: "
            "about:profiles) und wählen Sie dieses Profil hier aus. So trifft eine "
            "mögliche Sperre durch YouTube nicht Ihr Hauptkonto.\n\n"
            "„Automatisch“ nimmt das zuletzt benutzte Firefox-Profil – bei mehreren "
            "Profilen kann das auch das Profil mit Ihrem Hauptkonto sein.\n\n"
            "Chrome, Edge und andere Chromium-Browser verschlüsseln ihre Cookies; "
            "das Auslesen schlägt unter Windows daher häufig fehl."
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

    def _fill_profiles(self) -> None:
        """Füllt die Profilauswahl passend zum gewählten Browser."""
        is_firefox = self.browser_combo.currentData() == "firefox"

        self.profile_combo.blockSignals(True)
        self.profile_combo.clear()

        if not is_firefox:
            self.profile_combo.addItem("– nur bei Firefox –", "")
        else:
            self.profile_combo.addItem("Automatisch (zuletzt benutztes Profil)", "")
            for profile in firefox_profiles():
                label = f"{profile.name} (Standard)" if profile.is_default else profile.name
                self.profile_combo.addItem(label, str(profile.path))

            if self._firefox_profile:
                index = self.profile_combo.findData(self._firefox_profile)
                if index < 0:
                    # Nicht stillschweigend ersetzen – sonst würde evtl. das Hauptkonto benutzt
                    self.profile_combo.addItem(
                        f"Nicht gefunden: {self._firefox_profile}", self._firefox_profile
                    )
                    index = self.profile_combo.count() - 1
                self.profile_combo.setCurrentIndex(index)

        self.profile_combo.setEnabled(is_firefox)
        self.profile_combo.blockSignals(False)

    def _on_profile_changed(self) -> None:
        """Merkt sich das gewählte Firefox-Profil."""
        if self.browser_combo.currentData() == "firefox":
            self._firefox_profile = self.profile_combo.currentData() or ""

    def selected_cookie_browser(self) -> Optional[str]:
        """Gibt den gewählten Browser (yt-dlp-Name) zurück, oder None für keine Cookies."""
        return self.browser_combo.currentData() or None

    def selected_cookie_profile(self) -> Optional[str]:
        """Gibt den gewählten Firefox-Profilordner zurück, oder None (automatisch/kein Firefox)."""
        if self.browser_combo.currentData() != "firefox":
            return None
        return self.profile_combo.currentData() or None
