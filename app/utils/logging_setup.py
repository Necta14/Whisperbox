"""Application-wide logging: rotating file under logs/ plus console."""
from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler

from app.utils import paths

_CONFIGURED = False
_FMT = "%(asctime)s  %(levelname)-7s  %(name)s: %(message)s"


def setup_logging(level: int = logging.INFO) -> logging.Logger:
    """Configure root logging once and return the app logger."""
    global _CONFIGURED
    logger = logging.getLogger("transcriber")
    if _CONFIGURED:
        return logger

    paths.ensure_dirs()
    logger.setLevel(level)
    logger.propagate = False

    fmt = logging.Formatter(_FMT, datefmt="%H:%M:%S")

    file_handler = RotatingFileHandler(
        paths.LOG_DIR / "app.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8"
    )
    file_handler.setFormatter(fmt)
    logger.addHandler(file_handler)

    console = logging.StreamHandler()
    console.setFormatter(fmt)
    logger.addHandler(console)

    _CONFIGURED = True
    logger.debug("Logging initialised; root=%s", paths.ROOT)
    return logger


def get_logger(name: str) -> logging.Logger:
    """Child logger that inherits the app handlers."""
    return logging.getLogger("transcriber").getChild(name)
