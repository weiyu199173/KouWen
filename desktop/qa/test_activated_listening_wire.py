"""Native persisted scope -> ordered Capture -> signed v2 input fixture."""
from pathlib import Path
from tempfile import TemporaryDirectory
import threading,unittest,socket
from types import SimpleNamespace
from desktop.assistant import official_desktop_speech as speech_module
from desktop.assistant import persistent_interaction_consent as consent_module
from unittest.mock import patch

from desktop.assistant import Assistant
from desktop.assistant.official_desktop_link import OfficialDesktopLink,_mac,_json
from desktop.assistant.persistent_interaction_consent import InteractionScopeStore
from desktop.qa.native_official_companion_text import CompanionHost
from desktop.qa.test_listening_speech_wire import Listener
from desktop.qa.test_persistent_interaction_consent import scope_for
from desktop.voice.mic import Capture
from desktop.voice.test_continuous import Driver,wait


class CaptureGate(unittest.TestCase):
    def test_unbounded_bare_boolean_or_event_cannot_open_device(self):
        with patch("desktop.voice.mic.importlib.import_module") as loader:
            for cancelled in (None,threading.Event(),object()):
                with self.assertRaises(ValueError):
                    Capture.start(authorized=True,seconds=None,cancelled=cancelled)
            loader.assert_not_called()


