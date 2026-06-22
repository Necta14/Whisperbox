"""About page: version, hardware notes, and licensing."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget, QVBoxLayout
from qfluentwidgets import TitleLabel, SubtitleLabel, BodyLabel, CaptionLabel, CardWidget

from app import __app_name__, __version__
from app.i18n import t


def _card(title: str, body: str) -> CardWidget:
    card = CardWidget()
    lay = QVBoxLayout(card)
    lay.setContentsMargins(20, 16, 20, 16)
    lay.setSpacing(6)
    lay.addWidget(SubtitleLabel(title))
    label = BodyLabel(body)
    label.setWordWrap(True)
    label.setTextFormat(Qt.MarkdownText)
    lay.addWidget(label)
    return card


class AboutPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("AboutPage")

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(16)
        root.addWidget(TitleLabel(__app_name__))
        root.addWidget(CaptionLabel(t("about.tagline", version=__version__)))

        root.addWidget(_card(t("about.engines_title"), t("about.engines_body")))
        root.addWidget(_card(t("about.notes_title"), t("about.notes_body")))
        root.addWidget(_card(t("about.licensing_title"), t("about.licensing_body")))
        root.addStretch(1)
