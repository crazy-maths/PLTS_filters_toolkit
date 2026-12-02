"""Parser for formulas.

Precedence, loosest first:   <->   ->   |   &   then the prefix operators ~ <a> [a].
`<->`, `|` and `&` associate to the left; `->` associates to the right.
Constants: 1 / TOP and 0 / BOT.
"""

from __future__ import annotations

from typing import List, Optional, Tuple

from plts_toolkit.core.logic.syntax import (BOT, TOP, And, Atom, Box, Diamond, Formula, Iff, Implies, Not, Or)


class ParseError(ValueError):
    def __init__(self, message: str, position: int):
        super().__init__(f"Syntax error at index {position}: {message}")
        self.position = position


Token = Tuple[str, Optional[str], int]  # (kind, value, position)

_SINGLE = {"~": "NOT", "&": "AND", "|": "OR", "(": "LPAREN", ")": "RPAREN"}


def _is_ident_char(ch: str) -> bool:
    return ch.isalnum() or ch == "_"


def tokenize(text: str) -> List[Token]:
    tokens: List[Token] = []
    i, n = 0, len(text)

    def ident(j: int) -> Tuple[str, int]:
        k = j
        while k < n and _is_ident_char(text[k]):
            k += 1
        return text[j:k], k

    while i < n:
        ch = text[i]
        if ch.isspace():
            i += 1
        elif text.startswith("<->", i):
            tokens.append(("IFF", "<->", i)); i += 3
        elif text.startswith("->", i):
            tokens.append(("IMPLIES", "->", i)); i += 2
        elif ch in "<[":
            close = ">" if ch == "<" else "]"
            name, j = ident(i + 1)
            if not name:
                raise ParseError(f"'{ch}{close}' needs an action, e.g. '{ch}a{close}'.", i)
            if j >= n or text[j] != close:
                raise ParseError(f"expected '{close}' after action '{name}'.", j)
            tokens.append(("DIAMOND" if ch == "<" else "BOX", name, i)); i = j + 1
        elif ch in _SINGLE:
            tokens.append((_SINGLE[ch], ch, i)); i += 1
        elif _is_ident_char(ch):
            name, j = ident(i)
            tokens.append(("ATOM", name, i)); i = j
        else:
            raise ParseError(f"unexpected character '{ch}'.", i)
    tokens.append(("EOF", None, n))
    return tokens


class _Parser:
    def __init__(self, text: str):
        self.tokens = tokenize(text)
        self.i = 0

    @property
    def tok(self) -> Token:
        return self.tokens[self.i]

    def eat(self, kind: str) -> Token:
        t = self.tok
        if t[0] != kind:
            raise ParseError(f"expected {kind}, found {t[1]!r}.", t[2])
        self.i += 1
        return t

    def parse(self) -> Formula:
        f = self.iff()
        if self.tok[0] != "EOF":
            raise ParseError(f"unexpected {self.tok[1]!r}.", self.tok[2])
        return f

    def iff(self) -> Formula:
        f = self.implies()
        while self.tok[0] == "IFF":
            self.eat("IFF")
            f = Iff(f, self.implies())
        return f

    def implies(self) -> Formula:
        f = self.disj()
        if self.tok[0] == "IMPLIES":
            self.eat("IMPLIES")
            return Implies(f, self.implies())
        return f

    def disj(self) -> Formula:
        f = self.conj()
        while self.tok[0] == "OR":
            self.eat("OR")
            f = Or(f, self.conj())
        return f

    def conj(self) -> Formula:
        f = self.unary()
        while self.tok[0] == "AND":
            self.eat("AND")
            f = And(f, self.unary())
        return f

    def unary(self) -> Formula:
        kind, val, pos = self.tok
        if kind == "NOT":
            self.eat("NOT")
            return Not(self.unary())
        if kind == "DIAMOND":
            self.eat("DIAMOND")
            return Diamond(val, self.unary())
        if kind == "BOX":
            self.eat("BOX")
            return Box(val, self.unary())
        if kind == "LPAREN":
            self.eat("LPAREN")
            f = self.iff()
            if self.tok[0] != "RPAREN":
                raise ParseError(f"missing ')' for the '(' at index {pos}.", self.tok[2])
            self.eat("RPAREN")
            return f
        if kind == "ATOM":
            self.eat("ATOM")
            if val == "1" or val.upper() == "TOP":
                return TOP
            if val == "0" or val.upper() == "BOT":
                return BOT
            return Atom(val)
        if kind == "EOF":
            raise ParseError("unexpected end of formula (an operand is missing).", pos)
        raise ParseError(f"unexpected {val!r}; expected a proposition, '(', '~' or a modality.", pos)


def parse(text: str) -> Formula:
    return _Parser(text).parse()
