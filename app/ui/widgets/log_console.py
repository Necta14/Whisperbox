"""Simple read-only log/preview console."""
from __future__ import annotations

from PySide6.QtGui import QFont
from qfluentwidgets import TextEdit


class LogConsole(TextEdit):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        font = QFont("Cascadia Mono, Consolas, monospace")
        font.setStyleHint(QFont.Monospace)
        font.setPointSize(9)
        self.setFont(font)
        self.setPlaceholderText("Logs and live transcript will appear here…")

    def append_line(self, text: str) -> None:
        self.append(text)
        sb = self.verticalScrollBar()
        sb.setValue(sb.maximum())

    def clear_log(self) -> None:
        self.clear()
