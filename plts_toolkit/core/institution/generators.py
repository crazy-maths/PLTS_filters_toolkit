"""Bulk construction of states, transitions and valuations, and a plain-text format.

Used to build large frames and models without entering states one by one.

Text format (one item per line; ',', ';' or tab separated; '#' starts a comment):
    states       name[, short label]
    transitions  action, source, target[, t, f]     (weight defaults to top)
    valuation    state, proposition, t, f
A pair may also be written "(t, f)".
"""

from __future__ import annotations

import random
import re
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from plts_toolkit.core.algebra.infinite import split_top_level
from plts_toolkit.core.algebra.twist import Pair, TwistStructure

Transition = Tuple[str, str, str, Pair]

PATTERNS = {
    "chain": "s0 → s1 → … → s(n-1)",
    "cycle": "chain, plus s(n-1) → s0",
    "self-loops": "every state to itself",
    "random successors": "k random successors per state",
    "random density": "each ordered pair with probability p",
    "complete": "every ordered pair (n² transitions)",
}


def state_names(prefix: str, count: int, start: int = 0, pad: bool = False) -> List[str]:
    if count < 0:
        raise ValueError("The number of states cannot be negative.")
    width = len(str(start + count - 1)) if pad and count else 0
    return [f"{prefix}{str(i).zfill(width)}" for i in range(start, start + count)]


def weight_chooser(T: TwistStructure, fixed: Optional[Pair], rng: random.Random):
    """A fixed weight, or a random non-bottom one when `fixed` is None."""
    if fixed is not None:
        return lambda: fixed
    if not T.is_finite:
        return lambda: T.random(rng, avoid_bottom=True)
    pool = [x for x in T.elements if x != T.bottom]
    return lambda: rng.choice(pool)


def transitions(pattern: str, states: Sequence[str], action: str, T: TwistStructure,
                weight: Optional[Pair] = None, k: int = 1, p: float = 0.1, seed: Optional[int] = None,
                max_transitions: int = 2_000_000) -> List[Transition]:
    """Generates transitions for one action following a pattern (see PATTERNS)."""
    rng = random.Random(seed)
    w = weight_chooser(T, weight, rng)
    n = len(states)
    if pattern == "chain":
        pairs: Iterable[Tuple[int, int]] = ((i, i + 1) for i in range(n - 1))
    elif pattern == "cycle":
        pairs = ((i, (i + 1) % n) for i in range(n)) if n > 1 else ()
    elif pattern == "self-loops":
        pairs = ((i, i) for i in range(n))
    elif pattern == "complete":
        if n * n > max_transitions:
            raise ValueError(f"A complete relation on {n} states has {n * n} transitions (limit {max_transitions}).")
        pairs = ((i, j) for i in range(n) for j in range(n))
    elif pattern == "random successors":
        if not 0 <= k <= n:
            raise ValueError(f"k must be between 0 and the number of states ({n}).")
        if n * k > max_transitions:
            raise ValueError(f"{n * k} transitions exceed the limit of {max_transitions}.")
        pairs = ((i, j) for i in range(n) for j in rng.sample(range(n), k))
    elif pattern == "random density":
        if not 0 <= p <= 1:
            raise ValueError("p must be between 0 and 1.")
        expected = p * n * n
        if expected > max_transitions:
            raise ValueError(f"About {int(expected)} transitions expected, over the limit of {max_transitions}.")
        if p <= 0.05 and n > 200:  # sparse: sample pairs instead of testing all n² of them
            m = round(expected)
            chosen = set()
            while len(chosen) < m:
                chosen.add((rng.randrange(n), rng.randrange(n)))
            pairs = sorted(chosen)
        else:
            pairs = ((i, j) for i in range(n) for j in range(n) if rng.random() < p)
    else:
        raise ValueError(f"Unknown pattern '{pattern}'.")
    return [(action, states[i], states[j], w()) for i, j in pairs]


def valuation(states: Sequence[str], prop: str, T: TwistStructure, value: Optional[Pair] = None,
              p: float = 1.0, name_pattern: str = "", seed: Optional[int] = None) -> Dict[Tuple[str, str], Pair]:
    """Values of one proposition: on states matching `name_pattern` (a regular expression, empty = all),
    each chosen with probability p, set to `value` (or a random value when None)."""
    rng = random.Random(seed)
    pool = list(T.elements) if T.is_finite else []
    pick = (lambda: rng.choice(pool)) if pool else (lambda: T.random(rng))
    regex = re.compile(name_pattern) if name_pattern else None
    out = {}
    for s in states:
        if (regex is None or regex.search(s)) and rng.random() < p:
            out[(s, prop)] = value if value is not None else pick()
    return out


# ------------------------------------------------------------------ text format
def _rows(text: str) -> Iterable[Tuple[int, List[str]]]:
    for no, line in enumerate(text.splitlines(), 1):
        line = line.split("#", 1)[0].strip()
        if line:
            # parentheses around pairs are optional: "(t, f)" and "t, f" are read the same way
            yield no, split_top_level(line.replace("(", " ").replace(")", " "), ",;\t")


def parse_states(text: str) -> List[Tuple[str, str]]:
    out = []
    for no, cols in _rows(text):
        if len(cols) > 2 or not cols[0]:
            raise ValueError(f"Line {no}: expected 'name[, short label]'.")
        out.append((cols[0], cols[1] if len(cols) > 1 else ""))
    return out


def parse_transitions(text: str, T: TwistStructure) -> List[Transition]:
    out = []
    for no, cols in _rows(text):
        if len(cols) == 3:
            out.append((cols[0], cols[1], cols[2], T.top))
        elif len(cols) == 5:
            try:
                out.append((cols[0], cols[1], cols[2], T.element(cols[3:5])))
            except ValueError as e:
                raise ValueError(f"Line {no}: {e}") from None
        else:
            raise ValueError(f"Line {no}: expected 'action, source, target[, t, f]'.")
    return out


def parse_valuation(text: str, T: TwistStructure) -> Dict[Tuple[str, str], Pair]:
    out = {}
    for no, cols in _rows(text):
        if len(cols) != 4:
            raise ValueError(f"Line {no}: expected 'state, proposition, t, f'.")
        try:
            out[(cols[0], cols[1])] = T.element(cols[2:4])
        except ValueError as e:
            raise ValueError(f"Line {no}: {e}") from None
    return out


def format_states(states: Iterable[Tuple[str, str]]) -> str:
    return "\n".join(f"{n}, {s}" if s and s != n else n for n, s in states)


def format_transitions(items: Iterable[Transition]) -> str:
    return "\n".join(f"{a}, {s}, {t}, {w[0]}, {w[1]}" for a, s, t, w in items)


def format_valuation(items: Iterable[Tuple[str, str, Pair]]) -> str:
    return "\n".join(f"{s}, {p}, {v[0]}, {v[1]}" for s, p, v in items)
