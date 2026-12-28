"""Actual ordered Capture and new signed speech-only wire; local fake socket.

A separate optional Node test invokes the fixed official ASR implementation
against the owned local receiver. No production peer/API/device is used here.
"""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib,json,threading,unittest,socket
from types import SimpleNamespace
from desktop.assistant import official_desktop_speech as speech_module
from unittest.mock import patch

from desktop.assistant.official_desktop_link import OfficialDesktopLink,_mac,_json
from desktop.assistant.official_desktop_speech import OfficialListeningAsrAccess,_LISTENING_FIELDS,_LISTENING_BINDING
from desktop.assistant.ordinary_audio_consent import fixture_listening_approval
from desktop.assistant.continuous_listening import ListeningFixtureController
from desktop.voice.mic import Capture
from desktop.voice.test_continuous import Driver,wait


class Peer:
    def __init__(self,case,grant):
        self.case,self.g=case,grant
        self.closed=False;self.sent=False
        g=self.g;binding=[g[k] for k in _LISTENING_BINDING]
        self.data=_json(dict(kind="speech-ready",nonce=g["nonce"],requestId=g["requestId"],
            generation=g["generation"],epoch=g["epoch"],ordinal=g["ordinal"],protocol="kouwen-listening-speech-v2",
            proof=_mac(case.link.secret,["kouwen-listening-speech-ready-v2",*binding])))+b"\n"
    def settimeout(self,_):pass
    def shutdown(self,*_):self.closed=True
    def close(self):self.closed=True
    def recv(self,_):
        if self.closed:return b""
        if self.sent and self.case.hold is not None:
            while not self.closed and not self.case.hold.wait(.01):pass
        if self.closed:return b""
        result=self.data;self.data=b"";return result
    def sendall(self,wav):
        self.case.assertFalse(self.sent)
        self.sent=True;g=self.g
        self.case.assertEqual(len(wav),44+g["frames"]*960)
        self.case.assertEqual(hashlib.sha256(wav).hexdigest(),g["audioHash"])
        self.case.sent.append(g.copy())
        text="synthetic signed final "+str(len(self.case.sent));goal=hashlib.sha256(text.encode()).hexdigest()
        binding=[g[k] for k in _LISTENING_BINDING]
        self.data=_json(dict(kind="speech-final",nonce=g["nonce"],requestId=g["requestId"],frames=g["frames"],
            generation=g["generation"]+(1 if self.case.corrupt else 0),epoch=g["epoch"],ordinal=g["ordinal"],audioHash=g["audioHash"],
            goalHash=goal,text=text,proof=_mac(self.case.link.secret,["kouwen-listening-speech-final-v2",*binding,goal])))+b"\n"


class Listener:
    def __init__(self,case):self.case=case;self.closed=False
    def bind(self,path):Path(path).touch(exist_ok=False)
    def listen(self,_):pass
    def settimeout(self,_):pass
    def shutdown(self,*_):self.closed=True
    def close(self):self.closed=True
    def accept(self):
        self.case.assertFalse(self.closed)
        g=json.loads((self.case.root/"listening-speech-grant.json").read_text())
        self.case.assertEqual(set(g),set(_LISTENING_FIELDS)|{"mac"})
        self.case.assertEqual(g["mac"],_mac(self.case.link.secret,
            ["kouwen-listening-speech-grant-v2",*(g[k] for k in _LISTENING_FIELDS)]))
        self.case.peer=Peer(self.case,g)
        return self.case.peer,None