class ActivatedWire(unittest.TestCase):
    def setUp(self):
        root=Path(self.enterContext(TemporaryDirectory()))
        self.root=root/"pair";self.root.mkdir(mode=0o700)
        self.app=Assistant(root/"profile.sqlite3");self.owner=object();self.scope=scope_for()
        self.link=OfficialDesktopLink(self.root,"a"*64,object(),fixture=True)
        self.h=CompanionHost(self.app,dsh=self.link,dsh_text_only=True)
        self.addCleanup(lambda:self.h.begin_shutdown(wait_for_voice=True))
        status=self.root/"listening-speech-provider-status.json"
        status.write_bytes(_json(dict(kind="listening-speech-provider-status",ready=True,
            proof=_mac(self.link.secret,["kouwen-listening-speech-provider-status-v2",True]))));status.chmod(0o600)
        self.driver=Driver(self,ordered=True)
        self.sent=[];self.admitted=[];self.hold=None;self.corrupt=False;self.peer=None
        self.reviews=[];self.os=True
        self.enterContext(patch.object(self.link,"_same_peer",side_effect=lambda p:p is self.peer and not p.closed))
        self.enterContext(patch.object(speech_module,"socket",SimpleNamespace(
            socket=lambda *_:Listener(self),AF_UNIX=socket.AF_UNIX,
            SOCK_STREAM=socket.SOCK_STREAM,SHUT_RDWR=socket.SHUT_RDWR,timeout=socket.timeout)))
        self.enterContext(patch.object(consent_module,"present_native_interaction_scope",
            side_effect=lambda scope:self.reviews.append(scope) or True))
        self.assertTrue(self.h.bind_activated_listening_fixture(self.owner,
            selected=lambda:self.scope,ready=lambda _:True,os_permission=lambda _:self.os,
            start_capture=lambda **kw:Capture.start(**kw),admit=lambda r:self.admitted.append(r) or True))
    def open(self):
        actions=self.h.native_interaction_actions()
        self.assertTrue(actions["enable"]())
        c=self.h._listening_fixture;src=c._source
        self.assertTrue(wait(lambda:src._scope is not None))
        self.assertEqual(src._deadline,float("inf"))
        self.assertEqual(src._capture._deadline,float("inf"))
        self.assertTrue(src._capture._ordered_direct_only)
        for _ in range(34):self.driver.push(self.driver.frame(0))
        self.assertTrue(wait(lambda:src.diagnostic_view()["quietGatePasses"]==1))
        return c,src
    def say(self):self.driver.utterance(3500,voiced=10,quiet=33)
    def test_private_native_open_two_signed_finals_mute_new_generation_without_review(self):
        self.assertFalse(self.h.command(dict(kind="voice_capture",enabled=True,captureRevision=1)))
        self.assertFalse(self.h.native_interaction_scope_control(object(),"enable"))
        self.assertEqual(self.driver.device.names(),[]);self.assertEqual(self.reviews,[])
        self.assertIsNone(self.h._listening_fixture)
        c,s=self.open()
        self.assertEqual(len(self.reviews),1)
        for i in range(2):
            self.say();self.assertTrue(wait(lambda:len(self.admitted)==i+1))
        self.assertEqual([(g["generation"],g["ordinal"]) for g in self.sent],[(1,1),(1,2)])
        self.assertEqual(self.driver.device.names().count("open"),1)
        self.assertFalse(self.admitted[0].claim(self.owner))
        self.assertTrue(self.h.native_interaction_actions()["mute"]())
        self.assertTrue(s.join(2) and s.release_known is True)
        self.assertTrue(self.h._interaction_consent.status()["authorized"])
        self.assertFalse(self.h._interaction_consent.status()["activationLive"])
        c2,s2=self.open();self.assertIs(c2,c);self.assertIsNot(s2,s)
        self.assertEqual(len(self.reviews),1)
        self.say();self.assertTrue(wait(lambda:len(self.admitted)==3))
        self.assertEqual([(g["generation"],g["ordinal"]) for g in self.sent],[(1,1),(1,2),(2,1)])
        self.assertEqual(self.link.model_posts,0);self.assertIsNone(self.link._voice_receipt);self.assertFalse(self.link.used)
        self.assertTrue(self.h.native_interaction_actions()["revoke"]())
        self.assertTrue(s2.join(2) and s2.release_known is True)
        row=InteractionScopeStore(self.app).observe().row
        self.assertFalse(row.approved)
        self.assertEqual(self.driver.device.names().count("close"),2)
    def test_direct_reader_mutex_contention_does_not_retire_capture_or_reauthorize(self):
        # Production persistent activation -> original driver callback, held
        # reader condition, then real ordered consumer and signed final.
        c,s=self.open();capture=s._capture;seen=s.diagnostic_view()["validFrames"]
        errors=[]
        def feed():
            try:
                for _ in range(3):self.driver.device.feed(self.driver.frame(0))
            except Exception as e:errors.append(type(e).__name__)
        with capture._cond:
            callback=threading.Thread(target=feed);callback.start();callback.join(.25)
            self.assertFalse(callback.is_alive(),"real-time callback must not wait on reader mutex")
            self.assertEqual(errors,[])
            self.assertIsNone(capture.failure_observation())
            self.assertIsNotNone(capture.sequence_boundary(s._scope))
        self.assertTrue(wait(lambda:s.diagnostic_view()["validFrames"]>=seen+3))
        self.assertIsNone(s.reason)
        self.say();self.assertTrue(wait(lambda:len(self.admitted)==1))
        self.assertEqual(len(self.reviews),1)
        self.assertEqual(self.driver.device.names().count("open"),1)
        self.assertTrue(self.h.native_interaction_actions()["mute"]())
        self.assertTrue(s.join(2) and s.release_known is True)

    def test_native_revoke_closes_inflight_signed_socket_and_no_late_host_input(self):
        self.hold=threading.Event();c,s=self.open();self.say()
        self.assertTrue(wait(lambda:len(self.sent)==1))
        self.assertTrue(self.h.native_interaction_actions()["revoke"]())
        self.assertTrue(self.peer.closed)
        self.assertTrue(s.join(2) and s.release_known is True)
        self.assertEqual(self.admitted,[])
        self.assertFalse(self.h._interaction_consent.status()["authorized"])
        self.hold.set();self.hold=None
        c2,s2=self.open();self.assertIs(c2,c);self.assertEqual(len(self.reviews),2)
        self.say();self.assertTrue(wait(lambda:len(self.admitted)==1))
        self.assertEqual(self.admitted[0].generation,2)
    def test_driver_stall_retires_activation_but_not_saved_scope(self):
        c,s=self.open()
        self.assertTrue(wait(lambda:s.reason=="frame_stall",2))
        self.assertTrue(s.join(2) and s.release_known is True)
        status=self.h._interaction_consent.status()
        self.assertTrue(status["authorized"]);self.assertFalse(status["activationLive"])
        c2,s2=self.open();self.assertIs(c2,c);self.assertIsNot(s2,s)
        self.assertEqual(len(self.reviews),1)

    def test_actual_os_scope_change_blocks_active_capture_no_new_review_when_restored(self):
        c,s=self.open()
        self.os=False
        for _ in range(50):self.driver.push(self.driver.frame(0))
        self.assertTrue(wait(lambda:s.reason is not None))
        self.assertTrue(s.join(2) and s.release_known is True)
        self.assertEqual(self.sent,[]);self.assertEqual(self.admitted,[])
        self.assertTrue(self.h._interaction_consent.status()["authorized"])
        self.assertFalse(self.h.native_interaction_actions()["enable"]())
        self.os=True;c2,_=self.open();self.assertIs(c2,c)
        self.assertEqual(len(self.reviews),1)
