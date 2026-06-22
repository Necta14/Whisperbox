"""Registry of the official Whisper variants.

Drives the model dropdown, maps a user-picked folder to known metadata
(parameter count, multilingual flag), and defines what files a valid model
folder of each family must contain. Nothing here downloads or loads a model —
it is pure, dependency-free data used by the VRAM estimator and model manager.
"""
from __future__ import annotations

from dataclasses import dataclass

# ---- families -----------------------------------------------------------
FAMILY_FASTER = "faster_whisper"   # CTranslate2 format (CPU int8, default)
FAMILY_ONNX = "onnx_directml"      # ONNX encoder/decoder (DirectML GPU)

FAMILY_LABELS = {
    FAMILY_FASTER: "Faster-Whisper (CPU int8)",
    FAMILY_ONNX: "Whisper ONNX (DirectML GPU)",
}

# ---- parameter counts (millions), full model (encoder + decoder) --------
_PARAMS_BY_SIZE = {
    "tiny": 39,
    "base": 74,
    "small": 244,
    "medium": 769,
    "large": 1550,
    "turbo": 809,   # large-v3-turbo (pruned decoder)
}


@dataclass(frozen=True)
class ModelInfo:
    key: str            # stable id, e.g. "large-v3"
    display: str        # UI label, e.g. "Large v3"
    size: str           # bucket for param lookup: tiny/base/small/medium/large/turbo
    multilingual: bool

    @property
    def params_millions(self) -> int:
        return _PARAMS_BY_SIZE[self.size]


def _build_catalog() -> list[ModelInfo]:
    items: list[ModelInfo] = []
    # Multilingual + English-only for the small checkpoints.
    for size, label in (("tiny", "Tiny"), ("base", "Base"),
                        ("small", "Small"), ("medium", "Medium")):
        items.append(ModelInfo(size, label, size, multilingual=True))
        items.append(ModelInfo(f"{size}.en", f"{label} (English)", size, multilingual=False))
    # Large family (multilingual only) + turbo.
    items.append(ModelInfo("large-v1", "Large v1", "large", True))
    items.append(ModelInfo("large-v2", "Large v2", "large", True))
    items.append(ModelInfo("large-v3", "Large v3", "large", True))
    items.append(ModelInfo("large-v3-turbo", "Large v3 Turbo", "turbo", True))
    return items


CATALOG: list[ModelInfo] = _build_catalog()
_BY_KEY = {m.key: m for m in CATALOG}


def all_variants() -> list[ModelInfo]:
    return list(CATALOG)


def get(key: str) -> ModelInfo | None:
    return _BY_KEY.get(key)


def guess_from_name(name: str) -> ModelInfo | None:
    """Best-effort match of a folder/repo name to a catalog entry."""
    n = name.lower().replace("_", "-")
    # Longest keys first so 'large-v3-turbo' wins over 'large-v3'.
    for m in sorted(CATALOG, key=lambda x: len(x.key), reverse=True):
        token = m.key.lower()
        if token in n or token.replace(".en", "-en") in n:
            return m
    return None


# ---- quantization / compute types --------------------------------------
# Bytes per parameter used by the VRAM/RAM estimator.
BYTES_PER_PARAM = {
    "int8": 1.0,
    "int8_float16": 1.1,   # int8 weights, fp16 activations -> slightly above int8
    "float16": 2.0,
    "float32": 4.0,
}

COMPUTE_TYPES = {
    FAMILY_FASTER: ["int8", "int8_float16", "float16", "float32"],
    FAMILY_ONNX: ["float16", "float32", "int8"],
}

# ---- expected files for folder validation ------------------------------
# (substring/suffix checks — globs handled in model_manager)
EXPECTED_FILES = {
    FAMILY_FASTER: {
        "required": ["model.bin", "config.json"],
        "any_of": [["tokenizer.json", "vocabulary.json", "vocabulary.txt"]],
    },
    FAMILY_ONNX: {
        "required": ["config.json"],
        "any_of": [["encoder_model.onnx", "encoder_model_fp16.onnx",
                    "encoder_model_quantized.onnx"]],
    },
}

# Hugging Face repo templates for the in-app download helper (Faster-Whisper).
HF_FASTER_REPO = "Systran/faster-whisper-{key}"
