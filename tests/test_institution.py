import unittest

from plts_toolkit.core.errors import ValidationError
from plts_toolkit.core.institution import (FilteredModel, Frame, FrameMorphism, Model, ModelMorphism, Signature,
                              SignatureMorphism, World, frame_reduct, model_reduct)
from plts_toolkit.core.logic import evaluate, parse
from tests.fixtures import nine, sample_model, top_filter


class SignatureTest(unittest.TestCase):
    def setUp(self):
        self.S1 = Signature("S1", {"x", "y"}, {"go"})
        self.S2 = Signature("S2", {"p", "q", "r"}, {"a", "b"})

    def test_identifiers_must_be_parsable(self):
        for bad in ["", "a b", "TOP", "1", "p-q"]:
            with self.subTest(bad=bad), self.assertRaises(ValidationError):
                Signature("bad", {bad}, set())

    def test_morphism_must_be_total_into_target(self):
        with self.assertRaises(ValidationError) as cm:
            SignatureMorphism("s", self.S1, self.S2, {"x": "p"}, {"go": "zzz"})
        self.assertEqual(len(cm.exception.errors), 2)  # y unmapped, zzz not in S2

    def test_identity_and_composition(self):
        s = SignatureMorphism("s", self.S1, self.S2, {"x": "p", "y": "p"}, {"go": "b"})
        ident = SignatureMorphism.identity(self.S2)
        c = s.then(ident)
        self.assertEqual((c.prop_map, c.act_map), (s.prop_map, s.act_map))
        with self.assertRaises(ValidationError):
            ident.then(s)


class FrameModelTest(unittest.TestCase):
    def test_bottom_weights_are_not_transitions(self):
        M = sample_model()
        T = M.twist_structure
        self.assertEqual(M.weight("a", "w2", "w0"), T.bottom)
        M.frame.set_weight("a", "w0", "w1", T.bottom)
        self.assertNotIn(M.world("w1"), M.successors("a", "w0"))

    def test_frame_validation(self):
        sig = Signature("S", {"p"}, {"a"})
        T = nine()
        with self.assertRaises(ValidationError):
            Frame("F", sig, T, [World("w", "s"), World("v", "s")], "w")  # duplicate short name
        with self.assertRaises(ValueError):
            Frame("F", sig, T, [World("w")], "w", [("zzz", "w", "w", ("1", "0"))])
        with self.assertRaises(ValueError):
            Frame("F", sig, T, [World("w")], "v")

    def test_one_frame_many_models(self):
        M = sample_model()
        M2 = Model("M2", M.frame, {"w0": {"p": ("0", "0")}})
        self.assertIs(M2.frame, M.frame)
        self.assertEqual(M2.value("w0", "p"), ("0", "0"))
        self.assertEqual(M2.value("w1", "p"), M.twist_structure.bottom)

    def test_filtered_model(self):
        M = sample_model()
        FM = FilteredModel("FM", M, top_filter(M.twist_structure))
        self.assertTrue(FM.holds("w0", "p"))
        self.assertFalse(FM.holds("w0", "q"))  # ('h','1'): t not in {1}
        self.assertTrue(FM.related("b", "w2", "w0"))
        self.assertFalse(FM.related("a", "w0", "w2"))
        self.assertEqual(sorted((a, w.name, v.name) for a, w, v in FM.transitions()),
                         [("a", "w0", "w1"), ("b", "w1", "w2"), ("b", "w2", "w0")])


