"""Actual original private SQLite task and Host-life keyed migration.

Fictional tasks only: no DSH, real provider, microphone, screen or input.
"""
from contextlib import closing
from pathlib import Path
import sqlite3,tempfile,unittest

from .session import Assistant
from . import delegation as d,host_life,dsh_project
from .task_table import ensure_keyed

OLD_DELEGATION="""CREATE TABLE dsh_delegation(
 slot INTEGER PRIMARY KEY CHECK(slot=1),task_id TEXT NOT NULL,revision INTEGER NOT NULL,
 project TEXT,goal TEXT NOT NULL,source TEXT NOT NULL,original_goal TEXT NOT NULL,
 original_source TEXT NOT NULL,project_stamp TEXT,active INTEGER NOT NULL CHECK(active IN (0,1,2)))"""
OLD_LIFE="""CREATE TABLE dsh_host_life(slot INTEGER PRIMARY KEY CHECK(slot=1),task_id TEXT NOT NULL,
 nonce TEXT NOT NULL,profile_id TEXT NOT NULL,lock_id TEXT NOT NULL,pulse_id TEXT NOT NULL)"""

class MigrationSqlite(unittest.TestCase):
    def test_transactional_copy_and_rollback_original_bytes_values(self):
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute(OLD_DELEGATION)
            old=(1,"a"*32,7,"demo","existing goal","voice","original","text","old stamp",2)
            db.execute("INSERT INTO dsh_delegation VALUES(?,?,?,?,?,?,?,?,?,?)",old)
            db.execute("CREATE TABLE unrelated_history(body TEXT)")
            db.execute("INSERT INTO unrelated_history VALUES('untouched')")
            db.commit()
            before=db.execute("SELECT sql FROM sqlite_master WHERE name='dsh_delegation'").fetchone()
            db.execute("BEGIN IMMEDIATE")
            ensure_keyed(db,"dsh_delegation",d._DELEGATION_COLUMNS,d._DELEGATION_SCHEMA)
            self.assertEqual(db.execute("SELECT * FROM dsh_delegation").fetchone(),old)
            self.assertEqual([r[1] for r in db.execute("PRAGMA table_info(dsh_delegation)") if r[5]],["task_id"])
            db.rollback()
            self.assertEqual(db.execute("SELECT sql FROM sqlite_master WHERE name='dsh_delegation'").fetchone(),before)
            self.assertEqual(db.execute("SELECT * FROM dsh_delegation").fetchone(),old)
            db.execute("BEGIN IMMEDIATE")
            ensure_keyed(db,"dsh_delegation",d._DELEGATION_COLUMNS,d._DELEGATION_SCHEMA)
            db.commit()
            self.assertEqual(db.execute("SELECT * FROM dsh_delegation").fetchone(),old)
            self.assertEqual(db.execute("SELECT * FROM unrelated_history").fetchall(),[("untouched",)])
            self.assertIsNone(db.execute("SELECT 1 FROM sqlite_master WHERE name='dsh_delegation__slot_migration_old'").fetchone())

