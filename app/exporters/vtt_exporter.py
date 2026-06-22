"""WebVTT (.vtt) exporter - same optimized cues as SRT, VTT formatting.

VTT is handy for the web/HTML5 <track> and many editors. It reuses the SRT
optimizer, so cues are identical; only the header and the millisecond separator
(`.` instead of `,`) differ.
"""
from __future__ import annotations

from app.exporters.base_exporter import Exporter, TranscriptDocument, format_timestamp_srt
from app.exporters.srt_segmenter import Cue, SrtOptions, optimize


def _vtt_ts(seconds: float) -> str:
    # HH:MM:SS.mmm (VTT uses a dot before milliseconds)
    return format_timestamp_srt(seconds).replace(",", ".")


class VttExporter(Exporter):
    extension = ".vtt"

    def __init__(self, options: SrtOptions | None = None):
        self.options = options or SrtOptions()

    def render(self, doc: TranscriptDocument) -> str:
        cues = optimize(doc.segments, self.options)
        lines = ["WEBVTT", ""]
        for c in cues:
            lines.append(str(c.index))
            lines.append(f"{_vtt_ts(c.start)} --> {_vtt_ts(c.end)}")
            lines.append(c.text)
            lines.append("")
        return "\n".join(lines)
