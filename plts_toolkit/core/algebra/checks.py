"""Checking the laws of a lattice or a prime filter on samples.

For a finite structure the constructors already check everything exhaustively.
For an infinite one, validity rests on the theorems in `Lattice.facts`; these checks
test the *implementation* of those theorems on many random elements (always
including bottom and top). A failure means a bug; passing is evidence, not proof.
"""

from __future__ import annotations

import random
from typing import Callable, List, Optional

from plts_toolkit.core.algebra.filters import PrimeFilter
from plts_toolkit.core.algebra.lattice import Lattice

MAX_REPORTED = 10


def _sample(L: Lattice, rng: random.Random, n: int) -> List[str]:
    xs = [L.bottom, L.top] + [L.random(rng) for _ in range(n)]
    return list(dict.fromkeys(xs))


def lattice_laws(L: Lattice, trials: int = 2000, seed: Optional[int] = 0) -> List[str]:
    """Order, lattice, bounds, distributivity and the adjunction a ⊓ c ≤ b iff c ≤ a → b on random triples."""
    rng = random.Random(seed)
    xs = _sample(L, rng, 40)
    failures: List[str] = []

    def law(ok: bool, text: Callable[[], str]) -> None:
        if not ok and len(failures) < MAX_REPORTED:
            failures.append(text())

    for _ in range(trials):
        a, b, c = rng.choice(xs), rng.choice(xs), rng.choice(xs)
        m, j, i = L.meet(a, b), L.join(a, b), L.implies(a, b)
        law(L.element(m) == m and L.element(j) == j and L.element(i) == i,
            lambda: f"results are not canonical elements for {a}, {b}")
        law(L.leq(a, a), lambda: f"≤ is not reflexive at {a}")
        law(not (L.leq(a, b) and L.leq(b, a)) or a == b, lambda: f"≤ is not antisymmetric: {a}, {b}")
        law(not (L.leq(a, b) and L.leq(b, c)) or L.leq(a, c), lambda: f"≤ is not transitive: {a}, {b}, {c}")
        law(L.leq(a, b) == (m == a) == (j == b), lambda: f"≤, ∧ and ∨ disagree on {a}, {b}")
        law(L.leq(m, a) and L.leq(m, b) and (not (L.leq(c, a) and L.leq(c, b)) or L.leq(c, m)),
            lambda: f"{a} ∧ {b} = {m} is not the greatest lower bound (test {c})")
        law(L.leq(a, j) and L.leq(b, j) and (not (L.leq(a, c) and L.leq(b, c)) or L.leq(j, c)),
            lambda: f"{a} ∨ {b} = {j} is not the least upper bound (test {c})")
        law(L.leq(L.bottom, a) and L.leq(a, L.top), lambda: f"{a} is not between bottom and top")
        law(L.meet(a, L.join(b, c)) == L.join(m, L.meet(a, c)),
            lambda: f"distributivity fails for {a}, {b}, {c}")
        law(L.leq(L.meet(a, c), b) == L.leq(c, i),
            lambda: f"adjunction fails: {a} ⊓ {c} ≤ {b} but not {c} ≤ {a} → {b} = {i}, or the converse")
    return failures


def prime_filter_laws(F: PrimeFilter, trials: int = 2000, seed: Optional[int] = 0) -> List[str]:
    """The two biconditionals, non-emptiness and properness, on random pairs."""
    L = F.lattice
    rng = random.Random(seed)
    xs = _sample(L, rng, 40)
    failures: List[str] = []
    if L.top not in F:
        failures.append("the top element is not in F, so F is empty or not upward closed")
    if L.bottom in F:
        failures.append("the bottom element is in F, so F is not proper")
    for _ in range(trials):
        a, b = rng.choice(xs), rng.choice(xs)
        if ((a in F) and (b in F)) != (L.meet(a, b) in F) and len(failures) < MAX_REPORTED:
            failures.append(f"(∧) fails for {a}, {b}")
        if ((a in F) or (b in F)) != (L.join(a, b) in F) and len(failures) < MAX_REPORTED:
            failures.append(f"(∨) fails for {a}, {b}")
    return failures


def twist_laws(T, trials: int = 2000, seed: Optional[int] = 0) -> List[str]:
    """Definition 1: ~ is an involution reversing ≤t, ⊓ and ⊔ of A² are the infimum and supremum of ≤t,
    and ⇒ is the right adjoint of ⊙: x ⊙ y ≤t z iff x ≤t y ⇒ z."""
    rng = random.Random(seed)
    xs = list(dict.fromkeys([T.top, T.bottom] + [T.random(rng) for _ in range(40)]))
    failures: List[str] = []

    def law(ok: bool, text: Callable[[], str]) -> None:
        if not ok and len(failures) < MAX_REPORTED:
            failures.append(text())

    leq = T.truth_leq
    for _ in range(trials):
        x, y, z = rng.choice(xs), rng.choice(xs), rng.choice(xs)
        law(T.neg(T.neg(x)) == x, lambda: f"~ is not an involution at {x}")
        law(leq(x, y) == leq(T.neg(y), T.neg(x)), lambda: f"~ does not reverse ≤t on {x}, {y}")
        m, j = T.meet(x, y), T.join(x, y)
        law(leq(m, x) and leq(m, y) and (not (leq(z, x) and leq(z, y)) or leq(z, m)),
            lambda: f"weak meet is not the ≤t-infimum of {x}, {y}")
        law(leq(x, j) and leq(y, j) and (not (leq(x, z) and leq(y, z)) or leq(j, z)),
            lambda: f"weak join is not the ≤t-supremum of {x}, {y}")
        p = T.product(x, y)
        law(p == T.product(y, x), lambda: f"product is not commutative on {x}, {y}")
        law(T.product(p, z) == T.product(x, T.product(y, z)), lambda: f"product is not associative on {x}, {y}, {z}")
        law(leq(T.product(x, y), z) == leq(x, T.implies(y, z)),
            lambda: f"⇒ is not the right adjoint of ⊙ on {x}, {y}, {z}")
    return failures
