"""Twist structures A ⋈ A over a lattice A (finite or infinite).

Over an infinite lattice the twist structure is infinite too (over [0, 1] it is
the square [0, 1]²); nothing here enumerates elements unless the lattice is finite."""

from __future__ import annotations

import random
from itertools import product
from typing import Iterable, List, Tuple

from plts_toolkit.core.algebra.infinite import split_top_level
from plts_toolkit.core.algebra.lattice import Lattice

Pair = Tuple[str, str]


class TwistStructure:
    """Full twist structure over a lattice A: the pairs (a, b) ∈ A × A, read as
    (evidence for, evidence against).

        truth order       (a, b) ≤t (c, d)  iff  a ≤ c and d ≤ b
        knowledge order   (a, b) ≤k (c, d)  iff  a ≤ c and b ≤ d
        top    = (1, 0)   bottom = (0, 1)    (truth order)
    """

    def __init__(self, name: str, lattice: Lattice):
        if not isinstance(lattice, Lattice):
            raise TypeError("A twist structure is built over a Lattice.")
        self.name = name
        self.lattice = lattice
        self.top: Pair = (lattice.top, lattice.bottom)
        self.bottom: Pair = (lattice.bottom, lattice.top)

    # ------------------------------------------------------------------ values
    @property
    def is_finite(self) -> bool:
        return self.lattice.is_finite

    @property
    def elements(self) -> Tuple[Pair, ...]:
        """All pairs; only for a finite base lattice (InfiniteError otherwise)."""
        return tuple(product(self.lattice.elements, repeat=2))

    def element(self, value) -> Pair:
        """Validates and canonicalises a pair given as tuple, list or text '(t, f)'."""
        if isinstance(value, str):
            s = value.strip()
            if s.startswith("(") and s.endswith(")"):
                s = s[1:-1]
            value = split_top_level(s, ",;")
        if not isinstance(value, (tuple, list)) or len(value) != 2:
            raise ValueError(f"A twist value must be a pair (t, f), got {value!r}.")
        try:
            return (self.lattice.element(value[0]), self.lattice.element(value[1]))
        except ValueError as e:
            raise ValueError(f"({value[0]}, {value[1]}) is not an element of twist structure '{self.name}': {e}")                 from None

    def random(self, rng: random.Random, avoid_bottom: bool = False) -> Pair:
        while True:
            x = (self.lattice.random(rng), self.lattice.random(rng))
            if not (avoid_bottom and x == self.bottom):
                return x

    def examples(self) -> List[Pair]:
        L = self.lattice
        ex = L.examples()
        mid = ex[len(ex) // 2]
        return [self.top, (mid, L.bottom), (mid, mid), (L.top, L.top), (L.bottom, L.bottom), self.bottom]

    def __contains__(self, value: object) -> bool:
        return (isinstance(value, tuple) and len(value) == 2
                and value[0] in self.lattice and value[1] in self.lattice)

    # ------------------------------------------------------------------ orders
    def truth_leq(self, x: Pair, y: Pair) -> bool:
        L = self.lattice
        return L.leq(x[0], y[0]) and L.leq(y[1], x[1])

    def knowledge_leq(self, x: Pair, y: Pair) -> bool:
        L = self.lattice
        return L.leq(x[0], y[0]) and L.leq(x[1], y[1])

    def truth_covers(self) -> List[Tuple[Pair, Pair]]:
        """Hasse diagram edges of the truth order."""
        els = self.elements
        lt = [(x, y) for x in els for y in els if x != y and self.truth_leq(x, y)]
        return sorted(
            (x, y) for x, y in lt
            if not any(z not in (x, y) and self.truth_leq(x, z) and self.truth_leq(z, y) for z in els)
        )

    # -------------------------------------------------------------- operations
    def neg(self, x: Pair) -> Pair:
        """Paraconsistent negation  ~(a, b) = (b, a)."""
        return (x[1], x[0])

    def meet(self, x: Pair, y: Pair) -> Pair:
        """Weak meet (truth order):  (a ∧ c, b ∨ d)."""
        L = self.lattice
        return (L.meet(x[0], y[0]), L.join(x[1], y[1]))

    def join(self, x: Pair, y: Pair) -> Pair:
        """Weak join (truth order):  (a ∨ c, b ∧ d)."""
        L = self.lattice
        return (L.join(x[0], y[0]), L.meet(x[1], y[1]))

    def meet_all(self, xs: Iterable[Pair]) -> Pair:
        result = self.top
        for x in xs:
            result = self.meet(result, x)
        return result

    def join_all(self, xs: Iterable[Pair]) -> Pair:
        result = self.bottom
        for x in xs:
            result = self.join(result, x)
        return result

    def product(self, x: Pair, y: Pair) -> Pair:
        """Definition 1:  (x1, y1) ⊙ (x2, y2) = (x1 ⊓ x2, (x1 → y2) ⊓ (x2 → y1)).
        Used by ⟨a⟩ to combine a transition weight with the value at the successor."""
        L = self.lattice
        return (L.meet(x[0], y[0]), L.meet(L.implies(x[0], y[1]), L.implies(y[0], x[1])))

    def implies(self, x: Pair, y: Pair) -> Pair:
        """Definition 1:  (x1, y1) ⇒ (x2, y2) = ((x1 → x2) ⊓ (y2 → y1), x1 ⊓ y2),
        the right adjoint of ⊙ for the truth order."""
        L = self.lattice
        return (L.meet(L.implies(x[0], y[0]), L.implies(y[1], x[1])), L.meet(x[0], y[1]))

    def knowledge_meet(self, x: Pair, y: Pair) -> Pair:
        """Consensus:  (a ∧ c, b ∧ d)."""
        L = self.lattice
        return (L.meet(x[0], y[0]), L.meet(x[1], y[1]))

    def knowledge_join(self, x: Pair, y: Pair) -> Pair:
        """Gullibility (accept all):  (a ∨ c, b ∨ d)."""
        L = self.lattice
        return (L.join(x[0], y[0]), L.join(x[1], y[1]))

    def same_structure(self, other: "TwistStructure") -> bool:
        return self is other or self.lattice.same_structure(other.lattice)

    def __repr__(self) -> str:
        return f"TwistStructure({self.name!r} over {self.lattice.name!r})"


def pair_str(pair: Pair) -> str:
    """('1', '1/2') -> '(1,1/2)'."""
    return f"({pair[0]},{pair[1]})"
