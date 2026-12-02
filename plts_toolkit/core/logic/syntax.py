"""Formulas of paraconsistent modal logic: Sen(Σ) and the translation Sen(σ).

    φ ::= 1 | 0 | p | ~φ | φ & φ | φ | φ | φ -> φ | φ <-> φ | <a>φ | [a]φ
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import FrozenSet

from plts_toolkit.core.institution.signature import SignatureMorphism
from plts_toolkit.core.latex import tex_name


class Formula:
    def atoms(self) -> FrozenSet[str]:
        return frozenset().union(*(c.atoms() for c in self.children()))

    def actions(self) -> FrozenSet[str]:
        return frozenset().union(*(c.actions() for c in self.children()))

    def children(self):
        return ()

    def to_latex(self) -> str:
        """The formula in the theory's notation (math mode, minimal parentheses)."""
        return _latex(self, 0)

    def translate(self, sigma: SignatureMorphism) -> "Formula":
        """Sen(σ): rename propositions by f and actions by g."""
        raise NotImplementedError


@dataclass(frozen=True)
class Const(Formula):
    top: bool

    def translate(self, sigma):
        return self

    def __str__(self):
        return "1" if self.top else "0"


TOP, BOT = Const(True), Const(False)


@dataclass(frozen=True)
class Atom(Formula):
    name: str

    def atoms(self):
        return frozenset({self.name})

    def translate(self, sigma):
        return Atom(sigma.prop(self.name))

    def __str__(self):
        return self.name


@dataclass(frozen=True)
class Not(Formula):
    arg: Formula

    def children(self):
        return (self.arg,)

    def translate(self, sigma):
        return Not(self.arg.translate(sigma))

    def __str__(self):
        return f"~{self.arg}"


@dataclass(frozen=True)
class _Binary(Formula):
    left: Formula
    right: Formula
    symbol = "?"

    def children(self):
        return (self.left, self.right)

    def translate(self, sigma):
        return type(self)(self.left.translate(sigma), self.right.translate(sigma))

    def __str__(self):
        return f"({self.left} {self.symbol} {self.right})"


class And(_Binary):
    """φ ∧ ψ: the meet ⊓ of the twist structure (Definition 3)."""
    symbol = "&"


class Or(_Binary):
    """φ ∨ ψ = ¬(¬φ ∧ ¬ψ)  (Section 2), the join of the twist structure."""
    symbol = "|"


class Implies(_Binary):
    """φ ▷ ψ = ¬(φ ∧ ¬ψ)  (Section 2)."""
    symbol = "->"


class Iff(_Binary):
    """φ ▷◁ ψ = (φ ▷ ψ) ∧ (ψ ▷ φ)  (Section 2)."""
    symbol = "<->"


@dataclass(frozen=True)
class _Modal(Formula):
    action: str
    arg: Formula
    brackets = "??"

    def children(self):
        return (self.arg,)

    def actions(self):
        return self.arg.actions() | {self.action}

    def translate(self, sigma):
        return type(self)(sigma.act(self.action), self.arg.translate(sigma))

    def __str__(self):
        return f"{self.brackets[0]}{self.action}{self.brackets[1]}{self.arg}"


class Diamond(_Modal):
    brackets = "<>"


class Box(_Modal):
    brackets = "[]"


# ------------------------------------------------------------------------- LaTeX
# binding strength: ▷◁ 1, ▷ 2 (right associative), ∨ 3, ∧ 4, prefix operators 5
_PREC = {Iff: 1, Implies: 2, Or: 3, And: 4}
_SYMBOL = {Iff: r"\liff", Implies: r"\limp", Or: r"\vee", And: r"\wedge"}


def _latex(f: Formula, outer: int) -> str:
    if isinstance(f, Const):
        return r"\top" if f.top else r"\bot"
    if isinstance(f, Atom):
        return tex_name(f.name)
    if isinstance(f, Not):
        return r"\neg " + _latex(f.arg, 5)
    if isinstance(f, Diamond):
        return rf"\langle {tex_name(f.action)}\rangle " + _latex(f.arg, 5)
    if isinstance(f, Box):
        return rf"[{tex_name(f.action)}]\," + _latex(f.arg, 5)
    p = _PREC[type(f)]
    right_assoc = isinstance(f, Implies)
    left = _latex(f.left, p + 1 if right_assoc else p)
    right = _latex(f.right, p if right_assoc else p + 1)
    text = f"{left} {_SYMBOL[type(f)]} {right}"
    return f"({text})" if p < outer else text