class ListeningWire(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(TemporaryDirectory()))
        self.owner=object();self.approval=fixture_listening_approval(self.owner)
        self.link=OfficialDesktopLink(self.root,"a"*64,object(),fixture=True)
        status=self.root/"listening-speech-provider-status.json"
        status.write_bytes(_json(dict(kind="listening-speech-provider-status",ready=True,
            proof=_mac(self.link.secret,["kouwen-listening-speech-provider-status-v2",True]))));status.chmod(0o600)
        self.access=OfficialListeningAsrAccess(self.approval,self.owner,self.link)
        self.assertTrue(self.access.provider_ready())
        self.driver=Driver(self,ordered=True)
        self.sent=[];self.admitted=[];self.hold=None;self.corrupt=False;self.peer=None
        self.enterContext(patch.object(self.link,"_same_peer",side_effect=lambda p:p is self.peer and not p.closed))
        # Driver fixtures temporarily replace importlib.import_module. Patch
        # the already imported module object, not a dotted import or global
        # socket constructor, to keep the test local and deterministic.
        self.enterContext(patch.object(speech_module,"socket",SimpleNamespace(
            socket=lambda *_:Listener(self),AF_UNIX=socket.AF_UNIX,
            SOCK_STREAM=socket.SOCK_STREAM,SHUT_RDWR=socket.SHUT_RDWR,timeout=socket.timeout)))
        def submit(r):
            if not r.claim(self.owner):return False
            self.admitted.append(r);return True
        self.c=ListeningFixtureController(self.approval,self.owner,start_capture=lambda **kw:Capture.start(**kw),
            transcribe=self.access,submit=submit)
        self.addCleanup(self.finish)
    def finish(self):
        if self.hold is not None:self.hold.set()
        self.assertTrue(self.c.shutdown_confirmed())
    def control(self,action):return self.c.control(self.owner,action,self.c.view()["captureRevision"])
    def open(self):
        self.assertTrue(self.control("start"));s=self.c._source
        self.assertTrue(wait(lambda:s._scope is not None))
        for _ in range(34):self.driver.push(self.driver.frame(0))
        self.assertTrue(wait(lambda:s.diagnostic_view()["quietGatePasses"]==1))
        return s
    def say(self):self.driver.utterance(3500,voiced=10,quiet=32)
    def clean_wire(self):
        return not any((self.root/p).exists() for p in ("listening-speech.sock","listening-speech-grant.json","listening-speech-grant.tmp"))
    def test_repeated_complete_after_old_task_spent_and_reset(self):
        s=self.open();self.say();self.assertTrue(wait(lambda:len(self.admitted)==1))
        # The original one-shot task state must not veto or absorb new ASR.
        self.link.used=True;self.link._scope=("synthetic",1);self.link.reset_task("synthetic",1)
        self.assertTrue(self.link._cancel.is_set())
        self.say();self.assertTrue(wait(lambda:len(self.admitted)==2))
        self.assertEqual([(x["generation"],x["ordinal"]) for x in self.sent],[(1,1),(1,2)])
        self.assertEqual(len({x["nonce"] for x in self.sent}),2)
        self.assertEqual(len({x["requestId"] for x in self.sent}),2)
        self.assertIsNone(self.link._voice_receipt);self.assertIsNone(self.link._voice_task_ticket)
        self.assertTrue(self.link.used);self.assertEqual(self.link.model_posts,0)
        self.assertTrue(wait(self.clean_wire))
    def test_tampered_generation_never_accepted_or_replayed(self):
        self.corrupt=True;s=self.open();self.say()
        self.assertTrue(wait(lambda:self.c.view()["incomplete"]=="asr_unconfirmed"))
        self.assertEqual(self.admitted,[]);self.assertEqual(len(self.sent),1)
        self.corrupt=False;self.say();self.assertTrue(wait(lambda:len(self.admitted)==1))
        self.assertEqual(self.admitted[0].ordinal,2)
        self.assertEqual(len(self.sent),2);self.assertTrue(wait(self.clean_wire))
    def test_mute_closes_exact_inflight_peer_and_reopen_new_generation(self):
        self.hold=threading.Event();s=self.open();self.say()
        self.assertTrue(wait(lambda:len(self.sent)==1))
        actual=s._stream_segment
        self.assertIsNotNone(actual)
        self.assertIsNone(self.access(replace(actual,ordinal=actual.ordinal+1),lambda:True))
        self.assertIsNone(self.access(actual,lambda:True)) # one in-flight reservation
        self.assertTrue(self.control("mute"))
        self.assertTrue(self.peer.closed)
        self.assertTrue(s.join(2) and s.release_known is True)
        self.assertTrue(wait(self.clean_wire))
        self.assertEqual(self.admitted,[])
        self.hold.set();self.hold=None
        other=self.open();self.assertIsNot(other,s);self.say()
        self.assertTrue(wait(lambda:len(self.admitted)==1))
        self.assertEqual([(x["generation"],x["ordinal"]) for x in self.sent],[(1,1),(2,1)])
        self.assertEqual(self.admitted[0].generation,2)
        self.assertIsNone(self.access(actual,lambda:True))
        self.assertTrue(wait(self.clean_wire))
