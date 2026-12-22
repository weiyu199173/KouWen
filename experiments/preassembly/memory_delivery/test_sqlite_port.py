"""Temporary synthetic *host* profiles. No existing user DB, devices or SDK."""
from contextlib import closing, contextmanager
from dataclasses import replace
from pathlib import Path
import sqlite3
import tempfile
import unittest

from desktop.assistant import delegation, dsh_project, visual_effects
from desktop.assistant.session import Assistant
from memory_contract import Key, Refused, review_token
from sqlite_port import HostTx, migrate, profile_id


class SQLitePortCases(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="kw-b5-synthetic-")
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "fictional.sqlite"
        self.app = Assistant(self.path)
        self.task = delegation.start(self.app, "fixture-A", "虚构目标，无需执行。")
        self.addCleanup(self.close_owner)
        self.k = Key(profile_id(self.app), self.task.project, self.task.task_id,
                     self.task.revision, "c"*32, 1, 1)
        with self.tx() as db:
            visual_effects.setup(db)
            db.execute("INSERT INTO visual_input_receipt VALUES(?,?,?,?,?,?,?,?)",
                       (self.k.run,1,1,self.k.task,1,self.k.project,"submitted",0))
            db.execute("INSERT INTO visual_input_hold VALUES(?,?,?)", (self.k.task,1,self.k.run))
            migrate(db)
        self.save_cmd = self.command("save", 0)

    def close_owner(self):
        owner = getattr(self.app, "_dsh_live_creator", None)
        if owner is not None:
            owner.close()

    @contextmanager
    def tx(self, *, case="write"):
        # Only the file created by this test's TemporaryDirectory. Independent
        # connection each time; no app profile search, external network or devices.
        mode = "ro" if case == "read" else "rw"
        with closing(sqlite3.connect(self.path.as_uri()+"?mode="+mode, uri=True, timeout=0)) as db:
            if case == "read":
                db.execute("PRAGMA query_only=ON")
            db.execute("BEGIN" if case == "read" else "BEGIN IMMEDIATE")
            try:
                yield db
                db.commit()
            except BaseException:
                db.rollback()
                raise

    def port(self, db):
        return HostTx(db, self.app, self.k.project, self.task)

    def command(self, op, version, note=""):
        cmd = {"expected_version":version,"operation":op,"annotation":note}
        if op != "forget":
            with self.tx(case="read") as db:
                cmd["reviewed"] = review_token(self.port(db).view_for(self.k), self.k)
        return cmd

    def edit(self, cmd):
        with self.tx() as db:
            port = self.port(db)
            result = port.edit(self.k, **cmd)
            port.recheck(self.k, cmd)
        return result

    def current(self):
        with self.tx(case="read") as db:
            return self.port(db).memory_for(self.k)

    def test_save_edit_forget_roundtrip_without_resurrection(self):
        saved = self.edit(self.save_cmd)
        cmd = self.command("correct",1,"项目甲待复核")
        corrected = self.edit(cmd)
        with self.tx(case="read") as db:
            port = self.port(db)
            self.assertIsNone(port.cached_projection(saved, query_slot=True))
            card = port.cached_projection(corrected, query_slot=True)
            self.assertIn("用户补充（非效果证据）",card["detail"])
            self.assertFalse(card["receiptCurrent"])
        self.edit(self.command("forget",2))
        for old in (self.save_cmd,cmd):
            with self.assertRaises(Refused):
                self.edit(old)
        with self.tx() as db:
            # Simulate a late update to the SAME source, not a new user command.
            db.execute("UPDATE visual_input_receipt SET goal_verified=1")
        with self.tx(case="read") as db:
            port = self.port(db)
            self.assertIsNone(port.cached_projection(corrected, query_slot=True))
            self.assertEqual(port.memory_for(self.k).annotation,"")
            self.assertEqual(port.memory_for(self.k).state,"forgotten")
            self.assertEqual(db.execute("SELECT count(*) FROM visual_input_hold").fetchone()[0],1)

    def test_old_sqlite_backup_is_not_a_restore_instruction(self):
        saved = self.edit(self.save_cmd)
        with closing(sqlite3.connect(":memory:")) as old_snapshot:
            with self.tx(case="read") as db:
                db.backup(old_snapshot)
            self.edit(self.command("forget",1))
            version,state,note = old_snapshot.execute(
                "SELECT version,state,annotation FROM x_b5_memory").fetchone()
            stale = replace(saved,version=version,state=state,annotation=note)
            with self.tx(case="read") as db:
                self.assertIsNone(self.port(db).cached_projection(stale,query_slot=True))
                self.assertEqual(self.port(db).memory_for(self.k).state, "forgotten")

    def test_two_readers_one_version_loser_writes_nothing(self):
        self.edit(self.save_cmd)
        a = self.command("correct",1,"甲")
        b = self.command("correct",1,"乙")
        self.edit(a)
        with self.assertRaises(Refused):
            self.edit(b)
        self.assertEqual(self.current().annotation, "甲")

    def test_refusal_caught_inside_outer_transaction_does_not_seed_row(self):
        with self.tx() as db:
            port = self.port(db)
            bad = dict(self.save_cmd,reviewed=None)
            with self.assertRaises(Refused):
                port.edit(self.k,**bad)
            self.assertIsNone(port.memory_for(self.k))
        self.assertIsNone(self.current())

    def test_writer_contention_is_not_acknowledgement(self):
        with self.tx() as locked:
            self.assertTrue(locked.in_transaction)
            with self.assertRaises(sqlite3.OperationalError) as failure:
                self.edit(self.save_cmd)
            self.assertIn("locked", str(failure.exception))
        self.assertIsNone(self.current())

    def test_rollback_after_cas_is_visible_from_fresh_connection(self):
        self.edit(self.save_cmd)
        cmd = self.command("forget",1)
        with self.assertRaisesRegex(RuntimeError, "injected failure"):
            with self.tx() as db:
                self.port(db).edit(self.k, **cmd)
                raise RuntimeError("injected failure")
        self.assertEqual(self.current().state,"saved")

    def test_stale_receipt_rejected_without_persistent_candidate(self):
        with self.tx() as db:
            db.execute("UPDATE visual_input_receipt SET state='unknown'")
        with self.assertRaises(Refused):
            self.edit(self.save_cmd)
        self.assertIsNone(self.current())

    def test_scope_revision_and_changed_handoff_are_not_current(self):
        self.edit(self.save_cmd)
        stale = self.command("correct",1,"不可出现")
        with self.tx(case="read") as db:
            with self.assertRaises(Refused):
                HostTx(db,self.app,"fixture-B",self.task).memory_for(self.k)
            with self.assertRaises(Refused):
                self.port(db).memory_for(replace(self.k,profile="other"))
        dsh_project.checkpoint(self.path, self.k.project, dsh_project.SAVE, "用户新写的虚构进度")
        with self.assertRaises(Refused):
            self.edit(stale)
        # The profile owner may still forget the historical pointer.
        self.assertEqual(self.edit(self.command("forget",1)).state,"forgotten")

    def test_close_or_revise_never_applies_an_old_edit(self):
        self.edit(self.save_cmd)
        stale = self.command("correct",1,"旧修订")
        delegation.revise(self.app, self.task, "另一虚构目标")
        with self.assertRaises(Refused):
            self.edit(stale)
        self.assertEqual(self.current().version,1)

    def test_wrong_database_handle_is_denied(self):
        other = Path(self.path.parent)/"second-fixture.sqlite"
        Assistant(other)
        with closing(sqlite3.connect(other)) as db:
            db.execute("BEGIN IMMEDIATE")
            migrate(db)
            with self.assertRaises(Refused):
                HostTx(db,self.app,self.k.project,self.task)

    def test_closed_owner_vetoes_update_but_not_user_erasure(self):
        if not hasattr(delegation,"close_owned"):
            self.skipTest("pre-1.6 host has no owner-liveness gate")
        self.edit(self.save_cmd)
        stale = self.command("correct",1,"不再有效")
        delegation.close_owned(self.app,self.task)
        with self.assertRaises(Refused):
            self.edit(stale)
        self.assertEqual(self.edit(self.command("forget",1)).state,"forgotten")


