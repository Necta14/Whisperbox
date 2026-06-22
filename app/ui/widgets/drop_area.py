"""Drag-and-drop (or click-to-browse) file selector card."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import QVBoxLayout, QFileDialog
from qfluentwidgets import CardWidget, StrongBodyLabel, CaptionLabel, IconWidget, FluentIcon

from app.core.audio_processing import MEDIA_EXTENSIONS, is_media_file
from app.i18n import t

_FILTER = (
    "Media files (*.mp4 *.mkv *.mov *.avi *.webm *.mp3 *.wav *.m4a *.flac *.aac *.ogg *.opus);;"
    "All files (*.*)"
)


class DropArea(CardWidget):
    fileSelected = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setCursor(Qt.PointingHandCursor)
        self._path: str = ""

        self._icon = IconWidget(FluentIcon.VIDEO, self)
        self._icon.setFixedSize(36, 36)
        self._title = StrongBodyLabel(t("transcribe.drop_title"), self)
        self._title.setAlignment(Qt.AlignCenter)
        self._hint = CaptionLabel(t("transcribe.drop_hint"), self)
        self._hint.setAlignment(Qt.AlignCenter)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 24, 20, 24)
        lay.setSpacing(8)
        lay.addWidget(self._icon, 0, Qt.AlignCenter)
        lay.addWidget(self._title)
        lay.addWidget(self._hint)

    # ---- selection ----------------------------------------------------
    @property
    def path(self) -> str:
        return self._path

    def _set_file(self, path: str) -> None:
        self._path = path
        self._title.setText(Path(path).name)
        self._hint.setText(str(Path(path).parent))
        self.fileSelected.emit(path)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._browse()
        super().mousePressEvent(event)

    def _browse(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Select media file", "", _FILTER)
        if path:
            self._set_file(path)

    # ---- drag & drop --------------------------------------------------
    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            urls = event.mimeData().urls()
            if urls and (is_media_file(urls[0].toLocalFile()) or True):
                event.acceptProposedAction()
                return
        event.ignore()

    def dropEvent(self, event: QDropEvent) -> None:
        urls = event.mimeData().urls()
        if not urls:
            return
        path = urls[0].toLocalFile()
        if path:
            self._set_file(path)
            event.acceptProposedAction()
