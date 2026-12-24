"""Actual private SQLite legacy and failure fixtures, not real user data."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from time import time_ns
from unittest import TestCase
from unittest.mock import patch
import os
import sqlite3

from .session import Assistant
from .test_session import Capture


TABLE="note_explicit_meta"
SAVE="explicit_local_save"
CORRECT="explicit_local_correction"
CLOCK="desktop.assistant.session.time_ns"


class ExplicitNoteMetadataTests(TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path=Path(temp.name)/"fiction.sqlite3"

    def meta(self,db):
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(TABLE,)).fetchone():
            return None
        return db.execute("SELECT note_id,created_at_ms,last_at_ms,last_source,recorded_revision "
                          "FROM note_explicit_meta ORDER BY note_id").fetchall()

    def state(self,app):
        with app._db() as db:
            return (db.execute("SELECT id,body FROM notes ORDER BY id").fetchall(),
                    db.execute("SELECT role,body FROM recent ORDER BY id").fetchall(),
                    db.execute("SELECT epoch FROM chat_epoch").fetchone()[0],
                    self.meta(db))

    def legacy(self):
        # Exact existing two-column notes schema; no invented timestamps.
        fd=os.open(self.path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
        os.close(fd)
        with closing(sqlite3.connect(self.path)) as db,db:
            db.executescript("""CREATE TABLE notes(id INTEGER PRIMARY KEY AUTOINCREMENT, body TEXT UNIQUE NOT NULL);
                INSERT INTO notes(body) VALUES('虚构旧事实');
                CREATE TABLE chat_epoch(k INTEGER PRIMARY KEY CHECK(k=1),epoch INTEGER NOT NULL);
                INSERT INTO chat_epoch VALUES(1,7);
                CREATE TABLE recent(id INTEGER PRIMARY KEY AUTOINCREMENT,role TEXT NOT NULL,body TEXT NOT NULL);
                INSERT INTO recent(role,body) VALUES('user','虚构旧对话');""")
        return Assistant(self.path)

    def test_old_database_read_noop_and_unknown_note_not_backfilled(self):
        app=self.legacy()
        before=self.state(app)
        self.assertEqual(before, ([(1,"虚构旧事实")],[("user","虚构旧对话")],7,None))
        self.assertEqual(app.handle("查看记忆")["text"],"1. 来源、时间、观察修订、首次保存：未知\n   内容：虚构旧事实")
        for cmd in ("记住：虚构旧事实","记住：","把第1条记忆改成：虚构旧事实","删除记忆9"):
            app.handle(cmd)
        self.assertEqual(self.state(app),before)
        with patch(CLOCK,return_value=1760000000000000000):
            self.assertEqual(app.handle("记住：虚构新事实")["kind"],"memory")
        self.assertEqual(self.state(app), ([(1,"虚构旧事实"),(2,"虚构新事实")],before[1],8,
                                          [(2,1760000000000,1760000000000,SAVE,1)]))
        reopened=Assistant(self.path)
        self.assertEqual(self.state(reopened),self.state(app))
        with reopened._db() as db:
            self.assertEqual([row[1] for row in db.execute("PRAGMA table_info(notes)")],["id","body"])

    def test_legacy_correction_preserves_unknown_creation_and_counts_observed_changes(self):
        app=self.legacy()
        with patch(CLOCK,return_value=1760000000123000000):
            self.assertEqual(app.handle("把第1条记忆改成：虚构更正")["kind"],"memory")
        self.assertEqual(self.state(app), ([(1,"虚构更正")],[],8,[(1,None,1760000000123,CORRECT,1)]))
        with patch(CLOCK,return_value=1760000000456000000):
            app.handle("把第1条记忆改成：第二次更正")
        self.assertEqual(self.state(app)[3],[(1,None,1760000000456,CORRECT,2)])
        self.assertEqual(Assistant(self.path).handle("查看记忆")["text"],
            "1. 来源：明确本机更正 · 本机记录：2025-10-09 08:53:20.456 UTC · 观察修订：2 · 首次保存：未知\n   内容：第二次更正")

    def test_local_time_not_caller_reminder_clock_and_backward_sample_not_faked(self):
        app=Assistant(self.path)
        lo=time_ns()//1_000_000
        self.assertEqual(app.handle("记住：新明确事实",now=datetime(2000,1,1,tzinfo=timezone.utc))["kind"],"memory")
        hi=time_ns()//1_000_000
        [(rid,created,last,source,revision)]=self.state(app)[3]
        self.assertEqual((rid,created,source,revision),(1,last,SAVE,1))
        self.assertTrue(lo<=created<=hi)
        with patch(CLOCK,return_value=(created-1)*1_000_000):
            self.assertEqual(app.handle("把第1条记忆改成：明确更正")["kind"],"memory")
        self.assertEqual(self.state(app)[3],[(1,created,created-1,CORRECT,2)])
        before=self.state(app)
        for cmd in ("记住：明确更正","把第1条记忆改成：明确更正","记住：","把第1条记忆改成："):
            app.handle(cmd)
        self.assertEqual(self.state(app),before)

    def test_old_two_column_writes_and_replace_invalidate_only_obsolete_metadata(self):
        app=Assistant(self.path)
        for i in range(1,7):
            app.handle(f"记住：虚构事实{i}")
        with app._db() as db:
            db.execute("UPDATE notes SET body=? WHERE id=1",("旧客户端更正",))
            db.execute("DELETE FROM notes WHERE id=2")
            db.execute("INSERT OR REPLACE INTO notes(id,body) VALUES(3,?)",("虚构事实3",))
            # REPLACE may implicitly delete a *different* UNIQUE-conflicting
            # id without firing its DELETE trigger. Check both INSERT/UPDATE.
            db.execute("INSERT OR REPLACE INTO notes(body) VALUES(?)",("虚构事实4",))
            db.execute("UPDATE OR REPLACE notes SET body=? WHERE id=5",("虚构事实6",))
            self.assertEqual(self.meta(db),[])
        self.assertEqual(self.state(app)[0], [(1,"旧客户端更正"),(3,"虚构事实3"),(5,"虚构事实6"),(7,"虚构事实4")])
        with patch(CLOCK,return_value=1760000000000000000):
            app.handle("把第1条记忆改成：新客户端明确更正")
        self.assertEqual(self.state(app)[3],[(1,None,1760000000000,CORRECT,1)])
        self.assertEqual(app.handle("删除记忆1")["kind"],"forgotten")
        self.assertEqual(self.state(app)[3],[])

    def test_legacy_rowid_alias_changes_cannot_reuse_another_notes_provenance(self):
        # INTEGER PRIMARY KEY is also rowid; UPDATE OF id alone is not
        # sufficient for SQL written by older clients through those aliases.
        for alias in ("rowid","_rowid_","oid"):
            with self.subTest(alias=alias):
                app=Assistant(self.path.with_name(alias+".sqlite3"))
                app.handle("记住：虚构原编号1")
                app.handle("记住：虚构原编号2")
                with app._db() as db:
                    db.execute(f"UPDATE notes SET {alias}=101 WHERE id=1")
                    db.execute(f"UPDATE notes SET {alias}=1 WHERE id=2")
                    self.assertEqual(self.meta(db),[])
                self.assertEqual(self.state(app)[0],[(1,"虚构原编号2"),(101,"虚构原编号1")])
                with patch(CLOCK,return_value=1760000000000000000):
                    self.assertEqual(app.handle("把第1条记忆改成：虚构新更正")["kind"],"memory")
                self.assertEqual(self.state(app)[3],[(1,None,1760000000000,CORRECT,1)])

    def test_failed_metadata_or_epoch_writes_rollback_both_note_and_metadata(self):
        app=Assistant(self.path)
        app.handle("记住：原本明确事实")
        before=self.state(app)
        for table,operation,commands in (
            (TABLE,"INSERT",("记住：要回滚的新事实","把第1条记忆改成：要回滚的更正")),
            ("chat_epoch","UPDATE",("记住：要回滚的新事实","把第1条记忆改成：要回滚的更正","删除记忆1")),
            (TABLE,"DELETE",("删除记忆1",)),
        ):
            for failure in ("RAISE(ABORT,'synthetic failure')","RAISE(IGNORE)"):
                with self.subTest(table=table,operation=operation,failure=failure):
                    with app._db() as db:
                        db.execute(f"CREATE TRIGGER synthetic_fail BEFORE {operation} ON {table} BEGIN SELECT {failure}; END")
                    try:
                        for cmd in commands:
                            with self.assertRaises(sqlite3.IntegrityError):
                                app.handle(cmd)
                            self.assertEqual(self.state(app),before)
                    finally:
                        with app._db() as db:
                            db.execute("DROP TRIGGER synthetic_fail")

    def test_first_lazy_schema_rollback_for_epoch_or_unknown_clock(self):
        app=self.legacy()
        before=self.state(app)
        with patch(CLOCK,return_value=None):
            for cmd in ("记住：未提交的新事实","把第1条记忆改成：未提交更正"):
                with self.assertRaises(ValueError):
                    app.handle(cmd)
                self.assertEqual(self.state(app),before)
        with app._db() as db:
            db.execute("CREATE TRIGGER synthetic_fail BEFORE UPDATE ON chat_epoch "
                       "BEGIN SELECT RAISE(ABORT,'synthetic failure'); END")
        for cmd in ("记住：未提交的新事实","把第1条记忆改成：未提交更正"):
            with self.assertRaises(sqlite3.IntegrityError):
                app.handle(cmd)
            self.assertEqual(self.state(app),before)
        with app._db() as db:
            self.assertFalse(db.execute("SELECT name FROM sqlite_master WHERE name LIKE 'note_explicit_meta%'").fetchall())

    def test_distinct_profile_and_plain_dialogue_never_create_provenance(self):
        app=Assistant(self.path,local_model=Capture())
        other=Assistant(self.path.with_name("other.sqlite3"))
        self.assertIsNone(self.state(app)[3])
        self.assertEqual(other.handle("记住：另一独立档案事实")["kind"],"memory")
        self.assertEqual(len(self.state(other)[3]),1)
        app.local_model.complete=lambda *args,**kwargs: "记住：模型推断，不是用户保存"
        self.assertEqual(app.handle("聊聊虚构事物")["kind"],"chat")
        self.assertEqual(app.handle("查看记忆")["text"],"没有你让我记住的事。")
        self.assertIsNone(self.state(app)[3])

    def test_two_assistants_serialize_real_recorded_revisions(self):
        app=Assistant(self.path)
        other=Assistant(self.path)
        with patch(CLOCK,return_value=1760000000000000000):
            app.handle("记住：并发虚构原文")
        barrier=Barrier(2,timeout=5)
        def edit(owner,body):
            barrier.wait()
            return owner.handle("把第1条记忆改成："+body)["kind"]
        with ThreadPoolExecutor(max_workers=2) as pool:
            a=pool.submit(edit,app,"虚构甲")
            b=pool.submit(edit,other,"虚构乙")
            self.assertEqual([a.result(timeout=10),b.result(timeout=10)],["memory","memory"])
        notes,recent,epoch,meta=self.state(app)
        self.assertIn(notes[0][1],("虚构甲","虚构乙"))
        self.assertEqual((len(notes),recent,epoch),(1,[],3))
        self.assertEqual((meta[0][0],meta[0][1],meta[0][3],meta[0][4]),(1,1760000000000,CORRECT,3))
