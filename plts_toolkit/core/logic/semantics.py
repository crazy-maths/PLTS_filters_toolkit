"""Satisfaction (Definition 3) and global satisfaction (1), with the abbreviations of Section 2.

    (w ⊨ ⊥)        = (0, 1)                     ⊤ = ¬⊥, so (w ⊨ ⊤) = (1, 0)
    (w ⊨ p)        = V(w, p)
    (w ⊨ ¬φ)       = ~(w ⊨ φ)
    (w ⊨ φ ∧ φ')   = (w ⊨ φ) ⊓ (w ⊨ φ')           (⊓ of the twist structure)
    (w ⊨ ⟨a⟩φ)     = ⊔_{v ∈ W} R(w, a, v) ⊙ (v ⊨ φ)
    φ ∨ φ' = ¬(¬φ ∧ ¬φ'),   φ ▷ φ' = ¬(φ ∧ ¬φ'),   φ ▷◁ φ' = (φ ▷ φ') ∧ (φ' ▷ φ),   [a]φ = ¬⟨a⟩¬φ
    (M ⊨ φ)        = ⊓_{w ∈ W} (w ⊨ φ)

In the formula syntax: ~ ¬, & ∧, | ∨, -> ▷, <-> ▷◁, <a> ⟨a⟩, [a], 0 ⊥, 1 ⊤.
⟨a⟩ ranges over the successors with R(w, a, v) ≠ (0, 1) only: (0, 1) ⊙ x = (0, 1), the unit of ⊔,
so the other states do not change the join.
Toolkit extension: M ⊨_F φ at w iff (w ⊨ φ) ∈ F for a twist filter F.
"""

from __future__ import annotations

from typing import Dict, Tuple, Union

from plts_toolkit.core.algebra.filters import TwistFilter
from plts_toolkit.core.algebra.twist import Pair
from plts_toolkit.core.errors import ValidationError
from plts_toolkit.core.institution.frame import World, WorldRef
from plts_toolkit.core.institution.model import Model
from plts_toolkit.core.logic.parser import parse
from plts_toolkit.core.logic.syntax import And, Atom, Box, Const, Diamond, Formula, Iff, Implies, Not, Or

FormulaLike = Union[Formula, str]


def as_formula(formula: FormulaLike) -> Formula:
    return parse(formula) if isinstance(formula, str) else formula


def check_signature(formula: Formula, model: Model) -> None:
    """φ must be a Σ-sentence of the model's signature."""
    sig = model.signature
    errors = [f"Proposition '{p}' is not in signature '{sig.name}'." for p in sorted(formula.atoms() - sig.propositions)]
    errors += [f"Action '{a}' is not in signature '{sig.name}'." for a in sorted(formula.actions() - sig.actions)]
    if errors:
        raise ValidationError(errors)


class _Evaluator:
    def __init__(self, model: Model):
        self.m = model
        self.T = model.twist_structure
        self.cache: Dict[Tuple[int, World], Pair] = {}

    def __call__(self, f: Formula, w: World) -> Pair:
        key = (id(f), w)
        if key not in self.cache:
            self.cache[key] = self._eval(f, w)
        return self.cache[key]

    def _diamond(self, action: str, f: Formula, w: World, negate_arg: bool = False) -> Pair:
        T = self.T
        arg = (lambda v: T.neg(self(f, v))) if negate_arg else (lambda v: self(f, v))
        return T.join_all(T.product(wt, arg(v)) for v, wt in self.m.successors(action, w).items())

    def _eval(self, f: Formula, w: World) -> Pair:
        T = self.T
        if isinstance(f, Const):
            return T.top if f.top else T.bottom
        if isinstance(f, Atom):
            return self.m.value(w, f.name)
        if isinstance(f, Not):
            return T.neg(self(f.arg, w))
        if isinstance(f, And):
            return T.meet(self(f.left, w), self(f.right, w))
        if isinstance(f, Or):        # ¬(¬φ ∧ ¬φ')
            return T.neg(T.meet(T.neg(self(f.left, w)), T.neg(self(f.right, w))))
        if isinstance(f, Implies):   # ¬(φ ∧ ¬φ')
            return T.neg(T.meet(self(f.left, w), T.neg(self(f.right, w))))
        if isinstance(f, Iff):       # (φ ▷ φ') ∧ (φ' ▷ φ)
            a, b = self(f.left, w), self(f.right, w)
            return T.meet(T.neg(T.meet(a, T.neg(b))), T.neg(T.meet(b, T.neg(a))))
        if isinstance(f, Diamond):
            return self._diamond(f.action, f.arg, w)
        if isinstance(f, Box):
            return T.neg(self._diamond(f.action, f.arg, w, negate_arg=True))
        raise TypeError(f"Unknown formula node {f!r}.")


def evaluate(formula: FormulaLike, model: Model, world: WorldRef) -> Pair:
    f = as_formula(formula)
    check_signature(f, model)
    return _Evaluator(model)(f, model.world(world))


def evaluate_all(formula: FormulaLike, model: Model) -> Dict[World, Pair]:
    f = as_formula(formula)
    check_signature(f, model)
    ev = _Evaluator(model)
    return {w: ev(f, w) for w in model.worlds}


def global_value(formula: FormulaLike, model: Model) -> Pair:
    return model.twist_structure.meet_all(evaluate_all(formula, model).values())


def designated(value: Pair, twist_filter: TwistFilter) -> bool:
    return value in twist_filter
