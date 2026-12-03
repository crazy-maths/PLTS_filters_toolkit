"""Dialogs for building large frames and models: generating states, and text import/export."""

from __future__ import annotations

from typing import List, Tuple

from PyQt6.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QHBoxLayout, QLineEdit,
                             QMessageBox, QPlainTextEdit, QRadioButton, QSpinBox, QVBoxLayout, QWidget)

from plts_toolkit.core.institution import generators as gen
from plts_toolkit.ui.widgets import button, label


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
