"""Transcribe page - the main workflow: pick file, options, run, watch, export."""
from __future__ import annotations

import os

from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout
from qfluentwidgets import (
    TitleLabel, CaptionLabel, BodyLabel, StrongBodyLabel, ComboBox, SwitchButton,
    PrimaryPushButton, PushButton, CardWidget, ProgressBar, FluentIcon,
    InfoBar, InfoBarPosition,
)

from app.core import model_catalog
from app.core.inference.base_engine import TranscriptionOptions
from app.core.model_catalog import FAMILY_ONNX
from app.core.transcription_service import TranscriptionRequest, TranscriptionWorker
from app.exporters.txt_exporter import STYLE_LABELS
from app.i18n import t
from app.ui.state import AppState
from app.ui.widgets.drop_area import DropArea
from app.ui.widgets.log_console import LogConsole
from app.ui.widgets.vram_gauge import VramGauge

# (code, display) — display for "auto" is localized at build time
LANGUAGES = [
    ("auto", None), ("ro", "Română"), ("en", "English"), ("fr", "Français"),
    ("de", "Deutsch"), ("es", "Español"), ("it", "Italiano"), ("pt", "Português"),
    ("ru", "Русский"), ("uk", "Українська"), ("pl", "Polski"), ("nl", "Nederlands"),
    ("tr", "Türkçe"), ("ar", "العربية"), ("zh", "中文"), ("ja", "日本語"),
    ("ko", "한국어"), ("hi", "हिन्दी"),
]


def _card() -> tuple[CardWidget, QVBoxLayout]:
    card = CardWidget()
    lay = QVBoxLayout(card)
    lay.setContentsMargins(20, 16, 20, 16)
    lay.setSpacing(10)
    return card, lay


