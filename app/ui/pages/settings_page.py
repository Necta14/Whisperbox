"""Settings page: language, effort, engine device, appearance, output."""
from __future__ import annotations

from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QFileDialog
from qfluentwidgets import (
    TitleLabel, CaptionLabel, BodyLabel, StrongBodyLabel, ComboBox, SpinBox,
    DoubleSpinBox, SwitchButton, PushButton, LineEdit, CardWidget, FluentIcon,
    InfoBar, InfoBarPosition,
)

from app.config import EFFORT_PRESETS
from app.core.inference import engine_factory
from app.i18n import AVAILABLE, t
from app.ui.state import AppState

# (config value, locale key) for combos whose stored value must stay stable
_THEMES = [("System", "common.system"), ("Light", "common.light"), ("Dark", "common.dark")]
_PRESETS = [("Fast", "settings.preset_fast"), ("Balanced", "settings.preset_balanced"),
            ("Accurate", "settings.preset_accurate"), ("Custom", "settings.preset_custom")]
_DEVICES = [("cpu", "common.cpu"), ("cuda", "common.cuda"), ("directml", "common.directml")]


def _card(title: str) -> tuple[CardWidget, QVBoxLayout]:
    card = CardWidget()
    lay = QVBoxLayout(card)
    lay.setContentsMargins(20, 16, 20, 16)
    lay.setSpacing(10)
    lay.addWidget(StrongBodyLabel(title))
    return card, lay


