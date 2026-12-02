import io
import logging
import os
import sys
from logging.handlers import RotatingFileHandler

from plts_toolkit.config.config import PATHS

LOG_FILE = PATHS["log_file"]


def setup_logging() -> None:
    os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")

    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)
    root_logger.handlers.clear()

    file_handler = RotatingFileHandler(LOG_FILE, maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8")
    file_handler.setFormatter(formatter)

    console_stream = sys.stdout
    if sys.platform == "win32" and sys.stdout is not None and hasattr(sys.stdout, "buffer"):
        console_stream = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8",
                                          errors="backslashreplace", line_buffering=True)
    console_handler = logging.StreamHandler(console_stream)
    console_handler.setFormatter(formatter)

    root_logger.addHandler(file_handler)
    root_logger.addHandler(console_handler)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)


def clear_logs() -> None:
    """Empties the application log file."""
    if os.path.exists(LOG_FILE):
        with open(LOG_FILE, "w", encoding="utf-8"):
            pass
    logging.getLogger().info("Logs cleared by user.")
