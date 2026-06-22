"""Plain-text exporters in three styles: plain, timestamped, compact."""
from __future__ import annotations

import re

from app.exporters.base_exporter import (
    Exporter, TranscriptDocument, format_timestamp_clock,
)

STYLE_PLAIN = "plain"
STYLE_TIMESTAMPED = "timestamped"
STYLE_COMPACT = "compact"

STYLE_LABELS = {
    STYLE_PLAIN: "Plain text",
    STYLE_TIMESTAMPED: "Timestamped",
    STYLE_COMPACT: "Compact",
}


class TxtExporter(Exporter):
    extension = ".txt"

    def __init__(self, style: str = STYLE_PLAIN):
        self.style = style if style in STYLE_LABELS else STYLE_PLAIN

    def render(self, doc: TranscriptDocument) -> str:
        if self.style == STYLE_TIMESTAMPED:
            return self._timestamped(doc)
        if self.style == STYLE_COMPACT:
            return self._compact(doc)
        return self._plain(doc)

    @staticmethod
    def _plain(doc: TranscriptDocument) -> str:
        # One readable line per segment.
        lines = [s.text.strip() for s in doc.segments if s.text.strip()]
        return "\n".join(lines) + ("\n" if lines else "")

    @staticmethod
    def _timestamped(doc: TranscriptDocument) -> str:
        out = []
        for s in doc.segments:
            text = s.text.strip()
            if text:
                out.append(f"[{format_timestamp_clock(s.start)}] {text}")
        return "\n".join(out) + ("\n" if out else "")

    @staticmethod
    def _compact(doc: TranscriptDocument) -> str:
        # Single flowing block, collapsed whitespace.
        text = " ".join(s.text.strip() for s in doc.segments if s.text.strip())
        return re.sub(r"\s+", " ", text).strip() + "\n"
