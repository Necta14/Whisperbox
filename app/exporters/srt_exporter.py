"""SRT exporter - renders optimized cues to the standard SubRip format."""
from __future__ import annotations

from app.exporters.base_exporter import Exporter, TranscriptDocument, format_timestamp_srt
from app.exporters.srt_segmenter import Cue, SrtOptions, optimize


class SrtExporter(Exporter):
    extension = ".srt"

    def __init__(self, options: SrtOptions | None = None):
        self.options = options or SrtOptions()

    def build_cues(self, doc: TranscriptDocument) -> list[Cue]:
        return optimize(doc.segments, self.options)

    def render(self, doc: TranscriptDocument) -> str:
        cues = self.build_cues(doc)
        return render_cues(cues)


def render_cues(cues: list[Cue]) -> str:
    blocks = []
    for c in cues:
        start = format_timestamp_srt(c.start)
        end = format_timestamp_srt(c.end)
        blocks.append(f"{c.index}\n{start} --> {end}\n{c.text}\n")
    return "\n".join(blocks)