class SettingsPage(QWidget):
    def __init__(self, state: AppState, parent=None):
        super().__init__(parent)
        self.setObjectName("SettingsPage")
        self.state = state
        self.cfg = state.config

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(16)
        root.addWidget(TitleLabel(t("settings.title")))

        # ---- Effort ---------------------------------------------------
        eff_card, eff_lay = _card(t("settings.effort"))
        self.preset_combo = ComboBox()
        for value, key in _PRESETS:
            self.preset_combo.addItem(t(key), userData=value)
        self.beam_spin = SpinBox(); self.beam_spin.setRange(1, 10)
        self.bestof_spin = SpinBox(); self.bestof_spin.setRange(1, 10)
        self.temp_spin = DoubleSpinBox(); self.temp_spin.setRange(0.0, 1.0)
        self.temp_spin.setSingleStep(0.1); self.temp_spin.setDecimals(1)
        eff_lay.addLayout(self._row(t("settings.preset"), self.preset_combo))
        eff_lay.addLayout(self._row(t("settings.beam"), self.beam_spin))
        eff_lay.addLayout(self._row(t("settings.best_of"), self.bestof_spin))
        eff_lay.addLayout(self._row(t("settings.temperature"), self.temp_spin))
        eff_lay.addWidget(CaptionLabel(t("settings.effort_caption")))
        root.addWidget(eff_card)

        # ---- Acceleration --------------------------------------------
        dev_card, dev_lay = _card(t("settings.acceleration"))
        self.device_combo = ComboBox()
        for value, key in _DEVICES:
            self.device_combo.addItem(t(key), userData=value)
        dev_lay.addLayout(self._row(t("settings.device"), self.device_combo))
        self.vad_switch = SwitchButton()
        self.vad_switch.setOnText(t("common.on")); self.vad_switch.setOffText(t("common.off"))
        dev_lay.addLayout(self._row(t("settings.vad"), self.vad_switch))
        self.threads_spin = SpinBox(); self.threads_spin.setRange(0, 32)
        dev_lay.addLayout(self._row(t("settings.cpu_threads"), self.threads_spin))
        dev_lay.addWidget(CaptionLabel(t("settings.cpu_threads_caption")))
        dev_lay.addWidget(CaptionLabel(t("settings.cuda_caption")))
        providers = ", ".join(engine_factory.available_providers()) or "none"
        dml = t("settings.dml_available") if engine_factory.directml_available() \
            else t("settings.dml_unavailable")
        dev_lay.addWidget(CaptionLabel(t("settings.providers_caption", providers=providers, dml=dml)))
        root.addWidget(dev_card)

        # ---- Appearance ----------------------------------------------
        ap_card, ap_lay = _card(t("settings.appearance"))
        self.lang_combo = ComboBox()
        self.lang_combo.addItem(t("common.system"), userData="system")
        for code, name in AVAILABLE.items():
            self.lang_combo.addItem(name, userData=code)
        ap_lay.addLayout(self._row(t("settings.app_language"), self.lang_combo))
        self.theme_combo = ComboBox()
        for value, key in _THEMES:
            self.theme_combo.addItem(t(key), userData=value)
        ap_lay.addLayout(self._row(t("settings.theme"), self.theme_combo))
        self.mica_switch = SwitchButton()
        self.mica_switch.setOnText(t("common.on")); self.mica_switch.setOffText(t("common.off"))
        ap_lay.addLayout(self._row(t("settings.mica"), self.mica_switch))
        root.addWidget(ap_card)

        # ---- Output ---------------------------------------------------
        out_card, out_lay = _card(t("settings.output"))
        self.out_edit = LineEdit(); self.out_edit.setReadOnly(True)
        out_btn = PushButton(FluentIcon.FOLDER, t("common.change"))
        out_btn.clicked.connect(self._choose_output)
        orow = QHBoxLayout(); orow.addWidget(self.out_edit, 1); orow.addWidget(out_btn)
        out_lay.addLayout(orow)
        root.addWidget(out_card)
        root.addStretch(1)

        self._load_from_config()
        self._connect()

    # ------------------------------------------------------------------
    def _row(self, label: str, widget: QWidget) -> QHBoxLayout:
        row = QHBoxLayout()
        lbl = BodyLabel(label); lbl.setFixedWidth(190)
        row.addWidget(lbl); row.addWidget(widget); row.addStretch(1)
        return row

    def _load_from_config(self) -> None:
        c = self.cfg
        i = self.preset_combo.findData(c.effort_preset if c.effort_preset in
                                       ("Fast", "Balanced", "Accurate") else "Custom")
        self.preset_combo.setCurrentIndex(max(0, i))
        self.beam_spin.setValue(c.beam_size)
        self.bestof_spin.setValue(c.best_of)
        self.temp_spin.setValue(c.temperature)
        self.device_combo.setCurrentIndex(max(0, self.device_combo.findData(c.device)))
        self.vad_switch.setChecked(c.vad_filter)
        self.threads_spin.setValue(c.cpu_threads)
        self.lang_combo.setCurrentIndex(max(0, self.lang_combo.findData(c.ui_language)))
        self.theme_combo.setCurrentIndex(max(0, self.theme_combo.findData(c.theme)))
        self.mica_switch.setChecked(c.mica_enabled)
        self.out_edit.setText(c.resolved_output_dir())

    def _connect(self) -> None:
        self.preset_combo.currentIndexChanged.connect(self._apply_preset)
        for sp in (self.beam_spin, self.bestof_spin):
            sp.valueChanged.connect(self._on_effort_edited)
        self.temp_spin.valueChanged.connect(self._on_effort_edited)
        self.device_combo.currentIndexChanged.connect(self._on_device)
        self.vad_switch.checkedChanged.connect(self._on_vad)
        self.threads_spin.valueChanged.connect(self._on_threads)
        self.lang_combo.currentIndexChanged.connect(self._on_language)
        self.theme_combo.currentIndexChanged.connect(self._on_theme)
        self.mica_switch.checkedChanged.connect(self._on_mica)

    # ---- handlers -----------------------------------------------------
    def _apply_preset(self) -> None:
        name = self.preset_combo.currentData()
        preset = EFFORT_PRESETS.get(name)
        if not preset:
            self.cfg.effort_preset = "Custom"
            self.state.notify_config()
            return
        self.cfg.effort_preset = name
        for sp in (self.beam_spin, self.bestof_spin, self.temp_spin):
            sp.blockSignals(True)
        self.beam_spin.setValue(preset["beam_size"])
        self.bestof_spin.setValue(preset["best_of"])
        self.temp_spin.setValue(preset["temperature"])
        for sp in (self.beam_spin, self.bestof_spin, self.temp_spin):
            sp.blockSignals(False)
        self._save_effort()

    def _on_effort_edited(self) -> None:
        self.preset_combo.blockSignals(True)
        self.preset_combo.setCurrentIndex(max(0, self.preset_combo.findData("Custom")))
        self.preset_combo.blockSignals(False)
        self.cfg.effort_preset = "Custom"
        self._save_effort()

    def _save_effort(self) -> None:
        self.cfg.beam_size = self.beam_spin.value()
        self.cfg.best_of = self.bestof_spin.value()
        self.cfg.temperature = round(self.temp_spin.value(), 2)
        self.state.notify_config()

    def _on_device(self) -> None:
        self.cfg.device = self.device_combo.currentData() or "cpu"
        self.state.notify_config()

    def _on_vad(self, checked: bool) -> None:
        self.cfg.vad_filter = bool(checked)
        self.state.notify_config()

    def _on_threads(self, value: int) -> None:
        self.cfg.cpu_threads = int(value)
        self.state.notify_config()

    def _on_language(self) -> None:
        self.cfg.ui_language = self.lang_combo.currentData() or "system"
        self.state.notify_config()
        InfoBar.success(t("settings.lang_restart_title"), t("settings.lang_restart_body"),
                        duration=5000, position=InfoBarPosition.TOP, parent=self)

    def _on_theme(self) -> None:
        self.cfg.theme = self.theme_combo.currentData() or "System"
        self.state.notify_config()

    def _on_mica(self, checked: bool) -> None:
        self.cfg.mica_enabled = bool(checked)
        self.state.notify_config()

    def _choose_output(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, t("settings.output_dialog"),
                                                  self.cfg.resolved_output_dir())
        if folder:
            self.cfg.output_dir = folder
            self.out_edit.setText(folder)
            self.state.notify_config()
