"""Exporter base class, the transcript document, and timestamp helpers."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path

from app.core.inference.base_engine import Segment, TranscriptionHeader


@dataclass
class TranscriptDocument:
    """Everything an exporter needs to render output."""
    header: TranscriptionHeader
    segments: list[Segment] = field(default_factory=list)
    source_path: str = ""

    @property
    def full_text(self) -> str:
        return " ".join(s.text.strip() for s in self.segments if s.text.strip())


def format_timestamp_srt(seconds: float) -> str:
    """HH:MM:SS,mmm (SRT comma-millisecond form)."""
    if seconds < 0:
        seconds = 0.0
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def format_timestamp_clock(seconds: float) -> str:
    """[H:]MM:SS for human-readable timestamped text."""
    if seconds < 0:
        seconds = 0.0
    total = int(round(seconds))
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    return f"{h:d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


class Exporter(ABC):
    extension: str = ".txt"

    @abstractmethod
    def render(self, doc: TranscriptDocument) -> str:
        """Return the file body as a string."""

    def export(self, doc: TranscriptDocument, out_path: str | Path) -> Path:
        out_path = Path(out_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(self.render(doc), encoding="utf-8")
        return out_path
