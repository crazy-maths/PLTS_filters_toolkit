"""Dialog for a saved formula of the library: a named Σ-sentence."""

from __future__ import annotations

from typing import Optional

from PyQt6.QtWidgets import QLineEdit

from plts_toolkit.core.errors import ValidationError
from plts_toolkit.core.logic import NamedFormula, ParseError, parse
from plts_toolkit.ui.dialogs.base import ObjectDialog
from plts_toolkit.ui.math_view import MathView
from plts_toolkit.ui.widgets import SearchableCombo, label


class FormulaDialog(ObjectDialog):
    kind = "formula"

    def __init__(self, repo, parent=None, text: str = "", signature: str = "", name: str = ""):
        super().__init__(repo, parent, title="Save formula to the library",
                         intro="A named formula of a signature Σ; it can be checked in every model of Σ.",
                         about="Saved formulas are sentences of Sen(Σ): they use only the propositions and "
                               "actions of Σ. Tick several in the library to check them together.")
        self.resize(560, 300)
        self.name_input.setText(name)
        self.name_input.setPlaceholderText("e.g. Safety, Liveness, P1")
        self.combo_sig = SearchableCombo(self.objects("signature"))
        if signature:
            self.combo_sig.setCurrentText(signature)
        self.form.addRow("&Signature:", self.combo_sig)
        self.text_input = QLineEdit(text)
        self.text_input.setAccessibleName("Formula")
        self.text_input.setPlaceholderText("e.g. [heads](Win1 | <pass>Win1)")
        self.form.addRow("&Formula:", self.text_input)
        self.preview = MathView(padding="2px 6px")
        self.preview.setAccessibleName("Formula preview")
        self.preview.setFixedHeight(42)
        self.form.addRow("", self.preview)
        self.check = label("", "hint")
        self.form.addRow("", self.check)
        self.desc = self.add_description("")
        self.text_input.textChanged.connect(self.update_preview)
        self.combo_sig.currentTextChanged.connect(self.update_preview)
        self.add_buttons()
        self.update_preview()
        (self.name_input if text else self.text_input).setFocus()

    def update_preview(self, *_args) -> None:
        text = self.text_input.text().strip()
        problem: Optional[str] = None
        try:
            phi = parse(text) if text else None
        except ParseError as e:
            phi, problem = None, str(e)
        self.preview.set_html(r"\(" + phi.to_latex().replace("&", "&amp;").replace("<", "&lt;") + r"\)" if phi else "")
        if phi and not problem and self.combo_sig.value():
            try:
                NamedFormula("check", self.repo.get("signature", self.combo_sig.value()), text)
            except ValidationError as e:
                problem = "; ".join(e.errors)
        self.check.setText(("✗ " + problem) if problem else "")

    def build(self) -> NamedFormula:
        name = self.name()
        if not self.combo_sig.value():
            raise ValueError("Choose a signature.")
        return NamedFormula(name, self.repo.get("signature", self.combo_sig.value()), self.text_input.text(),
                            self.desc.toPlainText().strip())
