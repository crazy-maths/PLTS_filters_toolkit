"""Lattices: the base algebra A of a twist structure.

`Lattice` is the interface every base algebra implements: a complete distributive
residuated lattice A = (A, ≤) bounded by 0 and 1, with meet ⊓, join ⊔ and the
implication → given by the adjunction (Section 2 of the theory)

    a ⊓ b ≤ c   iff   b ≤ a → c,

so a → c = ⊔{b : a ⊓ b ≤ c}. Elements are canonical strings, so they can be compared,
stored in JSON and shown as they are.

`FiniteLattice` is given by its elements and order and is checked exhaustively.
Infinite lattices (core/algebra/infinite.py) cannot be checked element by element:
they come from families whose properties are theorems, see `Lattice.facts`.
"""

from __future__ import annotations

import random
from abc import ABC, abstractmethod
from itertools import product
from typing import Dict, FrozenSet, Iterable, List, Mapping, Optional, Set, Tuple

from plts_toolkit.core.errors import ValidationError

Element = str


class InfiniteError(ValueError):
    """Raised when an operation needs to list the elements of an infinite lattice."""


def excluded_order_pairs(elements: Iterable[Element],
                         ticked: Iterable[Tuple[Element, Element]]) -> Dict[Tuple[Element, Element], List[Element]]:
    """The pairs a < b that can no longer be added to the strict order `ticked` (pairs x < y).

    Adding a < b when b ≤ a already follows from the ticked pairs (directly, b < a, or through a chain
    b < … < a) would give a ≤ b and b ≤ a, so a = b by antisymmetry: two different elements would be
    equal. Returns {(a, b): [b, …, a]}, the chain of ticked pairs that excludes a < b."""
    elements = list(elements)
    ticked = {tuple(p) for p in ticked}
    succ: Dict[Element, List[Element]] = {e: [] for e in elements}
    for x, y in ticked:
        if x in succ and y in succ and x != y:
            succ[x].append(y)
    excluded: Dict[Tuple[Element, Element], List[Element]] = {}
    for b in elements:
        # shortest chains b < … < a from b, by breadth-first search over the ticked pairs
        parent: Dict[Element, Optional[Element]] = {b: None}
        queue = [b]
        for x in queue:
            for y in succ[x]:
                if y not in parent:
                    parent[y] = x
                    queue.append(y)
        for a in parent:
            if a != b and (a, b) not in ticked:
                chain, x = [], a
                while x is not None:
                    chain.append(x)
                    x = parent[x]
                excluded[(a, b)] = chain[::-1]
    return excluded


class Lattice(ABC):
    """Complete distributive residuated lattice A = (A, ≤, ⊓, ⊔, →, 0, 1): a ⊓ b ≤ c iff b ≤ a → c.
    Operations take and return canonical element strings."""

    kind = "abstract"           # identifier of the family (used in files and the UI)
    name: str
    bottom: Element
    top: Element

    # ------------------------------------------------------------- elements
    @property
    @abstractmethod
    def is_finite(self) -> bool: ...

    @property
    def elements(self) -> Tuple[Element, ...]:
        raise InfiniteError(f"Lattice '{self.name}' is infinite: its elements cannot be listed.")

    @abstractmethod
    def element(self, value) -> Element:
        """Canonical form of a value typed by a user or read from a file; ValueError if not an element."""

    def __contains__(self, x: object) -> bool:
        try:
            return isinstance(x, str) and self.element(x) == x
        except ValueError:
            return False

    @abstractmethod
    def random(self, rng: random.Random) -> Element:
        """A random element (used by generators and by the sample checks)."""

    def examples(self) -> List[Element]:
        """A few elements to show users (bottom, top and some in between)."""
        if self.is_finite:
            return list(self.elements)
        rng = random.Random(0)
        out = [self.bottom, self.top]
        while len(out) < 5:
            x = self.random(rng)
            if x not in out:
                out.insert(-1, x)
        return out

    # ----------------------------------------------------------- operations
    @abstractmethod
    def leq(self, a: Element, b: Element) -> bool: ...

    @abstractmethod
    def meet(self, a: Element, b: Element) -> Element: ...

    @abstractmethod
    def join(self, a: Element, b: Element) -> Element: ...

    @abstractmethod
    def implies(self, a: Element, b: Element) -> Element:
        """a → b: the largest c with a ⊓ c ≤ b."""

    def meet_all(self, xs: Iterable[Element]) -> Element:
        result = None
        for x in xs:
            result = x if result is None else self.meet(result, x)
        return self.top if result is None else result

    def join_all(self, xs: Iterable[Element]) -> Element:
        result = None
        for x in xs:
            result = x if result is None else self.join(result, x)
        return self.bottom if result is None else result

    # ------------------------------------------------------------ describing
    @abstractmethod
    def describe(self) -> str:
        """One line, e.g. 'the real interval [0, 1]'."""

    @abstractmethod
    def facts(self) -> List[str]:
        """Why this is a complete distributive lattice with Heyting implication."""

    def operation_rules(self) -> List[str]:
        """How ∧, ∨ and → are computed, in words."""
        return []

    @abstractmethod
    def same_structure(self, other: "Lattice") -> bool: ...

    def covers(self) -> List[Tuple[Element, Element]]:
        raise InfiniteError(f"Lattice '{self.name}' is infinite and has no finite Hasse diagram.")

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.name!r})"


