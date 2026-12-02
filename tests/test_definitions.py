"""The implementation against the theory: Section 2 (complete distributive residuated lattices with
a ⊓ b ≤ c iff b ≤ a → c), Definition 1 (twist structure), Definition 2 (PLTS), Definition 3 and (1)
(satisfaction), written here literally and compared with the toolkit."""

import json
import os
import random
import tempfile
import unittest
from itertools import product

from plts_toolkit.core.algebra import FiniteLattice, RealInterval, TwistStructure
from plts_toolkit.core.algebra.checks import lattice_laws, twist_laws
from plts_toolkit.core.errors import ValidationError
from plts_toolkit.core.institution import Frame, Model, Signature, World
from plts_toolkit.core.institution import generators as gen
from plts_toolkit.core.logic import evaluate, global_value, parse
from plts_toolkit.core.logic.syntax import And, Atom, Box, Const, Diamond, Iff, Implies, Not, Or
from plts_toolkit.persistence import Repository
from tests.fixtures import boolean4, chain3


def two() -> FiniteLattice:
    return FiniteLattice("2", ["0", "1"], [("0", "1")])


def diamond_plus_top() -> FiniteLattice:  # a distributive non-chain: 0 < a, b < c < 1
    return FiniteLattice("D", list("0abc1"), [("0", "a"), ("0", "b"), ("a", "c"), ("b", "c"), ("c", "1")])


FINITE = [two, chain3, boolean4, diamond_plus_top]


# ------------------------------------------------------------------ literal definitions
def d1(L):
    """Definition 1, literally, over the lattice operations ⊓, ⊔, → of A."""
    m, j, i = L.meet, L.join, L.implies
    return {
        "neg": lambda x: (x[1], x[0]),
        "leq": lambda x, y: L.leq(x[0], y[0]) and L.leq(y[1], x[1]),
        "meet": lambda x, y: (m(x[0], y[0]), j(x[1], y[1])),
        "join": lambda x, y: (j(x[0], y[0]), m(x[1], y[1])),
        "odot": lambda x, y: (m(x[0], y[0]), m(i(x[0], y[1]), i(y[0], x[1]))),
        "arrow": lambda x, y: (m(i(x[0], y[0]), i(y[1], x[1])), m(x[0], y[1])),
        "top": (L.top, L.bottom), "bot": (L.bottom, L.top),
    }


def d3(D, M, f, w):
    """Definition 3 with the abbreviations of Section 2; ⟨a⟩ joins over ALL v ∈ W (missing = (0, 1))."""
    if isinstance(f, Const):
        return D["top"] if f.top else D["bot"]
    if isinstance(f, Atom):
        return M.value(w, f.name)
    if isinstance(f, Not):
        return D["neg"](d3(D, M, f.arg, w))
    if isinstance(f, And):
        return D["meet"](d3(D, M, f.left, w), d3(D, M, f.right, w))
    if isinstance(f, Or):
        return d3(D, M, Not(And(Not(f.left), Not(f.right))), w)
    if isinstance(f, Implies):
        return d3(D, M, Not(And(f.left, Not(f.right))), w)
    if isinstance(f, Iff):
        return d3(D, M, And(Implies(f.left, f.right), Implies(f.right, f.left)), w)
    if isinstance(f, Diamond):
        out = D["bot"]
        for v in M.worlds:
            out = D["join"](out, D["odot"](M.weight(f.action, w, v), d3(D, M, f.arg, v)))
        return out
    if isinstance(f, Box):
        return d3(D, M, Not(Diamond(f.action, Not(f.arg))), w)
    raise TypeError(f)


def random_formula(rng, props, acts, depth):
    if depth == 0 or rng.random() < 0.25:
        return rng.choice(sorted(props) + ["1", "0"])
    k = rng.choice(["~", "&", "|", "->", "<->", "<>", "[]"])
    if k == "~":
        return f"~{random_formula(rng, props, acts, depth - 1)}"
    if k in ("<>", "[]"):
        return f"{k[0]}{rng.choice(sorted(acts))}{k[1]}({random_formula(rng, props, acts, depth - 1)})"
    return f"({random_formula(rng, props, acts, depth - 1)} {k} {random_formula(rng, props, acts, depth - 1)})"


def random_model(T, seed, n=6):
    rng = random.Random(seed)
    S = gen.state_names("w", n)
    sig = Signature("S", {"p", "q"}, {"a", "b"})
    tr = (gen.transitions("random density", S, "a", T, p=0.4, seed=seed)
          + gen.transitions("random successors", S, "b", T, k=2, seed=seed + 1))
    val = {**gen.valuation(S, "p", T, p=0.8, seed=seed), **gen.valuation(S, "q", T, p=0.6, seed=seed + 2)}
    F = Frame("F", sig, T, [World(s) for s in S], S[0], tr)
    return Model("M", F, {s: {p: v for (s2, p), v in val.items() if s2 == s} for s in S}), rng


