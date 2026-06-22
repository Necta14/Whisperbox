"""ONNX Whisper engine on the DirectML execution provider (Intel Iris Xe GPU).

Uses Optimum's ``ORTModelForSpeechSeq2Seq`` driven by a transformers ASR
pipeline (30 s chunking with stride for long-form audio). The DirectML EP runs
on any DX12 GPU; on 11th-gen Iris Xe it can be slower/less accurate than CPU, so
the engine **auto-falls back to the CPU EP** if DirectML can't be created.

Word-level timestamps are attempted; when the ONNX model/pipeline only returns
phrase-level stamps we group them into segments and the SRT optimizer degrades
gracefully (documented in the README).
"""
from __future__ import annotations

from typing import Iterator

from app.core import audio_processing
from app.core.inference.base_engine import (
    InferenceEngine, Segment, TranscriptionHeader, TranscriptionOptions, Word,
)
from app.core.model_catalog import FAMILY_ONNX
from app.utils.logging_setup import get_logger

log = get_logger("engine.onnx")

DML_PROVIDER = "DmlExecutionProvider"
CPU_PROVIDER = "CPUExecutionProvider"


class OnnxDirectMLEngine(InferenceEngine):
    family = FAMILY_ONNX

    def __init__(self, model_path: str, compute_type: str = "float16",
                 prefer_gpu: bool = True):
        super().__init__(model_path, compute_type)
        self.prefer_gpu = prefer_gpu
        self.active_provider: str | None = None
        self._model = None
        self._processor = None
        self._pipe = None

    # ---- provider selection ---------------------------------------------
    def _provider_order(self) -> list[str]:
        try:
            import onnxruntime as ort
            available = ort.get_available_providers()
        except Exception as exc:
            raise RuntimeError("onnxruntime-directml is not installed; run install.bat.") from exc

        order: list[str] = []
        if self.prefer_gpu and DML_PROVIDER in available:
            order.append(DML_PROVIDER)
        order.append(CPU_PROVIDER)
        log.info("ONNX providers available=%s, chosen order=%s", available, order)
        return order

    def load(self) -> None:
        try:
            from optimum.onnxruntime import ORTModelForSpeechSeq2Seq
            from transformers import AutoProcessor
        except ImportError as exc:
            raise RuntimeError(
                "optimum/transformers are not installed; run install.bat."
            ) from exc

        self._processor = AutoProcessor.from_pretrained(self.model_path)

        last_err: Exception | None = None
        for provider in self._provider_order():
            try:
                log.info("Creating ORT session on %s ...", provider)
                self._model = ORTModelForSpeechSeq2Seq.from_pretrained(
                    self.model_path, provider=provider,
                )
                self.active_provider = provider
                break
            except Exception as exc:                       # noqa: BLE001 - fall back
                last_err = exc
                log.warning("Provider %s failed (%s); trying next.", provider, exc)
        if self._model is None:
            raise RuntimeError(f"Could not create any ONNX session: {last_err}")

        from transformers import pipeline
        self._pipe = pipeline(
            task="automatic-speech-recognition",
            model=self._model,
            tokenizer=self._processor.tokenizer,
            feature_extractor=self._processor.feature_extractor,
            chunk_length_s=30,
            stride_length_s=5,
        )
        self._loaded = True
        if self.active_provider == CPU_PROVIDER and self.prefer_gpu:
            log.warning("DirectML unavailable - running ONNX on CPU.")

    # ---- transcription --------------------------------------------------
    def transcribe(self, audio_path: str, options: TranscriptionOptions
                   ) -> tuple[TranscriptionHeader, Iterator[Segment]]:
        if not self._loaded:
            self.load()

        audio = audio_processing.load_wav_mono_float32(audio_path)
        duration = len(audio) / float(audio_processing.SAMPLE_RATE)

        generate_kwargs: dict = {"task": options.task}
        lang = TranscriptionOptions.normalized_language(options.language)
        if lang:
            generate_kwargs["language"] = lang

        want_words = options.word_timestamps
        result = self._run(audio, generate_kwargs, want_words)
        segments = list(self._to_segments(result, want_words))

        header = TranscriptionHeader(
            language=lang or "auto",
            language_probability=1.0,
            duration=duration,
        )
        return header, iter(segments)

    def _run(self, audio, generate_kwargs: dict, want_words: bool):
        """Run the pipeline, falling back from word- to phrase-level timestamps."""
        ts = "word" if want_words else True
        try:
            return self._pipe(audio, return_timestamps=ts, generate_kwargs=generate_kwargs)
        except Exception as exc:
            if ts == "word":
                log.warning("Word timestamps failed on ONNX (%s); using phrase level.", exc)
                return self._pipe(audio, return_timestamps=True, generate_kwargs=generate_kwargs)
            raise

    @staticmethod
    def _to_segments(result: dict, want_words: bool) -> Iterator[Segment]:
        chunks = result.get("chunks") or []
        if not chunks:
            text = (result.get("text") or "").strip()
            if text:
                yield Segment(start=0.0, end=0.0, text=text)
            return

        # Heuristic: if chunks are single words, group them into phrase segments.
        looks_word_level = want_words and all(
            len((c.get("text") or "").split()) <= 1 for c in chunks[:8]
        )
        if looks_word_level:
            yield from OnnxDirectMLEngine._group_words(chunks)
        else:
            for c in chunks:
                start, end = OnnxDirectMLEngine._ts(c)
                yield Segment(start=start, end=end, text=(c.get("text") or "").strip())

    @staticmethod
    def _group_words(chunks: list[dict]) -> Iterator[Segment]:
        """Build sentence-ish segments from word chunks (start new at . ! ? or gap)."""
        buf: list[Word] = []
        seg_start = 0.0
        prev_end = 0.0
        for c in chunks:
            start, end = OnnxDirectMLEngine._ts(c)
            text = (c.get("text") or "")
            if not buf:
                seg_start = start
            elif start - prev_end > 0.6:                 # long pause -> new segment
                yield OnnxDirectMLEngine._flush(buf, seg_start, prev_end)
                buf, seg_start = [], start
            buf.append(Word(start=start, end=end, text=text, probability=1.0))
            prev_end = end
            if text.strip().endswith((".", "!", "?", "…")):
                yield OnnxDirectMLEngine._flush(buf, seg_start, end)
                buf = []
        if buf:
            yield OnnxDirectMLEngine._flush(buf, seg_start, prev_end)

    @staticmethod
    def _flush(words: list[Word], start: float, end: float) -> Segment:
        text = "".join(w.text for w in words).strip()
        return Segment(start=start, end=end, text=text, words=list(words))

    @staticmethod
    def _ts(chunk: dict) -> tuple[float, float]:
        ts = chunk.get("timestamp") or (0.0, 0.0)
        start = float(ts[0]) if ts[0] is not None else 0.0
        end = float(ts[1]) if ts[1] is not None else start
        return start, end

    def unload(self) -> None:
        self._pipe = None
        self._model = None
        self._processor = None
        super().unload()
