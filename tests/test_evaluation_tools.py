"""The fast evaluator, explanations of values, translation along signature morphisms and the settings file."""

import json
import os
import random
import tempfile
import unittest

from plts_toolkit.core.algebra import RealInterval, TwistStructure
from plts_toolkit.core.errors import ValidationError
from plts_toolkit.core.institution import Frame, Model, Signature, SignatureMorphism, World
from plts_toolkit.core.logic import NamedFormula, evaluate, parse
from plts_toolkit.core.logic.explain import explain
from plts_toolkit.core.logic.fast import Cancelled, FastEvaluator, evaluate_all_fast
from plts_toolkit.core.logic.translation import satisfaction_condition, translate_formula
from plts_toolkit.services.settings import RECENT_LIMIT, Settings, update_config
from tests.fixtures import nine, sample_model

FORMULAS = ["p", "~q & r", "<a>p", "[b](p -> q)", "<a>[b]~r | <b>1", "(p <-> q) & [a]<b>q", "[a]0",
            "<b><a><b>(p | ~p)", "[a](p -> <b>(q & ~r)) | <a><b>[a](p <-> q)"]


def random_model(n: int, T: TwistStructure, seed: int = 1) -> Model:
    rng = random.Random(seed)
    els = list(T.elements) if T.is_finite else T.examples()
    sig = Signature("S", {"p", "q", "r"}, {"a", "b"})
    names = [f"s{i}" for i in range(n)]
    trans = []
    for w in names:
        for a in ("a", "b"):
            for _ in range(rng.randrange(0, 3)):
                trans.append((a, w, names[rng.randrange(n)], rng.choice(els[:-1])))
    F = Frame("F", sig, T, [World(x) for x in names], names[0], trans)
    return Model("M", F, {w: {p: rng.choice(els) for p in ("p", "q", "r")} for w in names})


class FastEvaluatorTest(unittest.TestCase):
    def test_same_values_as_the_definition(self):
        for T in (nine(), TwistStructure("Sq", RealInterval("U", 0, 1))):
            M = random_model(60, T, seed=7)
            for text in FORMULAS:
                phi = parse(text)
                fast = evaluate_all_fast(phi, M)
                for w in M.worlds:
                    with self.subTest(T=T.name, phi=text, w=w.name):
                        self.assertEqual(fast[w], evaluate(phi, M, w))

    def test_several_formulas_at_once(self):
        M = sample_model()
        phis = [parse(t) for t in FORMULAS]
        together = FastEvaluator(M).evaluate(phis)
        for phi, values in zip(phis, together):
            self.assertEqual(values, evaluate_all_fast(phi, M))

    def test_progress_and_cancel(self):
        M = random_model(5000, nine())
        calls = []
        FastEvaluator(M).evaluate([parse(FORMULAS[-1])], lambda d, t: calls.append((d, t)))
        self.assertTrue(calls)
        self.assertEqual(calls[-1][0], calls[-1][1])                 # ends at 100 %
        self.assertTrue(all(d <= t for d, t in calls))

        def stop(_d, _t):
            raise Cancelled()
        with self.assertRaises(Cancelled):
            FastEvaluator(M).evaluate([parse(FORMULAS[-1])], stop)

    def test_signature_is_checked(self):
        with self.assertRaises(ValidationError):
            evaluate_all_fast(parse("<c>z"), sample_model())


class ExplainTest(unittest.TestCase):
    def setUp(self):
        self.M = sample_model()
        self.T = self.M.twist_structure

    def test_every_step_has_the_value_of_the_definition(self):
        def walk(step):
            self.assertEqual(step.value, evaluate(step.formula, self.M, step.world))
            for c in step.children:
                self.assertEqual(c.world, step.world)
                walk(c)
        for text in FORMULAS:
            for w in self.M.worlds:
                walk(explain(parse(text), self.M, w))

    def test_diamond_terms_and_join(self):
        step = explain(parse("<a>p"), self.M, "w0")
        self.assertEqual([t.state.name for t in step.terms], ["w1", "w2"])
        for t in step.terms:
            self.assertEqual(t.weight, self.M.weight("a", "w0", t.state))
            self.assertEqual(t.argument, evaluate(parse("p"), self.M, t.state))
            self.assertEqual(t.product, self.T.product(t.weight, t.argument))
        self.assertEqual(step.join, self.T.join_all(t.product for t in step.terms))
        self.assertEqual(step.value, step.join)
        self.assertEqual(any(t.gives_join for t in step.terms), step.join in [t.product for t in step.terms])

    def test_box_is_the_negated_join_of_negated_arguments(self):
        step = explain(parse("[a]p"), self.M, "w0")
        for t in step.terms:
            self.assertEqual(t.argument, self.T.neg(evaluate(parse("p"), self.M, t.state)))
        self.assertEqual(step.value, self.T.neg(step.join))

    def test_no_successors(self):
        step = explain(parse("<b>p"), self.M, "w0")
        self.assertEqual(step.terms, [])
        self.assertEqual(step.value, self.T.bottom)

    def test_limit(self):
        M = random_model(30, nine(), seed=3)
        w = max(M.worlds, key=lambda x: len(M.successors("a", x)))
        k = len(M.successors("a", w))
        step = explain(parse("<a>p"), M, w, limit=1)
        self.assertEqual((len(step.terms), step.more_terms), (min(1, k), max(0, k - 1)))


