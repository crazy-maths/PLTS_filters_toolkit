"""Dialogs for building large frames and models: generators and text import/export."""

from __future__ import annotations

import re
from typing import Dict, List, Sequence, Tuple

from PyQt6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog,
                             QFormLayout, QHBoxLayout, QLineEdit, QMessageBox, QPlainTextEdit, QRadioButton,
                             QSpinBox, QVBoxLayout, QWidget)

from plts_toolkit.core.algebra import Pair, TwistStructure
from plts_toolkit.core.institution import generators as gen
from plts_toolkit.ui.widgets import TwistValueField, button, label

RANDOM = "random (any non-bottom value)"


class _Dialog(QDialog):
    def __init__(self, title: str, parent: QWidget = None, ok_text: str = "OK"):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.lay = QVBoxLayout(self)
        self.form = QFormLayout()
        self.lay.addLayout(self.form)

    def finish(self, ok_text: str = "OK") -> None:
        box = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        ok = button(ok_text, self.accept, primary=True)
        box.addButton(ok, QDialogButtonBox.ButtonRole.AcceptRole)
        box.rejected.connect(self.reject)
        self.lay.addWidget(box)

    def accept(self) -> None:
        try:
            self.compute()
        except ValueError as e:
            QMessageBox.warning(self, self.windowTitle(), str(e))
            return
        super().accept()

    def compute(self) -> None:
        raise NotImplementedError


class GenerateStatesDialog(_Dialog):
    """prefix + numbers, e.g. s0 … s999."""

    def __init__(self, existing: int, parent=None):
        super().__init__("Generate states", parent)
        self.prefix = QLineEdit("s")
        self.count = QSpinBox()
        self.count.setRange(1, 1_000_000)
        self.count.setValue(100)
        self.count.setGroupSeparatorShown(True)
        self.start = QSpinBox()
        self.start.setRange(0, 10_000_000)
        self.start.setValue(existing)
        self.pad = QCheckBox("Pad numbers with zeros (s007 instead of s7)")
        self.short = QLineEdit()
        self.short.setPlaceholderText("optional, e.g. 'w' gives labels w0, w1, …")
        self.form.addRow("Name prefix:", self.prefix)
        self.form.addRow("How many:", self.count)
        self.form.addRow("First number:", self.start)
        self.form.addRow("", self.pad)
        self.form.addRow("Short label prefix:", self.short)
        self.preview = label("", "hint")
        self.lay.addWidget(self.preview)
        for w in (self.prefix, self.short):
            w.textChanged.connect(self.update_preview)
        for w in (self.count, self.start):
            w.valueChanged.connect(self.update_preview)
        self.pad.toggled.connect(self.update_preview)
        self.update_preview()
        self.finish("Add states")

    def _names(self, prefix: str) -> List[str]:
        return gen.state_names(prefix, self.count.value(), self.start.value(), self.pad.isChecked())

    def update_preview(self) -> None:
        n = self.count.value()
        names = gen.state_names(self.prefix.text(), min(n, 3), self.start.value(), False)
        last = gen.state_names(self.prefix.text(), n, self.start.value(), self.pad.isChecked())[-1:] if n > 3 else []
        self.preview.setText(f"Creates {n:,} states: {', '.join(names)}{', …, ' + last[0] if last else ''}")

    def compute(self) -> None:
        if not self.prefix.text().strip():
            raise ValueError("Give a name prefix.")
        names = self._names(self.prefix.text().strip())
        shorts = self._names(self.short.text().strip()) if self.short.text().strip() else [""] * len(names)
        self.rows: List[Tuple[str, str]] = list(zip(names, shorts))


