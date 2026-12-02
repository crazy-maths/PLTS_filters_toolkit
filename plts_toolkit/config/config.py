"""Where the toolkit keeps its files.

Program files (read-only) live in the package: `assets/` (KaTeX) and `examples/` (the objects a new
user starts with). Everything the user creates lives in a folder of their own, so the program can be
installed anywhere (a read-only folder, an executable, `pip install`) and updated without losing data:

    Windows   %APPDATA%\\PLTS Toolkit
    macOS     ~/Library/Application Support/PLTS Toolkit
    Linux     $XDG_DATA_HOME/plts-toolkit   (default ~/.local/share/plts-toolkit)

        data/         the saved objects (JSON), one file per kind
        logs/app.log
        config.json   theme and text size

LaTeX exports are documents the user reads, so they go to Documents/PLTS Toolkit/LaTeX.

Setting the environment variable PLTS_TOOLKIT_HOME keeps all of it (data, logs, config and LaTeX)
in that one folder instead: a portable installation, or a separate workspace for tests.
"""

from __future__ import annotations

import os
import shutil
import sys
from typing import List

APP_NAME = "PLTS Toolkit"
HOME_VARIABLE = "PLTS_TOOLKIT_HOME"

PACKAGE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ASSETS_DIR = os.path.join(PACKAGE_DIR, "assets")
EXAMPLES_DIR = os.path.join(PACKAGE_DIR, "examples")
# Versions before 1.0 kept the data inside the source checkout; it is copied over on first start.
LEGACY_DATA_DIR = os.path.join(os.path.dirname(PACKAGE_DIR), "data", "json_files")


def _platform_user_dir() -> str:
    home = os.path.expanduser("~")
    if sys.platform == "win32":
        return os.path.join(os.environ.get("APPDATA") or os.path.join(home, "AppData", "Roaming"), APP_NAME)
    if sys.platform == "darwin":
        return os.path.join(home, "Library", "Application Support", APP_NAME)
    return os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.join(home, ".local", "share"), "plts-toolkit")


PORTABLE = bool(os.environ.get(HOME_VARIABLE))
USER_DIR = os.path.abspath(os.environ[HOME_VARIABLE]) if PORTABLE else _platform_user_dir()
JSON_DIR = os.path.join(USER_DIR, "data")
LOG_DIR = os.path.join(USER_DIR, "logs")
CONFIG_FILE = os.path.join(USER_DIR, "config.json")

PATHS = {
    "config": CONFIG_FILE,
    "assets": ASSETS_DIR,
    "log_file": os.path.join(LOG_DIR, "app.log"),
}


def documents_dir() -> str:
    """The user's Documents folder (as the OS defines it, e.g. redirected to OneDrive), or the home folder."""
    try:
        from PyQt6.QtCore import QStandardPaths
        path = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
        if path:
            return path
    except ImportError:  # pragma: no cover - PyQt6 is a dependency; this only keeps the core usable alone
        pass
    docs = os.path.join(os.path.expanduser("~"), "Documents")
    return docs if os.path.isdir(docs) else os.path.expanduser("~")


def latex_dir() -> str:
    """Root of the LaTeX exports."""
    if PORTABLE:
        return os.path.join(USER_DIR, "LaTeX")
    return os.path.join(documents_dir(), APP_NAME, "LaTeX")


def _has_json(folder: str) -> bool:
    return os.path.isdir(folder) and any(f.endswith(".json") for f in os.listdir(folder))


def prepare_user_dir(data_dir: str = JSON_DIR, legacy_dir: str = LEGACY_DATA_DIR,
                     examples_dir: str = EXAMPLES_DIR, config_file: str = CONFIG_FILE) -> List[str]:
    """Creates the data folder on first start and fills it: with the data of an older version run from
    source (data/json_files next to the package), or else with the examples. Existing data is never
    touched. Returns notes for the user (empty when nothing was done)."""
    if _has_json(data_dir):
        return []
    os.makedirs(data_dir, exist_ok=True)
    if _has_json(legacy_dir):
        for entry in os.listdir(legacy_dir):
            src = os.path.join(legacy_dir, entry)
            if entry == "config.json":
                if not os.path.exists(config_file):
                    shutil.copy2(src, config_file)
            elif os.path.isdir(src):
                shutil.copytree(src, os.path.join(data_dir, entry), dirs_exist_ok=True)
            else:
                shutil.copy2(src, os.path.join(data_dir, entry))
        return [f"Your objects were copied from {legacy_dir} to {data_dir}, where they are kept from now on. "
                "The old folder is no longer used and can be deleted."]
    if os.path.isdir(examples_dir):
        for entry in os.listdir(examples_dir):
            if entry.endswith(".json"):
                shutil.copy2(os.path.join(examples_dir, entry), os.path.join(data_dir, entry))
    return [f"Example objects were added to {data_dir} (File → Load… shows them)."]
