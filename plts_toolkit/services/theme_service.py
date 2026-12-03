"""Light/dark themes and text size, persisted in config.json.

Both themes are generated from one stylesheet template, so they stay consistent.
Text colours meet WCAG AA contrast (≥ 4.5:1) on their backgrounds, and every
focusable control gets a visible focus outline for keyboard users.
"""

import json
import os

from plts_toolkit.config.config import ASSETS_DIR, PATHS
from plts_toolkit.services.logging_service import get_logger

logger = get_logger("ThemeService")

PALETTES = {
    "light": {
        "bg": "#f4f5f7", "surface": "#ffffff", "surface_alt": "#eceef2", "border": "#c3c8d0",
        "text": "#1f2328", "muted": "#57606a", "accent": "#0a5fc2", "on_accent": "#ffffff",
        "selection": "#cfe2fb", "ok": "#17702f", "error": "#b42318", "warn": "#8a5a00",
        "disabled": "#a9afb7",   # inactive commands: deliberately faint (WCAG exempts disabled controls)
    },
    "dark": {
        "bg": "#1c1e21", "surface": "#25272b", "surface_alt": "#2e3136", "border": "#464b53",
        "text": "#e6e8eb", "muted": "#a8b0ba", "accent": "#62a8f7", "on_accent": "#0d1117",
        "selection": "#24476e", "ok": "#56d37a", "error": "#ff8a80", "warn": "#e3b341",
        "disabled": "#5c636c",
    },
}