class MigrationCases(unittest.TestCase):
    def test_upgrade_preserves_saved_and_forgotten_rows_and_unrelated_host_state(self):
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("PRAGMA user_version=13")
            visual_effects.setup(db)
            db.execute("INSERT INTO visual_input_hold VALUES('x',1,'y')")
            migrate(db,1)
            for i, state in enumerate(("saved","forgotten"),1):
                db.execute("INSERT INTO x_b5_memory VALUES(?,?,?,?,?,?,?,?,?)",
                           ("scope","A","a"*32,1,"b"*32,1,i,i,state))
            migrate(db,2)
            migrate(db,2)
            self.assertEqual(db.execute("SELECT state,annotation FROM x_b5_memory ORDER BY step").fetchall(),
                             [("saved",""),("forgotten","")])
            self.assertEqual(db.execute("PRAGMA user_version").fetchone(), (13,))
            self.assertEqual(db.execute("SELECT * FROM visual_input_hold").fetchall(),[("x",1,"y")])

    def test_failed_generation_switch_leaves_v1_intact_and_retryable(self):
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute("BEGIN IMMEDIATE")
            migrate(db,1)
            db.commit()
            db.execute("CREATE TRIGGER fixture_fail BEFORE UPDATE ON x_b5_schema "
                       "BEGIN SELECT RAISE(ABORT,'fixture transition blocked'); END")
            db.execute("BEGIN IMMEDIATE")
            with self.assertRaises(sqlite3.IntegrityError):
                migrate(db,2)
            db.commit()  # The caller swallowed the failure; even then v1 survives.
            self.assertEqual(db.execute("SELECT version FROM x_b5_schema").fetchone(), (1,))
            self.assertNotIn("annotation",[r[1] for r in db.execute("PRAGMA table_info(x_b5_memory)")])
            db.execute("DROP TRIGGER fixture_fail")
            db.execute("BEGIN IMMEDIATE")
            migrate(db,2)
            db.commit()
            self.assertEqual(db.execute("SELECT version FROM x_b5_schema").fetchone(), (2,))

    def test_partial_future_and_downgrade_do_not_repair_guess(self):
        with closing(sqlite3.connect(":memory:")) as db:
            with self.assertRaises(Refused): migrate(db)
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE x_b5_schema(slot,version)")
            with self.assertRaises(Refused): migrate(db)
            db.rollback()
            db.execute("BEGIN IMMEDIATE")
            migrate(db)
            with self.assertRaises(Refused): migrate(db,1)
            db.execute("UPDATE x_b5_schema SET version=99")
            with self.assertRaises(Refused): migrate(db)
            self.assertEqual(db.execute("SELECT version FROM x_b5_schema").fetchone(),(99,))
