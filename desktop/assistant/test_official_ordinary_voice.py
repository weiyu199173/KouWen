"""Actual original device reader + final receipt over owned synthetic peer only."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import hashlib,json,threading,time

from .official_desktop_link import _json,_mac
from .official_ordinary_link import OfficialOrdinaryLink
from .official_ordinary_voice import OrdinaryVoiceController,OrdinaryVoiceReceipt
from desktop.voice.test_continuous import Driver,wait
from desktop.voice.mic import Capture
from desktop.voice.ordinary_live import OrdinaryMicLease


class Peer:
    def __init__(self,link,case,hold=None):
        self.g=json.loads((link.root/"speech-grant.json").read_bytes())
        self.link,self.case,self.hold=link,case,hold
        self.closed=False
        g=self.g
        self.reply=_json(dict(kind="speech-ready",nonce=g["nonce"],requestId=g["requestId"],protocol="kouwen-speech-v1",
            proof=_mac(link.secret,["kouwen-speech-ready-v1",g["nonce"],g["requestId"],g["epoch"],g["ordinal"],g["audioHash"]])))+b"\n"
    def settimeout(self,t):pass
    def shutdown(self,*args):self.closed=True
    def close(self):self.closed=True
    def recv(self,n):
        if self.hold and not self.reply:self.hold.wait(.03)
        r=self.reply[:n];self.reply=self.reply[n:];return r
    def sendall(self,audio):
        g=self.g
        self.case.assertEqual(hashlib.sha256(audio).hexdigest(),g["audioHash"])
        self.case.assertEqual(len(audio),44+g["frames"]*960)
        self.case.uploads.append(g)
        if self.hold:self.hold.wait(1)
        text=getattr(self.case,"speech_text","虚构句子"+str(len(self.case.uploads)));goal=hashlib.sha256(text.encode()).hexdigest()
        self.reply=_json(dict(kind="speech-final",nonce=g["nonce"],requestId=g["requestId"],frames=g["frames"],
            audioHash=g["audioHash"],goalHash=goal,text=text,
            proof=_mac(self.link.secret,["kouwen-speech-final-v1",g["nonce"],g["requestId"],g["audioHash"],goal])))+b"\n"

class Listener:
    def __init__(self,link,case):self.link,self.case=link,case
    def bind(self,path):Path(path).touch(exist_ok=False)
    def listen(self,n):pass
    def settimeout(self,t):pass
    def close(self):pass
    def shutdown(self,*args):pass
    def accept(self):return Peer(self.link,self.case,self.case.hold),None

class OrdinaryVoiceTest(TestCase):
    def make(self):
        tmp=self.enterContext(TemporaryDirectory());root=Path(tmp)
        link=OfficialOrdinaryLink(root,"ab"*32,object(),fixture=True)
        self.link=link;self.owner=True;self.approved=False;self.hold=None;self.uploads=[];self.accepted=[]
        self.enterContext(patch.object(link,"available",lambda:self.owner))
        self.enterContext(patch.object(link,"_same_peer",lambda p:type(p) is Peer))
        status=root/"speech-provider-status.json"
        status.write_bytes(_json(dict(kind="speech-provider-status",ready=True,
            proof=_mac(link.secret,["kouwen-speech-provider-status-v1",True]))));status.chmod(0o600)
        self.enterContext(patch("desktop.assistant.official_ordinary_voice.socket.socket",side_effect=lambda *a:Listener(link,self)))
        driver=Driver(self,rate=16000,ordered=True)
        def submit(r):
            self.assertIs(type(r),OrdinaryVoiceReceipt)
            self.assertTrue(r.current());self.assertTrue(r.claim());self.assertFalse(r.claim())
            self.accepted.append(r);return True
        c=OrdinaryVoiceController(link,submit_voice=submit,owner_current=lambda:self.owner,native_consent=lambda:self.approved)
        self.addCleanup(lambda:c.shutdown_confirmed(2))
        return c,driver
    def open(self,c,d):
        self.approved=True
        self.assertTrue(c.request_capture(True,c.capture_view()["captureRevision"]))
        self.assertTrue(wait(lambda:c._source._scope is not None))
        for _ in range(32):d.push(d.frame(0))
        self.assertTrue(wait(lambda:c.capture_view()["stage"]=="instruction"))
    def say(self,d,value=3000):
        d.utterance(value=value,voiced=10,quiet=52)
    def test_two_natural_finals_single_open_and_explicit_reopen_reject_old(self):
        c,d=self.make()
        self.assertFalse(c.request_capture(True,1));self.assertEqual(d.device.names(),[])
        self.open(c,d);self.say(d)
        self.assertTrue(wait(lambda:len(self.accepted)==1));first=self.accepted[0]
        self.say(d,3500)
        self.assertTrue(wait(lambda:len(self.accepted)==2));second=self.accepted[1]
        self.assertFalse(first.current());self.assertTrue(second.current())
        self.assertEqual(d.device.names().count("open"),1)
        self.assertEqual(len(self.uploads),2)
        self.assertEqual(self.uploads[0]["epoch"],self.uploads[1]["epoch"])
        self.assertLess(self.uploads[0]["ordinal"],self.uploads[1]["ordinal"])
        r=c.capture_view()["captureRevision"];self.assertTrue(c.request_capture(False,r))
        self.assertTrue(c.join(2));self.assertTrue(c._source.release_known)
        self.assertFalse(second.current());self.assertFalse(c.request_capture(True,r))
        self.assertEqual(d.device.names().count("close"),1)
        self.open(c,d);self.say(d,3800)
        self.assertTrue(wait(lambda:len(self.accepted)==3))
        self.assertGreater(self.accepted[2].reference["epoch"],second.reference["epoch"])
        self.assertFalse(second.current())
        self.assertTrue(c.shutdown_confirmed(2))
        self.assertEqual(d.device.names().count("open"),2)
        self.assertEqual(d.device.names().count("close"),2)
    def test_source_revoke_during_actual_audio_exchange_never_calls_host(self):
        c,d=self.make();self.open(c,d);self.hold=threading.Event()
        self.say(d);self.assertTrue(wait(lambda:len(self.uploads)==1))
        self.assertTrue(c.request_capture(False,c.capture_view()["captureRevision"]))
        self.hold.set();self.assertTrue(c.join(2));self.assertEqual(self.accepted,[])
        self.assertEqual(len(self.uploads),1);self.assertTrue(c._source.release_known)
    def test_pair_withdrawal_retires_idle_recording_and_no_auto_reopen(self):
        c,d=self.make();self.open(c,d);self.owner=False
        # Send only silence; periodic real reader owner recheck must close.
        end=time.monotonic()+1
        while time.monotonic()<end and not c._lease.is_set():
            d.push(d.frame(0));time.sleep(.02)
        self.assertTrue(c.join(2));self.assertTrue(c._source.release_known)
        self.assertEqual(self.uploads,[]);self.assertEqual(d.device.names().count("open"),1)
        self.assertFalse(c.request_capture(True,c.capture_view()["captureRevision"]))
    def test_new_actual_onset_cancels_old_speech_before_admission(self):
        c,d=self.make();self.open(c,d);self.hold=threading.Event()
        self.say(d);self.assertTrue(wait(lambda:len(self.uploads)==1))
        self.say(d,3500)
        self.assertTrue(wait(lambda:c._source._latest==2))
        self.hold.set()
        self.assertTrue(wait(lambda:len(self.accepted)==1))
        self.assertEqual(len(self.uploads),2)
        self.assertEqual(self.accepted[0].ordinal,2)
        self.assertTrue(c.shutdown_confirmed(2))
    def test_unknown_stop_does_not_reactivate_microphone(self):
        c,d=self.make();self.open(c,d)
        c.task_stopped(confirmed=False)
        self.assertTrue(c.join(2));self.assertTrue(c._source.release_known)
        self.assertFalse(c.request_capture(True,c.capture_view()["captureRevision"]))
        self.assertEqual(self.uploads,[])
    def test_untyped_unlimited_capture_never_opens_device(self):
        c,d=self.make()
        with self.assertRaises(ValueError):Capture.start(authorized=True,seconds=None,cancelled=threading.Event())
        self.assertEqual(d.device.names(),[])
