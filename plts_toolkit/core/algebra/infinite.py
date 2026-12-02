"""Infinite lattices: closed real intervals [a, b], given by their endpoints.

An infinite structure cannot be checked element by element, so validity comes from
construction: a closed real interval is a complete chain (a theorem, listed in `facts`),
and only its endpoints are checked (a < b). Elements are canonical strings and arithmetic
is exact (rationals), so no rounding can break a law.

On a chain the implication determined by a ⊓ b ≤ c iff b ≤ a → c is
a → b = top if a ≤ b, else b.
"""

from __future__ import annotations

import random
from fractions import Fraction
from functools import lru_cache
from typing import List

from plts_toolkit.core.algebra.lattice import Element, InfiniteError, Lattice  # noqa: F401 (re-export)
from plts_toolkit.core.errors import ValidationError

# --------------------------------------------------------------------- numbers
@lru_cache(maxsize=100_000)
def parse_fraction(text: str) -> Fraction:
    """'0.25', '1/4', '3', '-2.5' → exact Fraction (floats are never used)."""
    s = str(text).strip().replace("−", "-")
    try:
        return Fraction(s)
    except (ValueError, ZeroDivisionError):
        raise ValueError(f"'{text}' is not a number (use e.g. 0.25 or 1/4).") from None


def format_fraction(q: Fraction) -> str:
    """Exact and canonical: a decimal when it terminates (0.25), otherwise p/q (1/3)."""
    if q.denominator == 1:
        return str(q.numerator)
    d, twos, fives = q.denominator, 0, 0
    while d % 2 == 0:
        d //= 2
        twos += 1
    while d % 5 == 0:
        d //= 5
        fives += 1
    if d == 1 and max(twos, fives) <= 12:
        digits = max(twos, fives)
        sign = "-" if q < 0 else ""
        scaled = abs(q.numerator) * (10 ** digits) // q.denominator
        whole, frac = divmod(scaled, 10 ** digits)
        return f"{sign}{whole}.{str(frac).zfill(digits).rstrip('0')}"
    return f"{q.numerator}/{q.denominator}"


def split_top_level(text: str, seps: str = ", ;\t") -> List[str]:
    """Splits on separators that are not inside brackets: '[0.5 [1 2]] 3' → ['[0.5 [1 2]]', '3']."""
    parts, depth, cur = [], 0, ""
    for ch in text:
        if ch in "[(":
            depth += 1
        elif ch in "])":
            depth -= 1
        if ch in seps and depth == 0:
            if cur.strip():
                parts.append(cur.strip())
            cur = ""
        else:
            cur += ch
    if cur.strip():
        parts.append(cur.strip())
    return parts


# ---------------------------------------------------------------------- chains
class Chain(Lattice):
    """A complete chain: ∧ = min, ∨ = max, a → b = top if a ≤ b else b.

    Subclasses give the order through `key` and the canonical form through `element`.
    Operations always return one of their arguments or the top, so results stay canonical.
    """

    @property
    def is_finite(self) -> bool:
        return False

    def key(self, x: Element):
        """Sort key of a canonical element."""
        raise NotImplementedError

    def canon(self, x) -> Element:
        """Canonical form, cached: operations accept any accepted spelling ('1/2', 'inf', …)."""
        cache = self.__dict__.setdefault("_canon_cache", {})
        c = cache.get(x)
        if c is None:
            c = self.element(x)
            if len(cache) < 200_000:
                cache[x] = c
        return c

    def leq(self, a: Element, b: Element) -> bool:
        return self.key(self.canon(a)) <= self.key(self.canon(b))

    def meet(self, a: Element, b: Element) -> Element:
        a, b = self.canon(a), self.canon(b)
        return a if self.key(a) <= self.key(b) else b

    def join(self, a: Element, b: Element) -> Element:
        a, b = self.canon(a), self.canon(b)
        return b if self.key(a) <= self.key(b) else a

    def implies(self, a: Element, b: Element) -> Element:
        a, b = self.canon(a), self.canon(b)
        return self.top if self.key(a) <= self.key(b) else b

    def operation_rules(self) -> List[str]:
        return ["a ⊓ b = min(a, b)", "a ⊔ b = max(a, b)",
                f"a → b = {self.top} if a ≤ b, otherwise b",
                f"¬a = a → {self.bottom}"]

    def chain_facts(self) -> List[str]:
        return ["A chain (total order) is a distributive lattice: min and max distribute over each other.",
                "a → b = top if a ≤ b, else b, is the largest c with min(a, c) ≤ b, so the adjunction "
                "a ⊓ c ≤ b iff c ≤ a → b holds.",
                "Every proper filter of a chain is prime: it is {x : x ≥ t} or {x : x > t}."]


class RealInterval(Chain):
    """The closed real interval [lower, upper] with the usual order."""

    kind = "real_interval"

    def __init__(self, name: str, lower, upper):
        self.name = name
        try:
            lo, hi = parse_fraction(str(lower)), parse_fraction(str(upper))
        except ValueError as e:
            raise ValidationError([str(e)]) from None
        if not lo < hi:
            raise ValidationError([f"The interval needs lower < upper (got [{lower}, {upper}])."])
        self.lo, self.hi = lo, hi
        self.bottom, self.top = format_fraction(lo), format_fraction(hi)

    def element(self, value) -> Element:
        q = parse_fraction(str(value))
        if not self.lo <= q <= self.hi:
            raise ValueError(f"{value} is outside [{self.bottom}, {self.top}].")
        return format_fraction(q)

    def key(self, x: Element) -> Fraction:
        return parse_fraction(x)

    def random(self, rng: random.Random) -> Element:
        den = rng.choice([2, 3, 4, 5, 8, 10, 20, 100])
        return format_fraction(self.lo + (self.hi - self.lo) * Fraction(rng.randint(0, den), den))

    def describe(self) -> str:
        return f"the real interval [{self.bottom}, {self.top}]"

    def facts(self) -> List[str]:
        base = [f"[{self.bottom}, {self.top}] is complete: every subset has a supremum and an infimum "
                "(completeness of the real numbers, and the interval is closed and bounded)."]
        return base + self.chain_facts() + [
            "Values are exact rationals (e.g. 1/3): the operations above map rationals to rationals, and "
            "suprema of the finitely many values that occur in a model are maxima."]

    def same_structure(self, other: Lattice) -> bool:
        return isinstance(other, RealInterval) and (self.lo, self.hi) == (other.lo, other.hi)


__all__ = ["Chain", "RealInterval", "parse_fraction", "format_fraction", "split_top_level", "InfiniteError"]
