"""Background transcription orchestration.

A ``QThread`` worker runs the full pipeline off the UI thread:

    extract audio (FFmpeg) -> load engine -> stream segments -> export files

and reports progress through Qt signals so the window stays responsive and can
show live partial text. The run is cancellable between segments.
"""
from __future__ import annotations

import time
import traceback
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import QThread, Signal

from app.core import audio_processing
from app.core.inference import engine_factory
from app.core.inference.base_engine import Segment, TranscriptionOptions
from app.exporters.base_exporter import TranscriptDocument
from app.exporters.srt_exporter import SrtExporter
from app.exporters.srt_segmenter import SrtOptions
from app.exporters.txt_exporter import TxtExporter
from app.exporters.vtt_exporter import VttExporter
from app.i18n import t
from app.utils import paths
from app.utils.logging_setup import get_logger

log = get_logger("service")


@dataclass
class TranscriptionRequest:
    input_path: str
    model_path: str
    family: str
    compute_type: str = "int8"
    device: str = "cpu"                       # cpu | directml
    cpu_threads: int = 0                       # 0 = all cores
    options: TranscriptionOptions = field(default_factory=TranscriptionOptions)
    export_style: str = "plain"               # plain | timestamped | compact
    export_srt: bool = True
    export_vtt: bool = False
    output_dir: str = ""
    srt_options: SrtOptions = field(default_factory=SrtOptions)


class TranscriptionWorker(QThread):
    sig_status = Signal(str)        # short status line
    sig_progress = Signal(float)    # 0.0 .. 1.0
    sig_header = Signal(object)     # TranscriptionHeader
    sig_segment = Signal(object)    # Segment (for live preview)
    sig_log = Signal(str)           # verbose log line
    sig_finished = Signal(object)   # result dict
    sig_error = Signal(str)         # error message

    def __init__(self, request: TranscriptionRequest, parent=None):
        super().__init__(parent)
        self.request = request
        self._cancel = False

    def cancel(self) -> None:
        self._cancel = True
        self.sig_status.emit(t("status.cancelling"))

    # ------------------------------------------------------------------
    def run(self) -> None:  # executed on the worker thread
        req = self.request
        started = time.monotonic()
        wav_path: Path | None = None
        try:
            paths.ensure_dirs()

            # 1) Audio extraction -----------------------------------------
            self.sig_status.emit(t("status.extracting"))
            self.sig_log.emit(f"Input: {req.input_path}")
            probe = audio_processing.probe_duration(req.input_path)
            wav_path = audio_processing.extract_audio(req.input_path)
            if self._cancel:
                return self._aborted()

            # 2) Engine ----------------------------------------------------
            self.sig_status.emit(t("status.loading"))
            engine = engine_factory.create_engine(
                family=req.family, model_path=req.model_path,
                compute_type=req.compute_type, device=req.device,
                cpu_threads=req.cpu_threads,
            )
            engine.load()
            provider = getattr(engine, "active_provider", None) or req.device
            self.sig_log.emit(f"Engine: {req.family} · {provider} · {req.compute_type}")
            if self._cancel:
                return self._aborted()

            # 3) Transcription (streamed) ---------------------------------
            self.sig_status.emit(t("status.transcribing"))
            header, seg_iter = engine.transcribe(wav_path and str(wav_path), req.options)
            self.sig_header.emit(header)
            total = header.duration or probe or 0.0
            self.sig_log.emit(
                f"Language: {header.language} "
                f"({header.language_probability:.0%}) · "
                f"{total:.1f}s" if total else f"Language: {header.language}"
            )

            segments: list[Segment] = []
            for seg in seg_iter:
                if self._cancel:
                    break
                segments.append(seg)
                self.sig_segment.emit(seg)
                if total > 0:
                    self.sig_progress.emit(min(0.99, seg.end / total))

            if self._cancel:
                return self._aborted()

            # 4) Export ----------------------------------------------------
            self.sig_status.emit(t("status.writing"))
            doc = TranscriptDocument(header=header, segments=segments,
                                     source_path=req.input_path)
            outputs = self._export(doc)
            self.sig_progress.emit(1.0)

            elapsed = time.monotonic() - started
            result = {
                "outputs": [str(p) for p in outputs],
                "language": header.language,
                "segments": len(segments),
                "duration": total,
                "provider": provider,
                "elapsed": elapsed,
            }
            self.sig_status.emit(t("status.done"))
            self.sig_finished.emit(result)
            log.info("Finished in %.1fs -> %s", elapsed, outputs)

        except Exception as exc:  # surface a clean message, log the trace
            log.error("Transcription failed: %s\n%s", exc, traceback.format_exc())
            self.sig_error.emit(str(exc))
        finally:
            if wav_path is not None:
                audio_processing.cleanup_temp(wav_path)

    # ------------------------------------------------------------------
    def _export(self, doc: TranscriptDocument) -> list[Path]:
        req = self.request
        out_dir = Path(req.output_dir or paths.OUTPUT_DIR)
        stem = Path(req.input_path).stem
        outputs: list[Path] = []

        txt = TxtExporter(style=req.export_style)
        outputs.append(txt.export(doc, out_dir / f"{stem}.txt"))
        self.sig_log.emit(f"Wrote {outputs[-1].name}")

        if req.export_srt:
            srt = SrtExporter(options=req.srt_options)
            outputs.append(srt.export(doc, out_dir / f"{stem}.srt"))
            self.sig_log.emit(f"Wrote {outputs[-1].name}")

        if req.export_vtt:
            vtt = VttExporter(options=req.srt_options)
            outputs.append(vtt.export(doc, out_dir / f"{stem}.vtt"))
            self.sig_log.emit(f"Wrote {outputs[-1].name}")

        return outputs

    def _aborted(self) -> None:
        self.sig_status.emit(t("status.cancelled"))
        self.sig_error.emit(t("status.cancelled"))
