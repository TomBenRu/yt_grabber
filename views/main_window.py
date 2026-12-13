"""Main Window GUI für YouTube Grabber."""

from typing import Optional

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QProgressDialog,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from models.video_info import VideoInfo
from services.updater import UpdateInfo, UpdateManager, can_install_updates
from version import __version__
from viewmodels.main_viewmodel import MainViewModel
from views.document_dialog import DocumentDialog
from views.download_item_widget import DownloadItemWidget
from views.settings_dialog import SettingsDialog
from views.update_dialog import UpdateChoice, UpdateDialog

# Verzögerung der automatischen Update-Prüfung nach dem Start (Millisekunden)
UPDATE_CHECK_DELAY_MS = 3000
# Dokument in resources/, das unter Hilfe → Anforderungen und Risiken angezeigt wird
REQUIREMENTS_DOCUMENT = "anforderungen_und_risiken.md"


class MainWindow(QMainWindow):
    """Hauptfenster der YouTube Grabber Anwendung."""

    def __init__(self):
        """Initialisiert das Hauptfenster."""
        super().__init__()

        self.view_model = MainViewModel()
        self._update_progress: Optional[QProgressDialog] = None

        self.setWindowTitle(f"YouTube Grabber {__version__}")
        self.setMinimumSize(800, 600)

        self._setup_menu()
        self._setup_ui()
        self._connect_signals()
        self._connect_update_signals()

        # Automatische Update-Prüfung nur in der gebauten exe
        if can_install_updates():
            QTimer.singleShot(UPDATE_CHECK_DELAY_MS, lambda: self.update_manager.check(manual=False))

    @property
    def update_manager(self) -> UpdateManager:
        return self.view_model.update_manager

    def _setup_menu(self) -> None:
        """Richtet die Menüleiste ein."""
        extras_menu = self.menuBar().addMenu("&Extras")

        settings_action = QAction("&Einstellungen…", self)
        settings_action.setShortcut(QKeySequence("Ctrl+,"))
        settings_action.triggered.connect(self._on_settings_clicked)
        extras_menu.addAction(settings_action)

        help_menu = self.menuBar().addMenu("&Hilfe")

        requirements_action = QAction("&Anforderungen und Risiken…", self)
        requirements_action.triggered.connect(self._on_requirements_clicked)
        help_menu.addAction(requirements_action)

        update_action = QAction("Nach &Updates suchen…", self)
        update_action.triggered.connect(lambda: self.update_manager.check(manual=True))
        help_menu.addAction(update_action)

        help_menu.addSeparator()

        about_action = QAction("Ü&ber YouTube Grabber…", self)
        about_action.triggered.connect(self._on_about_clicked)
        help_menu.addAction(about_action)

    def _setup_ui(self) -> None:
        """Richtet die UI-Komponenten ein."""
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        main_layout = QVBoxLayout(central_widget)

        # Eingabebereich (Top)
        input_layout = self._create_input_section()
        main_layout.addLayout(input_layout)

        # Download-Warteschlange (Middle - Hauptbereich)
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.download_list = QListWidget()
        scroll_area.setWidget(self.download_list)
        main_layout.addWidget(scroll_area)

        # Statusleiste (Bottom)
        status_layout = self._create_status_bar()
        main_layout.addLayout(status_layout)

    def _create_input_section(self) -> QHBoxLayout:
        """Erstellt den Eingabebereich."""
        layout = QHBoxLayout()

        # URL-Eingabe
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("YouTube-URL eingeben...")
        self.url_input.returnPressed.connect(self._on_add_clicked)

        # Qualitätsauswahl
        self.quality_combo = QComboBox()
        self.quality_combo.addItems(["best", "1080p", "720p", "480p", "360p", "audio"])
        self.quality_combo.setCurrentText("best")

        # Download-Button
        self.add_button = QPushButton("Download hinzufügen")
        self.add_button.clicked.connect(self._on_add_clicked)

        layout.addWidget(QLabel("URL:"))
        layout.addWidget(self.url_input, 1)
        layout.addWidget(QLabel("Qualität:"))
        layout.addWidget(self.quality_combo)
        layout.addWidget(self.add_button)

        return layout

    def _create_status_bar(self) -> QHBoxLayout:
        """Erstellt die Statusleiste."""
        layout = QHBoxLayout()

        self.status_label = QLabel("Bereit")
        self.progress_label = QLabel("0 von 0 abgeschlossen")

        layout.addWidget(self.status_label)
        layout.addStretch()
        layout.addWidget(self.progress_label)

        return layout

    def _connect_signals(self) -> None:
        """Verbindet die ViewModel-Signale mit Slots."""
        self.view_model.download_added.connect(self._on_download_added)
        self.view_model.metadata_updated.connect(self._on_metadata_updated)
        self.view_model.progress_updated.connect(self._on_progress_updated)
        self.view_model.status_changed.connect(self._on_status_changed)
        self.view_model.download_completed.connect(self._on_download_completed)
        self.view_model.download_error.connect(self._on_download_error)

    def _on_add_clicked(self) -> None:
        """Wird aufgerufen wenn der Hinzufügen-Button geklickt wird."""
        url = self.url_input.text().strip()

        if not url:
            QMessageBox.warning(self, "Fehler", "Bitte geben Sie eine YouTube-URL ein.")
            return

        quality = self.quality_combo.currentText()
        self.view_model.add_download(url, quality)

        # URL-Eingabe leeren
        self.url_input.clear()
        self.status_label.setText("Download wird gestartet...")

    # ----------------------------------------------------------------- Updates

    def _connect_update_signals(self) -> None:
        """Verbindet die Update-Signale (Slots laufen im GUI-Thread)."""
        self.update_manager.update_available.connect(self._on_update_available)
        self.update_manager.no_update.connect(self._on_no_update)
        self.update_manager.check_failed.connect(self._on_update_check_failed)
        self.update_manager.download_progress.connect(self._on_update_progress)
        self.update_manager.update_ready.connect(self._on_update_ready)
        self.update_manager.update_failed.connect(self._on_update_failed)
        self.update_manager.update_cancelled.connect(self._close_update_progress)

    def _on_update_available(self, info: UpdateInfo, manual: bool) -> None:
        """Zeigt den Update-Dialog (bei automatischer Prüfung nicht für übersprungene Versionen)."""
        if not manual and info.version == self.view_model.skipped_update_version:
            return

        dialog = UpdateDialog(
            info, can_install_updates(), self.view_model.get_active_count(), self
        )
        dialog.exec()

        if dialog.choice is UpdateChoice.SKIP:
            self.view_model.skip_update_version(info.version)
        elif dialog.choice is UpdateChoice.INSTALL:
            self._start_update_download(info)

    def _on_no_update(self, manual: bool) -> None:
        if manual:
            QMessageBox.information(
                self, "Keine Updates", f"Sie verwenden die neueste Version ({__version__})."
            )

    def _on_update_check_failed(self, error: str, manual: bool) -> None:
        # Bei der automatischen Prüfung still bleiben – die App funktioniert ja weiter
        if manual:
            QMessageBox.warning(self, "Update-Prüfung fehlgeschlagen", error)

    def _start_update_download(self, info: UpdateInfo) -> None:
        progress = QProgressDialog(f"Lade Version {info.version} herunter…", "Abbrechen", 0, 0, self)
        progress.setWindowTitle("Update")
        progress.setMinimumDuration(0)
        progress.setAutoClose(False)
        progress.setAutoReset(False)
        progress.canceled.connect(self.update_manager.cancel_download)
        progress.show()
        self._update_progress = progress
        self.update_manager.download(info)

    def _on_update_progress(self, done: int, total: int) -> None:
        if self._update_progress is None:
            return
        if total > 0:
            # In KB rechnen, damit große Dateien nicht den int-Bereich des Dialogs sprengen
            self._update_progress.setMaximum(total // 1024)
            self._update_progress.setValue(done // 1024)

    def _close_update_progress(self) -> None:
        if self._update_progress is not None:
            # close() löst sonst "canceled" aus
            self._update_progress.canceled.disconnect()
            self._update_progress.close()
            self._update_progress = None

    def _on_update_ready(self, new_dir: str) -> None:
        """Download fertig: laufende Downloads abbrechen, Installer starten, App beenden."""
        self._close_update_progress()
        if self.update_manager.is_cancelled:
            return  # im letzten Moment abgebrochen – kein Neustart
        self.view_model.cancel_active_downloads()
        try:
            self.update_manager.install_and_quit(new_dir)
        except OSError as e:
            QMessageBox.warning(self, "Update fehlgeschlagen", f"Installer konnte nicht starten: {e}")
            return
        QApplication.quit()

    def _on_update_failed(self, error: str) -> None:
        self._close_update_progress()
        QMessageBox.warning(self, "Update fehlgeschlagen", error)

    def _on_requirements_clicked(self) -> None:
        DocumentDialog("Anforderungen und Risiken", REQUIREMENTS_DOCUMENT, self).exec()

    def _on_about_clicked(self) -> None:
        QMessageBox.about(
            self,
            "Über YouTube Grabber",
            f"<b>YouTube Grabber</b> {__version__}<br><br>"
            "YouTube-Downloader auf Basis von yt-dlp und PySide6.<br>"
            '<a href="https://github.com/TomBenRu/yt_grabber">github.com/TomBenRu/yt_grabber</a>',
        )

    # ------------------------------------------------------------- Einstellungen

    def _on_settings_clicked(self) -> None:
        """Öffnet den Einstellungsdialog und übernimmt die Änderungen."""
        dialog = SettingsDialog(
            self.view_model.cookie_browser, self.view_model.cookie_profile, self
        )
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.view_model.set_cookie_settings(
                dialog.selected_cookie_browser(), dialog.selected_cookie_profile()
            )
            self.status_label.setText("Einstellungen gespeichert")

    def _on_download_added(self, task_id: str, video_info: VideoInfo) -> None:
        """Wird aufgerufen wenn ein Download zur Warteschlange hinzugefügt wurde."""
        # Erstelle Widget für Download-Item
        item_widget = DownloadItemWidget(task_id, video_info, self.view_model)
        item_widget.cancel_clicked.connect(self._on_cancel_clicked)
        item_widget.remove_clicked.connect(self._on_remove_clicked)

        # Füge zur Liste hinzu
        item = QListWidgetItem()
        item.setSizeHint(item_widget.sizeHint())
        self.download_list.addItem(item)
        self.download_list.setItemWidget(item, item_widget)

        self._update_status()

    def _on_metadata_updated(self, task_id: str, video_info: VideoInfo) -> None:
        """Wird aufgerufen wenn Metadaten eines Downloads aktualisiert wurden."""
        self._update_item_widget(task_id, lambda w: w.update_metadata(video_info))

    def _on_progress_updated(self, task_id: str, progress: float, speed: float) -> None:
        """Wird aufgerufen wenn sich der Fortschritt ändert."""
        self._update_item_widget(task_id, lambda w: w.update_progress(progress, speed))

    def _on_status_changed(self, task_id: str, status: str) -> None:
        """Wird aufgerufen wenn sich der Status ändert."""
        self._update_item_widget(task_id, lambda w: w.update_status(status))
        self._update_status()

    def _on_download_completed(self, task_id: str, metadata: dict) -> None:
        """Wird aufgerufen wenn ein Download abgeschlossen wurde."""
        self._update_item_widget(task_id, lambda w: w.update_completed())
        self._update_status()
        QMessageBox.information(self, "Download abgeschlossen", "Das Video wurde erfolgreich heruntergeladen.")

    def _on_download_error(self, task_id: str, error: str) -> None:
        """Wird aufgerufen wenn ein Fehler aufgetreten ist."""
        self._update_item_widget(task_id, lambda w: w.update_error(error))
        self._update_status()
        QMessageBox.warning(self, "Download-Fehler", error)

    def _on_cancel_clicked(self, task_id: str) -> None:
        """Wird aufgerufen wenn der Abbrechen-Button geklickt wird."""
        self.view_model.cancel_download(task_id)

    def _on_remove_clicked(self, task_id: str) -> None:
        """Wird aufgerufen wenn der Entfernen-Button geklickt wird."""
        # Finde und entferne das Item
        for i in range(self.download_list.count()):
            item = self.download_list.item(i)
            widget = self.download_list.itemWidget(item)
            if widget and widget.task_id == task_id:
                self.download_list.takeItem(i)
                break

        self.view_model.remove_download(task_id)
        self._update_status()

    def _update_item_widget(self, task_id: str, update_func) -> None:
        """Aktualisiert ein bestimmtes Download-Item-Widget."""
        for i in range(self.download_list.count()):
            item = self.download_list.item(i)
            widget = self.download_list.itemWidget(item)
            if widget and widget.task_id == task_id:
                update_func(widget)
                break

    def _update_status(self) -> None:
        """Aktualisiert die Statusanzeige."""
        active = self.view_model.get_active_count()
        completed = self.view_model.get_completed_count()
        total = len(self.view_model.downloads)

        if active > 0:
            self.status_label.setText(f"{active} Download(s) aktiv...")
        else:
            self.status_label.setText("Bereit")

        self.progress_label.setText(f"{completed} von {total} abgeschlossen")
