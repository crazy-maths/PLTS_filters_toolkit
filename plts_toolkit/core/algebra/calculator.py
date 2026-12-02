"""Calculator for the operations of a lattice A and of its twist structure A ⋈ A.

Values are lattice elements (e.g. `1/2`), twist pairs (e.g. `(1, 1/2)`, whose
components may themselves be lattice expressions) or truth values of comparisons.

    operator     on lattice elements          on twist pairs
    ~x           x → 0                        negation (f, t)
    x * y        x ⊓ y                        product ⊙
    x & y        meet ∧                       weak meet
    x | y        join ∨                       weak join
    x -> y       implication →                ¬(x ∧ ¬y)  (= ~x ∨ y)
    x => y       implication →                strong implication ⇒
    x <-> y      (x → y) ∧ (y → x)            (x ▷ y) ∧ (y ▷ x)
    x <= y       order ≤                      truth order ≤t
    x <=k y      —                            knowledge order ≤k
    x = y, x != y

Functions: kmeet(x, y) (consensus), kjoin(x, y) (gullibility), fst(x), snd(x),
meet(x, ...), join(x, ...).  Constants: TOP, BOT.  Precedence (loosest first):
comparisons, <->, -> and =>, |, &, *, ~.  Numbers may be negative (-1/2) on intervals
such as [-1, 3]. Element names containing operator characters can be quoted: 'a-b'.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Dict, List, Sequence, Tuple, Union

from plts_toolkit.core.algebra.lattice import Lattice
from plts_toolkit.core.algebra.twist import Pair, TwistStructure, pair_str

Value = Union[str, Pair, bool]

_SYMBOLS = ["<=k", "<->", "->", "=>", "<=", ">=", "!=", "&", "|", "~", "*", "(", ")", ",", "="]
_STOP = set(" \t\n&|~*(),<>=!-'")


class CalcError(ValueError):
    pass


def _tokenize(text: str) -> List[Tuple[str, str, int]]:
    tokens, i = [], 0
    while i < len(text):
        c = text[i]
        if c.isspace():
            i += 1
            continue
        if c == "'":
            j = text.find("'", i + 1)
            if j < 0:
                raise CalcError(f"Unclosed quote at index {i}.")
            tokens.append(("NAME", text[i + 1:j], i))
            i = j + 1
            continue
        prev = tokens[-1] if tokens else None
        if c in "-−" and i + 1 < len(text) and (text[i + 1].isdigit() or text[i + 1] in "∞i")                 and not text.startswith("->", i) and (prev is None or (prev[0] == "SYM" and prev[1] != ")")):
            j = i + 1  # a negative number (not the implication arrow)
            while j < len(text) and text[j] not in _STOP:
                j += 1
            tokens.append(("NAME", text[i:j], i))
            i = j
            continue
        sym = next((s for s in _SYMBOLS if text.startswith(s, i)), None)
        if sym:
            tokens.append(("SYM", sym, i))
            i += len(sym)
            continue
        j = i
        while j < len(text) and text[j] not in _STOP:
            j += 1
        if j == i:
            raise CalcError(f"Unexpected character '{c}' at index {i}.")
        tokens.append(("NAME", text[i:j], i))
        i = j
    tokens.append(("EOF", "", len(text)))
    return tokens


@dataclass(frozen=True)
class Operation:
    key: str
    symbol: str
    description: str
    arity: int


LATTICE_OPS = [
    Operation("meet", "∧", "meet", 2), Operation("join", "∨", "join", 2),
    Operation("implies", "→", "implication (a ⊓ c ≤ b iff c ≤ a → b)", 2), Operation("neg", "¬", "negation x → 0", 1),
]
TWIST_OPS = [
    Operation("meet", "∧", "weak meet", 2), Operation("join", "∨", "weak join", 2),
    Operation("product", "⊙", "product", 2), Operation("strong_implies", "⇒", "strong implication", 2),
    Operation("material_implies", "→", "material implication ~x ∨ y", 2),
    Operation("kmeet", "⊗", "consensus (knowledge meet)", 2), Operation("kjoin", "⊕", "gullibility (knowledge join)", 2),
    Operation("neg", "~", "negation (f, t)", 1),
]


class Calculator:
    def __init__(self, structure: Union[Lattice, TwistStructure]):
        self.twist = structure if isinstance(structure, TwistStructure) else None
        self.lattice: Lattice = structure.lattice if self.twist else structure

    # ------------------------------------------------------------- operations
    @property
    def operations(self) -> List[Operation]:
        return TWIST_OPS if self.twist else LATTICE_OPS

    @property
    def elements(self) -> Sequence[Value]:
        if not self.lattice.is_finite:
            raise CalcError(f"'{self.lattice.name}' is infinite: operation tables need a finite lattice.")
        return self.twist.elements if self.twist else self.lattice.elements

    def apply(self, key: str, *args: Value) -> Value:
        """Applies a named operation to elements of the current structure."""
        L, T = self.lattice, self.twist
        table: Dict[str, Callable] = (
            {"meet": T.meet, "join": T.join, "product": T.product, "strong_implies": T.implies,
             "material_implies": lambda x, y: T.join(T.neg(x), y), "kmeet": T.knowledge_meet,
             "kjoin": T.knowledge_join, "neg": T.neg} if T else
            {"meet": L.meet, "join": L.join, "implies": L.implies, "neg": lambda x: L.implies(x, L.bottom)})
        return table[key](*args)

    def table(self, key: str) -> Tuple[List[str], List[List[str]]]:
        """Cayley table of an operation: (column headers, rows with the row element first)."""
        op = next(o for o in self.operations if o.key == key)
        els = list(self.elements)
        if op.arity == 1:
            return ["x", f"{op.symbol}x"], [[self.format(x), self.format(self.apply(key, x))] for x in els]
        return ([op.symbol] + [self.format(y) for y in els],
                [[self.format(x)] + [self.format(self.apply(key, x, y)) for y in els] for x in els])

    @staticmethod
    def format(v: Value) -> str:
        if isinstance(v, bool):
            return "true" if v else "false"
        return pair_str(v) if isinstance(v, tuple) else v

    # ---------------------------------------------------------------- parsing
    def evaluate(self, text: str) -> Value:
        self._toks = _tokenize(text)
        self._i = 0
        if self._peek() == ("EOF", ""):
            raise CalcError("Type an expression.")
        v = self._comparison()
        kind, val, pos = self._toks[self._i]
        if kind != "EOF":
            raise CalcError(f"Unexpected '{val}' at index {pos}.")
        return v

    def _peek(self) -> Tuple[str, str]:
        return self._toks[self._i][:2]

    def _take(self, sym: str = None) -> Tuple[str, str, int]:
        tok = self._toks[self._i]
        if sym is not None and tok[:2] != ("SYM", sym):
            raise CalcError(f"Expected '{sym}' at index {tok[2]}, found '{tok[1] or 'end'}'.")
        self._i += 1
        return tok

    def _at(self, *syms: str) -> bool:
        return self._peek()[0] == "SYM" and self._peek()[1] in syms

    def _comparison(self) -> Value:
        x = self._iff()
        if self._at("<=", ">=", "<=k", "=", "!="):
            op = self._take()[1]
            y = self._iff()
            if op in ("=", "!="):
                self._same_type(x, y, op)
                return (x == y) == (op == "=")
            a, b = (y, x) if op == ">=" else (x, y)
            if op == "<=k":
                self._pairs(a, b, op="<=k")
                return self.twist.knowledge_leq(a, b)
            if isinstance(self._same_type(a, b, op), tuple):
                return self.twist.truth_leq(a, b)
            return self.lattice.leq(a, b)
        return x

    def _iff(self) -> Value:
        x = self._imp()
        while self._at("<->"):
            self._take()
            y = self._imp()
            if isinstance(self._same_type(x, y, "<->"), tuple):
                T = self.twist
                x = T.meet(T.join(T.neg(x), y), T.join(T.neg(y), x))
            else:
                L = self.lattice
                x = L.meet(L.implies(x, y), L.implies(y, x))
        return x

    def _imp(self) -> Value:
        x = self._join()
        if self._at("->", "=>"):
            op = self._take()[1]
            y = self._imp()
            if isinstance(self._same_type(x, y, op), tuple):
                T = self.twist
                return T.join(T.neg(x), y) if op == "->" else T.implies(x, y)
            return self.lattice.implies(x, y)
        return x

    def _binary(self, sub, sym: str, on_lattice, on_twist):
        x = sub()
        while self._at(sym):
            self._take()
            y = sub()
            x = on_twist(x, y) if isinstance(self._same_type(x, y, sym), tuple) else on_lattice(x, y)
        return x

    def _join(self) -> Value:
        return self._binary(self._meet, "|", self.lattice.join, lambda x, y: self.twist.join(x, y))

    def _meet(self) -> Value:
        return self._binary(self._prod, "&", self.lattice.meet, lambda x, y: self.twist.meet(x, y))

    def _prod(self) -> Value:
        return self._binary(self._unary, "*", self.lattice.meet, lambda x, y: self.twist.product(x, y))

    def _unary(self) -> Value:
        if self._at("~"):
            self._take()
            x = self._unary()
            self._no_bool(x, "~")
            return self.twist.neg(x) if isinstance(x, tuple) else self.lattice.implies(x, self.lattice.bottom)
        return self._atom()

    def _atom(self) -> Value:
        kind, val, pos = self._take()
        if kind == "SYM" and val == "(":
            first = self._comparison()
            if self._at(","):
                self._take()
                second = self._comparison()
                self._take(")")
                return self._pair(first, second, pos)
            self._take(")")
            return first
        if kind == "NAME":
            if self._at("(") and val in FUNCTIONS:
                self._take("(")
                args = [self._comparison()]
                while self._at(","):
                    self._take()
                    args.append(self._comparison())
                self._take(")")
                return FUNCTIONS[val](self, args)
            if val.upper() in ("TOP", "BOT") and val not in self.lattice:
                if self.twist:
                    return self.twist.top if val.upper() == "TOP" else self.twist.bottom
                return self.lattice.top if val.upper() == "TOP" else self.lattice.bottom
            try:
                return self.lattice.element(val)
            except ValueError as e:
                raise CalcError(f"'{val}' (index {pos}) is not an element of '{self.lattice.name}': {e}") from None
        raise CalcError(f"Unexpected '{val or 'end of input'}' at index {pos}.")

    # ----------------------------------------------------------------- checks
    def _pair(self, a: Value, b: Value, pos: int) -> Pair:
        if not self.twist:
            raise CalcError(f"Pairs (index {pos}) need a twist structure; '{self.lattice.name}' is a lattice.")
        if not (isinstance(a, str) and isinstance(b, str)):
            raise CalcError(f"The components of a pair (index {pos}) must be lattice elements.")
        return (a, b)

    @staticmethod
    def _no_bool(x: Value, op: str) -> None:
        if isinstance(x, bool):
            raise CalcError(f"'{op}' cannot be applied to a truth value (true/false).")

    def _same_type(self, x: Value, y: Value, op: str) -> Value:
        if op not in ("=", "!="):
            self._no_bool(x, op)
            self._no_bool(y, op)
        if type(x) is not type(y):
            raise CalcError(f"'{op}' needs two lattice elements or two twist pairs, "
                            f"got {self.format(x)} and {self.format(y)}.")
        return x

    def _pairs(self, *xs: Value, op: str) -> None:
        if not self.twist or not all(isinstance(x, tuple) for x in xs):
            raise CalcError(f"'{op}' is defined on twist pairs.")


def _f_kmeet(c: Calculator, args):
    c._pairs(*args, op="kmeet")
    _arity(args, 2, "kmeet")
    return c.twist.knowledge_meet(*args)


def _f_kjoin(c: Calculator, args):
    c._pairs(*args, op="kjoin")
    _arity(args, 2, "kjoin")
    return c.twist.knowledge_join(*args)


def _f_proj(i: int, name: str):
    def f(c: Calculator, args):
        _arity(args, 1, name)
        c._pairs(*args, op=name)
        return args[0][i]
    return f


def _f_fold(name: str):
    def f(c: Calculator, args):
        for a in args[1:]:
            c._same_type(args[0], a, name)
        if isinstance(args[0], tuple):
            return (c.twist.meet_all if name == "meet" else c.twist.join_all)(args)
        return (c.lattice.meet_all if name == "meet" else c.lattice.join_all)(args)
    return f


def _arity(args, n: int, name: str) -> None:
    if len(args) != n:
        raise CalcError(f"{name} takes {n} argument{'s' if n > 1 else ''}.")


FUNCTIONS: Dict[str, Callable[[Calculator, list], Value]] = {
    "kmeet": _f_kmeet, "kjoin": _f_kjoin, "fst": _f_proj(0, "fst"), "snd": _f_proj(1, "snd"),
    "meet": _f_fold("meet"), "join": _f_fold("join"),
}
