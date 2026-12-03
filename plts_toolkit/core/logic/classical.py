"""Classical satisfaction ⊨ in the crisp LTS M_F of a filtered model (paraconsistent ⊨ᴾ is in semantics.py).

M_F = (W, R_F, V_F) keeps the transitions and propositions whose value is in the twist filter F × A:

    w ⊨ ⊥            never                        w ⊨ ⊤  always
    w ⊨ p            iff  V(w, p) ∈ F × A
    w ⊨ ¬φ           iff  not w ⊨ φ
    w ⊨ φ ∧ ψ        iff  w ⊨ φ and w ⊨ ψ          (∨, ▷, ▷◁ classically: φ ▷ ψ = ¬(φ ∧ ¬ψ))
    w ⊨ ⟨a⟩φ         iff  some v with R(w, a, v) ∈ F × A has v ⊨ φ
    w ⊨ [a]φ         iff  every v with R(w, a, v) ∈ F × A has v ⊨ φ
    M_F ⊨ φ          iff  w ⊨ φ for every state w

The extension ⟦φ⟧ = {w : w ⊨ φ} is computed bottom-up as a set of states, one pass over the transitions per
modality, so it scales like the fast paraconsistent evaluator. A transition or value that is not stored is
(0, 1), which no twist filter contains (a prime filter is proper).
"""

from __future__ import annotations

from typing import Callable, Dict, FrozenSet, List, Optional, Sequence

from plts_toolkit.core.institution import FilteredModel, World
from plts_toolkit.core.logic.semantics import check_signature
from plts_toolkit.core.logic.syntax import And, Atom, Box, Const, Diamond, Formula, Iff, Implies, Not, Or


class _Extensions:
    def __init__(self, fm: FilteredModel):
        self.fm = fm
        self.all: FrozenSet[World] = frozenset(fm.worlds)
        self.cache: Dict[Formula, FrozenSet[World]] = {}
        self.edges: Dict[str, List] = {}

    def _edges(self, act: str):
        if act not in self.edges:
            self.edges[act] = [(w, v) for _, w, v in self.fm.transitions(act)]
        return self.edges[act]

    def __call__(self, f: Formula) -> FrozenSet[World]:
        hit = self.cache.get(f)
        if hit is None:
            hit = self.cache[f] = self._compute(f)
        return hit

    def _compute(self, f: Formula) -> FrozenSet[World]:
        if isinstance(f, Const):
            return self.all if f.top else frozenset()
        if isinstance(f, Atom):
            return frozenset(w for w in self.all if self.fm.holds(w, f.name))
        if isinstance(f, Not):
            return self.all - self(f.arg)
        if isinstance(f, And):
            return self(f.left) & self(f.right)
        if isinstance(f, Or):
            return self(f.left) | self(f.right)
        if isinstance(f, Implies):
            return (self.all - self(f.left)) | self(f.right)
        if isinstance(f, Iff):
            left, right = self(f.left), self(f.right)
            return (left & right) | (self.all - left - right)
        if isinstance(f, Diamond):
            target = self(f.arg)
            return frozenset(w for w, v in self._edges(f.action) if v in target)
        if isinstance(f, Box):
            target = self(f.arg)
            return self.all - frozenset(w for w, v in self._edges(f.action) if v not in target)
        raise TypeError(f"Unknown formula {f!r}")


def extension(formula: Formula, fm: FilteredModel) -> FrozenSet[World]:
    """⟦φ⟧ = the states of M_F where φ holds classically."""
    check_signature(formula, fm.model)
    return _Extensions(fm)(formula)


class ClassicalEvaluation:
    """φ in a filtered model M_F, classically: at one state (local) or at every state (global)."""

    def __init__(self, formula: Formula, fm: FilteredModel, states: FrozenSet[World], name: str = "",
                 world: Optional[World] = None):
        self.formula, self.fmodel, self.states, self.name, self.world = formula, fm, states, name, world

    @property
    def is_local(self) -> bool:
        return self.world is not None

    @property
    def holds(self) -> bool:
        """w ⊨ φ (local), or M_F ⊨ φ (global: at every state)."""
        if self.is_local:
            return self.world in self.states
        return len(self.states) == len(self.fmodel.worlds)

    def holds_at(self, w: World) -> bool:
        return w in self.states


def evaluate_classical(formulas: Sequence[Formula], fm: FilteredModel, names: Optional[Sequence[str]] = None,
                       world: Optional[str] = None,
                       progress: Optional[Callable[[int, int], None]] = None) -> List[ClassicalEvaluation]:
    """One ClassicalEvaluation per formula; subformulas shared between them are computed once."""
    for f in formulas:
        check_signature(f, fm.model)
    ext = _Extensions(fm)
    w = fm.model.world(world) if world else None
    out = []
    for i, f in enumerate(formulas):
        out.append(ClassicalEvaluation(f, fm, ext(f), names[i] if names else "", w))
        if progress:
            progress(i + 1, len(formulas))
    return out


__all__ = ["ClassicalEvaluation", "evaluate_classical", "extension"]
