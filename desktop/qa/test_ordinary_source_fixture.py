"""Actual original Capture/FIR/VAD/snapshot/Host, all providers and device fake.

Original one Host, one ordered Capture, actual retained waveform and marks.
The PortAudio driver, wake recognizer, ASR HTTP receiver and DSH response are
explicit fixtures. Private synthetic TLS only for the existing DSH relay;
no external audio send, real model/SDK, GUI, screen, input, user records.
"""
from http.server import ThreadingHTTPServer
from pathlib import Path
import shutil
import ssl
import subprocess
from tempfile import TemporaryDirectory
from threading import Event,Thread
from unittest.mock import patch
import time
import unittest

from desktop.assistant import Assistant
from desktop.assistant.continuous_voice import ContinuousFixtureSession
from desktop.assistant.dsh import DshGateway
from desktop.assistant.natural_dsh import NaturalDshAccess
from desktop.assistant.ordinary_asr import MemoryAsrHTTP
from desktop.assistant.ordinary_source_fixture import OrdinarySourceFixture
from desktop.assistant.public_search_wire import LocalSearchTLS,MODEL_PATH,_dump
from desktop.assistant.test_ordinary_asr import inspect,reply
from desktop.assistant.test_public_search_wire import wire_body
from desktop.host import Host
from desktop.qa.test_native_continuous_dsh import PublicUpstream,UPSTREAM_KEY
from desktop.voice.continuous import ContinuousSpeechSource
from desktop.voice.controller import FOLLOW_SILENT_END
from desktop.voice.kws_policy import AcousticWake
from desktop.voice.test_continuous import Driver,wait


