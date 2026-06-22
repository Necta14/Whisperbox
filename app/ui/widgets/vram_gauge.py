"""Live VRAM / RAM gauge card.

Recomputes the memory estimate whenever the model, compute type, beam size or
device changes and colours itself green/amber/red. In GPU mode it warns past the
8 GB Iris Xe shared-VRAM ceiling; in CPU mode it shows a RAM estimate instead.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QVBoxLayout, QHBoxLayout
from qfluentwidgets import (
    CardWidget, StrongBodyLabel, CaptionLabel, ProgressBar, IconWidget, FluentIcon,
)

from app.core import vram_estimator
from app.core.model_catalog import ModelInfo
from app.i18n import t

_COLORS = {
    "ok":   QColor("#2ecc71"),
    "warn": QColor("#f0a020"),
    "over": QColor("#e03e3e"),
}


class VramGauge(CardWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._icon = IconWidget(FluentIcon.SPEED_HIGH, self)
        self._icon.setFixedSize(20, 20)
        self._title = StrongBodyLabel(t("vram.title"), self)
        self._headline = CaptionLabel(t("vram.select_model"), self)
        self._bar = ProgressBar(self)
        self._bar.setRange(0, 100)
        self._bar.setValue(0)
        self._detail = CaptionLabel("", self)
        self._detail.setWordWrap(True)
        self._detail.setTextColor(QColor("#888"), QColor("#999"))

        header = QHBoxLayout()
        header.setSpacing(8)
        header.addWidget(self._icon)
        header.addWidget(self._title)
        header.addStretch(1)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(6)
        lay.addLayout(header)
        lay.addWidget(self._headline)
        lay.addWidget(self._bar)
        lay.addWidget(self._detail)

    def update_estimate(self, model: ModelInfo | None, compute_type: str,
                        beam_size: int, is_gpu: bool) -> None:
        if model is None:
            self._headline.setText(t("vram.select_model"))
            self._detail.setText("")
            self._bar.setValue(0)
            return

        est = vram_estimator.estimate(model, compute_type, beam_size, is_gpu)
        pct = int(min(100.0, (est.total_gb / max(0.1, est.budget_gb)) * 100.0))
        self._bar.setValue(pct)
        color = _COLORS.get(est.level, _COLORS["ok"])
        self._bar.setCustomBarColor(color, color)
        self._headline.setText(est.headline)
        self._detail.setText(est.detail)