class MorphismTest(unittest.TestCase):
    def test_identity_is_a_model_morphism(self):
        M = sample_model()
        ModelMorphism("id", M, M, {w: w for w in M.worlds})

    def test_violations_are_all_reported(self):
        M = sample_model()
        with self.assertRaises(ValidationError) as cm:
            ModelMorphism("h", M, M, {"w0": "w1", "w1": "w1", "w2": "w1"})
        msgs = "\n".join(cm.exception.errors)
        self.assertIn("(init)", msgs)
        self.assertIn("(acc)", msgs)
        self.assertIn("(val)", msgs)

    def test_initial_state_must_be_preserved(self):
        M = sample_model()
        F = M.frame
        G = Frame("G", F.signature, F.twist_structure, [World(w.name) for w in F.worlds], "w1",
                  [(a, w.name, v.name, wt) for a, w, v, wt in F.transitions()])
        with self.assertRaises(ValidationError) as cm:  # identity on states, but w0 is not G's initial state
            FrameMorphism("h", F, G, {w.name: w.name for w in F.worlds})
        self.assertEqual(len(cm.exception.errors), 1)
        self.assertIn("(init)", cm.exception.errors[0])
        FrameMorphism("id", F, F, {w.name: w.name for w in F.worlds})

    def test_initial_state_is_optional(self):
        M = sample_model()
        F = M.frame
        plain = Frame("P", F.signature, F.twist_structure, [World(w.name) for w in F.worlds], None,
                      [(a, w.name, v.name, wt) for a, w, v, wt in F.transitions()])
        self.assertIsNone(plain.initial_world)
        ident = {w.name: w.name for w in F.worlds}
        FrameMorphism("to_pointed", plain, F, ident)  # no initial state in the source: no (init) condition
        with self.assertRaises(ValidationError) as cm:  # the source's initial state must go somewhere initial
            FrameMorphism("from_pointed", F, plain, ident)
        self.assertEqual(len(cm.exception.errors), 1)
        self.assertIn("(init)", cm.exception.errors[0])
        N = Model("N", plain, {"w0": {"p": ("1", "0")}})
        self.assertEqual(evaluate(parse("p"), N, "w0"), ("1", "0"))

    def test_partial_mapping(self):
        M = sample_model()
        with self.assertRaises(ValidationError):
            FrameMorphism("h", M.frame, M.frame, {"w0": "w0"})

    def test_frame_morphism_ignores_valuation(self):
        M = sample_model()
        low = Model("low", M.frame, {})
        FrameMorphism("h", M.frame, low.frame, {w: w for w in M.worlds})
        with self.assertRaises(ValidationError):
            ModelMorphism("h", M, low, {w: w for w in M.worlds})


class ReductTest(unittest.TestCase):
    def setUp(self):
        self.M = sample_model()
        self.S1 = Signature("S1", {"x", "y"}, {"go", "back"})
        self.sigma = SignatureMorphism("σ", self.S1, self.M.signature,
                                       {"x": "p", "y": "r"}, {"go": "a", "back": "b"})

    def test_reduct_structure(self):
        R = model_reduct(self.M, self.sigma)
        self.assertEqual(R.signature, self.S1)
        self.assertEqual(R.weight("go", "w0", "w2"), self.M.weight("a", "w0", "w2"))
        self.assertEqual(R.value("w1", "y"), self.M.value("w1", "r"))
        self.assertIs(R.origin.source, self.M)
        F = frame_reduct(self.M.frame, self.sigma)
        self.assertEqual(list(F.transitions("back")),
                         [("back", w, v, wt) for _, w, v, wt in self.M.transitions("b")])

    def test_reduct_needs_target_signature(self):
        R = model_reduct(self.M, self.sigma)
        with self.assertRaises(ValidationError):
            model_reduct(R, self.sigma)

    def test_satisfaction_condition(self):
        """M|σ ⊨ φ at w  has the same value as  M ⊨ σ(φ) at w."""
        R = model_reduct(self.M, self.sigma)
        formulas = ["x", "~y & x", "<go>x", "[back](x -> y)", "<go>[go]~x | <back>1",
                    "(x <-> y) & [go]<back>y", "[go]0", "<back><go><back>(x | ~x)"]
        for text in formulas:
            phi = parse(text)
            for w in self.M.worlds:
                with self.subTest(phi=text, w=w.name):
                    self.assertEqual(evaluate(phi, R, w), evaluate(phi.translate(self.sigma), self.M, w))


if __name__ == "__main__":
    unittest.main()