class KeyedOriginalDelegation(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.app=Assistant(self.root/"profile.sqlite3")
        self.peer=Assistant(self.app.path)
        self.addCleanup(self.close_all)
    def close_all(self):
        for app in (self.app,self.peer):
            x=getattr(app,"_dsh_live_creator",None)
            if x is not None:x.close()
            for x in getattr(app,"_dsh_live_creators",{}).values():x.close()
    def legacy_profile(self):
        # Re-create an actual old-schema profile from the previous source
        # with original real owner lock/pulse files (no process/device).
        tid="a"*32;owner=host_life.Owner(self.app.path,tid,None)
        with closing(sqlite3.connect(self.app.path)) as db,db:
            db.execute(OLD_DELEGATION);db.execute(OLD_LIFE)
            db.execute("INSERT INTO dsh_delegation VALUES(1,?,?,?,?,?,?,?,?,1)",
                       (tid,1,None,"old original","text","old original","text",None))
            db.execute("INSERT INTO dsh_host_life VALUES(1,?,?,?,?,?)",
                       (tid,owner.nonce,owner.profile_id,owner.files[0][1],owner.files[1][1]))
        owner.start(self.app);self.app._dsh_live_creator=owner
        old=d.latest(self.app,None);self.assertIsNotNone(old)
        return old
    def native(self,tid,goal,hook=lambda *_:True):
        return d.start(self.app,None,goal,expected_predecessor=None,_reserved_task_id=tid,
                       _reserve_in=hook,_native=True)
    def advance(self,task,text,relation):
        return d.revise(self.app,task,text,_execution_revision=task.revision+1,
                        _relation=relation,_reserve_in=lambda *_:True)

    def test_real_legacy_owner_survives_migration_and_two_native_tasks(self):
        legacy=self.legacy_profile()
        a=self.native("b"*32,"first independent")
        b=self.native("c"*32,"second independent")
        self.assertTrue(a.native and b.native);self.assertFalse(legacy.native)
        self.assertEqual(d.latest(self.app,None),legacy)
        self.assertEqual(set(d.native_owned_tasks(self.app,None)),{a,b})
        self.assertEqual(d.native_owned_tasks(self.peer,None),()) # no restart adoption
        for t in (legacy,a,b):
            self.assertTrue(d.current(self.peer,t))
            self.assertTrue(d.responsive(self.app,t))
        with closing(sqlite3.connect(self.app.path)) as db:
            self.assertEqual(db.execute("SELECT slot,task_id FROM dsh_delegation ORDER BY task_id").fetchall(),
                            [(1,legacy.task_id),(None,a.task_id),(None,b.task_id)])
            self.assertEqual(db.execute("SELECT slot,task_id FROM dsh_host_life ORDER BY task_id").fetchall(),
                            [(1,legacy.task_id),(None,a.task_id),(None,b.task_id)])

    def test_exact_native_continue_revise_stop_and_legacy_replace_independent(self):
        old=self.legacy_profile();a=self.native("b"*32,"goal A");b=self.native("c"*32,"goal B")
        a2=self.advance(a,"continue A","continue")
        self.assertEqual((a2.task_id,a2.revision,a2.goal),(a.task_id,2,a.goal))
        self.assertFalse(d.current(self.app,a));self.assertTrue(d.current(self.app,b))
        with self.assertRaises(ValueError):self.advance(a,"stale old","revise")
        a3=self.advance(a2,"revised A","revise")
        self.assertEqual((a3.task_id,a3.revision,a3.goal,a3.original_goal),
                         (a.task_id,3,"revised A","goal A"))
        # A distinct Assistant cannot adopt/revise/revoke a native owner.
        with self.assertRaises(ValueError):
            d.revise(self.peer,b,"forged renewal",_execution_revision=2,_relation="revise",_reserve_in=lambda *_:True)
        self.assertFalse(d.revoke(self.peer,b));self.assertTrue(d.current(self.app,b))
        self.assertTrue(d.revoke(self.app,a3));self.assertFalse(d.current(self.app,a3))
        new=d.start(self.app,None,"legacy successor")
        self.assertEqual(d.latest(self.app,None),new);self.assertFalse(d.current(self.app,old))
        self.assertTrue(d.current(self.app,b));self.assertEqual(d.native_owned_tasks(self.app,None),(b,))
        with closing(sqlite3.connect(self.app.path)) as db:
            self.assertEqual(db.execute("SELECT active,goal,original_goal FROM dsh_delegation WHERE task_id=?",(a.task_id,)).fetchone(),
                             (0,"",""))
            self.assertIsNotNone(db.execute("SELECT task_id FROM dsh_delegation WHERE task_id=?",(old.task_id,)).fetchone())

    def test_failed_same_transaction_reservation_restores_old_schema_and_actual_witness(self):
        old=self.legacy_profile()
        with self.assertRaises(ValueError):self.native("b"*32,"never create candidate",hook=lambda *_:False)
        self.assertTrue(d.current(self.app,old));self.assertEqual(d.native_owned_tasks(self.app,None),())
        with closing(sqlite3.connect(self.app.path)) as db:
            self.assertEqual([r[1] for r in db.execute("PRAGMA table_info(dsh_delegation)") if r[5]],["slot"])
            self.assertEqual([r[1] for r in db.execute("PRAGMA table_info(dsh_host_life)") if r[5]],["slot"])
            self.assertEqual(db.execute("SELECT task_id FROM dsh_delegation").fetchall(),[(old.task_id,)])

    def test_prebound_task_id_cannot_reuse_a_retired_identity(self):
        a=self.native("b"*32,"unique candidate");b=self.native("c"*32,"neighbor")
        self.assertTrue(d.revoke(self.app,a))
        with self.assertRaises(sqlite3.IntegrityError):self.native(a.task_id,"must not reuse")
        self.assertTrue(d.current(self.app,b));self.assertFalse(d.current(self.app,a))
