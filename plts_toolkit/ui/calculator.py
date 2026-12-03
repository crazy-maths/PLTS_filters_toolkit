"""Algebra calculator window: evaluate expressions and show operation tables
for a lattice or a twist structure."""

from __future__ import annotations

from html import escape
from typing import Optional

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QStandardItem, QStandardItemModel
from PyQt6.QtWidgets import (QComboBox, QDialog, QGridLayout, QHBoxLayout, QListWidget, QPushButton, QTabWidget,
                             QTextBrowser, QVBoxLayout, QWidget)

from plts_toolkit.core.algebra import calculator as calc_module
from plts_toolkit.core.algebra.calculator import Calculator, CalcError
from plts_toolkit.persistence import Repository
from plts_toolkit.core.latex import tex_element, tex_name, tex_pair, tex_text
from plts_toolkit.ui.math_view import MathView
from plts_toolkit.ui.widgets import HistoryLineEdit, SearchableCombo, button, label, table_view

NO_FILTER = "(no filter)"
LATTICE_KEYS = [("⊓", " & ", "meet"), ("⊔", " | ", "join"), ("→", " -> ", "implication"),
                ("¬", "~", "pseudo-complement x → 0"), ("≤", " <= ", "order"), ("=", " = ", "equal"),
                ("(", "(", ""), (")", ")", ""), ("⊤", "TOP", "top"), ("⊥", "BOT", "bottom")]
TWIST_KEYS = [("⫽", "~", "negation ⫽(x, y) = (y, x)"), ("⩎", " & ", "meet of A²"), ("⩏", " | ", "join of A²"),
              ("⊙", " * ", "product"), ("⇒", " => ", "implication ⇒ (right adjoint of ⊙)"),
              ("▷", " -> ", "x ▷ y = ⫽(x ⩎ ⫽y)"), ("▷◁", " <-> ", "(x ▷ y) ⩎ (y ▷ x)"), ("⊗", "kmeet(", "consensus kmeet(x, y)"),
              ("⊕", "kjoin(", "gullibility kjoin(x, y)"), ("≤t", " <= ", "truth order"), ("≤k", " <=k ", "knowledge order"),
              ("=", " = ", "equal"), ("(", "(", ""), (",", ", ", "pair separator"), (")", ")", ""),
              ("⊤", "TOP", "top (1,0)"), ("⊥", "BOT", "bottom (0,1)")]


