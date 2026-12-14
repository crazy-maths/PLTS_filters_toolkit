"""Main window: wires the explorer, details panel, satisfaction panel and dialogs to the workspace."""

from __future__ import annotations

from html import escape
from typing import Dict, List, Optional, Tuple

from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtGui import QAction, QDesktopServices, QKeySequence, QShortcut
from PyQt6.QtWidgets import QApplication, QMainWindow, QMenu, QSplitter, QVBoxLayout, QWidget

from plts_toolkit.core.errors import ValidationError
from plts_toolkit.core.institution import ReductOrigin
from plts_toolkit import __version__
from plts_toolkit.config import JSON_DIR, USER_DIR
from plts_toolkit.core.logic import Evaluation, ParseError, check_signature, evaluate_formulas, parse
from plts_toolkit.core.logic.classical import evaluate_classical
from plts_toolkit.core.logic.explain import explain
from plts_toolkit.core.latex import tex_name, tex_pair
from plts_toolkit.persistence import KIND_BY_KEY, Repository
from plts_toolkit.services import Settings, ThemeService, Workspace
from plts_toolkit.services.logging_service import LOG_FILE, get_logger
from plts_toolkit.ui import renderers
from plts_toolkit.ui.calculator import CalculatorWindow
from plts_toolkit.ui.details import DetailsPanel
from plts_toolkit.ui.export_dialog import ExportDialog
from plts_toolkit.ui.math_view import MathView
from plts_toolkit.ui.dialogs import (FilteredModelDialog, FormulaDialog, FrameDialog, LatticeDialog, LatticeFilterDialog, ModelDialog,
                        MorphismDialog, ReductDialog, SignatureDialog,
                        SignatureMorphismDialog, TranslateFormulaDialog, TwistFilterDialog, TwistStructureDialog)
from plts_toolkit.ui.error_dialogs import ErrorHandler, handle_ui_errors
from plts_toolkit.ui.figure_window import FigureWindow
from plts_toolkit.ui.interpreter import InterpreterWidget
from plts_toolkit.ui.load_dialog import LoadDialog
from plts_toolkit.ui.notice import NoticeBar
from plts_toolkit.ui.sidebar import SidebarWidget
from plts_toolkit.ui.view_logs_dialog import ViewLogsDialog
from plts_toolkit.ui.worker import run_maybe_in_background
from plts_toolkit.export import latex_export
from plts_toolkit.export.folders import GROUP_OF_KIND, RESULTS, ensure_root
from plts_toolkit.visualization import figure_for

logger = get_logger("MainWindow")

VISUAL_KINDS = {"lattice", "twist_structure", "lattice_filter", "twist_filter", "frame", "model", "filtered_model",
                "frame_morphism", "model_morphism"}
EDIT_DIALOGS = {"frame": FrameDialog, "model": ModelDialog}
EXPORT_PARTS = {     # (has a diagram, has tables) per kind, for the export dialog
    "lattice": (True, True), "twist_structure": (True, True), "frame": (True, True), "model": (True, True),
    "filtered_model": (True, True), "lattice_filter": (False, False), "twist_filter": (False, False),
    "signature": (False, False), "signature_morphism": (False, False), "frame_morphism": (False, False),
    "model_morphism": (False, False), "formula": (False, False),
}

# key, label, factory(repo, parent); None = separator
NEW_ITEMS = [
    ("lattice", "Lattice…", LatticeDialog), ("lattice_filter", "Prime Filter…", LatticeFilterDialog),
    ("twist_structure", "Twist Structure…", TwistStructureDialog), ("twist_filter", "Twist Filter…", TwistFilterDialog),
    None,
    ("signature", "Signature…", SignatureDialog), ("signature_morphism", "Signature Morphism…", SignatureMorphismDialog),
    ("formula", "Formula…", FormulaDialog),
    None,
    ("frame", "Frame…", FrameDialog), ("model", "PLTS Model…", ModelDialog),
    ("filtered_model", "Filtered Model…", FilteredModelDialog), ("reduct", "Reduct…", ReductDialog),
    None,
    ("frame_morphism", "Frame Morphism…", lambda r, p: MorphismDialog(r, "frame_morphism", p)),
    ("model_morphism", "Model Morphism…", lambda r, p: MorphismDialog(r, "model_morphism", p)),
]
FACTORIES = {item[0]: item[2] for item in NEW_ITEMS if item}


def _lower(words: str) -> str:
    """'PLTS Model' → 'PLTS model': lower case for running text, acronyms kept."""
    return " ".join(w if w.isupper() else w.lower() for w in words.split())


