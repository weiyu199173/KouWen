"""Actual original Host/SQLite/signed ordinary peer after unknown native visual.
All answers and visual outcomes fictional; no display/input/service or user data.
"""
import sqlite3
from desktop.assistant import delegation,task_history
from desktop.assistant.test_independent_root_host import RootCapabilityHost,RootVoiceHost,_Model
from desktop.voice.test_continuous import wait
from desktop.dsh_visual.gnome_live import SelectedWindowResult
from types import SimpleNamespace


def unknown_visual(app,task,stop,*,progress):
    assert delegation.current(app,task)
    assert progress("confirming")
    return SelectedWindowResult(task.task_id,task.revision,"unknown",False,True,())


class UnknownVisualBackend(RootCapabilityHost):
    def test_actual_unknown_physical_then_explicit_new_backend_only(self):
        root=self.h._independent_root;root.visual.run=unknown_visual
        self.command("fictional selected computer work",dict(kind="visual",goal="fictional physical goal"))
        old=root.work
        self.assertEqual(old.status,"unknown")
        self.assertEqual(task_history.capability_receipt(self.app,old.ticket)["status"],"unknown")
        with sqlite3.connect(self.app.path) as db:before=delegation._row(db)
        self.command("new explicit DSH backend work",dict(kind="independent",goal="fictional independent backend"))
        self.assertEqual(len(self.peers),1)
        self.assertEqual(self.peers[0].peer.goal,"fictional independent backend")
        self.assertEqual(self.h.phase,"done")
        with sqlite3.connect(self.app.path) as db:self.assertEqual(delegation._row(db),before)

        backend=self.h._dsh_task
        self.assertTrue(backend.backend_only);self.assertTrue(delegation.text_current(self.app,backend))
        self.assertFalse(delegation.current(self.app,backend));self.assertFalse(delegation.responsive(self.app,backend))
        self.assertFalse(delegation.current(self.app,old.task));self.assertFalse(delegation.responsive(self.app,old.task))
        self.assertTrue(delegation._marked(old.task,"stop"));self.assertIs(root.work,old)
        with delegation._db(self.app) as (db,_,__):
            self.assertTrue(delegation.text_current_in(self.app,db,backend));self.assertFalse(delegation.current_in(self.app,db,backend))
        records=task_history.list_recent(self.app,"fictional")["records"]
        self.assertEqual(len(records),1);self.assertEqual(records[0]["status"],"reply")
        self.assertIsNone(self.peers[0].peer.arm["sessionId"])
        self.command("continue that new backend",dict(kind="continue",goal="fictional continuation"))
        self.assertEqual(len(self.peers),2);self.assertIs(self.h._dsh_task,backend)
        self.assertEqual(self.peers[0].peer.sid,self.peers[1].peer.sid)
        self.command("another independent backend",dict(kind="independent",goal="fictional next separate backend"))
        next_backend=self.h._dsh_task
        self.assertNotEqual(backend.task_id,next_backend.task_id);self.assertFalse(delegation.text_current(self.app,backend))
        self.assertTrue(delegation.text_current(self.app,next_backend));self.assertIsNone(self.peers[-1].peer.arm["sessionId"])
        self.command("do another physical action",dict(kind="visual",goal="fictional physical retry"))
        self.assertEqual(self.h.phase,"error");self.assertEqual(len(self.peers),3)
        self.assertEqual(self.visual_calls,[]);self.assertIs(root.work,old)
        # Ordinary local note entry must not borrow a native grant either.
        self.command("记住：虚构偏好",dict(kind="remember",fact="虚构偏好"))
        with sqlite3.connect(self.app.path) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM notes").fetchone()[0],1)
        with self.h.lock:self.assertTrue(self.h._dsh_stop_locked(next_backend))
        self.assertFalse(delegation.text_current(self.app,next_backend));self.assertFalse(delegation.current(self.app,old.task))
        with sqlite3.connect(self.app.path) as db:self.assertEqual(delegation._row(db),before)
        self.assertEqual(task_history.capability_receipt(self.app,old.ticket)["status"],"unknown")
        self.command("another backend after stopping only backend",dict(kind="delegate",goal="fictional new after stop"))
        self.assertEqual(len(self.peers),4);self.assertTrue(self.h._dsh_task.backend_only)

    def test_actual_unknown_backend_stop_does_not_replay_or_unlock_old_physical(self):
        root=self.h._independent_root;root.visual.run=unknown_visual
        self.command("fictional physical",dict(kind="visual",goal="fictional physical"));old=root.work
        self.command("new backend",dict(kind="delegate",goal="fictional ordinary backend"));task=self.h._dsh_task
        self.assertEqual(len(self.peers),1)
        with sqlite3.connect(self.app.path,timeout=0) as db:
            before=delegation._row(db);db.execute("BEGIN IMMEDIATE")
            with self.h.lock:self.assertFalse(self.h._dsh_stop_locked(task))
        self.assertIs(self.h._dsh_unknown_stop,task);self.assertTrue(delegation._marked(task,"stop"))
        self.assertFalse(delegation.text_current(self.app,task));self.assertFalse(delegation.current(self.app,old.task))
        self.command("plain conversation",dict(kind="reply",message="fictional answer"));self.assertEqual(self.h.detail,"fictional answer")
        self.command("do new backend",dict(kind="independent",goal="fictional backend after unconfirmed stop"));self.assertEqual(len(self.peers),1)
        with sqlite3.connect(self.app.path) as db:self.assertEqual(delegation._row(db),before)
        self.assertEqual(task_history.capability_receipt(self.app,old.ticket)["status"],"unknown")


