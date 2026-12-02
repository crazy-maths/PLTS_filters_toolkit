import unittest

from plts_toolkit.core.algebra.calculator import CalcError, Calculator
from tests.fixtures import chain3, nine


class LatticeCalculatorTest(unittest.TestCase):
    def setUp(self):
        self.c = Calculator(chain3())

    def test_operations(self):
        ev = self.c.evaluate
        self.assertEqual(ev("h & 1"), "h")
        self.assertEqual(ev("h | 0"), "h")
        self.assertEqual(ev("1 -> h"), "h")
        self.assertEqual(ev("~h"), "0")                 # h → 0
        self.assertEqual(ev("h -> 0 -> 1"), "1")        # right associative
        self.assertEqual(ev("(h <-> 1)"), "h")
        self.assertEqual(ev("meet(1, h, 1)"), "h")
        self.assertEqual(ev("TOP & BOT"), "0")

    def test_comparisons(self):
        ev = self.c.evaluate
        self.assertIs(ev("h <= 1"), True)
        self.assertIs(ev("1 <= h"), False)
        self.assertIs(ev("1 >= h"), True)
        self.assertIs(ev("h & 1 = h"), True)

    def test_errors(self):
        for bad in ["", "h &", "x", "(1, 0)", "h <=k 1", "kmeet(h, 1)", "(h", "'h", "h $"]:
            with self.subTest(bad=bad), self.assertRaises(CalcError):
                self.c.evaluate(bad)

    def test_table(self):
        head, rows = self.c.table("implies")
        self.assertEqual(head, ["→", "0", "1", "h"])
        self.assertEqual(rows[2], ["h", "0", "1", "1"])


class TwistCalculatorTest(unittest.TestCase):
    def setUp(self):
        self.T = nine()
        self.c = Calculator(self.T)

    def test_pairs_and_operations(self):
        ev, T = self.c.evaluate, self.T
        self.assertEqual(ev("(1, h)"), ("1", "h"))
        self.assertEqual(ev("(h & 1, 0)"), ("h", "0"))          # components are lattice expressions
        self.assertEqual(ev("~(1, h)"), ("h", "1"))
        self.assertEqual(ev("(1,0) * (h,h)"), T.product(("1", "0"), ("h", "h")))
        self.assertEqual(ev("(1,0) => (h,h)"), T.implies(("1", "0"), ("h", "h")))
        self.assertEqual(ev("(1,1) -> (0,1)"), T.join(T.neg(("1", "1")), ("0", "1")))
        self.assertEqual(ev("kmeet((1,0), (h,1))"), ("h", "0"))
        self.assertEqual(ev("kjoin((1,0), (h,1))"), ("1", "1"))
        self.assertEqual(ev("TOP"), ("1", "0"))
        self.assertEqual(ev("snd((1, h))"), "h")
        self.assertEqual(ev("join((0,1), (h,h), (1,1))"), ("1", "h"))

    def test_orders(self):
        ev = self.c.evaluate
        self.assertIs(ev("(h, h) <= (1, 0)"), True)
        self.assertIs(ev("(1, 1) <= (1, 0)"), True)
        self.assertIs(ev("(1, 1) <=k (1, 0)"), False)
        self.assertIs(ev("(1, 0) <=k (1, 1)"), True)

    def test_type_errors(self):
        for bad in ["(1,0) & h", "(1, (1,0))", "~(h <= 1)", "fst(h)"]:
            with self.subTest(bad=bad), self.assertRaises(CalcError):
                self.c.evaluate(bad)

    def test_table_sizes(self):
        head, rows = self.c.table("product")
        self.assertEqual((len(head), len(rows)), (10, 9))
        head, rows = self.c.table("neg")
        self.assertEqual(len(rows), 9)


if __name__ == "__main__":
    unittest.main()
