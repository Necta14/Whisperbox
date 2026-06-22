"""Render assets/icon.svg to a multi-resolution assets/icon.ico (and a 256 PNG).

Uses Qt's SVG renderer (already a dependency via PySide6) to rasterize, then
Pillow to assemble the .ico - so no native cairo/rsvg is required on Windows.

Run standalone inside the venv:
    runtime\\venv\\Scripts\\python scripts\\make_icon.py
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
SVG = ASSETS / "icon.svg"
ICO = ASSETS / "icon.ico"
PNG = ASSETS / "icon_256.png"

ICON_SIZES = [16, 24, 32, 48, 64, 128, 256]


def _render_png(svg_path: Path, png_path: Path, size: int = 256) -> None:
    # Headless rendering: no display needed.
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QGuiApplication, QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer

    if QGuiApplication.instance() is None:
        QGuiApplication(sys.argv[:1])

    renderer = QSvgRenderer(str(svg_path))
    image = QImage(size, size, QImage.Format_ARGB32)
    image.fill(Qt.transparent)
    painter = QPainter(image)
    renderer.render(painter)
    painter.end()
    image.save(str(png_path))


def main() -> int:
    if not SVG.is_file():
        print(f"[make_icon] source SVG not found: {SVG}", file=sys.stderr)
        return 1
    try:
        _render_png(SVG, PNG, 256)
        from PIL import Image
        img = Image.open(PNG).convert("RGBA")
        img.save(ICO, format="ICO", sizes=[(s, s) for s in ICON_SIZES])
        print(f"[make_icon] wrote {ICO} ({', '.join(map(str, ICON_SIZES))})")
        return 0
    except Exception as exc:
        # Non-fatal: the app falls back to the SVG for its window icon.
        print(f"[make_icon] could not build .ico ({exc}); SVG will be used instead.",
              file=sys.stderr)
        return 0


if __name__ == "__main__":
    sys.exit(main())
