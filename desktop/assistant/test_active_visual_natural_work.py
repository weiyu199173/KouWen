"""Original Host, actual sealed synthetic PCM and registered signed peers.
C separately tests real native task-only interrupt/receipt/whole-grant gates.
"""
import json,threading
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from . import delegation
from . import test_visual_voice_deferred as visual_fixture
from . import test_independent_active_dialogue as dsh_fixture
from . import test_official_ordinary_voice_host as voice_fixture
from . import official_ordinary_link as ordinary_link_module
from .official_ordinary_link import OfficialOrdinaryLink
from .official_desktop_link import _mac

class ActiveVisualNaturalWork(TestCase):
    setUp=visual_fixture.VisualVoiceDeferred.setUp
    open=visual_fixture.VisualVoiceDeferred.open
    say=visual_fixture.VisualVoiceDeferred.say
    begin=visual_fixture.VisualVoiceDeferred.begin
    pump=visual_fixture.VisualVoiceDeferred.pump
    diag=visual_fixture.VisualVoiceDeferred.diag

    def test_actual_complete_voice_changes_old_visual_direction_without_second_model_request(self):
        root=self.host._independent_root
        self.begin();old=root.work;changed=[]
        def interrupt(app,task):
            self.assertIs(app,self.host.assistant);self.assertIs(task,old.task)
            self.assertFalse(old.stop.is_set());self.assertTrue(delegation.current(app,task))
            changed.append(task);self.release.set()
            return True
        root.visual.interrupt_task=interrupt
        self.m.results.append(dict(kind="visual",goal="new fictional direction"))
        self.say()
        self.assertTrue(self.pump(lambda:len(self.visual_calls)==2 and self.host._local_reply is None))
        self.assertEqual(changed,[old.task]);self.assertFalse(old.stop.is_set())
        self.assertNotEqual(old.task.task_id,root.work.task.task_id)
        self.assertEqual(root.work.task.goal,"new fictional direction")
        self.assertEqual(len(self.m.inputs),2);self.assertTrue(self.m.inputs[-1]["payload"]["activeVisual"])
        self.assertEqual(len(self.uploads),1);self.assertEqual(self.tasks,[])
        self.assertTrue(self.c.capture_view()["active"])

    def test_actual_independent_dsh_session_runs_while_foreground_and_survives_its_terminal_dialogue(self):
        from . import task_history
        class DynamicListener(dsh_fixture.HeldAmendListener):
            def bind(inner,path):
                inner.path=Path(path);super().bind(path)
            def accept(inner):
                name=inner.path.name;grant="ordinary-grant.json" if name=="ordinary.sock" else name[:-5]+".json"
                inner.peer=dsh_fixture.HeldAmendPeer(json.loads((inner.root/grant).read_bytes()),inner.serial);return inner.peer,None
        class Multiplex(voice_fixture._Multiplex):
            def bind(inner,path):
                if Path(path).name=="speech.sock":inner.inner=voice_fixture.SpeechListener(self.link,self)
                else:
                    inner.inner=DynamicListener(self.root,len(self.tasks)+1,"held")
                    self.tasks.append(inner.inner)
                inner.inner.bind(path)
        p=self.root/"ordinary-parallel-ready.json"
        p.write_text(json.dumps(dict(kind="ordinary-parallel-ready",proof=_mac(self.link.secret,["kouwen-ordinary-parallel-ready-v1",self.root.name]))));p.chmod(0o600)
        with patch.object(OfficialOrdinaryLink,"available",return_value=True),patch.object(OfficialOrdinaryLink,"_same_peer",side_effect=lambda p:type(p) in (voice_fixture.SpeechPeer,dsh_fixture.HeldAmendPeer)),patch.object(self.link,"_same_peer",side_effect=lambda p:type(p) in (voice_fixture.SpeechPeer,dsh_fixture.HeldAmendPeer)),patch.object(ordinary_link_module.socket,"socket",side_effect=lambda *_:Multiplex(self)):
            root=self.host._independent_root;self.begin();old=root.work
            self.m.results.append(dict(kind="independent",goal="fictional separate background objective"))
            self.say()
            def held():
                with self.host.lock:
                    lane=root.parallel.lanes.get("p1")
                    return (lane is not None and lane.events[-1:]==["model_step"] and delegation.text_current(self.host.assistant,lane.task))
            self.assertTrue(self.pump(held))
            lane=root.parallel.lanes["p1"];peer=self.tasks[0].peer
            self.assertEqual(len(self.tasks),1);self.assertIs(self.host._local_reply,old.job.turn)
            self.assertFalse(old.stop.is_set());self.assertTrue(delegation.current(self.host.assistant,old.task))
            self.assertTrue(lane.task.backend_only);self.assertFalse(delegation.current(self.host.assistant,lane.task))
            self.assertEqual(peer.arm["speech"]["requestId"],self.uploads[0]["requestId"])
            self.assertTrue(self.m.inputs[-1]["payload"]["activeVisual"]);self.assertEqual(len(self.m.inputs),2)
            self.release.set();self.assertTrue(self.pump(lambda:self.host._local_reply is None))
            self.assertEqual(lane.epoch,old.terminal_dialogue_epoch)
            self.assertEqual(lane.status,"active")
            peer.frame(dict(kind="ordinary-answer",**peer.base,sessionId=peer.sid,text="fictional separate answer",actualTerminal=True,queueIdleKnown=True,sessionTitle="独立虚构结果"))
            self.assertTrue(self.pump(lambda:lane.status=="completed"))
            self.assertTrue(self.c.capture_view()["active"])
            self.assertEqual(len(self.visual_calls),1);self.assertEqual(len(self.m.inputs),2)
            self.assertIn("reply",[r["status"] for r in task_history.list_recent(self.host.assistant,"fiction")["records"]])
