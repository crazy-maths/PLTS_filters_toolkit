"""Satisfaction panel: choose a PLTS model, a state and twist filters, type a formula, evaluate.

Several twist filters can be chosen at once: the results then show them side by side. The formula
library (left of the results) lists the saved formulas of the model's signature; ticked formulas are
checked together.
"""

from typing import Iterable, List, Sequence, Tuple

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWidgets import (QHBoxLayout, QListWidget, QListWidgetItem, QMenu, QPushButton, QSizePolicy, QSplitter,
                             QVBoxLayout, QWidget)

from plts_toolkit.ui.math_view import MathView
from plts_toolkit.ui.widgets import HistoryLineEdit, SearchableCombo, button, label, set_role

SYMBOLS = [("□", "[a]", "Box [a]φ"), ("◇", "<a>", "Diamond <a>φ"), ("¬", "~", "Negation ~φ"),
           ("▷", " -> ", "Material implication"), ("▷◁", " <-> ", "Material equivalence"),
           ("∧", " & ", "Weak meet"), ("∨", " | ", "Weak join"), ("⊥", "0", "Bottom"), ("⊤", "1", "Top")]
ROLE = Qt.ItemDataRole.UserRole


class _StayOpenMenu(QMenu):
    """A menu of check boxes that stays open while boxes are ticked (Esc or a click outside closes it)."""

    def mouseReleaseEvent(self, event):  # noqa: N802 (Qt API)
        action = self.activeAction()
        if action is not None and action.isCheckable() and action.isEnabled():
            action.trigger()
            return
        super().mouseReleaseEvent(event)


class FilterPicker(QPushButton):
    """Chooses any number of twist filters: none, one, or several to compare side by side.
    It looks like the other drop-downs (field and arrow); its list has a check box per filter."""
    changed = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setProperty("dropdown", True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAccessibleName("Twist filters")
        self.setToolTip("Choose a twist filter, or several to compare them side by side")
        self.menu_ = _StayOpenMenu(self)
        self.menu_.aboutToShow.connect(lambda: self.menu_.setMinimumWidth(self.width()))
        self.setMenu(self.menu_)
        self._names: List[str] = []
        self._checked: List[str] = []
        self._rebuild()

    def set_filters(self, names: Sequence[str]) -> None:
        self._names = list(names)
        self._checked = [n for n in self._checked if n in self._names]
        self._rebuild()

    def selected(self) -> List[str]:
        return [n for n in self._names if n in self._checked]

    def set_selected(self, names: Iterable[str]) -> None:
        names = set(names)
        self._checked = [n for n in self._names if n in names]
        self._rebuild()
        self.changed.emit()

    def _toggle(self, name: str, on: bool) -> None:
        if on and name not in self._checked:
            self._checked.append(name)
        elif not on and name in self._checked:
            self._checked.remove(name)
        self._update_text()
        self.changed.emit()

    def _rebuild(self) -> None:
        m = self.menu_
        m.clear()
        if not self._names:
            m.addAction("No twist filters on this lattice").setEnabled(False)
        else:
            m.addAction("Select all (compare)").triggered.connect(lambda: self.set_selected(self._names))
            m.addAction("Clear").triggered.connect(lambda: self.set_selected([]))
            m.addSeparator()
            for n in self._names:
                a = m.addAction(n)
                a.setCheckable(True)
                a.setChecked(n in self._checked)
                a.toggled.connect(lambda on, n=n: self._toggle(n, on))
        self._update_text()

    def _update_text(self) -> None:
        chosen = self.selected()
        if not chosen:
            text = "No filter"
        elif len(chosen) == 1:
            text = chosen[0]
        else:
            text = f"{len(chosen)} filters, compared"
        self.setText(self.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, max(self.width() - 44, 80)))
        self.setToolTip("\n".join(["Chosen twist filters:"] + chosen) if chosen else
                        "Choose a twist filter, or several to compare them side by side")

    def resizeEvent(self, event):  # noqa: N802 (Qt API) - the elided text follows the width
        super().resizeEvent(event)
        self._update_text()


