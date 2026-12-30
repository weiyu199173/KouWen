"""Real native listening code gates with synthetic driver and signed peer.

No real device, installed AppImage launch, credential or external API.
"""
from dataclasses import replace
from pathlib import Path
import socket
from types import SimpleNamespace
from tempfile import TemporaryDirectory
import contextlib,hashlib,io,json,sys,unittest
from unittest.mock import patch

from desktop.assistant import Assistant
from desktop.assistant.official_desktop_link import OfficialDesktopLink,_mac,_json
from desktop.assistant import official_desktop_speech as speech
from desktop.assistant.persistent_interaction_consent import InteractionReceiver
from desktop.qa.native_official_companion_text import CompanionHost,NativeFirstInputBinding,main
from desktop.qa.test_persistent_interaction_consent import scope_for
from desktop.voice.test_continuous import Driver,wait


class LaunchGate(unittest.TestCase):
    def test_cli_cannot_enable_native_mode_without_trusted_owner_factory(self):
        argv=["preview","--appimage","/does-not-exist.AppImage","--official-dsh-home","/does-not-exist",
              "--confirmed-native-continuous-preview","--assistant-profile","/does-not-exist.sqlite3",
              "--existing-official-app-normally-exited"]
        with patch.object(sys,"argv",argv),patch("desktop.qa.native_official_companion_text._image") as image, \
             patch("desktop.qa.native_official_companion_text.subprocess.Popen") as launch,contextlib.redirect_stderr(io.StringIO()) as e:
            self.assertEqual(main(),2)
            image.assert_not_called();launch.assert_not_called()
            self.assertIn("首决策入口未接通",e.getvalue())
        with self.assertRaises(ValueError):NativeFirstInputBinding(lambda:None,None,lambda _:True,lambda _:True)


class NativePeer:
    def __init__(self,case,g):
        self.case,self.g=case,g;self.closed=False;self.sent=False
        self.domain="kouwen-native-listening-speech"
        self.ids={k:g[k] for k in ("generation","epoch","ordinal","scopeRevision","receiverConfiguration")}
        self.binding=[g[k] for k in speech._NATIVE_LISTENING_BINDING]
        self.data=_json(dict(kind="speech-ready",nonce=g["nonce"],requestId=g["requestId"],
            protocol=self.domain+"-v2",proof=_mac(case.link.secret,[self.domain+"-ready-v2",*self.binding]),**self.ids))+b"\n"
    def recv(self,_):
        if self.closed:return b""
        data=self.data;self.data=b"";return data
    def sendall(self,wav):
        self.case.assertFalse(self.sent);self.sent=True
        g=self.g;self.case.assertEqual(len(wav),44+g["frames"]*960)
        self.case.assertEqual(hashlib.sha256(wav).hexdigest(),g["audioHash"])
        self.case.sent.append(g.copy())
        text="synthetic signed native transcript";goal=hashlib.sha256(text.encode()).hexdigest()
        ids=dict(self.ids)
        if self.case.corrupt:ids["scopeRevision"]+=1
        self.data=_json(dict(kind="speech-final",nonce=g["nonce"],requestId=g["requestId"],
            frames=g["frames"],audioHash=g["audioHash"],goalHash=goal,text=text,
            proof=_mac(self.case.link.secret,[self.domain+"-final-v2",*self.binding,goal]),**ids))+b"\n"
    def settimeout(self,_):pass
    def shutdown(self,*_):self.closed=True
    def close(self):self.closed=True


class NativeListener:
    def __init__(self,case):self.case=case;self.closed=False
    def bind(self,path):Path(path).touch(exist_ok=False)
    def listen(self,_):pass
    def settimeout(self,_):pass
    def shutdown(self,*_):self.closed=True
    def close(self):self.closed=True
    def accept(self):
        g=json.loads((self.case.root/"listening-speech-grant.json").read_text())
        self.case.assertEqual(set(g),set(speech._NATIVE_LISTENING_FIELDS)|{"mac"})
        self.case.assertEqual(g["mac"],_mac(self.case.link.secret,
            ["kouwen-native-listening-speech-grant-v2",*(g[k] for k in speech._NATIVE_LISTENING_FIELDS)]))
        self.case.peer=NativePeer(self.case,g)
        return self.case.peer,None


