"""Infinite lattices: closed real intervals [a, b] and their twist structures, filters and models."""

import json
import os
import tempfile
import unittest

from plts_toolkit.core.algebra import InfiniteError, RealInterval, ThresholdFilter, TwistFilter, TwistStructure
from plts_toolkit.core.algebra.calculator import CalcError, Calculator
from plts_toolkit.core.algebra.checks import lattice_laws, prime_filter_laws, twist_laws
from plts_toolkit.core.algebra.filters import PrimeFilter
from plts_toolkit.core.errors import ValidationError
from plts_toolkit.core.institution import Frame, Model, Signature, SignatureMorphism, World, model_reduct
from plts_toolkit.core.institution import generators as gen
from plts_toolkit.core.logic import evaluate, evaluate_all, parse
from plts_toolkit.persistence import Repository


def unit() -> RealInterval:
    return RealInterval("U", "0", "1")


class IntervalTest(unittest.TestCase):
    def test_elements_are_exact_and_canonical(self):
        U = unit()
        self.assertEqual((U.bottom, U.top), ("0", "1"))
        self.assertEqual(U.element("1/2"), "0.5")
        self.assertEqual(U.element(" 0.50 "), "0.5")
        self.assertEqual(U.element("1/3"), "1/3")
        self.assertEqual(U.element("2/6"), "1/3")
        for bad in ["1.5", "-0.1", "x", "1/0", "inf"]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                U.element(bad)
        with self.assertRaises(ValidationError):
            RealInterval("bad", "1", "1")
        with self.assertRaises(ValidationError):
            RealInterval("bad", "2", "1")
        I = RealInterval("I", "-1/2", "3")
        self.assertEqual((I.bottom, I.top, I.element("2.75")), ("-0.5", "3", "2.75"))
        with self.assertRaises(InfiniteError):
            U.elements

    def test_operations(self):
        U = unit()
        self.assertEqual(U.meet("0.5", "1/3"), "1/3")
        self.assertEqual(U.join("0.5", "1/3"), "0.5")
        self.assertEqual(U.implies("0.5", "1/3"), "1/3")   # a > b gives b
        self.assertEqual(U.implies("1/3", "0.5"), "1")     # a ≤ b gives the top
        I = RealInterval("I", "-2", "5")
        self.assertEqual(I.implies("-1", "3"), "5")
        self.assertEqual(I.meet("1/2", "0.5"), "0.5")       # any spelling, canonical result

    def test_laws_hold_on_samples(self):
        for L in [unit(), RealInterval("I", "-2", "1/3"), RealInterval("J", "1/2", "5")]:
            with self.subTest(lattice=L.name):
                self.assertEqual(lattice_laws(L, trials=3000, seed=1), [])
                self.assertEqual(twist_laws(TwistStructure("T", L), trials=1500, seed=1), [])

    def test_checker_detects_a_wrong_implementation(self):
        class Broken(RealInterval):
            def implies(self, a, b):  # Łukasiewicz implication: violates a ⊓ b ≤ c iff b ≤ a → c
                from plts_toolkit.core.algebra import format_fraction, parse_fraction
                return format_fraction(min(1, 1 - parse_fraction(a) + parse_fraction(b)))
        failures = lattice_laws(Broken("B", 0, 1))
        self.assertTrue(failures and "adjunction" in failures[0])


class ThresholdFilterTest(unittest.TestCase):
    def test_threshold(self):
        U = unit()
        F = ThresholdFilter("half", U, "1/2")
        self.assertIn("0.75", F)
        self.assertIn("0.5", F)
        self.assertNotIn("0.25", F)
        G = ThresholdFilter("above", U, "0.5", strict=True)
        self.assertNotIn("0.5", G)
        self.assertEqual(G.describe(), "{x : x > 0.5}")
        for bad in [("0", False), ("1", True), ("2", False)]:
            with self.subTest(bad=bad), self.assertRaises(ValidationError):
                ThresholdFilter("x", U, *bad)
        for flt in (F, G, ThresholdFilter("t", U, "1")):
            self.assertEqual(prime_filter_laws(flt), [])

    def test_checker_detects_a_non_prime_set(self):
        U = unit()

        class Middle(PrimeFilter):  # {x : 1/4 ≤ x ≤ 3/4}: not upward closed
            name, lattice = "mid", U

            def __contains__(self, x):
                return U.leq("0.25", x) and U.leq(x, "0.75")

            def describe(self):
                return "mid"
        self.assertTrue(prime_filter_laws(Middle()))


