"""Common contract for inference engines.

Both engines (Faster-Whisper CPU and ONNX/DirectML GPU) speak the same small
vocabulary so the UI and exporters never care which one ran:

    header, segments = engine.transcribe(wav_16k_path, options)

``header`` carries the detected language and total duration (so the UI can show
a real progress bar); ``segments`` is an *iterator* yielded lazily so partial
results stream into the log as they are produced.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Iterator


@dataclass
class Word:
    start: float
    end: float
    text: str
    probability: float = 1.0


@dataclass
class Segment:
    start: float
    end: float
    text: str
    words: list[Word] = field(default_factory=list)


@dataclass
class TranscriptionHeader:
    language: str
    language_probability: float
    duration: float


@dataclass
class TranscriptionOptions:
    language: str | None = None        # None => auto-detect
    task: str = "transcribe"           # "transcribe" | "translate"
    beam_size: int = 5
    temperature: float = 0.0
    best_of: int = 5
    vad_filter: bool = True
    word_timestamps: bool = True       # needed for the optimized SRT
    initial_prompt: str | None = None

    @staticmethod
    def normalized_language(language: str | None) -> str | None:
        if not language or language.lower() in ("auto", "auto-detect", ""):
            return None
        return language.lower()


class InferenceEngine(ABC):
    """Base class; subclasses wrap a concrete backend."""

    family: str = ""

    def __init__(self, model_path: str, compute_type: str = "int8"):
        self.model_path = model_path
        self.compute_type = compute_type
        self._loaded = False

    @abstractmethod
    def load(self) -> None:
        """Load the model into memory / create the inference session."""

    @abstractmethod
    def transcribe(
        self, audio_path: str, options: TranscriptionOptions
    ) -> tuple[TranscriptionHeader, Iterator[Segment]]:
        """Return a header and a lazy iterator of segments."""

    def unload(self) -> None:
        self._loaded = False

    @property
    def is_loaded(self) -> bool:
        return self._loaded
