"""Evaluation at every state at once, for large models (the same semantics as semantics.py).

The recursive evaluator in semantics.py asks for (w ⊨ ψ) state by state. Here each distinct
subformula ψ is computed once for all states, bottom-up, as a list indexed by state number:

    * states are numbered 0 … n-1 and the successors of each state are lists of (number, weight);
    * twist values are replaced by small integers (codes), so every operation of the twist structure
      (⊓, ⊔, ~, ⊙) is computed once per pair of values and then looked up;
    * equal subformulas (also across several formulas) are evaluated once.

For finite twist structures there are few distinct values, so almost every operation is a look-up.
A `progress(done, total)` callback is called regularly; it may raise `Cancelled` to stop.
"""

from __future__ import annotations

from typing import Callable, Dict, List, Optional, Sequence, Tuple

from plts_toolkit.core.algebra.twist import Pair
from plts_toolkit.core.institution.frame import World
from plts_toolkit.core.institution.model import Model
from plts_toolkit.core.logic.semantics import check_signature
from plts_toolkit.core.logic.syntax import And, Atom, Box, Const, Diamond, Formula, Iff, Implies, Not, Or

Progress = Callable[[int, int], None]
CHUNK = 2000   # states between two progress calls inside one subformula


class Cancelled(Exception):
    """Raised by a progress callback to stop an evaluation."""


class _Codes:
    """Twist values as integers, with memoised operations."""

    def __init__(self, T):
        self.T = T
        self.code: Dict[Pair, int] = {}
        self.pairs: List[Pair] = []
        self._meet: Dict[Tuple[int, int], int] = {}
        self._join: Dict[Tuple[int, int], int] = {}
        self._prod: Dict[Tuple[int, int], int] = {}
        self._neg: Dict[int, int] = {}
        self.top, self.bottom = self.of(T.top), self.of(T.bottom)

    def of(self, p: Pair) -> int:
        c = self.code.get(p)
        if c is None:
            c = self.code[p] = len(self.pairs)
            self.pairs.append(p)
        return c

    def neg(self, a: int) -> int:
        r = self._neg.get(a)
        if r is None:
            r = self._neg[a] = self.of(self.T.neg(self.pairs[a]))
        return r

    def meet(self, a: int, b: int) -> int:
        r = self._meet.get((a, b))
        if r is None:
            r = self._meet[(a, b)] = self.of(self.T.meet(self.pairs[a], self.pairs[b]))
        return r

    def join(self, a: int, b: int) -> int:
        r = self._join.get((a, b))
        if r is None:
            r = self._join[(a, b)] = self.of(self.T.join(self.pairs[a], self.pairs[b]))
        return r

    def product(self, a: int, b: int) -> int:
        r = self._prod.get((a, b))
        if r is None:
            r = self._prod[(a, b)] = self.of(self.T.product(self.pairs[a], self.pairs[b]))
        return r


def _size(f: Formula) -> int:
    return 1 + sum(_size(c) for c in f.children())


class FastEvaluator:
    """All states of one model in index form; evaluate() may be called for several formulas."""

    def __init__(self, model: Model):
        self.model = model
        self.worlds: List[World] = list(model.worlds)
        self.n = len(self.worlds)
        self.c = _Codes(model.twist_structure)
        index = {w: i for i, w in enumerate(self.worlds)}
        self._succ: Dict[str, List[List[Tuple[int, int]]]] = {}
        for a in model.actions:
            rows: List[List[Tuple[int, int]]] = [[] for _ in range(self.n)]
            for _, w, v, wt in model.transitions(a):
                rows[index[w]].append((index[v], self.c.of(wt)))
            self._succ[a] = rows
        self._done: Dict[Formula, List[int]] = {}
        self._progress: Optional[Progress] = None
        self._steps = self._total = 0

    # ------------------------------------------------------------------ public
    def evaluate(self, formulas: Sequence[Formula], progress: Optional[Progress] = None) -> List[Dict[World, Pair]]:
        """{state: (w ⊨ φ)} for each formula."""
        for f in formulas:
            check_signature(f, self.model)
        self._progress = progress
        self._total = max(1, sum(_size(f) for f in formulas)) * max(1, (self.n + CHUNK - 1) // CHUNK)
        self._steps = 0
        out = []
        for f in formulas:
            codes = self._eval(f)
            pairs = self.c.pairs
            out.append({w: pairs[x] for w, x in zip(self.worlds, codes)})
        if progress:
            progress(self._total, self._total)
        return out

    # ----------------------------------------------------------------- internal
    def _tick(self) -> None:
        self._steps += 1
        if self._progress:
            self._progress(min(self._steps, self._total), self._total)

    def _eval(self, f: Formula) -> List[int]:
        if f in self._done:
            return self._done[f]
        c, n = self.c, self.n
        if isinstance(f, Const):
            r = [c.top if f.top else c.bottom] * n
        elif isinstance(f, Atom):
            M, p = self.model, f.name
            r = [c.of(M.value(w, p)) for w in self.worlds]
        elif isinstance(f, Not):
            neg = c.neg
            r = [neg(x) for x in self._eval(f.arg)]
        elif isinstance(f, And):
            meet = c.meet
            r = [meet(x, y) for x, y in zip(self._eval(f.left), self._eval(f.right))]
        elif isinstance(f, Or):        # ¬(¬φ ∧ ¬φ')
            neg, meet = c.neg, c.meet
            r = [neg(meet(neg(x), neg(y))) for x, y in zip(self._eval(f.left), self._eval(f.right))]
        elif isinstance(f, Implies):   # ¬(φ ∧ ¬φ')
            neg, meet = c.neg, c.meet
            r = [neg(meet(x, neg(y))) for x, y in zip(self._eval(f.left), self._eval(f.right))]
        elif isinstance(f, Iff):       # (φ ▷ φ') ∧ (φ' ▷ φ)
            neg, meet = c.neg, c.meet
            r = [meet(neg(meet(x, neg(y))), neg(meet(y, neg(x))))
                 for x, y in zip(self._eval(f.left), self._eval(f.right))]
        elif isinstance(f, Diamond):
            r = self._diamond(f.action, self._eval(f.arg))
        elif isinstance(f, Box):       # [a]φ = ¬⟨a⟩¬φ
            neg = c.neg
            r = [neg(x) for x in self._diamond(f.action, [neg(y) for y in self._eval(f.arg)])]
        else:
            raise TypeError(f"Unknown formula node {f!r}.")
        if not isinstance(f, (Diamond, Box)):
            for _ in range(max(1, (n + CHUNK - 1) // CHUNK)):
                self._tick()
        self._done[f] = r
        return r

    def _diamond(self, action: str, arg: List[int]) -> List[int]:
        """(w ⊨ ⟨a⟩ψ) = ⊔_v R(w, a, v) ⊙ (v ⊨ ψ), for every w."""
        join, prod, bottom = self.c.join, self.c.product, self.c.bottom
        rows = self._succ[action]
        out = [bottom] * self.n
        for i, row in enumerate(rows):
            acc = bottom
            for j, wt in row:
                acc = join(acc, prod(wt, arg[j]))
            out[i] = acc
            if i % CHUNK == CHUNK - 1:
                self._tick()
        if self.n % CHUNK:
            self._tick()
        return out


def evaluate_all_fast(formula: Formula, model: Model, progress: Optional[Progress] = None) -> Dict[World, Pair]:
    return FastEvaluator(model).evaluate([formula], progress)[0]
