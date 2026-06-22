"""Tests for the SRT optimizer - the user's key requirement: clean, precise cues."""
from __future__ import annotations

import re

from app.core.inference.base_engine import Segment, Word
from app.exporters.base_exporter import format_timestamp_srt
from app.exporters.srt_exporter import render_cues
from app.exporters.srt_segmenter import SrtOptions, optimize, wrap_lines


def make_words(tokens, start=0.0, dur=0.3, gap=0.0):
    """Build Word objects with simple sequential timing (tokens keep leading spaces)."""
    words, t = [], start
    for tok in tokens:
        words.append(Word(start=t, end=t + dur, text=tok))
        t += dur + gap
    return words


def seg_with_words(words):
    return Segment(start=words[0].start, end=words[-1].end,
                   text="".join(w.text for w in words).strip(), words=words)


def _norm(s: str) -> list[str]:
    return re.sub(r"\s+", " ", s.replace("\n", " ")).strip().split()


# ---------------------------------------------------------------------------
def test_never_splits_a_word():
    tokens = [" The", " quick", " brown", " fox", " jumps", " over", " the",
              " lazy", " dog", " and", " runs", " away", " quickly", " today."]
    words = make_words(tokens)
    cues = optimize([seg_with_words(words)], SrtOptions())

    original = _norm("".join(tokens))
    produced = _norm(" ".join(c.text for c in cues))
    assert produced == original  # every word preserved, in order, none broken


def test_sentence_boundary_breaks_cue():
    words = make_words([" Hello", " world.", " How", " are", " you?"])
    cues = optimize([seg_with_words(words)], SrtOptions())
    assert len(cues) == 2
    assert cues[0].text.endswith(".")
    assert cues[1].text.endswith("?")


def test_long_pause_forces_break():
    first = make_words([" One", " two", " three"], start=0.0, dur=0.3)
    second = make_words([" four", " five"], start=5.0, dur=0.3)  # >0.45s gap
    cues = optimize([seg_with_words(first + second)], SrtOptions())
    assert len(cues) >= 2


def test_line_length_and_max_two_lines():
    opts = SrtOptions()
    text = "this is a fairly long subtitle line that certainly exceeds the limit by a lot"
    lines = wrap_lines(text, opts)
    assert len(lines) <= opts.max_lines
    for line in lines:
        assert len(line) <= opts.max_line_chars


def test_max_duration_splits_cue():
    # 30 short words at 0.3s each -> 9s of speech, must split (max 6s).
    words = make_words([f" w{i}" for i in range(30)], dur=0.3)
    cues = optimize([seg_with_words(words)], SrtOptions())
    assert len(cues) >= 2
    for c in cues:
        assert (c.end - c.start) <= SrtOptions().max_duration + 1e-6


def test_timing_monotonic_and_min_gap():
    opts = SrtOptions()
    words = make_words([" a", " b.", " c", " d.", " e", " f."], dur=0.4)
    cues = optimize([seg_with_words(words)], opts)
    for i in range(len(cues) - 1):
        assert cues[i].end <= cues[i + 1].start + 1e-9
        assert cues[i + 1].start - cues[i].end >= opts.min_gap - 1e-6
    for c in cues:
        assert c.end > c.start


def test_indices_are_sequential():
    words = make_words([" a.", " b.", " c."])
    cues = optimize([seg_with_words(words)], SrtOptions())
    assert [c.index for c in cues] == list(range(1, len(cues) + 1))


def test_segment_fallback_without_words():
    # No word timestamps -> still produces cues, text preserved, no mid-word cuts.
    seg = Segment(start=0.0, end=8.0,
                  text="First sentence here. Second sentence follows after that one.",
                  words=[])
    cues = optimize([seg], SrtOptions())
    assert cues
    produced = _norm(" ".join(c.text for c in cues))
    assert produced == _norm(seg.text)


def test_render_cues_srt_format():
    words = make_words([" Hello", " there."], start=1.0, dur=0.5)
    cues = optimize([seg_with_words(words)], SrtOptions())
    out = render_cues(cues)
    assert "1\n" in out
    assert "-->" in out
    assert re.search(r"\d{2}:\d{2}:\d{2},\d{3}", out)


def test_format_timestamp_srt():
    assert format_timestamp_srt(0) == "00:00:00,000"
    assert format_timestamp_srt(3661.5) == "01:01:01,500"
    assert format_timestamp_srt(-5) == "00:00:00,000"