class UnknownVisualVoice(RootVoiceHost):
    def test_actual_sealed_voice_to_new_backend_after_unknown_visual(self):
        import hashlib
        m=_Model();calls=[]
        def visual(app,task,stop,*,progress):calls.append(task);return unknown_visual(app,task,stop,progress=progress)
        self.assertTrue(self.host.bind_independent_root(m,authorized=lambda:True,authorize_dsh=lambda *_:True,
            share_recent=True,share_task=True,visual=SimpleNamespace(available=lambda:True,run=visual)))
        m.results.append(dict(kind="visual",goal="fictional desktop"));self.assertTrue(self.host.command(dict(kind="text",text="fictional physical")))
        self.assertTrue(wait(lambda:self.host._local_reply is None and self.host.phase=="error",3))
        old=self.host._independent_root.work;self.assertEqual(old.status,"unknown")
        with sqlite3.connect(self.host.assistant.path) as db:before=delegation._row(db)
        self.open();m.results.append(dict(kind="independent",goal="fictional separate DSH from complete voice"));self.say();self.settled(1)
        self.assertEqual(len(self.uploads),1);self.assertEqual(len(self.tasks),1)
        self.assertEqual(self.tasks[0].peer.goal,"fictional separate DSH from complete voice")
        arm=self.tasks[0].peer.arm;self.assertEqual(arm["source"],"voice")
        self.assertEqual(arm["speech"]["requestId"],self.uploads[0]["requestId"])
        self.assertEqual(arm["rootExecution"]["inputHash"],hashlib.sha256(m.inputs[-1]["payload"]["text"].encode()).hexdigest())
        task=self.host._dsh_task;self.assertTrue(task.backend_only);self.assertTrue(delegation.text_current(self.host.assistant,task))
        self.assertFalse(delegation.current(self.host.assistant,task));self.assertFalse(delegation.current(self.host.assistant,old.task))
        with sqlite3.connect(self.host.assistant.path) as db:self.assertEqual(delegation._row(db),before)
        self.assertEqual(calls,[old.task]);self.assertEqual(task_history.capability_receipt(self.host.assistant,old.ticket)["status"],"unknown")


class NoUnknownPhysicalReplay(RootCapabilityHost):
    def test_actual_new_backend_cannot_repeat_exact_unknown_visual_goal(self):
        root=self.h._independent_root;root.visual.run=unknown_visual
        self.command("fictional computer",dict(kind="visual",goal="fictional old physical goal"));old=root.work
        self.command("explicit separate backend",dict(kind="independent",goal="fictional old physical goal"))
        self.assertEqual(self.peers,[])
        self.assertFalse(delegation.current(self.app,old.task))
        self.assertEqual(task_history.capability_receipt(self.app,old.ticket)["status"],"unknown")
        self.command("other explicit separate backend",dict(kind="independent",goal="fictional different backend goal"))
        self.assertEqual(len(self.peers),1)
