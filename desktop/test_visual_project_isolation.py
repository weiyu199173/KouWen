"""P0-1: actual Host/SQLite/CLI with in-memory synthetic screen and model doubles."""
from contextlib import closing, nullcontext, redirect_stdout
import io
import json
import os
from pathlib import Path
import shutil
import sqlite3
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

from PIL import Image

from desktop.assistant import delegation, visual_progress as vp
from desktop.assistant.session import Assistant
from desktop.dsh_visual import VisualModel, __main__ as cli
from desktop.dsh_visual.native import ForegroundScreen, Surface
from desktop.host import Host


class VisualProjectIsolation(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = self.root / "state.sqlite3"
        self.app = Assistant(self.path)
        self.task = delegation.start(self.app, "alpha", "查看虚构测试窗")
        self.note = "甲的虚构下一项"

    def host(self, project):
        host = Host(Assistant(self.path), dsh_project_name=project)
        self.addCleanup(host.begin_shutdown)
        return host

    def command(self, host, text):
        self.assertTrue(host.command({"kind": "text", "text": text}))
        end = time.monotonic() + 3
        while time.monotonic() < end:
            snap = host.snapshot()
            if snap["phase"] != "thinking":
                return snap["detail"]
            time.sleep(.005)
        self.fail("Host did not publish a local reply")

    def query(self, host):
        return self.command(host, vp.QUERY)

    def assert_hidden(self, host, *extra):
        detail = self.query(host)
        for token in (self.task.task_id[:8], self.note, "次已记录的看屏任务", *extra):
            self.assertNotIn(token, detail)

    def cli_receipt(self):
        # Ask is terminal without input. No real driver, review window, file upload or model call.
        backend = Mock()
        backend.surface.return_value = Surface(4, 10, 10, 1, 5)
        backend.grab.return_value = Image.new("RGB", (10, 10))
        screen = ForegroundScreen(backend)
        callbacks = []
        begin = vp.begin_linked

        def observed(app, task):
            value = begin(app, task)
            callbacks.append(value)
            return value

        answer = json.dumps(dict(action="ask", evidence="虚构图", expected="请确认"))
        with (patch.dict(os.environ, {"DEEPSEEK_API_KEY": "offline-fixture"}, clear=True),
              patch.object(cli, "lease", return_value=nullcontext()), patch.object(cli, "open_screen", return_value=screen),
              patch.object(VisualModel, "_exchange", return_value=answer) as transport,
              patch("desktop.control.cli.review", return_value=True), patch.object(vp, "begin_linked", side_effect=observed),
              patch("builtins.input", return_value="确认此修订"), patch.object(cli.time, "sleep"), redirect_stdout(io.StringIO())):
            code = cli.main(["--upload-screen-to-files", "--progress-profile", str(self.root),
                             "--delegation-project", "alpha", "--steps", "1"])
        self.assertEqual(code, 0)
        transport.assert_called_once()
        backend.send.assert_not_called()
        self.assertEqual(len(callbacks), 1)
        return callbacks[0]

    def legacy_receipt(self, *, orphan):
        # On-disk schema used by the previous release. Its display nonce rotated
        # on an edit but the run/claim nonce did not. No candidate migration helpers.
        run_nonce = "a" * 32
        display_nonce = "b" * 32 if orphan else run_nonce
        with closing(sqlite3.connect(self.path)) as db, db:
            db.executescript("""
                CREATE TABLE visual_checkpoint(slot INTEGER PRIMARY KEY CHECK(slot=1),
                    serial INTEGER NOT NULL, nonce TEXT NOT NULL, outcome TEXT NOT NULL, next_item TEXT);
                CREATE TABLE visual_delegation(slot INTEGER PRIMARY KEY CHECK(slot=1),
                    nonce TEXT NOT NULL, task_id TEXT NOT NULL, revision INTEGER NOT NULL, project TEXT);
                CREATE TABLE dsh_visual_veto(slot INTEGER PRIMARY KEY CHECK(slot=1),
                    nonce TEXT NOT NULL, requested INTEGER NOT NULL);
            """)
            db.execute("INSERT INTO visual_checkpoint VALUES(1,1,?,'stopped',?)",
                       (display_nonce, self.note if orphan else None))
            db.execute("INSERT INTO visual_delegation VALUES(1,?,?,?,?)",
                       (run_nonce, self.task.task_id, self.task.revision, self.task.project))
            db.execute("INSERT INTO dsh_visual_veto VALUES(1,?,0)", (run_nonce,))

    def receipt_rows(self):
        with closing(sqlite3.connect(self.path.as_uri()+"?mode=ro", uri=True)) as db:
            schema = db.execute("SELECT type,name,sql FROM sqlite_master WHERE name LIKE '%visual%' ORDER BY name").fetchall()
            return schema, [db.execute("SELECT * FROM " + table).fetchall() for table in
                            ("visual_checkpoint", "visual_delegation", "dsh_visual_veto")]

    def test_no_terminal_receipt_does_not_assume_a_linked_cli(self):
        vp.begin_linked(self.app, self.task)
        detail = self.query(self.host("alpha"))
        self.assertIn("尚无结束回执", detail)
        self.assertIn("不能确认任务仍在运行", detail)
        self.assertIn("若从小黑洞发起", detail)
        self.assertIn("若从终端发起", detail)
        self.assertIn("Ctrl+C", detail)
        self.assert_hidden(self.host("beta"))

    def test_cli_receipt_owner_survives_save_replace_forget_and_reopen(self):
        record, retired, gate = self.cli_receipt()
        alpha, beta, default = self.host("alpha"), self.host("beta"), self.host(None)
        self.assertIn(self.task.task_id[:8], self.query(alpha))
        self.assert_hidden(beta)
        old_view = self.host("alpha")
        self.assertIn(self.task.task_id[:8], self.query(old_view))
        self.assertIn("已保存", self.command(alpha, f"{vp.SAVE} 1：{self.note}"))
        self.assert_hidden(beta)
        self.assert_hidden(default)
        # An owner with an old displayed witness cannot overwrite the edit of a newer view.
        self.command(old_view, f"{vp.SAVE} 1：过时的虚构修改")
        reopened = self.host("alpha")
        detail = self.query(reopened)
        self.assertIn(self.note, detail)
        self.assertIn(self.task.task_id[:8], detail)
        self.assertIn("修订 1", detail)
        self.assertNotIn("过时的虚构修改", detail)
        self.assertIn("已保存", self.command(reopened, f"{vp.SAVE} 1：替换后的虚构下一项"))
        self.assert_hidden(beta, "替换后的虚构下一项")
        self.command(beta, f"{vp.SAVE} 1：乙不得改写")
        self.assert_hidden(beta, "乙不得改写", "替换后的虚构下一项")
        self.command(beta, f"{vp.FORGET} 1")
        self.assertIn("替换后的虚构下一项", self.query(alpha))
        self.assertFalse(record("user_verified"))
        self.assertTrue(retired())
        with gate() as admitted:
            self.assertFalse(admitted)
        self.assertIn("已忘掉", self.command(alpha, f"{vp.FORGET} 1"))
        self.assertFalse(record("reviewing", live=True))
        with gate() as admitted:
            self.assertFalse(admitted)
        self.assert_hidden(self.host("alpha"), "替换后的虚构下一项")
        self.assert_hidden(self.host("beta"), "替换后的虚构下一项")
        self.assert_hidden(self.host(None), "替换后的虚构下一项")
        with self.assertRaises(ValueError):
            vp.begin_linked(self.app, self.task)  # forgetting a receipt never grants a fresh run

    def test_old_edited_orphan_is_neither_shared_nor_adopted_even_after_restart(self):
        self.legacy_receipt(orphan=True)
        before = self.receipt_rows()
        for project in ("alpha", "beta", None):
            with self.subTest(project=project):
                h = self.host(project)
                self.assert_hidden(h)
                self.command(h, f"{vp.SAVE} 1：不应写入")
                self.assert_hidden(h)
                self.command(h, f"{vp.FORGET} 1")
                self.assertFalse(vp.request_stop(h.assistant, 1, project=project))
                self.assertEqual(before, self.receipt_rows())
        reopened = Assistant(self.path)
        with self.assertRaises(ValueError):
            vp.begin_linked(reopened, delegation.latest(reopened, "alpha"))
        self.assertEqual(before, self.receipt_rows())
        # New work must not quietly overwrite an unverifiable old note either.
        fresh = delegation.start(reopened, "beta", "另一个虚构委托")
        with self.assertRaises(ValueError):
            vp.begin_linked(reopened, fresh)
        with self.assertRaises(ValueError):
            vp.begin(self.root, dsh=True)
        self.assertEqual(before, self.receipt_rows())  # no migration-by-deletion or inferred owner
        with closing(sqlite3.connect(self.path)) as db:
            self.assertTrue(vp.claimed_in(db, self.task))
            self.assertFalse(vp.claimed_in(db, fresh))

    def test_provable_legacy_link_stays_owned_on_first_edit_without_query_writes(self):
        self.legacy_receipt(orphan=False)
        before = self.receipt_rows()
        owner, other = self.host("alpha"), self.host("beta")
        self.assertIn(self.task.task_id[:8], self.query(owner))
        self.assert_hidden(other)
        self.assertEqual(before, self.receipt_rows())
        self.assertIn("已保存", self.command(owner, f"{vp.SAVE} 1：{self.note}"))
        self.assert_hidden(other)
        detail = self.query(self.host("alpha"))
        self.assertIn(self.note, detail)
        self.assertIn(self.task.task_id[:8], detail)

    def test_legacy_profile_only_standalone_is_not_adopted_by_a_named_project(self):
        # Old unlinked format predates visual_delegation and its project claim.
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("CREATE TABLE visual_checkpoint(slot INTEGER PRIMARY KEY CHECK(slot=1), "
                       "serial INTEGER NOT NULL, nonce TEXT NOT NULL, outcome TEXT NOT NULL, next_item TEXT)")
            db.execute("INSERT INTO visual_checkpoint VALUES(1,1,?,'stopped',?)", ("c"*32, self.note))
        self.assertIn(self.note, self.query(self.host(None)))
        for project in ("alpha", "beta"):
            self.assert_hidden(self.host(project))

    def test_new_standalone_receipt_after_a_linked_run_belongs_only_to_default(self):
        _, old_revoked, _ = vp.begin_linked(self.app, self.task)
        _, revoked = vp.begin(self.root, dsh=True)
        self.assertTrue(old_revoked())
        for project in ("alpha", "beta"):
            self.assert_hidden(self.host(project))
            self.assertFalse(vp.request_stop(self.app, 2, project=project))
            self.assertFalse(revoked())
        self.assertIn("第 2 次", self.query(self.host(None)))
        self.assertTrue(vp.request_stop(self.app, 2, project=None))
        self.assertTrue(revoked())
        with self.assertRaises(ValueError):
            vp.begin_linked(self.app, self.task)  # true standalone run did not erase the old claim

    def test_unspecified_scope_is_not_a_wildcard_and_history_stays_with_its_original_task(self):
        record, retired, gate = vp.begin_linked(self.app, self.task)
        self.assertNotIn(self.task.task_id[:8], vp.read(self.app, self.path))
        self.assertEqual(vp.witness(self.app, self.path), vp.witness(self.app, self.path, project=None))
        self.assertFalse(vp.request_stop(self.app, 1))
        self.assertFalse(retired())
        self.assertTrue(record("needs_user"))
        later = delegation.start(self.app, "alpha", "同项目新的虚构任务")
        detail = self.query(self.host("alpha"))
        self.assertIn(self.task.task_id[:8], detail)  # explicitly queried historical receipt
        self.assertNotIn(later.task_id[:8], detail)
        self.assertTrue(retired())
        with gate() as admitted:
            self.assertFalse(admitted)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertFalse(vp.claimed_in(db, later))

    def test_busy_numbered_stop_keeps_its_scope_and_cannot_stop_successor(self):
        record, revoked, gate = vp.begin_linked(self.app, self.task)
        with gate() as admitted:
            self.assertTrue(admitted)
            for project in ("beta", None):
                self.assertFalse(vp.request_stop(self.app, 1, project=project))
                self.assertFalse(revoked())
            self.assertTrue(vp.request_stop(self.app, 1, project="alpha"))
            self.assertTrue(revoked())
        self.assertFalse(record("user_verified"))
        next_task = delegation.revise(self.app, self.task, "虚构的修改目标")
        _, next_revoked, _ = vp.begin_linked(self.app, next_task)
        self.assertFalse(vp.request_stop(self.app, 1, project="alpha"))
        self.assertFalse(next_revoked())

    def test_replaced_profile_preserves_claim_but_old_callbacks_and_views_are_retired(self):
        record, revoked, gate = vp.begin_linked(self.app, self.task)
        self.assertTrue(record("needs_user"))
        old = self.host("alpha")
        self.assertIn(self.task.task_id[:8], self.query(old))
        restored = self.path.with_suffix(".copy")
        shutil.copy2(self.path, restored)
        restored.replace(self.path)  # private synthetic profile; identical bytes, different file instance
        self.command(old, f"{vp.SAVE} 1：旧档案不能写入")
        self.assertFalse(record("user_verified"))
        self.assertTrue(revoked())
        with gate() as admitted:
            self.assertFalse(admitted)
        reopened = self.host("alpha")
        detail = self.query(reopened)
        self.assertIn(self.task.task_id[:8], detail)
        self.assertNotIn("旧档案不能写入", detail)
        with self.assertRaises(ValueError):
            vp.begin_linked(reopened.assistant, delegation.latest(reopened.assistant, "alpha"))
        self.assert_hidden(self.host("beta"))


if __name__ == "__main__":
    unittest.main()
