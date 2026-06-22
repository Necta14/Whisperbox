"""Phrase-aware subtitle segmentation - the optimized `.srt` core.

Turns word-level timestamps into clean subtitle cues that read well:

* **never split a word** (cues are built from whole word tokens);
* break at natural boundaries - sentence punctuation first, then clause
  punctuation, then long pauses, and only then raw length;
* obey subtitle conventions: <= 2 lines, ~42 chars/line, 1-6 s duration, a
  reading-speed ceiling (chars/sec), and a minimum gap between cues;
* balance the two lines so you don't get an orphan word on its own line.

If word timestamps are absent (e.g. the ONNX path returned phrase-level stamps),
it degrades to splitting segment text proportionally - still no mid-word cuts.

Everything here is pure (no I/O), so it is unit-tested directly.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from app.core.inference.base_engine import Segment, Word

SENTENCE_PUNCT = (".", "!", "?", "…", "。", "！", "？")
CLAUSE_PUNCT = (",", ";", ":", "،", "、", "，", "；", "：")


@dataclass
class SrtOptions:
    max_line_chars: int = 42
    max_lines: int = 2
    max_duration: float = 6.0
    min_duration: float = 1.0
    max_cps: float = 20.0          # reading speed ceiling (chars per second)
    min_gap: float = 0.08          # >= 2 frames @ 24 fps
    pause_threshold: float = 0.45  # gap that forces a new cue

    @property
    def max_cue_chars(self) -> int:
        return self.max_line_chars * self.max_lines


@dataclass
class Cue:
    index: int
    start: float
    end: float
    lines: list[str] = field(default_factory=list)

    @property
    def text(self) -> str:
        return "\n".join(self.lines)


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------
def optimize(segments: list[Segment], opts: SrtOptions | None = None) -> list[Cue]:
    """Build optimized cues from transcription segments."""
    opts = opts or SrtOptions()
    words = _collect_words(segments)
    if words:
        cues = _cues_from_words(words, opts)
    else:
        cues = _cues_from_segments(segments, opts)
    cues = _post_process(cues, opts)
    for i, c in enumerate(cues, start=1):
        c.index = i
    return cues


# ---------------------------------------------------------------------------
# Word-level path
# ---------------------------------------------------------------------------
def _collect_words(segments: list[Segment]) -> list[Word]:
    words: list[Word] = []
    for seg in segments:
        for w in seg.words:
            if w.text and w.text.strip():
                words.append(w)
    return words


def _join(words: list[Word]) -> str:
    return "".join(w.text for w in words).strip()


def _cues_from_words(words: list[Word], opts: SrtOptions) -> list[Cue]:
    cues: list[Cue] = []
    cur: list[Word] = []

    def close() -> None:
        if cur:
            cues.append(Cue(0, cur[0].start, cur[-1].end, wrap_lines(_join(cur), opts)))

    for w in words:
        if cur:
            gap = w.start - cur[-1].end
            prospective_text = _join(cur + [w])
            duration = w.end - cur[0].start
            forced = (
                duration > opts.max_duration
                or len(prospective_text) > opts.max_cue_chars
                or gap > opts.pause_threshold
            )
            if forced:
                close()
                cur = [w]
                # a lone word ending a sentence still closes below
                if _join(cur).endswith(SENTENCE_PUNCT):
                    close()
                    cur = []
                continue
        cur.append(w)
        if _join(cur).endswith(SENTENCE_PUNCT):
            close()
            cur = []
    close()
    return cues


# ---------------------------------------------------------------------------
# Segment-level fallback (no word timestamps)
# ---------------------------------------------------------------------------
def _cues_from_segments(segments: list[Segment], opts: SrtOptions) -> list[Cue]:
    cues: list[Cue] = []
    for seg in segments:
        text = (seg.text or "").strip()
        if not text:
            continue
        chunks = _chunk_text(text, opts.max_cue_chars)
        total = max(1, len(text))
        span = max(0.001, seg.end - seg.start)
        t = seg.start
        for ch in chunks:
            frac = len(ch) / total
            end = min(seg.end, t + span * frac)
            cues.append(Cue(0, t, end, wrap_lines(ch, opts)))
            t = end
    return cues


def _chunk_text(text: str, limit: int) -> list[str]:
    """Split text into <=limit-char chunks at sentence/space boundaries, never mid-word."""
    words = text.split()
    chunks: list[str] = []
    cur = ""
    for word in words:
        candidate = f"{cur} {word}".strip()
        if len(candidate) > limit and cur:
            chunks.append(cur)
            cur = word
        else:
            cur = candidate
        if cur.endswith(SENTENCE_PUNCT) and len(cur) >= limit * 0.6:
            chunks.append(cur)
            cur = ""
    if cur:
        chunks.append(cur)
    return chunks or [text]


# ---------------------------------------------------------------------------
# Line wrapping (<= max_lines, balanced)
# ---------------------------------------------------------------------------
def wrap_lines(text: str, opts: SrtOptions) -> list[str]:
    text = text.strip()
    if len(text) <= opts.max_line_chars:
        return [text]

    spaces = [i for i, ch in enumerate(text) if ch == " "]
    if not spaces:
        return [text]  # unbreakable (e.g. CJK without spaces) -> single line

    def score(i: int) -> float:
        left, right = text[:i].strip(), text[i + 1:].strip()
        penalty = abs(len(left) - len(right))           # prefer balanced lines
        if len(left) > opts.max_line_chars or len(right) > opts.max_line_chars:
            penalty += 1000                             # avoid over-long lines
        if left.endswith(CLAUSE_PUNCT) or left.endswith(SENTENCE_PUNCT):
            penalty -= 15                               # prefer breaking after punctuation
        return penalty

    best = min(spaces, key=score)
    left, right = text[:best].strip(), text[best + 1:].strip()

    # If the second line is still too long, recurse once (best effort, cap at max_lines).
    lines = [left]
    if len(right) > opts.max_line_chars and opts.max_lines > 2:
        lines.extend(wrap_lines(right, opts))
    else:
        lines.append(right)
    return lines[: opts.max_lines]


# ---------------------------------------------------------------------------
# Timing clean-up
# ---------------------------------------------------------------------------
def _post_process(cues: list[Cue], opts: SrtOptions) -> list[Cue]:
    cues = [c for c in cues if c.text.strip()]
    n = len(cues)
    for i, c in enumerate(cues):
        next_start = cues[i + 1].start if i + 1 < n else None

        # Minimum on-screen duration (extend end into available slack).
        if c.end - c.start < opts.min_duration:
            wanted = c.start + opts.min_duration
            if next_start is not None:
                wanted = min(wanted, next_start - opts.min_gap)
            if wanted > c.end:
                c.end = wanted

        # Reading-speed relief: if too fast and there is slack, extend.
        chars = len(c.text.replace("\n", " "))
        dur = max(0.001, c.end - c.start)
        if chars / dur > opts.max_cps:
            wanted = c.start + chars / opts.max_cps
            if next_start is not None:
                wanted = min(wanted, next_start - opts.min_gap)
            if wanted > c.end:
                c.end = wanted

        # Enforce the minimum gap to the next cue.
        if next_start is not None and next_start - c.end < opts.min_gap:
            c.end = max(c.start + 0.05, next_start - opts.min_gap)

    return cues
