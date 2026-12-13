"""Dialog, der ein verfügbares Update anzeigt."""

from enum import Enum, auto
from typing import Optional

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from services.updater import UpdateInfo
from version import __version__


class UpdateChoice(Enum):
    """Entscheidung im Update-Dialog."""

    INSTALL = auto()
    LATER = auto()
    SKIP = auto()


class UpdateDialog(QDialog):
    """Zeigt Version und Versionshinweise eines Updates und fragt nach der Installation."""

    def __init__(
        self,
        info: UpdateInfo,
        can_install: bool,
        active_downloads: int = 0,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.info = info
        self.choice = UpdateChoice.LATER

        self.setWindowTitle("Update verfügbar")
        self.setMinimumSize(520, 380)

        layout = QVBoxLayout(self)

        headline = QLabel(
            f"<b>Version {info.version}</b> ist verfügbar "
            f"(installiert: {__version__})."
        )
        layout.addWidget(headline)

        notes = QTextBrowser()
        notes.setOpenExternalLinks(True)
        notes.setMarkdown(info.notes or "_Keine Versionshinweise._")
        layout.addWidget(notes, 1)

        if not can_install:
            hint = QLabel(
                "Automatische Updates sind nur in der gebauten Anwendung (exe) möglich. "
                "Die neue Version finden Sie auf der Release-Seite."
            )
        elif active_downloads:
            hint = QLabel(
                f"Die Anwendung startet nach dem Update neu. "
                f"{active_downloads} laufende(r) Download(s) werden dabei abgebrochen."
            )
        else:
            hint = QLabel("Die Anwendung wird heruntergeladen und anschließend neu gestartet.")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        buttons = QDialogButtonBox()
        if can_install:
            install = buttons.addButton("Jetzt aktualisieren", QDialogButtonBox.ButtonRole.AcceptRole)
            install.clicked.connect(lambda: self._finish(UpdateChoice.INSTALL))
        else:
            page = buttons.addButton("Release-Seite öffnen", QDialogButtonBox.ButtonRole.ActionRole)
            page.clicked.connect(self._open_release_page)

        skip = QPushButton("Diese Version überspringen")
        skip.clicked.connect(lambda: self._finish(UpdateChoice.SKIP))
        buttons.addButton(skip, QDialogButtonBox.ButtonRole.DestructiveRole)

        later = buttons.addButton("Später", QDialogButtonBox.ButtonRole.RejectRole)
        later.clicked.connect(lambda: self._finish(UpdateChoice.LATER))
        layout.addWidget(buttons)

    def _finish(self, choice: UpdateChoice) -> None:
        self.choice = choice
        self.accept() if choice is UpdateChoice.INSTALL else self.reject()

    def _open_release_page(self) -> None:
        QDesktopServices.openUrl(QUrl(self.info.page_url))
        self._finish(UpdateChoice.LATER)
