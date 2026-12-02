"""Logging setup for X-Clip."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler

from xclip.utils.paths import get_log_dir


def configure_logging(level: int = logging.INFO) -> logging.Logger:
    """Configure rotating file and stream logging for the application."""
    logger = logging.getLogger("xclip")
    if logger.handlers:
        return logger

    logger.setLevel(level)
    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    log_file = get_log_dir() / "xclip.log"
    file_handler = RotatingFileHandler(
        log_file, maxBytes=2 * 1024 * 1024, backupCount=3, encoding="utf-8"
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)

    return logger
