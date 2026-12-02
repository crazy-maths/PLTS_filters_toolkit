"""Undo/redo for the frame and model editors.

The editors' data is small to copy even with thousands of states (a list of names and a dictionary
of weights), so the history keeps snapshots: after each user action the current state is recorded
if it differs from the last one. Undo and redo restore snapshots. Changes made while restoring are
not recorded, and several signals fired by one action are merged into one step (`schedule`).
"""

from __future__ import annotations

from typing import Any, Callable, List, Optional

from PyQt6.QtCore import QObject, QTimer, pyqtSignal
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWidgets import QHBoxLayout, QPushButton, QWidget

from plts_toolkit.ui.widgets import button

HISTORY_LIMIT = 200


class SnapshotHistory:
    """Linear history of snapshots; `capture()` returns the current state, `restore(state)` sets it."""

    def __init__(self, capture: Callable[[], Any], restore: Callable[[Any], None], limit: int = HISTORY_LIMIT):
        self.capture, self._restore, self.limit = capture, restore, limit
        self.states: List[Any] = []
        self.pos = -1
        self.restoring = False

    def reset(self) -> None:
        """Forgets everything; the current state becomes the starting point."""
        self.states, self.pos = [self.capture()], 0

    def commit(self) -> bool:
        """Records the current state as a new step if it changed. Returns whether it did."""
        if self.restoring:
            return False
        state = self.capture()
        if self.pos >= 0 and state == self.states[self.pos]:
            return False
        del self.states[self.pos + 1:]
        self.states.append(state)
        if len(self.states) > self.limit:
            del self.states[0]
        self.pos = len(self.states) - 1
        return True

    def can_undo(self) -> bool:
        return self.pos > 0

    def can_redo(self) -> bool:
        return 0 <= self.pos < len(self.states) - 1

    def _go(self, pos: int) -> None:
        self.pos = pos
        self.restoring = True
        try:
            self._restore(self.states[pos])
        finally:
            self.restoring = False

    def undo(self) -> bool:
        if not self.can_undo():
            return False
        self._go(self.pos - 1)
        return True

    def redo(self) -> bool:
        if not self.can_redo():
            return False
        self._go(self.pos + 1)
        return True


def _bindings(standard: QKeySequence.StandardKey, *extra: str) -> List[QKeySequence]:
    """The platform's key sequences for a standard action plus extras, each once (a key registered
    twice would make the shortcut ambiguous, and then neither fires)."""
    seen, out = set(), []
    for k in list(QKeySequence.keyBindings(standard)) + [QKeySequence(e) for e in extra]:
        if not k.isEmpty() and k.toString() not in seen:
            seen.add(k.toString())
            out.append(k)
    return out


class EditorHistory(QObject):
    """SnapshotHistory for a dialog: merges the signals of one action into one step, and offers
    Undo/Redo buttons with the platform's shortcuts (Ctrl+Z, Ctrl+Shift+Z / Ctrl+Y; ⌘Z on macOS)."""
    changed = pyqtSignal()

    def __init__(self, parent: QWidget, capture: Callable[[], Any], restore: Callable[[Any], None]):
        super().__init__(parent)
        self.history = SnapshotHistory(capture, restore)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(0)
        self._timer.timeout.connect(self.commit)
        self.btn_undo: Optional[QPushButton] = None
        self.btn_redo: Optional[QPushButton] = None
        for keys, slot in ((_bindings(QKeySequence.StandardKey.Undo), self.undo),
                           (_bindings(QKeySequence.StandardKey.Redo, "Ctrl+Y", "Ctrl+Shift+Z"), self.redo)):
            for k in keys:
                QShortcut(k, parent, activated=slot)

    def buttons(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.addStretch()
        undo_keys = QKeySequence(QKeySequence.StandardKey.Undo).toString(QKeySequence.SequenceFormat.NativeText)
        redo_keys = QKeySequence(QKeySequence.StandardKey.Redo).toString(QKeySequence.SequenceFormat.NativeText)
        self.btn_undo = button("↶ Undo", self.undo, tooltip=f"Undo the last change ({undo_keys})")
        self.btn_redo = button("↷ Redo", self.redo, tooltip=f"Redo ({redo_keys})")
        row.addWidget(self.btn_undo)
        row.addWidget(self.btn_redo)
        self._update()
        return row

    def reset(self) -> None:
        self._timer.stop()
        self.history.reset()
        self._update()

    def schedule(self, *_args) -> None:
        """Records a step once control returns to the event loop (after the whole action)."""
        if not self.history.restoring:
            self._timer.start()

    def commit(self) -> None:
        self._timer.stop()
        if self.history.commit():
            self._update()

    def undo(self) -> None:
        self.commit()   # a pending change is a step of its own
        if self.history.undo():
            self._update()

    def redo(self) -> None:
        if self.history.redo():
            self._update()

    def _update(self) -> None:
        if self.btn_undo is not None:
            self.btn_undo.setEnabled(self.history.can_undo())
            self.btn_redo.setEnabled(self.history.can_redo())
        self.changed.emit()
