"""Models page: map/select a local model folder, validate it, optionally fetch it."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QFileDialog
from qfluentwidgets import (
    TitleLabel, BodyLabel, CaptionLabel, StrongBodyLabel,
    ComboBox, LineEdit, PushButton, PrimaryPushButton, CardWidget, FluentIcon,
    InfoBar, InfoBarPosition, IndeterminateProgressBar,
)

from app.core import model_catalog, model_manager
from app.core.model_catalog import FAMILY_FASTER, FAMILY_ONNX
from app.i18n import t
from app.ui.state import AppState
from app.utils import paths


class _DownloadWorker(QThread):
    progress = Signal(str)
    done = Signal(str)
    failed = Signal(str)

    def __init__(self, variant_key: str, parent=None):
        super().__init__(parent)
        self.variant_key = variant_key

    def run(self) -> None:
        try:
            dest = model_manager.download_faster_whisper(
                self.variant_key, progress=lambda m: self.progress.emit(m))
            self.done.emit(str(dest))
        except Exception as exc:
            self.failed.emit(str(exc))


def _card(title: str) -> tuple[CardWidget, QVBoxLayout]:
    card = CardWidget()
    lay = QVBoxLayout(card)
    lay.setContentsMargins(20, 16, 20, 16)
    lay.setSpacing(10)
    lay.addWidget(StrongBodyLabel(title))
    return card, lay


class ModelsPage(QWidget):
    def __init__(self, state: AppState, parent=None):
        super().__init__(parent)
        self.setObjectName("ModelsPage")
        self.state = state
        self.cfg = state.config
        self._worker: _DownloadWorker | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(16)
        root.addWidget(TitleLabel(t("models.title")))
        root.addWidget(CaptionLabel(t("models.subtitle")))

        # ---- Variant mapping card ------------------------------------
        map_card, map_lay = _card(t("models.variant"))
        self.family_combo = ComboBox()
        for fam in (FAMILY_FASTER, FAMILY_ONNX):
            self.family_combo.addItem(model_catalog.FAMILY_LABELS[fam], userData=fam)
        self.variant_combo = ComboBox()
        for m in model_catalog.all_variants():
            self.variant_combo.addItem(m.display, userData=m.key)
        self.compute_combo = ComboBox()

        map_lay.addLayout(self._row(t("models.engine_format"), self.family_combo))
        map_lay.addLayout(self._row(t("models.official_variant"), self.variant_combo))
        map_lay.addLayout(self._row(t("models.compute_type"), self.compute_combo))
        root.addWidget(map_card)

        # ---- Folder card ---------------------------------------------
        folder_card, folder_lay = _card(t("models.folder"))
        self.path_edit = LineEdit()
        self.path_edit.setReadOnly(True)
        self.path_edit.setPlaceholderText(t("models.no_folder"))
        browse_btn = PushButton(FluentIcon.FOLDER, t("common.browse"))
        browse_btn.clicked.connect(self._browse)
        prow = QHBoxLayout()
        prow.addWidget(self.path_edit, 1)
        prow.addWidget(browse_btn)
        folder_lay.addLayout(prow)
        self.status_label = BodyLabel(t("models.select_to_validate"))
        self.status_label.setWordWrap(True)
        folder_lay.addWidget(self.status_label)
        root.addWidget(folder_card)

        # ---- Helpers card --------------------------------------------
        help_card, help_lay = _card(t("models.get_optional"))
        help_lay.addWidget(CaptionLabel(t("models.get_caption")))
        btn_row = QHBoxLayout()
        self.download_btn = PrimaryPushButton(FluentIcon.DOWNLOAD, t("models.download_btn"))
        self.download_btn.clicked.connect(self._download)
        self.export_hint = PushButton(FluentIcon.INFO, t("models.export_hint_btn"))
        self.export_hint.clicked.connect(self._show_export_hint)
        btn_row.addWidget(self.download_btn)
        btn_row.addWidget(self.export_hint)
        btn_row.addStretch(1)
        help_lay.addLayout(btn_row)
        self.progress = IndeterminateProgressBar(self)
        self.progress.setVisible(False)
        help_lay.addWidget(self.progress)
        root.addWidget(help_card)
        root.addStretch(1)

        # ---- wire defaults + signals ---------------------------------
        self._select_family(self.cfg.engine)
        self._select_variant(self.cfg.model_variant)
        self.family_combo.currentIndexChanged.connect(self._on_family_changed)
        self.variant_combo.currentIndexChanged.connect(self._on_meta_changed)
        self.compute_combo.currentIndexChanged.connect(self._on_meta_changed)
        if self.cfg.model_path and Path(self.cfg.model_path).is_dir():
            self.path_edit.setText(self.cfg.model_path)
            self._validate(self.cfg.model_path)

    # ------------------------------------------------------------------
    def _row(self, label: str, widget: QWidget) -> QHBoxLayout:
        row = QHBoxLayout()
        lbl = BodyLabel(label)
        lbl.setFixedWidth(150)
        row.addWidget(lbl)
        row.addWidget(widget, 1)
        return row

    def _current_family(self) -> str:
        return self.family_combo.currentData() or FAMILY_FASTER

    def _refresh_compute_types(self) -> None:
        fam = self._current_family()
        self.compute_combo.blockSignals(True)
        self.compute_combo.clear()
        for ct in model_catalog.COMPUTE_TYPES[fam]:
            self.compute_combo.addItem(ct, userData=ct)
        idx = max(0, self.compute_combo.findData(self.cfg.compute_type))
        self.compute_combo.setCurrentIndex(idx)
        self.compute_combo.blockSignals(False)

    def _select_family(self, family: str) -> None:
        i = self.family_combo.findData(family)
        self.family_combo.setCurrentIndex(i if i >= 0 else 0)
        self._refresh_compute_types()

    def _select_variant(self, key: str) -> None:
        i = self.variant_combo.findData(key)
        if i >= 0:
            self.variant_combo.setCurrentIndex(i)

    # ------------------------------------------------------------------
    def _on_family_changed(self) -> None:
        self.cfg.engine = self._current_family()
        self._refresh_compute_types()
        self._on_meta_changed()
        if self.path_edit.text():
            self._validate(self.path_edit.text())

    def _on_meta_changed(self) -> None:
        self.cfg.engine = self._current_family()
        self.cfg.model_variant = self.variant_combo.currentData() or self.cfg.model_variant
        self.cfg.compute_type = self.compute_combo.currentData() or self.cfg.compute_type
        self.state.notify_config()

    def _browse(self) -> None:
        start = self.cfg.model_path or str(paths.MODELS_DIR)
        folder = QFileDialog.getExistingDirectory(self, t("models.browse_dialog"), start)
        if folder:
            self.path_edit.setText(folder)
            self._validate(folder)

    def _validate(self, folder: str) -> None:
        result = model_manager.validate(folder, expected_family=self._current_family())
        self.status_label.setText("\n".join(result.messages))
        if result.ok:
            if result.compute_type:
                j = self.compute_combo.findData(result.compute_type)
                if j >= 0:
                    self.compute_combo.setCurrentIndex(j)
            if result.variant_key:
                self._select_variant(result.variant_key)
            self.state.set_model(result, folder)
            InfoBar.success(t("models.ready_title"), result.messages[-1], duration=4000,
                            position=InfoBarPosition.TOP, parent=self)
        else:
            self.state.set_model(None)
            InfoBar.warning(t("models.invalid_title"),
                            result.messages[-1] if result.messages else "",
                            duration=5000, position=InfoBarPosition.TOP, parent=self)

    # ---- download / export -------------------------------------------
    def _download(self) -> None:
        if self._current_family() != FAMILY_FASTER:
            InfoBar.warning(t("models.fw_only_title"), t("models.fw_only_body"), duration=5000,
                            position=InfoBarPosition.TOP, parent=self)
            return
        key = self.variant_combo.currentData()
        self.download_btn.setEnabled(False)
        self.progress.setVisible(True)
        self.status_label.setText(t("models.downloading", key=key))
        self._worker = _DownloadWorker(key)
        self._worker.progress.connect(self.status_label.setText)
        self._worker.done.connect(self._download_done)
        self._worker.failed.connect(self._download_failed)
        self._worker.start()

    def _download_done(self, path: str) -> None:
        self.progress.setVisible(False)
        self.download_btn.setEnabled(True)
        self.path_edit.setText(path)
        self._validate(path)

    def _download_failed(self, msg: str) -> None:
        self.progress.setVisible(False)
        self.download_btn.setEnabled(True)
        InfoBar.error(t("models.dl_failed_title"), msg, duration=6000,
                      position=InfoBarPosition.TOP, parent=self)

    def _show_export_hint(self) -> None:
        InfoBar.info(t("models.export_title"), t("models.export_body"),
                     duration=9000, position=InfoBarPosition.TOP, parent=self)
