"""A notice bar at the top of the main window, instead of message boxes for things that need no answer.

Information disappears after a few seconds; warnings and errors stay until closed. A notice may carry
a list of details, shown under it on demand.
"""

from __future__ import annotations

from typing import Iterable, List, Optional

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QToolButton, QVBoxLayout

from plts_toolkit.services.logging_service import get_logger
from plts_toolkit.ui.error_dialogs import bullet_html

logger = get_logger("Notice")
INFO_MS = 7000
ICONS = {"info": "ℹ", "warning": "⚠", "error": "✗"}


class NoticeBar(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("notice")
        self.setProperty("kind", "info")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 6, 6, 6)
        outer.setSpacing(4)
        row = QHBoxLayout()
        self.icon = QLabel()
        self.text = QLabel()
        self.text.setWordWrap(True)
        self.text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.btn_details = QToolButton()
        self.btn_details.setText("Details")
        self.btn_details.setCheckable(True)
        self.btn_details.toggled.connect(self._toggle_details)
        self.btn_close = QToolButton()
        self.btn_close.setText("✕")
        self.btn_close.setToolTip("Close (Esc)")
        self.btn_close.setAccessibleName("Close the notice")
        self.btn_close.clicked.connect(self.dismiss)
        row.addWidget(self.icon)
        row.addWidget(self.text, 1)
        row.addWidget(self.btn_details)
        row.addWidget(self.btn_close)
        outer.addLayout(row)
        self.details = QLabel()
        self.details.setWordWrap(True)
        self.details.setTextFormat(Qt.TextFormat.RichText)
        self.details.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        outer.addWidget(self.details)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.dismiss)
        self.kind = ""
        self.message = ""
        self.lines: List[str] = []
        self.hide()

    def show_notice(self, text: str, kind: str = "info", details: Optional[Iterable[str]] = None) -> None:
        self.kind, self.message = kind, text
        self.lines = list(details or [])
        log = {"info": logger.info, "warning": logger.warning}.get(kind, logger.error)
        log(text + (f" {self.lines}" if self.lines else ""))
        self.setProperty("kind", kind)
        self.style().unpolish(self)
        self.style().polish(self)
        self.icon.setText(ICONS.get(kind, ""))
        self.text.setText(text)
        self.details.setText(bullet_html(self.lines) if self.lines else "")
        self.btn_details.setVisible(bool(self.lines))
        self.btn_details.setChecked(kind == "error" and len(self.lines) <= 3)
        self._toggle_details(self.btn_details.isChecked())
        self.show()
        self.timer.stop()
        if kind == "info" and not self.lines:
            self.timer.start(INFO_MS)

    def _toggle_details(self, on: bool) -> None:
        self.details.setVisible(on and bool(self.lines))
        self.btn_details.setText("Hide details" if on else f"Details ({len(self.lines)})")

    def dismiss(self) -> None:
        self.timer.stop()
        self.hide()
        self.kind = ""
