import json
import os
import tempfile
import unittest

from plts_toolkit.core.institution import ModelMorphism, Signature, SignatureMorphism, model_reduct
from plts_toolkit.core.algebra import LatticeFilter, TwistFilter
from plts_toolkit.core.institution import FilteredModel, Model
from plts_toolkit.core.logic import evaluate_all
from plts_toolkit.persistence import Repository, RepositoryError
from tests.fixtures import sample_model


def _save_sample(repo: Repository):
    M = sample_model()
    T = M.twist_structure
    for obj in [T.lattice, T, M.signature, M.frame, M]:
        repo.add(obj)
    LF = LatticeFilter("LF", T.lattice, {"h", "1"})
    TF = TwistFilter("TF", T, LF)
    S1 = Signature("S1", {"x"}, {"go"})
    sigma = SignatureMorphism("sigma", S1, M.signature, {"x": "q"}, {"go": "a"})
    for obj in [LF, TF, FilteredModel("FM", M, TF), S1, sigma, model_reduct(M, sigma, "R"),
                ModelMorphism("id", M, M, {w: w for w in M.worlds})]:
        repo.add(obj)
    return M


class RepositoryTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.repo = Repository(self.dir.name)
        self.M = _save_sample(self.repo)

    def tearDown(self):
        self.dir.cleanup()

    def test_round_trip(self):
        fresh = Repository(self.dir.name)
        self.assertEqual(fresh.load(), [])
        M2 = fresh.get("model", "M")
        self.assertEqual({w.name: v for w, v in evaluate_all("<a>p | [b]~r", M2).items()},
                         {w.name: v for w, v in evaluate_all("<a>p | [b]~r", self.M).items()})
        self.assertIs(M2.twist_structure, fresh.get("twist_structure", "Nine"))  # shared, not copied
        R = fresh.get("model", "R")
        self.assertEqual(R.value("w2", "x"), self.M.value("w2", "q"))
        self.assertTrue(fresh.get("filtered_model", "FM").holds("w0", "p"))

    def test_frame_without_initial_state_round_trip(self):
        from plts_toolkit.core.institution import Frame, World
        F = self.M.frame
        self.repo.add(Frame("NoInit", F.signature, F.twist_structure, [World(w.name) for w in F.worlds], None,
                            [(a, w.name, v.name, wt) for a, w, v, wt in F.transitions()]))
        fresh = Repository(self.dir.name)
        fresh.load()
        G = fresh.get("frame", "NoInit")
        self.assertIsNone(G.initial_world)
        self.assertEqual(sorted(map(str, G.transitions())), sorted(map(str, F.transitions())))

    def test_delete_is_blocked_by_dependents(self):
        with self.assertRaises(RepositoryError) as cm:
            self.repo.remove("model", "M")
        self.assertIn("FM", str(cm.exception))
        self.repo.remove("model_morphism", "id")
        self.assertFalse(self.repo.has("model_morphism", "id"))

    def test_unsaved_dependency_and_duplicates(self):
        with self.assertRaises(RepositoryError):
            self.repo.add(self.M)  # same name
        other = sample_model()
        other.name = "M_other"
        other.frame.name = "F_unsaved"
        with self.assertRaises(RepositoryError):
            self.repo.add(other)

    def test_broken_entries_are_kept(self):
        path = os.path.join(self.dir.name, "models.json")
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        data["models"].append({"name": "bad", "frame": "missing", "valuation": {}})
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)
        fresh = Repository(self.dir.name)
        self.assertEqual(fresh.load(), [])          # loading only reads the index
        with self.assertRaises(RepositoryError):
            fresh.get("model", "bad")
        problems = fresh.validate_all()
        self.assertEqual(len(problems), 1)
        self.assertIn("bad", problems[0])
        fresh.save_all()
        with open(path, encoding="utf-8") as f:
            self.assertIn("bad", [m["name"] for m in json.load(f)["models"]])

    def test_loading_is_lazy(self):
        fresh = Repository(self.dir.name)
        fresh.load()
        self.assertFalse(fresh.is_loaded("model", "M"))
        fresh.get("filtered_model", "FM")
        self.assertTrue(fresh.is_loaded("model", "M"))           # built as a dependency
        self.assertFalse(fresh.is_loaded("model", "R"))          # untouched

    def test_dependencies_and_compatibility(self):
        deps = self.repo.dependencies("model", "R")
        self.assertEqual(deps.index(("lattice", "Three")) < deps.index(("twist_structure", "Nine")), True)
        self.assertIn(("signature_morphism", "sigma"), deps)
        self.assertEqual(self.repo.signature_of("model", "R"), "S1")
        self.assertEqual(self.repo.signature_of("model", "M"), "S2")
        self.assertEqual(self.repo.lattice_of("model", "R"), "Three")
        self.assertEqual(self.repo.lattice_of("twist_filter", "TF"), "Three")

    def test_replace_rebuilds_dependents(self):
        old_fm = self.repo.get("filtered_model", "FM")
        M2 = Model("M", self.M.frame, {}, "now empty")
        self.repo.add(M2, replace=True)
        new_fm = self.repo.get("filtered_model", "FM")
        self.assertIsNot(new_fm, old_fm)
        self.assertIs(new_fm.model, M2)
        self.assertFalse(new_fm.holds("w0", "p"))


if __name__ == "__main__":
    unittest.main()
