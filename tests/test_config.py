"""The user folder (first start, data of older versions, examples) and the history of the editors."""

import json
import os
import tempfile
import unittest

from plts_toolkit.config.config import EXAMPLES_DIR, prepare_user_dir
from plts_toolkit.persistence import Repository
from plts_toolkit.ui.dialogs.history import SnapshotHistory


def _write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f)


class UserFolderTest(unittest.TestCase):
    def test_examples_on_first_start(self):
        with tempfile.TemporaryDirectory() as d:
            data = os.path.join(d, "data")
            notes = prepare_user_dir(data, os.path.join(d, "none"), EXAMPLES_DIR, os.path.join(d, "config.json"))
            self.assertEqual(len(notes), 1)
            self.assertIn("lattices.json", os.listdir(data))
            self.assertEqual(prepare_user_dir(data, os.path.join(d, "none"), EXAMPLES_DIR,
                                              os.path.join(d, "config.json")), [])   # only once

    def test_data_of_an_older_version_is_copied(self):
        with tempfile.TemporaryDirectory() as d:
            legacy, data, cfg = os.path.join(d, "old"), os.path.join(d, "data"), os.path.join(d, "config.json")
            _write(os.path.join(legacy, "lattices.json"), {"version": 2, "lattices": []})
            _write(os.path.join(legacy, "config.json"), {"dark_mode": True})
            _write(os.path.join(legacy, "backup_v1", "worlds.json"), {})
            notes = prepare_user_dir(data, legacy, EXAMPLES_DIR, cfg)
            self.assertIn("copied", notes[0])
            self.assertEqual(sorted(os.listdir(data)), ["backup_v1", "lattices.json"])
            with open(cfg, encoding="utf-8") as f:
                self.assertTrue(json.load(f)["dark_mode"])
            self.assertTrue(os.path.exists(os.path.join(legacy, "lattices.json")))   # the original is kept

    def test_existing_data_is_never_touched(self):
        with tempfile.TemporaryDirectory() as d:
            data = os.path.join(d, "data")
            _write(os.path.join(data, "models.json"), {"version": 2, "models": []})
            self.assertEqual(prepare_user_dir(data, EXAMPLES_DIR, EXAMPLES_DIR, os.path.join(d, "c.json")), [])
            self.assertEqual(os.listdir(data), ["models.json"])

    def test_the_examples_are_valid(self):
        repo = Repository(EXAMPLES_DIR)
        self.assertEqual(repo.load(), [])
        self.assertEqual(repo.validate_all(), [])
        self.assertTrue(repo.names("model"))


class SnapshotHistoryTest(unittest.TestCase):
    def setUp(self):
        self.state = {"x": 0}
        self.h = SnapshotHistory(lambda: dict(self.state), lambda s: self.state.update(s), limit=4)
        self.h.reset()

    def set(self, x):
        self.state["x"] = x
        return self.h.commit()

    def test_undo_redo(self):
        self.set(1)
        self.set(2)
        self.assertTrue(self.h.undo())
        self.assertEqual(self.state["x"], 1)
        self.assertTrue(self.h.undo())
        self.assertEqual(self.state["x"], 0)
        self.assertFalse(self.h.undo())
        self.assertTrue(self.h.redo())
        self.assertTrue(self.h.redo())
        self.assertEqual(self.state["x"], 2)
        self.assertFalse(self.h.redo())

    def test_unchanged_state_is_not_a_step_and_new_edit_drops_redo(self):
        self.assertFalse(self.h.commit())
        self.set(1)
        self.h.undo()
        self.set(5)
        self.assertFalse(self.h.can_redo())
        self.h.undo()
        self.assertEqual(self.state["x"], 0)

    def test_limit(self):
        for x in range(1, 10):
            self.set(x)
        n = 0
        while self.h.undo():
            n += 1
        self.assertEqual(n, 3)          # 4 snapshots kept
        self.assertEqual(self.state["x"], 6)

    def test_restoring_is_not_recorded(self):
        self.h._restore = lambda s: (self.state.update(s), self.h.commit())
        self.set(1)
        self.h.undo()
        self.assertTrue(self.h.can_redo())


if __name__ == "__main__":
    unittest.main()
