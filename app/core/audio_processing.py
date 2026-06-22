"""Audio extraction via the bundled FFmpeg.

Whisper-family models expect **16 kHz mono PCM**. Any input (mp4/mkv/mov/mp3/
wav/m4a/...) is normalised to that with FFmpeg, which also gives us a uniform
path for both engines and a duration for progress reporting. We shell out to the
FFmpeg binary the installer places in ``runtime/ffmpeg`` (or one on PATH) instead
of adding a heavyweight decode dependency.
"""
from __future__ import annotations

import subprocess
import uuid
import wave
from pathlib import Path

import numpy as np

from app.utils import paths
from app.utils.logging_setup import get_logger

log = get_logger("audio")

SAMPLE_RATE = 16000

MEDIA_EXTENSIONS = {
    ".mp4", ".mkv", ".mov", ".avi", ".webm", ".flv", ".wmv", ".m4v", ".mpeg", ".mpg",
    ".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".opus", ".wma", ".aiff",
}


class AudioError(RuntimeError):
    """Raised when FFmpeg is missing or fails to decode the input."""


def _no_window_kwargs() -> dict:
    """Hide the console window FFmpeg would otherwise flash on Windows."""
    flags = 0
    if hasattr(subprocess, "CREATE_NO_WINDOW"):
        flags = subprocess.CREATE_NO_WINDOW
    return {"creationflags": flags}


def is_media_file(path: str | Path) -> bool:
    return Path(path).suffix.lower() in MEDIA_EXTENSIONS


def _require_ffmpeg() -> str:
    ff = paths.ffmpeg_path()
    if not ff:
        raise AudioError(
            "FFmpeg was not found. Run scripts\\install.bat to download it into "
            "runtime\\ffmpeg, or put ffmpeg.exe on your PATH."
        )
    return ff


def probe_duration(input_path: str | Path) -> float:
    """Return media duration in seconds (0.0 if it cannot be determined)."""
    input_path = str(input_path)
    ffprobe = paths.ffprobe_path()
    try:
        if ffprobe:
            out = subprocess.run(
                [ffprobe, "-v", "error", "-show_entries", "format=duration",
                 "-of", "default=nokey=1:noprint_wrappers=1", input_path],
                capture_output=True, text=True, **_no_window_kwargs(),
            )
            val = out.stdout.strip()
            if val:
                return float(val)
        # Fallback: parse ffmpeg stderr "Duration: HH:MM:SS.xx".
        ff = paths.ffmpeg_path()
        if ff:
            res = subprocess.run([ff, "-i", input_path], capture_output=True, text=True,
                                 **_no_window_kwargs())
            for line in res.stderr.splitlines():
                line = line.strip()
                if line.startswith("Duration:"):
                    hms = line.split("Duration:")[1].split(",")[0].strip()
                    h, m, s = hms.split(":")
                    return int(h) * 3600 + int(m) * 60 + float(s)
    except Exception as exc:
        log.debug("Duration probe failed for %s: %s", input_path, exc)
    return 0.0


def extract_audio(input_path: str | Path, out_path: str | Path | None = None) -> Path:
    """Decode/resample ``input_path`` to a 16 kHz mono PCM WAV and return its path."""
    ff = _require_ffmpeg()
    input_path = Path(input_path)
    if not input_path.is_file():
        raise AudioError(f"Input file not found: {input_path}")

    paths.ensure_dirs()
    if out_path is None:
        out_path = paths.CACHE_DIR / f"{input_path.stem}.{uuid.uuid4().hex[:8]}.16k.wav"
    out_path = Path(out_path)

    cmd = [
        ff, "-hide_banner", "-loglevel", "error", "-y",
        "-i", str(input_path),
        "-vn",                       # drop video
        "-ac", "1",                  # mono
        "-ar", str(SAMPLE_RATE),     # 16 kHz
        "-c:a", "pcm_s16le",         # signed 16-bit PCM
        "-f", "wav",
        str(out_path),
    ]
    log.info("Extracting audio: %s -> %s", input_path.name, out_path.name)
    proc = subprocess.run(cmd, capture_output=True, text=True, **_no_window_kwargs())
    if proc.returncode != 0 or not out_path.is_file():
        raise AudioError(f"FFmpeg failed to extract audio:\n{proc.stderr.strip()}")
    return out_path


def load_wav_mono_float32(wav_path: str | Path) -> np.ndarray:
    """Read a 16-bit mono WAV into a float32 array in [-1, 1] (for the ONNX path)."""
    with wave.open(str(wav_path), "rb") as wf:
        n = wf.getnframes()
        raw = wf.readframes(n)
    audio = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    return audio


def cleanup_temp(wav_path: str | Path) -> None:
    """Delete a scratch WAV produced by :func:`extract_audio` (best effort)."""
    try:
        p = Path(wav_path)
        if p.is_file() and p.parent == paths.CACHE_DIR:
            p.unlink()
    except Exception as exc:
        log.debug("Could not remove temp %s: %s", wav_path, exc)
