"""The formula library: named sentences of a signature, and their evaluation in a model under
several twist filters at once.

A saved formula is a Σ-sentence (an element of Sen(Σ)): it uses only the propositions and actions of
its signature Σ, so it can be evaluated in every Σ-model. `Evaluation` holds φ's value at the states
of a model and reads it through any number of twist filters, which is what the comparison of filters
and the batch check show:

    (M ⊨ φ)   = ⩎_{w ∈ W} (w ⊨ φ)                      the global value (meet in ≤t)
    M ⊨_F φ   iff (M ⊨ φ) ∈ F                           designated by the twist filter F
    #{w ∈ W : (w ⊨ φ) ∈ F}                              the states where F designates φ
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence

from plts_toolkit.core.algebra.filters import TwistFilter
from plts_toolkit.core.algebra.twist import Pair
from plts_toolkit.core.errors import ValidationError
from plts_toolkit.core.institution.frame import World
from plts_toolkit.core.institution.model import Model
from plts_toolkit.core.institution.signature import Signature
from plts_toolkit.core.logic.parser import ParseError, parse
from plts_toolkit.core.logic.fast import FastEvaluator
from plts_toolkit.core.logic.semantics import _Evaluator, check_signature
from plts_toolkit.core.logic.syntax import Formula


class NamedFormula:
    """A named Σ-sentence with an optional description (LaTeX allowed between $…$)."""

    def __init__(self, name: str, signature: Signature, text: str, description: str = ""):
        self.name = name.strip()
        self.signature = signature
        self.text = " ".join(text.split())
        self.description = description
        errors = [] if self.name else ["A formula needs a name."]
        try:
            self.formula: Formula = parse(self.text)
        except ParseError as e:
            raise ValidationError(errors + [f"The formula cannot be read: {e}"]) from None
        errors += [f"Proposition '{p}' is not in signature '{signature.name}'."
                   for p in sorted(self.formula.atoms() - signature.propositions)]
        errors += [f"Action '{a}' is not in signature '{signature.name}'."
                   for a in sorted(self.formula.actions() - signature.actions)]
        if errors:
            raise ValidationError(errors)

    def to_latex(self) -> str:
        return self.formula.to_latex()

    def __repr__(self) -> str:
        return f"NamedFormula({self.name!r}, {self.signature.name!r}, {self.text!r})"


class Evaluation:
    """φ evaluated in a model, either at every state (global) or at one state (local)."""

    def __init__(self, formula: Formula, model: Model, values: Dict[World, Pair], name: str = "",
                 world: Optional[World] = None):
        self.formula, self.model, self.values, self.name, self.world = formula, model, values, name, world

    @property
    def is_local(self) -> bool:
        return self.world is not None

    @property
    def value(self) -> Pair:
        """(w ⊨ φ) for a local evaluation, (M ⊨ φ) = ⩎_w (w ⊨ φ) for a global one."""
        if self.is_local:
            return self.values[self.world]
        return self.model.twist_structure.meet_all(self.values.values())

    def designated(self, F: TwistFilter) -> bool:
        """M ⊨_F φ (global), or w ⊨_F φ (local)."""
        return self.value in F

    def designated_states(self, F: TwistFilter) -> List[World]:
        return [w for w, v in self.values.items() if v in F]

    def count(self, F: TwistFilter) -> int:
        return sum(1 for v in self.values.values() if v in F)


def evaluate_formulas(formulas: Sequence[Formula], model: Model, names: Sequence[str] = (),
                      world: Optional[str] = None, progress=None) -> List[Evaluation]:
    """Evaluates several formulas in one model, at every state or (given `world`) at one state.
    Global evaluation uses the bottom-up evaluator of fast.py; `progress(done, total)` is called
    regularly and may raise fast.Cancelled."""
    label = lambda i: names[i] if i < len(names) else ""  # noqa: E731
    if world is not None:
        ev = _Evaluator(model)
        w = model.world(world)
        out = []
        for i, f in enumerate(formulas):
            check_signature(f, model)
            out.append(Evaluation(f, model, {w: ev(f, w)}, label(i), w))
        return out
    values = FastEvaluator(model).evaluate(list(formulas), progress)
    return [Evaluation(f, model, v, label(i)) for i, (f, v) in enumerate(zip(formulas, values))]
