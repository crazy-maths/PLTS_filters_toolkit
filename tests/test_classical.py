"""Classical satisfaction ⊨ in the crisp LTS M_F of a filtered model."""

import random
import unittest

from plts_toolkit.core.algebra import LatticeFilter, TwistFilter
from plts_toolkit.core.errors import ValidationError
from plts_toolkit.core.institution import FilteredModel
from plts_toolkit.core.logic import parse
from plts_toolkit.core.logic.classical import evaluate_classical, extension
from plts_toolkit.core.logic.syntax import And, Atom, Box, Const, Diamond, Iff, Implies, Not, Or

from tests.fixtures import sample_model, top_filter


def names(states):
    return sorted(w.name for w in states)


def naive(f, fm, w) -> bool:
    """The definition, state by state."""
    if isinstance(f, Const):
        return f.top
    if isinstance(f, Atom):
        return fm.holds(w, f.name)
    if isinstance(f, Not):
        return not naive(f.arg, fm, w)
    if isinstance(f, And):
        return naive(f.left, fm, w) and naive(f.right, fm, w)
    if isinstance(f, Or):
        return naive(f.left, fm, w) or naive(f.right, fm, w)
    if isinstance(f, Implies):
        return (not naive(f.left, fm, w)) or naive(f.right, fm, w)
    if isinstance(f, Iff):
        return naive(f.left, fm, w) == naive(f.right, fm, w)
    succ = [v for v in fm.worlds if fm.related(f.action, w, v)]
    if isinstance(f, Diamond):
        return any(naive(f.arg, fm, v) for v in succ)
    return all(naive(f.arg, fm, v) for v in succ)


def random_formula(rng, depth):
    if depth == 0 or rng.random() < 0.2:
        return rng.choice([Atom("p"), Atom("q"), Atom("r"), Const(True), Const(False)])
    kind = rng.choice([Not, And, Or, Implies, Iff, Diamond, Box])
    if kind is Not:
        return Not(random_formula(rng, depth - 1))
    if kind in (Diamond, Box):
        return kind(rng.choice("ab"), random_formula(rng, depth - 1))
    return kind(random_formula(rng, depth - 1), random_formula(rng, depth - 1))


class ClassicalTest(unittest.TestCase):
    def setUp(self):
        M = sample_model()
        self.fm = FilteredModel("FM", M, top_filter(M.twist_structure))
        T = M.twist_structure
        upper = TwistFilter("h", T, LatticeFilter("h", T.lattice, {"h", "1"}))
        self.fm_h = FilteredModel("FMh", M, upper)

    def test_by_hand(self):
        # M_F with F = {1}: transitions a w0→w1, b w1→w2, b w2→w0; p at w0, r at w1, q at w2
        fm = self.fm
        self.assertEqual(names(extension(parse("p"), fm)), ["w0"])
        self.assertEqual(names(extension(parse("~p"), fm)), ["w1", "w2"])
        self.assertEqual(names(extension(parse("<a>r"), fm)), ["w0"])
        self.assertEqual(names(extension(parse("[a]r"), fm)), ["w0", "w1", "w2"])   # w1, w2: no a-successor
        self.assertEqual(names(extension(parse("<b><b>p"), fm)), ["w1"])
        self.assertEqual(names(extension(parse("p -> q"), fm)), ["w1", "w2"])
        self.assertEqual(names(extension(parse("0"), fm)), [])
        # with F = {h, 1} the transition a w0→w2 (h, h) is kept as well, and p holds at w1
        self.assertEqual(names(extension(parse("[a]r"), self.fm_h)), ["w1", "w2"])
        self.assertEqual(names(extension(parse("p"), self.fm_h)), ["w0", "w1"])

    def test_local_and_global(self):
        ev_local, = evaluate_classical([parse("<a>r")], self.fm, world="w0")
        self.assertTrue(ev_local.is_local and ev_local.holds)
        ev_global, = evaluate_classical([parse("<a>r")], self.fm)
        self.assertFalse(ev_global.holds)
        taut, = evaluate_classical([parse("p | ~p")], self.fm)
        self.assertTrue(taut.holds)

    def test_agrees_with_the_definition(self):
        rng = random.Random(7)
        for fm in (self.fm, self.fm_h):
            for _ in range(300):
                f = random_formula(rng, 4)
                ext = extension(f, fm)
                for w in fm.worlds:
                    self.assertEqual(w in ext, naive(f, fm, w), (str(f), w.name))

    def test_latex_report(self):
        from plts_toolkit.export.latex_export import classical_tex
        single = evaluate_classical([parse("<a>r")], self.fm)
        doc = classical_tex(single, self.fm.model.world("w0"))
        self.assertIn(r"M_F \not\models \varphi", doc)
        self.assertIn(r"w_{0} \models \varphi", doc.replace(r"\mathrm{w0}", "w_{0}"))
        self.assertNotIn(r"\pmodels", doc)
        several = evaluate_classical([parse("p"), parse("p | ~p")], self.fm, ["P", "LEM"])
        doc = classical_tex(several)
        self.assertIn("LEM", doc)
        self.assertIn("3/3", doc)

    def test_signature_is_checked(self):
        with self.assertRaises(ValidationError):
            extension(parse("<c>p"), self.fm)


if __name__ == "__main__":
    unittest.main()
