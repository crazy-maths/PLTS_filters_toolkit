import unittest
from itertools import product

from plts_toolkit.core.algebra import FiniteLattice as Lattice, LatticeFilter, TwistFilter, TwistStructure
from plts_toolkit.core.algebra.lattice import excluded_order_pairs
from plts_toolkit.core.errors import ValidationError
from tests.fixtures import boolean4, chain3, nine


class LatticeTest(unittest.TestCase):
    def test_order_closure_and_bounds(self):
        L = chain3()
        self.assertTrue(L.leq("0", "1"))  # from transitivity
        self.assertTrue(L.leq("h", "h"))  # from reflexivity
        self.assertEqual((L.bottom, L.top), ("0", "1"))
        self.assertEqual(L.covers(), [("0", "h"), ("h", "1")])

    def test_heyting_implication_is_computed(self):
        L = chain3()
        self.assertEqual(L.implies("1", "h"), "h")
        self.assertEqual(L.implies("h", "0"), "0")
        self.assertEqual(L.implies("h", "1"), "1")
        for a, b, c in product(L.elements, repeat=3):  # residuation
            self.assertEqual(L.leq(L.meet(a, c), b), L.leq(c, L.implies(a, b)))

    def test_explicit_implication_must_be_residuum(self):
        good = chain3().implication_table
        Lattice("ok", ["0", "h", "1"], [("0", "h"), ("h", "1")], good)
        bad = {**good, ("1", "h"): "1"}
        with self.assertRaises(ValidationError):
            Lattice("bad", ["0", "h", "1"], [("0", "h"), ("h", "1")], bad)

    def test_rejects_non_lattice_and_non_distributive(self):
        with self.assertRaises(ValidationError):  # two maximal elements
            Lattice("V", ["0", "a", "b"], [("0", "a"), ("0", "b")])
        with self.assertRaises(ValidationError):  # M3 diamond
            Lattice("M3", ["0", "a", "b", "c", "1"],
                    [("0", x) for x in "abc"] + [(x, "1") for x in "abc"])
        with self.assertRaises(ValidationError):  # cycle
            Lattice("cyc", ["0", "1"], [("0", "1"), ("1", "0")])


class TwistTest(unittest.TestCase):
    def test_bounds_and_negation(self):
        T = nine()
        self.assertEqual(len(T.elements), 9)
        self.assertEqual((T.top, T.bottom), (("1", "0"), ("0", "1")))
        for x in T.elements:
            self.assertEqual(T.neg(T.neg(x)), x)
            self.assertTrue(T.truth_leq(T.bottom, x) and T.truth_leq(x, T.top))
            self.assertEqual(T.product(T.bottom, x), T.bottom)  # bottom absorbs (sparse edges are safe)
            if T.lattice.meet(*x) == T.lattice.bottom:          # top is a unit of ⊙ only on consistent values
                self.assertEqual(T.product(T.top, x), x)
        self.assertEqual(T.product(T.top, ("1", "1")), ("1", "0"))

    def test_element_validation(self):
        T = nine()
        self.assertEqual(T.element(["1", "h"]), ("1", "h"))
        with self.assertRaises(ValueError):
            T.element(("1", "x"))


class FilterTest(unittest.TestCase):
    def test_filters_must_be_prime(self):
        L = boolean4()
        LatticeFilter("up_a", L, {"a", "1"})
        with self.assertRaises(ValidationError) as cm:   # {1} is proper but not prime: a ∨ b = 1
            LatticeFilter("top", L, {"1"})
        self.assertTrue(any(e.startswith("(∨) fails for a, b") for e in cm.exception.errors))
        for F in [{"h", "1"}, {"1"}]:                    # every proper filter of a chain is prime
            LatticeFilter("chain", chain3(), F)

    def test_invalid_filters(self):
        L = boolean4()
        for bad in [set(), {"0", "a", "b", "1"}, {"a"}, {"a", "b", "1"}, {"1"}]:
            with self.subTest(bad=bad), self.assertRaises(ValidationError):
                LatticeFilter("bad", L, bad)

    def test_twist_filter(self):
        T = nine()
        F = TwistFilter("f", T, LatticeFilter("h", T.lattice, {"h", "1"}))
        self.assertIn(("h", "1"), F)
        self.assertNotIn(("0", "0"), F)
        self.assertEqual(len(F.elements), 6)
        with self.assertRaises(ValidationError):
            TwistFilter("x", T, LatticeFilter("t", boolean4(), {"1"}))