# ---------------------------------------------------------------------------- tests
class Section2Test(unittest.TestCase):
    def test_adjunction_on_finite_lattices(self):
        for make in FINITE:
            L = make()
            for a, b, c in product(L.elements, repeat=3):
                self.assertEqual(L.leq(L.meet(a, b), c), L.leq(b, L.implies(a, c)), (L.name, a, b, c))

    def test_adjunction_on_infinite_lattices(self):
        for L in [RealInterval("U", 0, 1), RealInterval("I", "-3/2", "7")]:
            self.assertEqual(lattice_laws(L, trials=3000, seed=3), [], L.name)

    def test_an_implication_violating_the_adjunction_is_refused(self):
        # the Łukasiewicz table (1/2 → 0 = 1/2) is not determined by a ⊓ b ≤ c iff b ≤ a → c
        imp = chain3().implication_table
        with self.assertRaises(ValidationError):
            FiniteLattice("X", ["0", "h", "1"], [("0", "h"), ("h", "1")], {**imp, ("h", "0"): "h"})

    def test_files_with_another_multiplication_are_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "lattices.json"), "w", encoding="utf-8") as f:
                json.dump({"version": 2, "lattices": [
                    {"name": "L", "type": "real_interval", "lower": "0", "upper": "1", "t_norm": "lukasiewicz"}]}, f)
            repo = Repository(d)
            repo.load()
            problems = repo.validate_all()
            self.assertEqual(len(problems), 1)
            self.assertIn("a ⊓ b ≤ c iff b ≤ a → c", problems[0])


class Definition1Test(unittest.TestCase):
    def test_operations_equal_the_definition(self):
        for make in FINITE:
            L = make()
            T, D = TwistStructure("T", L), d1(L)
            self.assertEqual(set(T.elements), set(product(L.elements, L.elements)))   # A²
            self.assertEqual((T.top, T.bottom), (D["top"], D["bot"]))
            for x, y in product(T.elements, repeat=2):
                self.assertEqual(T.neg(x), D["neg"](x))
                self.assertEqual(T.truth_leq(x, y), D["leq"](x, y))
                self.assertEqual(T.meet(x, y), D["meet"](x, y))
                self.assertEqual(T.join(x, y), D["join"](x, y))
                self.assertEqual(T.product(x, y), D["odot"](x, y))
                self.assertEqual(T.implies(x, y), D["arrow"](x, y))

    def test_arrow_is_right_adjoint_and_A2_is_a_residuated_lattice(self):
        for make in FINITE:
            T = TwistStructure("T", make())
            els = T.elements
            for x, y, z in product(els, repeat=3):
                self.assertEqual(T.truth_leq(T.product(x, y), z), T.truth_leq(x, T.implies(y, z)))
                self.assertEqual(T.meet(x, T.join(y, z)), T.join(T.meet(x, y), T.meet(x, z)))
            self.assertEqual(twist_laws(T), [])

    def test_infinite_twist_structures(self):
        rng = random.Random(5)
        for L in [RealInterval("U", 0, 1), RealInterval("I", "-3/2", "7")]:
            T, D = TwistStructure("T", L), d1(L)
            for _ in range(500):
                x, y = T.random(rng), T.random(rng)
                self.assertEqual((T.product(x, y), T.implies(x, y)), (D["odot"](x, y), D["arrow"](x, y)))
            self.assertEqual(twist_laws(T, trials=1500, seed=5), [])


class Definitions2And3Test(unittest.TestCase):
    def test_missing_transitions_and_values_are_bottom(self):
        T = TwistStructure("T", chain3())
        M = Model("M", Frame("F", Signature("S", {"p"}, {"a"}), T, [World("w"), World("v")], "w"), {})
        self.assertEqual(M.weight("a", "w", "v"), ("0", "1"))
        self.assertEqual(M.value("w", "p"), ("0", "1"))

    def test_satisfaction_equals_the_definition(self):
        lattices = [L() for L in FINITE] + [RealInterval("U", 0, 1)]
        for seed, L in enumerate(lattices):
            T = TwistStructure("T", L)
            M, rng = random_model(T, seed)
            D = d1(L)
            for _ in range(120):
                phi = parse(random_formula(rng, M.propositions, M.actions, 4))
                local = {w: d3(D, M, phi, w) for w in M.worlds}
                for w in M.worlds:
                    self.assertEqual(evaluate(phi, M, w), local[w], (L.name, str(phi), w.name))
                g = D["top"]
                for v in local.values():
                    g = D["meet"](g, v)
                self.assertEqual(global_value(phi, M), g, (L.name, str(phi)))


if __name__ == "__main__":
    unittest.main()
