"""Application entry point.

Run with:  runtime\\venv\\Scripts\\python -m app.main
(or via Launcher.exe / scripts\\run.bat).
"""
from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from app import __app_name__, __version__
from app.config import AppConfig
from app.utils import paths
from app.utils.logging_setup import setup_logging


def _set_windows_app_id() -> None:
    """Give the app its own taskbar identity so the icon groups correctly."""
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("necta.Whisperbox")
    except Exception:
        pass


def main() -> int:
    log = setup_logging()
    log.info("Starting %s v%s", __app_name__, __version__)
    paths.ensure_dirs()
    _set_windows_app_id()

    config = AppConfig.load()

    from app.i18n import set_locale
    code = set_locale(config.ui_language)
    log.info("UI language: %s", code)

    app = QApplication(sys.argv)
    app.setApplicationName(__app_name__)
    app.setApplicationDisplayName(__app_name__)
    app.setApplicationVersion(__version__)

    # Imported here so a missing UI dependency yields a clear console message.
    from app.ui.main_window import MainWindow

    window = MainWindow(config)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
