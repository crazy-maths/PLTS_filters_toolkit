"""Sentences along signature morphisms, and the satisfaction condition of the institution.

For σ : Σ → Σ', a Σ-sentence φ translates to the Σ'-sentence σ(φ) (rename propositions by f and
actions by g). For every Σ'-model M' and state w the satisfaction condition says

    (M'|σ, w ⊨ φ) = (M', w ⊨ σ(φ))

where M'|σ is the reduct. `satisfaction_condition` computes both sides at every state.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

from plts_toolkit.core.algebra.twist import Pair
from plts_toolkit.core.errors import ValidationError
from plts_toolkit.core.institution.frame import World
from plts_toolkit.core.institution.model import Model
from plts_toolkit.core.institution.reduct import model_reduct
from plts_toolkit.core.institution.signature import SignatureMorphism
from plts_toolkit.core.logic.fast import FastEvaluator
from plts_toolkit.core.logic.library import NamedFormula
from plts_toolkit.core.logic.syntax import Formula


def translate_formula(f: NamedFormula, sigma: SignatureMorphism, name: Optional[str] = None,
                      description: Optional[str] = None) -> NamedFormula:
    """σ(φ) as a saved formula of the target signature."""
    if sigma.source != f.signature:
        raise ValidationError([f"'{sigma.name}' starts at '{sigma.source.name}', but formula '{f.name}' is "
                               f"over '{f.signature.name}'."])
    phi = f.formula.translate(sigma)
    return NamedFormula(name or f"{f.name}_{sigma.name}", sigma.target, str(phi),
                        f"Translation of '{f.name}' along '{sigma.name}'." if description is None else description)


@dataclass
class ConditionRow:
    state: World
    reduct_value: Pair        # (M'|σ, w ⊨ φ)
    translated_value: Pair    # (M', w ⊨ σ(φ))

    @property
    def holds(self) -> bool:
        return self.reduct_value == self.translated_value


@dataclass
class ConditionCheck:
    formula: Formula
    translated: Formula
    sigma: SignatureMorphism
    model: Model
    reduct: Model
    rows: List[ConditionRow]

    @property
    def holds(self) -> bool:
        return all(r.holds for r in self.rows)


def satisfaction_condition(phi: Formula, sigma: SignatureMorphism, model: Model, progress=None) -> ConditionCheck:
    """Both sides of (M'|σ, w ⊨ φ) = (M', w ⊨ σ(φ)) at every state of the Σ'-model `model`."""
    if model.signature != sigma.target:
        raise ValidationError([f"'{model.name}' is over '{model.signature.name}', but '{sigma.name}' targets "
                               f"'{sigma.target.name}'."])
    reduct = model_reduct(model, sigma)
    translated = phi.translate(sigma)
    left = FastEvaluator(reduct).evaluate([phi], progress)[0]
    right = FastEvaluator(model).evaluate([translated], progress)[0]
    rows = [ConditionRow(w, left[w], right[w]) for w in model.worlds]
    return ConditionCheck(phi, translated, sigma, model, reduct, rows)
