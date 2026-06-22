<div align="center">

<img src="assets/icon.svg" width="96" alt="Whisperbox icon">

# Whisperbox

**A native, portable Windows 11 app for transcribing video & audio locally with Whisper — no cloud, no telemetry, bring your own model.**

*(formerly “Transcriber Whisper Modern”)*

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)
[![Platform](https://img.shields.io/badge/platform-Windows%2011-0078D6?logo=windows11&logoColor=white)](#)
[![Python](https://img.shields.io/badge/python-3.11-3776AB?logo=python&logoColor=white)](#)
[![UI](https://img.shields.io/badge/UI-PySide6%20%2B%20Fluent-41CD52?logo=qt&logoColor=white)](#)
[![CI](https://github.com/Necta14/Whisperbox/actions/workflows/ci.yml/badge.svg)](https://github.com/Necta14/Whisperbox/actions/workflows/ci.yml)

</div>

---

Whisperbox wraps **Faster-Whisper** and **Whisper-ONNX** in a clean Windows 11 Fluent UI
(Mica, dark/light, 7 languages), adds a **subtitle-quality `.srt`/`.vtt` optimizer**, a live
**VRAM calculator**, and ships as a tiny **online installer** that bootstraps everything on first
install. Designed and tuned on a low-power Intel laptop (ThinkPad T14 Gen 2i), runs on any Windows 11 x64 PC.

## ✨ Features

- **Local & private** — runs entirely on your machine; nothing is uploaded.
- **Bring your own model** — no model is bundled; point at a folder, a dropdown of every official
  variant (Tiny → Large-v3 / Turbo) helps you map it.
- **Two engines, one UI**
  - **Faster-Whisper** (CTranslate2) — default CPU `int8`, and the **NVIDIA CUDA** path.
  - **Whisper-ONNX + DirectML** — any DirectX 12 GPU (great on discrete **AMD**/NVIDIA).
- **Optimized subtitles** — phrase-aware `.srt` **and** `.vtt`: never splits a word, ≤2 lines,
  reading-speed aware, clean in/out timing.
- **Export styles** — plain / timestamped / compact text, plus `.srt` and `.vtt`.
- **Translate mode** — transcribe, or translate any language **to English** (Whisper built-in).
- **Effort control** — Beam / Temperature / Best-of with Fast / Balanced / Accurate presets.
- **Live VRAM calculator** — estimates GPU memory from model + dtype + beam and warns before the limit.
- **Thermal-friendly** — a **CPU-threads** limiter to keep a thin laptop cool & quiet.
- **7 UI languages** — English, Română, Deutsch, Français, Español, Italiano, Português (auto-detected).
- **Native Windows 11** — Mica material, rounded corners, automatic Dark/Light.
- **Truly portable** — everything lives under the app folder; per-user install, **no admin**.

## 🖥️ GPU support matrix

| Hardware | Recommended path | How |
|---|---|---|
| **NVIDIA** (any) | Faster-Whisper **CUDA** | Settings → Device → *NVIDIA (CUDA)* + `pip install -r requirements-cuda.txt` |
| **AMD** (discrete) | Whisper-ONNX **DirectML** | Settings → Device → *DirectML GPU*, use an ONNX model |
| **Intel Iris Xe** (integrated) | **CPU int8** (default) | DirectML works but is often slower than CPU here |
| No GPU | CPU int8 | default |

> GPU paths for NVIDIA/AMD are wired and route correctly but are **marked experimental** — they were
> developed on an Intel machine and not yet benchmarked on discrete GPUs. Feedback/PRs welcome.

## 🚀 Install

### Option A — installer (recommended)
Download **`Whisperbox-Setup-1.0.0.exe`** from [Releases](https://github.com/Necta14/Whisperbox/releases)
and run it. It installs per-user (no admin), downloads the runtime + dependencies + FFmpeg, and adds a
**Start Menu** entry with an uninstaller. (~5 MB installer; needs internet on first install.)

### Option B — portable folder
1. Clone/download this repo.
2. Double-click **`scripts\install.bat`** once (bootstraps a private Python 3.11, deps, FFmpeg).
3. Launch with **`Launcher.exe`** or `scripts\run.bat`.

## 📦 Getting a model

Nothing is bundled. Easiest is **Faster-Whisper** from Hugging Face (e.g. `Systran/faster-whisper-small`)
— the in-app **Models → Download** helper fetches it for you. See **[docs/MODELS.md](docs/MODELS.md)** for
Faster-Whisper, ONNX export, and folder-layout details.

## 🎬 Usage

1. **Models** → download or browse to a model folder (validated automatically).
2. **Transcribe** → drop a video/audio file, pick language (or auto-detect), choose text style and
   `.srt`/`.vtt`, optionally *Translate to English*, then **Start**.
3. Output lands in `output\` (or your chosen folder) — click **Open output**.

## 🧱 Architecture

```
app/
  ui/          PySide6 + qfluentwidgets (window, pages, widgets)
  i18n/        JSON locales + t() helper (7 languages)
  core/        audio, model_catalog, vram_estimator, model_manager,
               transcription_service, inference/ (base + faster_whisper + onnx_directml + factory)
  exporters/   txt + srt_segmenter (optimizer) + srt/vtt exporters
  utils/       portable paths, logging
scripts/       install.bat, run.bat, make_icon.py, Launcher.cs
installer.iss  Inno Setup online installer
```

More in **[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)**. To add a UI language, see
**[docs/TRANSLATING.md](docs/TRANSLATING.md)**. GPU details in **[docs/GPU.md](docs/GPU.md)**.

## 🛠️ Develop / test

```powershell
runtime\python\python.exe -m pip install -r requirements.txt   # if not using install.bat
runtime\python\python.exe -m app.main                          # run
runtime\python\python.exe -m pytest tests                      # unit tests (no model needed)
```

## 📄 License

**GPL-3.0** — see [LICENSE](LICENSE). Whisperbox depends on **PySide6-Fluent-Widgets (qfluentwidgets)**,
which is **GPLv3 for non-commercial use** (a commercial license is required for commercial distribution —
[qfluentwidgets.com](https://qfluentwidgets.com)). PySide6/Qt is LGPLv3; FFmpeg, Faster-Whisper, ONNX
Runtime, Optimum, Transformers and the Whisper models keep their own licenses. See
[CONTRIBUTING.md](CONTRIBUTING.md) to get involved.

## 🙏 Acknowledgements

OpenAI Whisper · [SYSTRAN/faster-whisper](https://github.com/SYSTRAN/faster-whisper) ·
[ONNX Runtime](https://onnxruntime.ai) · [🤗 Optimum/Transformers](https://github.com/huggingface/optimum) ·
[qfluentwidgets](https://qfluentwidgets.com) · [FFmpeg](https://ffmpeg.org) ·
[python-build-standalone](https://github.com/astral-sh/python-build-standalone).