class FiniteLattice(Lattice):
    """Finite bounded distributive lattice given by its elements and order.

    `order` is any set of pairs (a, b) meaning a ≤ b; its reflexive-transitive
    closure is used, so giving only the covering pairs is enough. Every condition is
    checked on all elements. The residuum is computed: a → b = ⋁{c : a ∧ c ≤ b};
    an explicitly supplied implication table must agree with it.
    """

    kind = "finite"

    def __init__(
        self,
        name: str,
        elements: Iterable[Element],
        order: Iterable[Tuple[Element, Element]],
        implication: Optional[Mapping[Tuple[Element, Element], Element]] = None,
    ):
        self.name = name
        self._elements: Tuple[Element, ...] = tuple(sorted({str(e).strip() for e in elements}))
        if not self._elements:
            raise ValidationError([f"Lattice '{name}' has no elements."])
        elem_set = set(self._elements)

        order = [tuple(p) for p in order]
        unknown = sorted({x for p in order for x in p if x not in elem_set})
        if unknown:
            raise ValidationError([f"Order of '{name}' mentions unknown elements: {', '.join(unknown)}."])

        self._leq: FrozenSet[Tuple[Element, Element]] = self._closure(order)
        errors = self._antisymmetry_errors()
        if errors:
            raise ValidationError(errors)

        self._meet: Dict[Tuple[Element, Element], Element] = {}
        self._join: Dict[Tuple[Element, Element], Element] = {}
        errors = self._build_operations()
        if errors:
            raise ValidationError(errors)

        errors = self._distributivity_errors()
        if errors:
            raise ValidationError(errors)

        self.bottom: Element = self.meet_all(self._elements)
        self.top: Element = self.join_all(self._elements)

        self._imp: Dict[Tuple[Element, Element], Element] = {
            (a, b): self.join_all(c for c in self._elements if self.leq(self.meet(a, c), b))
            for a, b in product(self._elements, repeat=2)
        }
        if implication:
            errors = self._implication_errors(implication)
            if errors:
                raise ValidationError(errors)

    # ----------------------------------------------------------------- build
    def _closure(self, pairs: List[Tuple[Element, Element]]) -> FrozenSet[Tuple[Element, Element]]:
        els = self._elements
        leq: Set[Tuple[Element, Element]] = {(x, x) for x in els} | set(pairs)
        for k in els:  # Warshall
            for i in els:
                if (i, k) in leq:
                    for j in els:
                        if (k, j) in leq:
                            leq.add((i, j))
        return frozenset(leq)

    def _antisymmetry_errors(self) -> List[str]:
        return [f"Order is not antisymmetric: '{a}' ≤ '{b}' and '{b}' ≤ '{a}'."
                for a, b in self._leq if a < b and (b, a) in self._leq]

    def _build_operations(self) -> List[str]:
        els = self._elements
        errors = []
        for a, b in product(els, repeat=2):
            lower = [x for x in els if self.leq(x, a) and self.leq(x, b)]
            upper = [x for x in els if self.leq(a, x) and self.leq(b, x)]
            glb = [x for x in lower if all(self.leq(y, x) for y in lower)]
            lub = [x for x in upper if all(self.leq(x, y) for y in upper)]
            if len(glb) != 1:
                errors.append(f"'{a}' and '{b}' have no meet.")
            else:
                self._meet[(a, b)] = glb[0]
            if len(lub) != 1:
                errors.append(f"'{a}' and '{b}' have no join.")
            else:
                self._join[(a, b)] = lub[0]
        return errors

    def _distributivity_errors(self) -> List[str]:
        for x, y, z in product(self._elements, repeat=3):
            if self.meet(x, self.join(y, z)) != self.join(self.meet(x, y), self.meet(x, z)):
                return [f"Lattice '{self.name}' is not distributive: "
                        f"{x} ∧ ({y} ∨ {z}) ≠ ({x} ∧ {y}) ∨ ({x} ∧ {z})."]
        return []

    def _implication_errors(self, given: Mapping[Tuple[Element, Element], Element]) -> List[str]:
        errors = []
        for (a, b), expected in sorted(self._imp.items()):
            got = given.get((a, b))
            if got is None:
                errors.append(f"Implication {a} → {b} is missing (expected {expected}).")
            elif got != expected:
                errors.append(f"Implication {a} → {b} = {got} violates the adjunction a ⊓ c ≤ b iff c ≤ a → b "
                              f"(it must be {expected}).")
        return errors

    # -------------------------------------------------------------- elements
    @property
    def is_finite(self) -> bool:
        return True

    @property
    def elements(self) -> Tuple[Element, ...]:
        return self._elements

    def element(self, value) -> Element:
        s = str(value).strip()
        if (s, s) not in self._leq:
            raise ValueError(f"'{s}' is not an element of lattice '{self.name}' "
                             f"(elements: {', '.join(self._elements)}).")
        return s

    def __contains__(self, x: object) -> bool:
        return (x, x) in self._leq

    def random(self, rng: random.Random) -> Element:
        return rng.choice(self._elements)

    # ------------------------------------------------------------- operations
    def _check(self, *xs: Element) -> None:
        for x in xs:
            self.element(x)

    def leq(self, a: Element, b: Element) -> bool:
        return (a, b) in self._leq

    def meet(self, a: Element, b: Element) -> Element:
        try:
            return self._meet[(a, b)]
        except KeyError:
            self._check(a, b)
            raise

    def join(self, a: Element, b: Element) -> Element:
        try:
            return self._join[(a, b)]
        except KeyError:
            self._check(a, b)
            raise

    def implies(self, a: Element, b: Element) -> Element:
        try:
            return self._imp[(a, b)]
        except KeyError:
            self._check(a, b)
            raise


    # ------------------------------------------------------------ inspection
    @property
    def order(self) -> FrozenSet[Tuple[Element, Element]]:
        """The full (reflexive, transitive) order relation."""
        return self._leq

    @property
    def implication_table(self) -> Dict[Tuple[Element, Element], Element]:
        return dict(self._imp)

    def covers(self) -> List[Tuple[Element, Element]]:
        """Hasse diagram edges: a ⋖ b."""
        return sorted(
            (a, b) for a, b in self._leq
            if a != b and not any(c not in (a, b) and self.leq(a, c) and self.leq(c, b) for c in self._elements)
        )

    def describe(self) -> str:
        return f"a finite lattice with {len(self._elements)} elements"

    def facts(self) -> List[str]:
        return ["Finite: the order, the lattice operations and distributivity were checked on all elements; "
                "a finite lattice is complete.",
                "a → b is computed as the largest c with a ⊓ c ≤ b, so the adjunction a ⊓ c ≤ b iff "
                "c ≤ a → b holds by construction (a given implication table must agree with it)."]

    def same_structure(self, other: Lattice) -> bool:
        return self is other or (isinstance(other, FiniteLattice) and self._elements == other._elements
                                 and self._leq == other._leq)

    def __repr__(self) -> str:
        return f"FiniteLattice({self.name!r}, {len(self._elements)} elements)"