class NativeModeWire(unittest.TestCase):
    def setUp(self):
        t=Path(self.enterContext(TemporaryDirectory()))
        self.root=t/"pair";self.root.mkdir(mode=0o700)
        self.link=OfficialDesktopLink(self.root,"a"*64,object(),listening_native=True)
        self.h=CompanionHost(Assistant(t/"profile.sqlite3"),dsh=self.link,dsh_text_only=True)
        self.addCleanup(lambda:self.h.begin_shutdown(wait_for_voice=True))
        self.recipient=InteractionReceiver("deepseek-official","https://api.deepseek.com/v1/tools/asr","3"*64)
        self.scope=replace(scope_for(),audio_receiver=self.recipient)
        status=self.root/"native-listening-provider-status.json"
        status.write_bytes(_json(dict(kind="native-listening-provider-status",ready=True,recipient=self.recipient.value(),
            proof=_mac(self.link.secret,["kouwen-native-listening-provider-status-v2",True,
                self.recipient.provider,self.recipient.endpoint,self.recipient.configuration]))))
        status.chmod(0o600)
        self.owner=object();self.ready=False;self.sent=[];self.admitted=[];self.peer=None;self.reviews=[];self.corrupt=False
        self.enterContext(patch.object(self.link,"_same_peer",side_effect=lambda p:p is self.peer and not p.closed))
        self.enterContext(patch.object(speech,"socket",SimpleNamespace(socket=lambda *_:NativeListener(self),
            AF_UNIX=socket.AF_UNIX,SOCK_STREAM=socket.SOCK_STREAM,SHUT_RDWR=socket.SHUT_RDWR,timeout=socket.timeout)))
        from desktop.assistant import persistent_interaction_consent as consent
        self.enterContext(patch.object(consent,"present_native_interaction_scope",side_effect=lambda s:self.reviews.append(s) or True))
        self.driver=Driver(self,ordered=True) # real Capture.start, synthetic PortAudio
        self.hints=[]
        self.binding=NativeFirstInputBinding(selected=lambda:self.scope,ready=lambda _:self.ready,
            os_permission=lambda _:True,admit=lambda r:self.admitted.append(r) or True,
            capture_hint=lambda g,o,a:self.hints.append((g,o,a)))
        self.assertTrue(self.h.bind_activated_listening_native(self.owner,self.binding))
    def open(self):
        self.assertTrue(self.h.native_interaction_actions()["enable"]())
        self.s=self.h._listening_fixture._source
        self.assertTrue(wait(lambda:self.s._scope is not None))
        for _ in range(34):self.driver.push(self.driver.frame(0))
        self.assertTrue(wait(lambda:self.s.diagnostic_view()["quietGatePasses"]==1))
    def say(self):self.driver.utterance(3500,voiced=10,quiet=33)
    def test_lazy_preflight_actual_capture_after_review_and_runtime_ready(self):
        # Primary Host in setUp is unstarted; exercise a separate exact
        # local profile with the same synthetic paired provider/driver.
        h=CompanionHost(Assistant(self.root.parent/"prepared.sqlite3"),dsh=self.link,dsh_text_only=True)
        from desktop.assistant.first_turn_metrics import NativeStartupMetrics
        h._native_startup_metrics=NativeStartupMetrics()
        h._measure_native_first=True
        self.addCleanup(lambda:h.begin_shutdown(wait_for_voice=True))
        owner=object();events=[];release=set()
        def prepare(a):
            events.append("prepare")
            self.assertEqual(len(self.reviews),1)
            self.assertTrue(a.starting_current());self.assertFalse(a.authority_current())
            self.assertEqual(self.driver.device.names(),[]);self.assertEqual(self.sent,[])
            # This fixture substitutes only the original native owner gate.
            # Real Capture.start/ordered arm below must still deliver its
            # own observed callback before the capture sample exists.
            trace=a.startup_trace
            trace.owner_attempt(False);trace.generation_launched();trace.owner_ready()
            self.assertEqual(h._native_startup_metrics.snapshot()["counts"]["captureArmedNew"],0)
            self.ready=True;return True
        def retire(a):events.append("retire preparation");release.add(a);return True
        binding=NativeFirstInputBinding(selected=lambda:self.scope,ready=lambda _:self.ready,
            os_permission=lambda _:True,admit=lambda r:self.admitted.append(r) or True,
            preflight=lambda _:True,prepare=prepare,retire_preparation=retire,
            preparation_released=lambda a:a in release)
        self.assertTrue(h.bind_activated_listening_native(owner,binding))
        self.assertEqual(self.reviews,[]);self.assertEqual(self.driver.device.names(),[])
        self.assertTrue(h.native_interaction_actions()["enable"]())
        self.assertEqual(events,["prepare"])
        a=h._interaction_consent._active
        self.assertFalse(a.starting_current());self.assertTrue(a.authority_current())
        source=h._listening_fixture._source
        self.assertTrue(wait(lambda:source._scope is not None))
        self.assertTrue(wait(lambda:h._native_startup_metrics.snapshot()["counts"]["captureArmedNew"]==1))
        self.assertEqual(h._native_startup_metrics.snapshot()["durations"]["gateReadyToCaptureNew"]["n"],1)
        for _ in range(34):self.driver.push(self.driver.frame(0))
        self.assertTrue(wait(lambda:source.diagnostic_view()["quietGatePasses"]==1))
        self.say();self.assertTrue(wait(lambda:len(self.admitted)==1))
        self.assertTrue(wait(lambda:source.diagnostic_view()["listeningLatency"]["sampleCount"]==1))
        self.assertEqual(source.diagnostic_view()["listeningEndpoint"]["sampleCount"],1)
        self.assertTrue(h.native_interaction_actions()["mute"]())
        self.assertTrue(source.join(2));self.assertEqual(events,["prepare"])
        self.assertEqual(len(self.sent),1);self.assertEqual(self.link.model_posts,0)

    def test_native_vad_hint_is_matching_bounded_capture_metadata_only(self):
        self.ready=True;self.open()
        self.assertEqual(self.hints,[])
        generation=self.h._listening_fixture._approval.activation.generation
        self.say();self.assertTrue(wait(lambda:len(self.admitted)==1 and len(self.hints)==2))
        self.assertEqual(self.hints,[(generation,1,True),(generation,1,False)])
        self.say();self.assertTrue(wait(lambda:len(self.admitted)==2 and len(self.hints)==4))
        self.assertEqual(self.hints[-2:],[(generation,2,True),(generation,2,False)])
        self.assertTrue(self.h.native_interaction_actions()["mute"]())
        self.assertTrue(self.s.join(2))
        self.assertEqual(self.link.model_posts,0)
        self.assertEqual(len(self.hints),4)

    def test_short_incomplete_vad_cue_releases_without_asr_or_mute(self):
        self.ready=True;self.open()
        generation=self.h._listening_fixture._approval.activation.generation
        self.driver.utterance(3500,voiced=1,quiet=33)
        self.assertTrue(wait(lambda:len(self.hints)==2))
        self.assertEqual(self.hints,[(generation,1,True),(generation,1,False)])
        self.assertEqual(self.admitted,[])
        self.say()
        self.assertTrue(wait(lambda:len(self.admitted)==1 and len(self.hints)==4))
        self.assertEqual(self.hints[-2:],[(generation,2,True),(generation,2,False)])
        self.assertTrue(self.h.native_interaction_actions()["mute"]())
        self.assertTrue(self.s.join(2))

    def test_no_ready_or_recipient_mismatch_means_no_review_capture_or_external_admission(self):
        self.assertFalse(self.h.native_interaction_actions()["enable"]())
        self.ready=True
        self.scope=replace(self.scope,audio_receiver=replace(self.recipient,configuration="4"*64))
        self.assertFalse(self.h.native_interaction_actions()["enable"]())
        self.assertEqual(self.reviews,[]);self.assertEqual(self.driver.device.names(),[]);self.assertEqual(self.sent,[])
        self.assertFalse(self.h.command(dict(kind="text",text="legacy D must not run")))
        self.assertFalse(self.link.reserve());self.assertFalse(self.link.can_accept())
        self.assertFalse(self.h.command(dict(kind="voice_capture",enabled=True,captureRevision=1)))
    def test_native_signed_scope_actual_capture_and_exact_ready_owner(self):
        self.ready=True;self.open()
        self.assertTrue(self.h._listening_fixture._approval.real)
        for n in range(2):
            self.say();self.assertTrue(wait(lambda:len(self.admitted)==n+1))
        # Real signed lane, default OFF for detailed timing but not for
        # its essential status/counters or actual complete-utterance ASR.
        self.assertTrue(wait(lambda:self.s.diagnostic_view()["decodeAccepted"]==2))
        diagnostics=self.s.diagnostic_view()
        self.assertEqual(diagnostics["decodeAccepted"],2)
        self.assertNotIn("listeningLatency",diagnostics);self.assertNotIn("listeningEndpoint",diagnostics)
        self.assertIsNone(self.s._stream_timing);self.assertIsNone(self.s._endpoint_timing)
        rev=self.h._interaction_consent._active.revision
        self.assertEqual([g["scopeRevision"] for g in self.sent],[rev,rev])
        self.assertEqual([g["receiverConfiguration"] for g in self.sent],["3"*64]*2)
        self.assertEqual([g["ordinal"] for g in self.sent],[1,2])
        self.assertFalse(self.h.native_listening_fixture_control(self.owner,"mute",1))
        self.assertFalse(self.admitted[0].claim(self.owner));self.assertEqual(self.link.model_posts,0)
        self.assertTrue(self.h.native_interaction_actions()["mute"]())
        self.assertTrue(self.s.join(2) and self.s.release_known is True)
        self.open();self.assertEqual(len(self.reviews),1);self.say()
        self.assertTrue(wait(lambda:len(self.admitted)==3))
        self.assertEqual(self.sent[-1]["generation"],2)
    def test_profile_switch_retires_old_native_capture_without_migrating_grant(self):
        self.ready=True;self.open()
        old_app=self.h.assistant
        with self.h.lock:self.h.assistant=Assistant(self.root.parent/"different.sqlite3")
        for _ in range(50):self.driver.push(self.driver.frame(0))
        self.assertTrue(wait(lambda:self.s.reason is not None))
        self.assertTrue(self.s.join(2));self.assertIs(self.s.release_known,True)
        self.assertEqual(self.sent,[]);self.assertEqual(self.admitted,[])
        self.assertFalse(self.h.native_interaction_actions()["enable"]())
        from desktop.assistant.persistent_interaction_consent import InteractionScopeStore
        self.assertTrue(InteractionScopeStore(old_app).observe().row.approved)
        self.assertIsNone(InteractionScopeStore(self.h.assistant).observe().row)

    def test_native_scope_revision_tampered_never_enters_root(self):
        self.ready=True;self.corrupt=True;self.open();self.say()
        self.assertTrue(wait(lambda:self.h._listening_fixture.view()["incomplete"]=="asr_unconfirmed"))
        self.assertEqual(len(self.sent),1);self.assertEqual(self.admitted,[])