STYLESHEET = """
* {{ font-size: {size}pt; }}
QWidget {{ background: {bg}; color: {text}; }}
QMainWindow::separator, QSplitter::handle {{ background: {border}; width: 1px; height: 1px; }}
QToolTip {{ background: {surface}; color: {text}; border: 1px solid {border}; padding: 4px; }}

QMenuBar {{ background: {bg}; }}
QMenuBar::item {{ padding: 5px 10px; background: transparent; }}
QMenuBar::item:selected, QMenu::item:selected {{ background: {selection}; color: {text}; }}
QMenu {{ background: {surface}; border: 1px solid {border}; padding: 4px; }}
QMenu::item {{ padding: 5px 24px 5px 12px; border-radius: 4px; }}
QMenu::item:checked, QMenu::item:unchecked {{ padding-left: 28px; }}
QMenu::separator {{ height: 1px; background: {border}; margin: 4px 8px; }}
/* Commands that cannot be used now (e.g. Draw with nothing drawable selected): faint, no highlight. */
QMenu::item:disabled {{ color: {disabled}; }}
QMenu::item:disabled:selected {{ background: transparent; color: {disabled}; }}

QToolBar {{ background: {bg}; border: none; border-bottom: 1px solid {border}; spacing: 4px; padding: 4px; }}
QToolButton {{ background: transparent; border: 1px solid transparent; border-radius: 6px; padding: 5px 9px; }}
QToolButton:hover {{ background: {surface_alt}; border-color: {border}; }}
QToolButton:pressed, QToolButton:checked {{ background: {selection}; }}
QToolButton:focus {{ border: 2px solid {accent}; }}
QToolButton::menu-indicator {{ subcontrol-position: right center; right: 3px; }}
QToolButton:disabled {{ color: {disabled}; background: transparent; border-color: transparent; }}

QPushButton {{ background: {surface}; border: 1px solid {border}; border-radius: 6px; padding: 6px 14px; min-height: 18px; }}
QPushButton:hover {{ background: {surface_alt}; }}
QPushButton:pressed {{ background: {selection}; }}
QPushButton:focus {{ border: 2px solid {accent}; }}
QPushButton[primary="true"] {{ background: {accent}; color: {on_accent}; border-color: {accent}; font-weight: 600; }}
QPushButton[primary="true"]:hover {{ border: 2px solid {text}; }}
QPushButton:disabled, QPushButton[primary="true"]:disabled {{
    color: {disabled}; background: {bg}; border: 1px dashed {border}; font-weight: normal; }}
QPushButton[symbol="true"] {{ padding: 4px 0px; min-width: 34px; max-width: 34px; font-size: {size_l}pt; }}

QLineEdit, QPlainTextEdit, QTextEdit, QTextBrowser, QSpinBox, QDoubleSpinBox, QComboBox {{
    background: {surface}; border: 1px solid {border}; border-radius: 6px; padding: 5px 7px;
    selection-background-color: {selection}; selection-color: {text}; }}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
    border: 2px solid {accent}; }}
QLineEdit:read-only {{ background: {surface_alt}; }}
QLineEdit[invalid="true"] {{ border: 2px solid {error}; }}
QLineEdit:disabled, QPlainTextEdit:disabled, QTextEdit:disabled {{ color: {disabled}; background: {bg}; }}

/* Drop-downs: a visible arrow button on the right of every combo box, spin box and drop-down button
   (styling the border removes Qt's own arrow, so the chevrons are drawn from assets/icons). */
QComboBox {{ padding: 5px 32px 5px 8px; combobox-popup: 0; }}
QComboBox:hover, QPushButton[dropdown="true"]:hover {{ border-color: {muted}; }}
QComboBox:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled, QPushButton[dropdown="true"]:disabled {{
    color: {disabled}; background: {bg}; border-style: dashed; }}
QComboBox::drop-down {{ subcontrol-origin: padding; subcontrol-position: center right; width: 26px;
    border: none; border-left: 1px solid {border}; border-top-right-radius: 6px; border-bottom-right-radius: 6px; }}
QComboBox::drop-down:hover {{ background: {surface_alt}; }}
QComboBox::down-arrow {{ image: url("{icons}/chevron-down-{mode}.svg"); width: 12px; height: 12px; }}
QComboBox::down-arrow:on {{ image: url("{icons}/chevron-up-{mode}.svg"); }}
QComboBox::down-arrow:disabled {{ image: url("{icons}/chevron-down-{mode}-disabled.svg"); }}
QComboBox QAbstractItemView {{ background: {surface}; border: 1px solid {border}; selection-background-color: {selection};
    selection-color: {text}; outline: none; padding: 2px; }}

QSpinBox, QDoubleSpinBox {{ padding-right: 26px; }}
QSpinBox::up-button, QDoubleSpinBox::up-button {{ subcontrol-origin: border; subcontrol-position: top right; width: 22px;
    border-left: 1px solid {border}; border-bottom: 1px solid {border}; border-top-right-radius: 6px; }}
QSpinBox::down-button, QDoubleSpinBox::down-button {{ subcontrol-origin: border; subcontrol-position: bottom right;
    width: 22px; border-left: 1px solid {border}; border-bottom-right-radius: 6px; }}
QSpinBox::up-button:hover, QSpinBox::down-button:hover, QDoubleSpinBox::up-button:hover,
QDoubleSpinBox::down-button:hover {{ background: {surface_alt}; }}
QSpinBox::up-button:pressed, QSpinBox::down-button:pressed, QDoubleSpinBox::up-button:pressed,
QDoubleSpinBox::down-button:pressed {{ background: {selection}; }}
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{ image: url("{icons}/chevron-up-{mode}.svg"); width: 10px; height: 10px; }}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{ image: url("{icons}/chevron-down-{mode}.svg"); width: 10px; height: 10px; }}
QSpinBox::up-arrow:disabled, QDoubleSpinBox::up-arrow:disabled {{ image: url("{icons}/chevron-up-{mode}-disabled.svg"); }}
QSpinBox::down-arrow:disabled, QDoubleSpinBox::down-arrow:disabled {{
    image: url("{icons}/chevron-down-{mode}-disabled.svg"); }}

QPushButton[dropdown="true"] {{ text-align: left; padding: 6px 32px 6px 8px; }}
QPushButton[dropdown="true"]::menu-indicator {{ image: url("{icons}/chevron-down-{mode}.svg"); width: 12px; height: 12px;
    subcontrol-origin: padding; subcontrol-position: center right; right: 9px; }}
QPushButton[dropdown="true"]::menu-indicator:open {{ image: url("{icons}/chevron-up-{mode}.svg"); }}

QCheckBox, QRadioButton {{ spacing: 7px; background: transparent; }}
QCheckBox::indicator, QRadioButton::indicator {{ width: 16px; height: 16px; border: 1px solid {muted}; background: {surface}; }}
QCheckBox::indicator {{ border-radius: 4px; }}
QRadioButton::indicator {{ border-radius: 8px; }}
QCheckBox::indicator:checked, QRadioButton::indicator:checked {{ background: {accent}; border-color: {accent}; }}
QCheckBox::indicator:checked {{ image: url("{icons}/check-{mode}.svg"); }}

/* tick boxes in lists and in menus (e.g. the twist filters and the formula library) */
QListView::indicator, QMenu::indicator:non-exclusive {{ width: 14px; height: 14px; border: 1px solid {muted};
    border-radius: 3px; background: {surface}; }}
QMenu::indicator:non-exclusive {{ margin-left: 6px; }}
QListView::indicator:checked, QMenu::indicator:non-exclusive:checked {{ background: {accent}; border-color: {accent};
    image: url("{icons}/check-{mode}.svg"); }}
QCheckBox:focus, QRadioButton:focus {{ color: {accent}; }}

QTreeView, QListView, QTableView {{ background: {surface}; alternate-background-color: {surface_alt};
    border: 1px solid {border}; border-radius: 6px; gridline-color: {border}; outline: none; }}
QTreeView::item, QListView::item {{ padding: 4px 2px; }}
QListView::item:disabled {{ color: {muted}; font-style: italic; }}
QListView::indicator:disabled {{ border: 1px dashed {border}; background: {surface_alt}; }}
QTreeView::item:selected, QListView::item:selected, QTableView::item:selected {{ background: {selection}; color: {text}; }}
QTreeView:focus, QListView:focus, QTableView:focus {{ border: 2px solid {accent}; }}
QHeaderView::section {{ background: {surface_alt}; color: {text}; border: none; border-right: 1px solid {border};
    border-bottom: 1px solid {border}; padding: 5px 6px; font-weight: 600; }}
QTableCornerButton::section {{ background: {surface_alt}; border: none; }}

QTabWidget::pane {{ border: 1px solid {border}; border-radius: 6px; top: -1px; background: {bg}; }}
QTabBar::tab {{ background: transparent; padding: 7px 14px; border: 1px solid transparent; border-bottom: none;
    border-top-left-radius: 6px; border-top-right-radius: 6px; color: {muted}; }}
QTabBar::tab:disabled {{ color: {disabled}; }}
QTabBar::tab:selected {{ background: {bg}; border-color: {border}; color: {text}; font-weight: 600; }}
QTabBar::tab:hover {{ color: {text}; }}
QTabBar::tab:focus {{ color: {accent}; }}

QGroupBox {{ border: 1px solid {border}; border-radius: 6px; margin-top: 12px; padding-top: 8px; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 4px; color: {muted}; }}

QScrollBar:vertical {{ background: transparent; width: 11px; margin: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 11px; margin: 0; }}
QScrollBar::handle {{ background: {border}; border-radius: 5px; min-height: 24px; min-width: 24px; }}
QScrollBar::handle:hover {{ background: {muted}; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ width: 0; height: 0; background: none; }}

QStatusBar {{ background: {bg}; border-top: 1px solid {border}; color: {muted}; }}
QLabel {{ background: transparent; }}
QLabel[role="title"] {{ font-size: {size_xl}pt; font-weight: 600; }}
QLabel[role="section"] {{ font-weight: 600; color: {muted}; }}
QLabel[role="hint"] {{ color: {muted}; }}
QLabel[role="error"] {{ color: {error}; }}
QFrame#notice {{ background: {surface}; border: 1px solid {border}; border-left: 5px solid {accent}; border-radius: 6px; }}
QFrame#notice[kind="warning"] {{ border-left-color: {warn}; }}
QFrame#notice[kind="error"] {{ border-left-color: {error}; }}
QFrame#notice QLabel, QFrame#notice QToolButton {{ background: transparent; }}
QFrame#notice QToolButton {{ padding: 2px 8px; }}
QLabel[role="ok"] {{ color: {ok}; }}
QLabel[role="badge"] {{ background: {selection}; color: {text}; border-radius: 9px; padding: 2px 9px; }}
"""

