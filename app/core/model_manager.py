"""Local model discovery, validation and (optional) acquisition.

The app ships **no** models. The user points at a folder; this module decides
which family it is, whether it is complete, and what compute type it most likely
uses. It also wraps two optional, network/heavyweight helpers:

* ``download_faster_whisper`` - pull a ready-made CTranslate2 model from HF.
* ``export_to_onnx``          - convert an OpenAI checkpoint to ONNX (needs the
                                extras in requirements-export.txt).

Both helpers import their heavy dependencies lazily so the base app stays light.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from app.core import model_catalog
from app.core.model_catalog import FAMILY_FASTER, FAMILY_ONNX
from app.utils import paths
from app.utils.logging_setup import get_logger

log = get_logger("models")

ProgressCb = Callable[[str], None]


@dataclass
class ValidationResult:
    ok: bool
    family: str | None = None
    compute_type: str | None = None
    variant_key: str | None = None
    messages: list[str] = field(default_factory=list)

    @property
    def family_label(self) -> str:
        return model_catalog.FAMILY_LABELS.get(self.family or "", "Unknown")


def _has(folder: Path, name: str) -> bool:
    if any(ch in name for ch in "*?"):
        return any(folder.glob(name))
    return (folder / name).is_file()


def detect_family(folder: Path) -> str | None:
    """Guess the model family from the files present."""
    if _has(folder, "model.bin"):
        return FAMILY_FASTER
    if any(folder.glob("*.onnx")):
        return FAMILY_ONNX
    return None


def infer_compute_type(folder: Path, family: str) -> str:
    """Best-effort compute-type guess from config.json or folder/file names."""
    name = folder.name.lower()
    for ct in ("int8_float16", "int8", "float16", "float32"):
        if ct.replace("_", "") in name.replace("_", "") or ct in name:
            return ct
    # ONNX: fp16 file hints at float16.
    if family == FAMILY_ONNX and any(folder.glob("*fp16*.onnx")):
        return "float16"
    # CTranslate2 config sometimes records the type.
    cfg = folder / "config.json"
    if cfg.is_file():
        try:
            data = json.loads(cfg.read_text(encoding="utf-8"))
            for key in ("quantization", "compute_type"):
                if key in data and isinstance(data[key], str):
                    return data[key]
        except Exception:
            pass
    return "int8" if family == FAMILY_FASTER else "float16"


def validate(folder: str | Path, expected_family: str | None = None) -> ValidationResult:
    """Check that ``folder`` is a usable model directory."""
    folder = Path(folder)
    res = ValidationResult(ok=False)
    if not folder.is_dir():
        res.messages.append("Folder does not exist.")
        return res

    family = expected_family or detect_family(folder)
    if family is None:
        res.messages.append(
            "Could not recognise a model here. Expected a Faster-Whisper folder "
            "(model.bin) or an ONNX folder (*.onnx)."
        )
        return res
    res.family = family

    spec = model_catalog.EXPECTED_FILES[family]
    missing = [n for n in spec["required"] if not _has(folder, n)]
    for group in spec.get("any_of", []):
        if not any(_has(folder, n) for n in group):
            missing.append(" | ".join(group))
    if missing:
        res.messages.append("Missing expected files: " + ", ".join(missing))
        return res

    res.ok = True
    res.compute_type = infer_compute_type(folder, family)
    guess = model_catalog.guess_from_name(folder.name)
    res.variant_key = guess.key if guess else None
    res.messages.append(
        f"Valid {res.family_label} model"
        + (f" · {res.variant_key}" if res.variant_key else "")
        + f" · compute type {res.compute_type}."
    )
    return res


# --------------------------------------------------------------------------
# Optional acquisition helpers (lazy imports)
# --------------------------------------------------------------------------
def download_faster_whisper(variant_key: str, dest_dir: str | Path | None = None,
                            progress: ProgressCb | None = None) -> Path:
    """Download a ready-made Faster-Whisper model from Hugging Face."""
    def emit(msg: str) -> None:
        log.info(msg)
        if progress:
            progress(msg)

    try:
        from huggingface_hub import snapshot_download
    except ImportError as exc:
        raise RuntimeError("huggingface_hub is not installed; run install.bat.") from exc

    info = model_catalog.get(variant_key)
    if info is None:
        raise ValueError(f"Unknown variant: {variant_key}")

    repo = model_catalog.HF_FASTER_REPO.format(key=variant_key)
    dest = Path(dest_dir) if dest_dir else (paths.MODELS_DIR / f"faster-whisper-{variant_key}")
    emit(f"Downloading {repo} -> {dest} ...")
    snapshot_download(repo_id=repo, local_dir=str(dest), local_dir_use_symlinks=False)
    emit("Download complete.")
    return dest


def export_to_onnx(checkpoint: str, dest_dir: str | Path,
                   progress: ProgressCb | None = None) -> Path:
    """Export an OpenAI Whisper checkpoint (HF id or local path) to ONNX.

    Requires the extras in requirements-export.txt (torch + optimum exporters).
    """
    def emit(msg: str) -> None:
        log.info(msg)
        if progress:
            progress(msg)

    try:
        from optimum.exporters.onnx import main_export
    except ImportError as exc:
        raise RuntimeError(
            "ONNX export needs extra packages. Install them once with:\n"
            "  runtime\\venv\\Scripts\\pip install -r requirements-export.txt"
        ) from exc

    dest = Path(dest_dir)
    dest.mkdir(parents=True, exist_ok=True)
    emit(f"Exporting {checkpoint} to ONNX at {dest} (this can take a while) ...")
    main_export(model_name_or_path=checkpoint, output=str(dest), task="automatic-speech-recognition")
    emit("ONNX export complete.")
    return dest
