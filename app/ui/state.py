"""Shared application state passed to every page.

Holds the persisted :class:`AppConfig` plus the currently validated model, and
emits Qt signals so pages stay in sync (e.g. selecting a model on the Models
page enables Start on the Transcribe page).
"""
from __future__ import annotations

from PySide6.QtCore import QObject, Signal

from app.config import AppConfig
from app.core.model_manager import ValidationResult


class AppState(QObject):
    modelChanged = Signal(object)     # ValidationResult | None
    configChanged = Signal()          # something in config changed (effort, theme…)

    def __init__(self, config: AppConfig):
        super().__init__()
        self.config = config
        self.model: ValidationResult | None = None

    def set_model(self, result: ValidationResult | None, path: str = "") -> None:
        self.model = result if (result and result.ok) else None
        if self.model:
            self.config.model_path = path
            if result.variant_key:
                self.config.model_variant = result.variant_key
            if result.compute_type:
                self.config.compute_type = result.compute_type
        self.modelChanged.emit(self.model)

    def has_model(self) -> bool:
        return self.model is not None and self.model.ok

    def notify_config(self) -> None:
        self.config.save()
        self.configChanged.emit()