class CalculatorWindow(QDialog):
    def __init__(self, repo: Repository, parent: QWidget = None, start: Optional[str] = None):
        super().__init__(parent)
        self.setWindowTitle("Algebra calculator")
        # A tool window of the main window: it stays above it and is minimized and restored with it, so it
        # cannot get lost behind it; Ctrl+K brings the one calculator back (see MainWindow.open_calculator).
        self.setWindowFlags(Qt.WindowType.Tool | Qt.WindowType.WindowTitleHint | Qt.WindowType.WindowCloseButtonHint
                            | Qt.WindowType.WindowMaximizeButtonHint)
        self.resize(760, 640)
        self.repo = repo
        self.calc: Optional[Calculator] = None

        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        top.addWidget(label("&Structure:", wrap=False))
        self.structure = SearchableCombo(self._structures())
        top.itemAt(0).widget().setBuddy(self.structure)
        self.structure.currentTextChanged.connect(lambda _: self.select_structure())
        top.addWidget(self.structure, 2)
        top.addWidget(label("&Filter:", wrap=False))
        self.filter = QComboBox()
        self.filter.setToolTip("Also check whether results lie in this filter")
        top.itemAt(2).widget().setBuddy(self.filter)
        top.addWidget(self.filter, 1)
        lay.addLayout(top)

        self.tabs = QTabWidget()
        lay.addWidget(self.tabs, 1)
        self.tabs.addTab(self._evaluate_tab(), "Evaluate")
        self.tabs.addTab(self._tables_tab(), "Operation tables")
        ref = QTextBrowser()
        ref.setPlainText(calc_module.__doc__.strip())
        self.tabs.addTab(ref, "Syntax")
        if start:
            self.structure.setCurrentText(start)
        self.select_structure()
        self.expr.setFocus()

    def _structures(self):
        return ([f"Lattice: {n}" for n in self.repo.names("lattice")]
                + [f"Twist structure: {n}" for n in self.repo.names("twist_structure")])

    def bring_back(self) -> None:
        """Shows the calculator again (restored if minimized, raised, focused), keeping what it shows;
        the list of structures is re-read, as some may have been created or deleted since."""
        before = self.structure.value()
        self.structure.set_items(self._structures(), keep=before)
        if self.structure.value() != before:
            self.select_structure()
        self.showNormal() if self.isMinimized() else self.show()
        self.raise_()
        self.activateWindow()
        self.expr.setFocus()

    # ----------------------------------------------------------- evaluate tab
    def _evaluate_tab(self) -> QWidget:
        tab = QWidget()
        lay = QVBoxLayout(tab)
        self.elements_box = QHBoxLayout()
        lay.addWidget(label("Elements (click to insert):", "section"))
        lay.addLayout(self.elements_box)
        lay.addWidget(label("Operations:", "section"))
        self.keys_grid = QGridLayout()
        lay.addLayout(self.keys_grid)
        self.expr = HistoryLineEdit()
        self.expr.setAccessibleName("Expression")
        self.expr.setPlaceholderText("Expression, e.g.  (1, 1/2) * ~(1/2, 0)   or   1/2 -> 0   — Enter to evaluate")
        self.expr.returnPressed.connect(self.evaluate)
        row = QHBoxLayout()
        row.addWidget(self.expr, 1)
        row.addWidget(button("Evaluate", self.evaluate, primary=True))
        lay.addLayout(row)
        self.result = MathView(padding="4px 8px", placeholder="The result appears here.")
        self.result.setAccessibleName("Result")
        self.result.setFixedHeight(58)
        self.result_text = ""          # the last result as plain text (also used by tests)
        lay.addWidget(self.result)
        lay.addWidget(label("History (double-click to reuse):", "section"))
        self.history = QListWidget()
        self.history.setAccessibleName("Calculation history")
        self.history.itemDoubleClicked.connect(
            lambda it: (self.expr.setText(it.data(Qt.ItemDataRole.UserRole)), self.expr.setFocus()))
        lay.addWidget(self.history, 1)
        return tab

    def _clear(self, layout) -> None:
        while layout.count():
            w = layout.takeAt(0).widget()
            if w:
                w.deleteLater()

    def select_structure(self) -> None:
        text = self.structure.value()
        self._clear(self.elements_box)
        self._clear(self.keys_grid)
        self.filter.clear()
        if not text:
            self.calc = None
            self.show_message("Create a lattice or twist structure first." if not self.structure.count() else "")
            return
        kind, name = ("lattice", text[len("Lattice: "):]) if text.startswith("Lattice: ") \
            else ("twist_structure", text[len("Twist structure: "):])
        self.calc = Calculator(self.repo.get(kind, name))
        L = self.calc.lattice
        if not L.is_finite:
            self.elements_box.addWidget(label(f"{L.describe()} — e.g.", "hint", wrap=False))
        for e in (L.elements if L.is_finite else L.examples()):
            b = QPushButton(e)
            b.setToolTip(f"Insert element {e}")
            b.clicked.connect(lambda _, t=e: self.insert(t))
            self.elements_box.addWidget(b)
        self.elements_box.addStretch()
        keys = TWIST_KEYS if self.calc.twist else LATTICE_KEYS
        for i, (sym, text_, tip) in enumerate(keys):
            b = QPushButton(sym)
            b.setProperty("symbol", True)
            b.setToolTip(f"{tip}  —  {text_.strip()}" if tip else text_)
            b.setAccessibleName(tip or text_)
            b.clicked.connect(lambda _, t=text_: self.insert(t))
            self.keys_grid.addWidget(b, i // 10, i % 10)
        self.filter.addItem(NO_FILTER)
        lattice_filters = [n for n in self.repo.names("lattice_filter")
                           if self.repo.lattice_of("lattice_filter", n) == L.name]
        if self.calc.twist:
            self.filter.addItems([n for n in self.repo.names("twist_filter")
                                  if self.repo.lattice_of("twist_filter", n) == L.name])
        else:
            self.filter.addItems(lattice_filters)
        kind_text = f"twist structure over {L.name}" if self.calc.twist else "lattice"
        self.tabs.setTabEnabled(1, L.is_finite)
        self.tabs.setTabToolTip(1, "" if L.is_finite else "Operation tables need a finite lattice.")
        self.show_message("")
        self.result.setToolTip(f"Calculating in the {kind_text}.")
        self.fill_ops()
        self.show_table()

    def insert(self, text: str) -> None:
        self.expr.insert(text)
        self.expr.setFocus()

    def evaluate(self) -> None:
        if not self.calc:
            return
        text = self.expr.text().strip()
        try:
            value = self.calc.evaluate(text)
        except (CalcError, ValueError) as e:
            self.show_message(str(e), error=True)
            return
        out = Calculator.format(value)
        member, member_tex = "", ""
        F = self._filter()
        if F is not None and not isinstance(value, bool):
            inside = value in F
            member = f"   {'∈' if inside else '∉'} {F.name}"
            member_tex = (r" \in " if inside else r" \notin ") + tex_name(F.name)
        if isinstance(value, bool):
            tex = r"\text{" + ("true" if value else "false") + "}"
        else:
            tex = tex_pair(value) if isinstance(value, tuple) else tex_element(value)
        expr_tex = r"\texttt{" + tex_text(text, greek=False) + "}"
        self.result.set_html("<div style='font-size:1.3em;'>" + escape(r"\(" + expr_tex + " = " + tex + member_tex
                                                                     + r"\)", quote=False) + "</div>")
        self.result_text = f"= {out}{member}"
        self.expr.remember()
        item_text = f"{text}   =   {out}{member}"
        self.history.insertItem(0, item_text)
        self.history.item(0).setData(Qt.ItemDataRole.UserRole, text)

    def show_message(self, text: str, error: bool = False) -> None:
        color = MathView.colors["error"] if error else MathView.colors["muted"]
        self.result.set_html(f"<span style='color:{color};'>{escape(text)}</span>" if text else "")
        self.result_text = text

    def _filter(self):
        name = self.filter.currentText()
        if not name or name == NO_FILTER:
            return None
        return self.repo.get("twist_filter" if self.calc.twist else "lattice_filter", name)

    # -------------------------------------------------------------- tables tab
    def _tables_tab(self) -> QWidget:
        tab = QWidget()
        lay = QVBoxLayout(tab)
        row = QHBoxLayout()
        row.addWidget(label("Operation:", wrap=False))
        self.op = QComboBox()
        self.op.currentIndexChanged.connect(lambda _: self.show_table())
        row.addWidget(self.op, 1)
        lay.addLayout(row)
        self.table_model = QStandardItemModel()
        self.table = table_view(self.table_model, stretch=False)
        self.table.setEditTriggers(self.table.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(self.table.SelectionBehavior.SelectItems)
        lay.addWidget(self.table, 1)
        lay.addWidget(label("Row x, column y: the cell is x op y.", "hint"))
        return tab

    def fill_ops(self) -> None:
        self.op.blockSignals(True)
        self.op.clear()
        for o in self.calc.operations:
            self.op.addItem(f"{o.symbol}   {o.description}", o.key)
        self.op.blockSignals(False)

    def show_table(self) -> None:
        if not self.calc or self.op.currentData() is None or not self.calc.lattice.is_finite:
            self.table_model.clear()
            return
        head, rows = self.calc.table(self.op.currentData())
        self.table_model.clear()
        self.table_model.setHorizontalHeaderLabels(head[1:])
        for r in rows:
            items = []
            for x in r[1:]:
                it = QStandardItem(x)
                it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                items.append(it)
            self.table_model.appendRow(items)
        self.table_model.setVerticalHeaderLabels([r[0] for r in rows])
        self.table.resizeColumnsToContents()
