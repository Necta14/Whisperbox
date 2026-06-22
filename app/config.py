"""Portable, JSON-backed application settings.

Stored as ``config.json`` in the app root so it travels with the folder. All
fields have safe defaults; unknown keys in an old config file are ignored and
missing keys fall back to defaults, so the schema can evolve without breaking.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field, fields

from app.utils import paths
from app.utils.logging_setup import get_logger

log = get_logger("config")


@dataclass
class AppConfig:
    # --- Appearance ---
    theme: str = "System"               # System | Light | Dark
    mica_enabled: bool = True
    ui_language: str = "system"         # system | en | ro | de | fr | es | it | pt

    # --- Engine / device ---
    engine: str = "faster_whisper"      # faster_whisper | onnx_directml
    device: str = "cpu"                 # cpu | cuda (NVIDIA) | directml (any DX12 GPU)
    compute_type: str = "int8"          # int8 | int8_float16 | float16 | float32

    # --- Model selection (last used) ---
    model_path: str = ""                # absolute folder the user picked
    model_variant: str = "small"        # catalog key for VRAM/metadata mapping

    # --- Transcription options ---
    language: str = "auto"              # 'auto' or ISO code (e.g. 'ro', 'en')
    beam_size: int = 5
    temperature: float = 0.0
    best_of: int = 5
    vad_filter: bool = True
    cpu_threads: int = 0                # 0 = all cores (fewer = cooler/quieter)
    translate_to_en: bool = False       # task: translate to English instead of transcribe
    effort_preset: str = "Balanced"     # Fast | Balanced | Accurate | Custom

    # --- Export ---
    export_style: str = "plain"         # plain | timestamped | compact
    export_srt: bool = True
    export_vtt: bool = False            # also write WebVTT (.vtt)
    output_dir: str = ""                # empty -> <root>/output

    # --- Paths / misc ---
    last_input_dir: str = ""

    def resolved_output_dir(self) -> str:
        return self.output_dir or str(paths.OUTPUT_DIR)

    # ---- persistence -------------------------------------------------
    @classmethod
    def load(cls) -> "AppConfig":
        cfg = cls()
        try:
            if paths.CONFIG_FILE.is_file():
                data = json.loads(paths.CONFIG_FILE.read_text(encoding="utf-8"))
                known = {f.name for f in fields(cls)}
                for k, v in data.items():
                    if k in known:
                        setattr(cfg, k, v)
                log.debug("Loaded config from %s", paths.CONFIG_FILE)
        except Exception as exc:  # never let a bad config block startup
            log.warning("Could not read config (%s); using defaults", exc)
        return cfg

    def save(self) -> None:
        try:
            paths.CONFIG_FILE.write_text(
                json.dumps(asdict(self), indent=2, ensure_ascii=False), encoding="utf-8"
            )
        except Exception as exc:
            log.warning("Could not save config: %s", exc)


# Effort presets applied from the Settings page.
EFFORT_PRESETS: dict[str, dict] = {
    "Fast":     {"beam_size": 1, "best_of": 1, "temperature": 0.0},
    "Balanced": {"beam_size": 5, "best_of": 5, "temperature": 0.0},
    "Accurate": {"beam_size": 8, "best_of": 8, "temperature": 0.0},
}
