"""Dialog zum Anzeigen eines mitgelieferten Markdown-Dokuments."""

from typing import Optional

from PySide6.QtWidgets import QDialog, QDialogButtonBox, QTextBrowser, QVBoxLayout, QWidget

from utils.resources import read_resource_text


class DocumentDialog(QDialog):
    """Zeigt eine Markdown-Datei aus resources/ an (z. B. Anforderungen und Risiken)."""

    def __init__(self, title: str, resource_name: str, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(720, 640)

        layout = QVBoxLayout(self)

        browser = QTextBrowser()
        browser.setOpenExternalLinks(True)
        try:
            browser.setMarkdown(read_resource_text(resource_name))
        except OSError as e:
            browser.setPlainText(f"Das Dokument konnte nicht geladen werden: {e}")
        layout.addWidget(browser)

        buttons = QDialogButtonBox()
        close = buttons.addButton("Schließen", QDialogButtonBox.ButtonRole.RejectRole)
        close.clicked.connect(self.reject)
        layout.addWidget(buttons)