class GenerateTransitionsDialog(_Dialog):
    def __init__(self, actions: Sequence[str], states: Sequence[str], T: TwistStructure, parent=None):
        super().__init__("Generate transitions", parent)
        self.states, self.T = list(states), T
        self.action = QComboBox()
        self.action.addItems(actions)
        self.pattern = QComboBox()
        for name, desc in gen.PATTERNS.items():
            self.pattern.addItem(f"{name} — {desc}", name)
        self.k = QSpinBox()
        self.k.setRange(0, max(1, len(states)))
        self.k.setValue(min(2, len(states)))
        self.p = QDoubleSpinBox()
        self.p.setRange(0, 1)
        self.p.setDecimals(4)
        self.p.setSingleStep(0.01)
        self.p.setValue(0.05)
        self.weight = TwistValueField(T, T.top, allow_random=True, random_label=RANDOM, skip_bottom=True)
        self.filter = QLineEdit()
        self.filter.setPlaceholderText("optional regular expression, e.g. ^s1 (empty = all states)")
        self.seed = QSpinBox()
        self.seed.setRange(0, 1_000_000)
        self.replace = QCheckBox("Replace the existing transitions of this action")
        self.form.addRow("Action:", self.action)
        self.form.addRow("Pattern:", self.pattern)
        self.form.addRow("Successors per state (k):", self.k)
        self.form.addRow("Probability (p):", self.p)
        self.form.addRow("Weight:", self.weight)
        self.form.addRow("Only states matching:", self.filter)
        self.form.addRow("Random seed:", self.seed)
        self.form.addRow("", self.replace)
        self.info = label("", "hint")
        self.lay.addWidget(self.info)
        self.pattern.currentIndexChanged.connect(self.update_info)
        self.weight.currentTextChanged.connect(self.update_info)
        for w in (self.k, self.seed):
            w.valueChanged.connect(self.update_info)
        self.p.valueChanged.connect(self.update_info)
        self.filter.textChanged.connect(self.update_info)
        self.update_info()
        self.finish("Generate")

    def selected_states(self) -> List[str]:
        pattern = self.filter.text().strip()
        if not pattern:
            return self.states
        try:
            rx = re.compile(pattern)
        except re.error as e:
            raise ValueError(f"Invalid regular expression: {e}") from None
        return [s for s in self.states if rx.search(s)]

    def update_info(self) -> None:
        name = self.pattern.currentData()
        self.k.setEnabled(name == "random successors")
        self.p.setEnabled(name == "random density")
        random_used = name.startswith("random") or self.weight.currentText() == RANDOM
        self.seed.setEnabled(random_used)
        try:
            n = len(self.selected_states())
        except ValueError as e:
            self.info.setText(str(e))
            return
        approx = {"chain": n - 1, "cycle": n if n > 1 else 0, "self-loops": n, "complete": n * n,
                  "random successors": n * self.k.value(), "random density": int(self.p.value() * n * n)}[name]
        self.info.setText(f"{n:,} states selected → about {max(approx, 0):,} transitions."
                          + (" The same seed always gives the same result." if random_used else ""))

    def compute(self) -> None:
        if not self.action.currentText():
            raise ValueError("The signature has no actions.")
        self.output = gen.transitions(self.pattern.currentData(), self.selected_states(), self.action.currentText(),
                                      self.T, self.weight.value(), self.k.value(), self.p.value(),
                                      self.seed.value())


class SetValuesDialog(_Dialog):
    def __init__(self, props: Sequence[str], states: Sequence[str], T: TwistStructure, parent=None):
        super().__init__("Set values", parent)
        self.states, self.T = list(states), T
        self.prop = QComboBox()
        self.prop.addItems(["(all propositions)"] + list(props))
        self.value = TwistValueField(T, T.top, allow_random=True, random_label="random (any value)")
        self.filter = QLineEdit()
        self.filter.setPlaceholderText("optional regular expression on state names (empty = all)")
        self.p = QDoubleSpinBox()
        self.p.setRange(0, 1)
        self.p.setDecimals(3)
        self.p.setValue(1.0)
        self.seed = QSpinBox()
        self.seed.setRange(0, 1_000_000)
        self.form.addRow("Proposition:", self.prop)
        self.form.addRow("Value:", self.value)
        self.form.addRow("States matching:", self.filter)
        self.form.addRow("Probability per state:", self.p)
        self.form.addRow("Random seed:", self.seed)
        self.lay.addWidget(label("Example: value (1,0) on states matching 'goal$' with probability 1.", "hint"))
        self.finish("Apply")

    def compute(self) -> None:
        props = [self.prop.itemText(i) for i in range(1, self.prop.count())] if self.prop.currentIndex() == 0 \
            else [self.prop.currentText()]
        value = self.value.value()
        try:
            self.output: Dict[Tuple[str, str], Pair] = {}
            for i, p in enumerate(props):
                self.output.update(gen.valuation(self.states, p, self.T, value, self.p.value(),
                                                 self.filter.text().strip(), self.seed.value() + i))
        except re.error as e:
            raise ValueError(f"Invalid regular expression: {e}") from None


class TextImportDialog(_Dialog):
    """Paste or load lines of text in one of the generators' formats."""

    def __init__(self, title: str, help_text: str, parse, parent=None, example: str = ""):
        super().__init__(title, parent)
        self.resize(560, 460)
        self.parse = parse
        self.lay.addWidget(label(help_text, "hint"))
        self.text = QPlainTextEdit()
        self.text.setPlaceholderText(example)
        self.lay.addWidget(self.text)
        row = QHBoxLayout()
        row.addWidget(button("Load from file…", self.load_file))
        row.addStretch()
        self.mode_add = QRadioButton("Add to the existing ones")
        self.mode_replace = QRadioButton("Replace the existing ones")
        self.mode_add.setChecked(True)
        row.addWidget(self.mode_add)
        row.addWidget(self.mode_replace)
        self.lay.addLayout(row)
        self.finish("Import")

    def load_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Load file", "", "Text or CSV (*.txt *.csv);;All files (*)")
        if path:
            with open(path, encoding="utf-8") as f:
                self.text.setPlainText(f.read())

    @property
    def replace(self) -> bool:
        return self.mode_replace.isChecked()

    def compute(self) -> None:
        self.output = self.parse(self.text.toPlainText())
        if not self.output:
            raise ValueError("Nothing to import.")


def export_text(parent: QWidget, default_name: str, text: str) -> None:
    path, _ = QFileDialog.getSaveFileName(parent, "Export", default_name, "CSV (*.csv);;Text (*.txt)")
    if path:
        with open(path, "w", encoding="utf-8") as f:
            f.write(text + "\n")
