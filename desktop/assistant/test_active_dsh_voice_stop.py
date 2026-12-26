"""Actual original PCM/Host/private signed ordinary peer active-stop path.
Fictional model/ASR responses, no model providers, real input or devices.
"""
import time
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from . import delegation
from . import test_independent_active_dialogue as fixture
from . import test_official_ordinary_voice_host as voice_fixture
from . import test_independent_root_host as root_fixture
from . import official_ordinary_link as ordinary_link_module

class ActiveDshVoiceStop(TestCase):
    setUp=voice_fixture.VoiceHost.setUp
    open=voice_fixture.VoiceHost.open
    say=voice_fixture.VoiceHost.say
    def pump(self,test,seconds=3):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            if test():return True
            self.driver.push(self.driver.frame(0));time.sleep(.025)
        return test()
    def test_voice_stop_same_held_official_session_no_second_task_mic_stays_live(self):
        class HeldMultiplex(voice_fixture._Multiplex):
            def bind(inner,path):
                if Path(path).name=="speech.sock":inner.inner=voice_fixture.SpeechListener(self.link,self)
                else:
                    inner.inner=fixture.HeldAmendListener(self.root,len(self.tasks)+1,"held");self.tasks.append(inner.inner)
                inner.inner.bind(path)
        m=root_fixture._Model()
        self.assertTrue(self.host.bind_independent_root(m,authorized=lambda:True,authorize_dsh=lambda *_:True,
            share_recent=True,share_task=True))
        with patch.object(self.link,"_same_peer",side_effect=lambda p:type(p) in (voice_fixture.SpeechPeer,fixture.HeldAmendPeer)),patch.object(ordinary_link_module.socket,"socket",side_effect=lambda *_:HeldMultiplex(self)):
            self.open()
            m.results.append(dict(kind="delegate",goal="fictional original held work"));self.say()
            def held_current():
                # Observe the actual durable live task under the Host's
                # original lock; a UI milestone can precede the SQLite
                # receipt commit and is not evidence of current authority.
                with self.host.lock:
                    task=self.host._dsh_task
                    return bool(self.tasks and self.host._native_text_brief and
                        "model_step" in self.host._native_text_brief[3] and self.host._independent_root.active is None
                        and delegation.text_current(self.host.assistant,task))
            self.assertTrue(self.pump(held_current))
            old=self.host._dsh_task;peer=self.tasks[0].peer
            m.results.append(dict(kind="stop_candidate",message="fictional explicit current stop"));self.say()
            self.assertTrue(self.pump(lambda:len(self.uploads)>=2)) # actual validated ASR
            self.assertTrue(self.pump(lambda:len(m.inputs)==2 and not delegation.text_current(self.host.assistant,old) and peer.closed.is_set(),1.5))
            self.assertEqual(len(self.tasks),1);self.assertEqual(len(peer.controls),0)
            self.assertTrue(self.c.capture_view()["active"])
            self.assertEqual(m.inputs[-1]["payload"]["task"]["state"],"active")
            self.assertEqual(m.inputs[-1]["payload"]["task"]["goal"],old.goal)
            # New ordinary question stays in the original Root conversation.
            m.results.append(dict(kind="reply",message="fictional after stop"));self.say()
            self.assertTrue(self.pump(lambda:len(m.inputs)==3 and self.host._local_reply is None))
            self.assertEqual(self.host.detail,"fictional after stop")
            self.assertEqual(len(self.tasks),1)
    def test_voice_independent_second_and_targeted_stop_keep_capture_and_primary(self):
        import json
        from .official_desktop_link import _mac
        from .official_ordinary_link import OfficialOrdinaryLink
        class DynamicListener(fixture.HeldAmendListener):
            def bind(inner,path):
                inner.path=Path(path);super().bind(path)
            def accept(inner):
                name=inner.path.name;grant="ordinary-grant.json" if name=="ordinary.sock" else name[:-5]+".json"
                inner.peer=fixture.HeldAmendPeer(json.loads((inner.root/grant).read_bytes()),inner.serial);return inner.peer,None
        class HeldMultiplex(voice_fixture._Multiplex):
            def bind(inner,path):
                if Path(path).name=="speech.sock":inner.inner=voice_fixture.SpeechListener(self.link,self)
                else:
                    inner.inner=DynamicListener(self.root,len(self.tasks)+1,"held");self.tasks.append(inner.inner)
                inner.inner.bind(path)
        m=root_fixture._Model()
        p=self.root/"ordinary-parallel-ready.json"
        p.write_text(json.dumps(dict(kind="ordinary-parallel-ready",proof=_mac(self.link.secret,["kouwen-ordinary-parallel-ready-v1",self.root.name]))));p.chmod(0o600)
        self.assertTrue(self.host.bind_independent_root(m,authorized=lambda:True,authorize_dsh=lambda *_:True,share_recent=True,share_task=True))
        with patch.object(OfficialOrdinaryLink,"available",return_value=True),patch.object(OfficialOrdinaryLink,"_same_peer",side_effect=lambda p:type(p) in (voice_fixture.SpeechPeer,fixture.HeldAmendPeer)),patch.object(self.link,"_same_peer",side_effect=lambda p:type(p) in (voice_fixture.SpeechPeer,fixture.HeldAmendPeer)),patch.object(ordinary_link_module.socket,"socket",side_effect=lambda *_:HeldMultiplex(self)):
            self.open()
            m.results.append(dict(kind="delegate",goal="fictional primary work"));self.say()
            self.assertTrue(self.pump(lambda:self.tasks and self.host._independent_root._active_ordinary() and self.host._independent_root.active is None))
            first=self.host._dsh_task
            m.results.append(dict(kind="independent",goal="fictional other work"));self.say()
            self.assertTrue(self.pump(lambda:len(self.tasks)>=2 and self.tasks[1].peer is not None and self.host._independent_root.parallel.lanes["p1"].events[-1:]==["model_step"]))
            second=self.host._independent_root.parallel.lanes["p1"]
            self.assertEqual(self.tasks[1].peer.arm["speech"]["requestId"],self.uploads[1]["requestId"])
            self.assertNotEqual(self.tasks[0].peer.sid,self.tasks[1].peer.sid)
            m.results.append(dict(kind="stop_parallel",target="p1"));self.say()
            self.assertTrue(self.pump(lambda:second.status=="stopped"))
            self.assertTrue(self.c.capture_view()["active"]);self.assertEqual(len(self.tasks),2)
            self.assertTrue(delegation.text_current(self.host.assistant,first));self.assertFalse(self.tasks[0].peer.closed.is_set())
            self.assertTrue(self.tasks[1].peer.closed.is_set())
