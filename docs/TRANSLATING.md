# Translating the UI

Whisperbox ships 7 languages: **English, Română, Deutsch, Français, Español, Italiano, Português**.
Adding or improving one is easy — translations are plain JSON.

## How it works

- Locale files: `app/i18n/locales/<code>.json` (flat `"key": "value"` maps).
- `en.json` is the **master**. Any key missing from another locale **falls back to English**, so
  partial translations are perfectly fine.
- The app calls `t("some.key")`; format args use `str.format` style, e.g.
  `"transcribe.effort": "Effort: beam {beam} · …"`.

## Improve an existing language

1. Open `app/i18n/locales/<code>.json`.
2. Find the key (compare against `en.json`) and edit the value. Keep `{placeholders}` and technical
   tokens (DirectML, Faster-Whisper, file names) intact.

## Add a new language

1. Copy `en.json` to `app/i18n/locales/<code>.json` (e.g. `nl.json`).
2. Translate the values (leave `{...}` placeholders unchanged).
3. Register it in `app/i18n/__init__.py`:
   ```python
   AVAILABLE = { ..., "nl": "Nederlands" }
   ```
   and, optionally, map the Windows UI language id in `detect_system_locale()`.
4. Launch, go to **Settings → App language**, pick it (a restart applies it fully).

## Tips

- Test quickly without the UI:
  ```python
  from app.i18n import set_locale, t
  set_locale("nl"); print(t("nav.transcribe"))
  ```
- Don't translate proper nouns/brands (Whisper, ONNX, DirectML, CUDA, Mica, qfluentwidgets).
- Keep button labels short so they fit the Fluent controls.
