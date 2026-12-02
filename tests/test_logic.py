import unittest

from plts_toolkit.core.errors import ValidationError
from plts_toolkit.core.logic import (TOP, And, Atom, Box, Diamond, Implies, Not, Or, ParseError, designated, evaluate,
                        evaluate_all, global_value, parse)
from tests.fixtures import sample_model, top_filter


class ParserTest(unittest.TestCase):
    def test_precedence(self):
        self.assertEqual(parse("~p & q | r"), Or(And(Not(Atom("p")), Atom("q")), Atom("r")))
        self.assertEqual(parse("p -> q -> r"), Implies(Atom("p"), Implies(Atom("q"), Atom("r"))))
        self.assertEqual(parse("<a>[b]p & 1"), And(Diamond("a", Box("b", Atom("p"))), TOP))

    def test_round_trip(self):
        for text in ["p", "~<a>(p | [b]q)", "(p <-> q) -> 0", "TOP & bot"]:
            f = parse(text)
            self.assertEqual(parse(str(f)), f)

    def test_errors(self):
        for bad in ["", "p &", "(p", "[]p", "<a p", "p q", "p $ q", "p - q"]:
            with self.subTest(bad=bad), self.assertRaises(ParseError):
                parse(bad)


class SemanticsTest(unittest.TestCase):
    def setUp(self):
        self.M = sample_model()
        self.T = self.M.twist_structure

    def test_atoms_and_connectives(self):
        self.assertEqual(evaluate("p", self.M, "w0"), ("1", "0"))
        self.assertEqual(evaluate("r", self.M, "w0"), self.T.bottom)        # unvalued = bottom
        self.assertEqual(evaluate("~q", self.M, "w0"), ("1", "h"))
        self.assertEqual(evaluate("p & q", self.M, "w0"), ("h", "1"))
        self.assertEqual(evaluate("p -> q", self.M, "w0"), ("h", "1"))

    def test_modalities(self):
        # <a>p at w0 = (1,0)⊙(h,h) ∨ (h,h)⊙(0,1)
        #            = (h, (1→h)∧(h→0)) ∨ (0, (h→1)∧(0→h)) = (h,0) ∨ (0,1) = (h,0)
        self.assertEqual(evaluate("<a>p", self.M, "w0"), ("h", "0"))
        # no a-successors at w2: <a> is bottom, [a] is top
        self.assertEqual(evaluate("<a>p", self.M, "w2"), self.T.bottom)
        self.assertEqual(evaluate("[a]p", self.M, "w2"), self.T.top)
        for w in self.M.worlds:
            self.assertEqual(evaluate("[a]q", self.M, w), evaluate("~<a>~q", self.M, w))

    def test_global_value_and_filter(self):
        values = evaluate_all("p | q", self.M)
        self.assertEqual(global_value("p | q", self.M), self.T.meet_all(values.values()))
        F = top_filter(self.T)
        self.assertTrue(designated(evaluate("p", self.M, "w0"), F))
        self.assertFalse(designated(evaluate("q", self.M, "w0"), F))

    def test_formula_must_fit_signature(self):
        with self.assertRaises(ValidationError):
            evaluate("zzz", self.M, "w0")
        with self.assertRaises(ValidationError):
            evaluate("<zzz>p", self.M, "w0")


if __name__ == "__main__":
    unittest.main()