class LibraryPanel(QWidget):
    """The saved formulas of the current model's signature, with check boxes for a joint check."""
    check_requested = pyqtSignal(list)    # names of the ticked formulas
    use_requested = pyqtSignal(str)
    delete_requested = pyqtSignal(str)
    translate_requested = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 4, 0)
        lay.addWidget(label("Formula library", "section"))
        self.info = label("", "hint")
        lay.addWidget(self.info)
        self.list = QListWidget()
        self.list.setAccessibleName("Saved formulas")
        self.list.itemDoubleClicked.connect(lambda it: self.use_requested.emit(it.data(ROLE)))
        self.list.itemChanged.connect(lambda _: self._update_buttons())
        self.list.currentItemChanged.connect(lambda *_: self._update_buttons())
        lay.addWidget(self.list, 1)
        row = QHBoxLayout()
        self.btn_all = button("Tick all", self.toggle_all, tooltip="Tick every formula, or none")
        row.addWidget(self.btn_all)
        self.btn_check = button("Check ticked", self._check, primary=True,
                                tooltip="Evaluate every ticked formula in the model, under the chosen filters")
        row.addWidget(self.btn_check)
        row.addStretch()
        self.btn_use = button("Use", self._use, tooltip="Put the formula in the formula box (or double-click it)")
        self.btn_delete = button("Delete…", self._delete, tooltip="Delete the selected formula from the library")
        self.btn_translate = button("Translate…", self._translate,
                                    tooltip="σ(φ) along a signature morphism σ, saved for the target signature")
        row.addWidget(self.btn_use)
        row.addWidget(self.btn_translate)
        row.addWidget(self.btn_delete)
        lay.addLayout(row)
        self.set_entries("", [])

    def set_entries(self, signature: str, entries: Sequence[Tuple[str, str, str]]) -> None:
        """entries: (name, formula text, description). Ticks are kept for names that remain."""
        ticked = set(self.ticked())
        self.signature = signature
        self.list.blockSignals(True)
        self.list.clear()
        for name, text, desc in entries:
            it = QListWidgetItem(f"{name}    {text}")
            it.setData(ROLE, name)
            it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            it.setCheckState(Qt.CheckState.Checked if name in ticked else Qt.CheckState.Unchecked)
            it.setToolTip(f"{text}\n{desc}" if desc else text)
            self.list.addItem(it)
        self.list.blockSignals(False)
        if not signature:
            self.info.setText("Choose a PLTS to see the formulas of its signature.")
        elif not entries:
            self.info.setText(f"No formulas saved for {signature} yet: type one and press Save.")
        else:
            self.info.setText(f"{len(entries)} formulas of {signature}. Tick some, then Check.")
        self._update_buttons()

    def ticked(self) -> List[str]:
        return [self.list.item(i).data(ROLE) for i in range(self.list.count())
                if self.list.item(i).checkState() == Qt.CheckState.Checked]

    def set_ticked(self, names: Iterable[str]) -> None:
        names = set(names)
        for i in range(self.list.count()):
            it = self.list.item(i)
            it.setCheckState(Qt.CheckState.Checked if it.data(ROLE) in names else Qt.CheckState.Unchecked)

    def toggle_all(self) -> None:
        all_names = [self.list.item(i).data(ROLE) for i in range(self.list.count())]
        self.set_ticked([] if len(self.ticked()) == len(all_names) else all_names)

    def current(self) -> str:
        it = self.list.currentItem()
        return it.data(ROLE) if it else ""

    def _update_buttons(self) -> None:
        self.btn_check.setEnabled(bool(self.ticked()))
        self.btn_use.setEnabled(bool(self.current()))
        self.btn_delete.setEnabled(bool(self.current()))
        self.btn_translate.setEnabled(bool(self.current()))
        self.btn_all.setEnabled(self.list.count() > 0)

    def _check(self) -> None:
        self.check_requested.emit(self.ticked())

    def _use(self) -> None:
        if self.current():
            self.use_requested.emit(self.current())

    def _translate(self) -> None:
        if self.current():
            self.translate_requested.emit(self.current())

    def _delete(self) -> None:
        if self.current():
            self.delete_requested.emit(self.current())


