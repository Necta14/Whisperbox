"""Lightweight JSON-based localization.

`t(key, **fmt)` returns the string for the active locale, falling back to English
for any key a translation file omits, and finally to the key itself. Locale files
live in ``locales/<code>.json`` (flat key -> string maps). The UI language is
chosen in Settings ("System" auto-detects from Windows).
"""
from __future__ import annotations

import json
from pathlib import Path

DEFAULT = "en"

# code -> native display name (shown in the Settings dropdown)
AVAILABLE: dict[str, str] = {
    "en": "English",
    "ro": "Română",
    "de": "Deutsch",
    "fr": "Français",
    "es": "Español",
    "it": "Italiano",
    "pt": "Português",
}

_LOCALE_DIR = Path(__file__).parent / "locales"
_state: dict = {"locale": DEFAULT, "data": {}, "fallback": {}}


def _load(code: str) -> dict:
    f = _LOCALE_DIR / f"{code}.json"
    try:
        if f.is_file():
            return json.loads(f.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {}


def detect_system_locale() -> str:
    """Map the Windows UI language to one of AVAILABLE (else English)."""
    try:
        import ctypes
        lcid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
        primary = lcid & 0x3FF
        by_primary = {0x09: "en", 0x18: "ro", 0x07: "de",
                      0x0C: "fr", 0x0A: "es", 0x10: "it", 0x16: "pt"}
        return by_primary.get(primary, DEFAULT)
    except Exception:
        return DEFAULT


def set_locale(code: str | None) -> str:
    """Activate a locale. 'system'/None/unknown -> auto-detect. Returns the code used."""
    if not code or code == "system" or code not in AVAILABLE:
        code = detect_system_locale()
    _state["locale"] = code
    _state["data"] = _load(code)
    _state["fallback"] = _load(DEFAULT) if code != DEFAULT else _state["data"]
    return code


def current_locale() -> str:
    return _state["locale"]


def t(key: str, **fmt) -> str:
    """Translate ``key`` for the active locale, with optional ``str.format`` args."""
    s = _state["data"].get(key)
    if s is None:
        s = _state["fallback"].get(key, key)
    if fmt:
        try:
            s = s.format(**fmt)
        except Exception:
            pass
    return s


# load English up-front so t() works before the app sets a locale
set_locale(DEFAULT)
