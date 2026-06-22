"""Dynamic VRAM / RAM estimator.

Produces a *conservative heuristic* of how much memory a transcription run will
need, broken down so the UI can explain it. Two regimes:

* **GPU (ONNX + DirectML)** -> estimates GPU memory and compares against the
  usable shared-VRAM budget (Intel Iris Xe shares system RAM; the practical cap
  on this hardware is ~8 GB). This is the regime the user cares about.
* **CPU (Faster-Whisper)** -> the model lives in system RAM, so we estimate RAM
  and compare against installed memory.

The model is a sum of four terms:

    total = weights + decoder_kv_cache + activations + framework_overhead

``weights``           = params x bytes/param (depends on quantization)
``decoder_kv_cache``  = 2(k,v) x layers x (text_ctx + audio_ctx) x d_model x
                        act_bytes x beam_size              (scales with beam!)
``activations``       = transient encoder/decoder buffers (size-scaled constant)
``framework_overhead``= runtime + allocator + (GPU) DX12 driver reservation

These are deliberate over-estimates with headroom; they are guidance, not a
guarantee.
"""
from __future__ import annotations

import ctypes
from dataclasses import dataclass

from app.core import model_catalog
from app.core.model_catalog import ModelInfo
from app.i18n import t

GIB = 1024 ** 3
MILLION = 1_000_000
HARD_SHARED_VRAM_CAP_GB = 8.0   # Iris Xe shared-VRAM ceiling on the target machine

# Whisper architecture dimensions per size bucket (decoder layers, model width).
# Used only for the KV-cache term; turbo keeps large width but a pruned decoder.
_ARCH = {
    "tiny":   {"layers": 4,  "d_model": 384,  "audio_ctx": 1500, "text_ctx": 448},
    "base":   {"layers": 6,  "d_model": 512,  "audio_ctx": 1500, "text_ctx": 448},
    "small":  {"layers": 12, "d_model": 768,  "audio_ctx": 1500, "text_ctx": 448},
    "medium": {"layers": 24, "d_model": 1024, "audio_ctx": 1500, "text_ctx": 448},
    "large":  {"layers": 32, "d_model": 1280, "audio_ctx": 1500, "text_ctx": 448},
    "turbo":  {"layers": 4,  "d_model": 1280, "audio_ctx": 1500, "text_ctx": 448},
}


@dataclass
class VramEstimate:
    is_gpu: bool
    weights_gb: float
    kv_cache_gb: float
    activations_gb: float
    overhead_gb: float
    total_gb: float
    budget_gb: float       # usable shared VRAM (GPU) or installed RAM (CPU)
    level: str             # "ok" | "warn" | "over"
    headline: str
    detail: str


def system_ram_gb() -> float:
    """Installed physical RAM in GiB (Windows GlobalMemoryStatusEx, safe fallback)."""
    try:
        class _MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        stat = _MEMORYSTATUSEX()
        stat.dwLength = ctypes.sizeof(_MEMORYSTATUSEX)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))
        return stat.ullTotalPhys / GIB
    except Exception:
        return 16.0  # sensible default for the target machine


def usable_shared_vram_gb(ram_gb: float | None = None) -> float:
    """Practical shared-VRAM budget: min(8 GB, half of system RAM)."""
    ram = ram_gb if ram_gb is not None else system_ram_gb()
    return min(HARD_SHARED_VRAM_CAP_GB, ram / 2.0)


def estimate(
    model: ModelInfo,
    compute_type: str,
    beam_size: int,
    is_gpu: bool,
    ram_gb: float | None = None,
) -> VramEstimate:
    arch = _ARCH[model.size]
    params = model.params_millions * MILLION
    bpp = model_catalog.BYTES_PER_PARAM.get(compute_type, 2.0)
    act_bytes = 4.0 if compute_type == "float32" else 2.0
    beam = max(1, int(beam_size))

    weights = params * bpp

    # KV cache: self-attention (text_ctx) + cross-attention (audio_ctx), x beams.
    kv_tokens = arch["text_ctx"] + arch["audio_ctx"]
    kv_cache = 2 * arch["layers"] * kv_tokens * arch["d_model"] * act_bytes * beam

    # Transient activations: width-scaled constant (~encoder forward buffers).
    activations = 0.18 * GIB * (arch["d_model"] / 1280.0)

    overhead = (0.70 if is_gpu else 0.40) * GIB

    total_b = weights + kv_cache + activations + overhead
    total_gb = total_b / GIB

    ram = ram_gb if ram_gb is not None else system_ram_gb()
    if is_gpu:
        budget = usable_shared_vram_gb(ram)
        what = t("vram.shared_vram")
    else:
        budget = ram
        what = t("vram.system_ram")

    # Thresholds: "over" if it won't fit, "warn" if it's tight (>80% of budget).
    if total_gb > budget:
        level = "over"
        headline = f"⚠ ~{total_gb:.1f} GB {t('vram.needed_exceeds')} {budget:.1f} GB {what}"
    elif total_gb > 0.80 * budget:
        level = "warn"
        headline = f"~{total_gb:.1f} / {budget:.1f} GB {what} ({t('vram.tight')})"
    else:
        level = "ok"
        headline = f"~{total_gb:.1f} / {budget:.1f} GB {what}"

    detail = (
        f"weights {weights/GIB:.2f} · KV×beam{beam} {kv_cache/GIB:.2f} · "
        f"activations {activations/GIB:.2f} · overhead {overhead/GIB:.2f} GB"
    )
    if is_gpu and total_gb > HARD_SHARED_VRAM_CAP_GB:
        detail += "  — over the 8 GB Iris Xe ceiling; reduce model size or beam."

    return VramEstimate(
        is_gpu=is_gpu,
        weights_gb=weights / GIB,
        kv_cache_gb=kv_cache / GIB,
        activations_gb=activations / GIB,
        overhead_gb=overhead / GIB,
        total_gb=total_gb,
        budget_gb=budget,
        level=level,
        headline=headline,
        detail=detail,
    )
