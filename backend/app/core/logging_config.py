"""Lightweight standard-library logging configuration for LeadFlow AI."""

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from backend.app.core.config import settings

LOG_FORMAT = "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
LOG_FILE_PATH = Path("logs") / "leadflow.log"


def configure_logging() -> None:
    """Configure console logging and optional bounded rotating file logging."""
    root_logger = logging.getLogger("leadflow")
    if root_logger.handlers:
        return

    level = getattr(logging, settings.log_level.upper(), logging.INFO)
    root_logger.setLevel(level)
    formatter = logging.Formatter(LOG_FORMAT)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)

    if settings.log_to_file:
        LOG_FILE_PATH.parent.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            LOG_FILE_PATH,
            maxBytes=1_048_576,  # 1 MB per file
            backupCount=3,
            encoding="utf-8",
        )
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)

    root_logger.propagate = False


def get_logger(name: str) -> logging.Logger:
    """Return a child logger under the leadflow namespace."""
    configure_logging()
    return logging.getLogger(f"leadflow.{name}")
