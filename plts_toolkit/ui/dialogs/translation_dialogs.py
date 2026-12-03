"""Sentences along signature morphisms: translate a saved formula."""

from __future__ import annotations

from typing import List

from plts_toolkit.core.logic import NamedFormula
from plts_toolkit.core.logic.translation import translate_formula
from plts_toolkit.ui.dialogs.base import ObjectDialog
from plts_toolkit.ui.math_view import MathView
from plts_toolkit.ui.widgets import SearchableCombo


def morphisms_from(repo, signature: str) -> List[str]:
    """Signature morphisms σ : Σ → Σ' with Σ = `signature`."""
    out = []
    for n in repo.names("signature_morphism"):
        try:
            if repo.get("signature_morphism", n).source.name == signature:
                out.append(n)
        except (KeyError, ValueError):
            continue
    return out


def _math(latex: str) -> str:
    return r"\(" + latex.replace("&", "&amp;").replace("<", "&lt;") + r"\)"


class TranslateFormulaDialog(ObjectDialog):
    """σ(φ) for a saved φ, saved as a formula of the target signature."""
    kind = "formula"

    def __init__(self, repo, formula: NamedFormula, parent=None):
        super().__init__(repo, parent, title=f"Translate '{formula.name}'",
                         intro="σ(φ) renames the propositions and actions of φ along σ : Σ → Σ'.",
                         about="The translation is a sentence of the target signature Σ': "
                               "(M'|σ, w ⊨ᴾ φ) = (M', w ⊨ᴾ σ(φ)) for every Σ'-model M'.")
        self.formula = formula
        self.resize(560, 300)
        self.combo_sigma = SearchableCombo(morphisms_from(repo, formula.signature.name))
        self.form.insertRow(0, "&Morphism σ:", self.combo_sigma)
        self.preview = MathView(padding="2px 6px")
        self.preview.setFixedHeight(64)
        self.form.addRow("", self.preview)
        self.desc = self.add_description("")
        self.combo_sigma.currentTextChanged.connect(self.update_preview)
        self.add_buttons()
        if not self.combo_sigma.count():
            self.show_note(f"No signature morphism starts at {formula.signature.name}: create one with "
                           "File → New → Signature Morphism….")
        self.update_preview()

    def _sigma(self):
        name = self.combo_sigma.value()
        if not name:
            raise ValueError("Choose a signature morphism.")
        return self.repo.get("signature_morphism", name)

    def update_preview(self, *_args) -> None:
        name = self.combo_sigma.value()
        if not name:
            self.preview.set_html("")
            return
        sigma = self.repo.get("signature_morphism", name)
        if not self.name_input.text().strip() or self.name_input.text().startswith(f"{self.formula.name}_"):
            self.name_input.setText(f"{self.formula.name}_{name}")
        phi = self.formula.formula
        self.preview.set_html(_math(r"\varphi = " + phi.to_latex()) + "<br>"
                              + _math(r"\sigma(\varphi) = " + phi.translate(sigma).to_latex())
                              + f" <span class='muted small'>over {sigma.target.name}</span>")

    def build(self) -> NamedFormula:
        name = self.name()
        desc = self.desc.toPlainText().strip()
        return translate_formula(self.formula, self._sigma(), name, desc or None)


__all__ = ["TranslateFormulaDialog", "morphisms_from"]
