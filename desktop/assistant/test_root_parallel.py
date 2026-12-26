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
        self.assertTrue(wait(lambda:self.h._ordinary_amend is not None and self.h._independent_root._active_ordinary(),3))
        first=self.h._dsh_task
        self.request("independently do second work",dict(kind="independent",goal="second fictional work"))
        lanes=self.h._independent_root.parallel.lanes
        self.assertEqual(len(lanes),1)
        l=lanes["p1"]
        self.assertTrue(wait(lambda:l.events[-1:]==["model_step"],3),str((l.status,l.events)))
        self.assertIs(self.h._dsh_task,first);self.assertTrue(delegation.text_current(self.app,first))
        self.assertTrue(delegation.text_current(self.app,l.task));self.assertTrue(l.task.backend_only)
        self.assertIsNot(self.peers[0].peer,self.peers[1].peer)
        self.assertNotEqual(self.peers[0].peer.sid,self.peers[1].peer.sid)
        return first,l
    def test_actual_held_first_second_distinct_receipt_and_targeted_stop(self):
        first,l=self.first_two()
        self.assertEqual(self.h._local_reply.dsh,True)
        self.request("stop the second fictional job only",dict(kind="stop_parallel",target="p1"))
        self.assertTrue(self.peers[1].peer.closed.is_set())
        self.assertFalse(self.peers[0].peer.closed.is_set())
        self.assertFalse(delegation.text_current(self.app,l.task));self.assertTrue(delegation.text_current(self.app,first))
        self.assertEqual(self.m.inputs[-1]["payload"]["parallelTasks"],[dict(target="p1",goal="second fictional work",state="active")])
        self.assertNotIn(l.task.task_id,json.dumps(self.m.inputs))
        p=self.peers[0].peer;p.frame(dict(kind="ordinary-answer",**p.base,sessionId=p.sid,text="actual first answer",actualTerminal=True,queueIdleKnown=True))
        self.assertTrue(wait(lambda:self.h._local_reply is None and self.h.phase in ("done","error"),3))
        with self.h.lock:self.assertEqual(self.h.detail,"DSH 文字建议 · actual first answer")
    def test_actual_parallel_active_steer_keeps_primary_and_own_session(self):
        first,l=self.first_two()
        original=l.task;peer=self.peers[1].peer
        self.request("change only the second task",dict(kind="revise_parallel",target="p1",goal="second revised work"))
        self.assertTrue(wait(lambda:l.status=="completed",3),str((l.status,l.events)))
        self.assertEqual(l.task.task_id,original.task_id);self.assertEqual(l.task.revision,2)
        self.assertFalse(delegation.text_current(self.app,original));self.assertTrue(delegation.text_current(self.app,l.task))
        self.assertEqual(peer.controls[0]["mode"],"steer");self.assertEqual(peer.controls[0]["sessionId"],peer.sid)
        self.assertFalse(self.peers[0].peer.closed.is_set());self.assertTrue(delegation.text_current(self.app,first))
        self.assertEqual(len(self.peers),2)
        states=[r["status"] for r in task_history.list_recent(self.app,"fictional")["records"]]
        self.assertIn("withdrawn",states);self.assertIn("reply",states);self.assertIn("observing",states)
    def test_same_unsettled_objective_not_repeated(self):
        first,l=self.first_two()
        self.request("repeat same work as independent",dict(kind="independent",goal="second fictional work"))
        self.assertEqual(len(self.peers),2);self.assertIs(self.h._dsh_task,first)
        self.assertEqual(len(self.h._independent_root.parallel.lanes),1)
    def test_completed_second_continues_same_official_session_only(self):
        first,l=self.first_two();peer=self.peers[1].peer
        peer.frame(dict(kind="ordinary-answer",**peer.base,sessionId=peer.sid,text="actual second answer",actualTerminal=True,queueIdleKnown=True,sessionTitle="第二项虚构工作"))
        self.assertTrue(wait(lambda:l.status=="completed",3),str((l.status,l.events)))
        old=l.task;self.request("continue the second work",dict(kind="continue_parallel",target="p1",goal="second followup"))
        self.assertTrue(wait(lambda:len(self.peers)==3 and self.peers[2].peer is not None and l.events[-1:]==["model_step"],3))
        self.assertEqual(self.peers[2].peer.sid,peer.sid);self.assertEqual(l.task,old)
        self.assertTrue(delegation.text_current(self.app,first));self.assertFalse(self.peers[0].peer.closed.is_set())
        self.assertEqual(self.peers[2].peer.arm["sessionId"],peer.sid)
