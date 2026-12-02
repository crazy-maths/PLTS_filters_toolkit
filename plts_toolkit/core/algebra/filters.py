"""Prime filters on lattices and the designated sets they induce on twist structures.

A prime filter is a non-empty proper subset F ⊊ A such that, for all a, b ∈ A,

    (∧)   a ∈ F and b ∈ F   iff   a ∧ b ∈ F
    (∨)   a ∈ F or  b ∈ F   iff   a ∨ b ∈ F

On a finite lattice F is given by its elements and both conditions are checked on
all pairs. On a real interval F is given by a threshold, {x : x ≥ t} or {x : x > t}:
on a chain these are exactly the proper filters, and all of them are prime (a theorem),
so only the threshold is checked.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from itertools import product
from typing import FrozenSet, Iterable, List

from plts_toolkit.core.algebra.infinite import Chain
from plts_toolkit.core.algebra.lattice import Element, Lattice
from plts_toolkit.core.algebra.twist import Pair, TwistStructure
from plts_toolkit.core.errors import ValidationError, raise_if


class PrimeFilter(ABC):
    kind = "abstract"
    name: str
    lattice: Lattice

    @abstractmethod
    def __contains__(self, x: object) -> bool: ...

    @abstractmethod
    def describe(self) -> str:
        """The set in mathematical notation, e.g. '{x : x ≥ 1/2}'."""

    def facts(self) -> List[str]:
        return []

    @property
    def elements(self) -> FrozenSet[Element]:
        """All elements; only on a finite lattice."""
        return frozenset(x for x in self.lattice.elements if x in self)

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.name!r} on {self.lattice.name!r})"


class LatticeFilter(PrimeFilter):
    """Prime filter of a finite lattice, given by its elements; both conditions are checked on all pairs."""

    kind = "set"

    def __init__(self, name: str, lattice: Lattice, elements: Iterable[Element]):
        if not lattice.is_finite:
            raise ValidationError([f"'{lattice.name}' is infinite: describe the filter by a threshold "
                                   "instead of listing its elements."])
        self.name = name
        self.lattice = lattice
        self._elements: FrozenSet[Element] = frozenset(str(e).strip() for e in elements)
        raise_if(self._errors())

    @property
    def elements(self) -> FrozenSet[Element]:
        return self._elements

    def _errors(self) -> List[str]:
        L, F = self.lattice, self._elements
        unknown = sorted(x for x in F if x not in L)
        if unknown:
            return [f"Not elements of lattice '{L.name}': {', '.join(unknown)}."]
        if not F:
            return ["A prime filter must be non-empty."]
        if len(F) == len(L.elements):
            return ["A prime filter must be a proper subset (it cannot be the whole lattice)."]

        def mark(x):
            return "∈" if x in F else "∉"

        errors = []
        for a, b in product(L.elements, repeat=2):
            if a > b:
                continue  # both conditions are symmetric in a and b
            m, j = L.meet(a, b), L.join(a, b)
            if (a in F and b in F) != (m in F):
                errors.append(f"(∧) fails for {a}, {b}: {a} {mark(a)} F, {b} {mark(b)} F, "
                              f"but {a} ∧ {b} = {m} {mark(m)} F.")
            if (a in F or b in F) != (j in F):
                errors.append(f"(∨) fails for {a}, {b}: {a} {mark(a)} F, {b} {mark(b)} F, "
                              f"but {a} ∨ {b} = {j} {mark(j)} F.")
        return errors

    def __contains__(self, x: object) -> bool:
        return x in self._elements

    def describe(self) -> str:
        return "{" + ", ".join(sorted(self._elements)) + "}"

    def facts(self) -> List[str]:
        return ["Both conditions were checked on all pairs of elements."]


class ThresholdFilter(PrimeFilter):
    """{x : x ≥ t} (or {x : x > t} when strict) on a chain."""

    kind = "threshold"

    def __init__(self, name: str, lattice: Lattice, bound: Element, strict: bool = False):
        if not isinstance(lattice, Chain):
            raise ValidationError([f"Threshold filters are defined on chains; '{lattice.name}' is not one."])
        self.name = name
        self.lattice = lattice
        try:
            self.bound = lattice.element(bound)
        except ValueError as e:
            raise ValidationError([str(e)]) from None
        self.strict = strict
        if not strict and self.bound == lattice.bottom:
            raise ValidationError([f"{{x : x ≥ {self.bound}}} is the whole lattice, so it is not proper."])
        if strict and self.bound == lattice.top:
            raise ValidationError([f"{{x : x > {self.bound}}} is empty."])

    def __contains__(self, x: object) -> bool:
        L = self.lattice
        try:
            return L.leq(self.bound, x) and not (self.strict and x == self.bound)
        except (ValueError, TypeError):
            return False

    def describe(self) -> str:
        return f"{{x : x {'>' if self.strict else '≥'} {self.bound}}}"

    def facts(self) -> List[str]:
        return ["On a chain every up-set is closed under ∧ (min) and prime for ∨ (max): "
                "max(a, b) is a or b. It is non-empty and proper by the choice of the bound."]


class TwistFilter:
    """Designated set  F × A  of a twist structure, induced by a prime filter F:
    a value (t, f) is designated iff its evidence for, t, lies in F."""

    def __init__(self, name: str, twist_structure: TwistStructure, lattice_filter: PrimeFilter):
        if not twist_structure.lattice.same_structure(lattice_filter.lattice):
            raise ValidationError([
                f"Lattice filter '{lattice_filter.name}' is on lattice '{lattice_filter.lattice.name}', "
                f"but twist structure '{twist_structure.name}' is over '{twist_structure.lattice.name}'."])
        self.name = name
        self.twist_structure = twist_structure
        self.lattice_filter = lattice_filter

    @property
    def elements(self) -> FrozenSet[Pair]:
        """All designated values; only over a finite lattice."""
        return frozenset((t, f) for t in self.lattice_filter.elements for f in self.twist_structure.lattice.elements)

    def __contains__(self, value: object) -> bool:
        return isinstance(value, tuple) and len(value) == 2 and value[0] in self.lattice_filter

    def describe(self) -> str:
        return f"{{(t, f) : t ∈ {self.lattice_filter.describe()}}}"

    def __repr__(self) -> str:
        return f"TwistFilter({self.name!r} on {self.twist_structure.name!r})"
