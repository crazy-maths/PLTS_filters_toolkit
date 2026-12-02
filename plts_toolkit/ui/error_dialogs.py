"""Message boxes and error handling for the UI, integrated with logging."""

import functools
import html
from typing import Iterable

from PyQt6.QtWidgets import QMessageBox

from plts_toolkit.core.errors import ValidationError
from plts_toolkit.core.logic.fast import Cancelled
from plts_toolkit.services.logging_service import get_logger

logger = get_logger("ErrorHandler")
MAX_LISTED = 15


def error_lines(e: Exception) -> list:
    return e.errors if isinstance(e, ValidationError) else [str(e)]


def bullet_html(lines: Iterable[str]) -> str:
    lines = list(lines)
    shown = "".join(f"<li>{html.escape(x)}</li>" for x in lines[:MAX_LISTED])
    more = f"<p>…and {len(lines) - MAX_LISTED} more.</p>" if len(lines) > MAX_LISTED else ""
    return f"<ul>{shown}</ul>{more}"


class ErrorHandler:
    @staticmethod
    def show_error(title: str, message: str, parent=None):
        logger.error(f"{title}: {message}")
        QMessageBox.critical(parent, title, message)

    @staticmethod
    def show_warning(title: str, message: str, parent=None):
        logger.warning(f"{title}: {message}")
        QMessageBox.warning(parent, title, message)

    @staticmethod
    def show_info(title: str, message: str, parent=None):
        logger.info(f"{title}: {message}")
        QMessageBox.information(parent, title, message)

    @staticmethod
    def show_list(title: str, intro: str, lines: Iterable[str], parent=None, warning: bool = True):
        lines = list(lines)
        logger.log(30 if warning else 20, f"{title}: {intro} {lines}")
        box = QMessageBox.warning if warning else QMessageBox.information
        box(parent, title, f"<p>{html.escape(intro)}</p>{bullet_html(lines)}")

    @staticmethod
    def ask_confirmation(title: str, message: str, parent=None) -> bool:
        reply = QMessageBox.question(parent, title, message,
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                     QMessageBox.StandardButton.No)
        return reply == QMessageBox.StandardButton.Yes


def handle_ui_errors(func):
    """Shows any exception raised by a UI slot instead of crashing: in the window's notice bar when it
    has one (`notify`), otherwise in a message box. A cancelled computation is only noted."""
    @functools.wraps(func)
    def wrapper(self, *args, **kwargs):
        try:
            return func(self, *args, **kwargs)
        except Cancelled:
            if hasattr(self, "notify"):
                self.notify("Cancelled; the results shown are unchanged.")
        except Exception as e:  # noqa: BLE001 - last line of defence for UI slots
            expected = isinstance(e, (ValueError, KeyError))
            (logger.warning if expected else logger.exception)(f"Error in {func.__name__}: {e}")
            lines = error_lines(e)
            if hasattr(self, "notify"):
                if len(lines) == 1:
                    self.notify(lines[0], "error")
                else:
                    self.notify("The operation failed:", "error", lines)
            else:
                ErrorHandler.show_list("Error", "The operation failed:", lines, self)
    return wrapper
