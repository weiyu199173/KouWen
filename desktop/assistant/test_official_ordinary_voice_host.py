"""Actual CompanionHost and receipt parsers; owned synthetic device/Unix peer."""
import hashlib,json,time
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from desktop.assistant import Assistant
from desktop.assistant.official_desktop_link import _mac,_json
from desktop.assistant.official_ordinary_link import OfficialOrdinaryLink
from desktop.assistant.test_official_ordinary_link import OrdinaryListener,OrdinaryPeer
from desktop.assistant.test_official_ordinary_voice import Listener as SpeechListener,Peer as SpeechPeer
from desktop.qa.native_official_companion_text import CompanionHost
from desktop.voice.test_continuous import Driver,wait

class _Multiplex:
    def __init__(self,case):self.case=case;self.inner=None
    def bind(self,path):
        if Path(path).name=="speech.sock":
            self.inner=SpeechListener(self.case.link,self.case)
        else:
            self.inner=OrdinaryListener(self.case.root,len(self.case.tasks)+1,"reply")
            self.case.tasks.append(self.inner)
        self.inner.bind(path)
    def __getattr__(self,name):
        return getattr(self.inner,name)

class VoiceHost(TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(TemporaryDirectory()))
        self.link=OfficialOrdinaryLink(self.root,"a"*64,object(),fixture=True)
        self.host=CompanionHost(Assistant(self.root/"fiction.sqlite3"),dsh=self.link,dsh_text_only=True,
            plain_keyboard=True,dsh_project_name="fiction")
        self.addCleanup(lambda:self.host.begin_shutdown(wait_for_voice=True))
        self.tasks=[];self.uploads=[];self.hold=None
        self.enterContext(patch.object(self.link,"available",return_value=True))
        self.enterContext(patch.object(self.link,"_same_peer",side_effect=lambda p:type(p) in (SpeechPeer,OrdinaryPeer)))
        self.enterContext(patch("desktop.assistant.official_ordinary_link.socket.socket",side_effect=lambda *_:_Multiplex(self)))
        status=self.root/"speech-provider-status.json"
        status.write_bytes(_json(dict(kind="speech-provider-status",ready=True,
            proof=_mac(self.link.secret,["kouwen-speech-provider-status-v1",True]))));status.chmod(0o600)
        self.driver=Driver(self,ordered=True)
        self.assertTrue(self.host.bind_ordinary_voice(lambda:True))
        self.c=self.host._ordinary_voice
    def settled(self,n,*,minimum_wait=0.):
        def done():
            with self.host.lock:return len(self.tasks)==n and self.host._local_reply is None and self.host.phase in ("done","error")
        # The synthetic PortAudio device receives frames only when Driver.push
        # is called. Keep feeding real quiet PCM while the keyboard/model task
        # runs, as an open healthy microphone would. Otherwise a slow CI host
        # falsely simulates the product's deliberate device-frame-stall stop.
        start=time.monotonic()
        while time.monotonic()-start<4:
            if done() and time.monotonic()-start>=minimum_wait:break
            if self.c._source is not None and self.c._source.reason is None:
                self.driver.push(self.driver.frame(0))
            time.sleep(.03)
        self.assertTrue(done())
        self.assertEqual(self.host.phase,"done")
    def open(self):
        v=self.host.snapshot(native=True)["voice"]
        self.assertTrue(self.host.command(dict(kind="voice_capture",enabled=True,captureRevision=v["captureRevision"])))
        self.assertTrue(wait(lambda:self.c._source._scope is not None))
        for _ in range(32):self.driver.push(self.driver.frame(0))
        self.assertTrue(wait(lambda:self.host.snapshot(native=True)["voice"]["stage"]=="instruction"))
    def say(self):
        self.driver.utterance(3500,voiced=10,quiet=52)
    def test_same_actual_native_host_free_keyboard_voice_keyboard_voice(self):
        self.assertEqual(self.driver.device.names(),[])
        self.assertTrue(self.host.command(dict(kind="text",text="虚构键盘一")));self.settled(1)
        self.open();self.say();self.settled(2)
        self.assertEqual(self.tasks[1].peer.arm["source"],"voice")
        speech=self.tasks[1].peer.arm["speech"]
        self.assertEqual(speech["requestId"],self.uploads[0]["requestId"])
        self.assertEqual(speech["goalHash"],hashlib.sha256(self.tasks[1].peer.goal.encode()).hexdigest())
        self.assertTrue(self.host.command(dict(kind="text",text="虚构键盘二",newSession=True)));self.settled(3,minimum_wait=1.1)
        self.say();self.settled(4)
        self.assertEqual([x.peer.arm["source"] for x in self.tasks],["text","voice","text","voice"])
        self.assertIsNone(self.tasks[0].peer.arm["speech"]);self.assertIsNone(self.tasks[2].peer.arm["speech"])
        self.assertEqual(len(self.uploads),2)
        self.assertEqual(self.tasks[0].peer.sid,self.tasks[1].peer.sid)
        self.assertEqual(self.tasks[2].peer.sid,self.tasks[3].peer.sid)
        self.assertNotEqual(self.tasks[0].peer.sid,self.tasks[2].peer.sid)
        self.assertEqual(len({t.peer.arm["taskId"] for t in self.tasks}),2)
        self.assertEqual([t.peer.arm["sessionId"] for t in self.tasks],[None,self.tasks[0].peer.sid,None,self.tasks[2].peer.sid])
        self.assertEqual(self.driver.device.names().count("open"),1)
        v=self.host.snapshot(native=True)["voice"]
        self.assertTrue(self.host.command(dict(kind="voice_capture",enabled=False,captureRevision=v["captureRevision"])))
        self.assertTrue(self.c.join(2));self.assertTrue(self.c._source.release_known)
    def test_missing_native_frames_still_retires_and_does_not_admit_old_audio(self):
        self.open()
        self.say();self.settled(1)
        # Intentionally stop feeding fixture PCM to exercise the real guard.
        self.assertTrue(wait(lambda:self.c._source.reason=="frame_stall",2))
        self.assertTrue(self.c.join(2));self.assertTrue(self.c._source.release_known)
        self.assertTrue(self.host.command(dict(kind="text",text="虚构键盘")));self.settled(2)
        self.assertFalse(self.c.capture_view()["active"])
        self.assertEqual(len(self.uploads),1)
        self.assertEqual([x.peer.arm["source"] for x in self.tasks],["voice","text"])
    def test_mic_close_held_raw_return_never_admits_host_task(self):
        import threading
        self.open();self.hold=threading.Event();self.say()
        self.assertTrue(wait(lambda:len(self.uploads)==1))
        v=self.host.snapshot(native=True)["voice"]
        self.assertTrue(self.host.command(dict(kind="voice_capture",enabled=False,captureRevision=v["captureRevision"])))
        self.hold.set();self.assertTrue(self.c.join(2))
        self.assertEqual(self.tasks,[])
        self.assertTrue(self.host.command(dict(kind="text",text="关麦后仍可键盘")));self.settled(1)
        self.assertEqual(self.tasks[0].peer.arm["source"],"text")