class PrimeFilterDefinitionTest(unittest.TestCase):
    """The class accepts exactly the subsets satisfying the two biconditionals (brute force)."""

    def test_matches_definition_on_all_subsets(self):
        from itertools import chain, combinations
        for L in (boolean4(), chain3(), Lattice("D", list("0abc1"),  # diamond with an extra top
                                                [("0", "a"), ("0", "b"), ("a", "c"), ("b", "c"), ("c", "1")])):
            elems = L.elements
            for F in chain.from_iterable(combinations(elems, k) for k in range(len(elems) + 1)):
                F = set(F)
                expected = (0 < len(F) < len(elems) and all(
                    ((a in F and b in F) == (L.meet(a, b) in F)) and ((a in F or b in F) == (L.join(a, b) in F))
                    for a in elems for b in elems))
                with self.subTest(lattice=L.name, F=sorted(F)):
                    try:
                        LatticeFilter("f", L, F)
                        accepted = True
                    except ValidationError:
                        accepted = False
                    self.assertEqual(accepted, expected)


if __name__ == "__main__":
    unittest.main()


class ExcludedOrderPairsTest(unittest.TestCase):
    """The lattice dialog greys out a < b once b ≤ a follows from the ticked pairs (antisymmetry)."""

    def test_the_reverse_of_a_ticked_pair_is_excluded(self):
        self.assertEqual(excluded_order_pairs(["0", "1"], [("0", "1")]), {("1", "0"): ["0", "1"]})
        self.assertEqual(excluded_order_pairs(["0", "1"], []), {})

    def test_chains_exclude_the_reverse_of_every_consequence(self):
        ex = excluded_order_pairs(["0", "h", "1"], [("0", "h"), ("h", "1")])
        self.assertEqual(ex, {("h", "0"): ["0", "h"], ("1", "h"): ["h", "1"], ("1", "0"): ["0", "h", "1"]})

    def test_incomparable_elements_stay_free(self):
        ex = excluded_order_pairs(["0", "a", "b", "1"], [("0", "a"), ("0", "b"), ("a", "1"), ("b", "1")])
        self.assertNotIn(("a", "b"), ex)
        self.assertNotIn(("b", "a"), ex)

    def test_agrees_with_the_antisymmetry_check_of_the_lattice(self):
        """Ticking an allowed pair never creates a cycle; ticking an excluded one always does."""
        els = ["0", "a", "b", "1"]
        pairs = [(x, y) for x in els for y in els if x != y]
        for mask in range(1 << len(pairs)):            # every tick set on four elements
            ticked = [p for i, p in enumerate(pairs) if mask >> i & 1]
            if excluded_order_pairs(els, ticked).keys() & set(ticked):
                continue                                # the ticked set itself already has a cycle
            if any(excluded_order_pairs(els, ticked[:i]).get(p) for i, p in enumerate(ticked)):
                continue                                # not reachable by ticking in the dialog
            ex = excluded_order_pairs(els, ticked)
            for p in pairs:
                if p in ticked:
                    continue
                with self.subTest(ticked=ticked, p=p):
                    self.assertEqual(p in ex, _has_cycle(els, ticked + [p]))


def _has_cycle(els, pairs):
    leq = {(x, x) for x in els} | set(pairs)
    changed = True
    while changed:
        new = {(x, z) for x, y in leq for y2, z in leq if y == y2} - leq
        changed = bool(new)
        leq |= new
    return any((y, x) in leq for x, y in leq if x != y)
