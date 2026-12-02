"""User settings kept in config.json: the theme (see ThemeService), recent objects and the last session.

Every write reads the file again and changes only its own keys, so the theme service and the main
window never overwrite each other's settings.
"""

from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Tuple

from plts_toolkit.config.config import PATHS
from plts_toolkit.services.logging_service import get_logger

logger = get_logger("Settings")
RECENT_LIMIT = 10


def read_config(config_file: str) -> Dict[str, Any]:
    try:
        with open(config_file, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def update_config(config_file: str, **values: Any) -> None:
    """Sets some keys of the config file and keeps the others."""
    data = read_config(config_file)
    data.update(values)
    try:
        os.makedirs(os.path.dirname(config_file) or ".", exist_ok=True)
        tmp = config_file + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4, ensure_ascii=False)
        os.replace(tmp, config_file)
    except OSError as e:
        logger.error(f"Could not save settings: {e}")


class Settings:
    """Recent objects (most recent first) and the session to restore at the next start."""

    def __init__(self, config_file: str = PATHS["config"]):
        self.config_file = config_file

    # ---------------------------------------------------------------- recent
    def recent(self) -> List[Tuple[str, str]]:
        out = []
        for item in read_config(self.config_file).get("recent", []):
            if isinstance(item, (list, tuple)) and len(item) == 2 and all(isinstance(x, str) for x in item):
                out.append((item[0], item[1]))
        return out

    def add_recent(self, kind: str, name: str) -> None:
        items = [(kind, name)] + [r for r in self.recent() if r != (kind, name)]
        update_config(self.config_file, recent=[list(r) for r in items[:RECENT_LIMIT]])

    def remove_recent(self, kind: str, name: str) -> None:
        update_config(self.config_file, recent=[list(r) for r in self.recent() if r != (kind, name)])

    def clear_recent(self) -> None:
        update_config(self.config_file, recent=[])

    # --------------------------------------------------------------- session
    def session(self) -> Dict[str, Any]:
        s = read_config(self.config_file).get("session", {})
        return s if isinstance(s, dict) else {}

    def save_session(self, session: Dict[str, Any]) -> None:
        update_config(self.config_file, session=session)
