"""Actual original Host/SQLite, complete local input and original signed peer.
The Node Session fixture separately uses the real official Controller.
"""
import hashlib,json
from desktop.assistant import official_ordinary_link as ordinary_link_module
from unittest import TestCase
from unittest.mock import patch
from desktop.assistant import delegation,task_history
from desktop.assistant.official_desktop_link import _mac
from desktop.assistant import test_independent_root_host as root_fixtures
from desktop.assistant.test_official_ordinary_link import OrdinaryPeer,OrdinaryListener
from desktop.voice.test_continuous import wait

class HeldAmendPeer(OrdinaryPeer):
    def __init__(self,arm,serial):
        super().__init__(arm,serial,"held");self.controls=[]
    def sendall(self,body):
        r=json.loads(body)
        if r["kind"]=="ordinary-goal":
            assert hashlib.sha256(r["goal"].encode()).hexdigest()==self.arm["goalHash"]
            self.goal=r["goal"];self.frame(dict(kind="session",**self.base,sessionId=self.sid));self.created.set()
            for stage in ("input_accepted","model_step"):self.frame(dict(kind="progress",**self.base,sessionId=self.sid,stage=stage))
            return
        assert r["kind"]=="ordinary-amend"
        fields=("kind","nonce","taskId","priorRevision","revision","requestId","sessionId","mode","goalHash","source","speech","rootExecution")
        assert r["mac"]==_mac("a"*64,["kouwen-ordinary-active-amend-v1",*(r[k] for k in fields)])
        assert r["sessionId"]==self.sid and r["taskId"]==self.arm["taskId"]
        assert r["goalHash"]==hashlib.sha256(r["goal"].encode()).hexdigest()
        self.controls.append(r)
        # An exact known old reply arrives before the actual newer prompt ack.
        # It must never be attached to the new revision/request or displayed.
        self.frame(dict(kind="ordinary-answer",**self.base,sessionId=self.sid,text="old superseded fictional answer",actualTerminal=True,queueIdleKnown=True))
        new={k:r[k] for k in ("taskId","revision","requestId")}
        self.frame(dict(kind="ordinary-amend-accepted",**new,sessionId=self.sid,mode=r["mode"],priorRevision=r["priorRevision"]))
        self.frame(dict(kind="progress",**new,sessionId=self.sid,stage="model_step"))
        self.frame(dict(kind="ordinary-answer",**new,sessionId=self.sid,text="new actual fictional receipt "+r["goal"],actualTerminal=True,queueIdleKnown=True))

class HeldAmendListener(OrdinaryListener):
    def accept(self):
        self.peer=HeldAmendPeer(json.loads((self.root/"ordinary-grant.json").read_bytes()),self.serial)
        return self.peer,None

class ActiveOriginalAmendment(TestCase):
    finish=root_fixtures.RootHost.finish
    def setUp(self):
        root_fixtures.RootHost.setUp(self)
        def listener(*_):
            l=HeldAmendListener(self.root,len(self.peers)+1,"held");self.peers.append(l);return l
        self.enterContext(patch("desktop.assistant.official_ordinary_link.socket.socket",side_effect=listener))
    def held(self):
        self.m.results.append(dict(kind="delegate",goal="fictional original active task"))
        self.assertTrue(self.h.command(dict(kind="text",text="fictional initial request")))
        self.assertTrue(wait(lambda:self.peers and self.peers[0].peer is not None and
            self.h._native_text_brief and "model_step" in self.h._native_text_brief[3] and self.h._independent_root.active is None,3))
        return self.h._dsh_task
    def detached(self,text,result):
        self.m.results.append(result)
        self.assertTrue(self.h.command(dict(kind="text",text=text)))
        self.assertTrue(wait(lambda:self.h._independent_root.active is None,3))
    def amend(self,kind,mode,revision):
        old=self.held()
        self.detached("fictional capability question",dict(kind="reply",message="fictional capability answer"))
        self.assertIs(self.h._dsh_task,old)
        snap=self.h.snapshot(native=True);self.assertEqual(snap["independentRootReply"]["body"],"fictional capability answer")
        self.assertEqual(snap["phase"],"thinking")
        self.detached("fictional other independent goal",dict(kind="independent",goal="different work"))
        self.assertEqual(self.peers[0].peer.controls,[])
        self.assertIs(self.h._dsh_task,old)
        self.detached("fictional complete amendment",dict(kind=kind,goal="fictional new actual goal"))
        self.finish()
        actual=self.h._dsh_task
        self.assertEqual(actual.task_id,old.task_id);self.assertEqual(actual.revision,revision)
        self.assertTrue(delegation.text_current(self.app,actual))
        self.assertEqual(len(self.peers),1)
        r=self.peers[0].peer.controls[0]
        self.assertEqual(r["mode"],mode);self.assertEqual(r["sessionId"],self.peers[0].peer.sid)
        self.assertEqual(r["rootExecution"]["inputHash"],hashlib.sha256(b"fictional complete amendment").hexdigest())
        self.assertIn("new actual fictional receipt fictional new actual goal",self.h.detail)
        self.assertNotIn("old superseded",self.h.detail)
        records=task_history.list_recent(self.app,"fictional")["records"]
        self.assertEqual(len(records),2);self.assertEqual({x["status"] for x in records},{"withdrawn","reply"})
        if mode=="steer":self.assertFalse(delegation.text_current(self.app,old))
    def test_actual_host_uses_one_signed_active_queue_and_vetoes_old_reply(self):
        self.amend("continue","queue",1)
    def test_actual_host_uses_one_signed_active_steer_and_vetoes_old_reply(self):
        self.amend("revise","steer",2)
    def test_actual_natural_stop_only_current_original_task(self):
        old=self.held()
        self.detached("fictional stop current task",dict(kind="stop_candidate",message="stop current work"))
        self.assertFalse(delegation.text_current(self.app,old));self.assertEqual(len(self.peers),1)
        self.assertTrue(self.peers[0].peer.closed.is_set())
        self.assertEqual(self.peers[0].peer.controls,[])

