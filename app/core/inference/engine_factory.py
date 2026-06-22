"""Pick and build the right engine from the model family + selected device."""
from __future__ import annotations

from app.core.inference.base_engine import InferenceEngine
from app.core.inference.faster_whisper_engine import FasterWhisperEngine
from app.core.inference.onnx_directml_engine import OnnxDirectMLEngine
from app.core.model_catalog import FAMILY_FASTER, FAMILY_ONNX
from app.utils.logging_setup import get_logger

log = get_logger("engine.factory")


def directml_available() -> bool:
    """True if the DirectML execution provider can be used right now."""
    try:
        import onnxruntime as ort
        return "DmlExecutionProvider" in ort.get_available_providers()
    except Exception:
        return False


def available_providers() -> list[str]:
    try:
        import onnxruntime as ort
        return list(ort.get_available_providers())
    except Exception:
        return []


def create_engine(
    family: str,
    model_path: str,
    compute_type: str,
    device: str = "cpu",
    cpu_threads: int = 0,
) -> InferenceEngine:
    """Instantiate (but do not load) the engine for the given model family.

    ``device`` is "cpu", "cuda" (NVIDIA) or "directml" (any DX12 GPU, incl. AMD).
    Faster-Whisper handles cpu/cuda; the ONNX engine handles the DirectML EP.
    Mismatched combos degrade gracefully. ``cpu_threads`` (0 = all) bounds CPU
    usage for the Faster-Whisper engine (lower = cooler/quieter).
    """
    if family == FAMILY_FASTER:
        # CTranslate2 backend: cpu or cuda. DirectML is ONNX-only -> use CPU here.
        if device == "directml":
            log.info("Faster-Whisper has no DirectML backend; using CPU. For a GPU use "
                     "NVIDIA CUDA, or switch to the ONNX DirectML engine for a DX12 GPU.")
        fw_device = "cuda" if device == "cuda" else "cpu"
        return FasterWhisperEngine(model_path, compute_type=compute_type,
                                   device=fw_device, cpu_threads=cpu_threads)

    if family == FAMILY_ONNX:
        # The DirectML EP runs on any DirectX 12 GPU (AMD/NVIDIA/Intel).
        prefer_gpu = device != "cpu"
        if prefer_gpu and not directml_available():
            log.warning("GPU requested but the DirectML EP is unavailable; ONNX will use CPU.")
        return OnnxDirectMLEngine(model_path, compute_type=compute_type, prefer_gpu=prefer_gpu)

    raise ValueError(f"Unknown model family: {family}")
