# Contributing to Whisperbox

Thanks for your interest! Whisperbox is a Windows 11 desktop app (Python + PySide6/qfluentwidgets).

## Dev setup

```powershell
# from the repo root
scripts\install.bat            # bootstraps runtime\python (3.11), deps, FFmpeg
runtime\python\python.exe -m app.main
```

Or use your own Python 3.10–3.12:

```powershell
py -3.11 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python -m app.main
```

## Running tests

The pure-logic modules (SRT optimizer, VRAM estimator) are unit-tested and need **no model and no
heavy deps**:

```powershell
runtime\python\python.exe -m pip install pytest
runtime\python\python.exe -m pytest tests -q
```

CI runs these on every push/PR (`.github/workflows/ci.yml`).

## Project layout & conventions

- Keep the layers separate: `ui/`, `i18n/`, `core/` (with `inference/`), `exporters/`, `utils/`.
- **Inference engines** implement `InferenceEngine` (`app/core/inference/base_engine.py`) and are
  built by `engine_factory`. Add a new backend there.
- **No user-facing string literals in the UI** — use `t("some.key")` and add the key to
  `app/i18n/locales/en.json` (the master) first.
- Match the surrounding style (type hints, short docstrings, no clever one-liners).

## Adding / improving a translation

See **[docs/TRANSLATING.md](docs/TRANSLATING.md)**. In short: copy a missing key from
`en.json` into the target locale and translate the value. Missing keys fall back to English, so partial
translations are fine.

## Pull requests

1. Branch from `main`.
2. Keep PRs focused; update docs/CHANGELOG when relevant.
3. Make sure `pytest tests` passes and the app still launches (`-m app.main`).
4. Describe what you changed and how you verified it.

## Reporting bugs

Open an issue using the template; include Windows version, GPU, the model/engine used, and
`logs\app.log` if relevant.
