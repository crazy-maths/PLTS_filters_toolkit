"""The formula library (named Σ-sentences), batch evaluation and the comparison of twist filters."""

import tempfile
import unittest

from plts_toolkit.core.algebra import LatticeFilter, TwistFilter
from plts_toolkit.core.errors import ValidationError
from plts_toolkit.core.logic import NamedFormula, evaluate, evaluate_all, evaluate_formulas, parse
from plts_toolkit.export.latex_export import agreement
from plts_toolkit.persistence import Repository
from plts_toolkit.persistence.repository import RepositoryError
from tests.fixtures import sample_model, top_filter


def filters(T):
    return [top_filter(T), TwistFilter("half", T, LatticeFilter("LF", T.lattice, {"h", "1"}))]


class NamedFormulaTest(unittest.TestCase):
    def test_a_sentence_of_its_signature(self):
        S = sample_model().signature
        f = NamedFormula("  Safe ", S, " [a]( p ->   <b>q ) ", "d")
        self.assertEqual((f.name, f.text, f.description), ("Safe", "[a]( p -> <b>q )", "d"))
        self.assertEqual(f.formula, parse("[a](p -> <b>q)"))

    def test_symbols_outside_the_signature_are_refused(self):
        S = sample_model().signature
        with self.assertRaises(ValidationError) as e:
            NamedFormula("bad", S, "<c>z & p")
        self.assertEqual(len(e.exception.errors), 2)   # proposition z and action c
        with self.assertRaises(ValidationError):
            NamedFormula("bad", S, "p &")              # cannot be read
        with self.assertRaises(ValidationError):
            NamedFormula(" ", S, "p")                  # no name


class LibraryStorageTest(unittest.TestCase):
    def test_round_trip_and_dependency_on_the_signature(self):
        M = sample_model()
        with tempfile.TemporaryDirectory() as d:
            repo = Repository(d)
            repo.load()
            repo.add(M.signature)
            repo.add(NamedFormula("Safe", M.signature, "[a](p -> <b>q)", "a description"))
            fresh = Repository(d)
            self.assertEqual(fresh.load(), [])
            f = fresh.get("formula", "Safe")
            self.assertEqual((f.signature, f.text, f.description), (M.signature, "[a](p -> <b>q)", "a description"))
            self.assertEqual(fresh.dependents("signature", M.signature.name), [("formula", "Safe")])
            with self.assertRaises(RepositoryError):
                fresh.remove("signature", M.signature.name)   # used by the formula
            fresh.remove("formula", "Safe")
            fresh.remove("signature", M.signature.name)


class EvaluationTest(unittest.TestCase):
    def setUp(self):
        self.M = sample_model()
        self.F = filters(self.M.twist_structure)
        self.phis = [parse("[a](p -> <b>q) | ~r"), parse("p & q"), parse("<a>1")]

    def test_batch_equals_one_by_one(self):
        evs = evaluate_formulas(self.phis, self.M, ["one", "two", "three"])
        self.assertEqual([e.name for e in evs], ["one", "two", "three"])
        for phi, e in zip(self.phis, evs):
            self.assertEqual(e.values, evaluate_all(phi, self.M))
            self.assertEqual(e.value, self.M.twist_structure.meet_all(e.values.values()))
            for F in self.F:
                self.assertEqual(e.designated(F), e.value in F)
                self.assertEqual(e.count(F), sum(v in F for v in e.values.values()))
                self.assertEqual(len(e.designated_states(F)), e.count(F))

    def test_local(self):
        e = evaluate_formulas(self.phis[:1], self.M, world="w1")[0]
        self.assertTrue(e.is_local)
        self.assertEqual(list(e.values), [self.M.world("w1")])
        self.assertEqual(e.value, evaluate(self.phis[0], self.M, "w1"))

    def test_a_larger_filter_designates_at_least_as_much(self):
        top, half = self.F   # {1} ⊆ {h, 1}
        for e in evaluate_formulas(self.phis, self.M):
            self.assertLessEqual(e.count(top), e.count(half))
            self.assertLessEqual(e.designated(top), e.designated(half))

    def test_agreement_counts_states_where_the_filters_answer_alike(self):
        values = evaluate_all(self.phis[0], self.M)
        expected = sum(1 for v in values.values() if (v in self.F[0]) == (v in self.F[1]))
        self.assertEqual(agreement(values, self.F), expected)
        self.assertEqual(agreement(values, self.F[:1]), len(values))

    def test_signature_is_checked(self):
        with self.assertRaises(ValidationError):
            evaluate_formulas([parse("zzz")], self.M)


if __name__ == "__main__":
    unittest.main()
