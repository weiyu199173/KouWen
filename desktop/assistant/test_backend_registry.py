"""Original SQLite, original host/liveness and signed peer stand-ins.
No actual user data, model, native device, screen or input.
"""
import secrets,sqlite3
from desktop.assistant import backend_registry,delegation,host_life,task_history
from desktop.assistant.test_backend_only_root import UnknownVisualBackend,unknown_visual
from desktop.assistant.test_independent_root_host import RootHost

class Registry(RootHost):
    def start_parallel(self,goal,*,request=None,fence=None,epoch_offset=0):
        with delegation._db(self.app) as (db,_,__):
            epoch=db.execute("SELECT epoch FROM chat_epoch WHERE k=1").fetchone()[0]+epoch_offset
            stamp=delegation._project_stamp(db,"fictional")
        t=backend_registry.start(self.app,"fictional",goal,source="text",root_request_id=request or secrets.token_hex(12),
            expected_stamp=stamp,expected_chat_epoch=epoch,physical_fence=fence,
            current=lambda:self.allowed and self.h.assistant is self.app and self.app._profile_file_current(self.app.path),
            can_tick=lambda task_id,rev:self.allowed)
        self.addCleanup(lambda:delegation.close_owned(self.app,t))
        return t

    def official_reply(self,task,turn):
        # The actual original signed Python carrier, with the existing owned
        # synthetic ordinary official-peer fixture. No second Gateway or key.
        request=secrets.token_hex(12);stamp=task.project_stamp
        owner=(self.app,self.app.path,"fictional",stamp)
        ticket=task_history.begin(self.app,task,turn,kind="text",receiver="local_fixture",official_request_id=request)
        self.assertIsNotNone(ticket);self.assertTrue(self.link.reserve())
        self.link.bind_history_observation(owner,task,request,ticket)
        events=["accepted"]
        def progress(stage):
            events.append(stage)
            if stage=="sdk_received":
                receipt=self.link.accepted_session(owner,task.task_id,task.revision,request)
                self.assertIsNotNone(receipt)
                self.assertTrue(task_history.append(self.app,ticket,events,official_session=receipt))
            else:self.assertTrue(task_history.append(self.app,ticket,events))
        answer=self.link.ask(owner,request,task.goal,lambda:delegation.text_current(self.app,task),
            task_id=task.task_id,revision=task.revision,current=lambda:delegation.text_current(self.app,task),on_progress=progress)
        self.assertTrue(answer);events.append("reply");self.assertTrue(task_history.append(self.app,ticket,events))
        association=task_history.official_session_association(self.app,"fictional",epoch=ticket.epoch,task_id=task.task_id,revision=task.revision,turn=turn)
        self.assertIsNotNone(association);self.assertEqual(association.status,"reply")
        return ticket,association.session_id

    def test_actual_multiple_text_currents_preserve_unique_native_row_and_distinct_receipts(self):
        # A real already-created native authority stays exactly one slot.
        physical=delegation.start(self.app,"fictional","fictional selected physical goal")
        self.addCleanup(lambda:delegation.close_owned(self.app,physical))
        with sqlite3.connect(self.app.path) as db:before=delegation._row(db);old_life=db.execute("SELECT * FROM dsh_host_life").fetchall()
        a=self.start_parallel("fictional independent backend A");b=self.start_parallel("fictional independent backend B")
        self.assertNotEqual(a.task_id,b.task_id)
        self.assertTrue(delegation.current(self.app,physical))
        for t in (a,b):
            self.assertTrue(delegation.text_current(self.app,t));self.assertFalse(delegation.current(self.app,t));self.assertFalse(delegation.responsive(self.app,t))
            with delegation._db(self.app) as (db,_,__):self.assertTrue(host_life.valid(db,self.app.path,t.task_id,backend=True))
        with sqlite3.connect(self.app.path) as db:
            self.assertEqual(delegation._row(db),before);self.assertEqual(db.execute("SELECT * FROM dsh_host_life").fetchall(),old_life)
            self.assertEqual(db.execute("SELECT count(*) FROM dsh_backend_delegation").fetchone(),(2,))
            self.assertEqual(db.execute("SELECT count(*) FROM dsh_backend_host_life").fetchone(),(2,))
        ta,sa=self.official_reply(a,101);tb,sb=self.official_reply(b,102)
        self.assertNotEqual(sa,sb);self.assertEqual(len(self.peers),2)
        self.assertTrue(delegation.text_current(self.app,a));self.assertTrue(delegation.text_current(self.app,b))
        self.assertTrue(delegation.revoke(self.app,a));self.assertTrue(task_history.stopped(self.app,ta))
        self.assertFalse(delegation.text_current(self.app,a));self.assertTrue(delegation.text_current(self.app,b));self.assertTrue(delegation.current(self.app,physical))
        self.assertEqual(task_history.official_session_association(self.app,"fictional",epoch=tb.epoch,task_id=b.task_id,revision=b.revision,turn=102).session_id,sb)
        with sqlite3.connect(self.app.path) as db:self.assertEqual(delegation._row(db),before)

    def test_actual_old_backend_migration_preserves_live_row_unknown_physical_and_scoped_stop(self):
        from types import SimpleNamespace
        self.h._independent_root.visual=SimpleNamespace(available=lambda:True,run=unknown_visual)
        self.command("fictional selected physical",dict(kind="visual",goal="fictional unknown visual"));old=self.h._independent_root.work
        self.command("old existing backend",dict(kind="delegate",goal="fictional existing backend"));a=self.h._dsh_task
        self.assertTrue(a.backend_only);self.assertTrue(delegation.text_current(self.app,a))
        with sqlite3.connect(self.app.path) as db:
            before=delegation._row(db);legacy=delegation._backend_row(db);lives=db.execute("SELECT * FROM dsh_backend_host_life").fetchall()
        fence=task_history.visual_fence(self.app,"fictional");self.assertIsInstance(fence,tuple)
        b=self.start_parallel("fictional second backend",fence=fence);c=self.start_parallel("fictional third backend",fence=fence)
        with sqlite3.connect(self.app.path) as db:
            self.assertEqual(delegation._row(db),before);self.assertEqual(delegation._backend_row(db,a.task_id),legacy)
            self.assertTrue(backend_registry.is_many(db));self.assertEqual(db.execute("SELECT * FROM dsh_backend_host_life WHERE task_id=?",(a.task_id,)).fetchall(),lives)
        self.assertTrue(all(delegation.text_current(self.app,t) for t in (a,b,c)))
        self.assertFalse(delegation.current(self.app,old.task));self.assertEqual(task_history.capability_receipt(self.app,old.ticket)["status"],"unknown")
        request=secrets.token_hex(12);ticket=task_history.begin(self.app,b,201,kind="text",receiver="local_fixture",official_request_id=request)
        self.assertIsNotNone(ticket)
        # True busy SQLite writer: unknown Stop is a per-task immediate veto,
        # never a global backend reset/old physical permission release.
        with sqlite3.connect(self.app.path,timeout=0) as db:
            db.execute("BEGIN IMMEDIATE");self.assertFalse(delegation.revoke(self.app,b))
        self.assertTrue(delegation.text_stop_pending(self.app,b));self.assertFalse(delegation.text_current(self.app,b))
        self.assertTrue(delegation.text_current(self.app,a));self.assertTrue(delegation.text_current(self.app,c))
        self.assertFalse(delegation.current(self.app,old.task))
        with sqlite3.connect(self.app.path) as db:self.assertEqual(delegation._row(db),before)
        self.assertEqual(task_history.capability_receipt(self.app,old.ticket)["status"],"unknown")

    def test_actual_new_request_cas_duplicate_goal_and_retired_identity_not_replayed(self):
        request=secrets.token_hex(12)
        a=self.start_parallel("fictional same goal",request=request)
        with self.assertRaises(ValueError):self.start_parallel("fictional same goal")
        with self.assertRaises(ValueError):self.start_parallel("fictional distinct goal",request=request)
        with self.assertRaises(ValueError):self.start_parallel("fictional stale epoch",epoch_offset=1)
        self.assertTrue(delegation.revoke(self.app,a));self.assertFalse(delegation.text_current(self.app,a))
        # The original request ID remains consumed even after its goal is erased.
        with self.assertRaises(ValueError):self.start_parallel("new goal but replayed root request",request=request)
        b=self.start_parallel("new explicitly distinct objective")
        self.assertTrue(delegation.text_current(self.app,b));self.assertFalse(delegation.current(self.app,b))
        with sqlite3.connect(self.app.path) as db:self.assertEqual(db.execute("SELECT count(*) FROM dsh_backend_delegation").fetchone(),(2,))
