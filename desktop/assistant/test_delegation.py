"""Cross-Assistant task fencing; fictional goals and no input/network."""
from contextlib import closing
from pathlib import Path
import shutil
import sqlite3
import tempfile
import unittest

from .session import Assistant
from . import delegation as d, dsh_project


class DelegationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.app = Assistant(Path(self.temp.name) / "state.sqlite3")
        self.peer = Assistant(self.app.path)

    def test_text_voice_share_id_but_old_revision_never_current(self):
        first = d.start(self.app, "demo", "first goal")
        self.assertEqual(d.latest(self.peer, "demo"), first)
        self.assertIsNone(d.latest(self.peer, "other"))
        self.assertTrue(d.pause(self.app, first))
        self.assertFalse(d.current(self.peer, first))
        self.assertIsNone(d.latest(self.peer, "demo"))
        changed = d.revise(self.app, first, "corrected goal", source="voice")
        self.assertEqual((changed.task_id, changed.revision), (first.task_id, 2))
        self.assertEqual((changed.original_goal, changed.original_source), ("first goal", "text"))
        self.assertEqual((changed.goal, changed.source), ("corrected goal", "voice"))
        self.assertTrue(d.current(self.peer, changed))
        self.assertFalse(d.current(self.peer, first))
        self.assertFalse(d.pause(self.app, first))
        self.assertFalse(d.revoke(self.app, first))
        with self.assertRaises(ValueError):
            d.revise(self.app, first, "late final", source="voice")
        self.assertEqual(d.latest(self.peer, "demo"), changed)

    def test_explicit_new_task_retires_including_other_project(self):
        old = d.start(self.app, None, "first goal", source="voice")
        new = d.start(self.peer, "other", "second goal")
        self.assertNotEqual(old.task_id, new.task_id)
        self.assertFalse(d.current(self.app, old))
        self.assertFalse(d.revoke(self.app, old))
        self.assertTrue(d.current(self.peer, new))
        self.assertEqual(new.original_goal, "second goal")

    def test_revoke_paused_task_clears_goal_no_replay(self):
        old = d.start(self.app, None, "private fictional goal")
        self.assertTrue(d.pause(self.app, old))
        self.assertTrue(d.revoke(self.peer, old))
        self.assertIsNone(d.latest(self.app, None))
        with self.assertRaises(ValueError):
            d.revise(self.peer, old, "late correction")
        with closing(sqlite3.connect(self.app.path)) as db:
            self.assertEqual(db.execute("SELECT active,goal,original_goal FROM dsh_delegation").fetchone(), (0, "", ""))

    def test_replacement_same_row_copy_cannot_reuse_identity(self):
        old = d.start(self.app, "demo", "first goal")
        path = self.app.path
        original = path.with_name("old.sqlite3")
        path.rename(original)
        shutil.copyfile(original, path)
        path.chmod(0o600)
        replacement = Assistant(path)
        self.assertFalse(d.current(self.app, old))
        self.assertFalse(d.current(replacement, old))
        self.assertFalse(d.revoke(replacement, old))
        with self.assertRaises(ValueError):
            d.revise(replacement, old, "late correction")

    def test_transaction_guard_and_busy_profile_fail_closed(self):
        old = d.start(self.app, None, "first goal")
        with closing(sqlite3.connect(self.app.path)) as db:
            db.execute("BEGIN IMMEDIATE")
            self.assertTrue(d.current_in(self.app, db, old))
            self.assertFalse(d.revoke(self.peer, old))
            # Even if the durable write loses the lock, the revision-scoped
            # latch independently prevents a SECOND input and late final.
            self.assertFalse(d.current_in(self.app, db, old))
            db.rollback()
        self.assertFalse(d.current(self.app, old))
        with self.assertRaises(ValueError):
            d.revise(self.peer, old, "late correction")
        self.assertTrue(d.revoke(self.peer, old))
        new = d.start(self.peer, None, "new goal")
        with closing(sqlite3.connect(self.app.path)) as db:
            db.execute("BEGIN IMMEDIATE")
            self.assertFalse(d.current_in(self.app, db, old))
            self.assertTrue(d.current_in(self.app, db, new))
            db.rollback()
        with closing(sqlite3.connect(self.app.path)) as db:
            db.execute("BEGIN EXCLUSIVE")
            self.assertFalse(d.current(self.peer, new))
            self.assertFalse(d.pause(self.peer, new))
            db.rollback()
        self.assertFalse(d.current(self.app, new))
        self.assertEqual(d.state(self.app, new), "paused")
        fixed = d.revise(self.app, new, "confirmed correction", source="voice")
        self.assertTrue(d.current(self.app, fixed))

    def test_correction_veto_precedes_busy_writer(self):
        old = d.start(self.app, None, "old goal")
        with closing(sqlite3.connect(self.app.path)) as db:
            db.execute("BEGIN IMMEDIATE")
            with self.assertRaises(sqlite3.Error):
                d.revise(self.peer, old, "correction")
            self.assertFalse(d.current_in(self.app, db, old))
            db.rollback()
        self.assertEqual(d.state(self.app, old), "paused")
        corrected = d.revise(self.peer, old, "correction")
        self.assertTrue(d.current(self.app, corrected))

    def test_project_checkpoint_revision_invalidates_visual_and_text_owner(self):
        dsh_project.checkpoint(self.app.path, "demo", dsh_project.SAVE, "fictional checkpoint")
        old = d.start(self.app, "demo", "old goal")
        dsh_project.checkpoint(self.peer.path, "other", dsh_project.SAVE, "other project")
        self.assertTrue(d.current(self.app, old))
        dsh_project.checkpoint(self.peer.path, "demo", dsh_project.DELETE)
        self.assertFalse(d.current(self.app, old))
        self.assertIsNone(d.latest(self.peer, "demo"))
        with self.assertRaises(ValueError):
            d.revise(self.peer, old, "stale revision")
        self.assertTrue(d.revoke(self.app, old))

    def test_invalid_data_creates_no_task(self):
        for args in [("bad project", "goal", "text"), (None, "  ", "voice"), (None, "goal", "model")]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                d.start(self.app, args[0], args[1], source=args[2])
        self.assertIsNone(d.latest(self.app, None))


if __name__ == "__main__":
    unittest.main()