DEFAULT_SIZE, MIN_SIZE, MAX_SIZE = 10, 8, 20


class ThemeService:
    def __init__(self, config_file: str = PATHS["config"]):
        self.config_file = config_file
        self.is_dark_mode = False
        self.font_size = DEFAULT_SIZE
        try:
            with open(config_file, encoding="utf-8") as f:
                cfg = json.load(f)
            self.is_dark_mode = bool(cfg.get("dark_mode", False))
            self.font_size = min(MAX_SIZE, max(MIN_SIZE, int(cfg.get("font_size", DEFAULT_SIZE))))
        except (OSError, ValueError, TypeError):
            pass

    def _save(self) -> None:
        from plts_toolkit.services.settings import update_config   # keeps the other settings in the file
        update_config(self.config_file, dark_mode=self.is_dark_mode, font_size=self.font_size)

    def toggle(self) -> None:
        self.is_dark_mode = not self.is_dark_mode
        self._save()

    def change_font_size(self, delta: int) -> None:
        """delta = 0 resets to the default size."""
        self.font_size = DEFAULT_SIZE if delta == 0 else min(MAX_SIZE, max(MIN_SIZE, self.font_size + delta))
        self._save()

    @property
    def palette(self) -> dict:
        return PALETTES["dark" if self.is_dark_mode else "light"]

    def get_stylesheet(self) -> str:
        icons = os.path.join(ASSETS_DIR, "icons").replace("\\", "/")   # Qt style sheets want forward slashes
        return STYLESHEET.format(size=self.font_size, size_l=self.font_size + 2, size_xl=self.font_size + 5,
                                 icons=icons, mode="dark" if self.is_dark_mode else "light", **self.palette)

    @property
    def colors(self) -> dict:
        """Colour roles used by the HTML renderers."""
        p = self.palette
        return {"header": p["accent"], "accent": p["accent"], "info": p["accent"], "warn": p["warn"],
                "error": p["error"], "ok": p["ok"], "text": p["text"], "subtle": p["muted"],
                "surface": p["surface_alt"], "border": p["border"]}

    def get_color(self, role: str) -> str:
        return self.colors.get(role, self.palette["text"])
