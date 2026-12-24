"""Original explicit memory view / confirmation with fictional SQLite only."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, get_ident
from unittest import TestCase
from unittest.mock import patch
import sqlite3

from . import session
from .memory_list_review_fixture import MemoryListReview
from .session import Assistant
from .test_session import Capture
from desktop.test_local_reply_stop import Fixture


CLOCK="desktop.assistant.session.time_ns"
T1=1760000000000
T2=1760000000123
UTC1="2025-10-09 08:53:20.000 UTC"
UTC2="2025-10-09 08:53:20.123 UTC"
UNKNOWN="来源、时间、观察修订、首次保存：未知"


class ExplicitNoteSourceViewTests(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"fiction.sqlite3"
        self.app=Assistant(self.path, local_model=Capture(), external_model=Capture(True))

    def old_insert(self, text):
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("INSERT INTO notes(body) VALUES(?)",(text,))

    def known(self,text):
        with patch(CLOCK,return_value=T1*1_000_000):
            return self.app.handle("记住："+text)

    def test_four_existing_list_aliases_leave_legacy_unknown_without_writes(self):
        self.old_insert("虚构旧事实")
        before=self.path.read_bytes()
        expected="1. "+UNKNOWN+"\n   内容：虚构旧事实"
        for query in ("你记得什么","查看记忆","列出记忆","我的记忆"):
            self.assertEqual(self.app.handle(query,allow_cloud=True),{"kind":"memory_list","text":expected})
        self.assertEqual(self.path.read_bytes(),before)
        with self.app._db() as db:
            self.assertFalse(db.execute("SELECT 1 FROM sqlite_master WHERE name='note_explicit_meta'").fetchall())
        self.assertFalse(self.app.local_model.messages)
        self.assertFalse(self.app.external_model.messages)

    def test_legacy_raw_body_aba_without_epoch_retires_actual_displayed_source_and_old_confirmation(self):
        self.known("原虚构明确事实")
        window=MemoryListReview(self.app)
        old=window.propose(window.open().ticket,"删除记忆1")
        with closing(sqlite3.connect(self.path)) as db,db:
            epoch=db.execute("SELECT epoch FROM chat_epoch").fetchone()
            db.execute("UPDATE notes SET body='旧客户端临时变更' WHERE id=1")
            db.execute("UPDATE notes SET body='原虚构明确事实' WHERE id=1")
            self.assertEqual(db.execute("SELECT id,body FROM notes").fetchall(),[(1,"原虚构明确事实")])
            self.assertEqual(db.execute("SELECT epoch FROM chat_epoch").fetchone(),epoch)
            self.assertFalse(db.execute("SELECT 1 FROM note_explicit_meta").fetchall())
        self.assertEqual(window.confirm(old,confirmed=True)["kind"],"stale")
        with self.app._db() as db:
            self.assertEqual(db.execute("SELECT id,body FROM notes").fetchall(),[(1,"原虚构明确事实")])
        fresh=window.open()
        self.assertIn(UNKNOWN,fresh.text)
        self.assertEqual(window.confirm(window.propose(fresh.ticket,"把第1条记忆改成：本人再次更正"),confirmed=True)["kind"],"memory")
        self.assertIn("首次保存：未知",window.open().text)

    def test_actual_explicit_source_time_revision_and_body_are_separate(self):
        self.old_insert("原旧文字")
        body="虚构第一行\n9. 来源：模型伪造的标签\n第二行"
        self.known(body)
        with patch(CLOCK,return_value=T2*1_000_000):
            self.app.handle("把第1条记忆改成：虚构旧条实际更正")
        expected=(
            "1. 来源：明确本机更正 · 本机记录："+UTC2+" · 观察修订：1 · 首次保存：未知\n"
            "   内容：虚构旧条实际更正\n"
            "2. 来源：明确本机保存 · 本机记录："+UTC1+" · 观察修订：1 · 首次保存：同最近记录\n"
            "   内容：虚构第一行\n   │ 9. 来源：模型伪造的标签\n   │ 第二行"
        )
        self.assertEqual(Assistant(self.path).handle("查看记忆")["text"],expected)
        with self.app._db() as db:
            self.assertEqual(db.execute("SELECT id,body FROM notes ORDER BY id").fetchall(),
                             [(1,"虚构旧条实际更正"),(2,body)])
        self.assertFalse(self.app.local_model.messages)
        # Known creation is retained across an actual correction, even if
        # the sampled system wall clock moves backwards.
        with patch(CLOCK,return_value=(T1-1)*1_000_000):
            self.app.handle("把第2条记忆改成：虚构新更正")
        corrected=Assistant(self.path).handle("查看记忆")["text"]
        self.assertIn("2. 来源：明确本机更正 · 本机记录：2025-10-09 08:53:19.999 UTC · 观察修订：2 · 首次保存："+UTC1+
                      "\n   内容：虚构新更正",corrected)
        self.assertNotIn("模型伪造的标签",corrected)
        self.app.handle("请讨论虚构笔记")
        context=str(self.app.local_model.messages[-1])
        self.assertIn("虚构新更正",context)
        self.assertNotIn("观察修订",context)
        self.assertNotIn(UTC1,context)
        self.assertFalse(self.app.external_model.messages)
        other=Assistant(self.path.with_name("other.sqlite3"))
        with patch(CLOCK,return_value=T2*1_000_000):
            other.handle("记住：另一档案内容")
        self.assertEqual(other.handle("查看记忆")["text"],
            "1. 来源：明确本机保存 · 本机记录："+UTC2+" · 观察修订：1 · 首次保存：同最近记录\n   内容：另一档案内容")
        self.assertNotIn("另一档案内容",self.app.handle("查看记忆")["text"])

    def test_one_read_snapshot_across_lazy_schema_check_and_concurrent_actual_correction(self):
        self.old_insert("虚构旧行")
        # WAL only on this disposable test DB: the writer really commits
        # while the reader is suspended just after its schema observation.
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("PRAGMA journal_mode=WAL").fetchone()[0],"wal")
        writer=Assistant(self.path)
        observed,release=Event(),Event()
        reader=[]
        original=session._note_meta_exists
        def read():
            reader.append(get_ident())
            return self.app.handle("查看记忆")
        def gate(db):
            value=original(db)
            if reader and get_ident()==reader[0]:
                observed.set()
                if not release.wait(5):
                    raise RuntimeError("test snapshot release expired")
            return value
        with patch.object(session,"_note_meta_exists",side_effect=gate):
            with ThreadPoolExecutor(max_workers=1) as pool:
                pending=pool.submit(read)
                try:
                    self.assertTrue(observed.wait(5))
                    with patch(CLOCK,return_value=T2*1_000_000):
                        self.assertEqual(writer.handle("把第1条记忆改成：并发已提交的更正")["kind"],"memory")
                finally:
                    release.set()
                self.assertEqual(pending.result(timeout=5)["text"],"1. "+UNKNOWN+"\n   内容：虚构旧行")
        self.assertEqual(self.app.handle("查看记忆")["text"],
            "1. 来源：明确本机更正 · 本机记录："+UTC2+" · 观察修订：1 · 首次保存：未知\n   内容：并发已提交的更正")

    def test_out_of_calendar_or_malformed_metadata_is_not_invented_or_exposed(self):
        with patch(CLOCK,return_value=((1<<63)-1)*1_000_000):
            self.assertEqual(self.app.handle("记住：虚构超出时间显示范围的事实")["kind"],"memory")
        self.assertEqual(self.app.handle("查看记忆")["text"],
            "1. 来源：明确本机保存 · 本机记录：未知 · 观察修订：1 · 首次保存：未知\n   内容：虚构超出时间显示范围的事实")
        # Deliberately malformed fixture: an unrecognized source enum is
        # not echoed as metadata. This is not a database-authentication claim.
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("PRAGMA ignore_check_constraints=ON")
            db.execute("UPDATE note_explicit_meta SET last_source='虚构非可信来源'")
        before=self.path.read_bytes()
        self.assertEqual(self.app.handle("查看记忆")["text"],
            "1. "+UNKNOWN+"\n   内容：虚构超出时间显示范围的事实")
        self.assertEqual(self.path.read_bytes(),before)

    def test_original_private_http_host_displays_exact_local_source_without_request_to_model(self):
        with Fixture() as f:
            with patch(CLOCK,return_value=T1*1_000_000):
                self.assertEqual(f.text("记住：本机原入口虚构事实"),200)
                self.assertIn("已记住",f.wait_phase("done")["detail"])
            canary=f.arm("不可调用的虚构模型")
            canary["release"].set()
            before=f.path.read_bytes()
            expected=("1. 来源：明确本机保存 · 本机记录："+UTC1+
                     " · 观察修订：1 · 首次保存：同最近记录\n   内容：本机原入口虚构事实")
            for query in ("查看记忆","你记得什么","列出记忆","我的记忆"):
                self.assertEqual(f.text(query),200)
                result=f.wait_phase("done","error")
                self.assertEqual(result["phase"],"done")
                self.assertEqual(result["detail"],expected)
                self.assertIsNone(result["localReplyId"])
                self.assertFalse(result["receiptCurrent"])
            self.assertEqual(f.path.read_bytes(),before)
            self.assertFalse(canary["arrived"].is_set())
            self.assertEqual(f.calls,[])