class MainWindow(QMainWindow):
    def __init__(self, repo: Repository, theme: ThemeService, settings: Optional[Settings] = None):
        super().__init__()
        self.settings = settings or Settings(theme.config_file)
        self.setWindowTitle("PLTS Toolkit")
        self.resize(1280, 820)
        self.repo = repo
        self.workspace = Workspace(repo)
        self.theme = theme
        self.current: Optional[Tuple[str, str]] = None
        self._pages: List[tuple] = []          # the details-panel history, for Back

        self._build_ui()
        self._build_actions()
        self.apply_theme()
        self.refresh()
        self.show_welcome()

    # ------------------------------------------------------------------- UI
    def _build_ui(self) -> None:
        self.sidebar = SidebarWidget()
        self.sidebar.object_selected.connect(self.show_details)
        self.sidebar.object_activated.connect(lambda k, n: self.visualize(k, n) if k in VISUAL_KINDS else None)
        self.sidebar.selection_cleared.connect(self.show_welcome)
        self.sidebar.context_menu_requested.connect(self.open_context_menu)

        self.details = DetailsPanel()
        self.details.link_activated.connect(self.on_link)
        self.details.back_requested.connect(self.page_back)

        self.interpreter = InterpreterWidget()
        self.interpreter.model_changed.connect(self.on_model_changed)
        self.interpreter.local_requested.connect(self.evaluate_local)
        self.interpreter.global_requested.connect(self.evaluate_global)
        self.interpreter.export_requested.connect(self.export_results)
        self.interpreter.clear_requested.connect(self.clear_results)
        self.interpreter.save_requested.connect(self.save_formula)
        self.interpreter.filters.changed.connect(self.on_filters_changed)
        self.interpreter.library.check_requested.connect(self.check_library)
        self.interpreter.library.use_requested.connect(self.use_formula)
        self.interpreter.library.delete_requested.connect(lambda n: self.delete("formula", n))
        self.interpreter.library.translate_requested.connect(self.translate_formula)
        self.interpreter.history.entry_requested.connect(self.show_history_entry)
        self.interpreter.result.link_activated.connect(self.on_link)
        self.last_results = None   # ("single", Evaluation, filters), ("library", [Evaluation], filters, world)
        #                            or ("classical", [ClassicalEvaluation], world)
        self.last_action = None    # re-run when the chosen filters change
        self.result_stack = []     # earlier results, for "Back" after explaining a value
        self.result_model = None   # the model of the results shown (explain links refer to it)
        self.only_disagree = False
        self.interpreter.formula_edited.connect(self.check_formula)

        right = QSplitter(Qt.Orientation.Vertical)
        right.addWidget(self.details)
        right.addWidget(self.interpreter)
        right.setSizes([400, 480])
        right.setStretchFactor(0, 1)   # on a larger screen both panels grow alike
        right.setStretchFactor(1, 1)
        main = QSplitter(Qt.Orientation.Horizontal)
        main.addWidget(self.sidebar)
        main.addWidget(right)
        main.setSizes([310, 970])
        main.setStretchFactor(0, 1)
        main.setStretchFactor(1, 4)
        main.setChildrenCollapsible(False)
        self.notice = NoticeBar()
        central = QWidget()
        lay = QVBoxLayout(central)
        lay.setContentsMargins(6, 4, 6, 0)
        lay.setSpacing(4)
        lay.addWidget(self.notice)
        lay.addWidget(main, 1)
        self.setCentralWidget(central)
        QShortcut(QKeySequence("Escape"), self, activated=self.notice.dismiss)

    def _act(self, text: str, slot, shortcut=None, tip: str = "") -> QAction:
        a = QAction(text, self)
        a.triggered.connect(slot)
        if shortcut:
            a.setShortcut(QKeySequence(shortcut))
        if tip:
            a.setStatusTip(tip)
            a.setToolTip(tip)
        return a

    def _build_actions(self) -> None:
        """A single menu bar is the one place for every command (no tool bar, no duplicated buttons).

        File: create, load, close and leave · Object: act on the object selected in the Project Explorer ·
        Tools: the calculator and the folders · View: theme and text size · Help: pages and logs.
        The right-click menu of the Project Explorer repeats the Object menu for the clicked object.
        """
        self.new_menu = QMenu("&New", self)
        for item in NEW_ITEMS:
            if item is None:
                self.new_menu.addSeparator()
            else:
                key, text, factory = item
                self.new_menu.addAction(text).triggered.connect(lambda _, f=factory: self.create(f))

        a_load = self._act("&Load…", self.load_objects, "Ctrl+O", "Load saved objects into the Project Explorer")
        a_delete_saved = self._act("&Delete…", self.delete_objects, None,
                                   "Delete saved objects from disk, without loading them first")
        a_close_all = self._act("Close all", self.close_all, None, "Empty the Project Explorer (nothing is deleted)")
        a_reload = self._act("Re-read files from disk", self.reload, "F5")
        a_quit = self._act("&Quit", self.close, "Ctrl+Q")
        self.a_draw = self._act("&Draw", lambda: self.current and self.visualize(*self.current), "Ctrl+D",
                                "Draw the selected object")
        self.a_edit = self._act("&Edit…", lambda: self.current and self.edit(*self.current), "Ctrl+E",
                                "Edit the selected frame or model")
        self.a_close = self._act("&Close selected", lambda: self.current and self.close_object(*self.current),
                                 "Ctrl+W", "Remove from the Project Explorer (stays saved)")
        self.a_delete = self._act("&Delete selected from disk…", lambda: self.current and self.delete(*self.current),
                                  "Shift+Del")
        self.a_export = self._act("Export to &LaTeX…", lambda: self.current and self.export_latex(*self.current),
                                  "Ctrl+Shift+E", "TikZ diagram and tables of the selected object")
        a_calc = self._act("Algebra &calculator", self.open_calculator, "Ctrl+K",
                           "Compute with lattice and twist operations")
        a_latex_dir = self._act("Open the &LaTeX folder", self.open_latex_folder, None,
                                "Every LaTeX export is saved here, each in a folder of its own")
        a_data_dir = self._act("Open the &data folder", self.open_data_folder, None,
                               "Where your objects, formulas, settings and logs are kept")
        self.recent_menu = QMenu("Open &recent", self)
        self.recent_menu.aboutToShow.connect(self.fill_recent_menu)
        self.a_dark = self._act("Dark theme", self.toggle_theme, "Ctrl+Shift+D")
        self.a_dark.setCheckable(True)
        a_bigger = self._act("Larger text", lambda: self.change_font(+1), QKeySequence.StandardKey.ZoomIn)
        a_smaller = self._act("Smaller text", lambda: self.change_font(-1), QKeySequence.StandardKey.ZoomOut)
        a_reset = self._act("Default text size", lambda: self.change_font(0), "Ctrl+0")
        self.a_back = self._act("&Back", self.page_back, QKeySequence.StandardKey.Back,
                                "Show the previous page of the details panel (Alt+Left)")

        bar = self.menuBar()
        self.file_menu = m = bar.addMenu("&File")
        self.new_menu.menuAction().setShortcut(QKeySequence("Ctrl+N"))   # shown in the menu; see the shortcut below
        m.addMenu(self.new_menu)
        m.addAction(a_load)
        m.addAction(a_delete_saved)
        m.addMenu(self.recent_menu)
        for a in (None, a_close_all, a_reload, None, a_quit):
            m.addSeparator() if a is None else m.addAction(a)
        m = bar.addMenu("&Object")
        for a in (self.a_draw, self.a_edit, self.a_export, None, self.a_close, self.a_delete):
            m.addSeparator() if a is None else m.addAction(a)
        m = bar.addMenu("&Tools")
        for a in (a_calc, None, a_latex_dir, a_data_dir):
            m.addSeparator() if a is None else m.addAction(a)
        m = bar.addMenu("&View")
        for a in (self.a_back, None, self.a_dark, None, a_bigger, a_smaller, a_reset):
            m.addSeparator() if a is None else m.addAction(a)
        m = bar.addMenu("&Help")
        m.addAction(self._act("Getting started", self.show_welcome, "F1"))
        m.addAction(self._act("Mathematical definitions", lambda: self.show_help("definitions")))
        m.addAction(self._act("Symbol legend", self.show_legend))
        m.addAction(self._act("Keyboard shortcuts", lambda: self.show_help("shortcuts")))
        m.addSeparator()
        m.addAction(self._act("View logs", lambda: ViewLogsDialog(LOG_FILE, self).exec()))
        m.addAction(self._act("About PLTS Toolkit", self.show_about))

        QShortcut(QKeySequence("Ctrl+N"), self, activated=self.show_new_menu)
        QShortcut(QKeySequence("Ctrl+F"), self, activated=lambda: (self.sidebar.search.setFocus(),
                                                                    self.sidebar.search.selectAll()))
        QShortcut(QKeySequence("Ctrl+L"), self, activated=lambda: self.interpreter.formula_input.setFocus())
        self.update_actions()

    def show_new_menu(self) -> None:
        """Ctrl+N opens File → New where the File menu is."""
        bar = self.menuBar()
        rect = bar.actionGeometry(self.file_menu.menuAction())
        self.new_menu.popup(bar.mapToGlobal(rect.bottomLeft()))

    def open_latex_folder(self, _checked: bool = False) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(ensure_root()))

    def open_data_folder(self, _checked: bool = False) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(USER_DIR))

    def show_about(self, _checked: bool = False) -> None:
        self.current = None
        self._visit(("about",))
        self.details.show_page("Help", "About", renderers.about(__version__, USER_DIR, JSON_DIR, ensure_root(),
                                                                 LOG_FILE))
        self.update_actions()

    def update_actions(self) -> None:
        kind = self.current[0] if self.current else None
        try:
            obj = self.repo.get(*self.current) if self.current else None
        except ValueError:
            obj = None
        self.a_draw.setEnabled(kind in VISUAL_KINDS)
        self.a_edit.setEnabled(bool(kind) and self._editable(kind, obj))
        self.a_close.setEnabled(bool(kind))
        self.a_export.setEnabled(bool(kind))
        self.a_delete.setEnabled(bool(kind))

    # ---------------------------------------------------------------- theme
    def apply_theme(self) -> None:
        app = QApplication.instance()
        app.setStyle("Fusion")
        app.setStyleSheet(self.theme.get_stylesheet())
        self.a_dark.setChecked(self.theme.is_dark_mode)
        MathView.set_theme(self.theme.palette, self.theme.font_size)
        for view in self.findChildren(MathView):
            view.refresh()

    def toggle_theme(self) -> None:
        self.theme.toggle()
        self.apply_theme()

    def change_font(self, delta: int) -> None:
        self.theme.change_font_size(delta)
        self.apply_theme()
        self.statusBar().showMessage(f"Text size {self.theme.font_size} pt", 2000)

    # ------------------------------------------------------------ help pages
    def show_welcome(self) -> None:
        self.current = None
        self._visit(("welcome",))
        self.details.show_page("Welcome", "", renderers.welcome(self.theme.colors))
        self.update_actions()

    HELP_PAGES = {"definitions": ("Definitions", renderers.definitions),
                  "shortcuts": ("Keyboard shortcuts", renderers.shortcuts),
                  "legend": ("Symbols", renderers.symbol_legend)}

    def show_help(self, page: str) -> None:
        page = page if page in self.HELP_PAGES else "definitions"
        title, render = self.HELP_PAGES[page]
        self.current = None
        self._visit(("help", page))
        self.details.show_page("Help", title, render(self.theme.colors))
        self.update_actions()

    def show_legend(self) -> None:
        self.show_help("legend")

    # ------------------------------------------------------- back navigation
    PAGE_HISTORY = 50

    def _visit(self, page: tuple) -> None:
        """Records the page now shown in the details panel (welcome, a help page, About or an object)."""
        if not self._pages or self._pages[-1] != page:
            self._pages.append(page)
            del self._pages[:-self.PAGE_HISTORY]
        self._update_back()

    def _update_back(self) -> None:
        can = len(self._pages) > 1
        self.a_back.setEnabled(can)
        self.details.set_back_enabled(can)

    def page_back(self, _checked: bool = False) -> None:
        """Shows the previous page of the details panel; objects closed since then are skipped."""
        if len(self._pages) > 1:
            self._pages.pop()
        while self._pages:
            page = self._pages.pop()
            if page[0] == "object":
                if not self.workspace.is_open(*page[1:]):
                    continue
                self.sidebar.refresh(self.workspace.session_names, page[1:])
                self.show_details(*page[1:])
            elif page[0] == "help":
                self.show_help(page[1])
            elif page[0] == "about":
                self.show_about()
            else:
                self.show_welcome()
            return
        self.show_welcome()

    def on_link(self, href: str) -> None:
        scheme, _, arg = href.partition(":")
        if scheme == "new" and arg in FACTORIES:
            self.create(FACTORIES[arg])
        elif scheme == "load":
            self.load_objects()
        elif scheme == "calc":
            self.open_calculator()
        elif scheme == "help":
            self.show_help(arg)
        elif scheme == "use":
            self.use_formula(arg)
        elif scheme == "translate":
            self.translate_formula(arg)
        elif scheme == "explain":
            self.explain_value(*renderers.decode_explain_link(arg))
        elif scheme == "back":
            self.go_back()
        elif scheme == "view":
            self.only_disagree = arg == "disagree"
            self.on_filters_changed()

    # --------------------------------------------------------------- notices
    def notify(self, text: str, kind: str = "info", details=None) -> None:
        """A message that needs no answer, at the top of the window (instead of a message box)."""
        self.notice.show_notice(text, kind, details)

    # -------------------------------------------------------------- refresh
    def refresh(self, select: Optional[Tuple[str, str]] = None) -> None:
        self.sidebar.refresh(self.workspace.session_names, select)
        self.interpreter.set_models(self.workspace.session_names("model"), self._filtered_models())
        self.refresh_library()
        n = sum(len(self.workspace.session_names(k)) for k in KIND_BY_KEY)
        total = sum(len(self.repo.names(k)) for k in KIND_BY_KEY)
        self.statusBar().showMessage(f"{n:,} loaded · {total:,} saved")

    def _filtered_models(self):
        """(filtered model, its PLTS model) for the filtered models open in the Project Explorer."""
        out = []
        for n in self.workspace.session_names("filtered_model"):
            try:
                out.append((n, self.repo.get("filtered_model", n).model.name))
            except (KeyError, ValueError):
                continue
        return out

    def report_problems(self, problems, title: str = "Some objects could not be loaded") -> None:
        if problems:
            self.notify(f"{title}: {len(problems)} skipped (the files are not changed).", "warning", problems)

    @handle_ui_errors
    def reload(self, _checked: bool = False) -> None:
        self.report_problems(self.repo.load())
        self.workspace.prune()
        self.refresh()

    # -------------------------------------------------------- load / close
    @handle_ui_errors
    def load_objects(self, _checked: bool = False, kind: Optional[str] = None) -> None:
        d = LoadDialog(self.repo, self.workspace, self, kind)
        if not d.exec():
            return
        problems, last = [], None
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            for k, n in d.selected:
                try:
                    self.workspace.open(k, n, d.with_deps.isChecked())
                    self.settings.add_recent(k, n)
                    last = (k, n)
                except ValueError as e:
                    problems.append(str(e))
        finally:
            QApplication.restoreOverrideCursor()
        self.refresh(select=last)
        if last:
            self.show_details(*last)
        self.report_problems(problems)

    @handle_ui_errors
    def delete_objects(self, _checked: bool = False) -> None:
        """File → Delete…: choose saved objects (loaded or not) and delete them from disk."""
        kind = self.current[0] if self.current else None
        d = LoadDialog(self.repo, self.workspace, self, kind, deleting=True)
        if not d.exec():
            return
        title = KIND_BY_KEY[d.selected[0][0]]
        names = [n for _, n in d.selected]
        what = (f"{_lower(title.title)} '{names[0]}'" if len(names) == 1
                else f"these {len(names)} {_lower(title.plural)}:\n" + "\n".join(f"  • {n}" for n in names[:15])
                + (f"\n  … and {len(names) - 15} more" if len(names) > 15 else ""))
        if not ErrorHandler.ask_confirmation("Delete from disk", f"Delete {what} permanently from disk?", self):
            return
        pending, problems = list(d.selected), []
        while pending:   # objects of one kind may use each other (e.g. a reduct of a frame): retry until stuck
            left = []
            for k, n in pending:
                try:
                    self.workspace.delete(k, n)
                except ValueError as e:
                    left.append((k, n, str(e)))
            if len(left) == len(pending):
                problems = [e for _, _, e in left]
                break
            pending = [(k, n) for k, n, _ in left]
        self.refresh()
        done = len(d.selected) - len(problems)
        self.statusBar().showMessage(f"Deleted {done} {_lower(title.title) if done == 1 else _lower(title.plural)}.",
                                     5000)
        if problems:
            self.notify(f"{len(problems)} not deleted: other objects use them.", "warning", problems)

    def fill_recent_menu(self) -> None:
        self.recent_menu.clear()
        recent = self.settings.recent()
        for kind, name in recent:
            title = KIND_BY_KEY[kind].title if kind in KIND_BY_KEY else kind
            a = self.recent_menu.addAction(f"{name}    ({title})")
            a.setEnabled(self.repo.has(kind, name) if kind in KIND_BY_KEY else False)
            a.triggered.connect(lambda _, k=kind, n=name: self.open_recent(k, n))
        if not recent:
            self.recent_menu.addAction("(nothing yet)").setEnabled(False)
        self.recent_menu.addSeparator()
        clear = self.recent_menu.addAction("Clear the list")
        clear.setEnabled(bool(recent))
        clear.triggered.connect(self.settings.clear_recent)

    @handle_ui_errors
    def open_recent(self, kind: str, name: str) -> None:
        if kind not in KIND_BY_KEY or not self.repo.has(kind, name):
            self.settings.remove_recent(kind, name)
            self.notify(f"'{name}' is no longer saved; it was removed from the recent list.", "warning")
            return
        self.workspace.open(kind, name, with_dependencies=True)
        self.settings.add_recent(kind, name)
        self.refresh(select=(kind, name))
        self.show_details(kind, name)
        if kind == "model":
            self.interpreter.combo_models.setCurrentText(name)

    # --------------------------------------------------------------- session
    def session_state(self) -> dict:
        return {
            "open": [[k, n] for k in KIND_BY_KEY for n in self.workspace.session_names(k)],
            "model": self.interpreter.model(), "state": self.interpreter.world(),
            "filtered_model": self.interpreter.filtered_model(),
            "filters": self.interpreter.chosen_filters(), "formula": self.interpreter.formula_input.text(),
            "history": self.interpreter.formula_input.history[-50:],
            "selected": list(self.current) if self.current else None,
        }

    def save_session(self) -> None:
        self.settings.save_session(self.session_state())

    def restore_session(self) -> None:
        """Re-opens what was open when the window was last closed, and the satisfaction panel's choices."""
        s = self.settings.session()
        if not s:
            return
        missing = 0
        for ref in s.get("open", []):
            try:
                kind, name = ref
                if kind in KIND_BY_KEY and self.repo.has(kind, name):
                    self.workspace.open(kind, name, with_dependencies=True)
                else:
                    missing += 1
            except (TypeError, ValueError):
                missing += 1
        self.refresh()
        it = self.interpreter
        if s.get("model") in self.workspace.session_names("model"):
            it.combo_models.setCurrentText(s["model"])
            if s.get("filtered_model") in self.workspace.session_names("filtered_model"):
                it.choose_model(s["filtered_model"], filtered=True)
            self.on_model_changed(it.model())
            if s.get("state"):
                it.combo_worlds.setCurrentText(s["state"])
            it.filters.set_selected([f for f in s.get("filters", []) if self.repo.has("twist_filter", f)])
        history = [h for h in s.get("history", []) if isinstance(h, str)]
        if history:
            it.formula_input.history[:] = history
            it.formula_input._pos = len(history)
        if isinstance(s.get("formula"), str):
            it.formula_input.setText(s["formula"])
        sel = s.get("selected")
        if sel and len(sel) == 2 and self.workspace.is_open(*sel):
            self.refresh(select=tuple(sel))
            self.show_details(*sel)
        if missing:
            self.notify(f"{missing} objects of the last session are no longer saved and were not opened.",
                        "warning")

    def closeEvent(self, event):  # noqa: N802 (Qt API)
        try:
            self.save_session()
        except Exception:  # noqa: BLE001 - never prevent closing
            logger.exception("Could not save the session")
        super().closeEvent(event)

    def close_object(self, kind: str, name: str) -> None:
        self.workspace.close(kind, name)
        self.refresh()

    def close_all(self) -> None:
        self.workspace.close_all()
        self.refresh()

    # --------------------------------------------------------------- details
    def show_details(self, kind: str, name: str) -> None:
        self.current = (kind, name)
        self._visit(("object", kind, name))
        try:
            obj = self.repo.get(kind, name)
            html = renderers.render(kind, obj, self.theme.colors)
        except Exception as e:  # noqa: BLE001 - never let rendering break selection
            logger.exception("Rendering failed")
            obj, html = None, f"<p>Could not show '{escape(name)}': {escape(str(e))}</p>"
        self.details.show_object(name, KIND_BY_KEY[kind].title, html, kind in VISUAL_KINDS and obj is not None,
                                 obj is not None and self._editable(kind, obj))
        self.update_actions()

    @staticmethod
    def _editable(kind: str, obj) -> bool:
        return kind in EDIT_DIALOGS and not isinstance(getattr(obj, "origin", None), ReductOrigin)

    def _filters_for(self, kind: str, name: str) -> Dict[str, Tuple[str, str]]:
        """Saved filters that can be painted on the Hasse diagram of a lattice or twist structure, by label.
        On a twist structure a prime filter F of its lattice shows the designated set F × A."""
        prime = {f"Prime filter {n}": ("lattice_filter", n) for n in self.repo.names("lattice_filter")}
        if kind == "lattice":
            return {k: v for k, v in prime.items() if self.repo.entry(*v)["lattice"] == name}
        lattice = self.repo.entry("twist_structure", name)["lattice"]
        twist = {f"Twist filter {n}": ("twist_filter", n) for n in self.repo.names("twist_filter")
                 if self.repo.entry("twist_filter", n)["twist_structure"] == name}
        return {**twist, **{k: v for k, v in prime.items() if self.repo.entry(*v)["lattice"] == lattice}}

    @handle_ui_errors
    def visualize(self, kind: str, name: str) -> None:
        current = ""
        if kind in ("lattice_filter", "twist_filter"):   # a filter is drawn on its structure, painted
            current = f"{'Prime' if kind == 'lattice_filter' else 'Twist'} filter {name}"
            kind, name = ("lattice", self.repo.entry(kind, name)["lattice"]) if kind == "lattice_filter" \
                else ("twist_structure", self.repo.entry(kind, name)["twist_structure"])
        obj = self.repo.get(kind, name)
        filters = self._filters_for(kind, name) if kind in ("lattice", "twist_structure") else {}

        def draw(label: Optional[str]):
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            try:
                return figure_for(obj, self.repo.get(*filters[label]) if label else None)
            finally:
                QApplication.restoreOverrideCursor()

        fig = draw(current or None)
        if fig is None:
            self.notify(f"'{name}' is infinite and has no picture of this kind. Its details page describes it, "
                        "and the calculator computes with it.")
            return
        FigureWindow(fig, f"{KIND_BY_KEY[kind].title}: {name}", self, list(filters), draw, current).show()

    @handle_ui_errors
    def open_calculator(self, _checked: bool = False) -> None:
        start = None
        if self.current and self.current[0] in ("lattice", "twist_structure"):
            start = f"{'Lattice' if self.current[0] == 'lattice' else 'Twist structure'}: {self.current[1]}"
        calc = getattr(self, "calculator", None)
        if calc is None:
            self.calculator = CalculatorWindow(self.repo, self, start)
            self.calculator.show()
        else:
            calc.bring_back()     # the one calculator, as it was left (its structure is kept)

    # ---------------------------------------------------- create/edit/delete
    @handle_ui_errors
    def create(self, factory) -> None:
        dialog = factory(self.repo, self)
        if not dialog.exec():
            return
        obj = dialog.result_object
        notes = self.workspace.create(obj)
        kind = self.repo.kind_of(obj)
        self.settings.add_recent(kind, obj.name)
        self.refresh(select=(kind, obj.name))
        self.show_details(kind, obj.name)
        self.statusBar().showMessage(f"Saved {_lower(KIND_BY_KEY[kind].title)} '{obj.name}'.", 5000)
        if notes:
            self.notify(f"Saved {_lower(KIND_BY_KEY[kind].title)} '{obj.name}'; also created:", "info", notes)

    @handle_ui_errors
    def edit(self, kind: str, name: str) -> None:
        obj = self.repo.get(kind, name)
        if not self._editable(kind, obj):
            return
        dialog = EDIT_DIALOGS[kind](self.repo, self, existing=obj)
        if dialog.exec():
            self.workspace.replace(dialog.result_object)
            self.refresh(select=(kind, name))
            self.show_details(kind, name)
            self.on_model_changed(self.interpreter.model())
            self.statusBar().showMessage(f"Updated '{name}'.", 5000)

    @handle_ui_errors
    def delete(self, kind: str, name: str) -> None:
        title = _lower(KIND_BY_KEY[kind].title)
        if ErrorHandler.ask_confirmation("Delete from disk",
                                         f"Delete {title} '{name}' permanently from disk?\n\n"
                                         "(To only remove it from the Project Explorer, use Close.)", self):
            self.workspace.delete(kind, name)
            self.refresh()
            self.statusBar().showMessage(f"Deleted {title} '{name}'.", 5000)

    def open_context_menu(self, pos) -> None:
        target = self.sidebar.object_at(pos)
        if not target:
            return
        kind, name = target
        menu = QMenu(self)
        if kind in VISUAL_KINDS:
            menu.addAction("Draw").triggered.connect(lambda: self.visualize(kind, name))
        if self._editable(kind, self.repo.get(kind, name)):
            menu.addAction("Edit…").triggered.connect(lambda: self.edit(kind, name))
        menu.addAction("Export to LaTeX…").triggered.connect(lambda: self.export_latex(kind, name))
        if kind in ("lattice", "twist_structure"):
            menu.addAction("Open in calculator").triggered.connect(self.open_calculator)
        menu.addSeparator()
        menu.addAction("Close").triggered.connect(lambda: self.close_object(kind, name))
        menu.addAction("Delete from disk…").triggered.connect(lambda: self.delete(kind, name))
        menu.exec(self.sidebar.tree.viewport().mapToGlobal(pos))

    # ----------------------------------------------------------- satisfaction
    def on_model_changed(self, name: str) -> None:
        if name and self.repo.has("model", name):
            M = self.repo.get("model", name)
            self.interpreter.set_worlds([w.name for w in M.worlds], M.initial_world.name if M.initial_world else "")
            self.interpreter.set_filters(self.workspace.twist_filters_on(M.twist_structure.lattice.name))
        else:
            self.interpreter.set_worlds([])
            self.interpreter.set_filters([])
        try:
            fm = self._filtered()
        except (KeyError, ValueError):
            fm = None
        self.interpreter.filters.set_fixed(fm.twist_filter.name if fm is not None else "")
        self.last_action = None
        self.result_stack.clear()
        self.refresh_library()
        self.check_formula(self.interpreter.formula())

    def on_filters_changed(self) -> None:
        """Choosing other filters re-reads the results shown (the values do not change)."""
        if self.last_action is not None:
            try:
                self.last_action()
            except Exception:  # noqa: BLE001 - the model may have changed; results are recomputed on demand
                self.last_action = None

    def check_formula(self, text: str) -> None:
        text = text.strip()
        if not text:
            self.interpreter.set_preview("")
            self.interpreter.set_feedback("", True)
            return
        try:
            phi = parse(text)
            self.interpreter.set_preview(phi.to_latex())
            model = self.interpreter.model()
            if model:
                check_signature(phi, self.repo.get("model", model))
            self.interpreter.set_feedback("", True)
        except (ParseError, ValidationError) as e:
            self.interpreter.set_feedback("✗ " + "; ".join(getattr(e, "errors", [str(e)])), False)
            if isinstance(e, ParseError):
                self.interpreter.set_preview("")
        except ValueError as e:
            self.interpreter.set_feedback(f"✗ {e}", False)

    def _model(self):
        model = self.interpreter.model()
        if not model:
            raise ValueError("Load or create a PLTS model first (it must be in the Project Explorer).")
        return self.repo.get("model", model)

    def _filters(self):
        return [self.repo.get("twist_filter", n) for n in self.interpreter.chosen_filters()]

    def _inputs(self, need_world: bool):
        M = self._model()
        text = self.interpreter.formula()
        if not text:
            raise ValueError("Type a formula.")
        if need_world and not self.interpreter.world():
            raise ValueError("Choose a state of the model.")
        self.interpreter.formula_input.remember()
        return parse(text), M

    def _show(self, action, new: bool = True) -> None:
        """Shows results; `new` results start a new chain for Back (an explanation adds to it)."""
        if new:
            self.result_stack.clear()
        elif self.last_action is not None:
            self.result_stack.append(self.last_action)
        self.last_action = action
        action()

    def clear_results(self) -> None:
        """Empties the results panel (the formula, history and library are kept)."""
        self.last_results = None
        self.last_action = None
        self.result_stack.clear()
        self.result_model = None
        self.interpreter.show_results("")

    def go_back(self) -> None:
        if self.result_stack:
            self.last_action = self.result_stack.pop()
            self.last_action()

    def _show_single(self, ev: Evaluation, step=None) -> None:
        filters = self._filters()
        self.last_results = ("single", ev, filters)
        self.result_model = ev.model
        if ev.is_local:
            html = renderers.local_result(ev, filters, step, back=bool(self.result_stack))
        else:
            html = renderers.global_result(ev, filters, self.only_disagree)
        self.interpreter.show_results(html)

    def _filtered(self):
        """The chosen filtered model M_F, or None when a PLTS model is chosen."""
        name = self.interpreter.filtered_model()
        return self.repo.get("filtered_model", name) if name else None

    @handle_ui_errors
    def evaluate_local(self, _checked: bool = False) -> None:
        phi, M = self._inputs(need_world=True)
        w = self.interpreter.world()
        fm = self._filtered()
        if fm is not None:
            ev = evaluate_classical([phi], fm, world=w)[0]
            self._show(lambda: self._show_classical(ev))
            self._remember_classical(ev)
            return
        ev = evaluate_formulas([phi], M, world=w)[0]
        step = explain(phi, M, w)
        self._show(lambda: self._show_single(ev, step))
        self._remember(ev, step)

    def _show_classical(self, ev) -> None:
        self.last_results = ("classical", [ev], ev.world)
        self.result_model = None
        self.interpreter.show_results(renderers.classical_local_result(ev) if ev.is_local
                                      else renderers.classical_global_result(ev))

    @handle_ui_errors
    def explain_value(self, state: str, text: str) -> None:
        """How (state ⊨ φ) is computed, from a state link in the results."""
        M = self.result_model or self._model()
        if not self.repo.has("model", M.name):
            raise ValueError(f"'{M.name}' is no longer saved.")
        phi = parse(text)
        ev = evaluate_formulas([phi], M, world=state)[0]
        step = explain(phi, M, state)
        if M.name == self.interpreter.model():
            self.interpreter.combo_worlds.setCurrentText(state)
        self._show(lambda: self._show_single(ev, step), new=False)

    @handle_ui_errors
    def evaluate_global(self, _checked: bool = False) -> None:
        phi, M = self._inputs(need_world=False)
        fm = self._filtered()
        if fm is not None:
            ev = self._compute(f"Evaluating in {fm.name}…", M,
                               lambda progress: evaluate_classical([phi], fm, progress=progress)[0])
            self._show(lambda: self._show_classical(ev))
            self._remember_classical(ev)
            return
        ev = self._compute(f"Evaluating in {M.name}…", M,
                           lambda progress: evaluate_formulas([phi], M, progress=progress)[0])
        self._show(lambda: self._show_single(ev))
        self._remember(ev)

    # ------------------------------------------------------------ history
    def _remember(self, ev: Evaluation, step=None) -> None:
        """Adds an evaluation to the History tab (this session only): 'State w of M (w ⊨ᴾ φ) = value'."""
        M, value = ev.model, tex_pair(ev.value)
        if ev.is_local:
            line = (f"State {escape(ev.world.name)} of {escape(M.name)} "
                    + r"\((" + tex_name(ev.world.name) + r" \pmodels \varphi) = " + value + r"\)")
        else:
            line = f"Model {escape(M.name)} " + r"\((M \pmodels \varphi) = " + value + r"\)"
        self._add_history(line, ev, lambda: self._show_single(ev, step))

    def _remember_classical(self, ev) -> None:
        """'State w of M_F (w ⊨ φ)' or '(w ⊭ φ)': the classical relation, no pair."""
        fm = ev.fmodel
        lhs = tex_name(ev.world.name) if ev.is_local else "M_F"
        rel = r"\models" if ev.holds else r"\not\models"
        what = f"State {escape(ev.world.name)} of" if ev.is_local else "Model"
        line = f"{what} {escape(fm.name)} " + r"\(" + lhs + " " + rel + r" \varphi\)"
        self._add_history(line, ev, lambda: self._show_classical(ev))

    def _add_history(self, line: str, ev, show) -> None:
        payload = (self.interpreter.combo_models.value(), ev.world.name if ev.is_local else None,
                   self.interpreter.formula(), show)
        self.interpreter.history.add(line, "φ = " + str(ev.formula), payload)

    def show_history_entry(self, payload) -> None:
        """Shows an evaluation from the History tab again, with its model, state and formula."""
        choice, world, text, show = payload
        it = self.interpreter
        if choice != it.combo_models.value() and it.combo_models.findText(choice) >= 0:
            it.combo_models.setCurrentText(choice)
        if world and choice == it.combo_models.value():
            it.combo_worlds.setCurrentText(world)
        it.formula_input.setText(text)
        self._show(show)

    def _compute(self, title: str, M, fn):
        """fn(progress): in the background with a progress dialog for large models, directly otherwise."""
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            return run_maybe_in_background(self, title, len(M.worlds), fn)
        finally:
            QApplication.restoreOverrideCursor()

    @handle_ui_errors
    def translate_formula(self, name: str) -> None:
        f = self.repo.get("formula", name)
        d = TranslateFormulaDialog(self.repo, f, self)
        if not d.exec():
            return
        g = d.result_object
        self.repo.add(g)
        self.refresh_library()
        self.notify(f"Saved σ(φ) as '{g.name}' in the library of {g.signature.name}"
                    + ("." if self.interpreter.library_signature() == g.signature.name
                       else f": choose a model of {g.signature.name} to see it."))

    # --------------------------------------------------------- formula library
    def library_names(self, signature: str):
        return [n for n in self.repo.names("formula") if self.repo.entry("formula", n).get("signature") == signature]

    def refresh_library(self) -> None:
        model = self.interpreter.model()
        if not model or not self.repo.has("model", model):
            self.interpreter.library.set_entries("", [])
            return
        try:
            sig = self.repo.signature_of("model", model)
        except (KeyError, ValueError):
            self.interpreter.library.set_entries("", [])
            return
        entries = []
        for n in self.library_names(sig):
            d = self.repo.entry("formula", n)
            entries.append((n, d.get("formula", ""), d.get("description", "")))
        self.interpreter.library.set_entries(sig, entries)

    @handle_ui_errors
    def save_formula(self, _checked: bool = False) -> None:
        model = self.interpreter.model()
        sig = self.repo.signature_of("model", model) if model and self.repo.has("model", model) else ""
        dialog = FormulaDialog(self.repo, self, text=self.interpreter.formula(), signature=sig)
        if not dialog.exec():
            return
        f = dialog.result_object
        self.repo.add(f)
        self.refresh_library()
        self.statusBar().showMessage(f"Saved formula '{f.name}' to the library of {f.signature.name}.", 5000)

    def use_formula(self, name: str) -> None:
        if self.repo.has("formula", name):
            self.interpreter.set_formula(self.repo.entry("formula", name)["formula"])

    def _show_library(self, evaluations, world) -> None:
        filters = self._filters()
        self.last_results = ("library", evaluations, filters, world)
        self.result_model = evaluations[0].model
        self.interpreter.show_results(renderers.library_result(evaluations, filters, world))

    @handle_ui_errors
    def check_library(self, names) -> None:
        M = self._model()
        formulas = [self.repo.get("formula", n) for n in names]
        if not formulas:
            raise ValueError("Tick at least one formula in the library.")
        fm = self._filtered()
        if fm is not None:
            evaluations = self._compute(
                f"Checking {len(formulas)} formulas in {fm.name}…", M,
                lambda progress: evaluate_classical([f.formula for f in formulas], fm, [f.name for f in formulas],
                                                    progress=progress))
            w = self.interpreter.world()
            world = M.world(w) if w else None

            def show():
                self.last_results = ("classical", evaluations, world)
                self.result_model = None
                self.interpreter.show_results(renderers.classical_library_result(evaluations, world))
            self._show(show)
            return
        evaluations = self._compute(
            f"Checking {len(formulas)} formulas in {M.name}…", M,
            lambda progress: evaluate_formulas([f.formula for f in formulas], M, [f.name for f in formulas],
                                               progress=progress))
        w = self.interpreter.world()
        world = M.world(w) if w else None
        self._show(lambda: self._show_library(evaluations, world))

    # ------------------------------------------------------------------ LaTeX export
    @handle_ui_errors
    def export_latex(self, kind: str, name: str) -> None:
        obj = self.repo.get(kind, name)
        diagram, tables = EXPORT_PARTS[kind]
        gen = (lambda d, t, standalone: latex_export.export_object(kind, obj, diagram=d, tables=t,
                                                                   standalone=standalone))
        title = KIND_BY_KEY[kind].title
        ExportDialog(f"{title} {name}", GROUP_OF_KIND[kind], f"{title}_{name}", gen, diagram, tables, self).exec()

    @handle_ui_errors
    def export_results(self, _checked: bool = False) -> None:
        if not self.last_results:
            return
        if self.last_results[0] == "classical":
            _, evaluations, world = self.last_results
            fm = evaluations[0].fmodel

            def gen_classical(_d, _t, standalone):
                body = latex_export.classical_tex(evaluations, world)
                return latex_export.document(body) if standalone else body
            ExportDialog(f"classical results in {fm.name}", RESULTS, f"Classical_{fm.name}", gen_classical,
                         False, False, self).exec()
            return
        if self.last_results[0] == "library":
            _, evaluations, filters, world = self.last_results
            M = evaluations[0].model

            def gen(_d, _t, standalone):
                body = latex_export.library_tex(evaluations, filters, world)
                return latex_export.document(body) if standalone else body
            ExportDialog(f"formula library in {M.name}", RESULTS, f"Library_{M.name}", gen, False, False, self).exec()
            return
        _, ev, filters = self.last_results
        stem = ("Compare_" if len(filters) > 1 else "Results_") + ev.model.name

        def gen(_d, _t, standalone):
            body = latex_export.results_tex(ev.formula, ev.model, ev.values, filters, ev.world)
            return latex_export.document(body) if standalone else body
        ExportDialog(f"results in {ev.model.name}", RESULTS, stem, gen, False, False, self).exec()
