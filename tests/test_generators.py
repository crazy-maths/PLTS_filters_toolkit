import unittest

from plts_toolkit.core.institution import Frame, Model, Signature, World
from plts_toolkit.core.institution import generators as g
from tests.fixtures import nine


class GeneratorTest(unittest.TestCase):
    def setUp(self):
        self.T = nine()
        self.S = g.state_names("s", 50)

    def test_state_names(self):
        self.assertEqual(g.state_names("w", 3, start=8, pad=True), ["w08", "w09", "w10"])
        self.assertEqual(len(set(g.state_names("s", 5000))), 5000)

    def test_patterns(self):
        T, S = self.T, self.S
        self.assertEqual(len(g.transitions("chain", S, "a", T)), 49)
        self.assertEqual(len(g.transitions("cycle", S, "a", T)), 50)
        self.assertEqual(len(g.transitions("complete", S, "a", T)), 2500)
        succ = g.transitions("random successors", S, "a", T, k=3, seed=1)
        self.assertEqual(len(succ), 150)
        self.assertEqual(len({(s, t) for _, s, t, _ in succ}), 150)  # distinct per state
        self.assertEqual(succ, g.transitions("random successors", S, "a", T, k=3, seed=1))  # reproducible
        self.assertTrue(all(w != T.bottom for *_, w in succ))           # random weights avoid bottom
        self.assertTrue(all(w == ("1", "h") for *_, w in g.transitions("chain", S, "a", T, ("1", "h"))))
        sparse = g.transitions("random density", g.state_names("s", 1000), "a", T, p=0.001, seed=2)
        self.assertEqual(len(sparse), 1000)
        with self.assertRaises(ValueError):
            g.transitions("complete", g.state_names("s", 3000), "a", T)

    def test_generated_frame_builds(self):
        S = g.state_names("s", 2000)
        tr = g.transitions("random successors", S, "a", self.T, k=2, seed=0) + g.transitions("cycle", S, "b", self.T)
        F = Frame("F", Signature("S", {"p"}, {"a", "b"}), self.T, [World(s) for s in S], S[0], tr)
        self.assertEqual(sum(1 for _ in F.transitions("b")), 2000)
        val = g.valuation(S, "p", self.T, ("1", "0"), name_pattern=r"[05]$")
        M = Model("M", F, {s: {p: v} for (s, p), v in val.items()})
        self.assertEqual(M.value("s15", "p"), ("1", "0"))
        self.assertEqual(M.value("s16", "p"), self.T.bottom)

    def test_text_round_trip(self):
        T = self.T
        tr = g.transitions("random successors", self.S, "a", T, k=2, seed=3)
        self.assertEqual(g.parse_transitions(g.format_transitions(tr), T), tr)
        self.assertEqual(g.parse_transitions("a, s0, s1\n# comment\nb; s1; s2; (1, h)", T),
                         [("a", "s0", "s1", T.top), ("b", "s1", "s2", ("1", "h"))])
        self.assertEqual(g.parse_states("x\ny, Y\n"), [("x", ""), ("y", "Y")])
        self.assertEqual(g.parse_valuation("s0, p, 1, h", T), {("s0", "p"): ("1", "h")})
        for bad in ["a, s0", "a, s0, s1, 1", "a, s0, s1, 1, zz"]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                g.parse_transitions(bad, T)


if __name__ == "__main__":
    unittest.main()
