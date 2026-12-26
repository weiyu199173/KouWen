"""Actual original Root Host + SQLite + separately signed official peer substitutes.
The independent Node fixture uses actual official multi-Agent/Session runtime.
"""
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from desktop.assistant import delegation,task_history
from desktop.assistant.test_independent_root_host import RootHost
from desktop.assistant.test_official_ordinary_link import OrdinaryListener
from desktop.assistant.test_independent_active_dialogue import HeldAmendPeer
from desktop.assistant.official_desktop_link import _mac
from desktop.assistant.official_ordinary_link import OfficialOrdinaryLink
from desktop.voice.test_continuous import wait

class ParallelHost(TestCase):
    def setUp(self):
        RootHost.setUp(self)
        p=self.root/"ordinary-parallel-ready.json"
        p.write_text(json.dumps(dict(kind="ordinary-parallel-ready",proof=_mac("a"*64,["kouwen-ordinary-parallel-ready-v1",self.root.name]))));p.chmod(0o600)
        class Lane(OrdinaryListener):
            def bind(inner,path):
                inner.path=Path(path);super().bind(path)
            def accept(inner):
                n=inner.path.name
                grant=inner.root/("ordinary-grant.json" if n=="ordinary.sock" else n[:-5]+".json")
                inner.peer=HeldAmendPeer(json.loads(grant.read_bytes()),inner.serial)
                return inner.peer,None
        def listener(*_):
            x=Lane(self.root,len(self.peers)+1,"held");self.peers.append(x);return x
        self.enterContext(patch.object(OfficialOrdinaryLink,"available",return_value=True))
        self.enterContext(patch.object(OfficialOrdinaryLink,"_same_peer",side_effect=lambda p:any(p is l.peer and not p.closed.is_set() for l in self.peers)))
        self.enterContext(patch.object(self.link,"_same_peer",side_effect=lambda p:any(p is l.peer and not p.closed.is_set() for l in self.peers)))
        self.enterContext(patch("desktop.assistant.official_ordinary_link.socket.socket",side_effect=listener))
    def request(self,text,proposal):
        self.m.results.append(proposal)
        self.assertTrue(self.h.command(dict(kind="text",text=text)))
        self.assertTrue(wait(lambda:self.h._independent_root.active is None,3))
    def first_two(self):
        self.request("first user task",dict(kind="delegate",goal="first fictional work"))
        lanes=self.h._independent_root.parallel.lanes
        self.assertEqual(len(lanes),1)
        first=lanes["p1"]
        self.assertTrue(wait(lambda:first.events[-1:]==["model_step"],3),str((first.status,first.events)))
        self.assertIsNone(self.h._dsh_task)
        with delegation._db(self.app) as (db,_,__):self.assertIsNone(delegation._row(db))
        self.request("independently do second work",dict(kind="independent",goal="second fictional work"))
        self.assertEqual(len(lanes),2)
        l=lanes["p2"]
        self.assertTrue(wait(lambda:l.events[-1:]==["model_step"],3),str((l.status,l.events)))
        self.assertIsNone(self.h._dsh_task);self.assertTrue(delegation.text_current(self.app,first.task))
        self.assertTrue(delegation.text_current(self.app,l.task));self.assertTrue(l.task.backend_only)
        self.assertIsNot(self.peers[0].peer,self.peers[1].peer)
        self.assertNotEqual(self.peers[0].peer.sid,self.peers[1].peer.sid)
        return first,l
    def test_actual_held_first_second_distinct_receipt_and_targeted_stop(self):
        first,l=self.first_two()
        self.assertIsNone(self.h._local_reply)
        self.request("stop the second fictional job only",dict(kind="stop_parallel",target="p2"))
        self.assertTrue(self.peers[1].peer.closed.is_set())
        self.assertFalse(self.peers[0].peer.closed.is_set())
        self.assertFalse(delegation.text_current(self.app,l.task));self.assertTrue(delegation.text_current(self.app,first.task))
        self.assertEqual(self.m.inputs[-1]["payload"]["parallelTasks"],[dict(target="p1",goal="first fictional work",state="active"),dict(target="p2",goal="second fictional work",state="active")])
        self.assertNotIn(l.task.task_id,json.dumps(self.m.inputs))
        p=self.peers[0].peer;p.frame(dict(kind="ordinary-answer",**p.base,sessionId=p.sid,text="actual first answer",actualTerminal=True,queueIdleKnown=True,sessionTitle="第一项虚构任务"))
        self.assertTrue(wait(lambda:first.status=="completed",3),str((first.status,first.events)))
        self.assertEqual(first.title,"第一项虚构任务")
        with self.h.lock:self.assertIn("title",self.h._independent_root.parallel.public_briefs_locked()[0])
    def test_actual_parallel_active_steer_keeps_first_and_own_session(self):
        first,l=self.first_two()
        original=l.task;peer=self.peers[1].peer
        self.request("change only the second task",dict(kind="revise_parallel",target="p2",goal="second revised work"))
        self.assertTrue(wait(lambda:l.status=="completed",3),str((l.status,l.events)))
        self.assertEqual(l.task.task_id,original.task_id);self.assertEqual(l.task.revision,2)
        self.assertFalse(delegation.text_current(self.app,original));self.assertTrue(delegation.text_current(self.app,l.task))
        self.assertEqual(peer.controls[0]["mode"],"steer");self.assertEqual(peer.controls[0]["sessionId"],peer.sid)
        self.assertFalse(self.peers[0].peer.closed.is_set());self.assertTrue(delegation.text_current(self.app,first.task))
        self.assertEqual(len(self.peers),2)
        states=[r["status"] for r in task_history.list_recent(self.app,"fictional")["records"]]
        self.assertIn("withdrawn",states);self.assertIn("reply",states);self.assertIn("observing",states)
    def test_fresh_explicit_request_not_deduplicated_by_business_text(self):
        first,l=self.first_two()
        self.request("explicitly launch a separate new session for same work",dict(kind="independent",goal="second fictional work"))
        lanes=self.h._independent_root.parallel.lanes
        self.assertEqual(len(lanes),3)
        new=lanes["p3"]
        self.assertTrue(wait(lambda:new.events[-1:]==["model_step"],3))
        self.assertNotEqual(new.task.task_id,l.task.task_id)
        self.assertNotEqual(self.peers[2].peer.sid,self.peers[1].peer.sid)
        self.assertIsNone(self.peers[2].peer.arm["sessionId"])
        # A new explicit user request is not automatic replay of the original
        # request identity; replay of that exact identity still cannot start.
        from desktop.assistant import backend_registry
        with self.assertRaisesRegex(ValueError,"root request already consumed"):
            backend_registry.start(self.app,"fictional",new.task.goal,source="text",root_request_id=self.m.inputs[-1]["requestId"],
                expected_stamp=new.task.project_stamp,expected_chat_epoch=new.epoch,physical_fence=None,current=lambda:True,can_tick=lambda *_:True,official_projection=True)
        self.assertTrue(delegation.text_current(self.app,first.task))
    def test_completed_second_continues_same_official_session_only(self):
        first,l=self.first_two();peer=self.peers[1].peer
        peer.frame(dict(kind="ordinary-answer",**peer.base,sessionId=peer.sid,text="actual second answer",actualTerminal=True,queueIdleKnown=True,sessionTitle="第二项虚构工作"))
        self.assertTrue(wait(lambda:l.status=="completed",3),str((l.status,l.events)))
        old=l.task;self.request("continue the second work",dict(kind="continue_parallel",target="p2",goal="second followup"))
        self.assertTrue(wait(lambda:len(self.peers)==3 and self.peers[2].peer is not None and l.events[-1:]==["model_step"],3))
        self.assertEqual(self.peers[2].peer.sid,peer.sid);self.assertEqual(l.task,old)
        self.assertTrue(delegation.text_current(self.app,first.task));self.assertFalse(self.peers[0].peer.closed.is_set())
        self.assertEqual(self.peers[2].peer.arm["sessionId"],peer.sid)
    def test_terminal_official_answer_not_reclassified_when_local_history_write_fails(self):
        first,l=self.first_two();peer=self.peers[1].peer
        root=self.h._independent_root.parallel
        write=root._persist
        def persist(lane):
            if lane is l and lane.events[-1:]==["reply"]:return False
            return write(lane)
        with patch.object(root,"_persist",side_effect=persist):
            peer.frame(dict(kind="ordinary-answer",**peer.base,sessionId=peer.sid,text="actual terminal answer",actualTerminal=True,queueIdleKnown=True,sessionTitle="确切虚构会话"))
            self.assertTrue(wait(lambda:l.status=="completed",3),str((l.status,l.events)))
        with self.h.lock:
            brief=next(b for b in root.public_briefs_locked() if b["taskId"]==l.task.task_id)
            self.assertEqual(brief["title"],"确切虚构会话");self.assertFalse(brief["available"])
        self.assertFalse(l.revoked)
    def test_first_dsh_projection_neither_retires_nor_replaces_unknown_native(self):
        from types import SimpleNamespace
        from desktop.dsh_visual.gnome_live import SelectedWindowResult
        root=self.h._independent_root
        def unknown(app,task,stop,*,progress):
            assert delegation.current(app,task) and progress("confirming")
            return SelectedWindowResult(task.task_id,task.revision,"unknown",False,True,())
        root.visual=SimpleNamespace(available=lambda:True,run=unknown)
        self.m.results.append(dict(kind="visual",goal="fictional native work"))
        self.assertTrue(self.h.command(dict(kind="text",text="fictional native message")))
        self.assertTrue(wait(lambda:self.h._local_reply is None and root.work is not None and root.work.status=="unknown",3))
        old=root.work;receipt=task_history.capability_receipt(self.app,old.ticket)
        with delegation._db(self.app) as (db,_,__):before=delegation._row(db)
        fence=task_history.visual_fence(self.app,old.task.project)
        marker=delegation._marked(old.task,"stop")
        self.request("brand new explicitly separate DSH work",dict(kind="delegate",goal="new fictional backend work"))
        lane=root.parallel.lanes["p1"]
        self.assertTrue(wait(lambda:lane.events[-1:]==["model_step"],3))
        with delegation._db(self.app) as (db,_,__):self.assertEqual(delegation._row(db),before)
        self.assertEqual(task_history.capability_receipt(self.app,old.ticket),receipt)
        self.assertEqual(task_history.visual_fence(self.app,old.task.project),fence)
        self.assertEqual(delegation._marked(old.task,"stop"),marker)
        self.assertFalse(delegation.current(self.app,lane.task));self.assertTrue(delegation.text_current(self.app,lane.task))
        self.assertIs(root.work,old)
