"""Long computations in a background thread, with a progress dialog and a Cancel button.

`run_in_background(parent, title, fn)` calls `fn(progress)` in a worker thread and returns its result
(or raises its exception). Meanwhile the window stays responsive: a progress dialog follows the
`progress(done, total)` calls of the computation, and Cancel makes the next call raise `Cancelled`.
"""

from __future__ import annotations

import threading
from typing import Any, Callable

from PyQt6.QtCore import QEventLoop, Qt, QTimer
from PyQt6.QtWidgets import QProgressDialog

from plts_toolkit.core.logic.fast import Cancelled

POLL_MS = 40
SHOW_AFTER_MS = 300
BACKGROUND_FROM = 2000   # states: smaller models are evaluated directly


def run_in_background(parent, title: str, fn: Callable[[Callable[[int, int], None]], Any]) -> Any:
    state = {"done": 0, "total": 0, "cancel": False, "result": None, "error": None, "finished": False}

    def progress(done: int, total: int) -> None:
        state["done"], state["total"] = done, total
        if state["cancel"]:
            raise Cancelled()

    def work() -> None:
        try:
            state["result"] = fn(progress)
        except BaseException as e:  # noqa: BLE001 - handed to the main thread
            state["error"] = e
        finally:
            state["finished"] = True

    dialog = QProgressDialog(title, "Cancel", 0, 0, parent)
    dialog.setWindowTitle("Working…")
    dialog.setWindowModality(Qt.WindowModality.WindowModal)
    dialog.setMinimumDuration(SHOW_AFTER_MS)
    dialog.setAutoClose(False)
    dialog.setAutoReset(False)
    dialog.canceled.connect(lambda: state.update(cancel=True))
    loop = QEventLoop()

    def poll() -> None:
        if state["finished"]:
            loop.quit()
            return
        if dialog.wasCanceled():        # also when closed with Esc or the window's close button
            state["cancel"] = True
        if state["total"]:
            dialog.setMaximum(1000)
            dialog.setValue(min(999, int(1000 * state["done"] / state["total"])))
        if state["cancel"]:
            dialog.setLabelText("Cancelling…")

    timer = QTimer()
    timer.setInterval(POLL_MS)
    timer.timeout.connect(poll)
    thread = threading.Thread(target=work, name="plts-evaluation", daemon=True)
    thread.start()
    timer.start()
    if not state["finished"]:
        loop.exec()
    timer.stop()
    thread.join()
    dialog.close()
    dialog.deleteLater()
    if state["error"] is not None:
        raise state["error"]
    return state["result"]


def run_maybe_in_background(parent, title: str, size: int, fn):
    """In the background for models of at least BACKGROUND_FROM states, directly otherwise."""
    if size >= BACKGROUND_FROM:
        return run_in_background(parent, title, fn)
    return fn(None)