from pathlib import Path
from desktop.assistant import test_official_ordinary_voice_host as voice_fixtures
from desktop.assistant.test_official_ordinary_voice_host import _Multiplex,SpeechListener,SpeechPeer

class ActiveVoiceAmendment(TestCase):
    setUp=voice_fixtures.VoiceHost.setUp
    open=voice_fixtures.VoiceHost.open
    say=voice_fixtures.VoiceHost.say
    settled=voice_fixtures.VoiceHost.settled
    def test_actual_complete_microphone_receipt_steers_active_same_original_task(self):
        class HeldMultiplex(_Multiplex):
            def bind(inner,path):
                if Path(path).name=="speech.sock":inner.inner=SpeechListener(self.link,self)
                else:
                    inner.inner=HeldAmendListener(self.root,len(self.tasks)+1,"held");self.tasks.append(inner.inner)
                inner.inner.bind(path)
        m=root_fixtures._Model()
        self.assertTrue(self.host.bind_independent_root(m,authorized=lambda:True,authorize_dsh=lambda *_:True,
            share_recent=True,share_task=True))
        with patch.object(self.link,"_same_peer",side_effect=lambda p:type(p) in (SpeechPeer,HeldAmendPeer)),patch.object(ordinary_link_module.socket,"socket",side_effect=lambda *_:HeldMultiplex(self)):
            m.results.append(dict(kind="delegate",goal="fictional held original task"))
            self.assertTrue(self.host.command(dict(kind="text",text="fictional keyboard initial task")))
            self.assertTrue(wait(lambda:self.tasks and self.host._native_text_brief and
                "model_step" in self.host._native_text_brief[3] and self.host._independent_root.active is None,3))
            old=self.host._dsh_task
            self.open()
            m.results.append(dict(kind="revise",goal="fictional amended voice objective"))
            self.say();self.settled(1)
            self.assertEqual(len(self.uploads),1);self.assertEqual(len(self.tasks),1)
            r=self.tasks[0].peer.controls[0]
            self.assertEqual(r["source"],"voice");self.assertEqual(r["mode"],"steer")
            self.assertEqual(r["speech"]["requestId"],self.uploads[0]["requestId"])
            self.assertEqual(r["speech"]["goalHash"],r["rootExecution"]["inputHash"])
            self.assertEqual(r["rootExecution"]["inputHash"],hashlib.sha256(m.inputs[-1]["payload"]["text"].encode()).hexdigest())
            self.assertEqual(self.host._dsh_task.task_id,old.task_id);self.assertEqual(self.host._dsh_task.revision,2)
            self.assertFalse(delegation.text_current(self.host.assistant,old))
            self.assertIn("new actual fictional receipt fictional amended voice objective",self.host.detail)