class TranslationTest(unittest.TestCase):
    def setUp(self):
        self.M = sample_model()
        self.S1 = Signature("S1", {"x", "y"}, {"go", "back"})
        self.sigma = SignatureMorphism("σ", self.S1, self.M.signature, {"x": "p", "y": "r"},
                                       {"go": "a", "back": "b"})

    def test_translate_a_saved_formula(self):
        f = NamedFormula("Safe", self.S1, "[go](x -> <back>y)")
        g = translate_formula(f, self.sigma)
        self.assertEqual((g.name, g.signature), ("Safe_σ", self.M.signature))
        self.assertEqual(g.formula, parse("[a](p -> <b>r)"))
        self.assertIn("Safe", g.description)
        self.assertEqual(translate_formula(f, self.sigma, "T", "d").name, "T")

    def test_translation_needs_the_source_signature(self):
        f = NamedFormula("P", self.M.signature, "p")
        with self.assertRaises(ValidationError):
            translate_formula(f, self.sigma)

    def test_the_satisfaction_condition_holds(self):
        for text in ["x", "~y & x", "<go>x", "[back](x -> y)", "<go>[go]~x | <back>1", "(x <-> y) & [go]<back>y"]:
            check = satisfaction_condition(parse(text), self.sigma, self.M)
            with self.subTest(phi=text):
                self.assertTrue(check.holds)
                self.assertEqual(len(check.rows), len(self.M.worlds))
                self.assertEqual(check.translated, parse(text).translate(self.sigma))

    def test_the_model_must_be_over_the_target(self):
        other = Signature("S1copy", {"x", "y"}, {"go", "back"})
        tau = SignatureMorphism("τ", self.S1, other, {"x": "x", "y": "y"}, {"go": "go", "back": "back"})
        with self.assertRaises(ValidationError):
            satisfaction_condition(parse("x"), tau, self.M)


class SettingsTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.file = os.path.join(self.dir.name, "config.json")

    def tearDown(self):
        self.dir.cleanup()

    def test_recent_is_most_recent_first_without_duplicates(self):
        s = Settings(self.file)
        self.assertEqual(s.recent(), [])
        for i in range(RECENT_LIMIT + 3):
            s.add_recent("model", f"M{i}")
        s.add_recent("model", "M5")
        recent = s.recent()
        self.assertEqual(len(recent), RECENT_LIMIT)
        self.assertEqual(recent[0], ("model", "M5"))
        self.assertEqual(len(set(recent)), RECENT_LIMIT)
        s.remove_recent("model", "M5")
        self.assertNotIn(("model", "M5"), s.recent())
        s.clear_recent()
        self.assertEqual(s.recent(), [])

    def test_writes_keep_the_other_keys(self):
        update_config(self.file, dark_mode=True, font_size=12)
        s = Settings(self.file)
        s.add_recent("frame", "F")
        s.save_session({"model": "M", "open": [["model", "M"]]})
        update_config(self.file, font_size=13)
        with open(self.file, encoding="utf-8") as f:
            data = json.load(f)
        self.assertEqual((data["dark_mode"], data["font_size"]), (True, 13))
        self.assertEqual(data["recent"], [["frame", "F"]])
        self.assertEqual(s.session()["model"], "M")

    def test_a_broken_file_is_ignored(self):
        with open(self.file, "w", encoding="utf-8") as f:
            f.write("{not json")
        s = Settings(self.file)
        self.assertEqual((s.recent(), s.session()), ([], {}))
        s.add_recent("model", "M")
        self.assertEqual(s.recent(), [("model", "M")])


if __name__ == "__main__":
    unittest.main()
