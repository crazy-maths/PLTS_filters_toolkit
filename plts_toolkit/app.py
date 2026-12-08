"""Starts the PLTS Toolkit: `plts-toolkit` (after pip install), `python -m plts_toolkit`, or `python app.py`."""

import logging
import sys

import PyQt6.QtWebEngineWidgets  # noqa: F401  (must be imported before the QApplication exists)
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication, QMessageBox

from plts_toolkit import __version__
from plts_toolkit.config import APP_NAME, JSON_DIR, prepare_user_dir
from plts_toolkit.persistence import Repository
from plts_toolkit.persistence.migrate import is_v1, migrate
from plts_toolkit.services import ThemeService
from plts_toolkit.services.logging_service import setup_logging
from plts_toolkit.ui.main_window import MainWindow
from plts_toolkit.ui.widgets import FitToScreen, OwnTaskbarButtons


def handle_exception(exc_type, exc_value, exc_traceback):
    logging.critical("Unhandled exception", exc_info=(exc_type, exc_value, exc_traceback))
    if QApplication.instance():
        QMessageBox.critical(None, "Unexpected error",
                             f"{exc_value}\n\nDetails were written to the log (Help → View logs).")


def main():
    setup_logging()
    sys.excepthook = handle_exception
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    app = QApplication(sys.argv or ["plts_toolkit"])  # Qt WebEngine needs a program name in argv
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    fit = FitToScreen(app)
    app.installEventFilter(fit)
    if sys.platform == "win32":   # minimised editors and drawings keep a taskbar button
        taskbar = OwnTaskbarButtons(app)
        app.installEventFilter(taskbar)

    first_start = prepare_user_dir()
    migration_notes = migrate(JSON_DIR) if is_v1(JSON_DIR) else []
    repo = Repository(JSON_DIR)
    problems = repo.load()

    window = MainWindow(repo, ThemeService())
    window.restore_session()   # what was open at the last close
    window.showMaximized()   # fills the screen; the panels share it in proportion
    if first_start:
        window.notify("Welcome! Your objects are kept in your user folder (Tools → Open the data folder).",
                      "info", first_start)
    if migration_notes:
        window.notify("The data files were converted to the new format.", "info", migration_notes)
    window.report_problems(problems)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