class TranscribePage(QWidget):
    def __init__(self, state: AppState, parent=None):
        super().__init__(parent)
        self.setObjectName("TranscribePage")
        self.state = state
        self.cfg = state.config
        self.worker: TranscriptionWorker | None = None
        self._last_output_dir = ""

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(16)
        root.addWidget(TitleLabel(t("transcribe.title")))

        # ---- File ----------------------------------------------------
        self.drop = DropArea()
        self.drop.fileSelected.connect(lambda _p: self._update_ready())
        root.addWidget(self.drop)

        # ---- Options + VRAM (two columns) ----------------------------
        cols = QHBoxLayout()
        cols.setSpacing(16)

        opt_card, opt_lay = _card()
        opt_lay.addWidget(StrongBodyLabel(t("common.options")))
        self.lang_combo = ComboBox()
        for code, name in LANGUAGES:
            self.lang_combo.addItem(name or t("transcribe.auto_detect"), userData=code)
        self.style_combo = ComboBox()
        for key in STYLE_LABELS:
            self.style_combo.addItem(t(f"style.{key}"), userData=key)
        self.srt_switch = self._switch()
        self.vtt_switch = self._switch()
        self.translate_switch = self._switch()
        opt_lay.addLayout(self._row(t("transcribe.language"), self.lang_combo))
        opt_lay.addLayout(self._row(t("transcribe.text_style"), self.style_combo))
        opt_lay.addLayout(self._row(t("transcribe.optimized_srt"), self.srt_switch))
        opt_lay.addLayout(self._row(t("transcribe.also_vtt"), self.vtt_switch))
        opt_lay.addLayout(self._row(t("transcribe.translate_en"), self.translate_switch))
        self.model_label = BodyLabel(t("transcribe.model_none"))
        self.model_label.setWordWrap(True)
        opt_lay.addWidget(self.model_label)
        self.effort_label = CaptionLabel("")
        opt_lay.addWidget(self.effort_label)
        cols.addWidget(opt_card, 1)

        self.vram = VramGauge()
        cols.addWidget(self.vram, 1)
        root.addLayout(cols)

        # ---- Run controls --------------------------------------------
        run_row = QHBoxLayout()
        self.start_btn = PrimaryPushButton(FluentIcon.PLAY, t("transcribe.start"))
        self.start_btn.clicked.connect(self._start)
        self.cancel_btn = PushButton(FluentIcon.CANCEL, t("transcribe.cancel"))
        self.cancel_btn.clicked.connect(self._cancel)
        self.cancel_btn.setEnabled(False)
        self.open_btn = PushButton(FluentIcon.FOLDER, t("transcribe.open_output"))
        self.open_btn.clicked.connect(self._open_output)
        self.open_btn.setEnabled(False)
        run_row.addWidget(self.start_btn)
        run_row.addWidget(self.cancel_btn)
        run_row.addWidget(self.open_btn)
        run_row.addStretch(1)
        self.status_label = BodyLabel(t("transcribe.status_idle"))
        run_row.addWidget(self.status_label)
        root.addLayout(run_row)

        self.progress = ProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        root.addWidget(self.progress)

        # ---- Console -------------------------------------------------
        self.console = LogConsole()
        root.addWidget(self.console, 1)

        # ---- defaults + signals --------------------------------------
        self._load_defaults()
        self.lang_combo.currentIndexChanged.connect(self._on_lang)
        self.style_combo.currentIndexChanged.connect(self._on_style)
        self.srt_switch.checkedChanged.connect(self._on_srt)
        self.vtt_switch.checkedChanged.connect(self._on_vtt)
        self.translate_switch.checkedChanged.connect(self._on_translate)
        self.state.modelChanged.connect(self._on_model_changed)
        self.state.configChanged.connect(self._refresh)
        self._refresh()

    # ------------------------------------------------------------------
    def _switch(self) -> SwitchButton:
        sw = SwitchButton()
        sw.setOnText(t("common.on"))
        sw.setOffText(t("common.off"))
        return sw

    def _row(self, label: str, widget: QWidget) -> QHBoxLayout:
        row = QHBoxLayout()
        lbl = BodyLabel(label); lbl.setFixedWidth(150)
        row.addWidget(lbl); row.addWidget(widget, 1)
        return row

    def _load_defaults(self) -> None:
        self.lang_combo.setCurrentIndex(max(0, self.lang_combo.findData(self.cfg.language)))
        self.style_combo.setCurrentIndex(max(0, self.style_combo.findData(self.cfg.export_style)))
        self.srt_switch.setChecked(self.cfg.export_srt)
        self.vtt_switch.setChecked(self.cfg.export_vtt)
        self.translate_switch.setChecked(self.cfg.translate_to_en)

    # ---- option handlers ---------------------------------------------
    def _on_lang(self) -> None:
        self.cfg.language = self.lang_combo.currentData() or "auto"
        self.state.notify_config()

    def _on_style(self) -> None:
        self.cfg.export_style = self.style_combo.currentData() or "plain"
        self.state.notify_config()

    def _on_srt(self, checked: bool) -> None:
        self.cfg.export_srt = bool(checked)
        self.state.notify_config()

    def _on_vtt(self, checked: bool) -> None:
        self.cfg.export_vtt = bool(checked)
        self.state.notify_config()

    def _on_translate(self, checked: bool) -> None:
        self.cfg.translate_to_en = bool(checked)
        self.state.notify_config()

    def _on_model_changed(self, _model) -> None:
        self._refresh()

    def _refresh(self) -> None:
        if self.state.has_model():
            m = self.state.model
            summary = m.family_label \
                + (f" · {m.variant_key}" if m.variant_key else "") \
                + f" · {m.compute_type}"
            self.model_label.setText(t("transcribe.model_set", summary=summary))
        else:
            self.model_label.setText(t("transcribe.model_none"))
        device = t({"cpu": "common.cpu", "cuda": "common.cuda",
                    "directml": "common.directml"}.get(self.cfg.device, "common.cpu"))
        self.effort_label.setText(t("transcribe.effort", beam=self.cfg.beam_size,
                                    best_of=self.cfg.best_of, temp=self.cfg.temperature,
                                    device=device))
        self._update_vram()
        self._update_ready()

    def _update_vram(self) -> None:
        variant = model_catalog.get(self.cfg.model_variant)
        is_gpu = self.cfg.device != "cpu"   # cuda (NVIDIA) or directml (DX12 GPU)
        ct = self.state.model.compute_type if self.state.has_model() else self.cfg.compute_type
        self.vram.update_estimate(variant, ct, self.cfg.beam_size, is_gpu)

    def _update_ready(self) -> None:
        ready = bool(self.drop.path) and self.state.has_model() and (
            self.worker is None or not self.worker.isRunning())
        self.start_btn.setEnabled(ready)

    # ---- run ----------------------------------------------------------
    def _start(self) -> None:
        if not self.drop.path:
            InfoBar.warning(t("transcribe.no_file_title"), t("transcribe.no_file_body"),
                            position=InfoBarPosition.TOP, parent=self); return
        if not self.state.has_model():
            InfoBar.warning(t("transcribe.no_model_title"), t("transcribe.no_model_body"),
                            position=InfoBarPosition.TOP, parent=self); return

        m = self.state.model
        options = TranscriptionOptions(
            language=self.cfg.language,
            task="translate" if self.cfg.translate_to_en else "transcribe",
            beam_size=self.cfg.beam_size, temperature=self.cfg.temperature,
            best_of=self.cfg.best_of, vad_filter=self.cfg.vad_filter, word_timestamps=True,
        )
        request = TranscriptionRequest(
            input_path=self.drop.path, model_path=self.cfg.model_path,
            family=m.family, compute_type=m.compute_type or self.cfg.compute_type,
            device=self.cfg.device, cpu_threads=self.cfg.cpu_threads, options=options,
            export_style=self.cfg.export_style, export_srt=self.cfg.export_srt,
            export_vtt=self.cfg.export_vtt, output_dir=self.cfg.resolved_output_dir(),
        )

        self.console.clear_log()
        self.progress.setValue(0)
        self._set_running(True)

        self.worker = TranscriptionWorker(request)
        self.worker.sig_status.connect(self.status_label.setText)
        self.worker.sig_progress.connect(lambda f: self.progress.setValue(int(f * 100)))
        self.worker.sig_log.connect(self.console.append_line)
        self.worker.sig_segment.connect(lambda s: self.console.append_line(s.text.strip()))
        self.worker.sig_header.connect(self._on_header)
        self.worker.sig_finished.connect(self._on_finished)
        self.worker.sig_error.connect(self._on_error)
        self.worker.finished.connect(lambda: self._set_running(False))
        self.worker.start()

    def _cancel(self) -> None:
        if self.worker and self.worker.isRunning():
            self.worker.cancel()

    def _set_running(self, running: bool) -> None:
        self.cancel_btn.setEnabled(running)
        self.start_btn.setEnabled(not running)
        self.drop.setEnabled(not running)
        if not running:
            self._update_ready()

    def _on_header(self, header) -> None:
        self.console.append_line(t("transcribe.detected_language",
                                   lang=header.language,
                                   prob=f"{header.language_probability:.0%}",
                                   dur=f"{header.duration:.1f}"))

    def _on_finished(self, result: dict) -> None:
        outs = result.get("outputs", [])
        self._last_output_dir = os.path.dirname(outs[0]) if outs else ""
        self.open_btn.setEnabled(bool(self._last_output_dir))
        self.progress.setValue(100)
        InfoBar.success(
            t("transcribe.done_title"),
            f"{result.get('segments', 0)} segments · {result.get('elapsed', 0):.1f}s · "
            f"{result.get('provider', '')}\n" + "\n".join(os.path.basename(o) for o in outs),
            duration=6000, position=InfoBarPosition.TOP, parent=self)

    def _on_error(self, message: str) -> None:
        self.status_label.setText(t("transcribe.status_error"))
        InfoBar.error(t("transcribe.failed_title"), message, duration=8000,
                      position=InfoBarPosition.TOP, parent=self)

    def _open_output(self) -> None:
        if self._last_output_dir and os.path.isdir(self._last_output_dir):
            os.startfile(self._last_output_dir)  # noqa: S606 - Windows shell open
