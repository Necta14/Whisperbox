"""Faster-Whisper engine (CTranslate2).

Fast and reliable on CPUs (oneDNN/MKL) and the cleanest **NVIDIA CUDA** path
(``device="cuda"``, needs the CUDA libs from requirements-cuda.txt). Produces
true word-level timestamps, which the SRT optimizer needs. CTranslate2 has no
Intel-GPU/DirectML backend, so on Intel hardware it runs on the CPU. If a GPU
device can't be initialised it falls back to CPU int8 automatically.
"""
from __future__ import annotations

import os
from typing import Iterator

from app.core.inference.base_engine import (
    InferenceEngine, Segment, TranscriptionHeader, TranscriptionOptions, Word,
)
from app.core.model_catalog import FAMILY_FASTER
from app.utils.logging_setup import get_logger

log = get_logger("engine.faster")


class FasterWhisperEngine(InferenceEngine):
    family = FAMILY_FASTER

    def __init__(self, model_path: str, compute_type: str = "int8",
                 device: str = "cpu", cpu_threads: int = 0):
        super().__init__(model_path, compute_type)
        self.device = device                 # "cpu" or "cuda"
        self.cpu_threads = cpu_threads or max(1, (os.cpu_count() or 4))
        self.active_provider = device        # actual device after load (for reporting)
        self._model = None

    def load(self) -> None:
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise RuntimeError("faster-whisper is not installed; run install.bat.") from exc

        # On GPU, plain int8 is best paired with fp16 activations.
        ct = self.compute_type
        if self.device == "cuda" and ct == "int8":
            ct = "int8_float16"

        log.info("Loading Faster-Whisper (%s, %s, %d threads) from %s",
                 self.device, ct, self.cpu_threads, self.model_path)
        try:
            self._model = WhisperModel(self.model_path, device=self.device,
                                       compute_type=ct, cpu_threads=self.cpu_threads)
            self.active_provider = self.device
        except Exception as exc:             # GPU/CUDA libs missing -> CPU fallback
            if self.device != "cpu":
                log.warning("Faster-Whisper '%s' init failed (%s); falling back to CPU int8.",
                            self.device, exc)
                self._model = WhisperModel(self.model_path, device="cpu",
                                           compute_type="int8", cpu_threads=self.cpu_threads)
                self.active_provider = "cpu"
            else:
                raise
        self._loaded = True

    def transcribe(self, audio_path: str, options: TranscriptionOptions
                   ) -> tuple[TranscriptionHeader, Iterator[Segment]]:
        if not self._loaded:
            self.load()

        segments_gen, info = self._model.transcribe(
            audio_path,
            language=TranscriptionOptions.normalized_language(options.language),
            task=options.task,
            beam_size=options.beam_size,
            best_of=options.best_of,
            temperature=options.temperature,
            vad_filter=options.vad_filter,
            word_timestamps=options.word_timestamps,
            initial_prompt=options.initial_prompt,
        )

        header = TranscriptionHeader(
            language=info.language,
            language_probability=float(getattr(info, "language_probability", 1.0) or 1.0),
            duration=float(getattr(info, "duration", 0.0) or 0.0),
        )

        def _iter() -> Iterator[Segment]:
            for seg in segments_gen:
                words: list[Word] = []
                if seg.words:
                    for w in seg.words:
                        words.append(Word(
                            start=float(w.start), end=float(w.end),
                            text=w.word, probability=float(getattr(w, "probability", 1.0)),
                        ))
                yield Segment(start=float(seg.start), end=float(seg.end),
                              text=seg.text.strip(), words=words)

        return header, _iter()

    def unload(self) -> None:
        self._model = None
        super().unload()
