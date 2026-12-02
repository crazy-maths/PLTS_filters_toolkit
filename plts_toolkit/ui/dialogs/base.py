"""Shared machinery for the "new object" dialogs.

A dialog subclass implements `build()`, which constructs the core object from
the widgets. Pressing OK calls `build()`; if the object violates its definition
the errors are listed and the dialog stays open, so nothing invalid is saved.
"""

from __future__ import annotations

from html import escape
from typing import Any, Iterable, List, Optional, Sequence

from PyQt6.QtCore import Qt, QTimer

from PyQt6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
                             QPlainTextEdit, QVBoxLayout, QWidget)

from plts_toolkit.persistence import KIND_BY_KEY, Repository
from plts_toolkit.ui.error_dialogs import bullet_html, error_lines
from plts_toolkit.ui.math_view import MathView
from plts_toolkit.ui.widgets import button, label, set_role


def parse_list(text: str) -> List[str]:
    """'a, b,c' -> ['a', 'b', 'c'] (order kept, duplicates removed)."""
    out: List[str] = []
    for x in (s.strip() for s in text.split(",")):
        if x and x not in out:
            out.append(x)
    return out


def fill_combo(combo: QComboBox, names: Iterable[str], keep: Optional[str] = None) -> None:
    keep = combo.currentText() if keep is None else keep
    combo.blockSignals(True)
    combo.clear()
    combo.addItems(list(names))
    idx = combo.findText(keep)
    if idx >= 0:
        combo.setCurrentIndex(idx)
    combo.blockSignals(False)


class ObjectDialog(QDialog):
    kind: str = ""  # key in persistence.KINDS

    def __init__(self, repo: Repository, parent: Optional[QWidget] = None, existing: Any = None,
                 title: Optional[str] = None, intro: str = "", about: str = ""):
        super().__init__(parent)
        self.repo = repo
        self.existing = existing
        self.result_object: Any = None
        self.setWindowTitle(title or (f"Edit {KIND_BY_KEY[self.kind].title}" if existing
                                      else f"New {KIND_BY_KEY[self.kind].title}"))
        self.layout_main = QVBoxLayout(self)
        self.layout_main.setSpacing(10)
        if intro or about:   # one line; the full explanation is the tooltip of ⓘ
            row = QHBoxLayout()
            row.addWidget(label(intro, "hint"), 1)
            if about:
                info = label("ⓘ", "hint", wrap=False)
                info.setToolTip(f"<p style='max-width:420px'>{escape(about)}</p>")
                info.setAccessibleDescription(about)
                row.addWidget(info)
            self.layout_main.addLayout(row)
        self.form = QFormLayout()
        self.form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        self.layout_main.addLayout(self.form)
        self.name_input = QLineEdit(existing.name if existing else "")
        self.name_input.setAccessibleName("Name")
        if existing:
            self.name_input.setReadOnly(True)
            self.name_input.setToolTip("Names cannot be changed: other objects refer to them.")
        self.form.addRow("&Name:", self.name_input)
        # errors and notes are shown here, above the buttons, instead of in message boxes
        self.problems = QLabel()
        self.problems.setObjectName("dialogProblems")
        self.problems.setWordWrap(True)
        self.problems.setTextFormat(Qt.TextFormat.RichText)
        self.problems.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.problems.hide()

    def add_description(self, text: str = "") -> QPlainTextEdit:
        """A description box; when it contains LaTeX ($…$, $$…$$, \\(…\\)) a typeset preview appears under it."""
        box = QPlainTextEdit(text)
        box.setPlaceholderText(r"Optional · LaTeX between $…$, e.g. $(\tfrac12, 0) \tleq (1, 0)$")
        box.setMaximumHeight(64)
        box.setTabChangesFocus(True)
        preview = MathView(padding="2px 6px")
        preview.setAccessibleName("Description preview")
        preview.setFixedHeight(54)
        self.form.addRow("Description:", box)
        self.form.addRow("", preview)

        def update() -> None:
            text = box.toPlainText()
            has_math = any(d in text for d in ("$", r"\(", r"\["))
            self.form.setRowVisible(preview, has_math)
            if has_math:
                preview.set_html(escape(text, quote=False).replace("\n", "<br>"))
        timer = QTimer(self)
        timer.setSingleShot(True)
        timer.setInterval(250)
        timer.timeout.connect(update)
        box.textChanged.connect(timer.start)
        update()
        return box

    def add_buttons(self, ok_text: str = "Save") -> None:
        self.layout_main.addWidget(self.problems)
        box = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        box.addButton(button(ok_text, None, primary=True), QDialogButtonBox.ButtonRole.AcceptRole)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        self.layout_main.addWidget(box)

    def add_note(self, text: str):
        w = label(text, "hint")
        self.layout_main.addWidget(w)
        return w

    def name(self) -> str:
        name = self.name_input.text().strip()
        if not name:
            self.name_input.setFocus()
            raise ValueError("A name is required.")
        if not self.existing and self.repo.has(self.kind, name):
            raise ValueError(f"A {KIND_BY_KEY[self.kind].title.lower()} named '{name}' already exists.")
        return name

    def objects(self, kind: str) -> Sequence[str]:
        return self.repo.names(kind)

    def build(self) -> Any:
        raise NotImplementedError

    def show_errors(self, e: Exception, intro: str = "This cannot be saved yet:") -> None:
        self._show_problems("error", f"<p>{escape(intro)}</p>{bullet_html(error_lines(e))}")

    def show_note(self, text: str) -> None:
        """A remark that needs no answer (e.g. names skipped), shown above the buttons."""
        self._show_problems("hint", escape(text))

    def clear_problems(self) -> None:
        self.problems.hide()
        self.problems.clear()

    def _show_problems(self, role: str, html: str) -> None:
        set_role(self.problems, role)
        self.problems.setText(html)
        self.problems.show()
        if self.problems.parent() is None:      # a dialog without add_buttons()
            self.layout_main.addWidget(self.problems)

    def accept(self) -> None:
        try:
            self.result_object = self.build()
        except (ValueError, KeyError) as e:  # ValidationError and RepositoryError are ValueErrors
            self.show_errors(e)
            return
        super().accept()
