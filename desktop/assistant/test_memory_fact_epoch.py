"""Actual private SQLite fixtures for explicit facts vs in-flight local replies.

No network/model service, device, real profile or automatic note extraction.
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import sqlite3
import unittest
from unittest.mock import patch

from .session import Assistant
from .test_session import Capture


class MemoryFactEpochTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/"synthetic.sqlite3"
        self.provider = Capture()
        self.cloud = Capture(True)
        self.app = Assistant(self.path, local_model=self.provider, external_model=self.cloud)
        self.writer = Assistant(self.path)

    def state(self, app=None):
        with (app or self.app)._db() as db:
            return (db.execute("SELECT id,body FROM notes ORDER BY id").fetchall(),
                    db.execute("SELECT role,body FROM recent ORDER BY id").fetchall(),
                    db.execute("SELECT epoch FROM chat_epoch WHERE k=1").fetchone()[0])

    def held_reply_while(self, action):
        started, release = Event(), Event()
        self.provider.messages.clear()
        def delayed(messages, **kwargs):
            self.provider.messages.append(messages)
            started.set()
            if not release.wait(5):
                raise RuntimeError("synthetic reply release expired")
            return "不确定的旧推断：项目代号是旧星球。"
        self.provider.complete = delayed
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(self.app.handle, "项目代号是什么？")
            try:
                self.assertTrue(started.wait(5))
                action()
            finally:
                release.set()
            return future.result(timeout=10)

    def test_new_explicit_fact_retires_pending_old_reply_without_purging_committed_chat(self):
        self.assertEqual(self.app.handle("已有正常对话")["kind"], "chat")
        before = self.state()
        fact = "项目代号是新月港"
        def insert():
            with patch("desktop.assistant.session.time_ns",return_value=1760000000000000000):
                self.assertEqual(self.writer.handle("记住："+fact)["kind"], "memory")
        reply = self.held_reply_while(insert)
        self.assertNotIn(fact, str(self.provider.messages[0]))
        # A model answer from before the user saved a newer fact must not
        # be displayed or become new recent dialogue.
        self.assertEqual(reply["kind"], "stale")
        self.assertEqual(self.state(), ([(1,fact)],before[1],before[2]+1))
        self.assertEqual(self.cloud.messages,[])
        reopened = Assistant(self.path,local_model=Capture())
        self.assertEqual(reopened.handle("查看记忆")["text"],
            "1. 来源：明确本机保存 · 本机记录：2025-10-09 08:53:20.000 UTC · 观察修订：1 · 首次保存：同最近记录\n   内容："+fact)
        self.assertEqual(reopened.handle("现在重新查询项目代号")["kind"],"chat")
        context=str(reopened.local_model.messages[-1])
        self.assertIn(fact,context)
        self.assertNotIn("不确定的旧推断",context)

    def test_duplicate_and_invalid_saved_fact_do_not_retire_pending_reply(self):
        self.app.handle("记住：现有事实")
        before = self.state()
        def no_change():
            self.assertEqual(self.writer.handle("记住：现有事实")["kind"],"memory")
            self.assertEqual(self.writer.handle("记住：")["kind"],"clarify")
            self.assertEqual(self.state(),before)
        reply=self.held_reply_while(no_change)
        self.assertEqual(reply["kind"],"chat")
        notes,recent,epoch=self.state()
        self.assertEqual(notes,before[0])
        self.assertEqual(epoch,before[2]+1)  # the accepted ordinary local reply
        self.assertEqual(recent[-1],("assistant",reply["text"]))
        self.assertEqual(self.cloud.messages,[])

    def test_new_fact_in_another_profile_does_not_change_or_leak_to_this_profile(self):
        other=Assistant(self.path.with_name("other.sqlite3"))
        before=self.state()
        other_before=self.state(other)
        text="隔离档案的明确事实"
        reply=self.held_reply_while(
            lambda: self.assertEqual(other.handle("记住："+text)["kind"],"memory"))
        self.assertEqual(reply["kind"],"chat")
        self.assertEqual(self.state()[0],before[0])
        self.assertEqual(self.state()[2],before[2]+1)
        self.assertEqual(self.state(other), ([(1,text)],other_before[1],other_before[2]+1))
        self.assertNotIn(text,str(self.provider.messages))
        self.assertEqual(self.cloud.messages,[])

    def test_fact_and_epoch_advance_are_atomic_on_sqlite_failure(self):
        before=self.state()
        # Explicit synthetic failure of the existing epoch-write slot:
        # both a normal SQL failure and a silent zero-row update must roll
        # back the note, never leave a newly changed fact on the old epoch.
        for clause in ("RAISE(ABORT,'synthetic epoch update refused')", "RAISE(IGNORE)"):
            with self.subTest(clause=clause):
                with self.app._db() as db:
                    db.executescript("CREATE TRIGGER reject_epoch_fixture BEFORE UPDATE ON chat_epoch "
                                     f"BEGIN SELECT {clause}; END;")
                try:
                    with self.assertRaises(sqlite3.IntegrityError):
                        self.writer.handle("记住：不能部分提交的虚构事实")
                    self.assertEqual(self.state(),before)
                finally:
                    with self.app._db() as db:
                        db.execute("DROP TRIGGER reject_epoch_fixture")

    def test_new_explicit_note_advances_epoch_once_and_noop_keeps_recent(self):
        self.app.handle("已提交对话")
        before=self.state()
        first=self.writer.handle("记住：虚构确定事实")
        self.assertEqual(first["kind"],"memory")
        after=self.state()
        self.assertEqual(after,([(1,"虚构确定事实")],before[1],before[2]+1))
        for command in ("记住：虚构确定事实","把第1条记忆改成：虚构确定事实",
                        "记住：","删除记忆9"):
            self.writer.handle(command)
            self.assertEqual(self.state(),after)
