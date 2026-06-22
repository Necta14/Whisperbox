# Changelog

All notable changes to Whisperbox are documented here. Format based on
[Keep a Changelog](https://keepachangelog.com/); this project follows [SemVer](https://semver.org/).

## [1.0.0] — 2026-06-22

First public release.

### Added
- Native Windows 11 Fluent UI (Mica, automatic Dark/Light) built on PySide6 + qfluentwidgets.
- **Faster-Whisper** engine (CTranslate2): CPU `int8` default, plus **NVIDIA CUDA** path.
- **Whisper-ONNX + DirectML** engine for any DirectX 12 GPU (AMD/NVIDIA/Intel).
- Device selector: **CPU / NVIDIA (CUDA) / DirectML GPU** with graceful CPU fallback.
- Bring-your-own-model workflow with a catalog of all official variants and folder validation;
  in-app Hugging Face download helper for Faster-Whisper.
- **Optimized subtitle exporter** (`.srt` and `.vtt`): phrase-aware segmentation, no mid-word cuts,
  ≤2 lines, reading-speed/timing clean-up.
- Text exporters: plain / timestamped / compact.
- **Translate-to-English** mode (Whisper task).
- Effort control (Beam / Temperature / Best-of) with Fast / Balanced / Accurate presets.
- Live **VRAM/RAM calculator** with over-budget warning.
- **CPU-threads** limiter for thermal control on thin laptops.
- **7 UI languages** (EN, RO, DE, FR, ES, IT, PT) with auto-detection and a JSON-based i18n system.
- Portable runtime bootstrap (`scripts\install.bat`): private CPython 3.11, dependencies, FFmpeg,
  generated `.ico`, and a compiled `Launcher.exe`.
- **Online installer** (`installer.iss`, Inno Setup): tiny Setup.exe, per-user (no admin), Start Menu
  entry + uninstaller.
- Unit tests for the SRT optimizer and VRAM estimator; GitHub Actions CI.

### Notes
- NVIDIA/AMD GPU paths are wired and route correctly but are **experimental** — developed on Intel
  hardware and not yet benchmarked on discrete GPUs.
- On 11th-gen Intel Iris Xe, DirectML can be slower/less accurate than CPU; CPU `int8` is the default.