@unittest.skipUnless(shutil.which("openssl"),"owned synthetic TLS requires openssl")
class NativeOrdinarySource(unittest.TestCase):
    def make(self,receiver,*,rate=44100):
        path=Path(self.enterContext(TemporaryDirectory()));cert=path/"qa.crt";key=path/"qa.key"
        subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","1","-subj","/CN=127.0.0.1",
            "-addext","subjectAltName=IP:127.0.0.1","-keyout",str(key),"-out",str(cert)],
            capture_output=True,check=True,timeout=10)
        self.srv=self.enterContext(ThreadingHTTPServer(("127.0.0.1",0),PublicUpstream))
        ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.load_cert_chain(cert,key)
        self.srv.socket=ctx.wrap_socket(self.srv.socket,server_side=True)
        self.srv.model_calls=[];self.srv.search_calls=[];self.srv.denied=0
        self.srv.hold_search=False;self.srv.a_wait=Event();self.srv.a_release=Event()
        self.srv.search_wait=Event();self.srv.search_release=Event()
        thread=Thread(target=self.srv.serve_forever,args=(.03,),daemon=True);thread.start()
        self.addCleanup(lambda:(self.srv.a_release.set(),self.srv.search_release.set(),self.srv.shutdown(),thread.join(2)))
        self.access=self.enterContext(NaturalDshAccess(UPSTREAM_KEY,deadline=time.monotonic()+120,
            fixture=LocalSearchTLS(self.srv.server_port,ssl.create_default_context(cafile=str(cert))),
            search_allowed=True,max_turns=3))
        self.h=Host(Assistant(path/"ordinary.sqlite3"),
              dsh=DshGateway("offline-fixture",fixture_port=self.access.port,native_text_only=True,natural_access=self.access),
              dsh_text_only=True)
        self.addCleanup(self.h.begin_shutdown)
        def exchange(owner,request_id,content,admit,*,current,on_progress,**kw):
            self.assertTrue(admit());self.assertTrue(current())
            self.access._relay._request(MODEL_PATH,self.access._active.token,_dump(wire_body(content["goal"])))
            return "合成模型创作：落日的短剧。"
        self.enterContext(patch.object(self.h.dsh,"_exchange",side_effect=exchange))
        self.driver=Driver(self,rate=rate,ordered=True)
        self.decodes=[]
        self.session=ContinuousFixtureSession(self.h,mode="chat",authorized=True,decide=None,
            allows=lambda mode,kind,text,task:mode=="chat" and kind=="chat",
            source_current=lambda token,u:self.source.current(token,u),
            ordered_scope_current=lambda token,scope:self.source.ordered_scope_current(token,scope),
            start_source=lambda deadline:self.source.start(authorized=True,seconds=90,deadline=deadline),
            stop_source=lambda:self.source.stop(),join_source=lambda timeout:self.source.join(timeout),
            release_known=lambda:self.source.release_known,standby_source=lambda t:self.source.standby(t),
            idle_standby_source=lambda t,guard:self.source.standby_if(t,guard),idle_seconds=5.,
            evidence="ordered_pcm",kws_ready=True,natural_dsh=True,capture_seconds=90)
        s=self.session
        self.source=ContinuousSpeechSource(decode=lambda pcm:self.decodes.append(len(pcm)) or "你好叩问",
            on_open=s.on_open,on_onset=s.on_onset,on_wake=s.on_wake,on_final=s.on_final,
            on_incomplete=s.on_incomplete,on_retire=s.on_retire,
            detect_wake=lambda _:AcousticWake("你好叩问",.1,.6,1.),
            read_mode="ordered_pcm",chat_only=True,diagnostics=True,local_wake_preview=True)
        self.addCleanup(lambda:(s.withdraw(),s.join(3),self.source.stop(),self.source.join(3)))
        self.assertTrue(self.h.command(dict(kind="voice_capture",enabled=True,captureRevision=1)))
        self.assertTrue(wait(lambda:s.view()["sourceOpened"]))
        self.token=self.source._token;self.deadline=self.source._deadline
        self.http=MemoryAsrHTTP(receiver)
        with self.assertRaises(ValueError):
            OrdinarySourceFixture(self.source,self.token,s,self.http,fixture_only=True,deadline=self.deadline)
        self.frames([0]*FOLLOW_SILENT_END)
        self.assertTrue(wait(lambda:not self.source.diagnostic_view()["gatePending"]))
        self.driver.utterance(voiced=9)
        self.assertTrue(wait(lambda:s.view()["targetWakes"]==1 and self.source._fixture_attention_confirmed))
        self.assertEqual(len(self.decodes),1)
        self.assertIsNone(self.h._dsh_task);self.assertEqual(self.srv.model_calls,[])

    def frames(self,values):
        for v in values:self.driver.push(self.driver.frame(v))

    def bind(self,preview):
        # No fake snapshot may become a real provider pipeline. Verify
        # explicit refusal with the actual gateway ownership fact changed,
        # then restore our private owned fixture before creating the bridge.
        with patch.object(self.access,"real",True):
            with self.assertRaises(ValueError):
                OrdinarySourceFixture(self.source,self.token,self.session,self.http,
                                      fixture_only=True,deadline=self.deadline,preview=preview)
        b=OrdinarySourceFixture(self.source,self.token,self.session,self.http,
                                fixture_only=True,deadline=self.deadline,preview=preview)
        self.addCleanup(b.revoke)
        return b

    def assert_reply(self):
        self.assertTrue(wait(lambda:self.session.view()["naturalReplies"]==1,4))
        self.assertEqual(self.h._dsh_task.goal,"写一个日落短剧")
        self.assertEqual(self.h._dsh_task.revision,1)
        self.assertEqual(self.h.snapshot()["replySource"],"dsh_text_reply")
        self.assertEqual((self.access.report()["bound_turns"],self.access.report()["messages_validated"]),(1,1))
        self.assertEqual((len(self.srv.model_calls),len(self.srv.search_calls),self.srv.denied),(1,0,0))
        self.assertEqual(len(self.decodes),1) # local standby recognizer only
        self.assertIsNone(self.h._pet_preview._platform)
        self.assertFalse(self.session.view()["controlAuthorized"])

    def test_original_fir_snapshot_prefix_final_exact_wav_to_same_host(self):
        received=[]
        def receiver(request):
            p=inspect(request);received.append(p)
            return reply("owned-"+str(len(received)),len(p)//960,"写一个" if len(received)==1 else "写一个日落短剧")
        self.make(receiver)
        b=self.bind(True)
        self.frames([0]*8+[3000+i for i in range(38)])
        self.assertTrue(wait(b.poll_snapshot));prefix=b._latest.receipt
        self.assertFalse(prefix.complete);self.assertIs(prefix.source,self.token)
        self.assertIs(prefix.pcm,b._latest.pcm)
        c=b.run_one();self.assertFalse(c.final);self.assertTrue(b.caption_current(c))
        self.assertFalse(b.deliver_final());self.assertEqual(self.srv.model_calls,[])
        self.frames([0]*(FOLLOW_SILENT_END+3))
        self.assertTrue(wait(b.poll_snapshot));f=b._latest.receipt
        self.assertTrue(f.complete);self.assertEqual(f.ordinal,prefix.ordinal)
        self.assertEqual(f.start,prefix.start);self.assertTrue(f.pcm.startswith(prefix.pcm))
        self.assertFalse(b.caption_current(c))
        self.assertIsNone(b.run_one());self.assertEqual(received,[prefix.pcm,f.pcm])
        self.assertEqual(self.access.report()["bound_turns"],0);self.assertEqual(self.srv.model_calls,[])
        self.assertTrue(b.deliver_final());self.assertFalse(b.deliver_final())
        self.assert_reply()
        self.assertEqual((b.report()["attempts"],b.report()["validated"],b.report()["completeCandidates"]),(2,2,1))
        self.assertTrue(self.h.command(dict(kind="voice_capture",enabled=False,captureRevision=self.session.capture_view()["captureRevision"])))
        self.assertTrue(self.session.shutdown_confirmed(3));self.assertTrue(self.source.release_known)
        self.assertEqual((self.driver.device.names().count("open"),self.driver.device.names().count("close")),(1,1))
        self.assertFalse(b.deliver_final())

    def test_new_real_onset_vetoes_held_old_complete_reply(self):
        entered,release=Event(),Event();received=[]
        def receiver(request):
            pcm=inspect(request);received.append(pcm)
            if len(received)==1:
                entered.set()
                if not release.wait(3):raise TimeoutError
            return reply("owned-"+str(len(received)),len(pcm)//960,
                         "旧句不应提交" if len(received)==1 else "写一个日落短剧")
        self.make(receiver,rate=16000);b=self.bind(False)
        self.frames([0]*8+[3100]*12+[0]*(FOLLOW_SILENT_END+2))
        self.assertTrue(wait(b.poll_snapshot));old=b._latest.receipt
        self.assertTrue(old.complete)
        worker=Thread(target=b.run_one,daemon=True);worker.start();self.addCleanup(release.set)
        self.assertTrue(entered.wait(1))
        self.frames([0]*6+[3800]*16+[0]*(FOLLOW_SILENT_END+2))
        self.assertTrue(wait(lambda:not self.source.current(self.token,old.ordinal)))
        self.assertTrue(wait(b.poll_snapshot));current=b._latest.receipt
        self.assertTrue(current.complete);self.assertGreater(current.ordinal,old.ordinal)
        release.set();worker.join(3);self.assertFalse(worker.is_alive())
        self.assertFalse(b.deliver_final());self.assertEqual(self.srv.model_calls,[])
        self.assertEqual(b.report()["discardedReplies"],1)
        self.assertIsNone(b.run_one());self.assertEqual(received,[old.pcm,current.pcm])
        self.assertTrue(b.deliver_final());self.assert_reply()
        self.assertEqual((b.report()["attempts"],b.report()["validated"],b.report()["completeCandidates"]),(2,2,1))

    def prepare_held_final(self):
        received=[]
        def receiver(request):
            pcm=inspect(request);received.append(pcm)
            return reply("owned",len(pcm)//960,"写一个日落短剧")
        self.make(receiver,rate=16000);b=self.bind(False)
        self.frames([0]*8+[3100]*12+[0]*(FOLLOW_SILENT_END+2))
        self.assertTrue(wait(b.poll_snapshot));self.assertTrue(b._latest.receipt.complete)
        self.assertIsNone(b.run_one());self.assertEqual(len(received),1)
        self.assertEqual(self.access.report()["bound_turns"],0)
        return b

    def test_revoke_between_valid_candidate_and_original_host_accept(self):
        b=self.prepare_held_final()
        after_check,release=Event(),Event();results=[]
        original=b._batch.candidate_current
        def hold(owner,candidate):
            accepted=original(owner,candidate)
            after_check.set()
            if not release.wait(3):raise TimeoutError
            return accepted
        self.enterContext(patch.object(b._batch,"candidate_current",side_effect=hold))
        delivery=Thread(target=lambda:results.append(b.deliver_final()),daemon=True)
        delivery.start();self.addCleanup(release.set);self.assertTrue(after_check.wait(1))
        retire=Thread(target=b.revoke,daemon=True);retire.start()
        self.assertTrue(wait(lambda:b.report()["retired"] and b.report()["ingressRetireKnown"] is True))
        self.assertTrue(self.source.current(self.token,b._latest.receipt.ordinal))
        release.set();delivery.join(3);retire.join(3)
        self.assertFalse(delivery.is_alive());self.assertFalse(retire.is_alive())
        self.assertEqual(results,[False])
        self.assertIsNone(self.h._dsh_task);self.assertEqual(self.access.report()["bound_turns"],0)
        self.assertEqual(self.srv.model_calls,[])
        self.assertFalse(b.deliver_final())

    def test_revoke_after_local_final_queued_before_original_task_admission(self):
        b=self.prepare_held_final()
        # Exact original worker blocked at its existing Host mutex, not at
        # a fabricated DSH callback. The local accepted final is retained as
        # a consumed receipt, but the same turn's guard prevents wire.
        with self.h.lock:
            self.assertTrue(b.deliver_final())
            self.assertTrue(b.revoke())
            with self.session._lock:
                turn=self.session._turn
                self.assertIsNotNone(turn.final)
                self.assertFalse(self.session._valid_locked(self.token,turn))
            self.assertIsNone(self.h._dsh_task)
        # Original worker wakes/tries its own guard and never sends.
        self.assertTrue(wait(lambda:self.session._turn.consumed or self.session.view()["status"]=="pause_unconfirmed"))
        self.assertEqual(self.access.report()["bound_turns"],0)
        self.assertEqual(self.srv.model_calls,[])
        self.assertIsNone(self.h._dsh_task)

    def test_original_capture_withdrawal_before_receipt_delivery(self):
        b=self.prepare_held_final()
        self.assertTrue(self.h.command(dict(kind="voice_capture",enabled=False,captureRevision=self.session.capture_view()["captureRevision"])))
        self.assertTrue(self.session.shutdown_confirmed(3));self.assertTrue(self.source.release_known)
        self.assertFalse(b.deliver_final());self.assertEqual(self.access.report()["bound_turns"],0)
        self.assertEqual(self.srv.model_calls,[]);self.assertIsNone(self.h._dsh_task)
