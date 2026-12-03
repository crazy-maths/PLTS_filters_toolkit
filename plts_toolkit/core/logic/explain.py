"""How a value (w ⊨ φ) is computed: the subformulas of φ at w, the rule of Definition 3 used at each
step, and for ⟨a⟩ and [a] the successors that take part:

    (w ⊨ ⟨a⟩ψ) = ⩏_v R(w, a, v) ⊙ (v ⊨ ψ)          the terms R(w, a, v) ⊙ (v ⊨ ψ), and which give the join
    (w ⊨ [a]ψ) = ⫽⩏_v R(w, a, v) ⊙ ⫽(v ⊨ ψ)         ([a]ψ = ¬⟨a⟩¬ψ)

Only successors with R(w, a, v) ≠ (0, 1) take part ((0, 1) ⊙ x = (0, 1), the unit of ⩏). The tree
stays at the state w; the value of ψ at a successor v can be explained in turn.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional

from plts_toolkit.core.algebra.twist import Pair
from plts_toolkit.core.institution.frame import World
from plts_toolkit.core.institution.model import Model
from plts_toolkit.core.logic.semantics import _Evaluator, check_signature
from plts_toolkit.core.logic.syntax import And, Atom, Box, Const, Diamond, Formula, Iff, Implies, Not, Or

MAX_SUCCESSORS = 200   # rows listed for one modal step


@dataclass
class Term:
    """One successor in a modal step: R(w, a, v), the argument at v (negated for [a]) and their ⊙."""
    state: World
    weight: Pair
    argument: Pair
    product: Pair
    gives_join: bool = False


@dataclass
class Step:
    formula: Formula
    world: World
    value: Pair
    rule: str                         # LaTeX: how the value is obtained from the parts
    children: List["Step"] = field(default_factory=list)
    terms: List[Term] = field(default_factory=list)
    more_terms: int = 0               # successors not listed (beyond MAX_SUCCESSORS)
    join: Optional[Pair] = None       # the join of the terms (before ~ for [a])
    argument: Optional[Formula] = None


def explain(formula: Formula, model: Model, world, limit: int = MAX_SUCCESSORS) -> Step:
    check_signature(formula, model)
    ev = _Evaluator(model)
    return _step(formula, model.world(world), model, ev, limit)


def _step(f: Formula, w: World, M: Model, ev: _Evaluator, limit: int) -> Step:
    T = M.twist_structure
    value = ev(f, w)
    if isinstance(f, Const):
        return Step(f, w, value, r"\top = (1, 0)" if f.top else r"\bot = (0, 1)")
    if isinstance(f, Atom):
        return Step(f, w, value, "V(w, p)")
    if isinstance(f, Not):
        return Step(f, w, value, r"\tneg(t, f) = (f, t)", [_step(f.arg, w, M, ev, limit)])
    if isinstance(f, And):
        return Step(f, w, value, r"x \tmeet y \text{ (meet in } \tleq)", _kids(f, w, M, ev, limit))
    if isinstance(f, Or):
        return Step(f, w, value, r"\tneg(\tneg x \tmeet \tneg y) = x \tjoin y", _kids(f, w, M, ev, limit))
    if isinstance(f, Implies):
        return Step(f, w, value, r"\tneg(x \tmeet \tneg y)", _kids(f, w, M, ev, limit))
    if isinstance(f, Iff):
        return Step(f, w, value, r"(\varphi \limp \psi) \wedge (\psi \limp \varphi)", _kids(f, w, M, ev, limit))
    if isinstance(f, (Diamond, Box)):
        box = isinstance(f, Box)
        succ = list(M.successors(f.action, w).items())
        terms = []
        for v, wt in succ:
            arg = ev(f.arg, v)
            if box:
                arg = T.neg(arg)
            terms.append(Term(v, wt, arg, T.product(wt, arg)))
        join = T.join_all(t.product for t in terms)
        for t in terms:
            t.gives_join = t.product == join
        rule = (r"\tneg \tbigjoin_v R(w,a,v) \odot \tneg(v \pmodels \psi)" if box
                else r"\tbigjoin_v R(w,a,v) \odot (v \pmodels \psi)")
        return Step(f, w, value, rule, terms=terms[:limit], more_terms=max(0, len(terms) - limit), join=join,
                    argument=f.arg)
    raise TypeError(f"Unknown formula node {f!r}.")


def _kids(f, w, M, ev, limit) -> List[Step]:
    return [_step(c, w, M, ev, limit) for c in f.children()]