class IntervalModelsTest(unittest.TestCase):
    def setUp(self):
        self.T = TwistStructure("Square", unit())
        self.sig = Signature("S", {"p", "q"}, {"a"})
        self.F = Frame("F", self.sig, self.T, [World("w0"), World("w1"), World("w2")], "w0", [
            ("a", "w0", "w1", ("0.9", "0.1")), ("a", "w0", "w2", ("1/3", "0.5")), ("a", "w1", "w2", "(1, 0)")])
        self.M = Model("M", self.F, {"w1": {"p": "(0.7, 0.2)"}, "w2": {"p": ("0.4", "0.4"), "q": ("1", "1")}})

    def test_values_and_semantics(self):
        T = self.T
        self.assertEqual(T.element("(1/4, 0.5)"), ("0.25", "0.5"))
        self.assertEqual(T.top, ("1", "0"))
        # ⟨a⟩p at w0 = (0.9,0.1)⊙(0.7,0.2) ⩏ (1/3,0.5)⊙(0.4,0.4)
        #           = (0.7, (0.9→0.2)⊓(0.7→0.1)) ⩏ (1/3, (1/3→0.4)⊓(0.4→0.5)) = (0.7, 0.1) ⩏ (1/3, 1) = (0.7, 0.1)
        self.assertEqual(evaluate("<a>p", self.M, "w0"), ("0.7", "0.1"))
        self.assertEqual(evaluate("[a]p", self.M, "w2"), T.top)
        designated = TwistFilter("tf", T, ThresholdFilter("h", unit(), "0.5"))
        self.assertIn(evaluate("<a>p", self.M, "w0"), designated)

    def test_satisfaction_condition(self):
        S1 = Signature("S1", {"x"}, {"go"})
        sigma = SignatureMorphism("σ", S1, self.sig, {"x": "p"}, {"go": "a"})
        R = model_reduct(self.M, sigma)
        for text in ["x", "<go>x", "[go](x -> <go>x)", "~x & <go>1"]:
            phi = parse(text)
            for w in self.M.worlds:
                self.assertEqual(evaluate(phi, R, w), evaluate(phi.translate(sigma), self.M, w))

    def test_generators(self):
        S = gen.state_names("s", 200)
        tr = gen.transitions("random successors", S, "a", self.T, k=2, seed=3)
        self.assertTrue(all(w in self.T and w != self.T.bottom for *_, w in tr))
        vals = gen.valuation(S, "p", self.T, seed=1)
        self.assertTrue(all(v in self.T for v in vals.values()))
        self.assertEqual(gen.parse_transitions("a, s0, s1, 1/3, 0.5", self.T), [("a", "s0", "s1", ("1/3", "0.5"))])
        self.assertEqual(gen.parse_transitions("a; s0; s1; (1, 0.25)", self.T), [("a", "s0", "s1", ("1", "0.25"))])

    def test_persistence_round_trip(self):
        with tempfile.TemporaryDirectory() as d:
            repo = Repository(d)
            U = unit()
            T = TwistStructure("Square", U)
            for obj in [U, ThresholdFilter("half", U, "0.5"), T, self.sig]:
                repo.add(obj)
            F = Frame("F", self.sig, T, self.F.worlds, "w0", list(self.F.transitions()))
            repo.add(F)
            repo.add(Model("M", F, {w: {p: self.M.value(w, p) for p in self.sig.propositions} for w in F.worlds}))
            fresh = Repository(d)
            self.assertEqual(fresh.load() + fresh.validate_all(), [])
            self.assertEqual(fresh.entry("lattice", "U"), {"name": "U", "type": "real_interval",
                                                           "lower": "0", "upper": "1"})
            self.assertEqual(fresh.entry("lattice_filter", "half"),
                             {"name": "half", "lattice": "U", "type": "threshold", "bound": "0.5", "strict": False})
            M2 = fresh.get("model", "M")
            self.assertEqual({w.name: v for w, v in evaluate_all("<a>p | q", M2).items()},
                             {w.name: v for w, v in evaluate_all("<a>p | q", self.M).items()})

    def test_other_infinite_kinds_are_not_supported(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "lattices.json"), "w", encoding="utf-8") as f:
                json.dump({"version": 2, "lattices": [{"name": "N", "type": "naturals"},
                                                      {"name": "P", "type": "product", "factors": ["N", "N"]}]}, f)
            repo = Repository(d)
            repo.load()
            problems = repo.validate_all()
            self.assertEqual(len(problems), 2)
            self.assertTrue(all("not supported" in p for p in problems))


class IntervalCalculatorTest(unittest.TestCase):
    def test_lattice(self):
        c = Calculator(unit())
        self.assertEqual(c.evaluate("0.5 & 1/3"), "1/3")
        self.assertEqual(c.evaluate("0.5 -> 1/4"), "0.25")
        self.assertEqual(c.evaluate("~0.5"), "0")
        self.assertIs(c.evaluate("1/3 <= 0.34"), True)
        with self.assertRaises(CalcError):
            c.evaluate("2")
        with self.assertRaises(CalcError):
            c.table("meet")
        i = Calculator(RealInterval("I", "-2", "3"))
        self.assertEqual(i.evaluate("-1 | -3/2"), "-1")
        self.assertEqual(i.evaluate("(-1 -> -3/2)"), "-1.5")
        self.assertEqual(i.evaluate("1 -> -2"), "-2")

    def test_twist(self):
        c = Calculator(TwistStructure("Sq", unit()))
        self.assertEqual(c.evaluate("(0.9, 0.1) * (0.7, 0.2)"), ("0.7", "0.1"))
        self.assertEqual(c.evaluate("~(1/3, 0.5)"), ("0.5", "1/3"))
        self.assertIs(c.evaluate("(0.5, 0.5) <=k (1, 1)"), True)


if __name__ == "__main__":
    unittest.main()
