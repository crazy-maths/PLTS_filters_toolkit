"""Sentences along signature morphisms: translate a saved formula, and check the satisfaction condition."""

from __future__ import annotations

from html import escape
from typing import List

from PyQt6.QtWidgets import QDialog, QDialogButtonBox, QFormLayout, QLineEdit, QVBoxLayout

from plts_toolkit.core.logic import NamedFormula, ParseError, parse
from plts_toolkit.core.logic.translation import translate_formula
from plts_toolkit.ui.dialogs.base import ObjectDialog
from plts_toolkit.ui.error_dialogs import bullet_html, error_lines
from plts_toolkit.ui.math_view import MathView
from plts_toolkit.ui.widgets import SearchableCombo, button, label, set_role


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


def models_over(repo, signature: str) -> List[str]:
    out = []
    for n in repo.names("model"):
        try:
            if repo.signature_of("model", n) == signature:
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
                         about="The translation is a sentence of the target signature Σ'. By the satisfaction "
                               "condition, (M'|σ, w ⊨ᴾ φ) = (M', w ⊨ᴾ σ(φ)) for every Σ'-model M'.")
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


class SatisfactionConditionDialog(QDialog):
    """Chooses σ : Σ → Σ', a Σ'-model M' and a Σ-sentence φ (from the library or typed)."""

    def __init__(self, repo, parent=None, model: str = "", text: str = ""):
        super().__init__(parent)
        self.repo = repo
        self.setWindowTitle("Satisfaction condition")
        self.resize(600, 340)
        self.chosen = None    # (sigma, model, phi) after OK
        lay = QVBoxLayout(self)
        lay.addWidget(label("Checks (M'|σ, w ⊨ᴾ φ) = (M', w ⊨ᴾ σ(φ)) at every state w of a Σ'-model M': "
                            "the value of φ in the reduct equals the value of the translation in M'.", "hint"))
        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        self.combo_sigma = SearchableCombo(repo.names("signature_morphism"))
        self.combo_model = SearchableCombo()
        self.combo_library = SearchableCombo()
        self.text_input = QLineEdit(text)
        self.text_input.setPlaceholderText("A formula over the source signature Σ")
        form.addRow("&Morphism σ : Σ → Σ':", self.combo_sigma)
        form.addRow("&Model M' over Σ':", self.combo_model)
        form.addRow("From the &library:", self.combo_library)
        form.addRow("&Formula φ over Σ:", self.text_input)
        self.preview = MathView(padding="2px 6px")
        self.preview.setFixedHeight(64)
        form.addRow("", self.preview)
        lay.addLayout(form)
        self.problems = label("", "error")
        self.problems.hide()
        lay.addWidget(self.problems)
        box = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        box.addButton(button("Check", None, primary=True), QDialogButtonBox.ButtonRole.AcceptRole)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        lay.addWidget(box)
        self.combo_sigma.currentTextChanged.connect(self._sigma_changed)
        self.combo_library.currentTextChanged.connect(self._library_chosen)
        self.text_input.textChanged.connect(self.update_preview)
        self._wanted_model = model
        if model and repo.has("model", model):   # start with a morphism into the model's signature
            sig = repo.signature_of("model", model)
            for n in repo.names("signature_morphism"):
                if repo.get("signature_morphism", n).target.name == sig:
                    self.combo_sigma.setCurrentText(n)
                    break
        self._sigma_changed()

    def _sigma(self):
        n = self.combo_sigma.value()
        return self.repo.get("signature_morphism", n) if n else None

    def _sigma_changed(self, *_args) -> None:
        sigma = self._sigma()
        models = models_over(self.repo, sigma.target.name) if sigma else []
        self.combo_model.set_items(models, keep=self._wanted_model if self._wanted_model in models else None)
        names = [""] + ([n for n in self.repo.names("formula")
                         if self.repo.entry("formula", n).get("signature") == sigma.source.name] if sigma else [])
        self.combo_library.set_items(names, keep="")
        self.update_preview()

    def _library_chosen(self, name: str) -> None:
        if name and self.repo.has("formula", name):
            self.text_input.setText(self.repo.entry("formula", name)["formula"])

    def update_preview(self, *_args) -> None:
        sigma, text = self._sigma(), self.text_input.text().strip()
        try:
            phi = parse(text) if text else None
        except ParseError as e:
            self.preview.set_html(f"<span class='muted'>{escape(str(e))}</span>")
            return
        if not phi:
            self.preview.set_html("")
            return
        html = _math(r"\varphi = " + phi.to_latex())
        if sigma:
            try:
                html += "<br>" + _math(r"\sigma(\varphi) = " + phi.translate(sigma).to_latex())
            except (KeyError, ValueError):
                pass
        self.preview.set_html(html)

    def accept(self) -> None:
        try:
            sigma = self._sigma()
            if not sigma:
                raise ValueError("Choose a signature morphism (File → New → Signature Morphism…).")
            model = self.combo_model.value()
            if not model:
                raise ValueError(f"No PLTS model over {sigma.target.name} is saved; create one first.")
            text = self.text_input.text().strip()
            if not text:
                raise ValueError("Type a formula or choose one from the library.")
            phi = NamedFormula("φ", sigma.source, text).formula   # parses and checks the signature
            self.chosen = (sigma, self.repo.get("model", model), phi)
        except (ValueError, KeyError) as e:
            set_role(self.problems, "error")
            self.problems.setText(f"<p>Not ready:</p>{bullet_html(error_lines(e))}")
            self.problems.show()
            return
        super().accept()


__all__ = ["TranslateFormulaDialog", "SatisfactionConditionDialog", "morphisms_from", "models_over"]