class InterpreterWidget(QWidget):
    local_requested = pyqtSignal()
    global_requested = pyqtSignal()
    model_changed = pyqtSignal(str)
    formula_edited = pyqtSignal(str)
    export_requested = pyqtSignal()
    save_requested = pyqtSignal()

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 8, 4)
        layout.addWidget(label("Satisfaction", "section"))

        row = QHBoxLayout()
        self.combo_models, self.combo_worlds = SearchableCombo(), SearchableCombo()
        self.filters = FilterPicker()
        for text, combo, name in (("PLTS:", self.combo_models, "Model"), ("State:", self.combo_worlds, "State"),
                                  ("Filters:", self.filters, "Twist filters")):
            lbl = label(text, wrap=False)
            lbl.setBuddy(combo)
            combo.setAccessibleName(name)
            row.addWidget(lbl)
            row.addWidget(combo, 1)
        self.combo_models.currentTextChanged.connect(lambda t: self.model_changed.emit(self.model()))
        layout.addLayout(row)

        symbols = QHBoxLayout()
        for sym, text, tip in SYMBOLS:
            b = QPushButton(sym)
            b.setProperty("symbol", True)
            b.setToolTip(f"{tip}  —  types {text.strip()}")
            b.setAccessibleName(tip)
            b.clicked.connect(lambda _, t=text: self.insert(t))
            symbols.addWidget(b)
        symbols.addStretch()
        layout.addLayout(symbols)

        entry = QHBoxLayout()
        self.formula_input = HistoryLineEdit()
        self.formula_input.setAccessibleName("Formula")
        self.formula_input.setPlaceholderText("Formula, e.g.  [heads](Win1 | <pass>Win1)")
        self.formula_input.setToolTip("Enter: value at the state · Ctrl+Enter: global value · ↑/↓: history")
        self.formula_input.returnPressed.connect(self.local_requested.emit)
        self.formula_input.textChanged.connect(self.formula_edited.emit)
        for seq in ("Ctrl+Return", "Ctrl+Enter"):
            QShortcut(QKeySequence(seq), self.formula_input, activated=self.global_requested.emit)
        QShortcut(QKeySequence("Ctrl+S"), self.formula_input, activated=self.save_requested.emit)
        entry.addWidget(self.formula_input, 1)
        self.btn_save = button("Save to library…", self.save_requested.emit,
                               tooltip="Keep this formula, with a name, for the model's signature (Ctrl+S)")
        entry.addWidget(self.btn_save)
        layout.addLayout(entry)
        self.preview = MathView(padding="2px 6px")
        self.preview.setAccessibleName("Formula preview")
        self.preview.setFixedHeight(42)
        self.preview.setVisible(False)
        layout.addWidget(self.preview)
        self.feedback = label("", "hint")
        layout.addWidget(self.feedback)

        buttons = QHBoxLayout()
        buttons.addWidget(button("Local satisfaction", self.local_requested.emit, primary=True,
                                 tooltip="Value at the chosen state (Enter)"))
        buttons.addWidget(button("Global satisfaction", self.global_requested.emit,
                                 tooltip="Meet of the values at all states (Ctrl+Enter)"))
        buttons.addStretch()
        self.btn_export = button("Export report…", self.export_requested.emit,
                                 tooltip="A LaTeX report of the results shown: values, filters, diagram, every state")
        self.btn_export.setEnabled(False)
        buttons.addWidget(self.btn_export)
        layout.addLayout(buttons)

        self.library = LibraryPanel()
        self.result = MathView(placeholder="Results appear here.")
        self.result.setAccessibleName("Results")
        split = QSplitter(Qt.Orientation.Horizontal)
        split.addWidget(self.library)
        split.addWidget(self.result)
        split.setStretchFactor(0, 1)
        split.setStretchFactor(1, 3)
        split.setSizes([260, 700])
        split.setChildrenCollapsible(True)
        layout.addWidget(split, 1)

    def insert(self, text: str) -> None:
        self.formula_input.insert(text)
        self.formula_input.setFocus()

    def set_formula(self, text: str) -> None:
        self.formula_input.setText(text)
        self.formula_input.setFocus()

    def set_preview(self, latex: str) -> None:
        """Shows the typed formula typeset (empty hides the preview)."""
        self.preview.setVisible(bool(latex))
        if latex:
            self.preview.set_html(r"\(" + latex.replace("&", "&amp;").replace("<", "&lt;") + r"\)")

    def set_feedback(self, text: str, ok: bool) -> None:
        set_role(self.feedback, "hint" if ok else "error")
        self.feedback.setVisible(bool(text))
        self.feedback.setText(text)
        self.formula_input.setProperty("invalid", not ok and bool(text))
        self.formula_input.style().unpolish(self.formula_input)
        self.formula_input.style().polish(self.formula_input)

    def show_results(self, html: str) -> None:
        self.result.set_html(html)
        self.btn_export.setEnabled(bool(html))

    def set_models(self, names: List[str]) -> None:
        before = self.model()
        self.combo_models.set_items(names)
        if self.model() != before or not names:
            self.model_changed.emit(self.model())

    def set_worlds(self, names: List[str], initial: str = "") -> None:
        self.combo_worlds.set_items(names, keep=initial if self.combo_worlds.value() not in names else None)

    def set_filters(self, names: List[str]) -> None:
        self.filters.set_filters(names)

    def model(self) -> str:
        return self.combo_models.value()

    def world(self) -> str:
        return self.combo_worlds.value()

    def library_signature(self) -> str:
        return self.library.signature

    def chosen_filters(self) -> List[str]:
        return self.filters.selected()

    def filter(self) -> str:
        """The first chosen filter ('' if none); kept for callers that need a single one."""
        chosen = self.filters.selected()
        return chosen[0] if chosen else ""

    def formula(self) -> str:
        return self.formula_input.text().strip()
