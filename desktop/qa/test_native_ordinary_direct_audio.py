"""Actual Host mic command -> original direct Capture/VAD -> fake ASR/DSH.

All drivers, PCM, authorization (real=False), receiver text, and private
loopback TLS are synthetic. No user mic, key, provider, screen, input, SDK
network or persisted user audio. Actual original Host/PCM/relay are exercised.
"""
from dataclasses import replace
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event,Thread,Lock
from unittest.mock import patch
import json
import shutil
import ssl
import subprocess
import time
import unittest

from desktop.assistant import Assistant
from desktop.assistant.dsh import DshGateway
from desktop.assistant.natural_dsh import NaturalDshAccess
from desktop.assistant.ordinary_audio_consent import fixture_approval,DirectAudioSourceProof,DirectAudioSnapshot
from desktop.assistant.ordinary_asr import BatchSnapshot,MemoryAsrHTTP,OrdinaryASRFixture
from desktop.assistant.test_ordinary_asr import inspect,reply
from desktop.assistant.public_search_wire import LocalSearchTLS,MODEL_PATH,_dump
from desktop.assistant.test_public_search_wire import wire_body
from desktop.host import Host
from desktop.qa.native_ordinary_direct_audio import prepare_direct_audio_session
from desktop.qa.test_native_continuous_dsh import sse,UPSTREAM_KEY
from desktop.voice.controller import FOLLOW_SILENT_END
from desktop.voice.mic import Capture
from desktop.voice.test_continuous import Driver,wait


class DirectTextUpstream(BaseHTTPRequestHandler):
    """Private synthetic text-only receiver; the old Search test handler
    expects a web_search schema and cannot certify this narrower wire."""
    def log_message(self,*_):pass
    def do_POST(self):
        srv=self.server
        try:
            body=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            assert self.path=="/anthropic/v1/messages" and self.headers.get("x-api-key")==UPSTREAM_KEY
            assert self.headers.get("X-DeepSeek-Harness-Session-ID") is None
            assert body["max_tokens"]==1024 and body["thinking"]=={"type":"disabled"} and body.get("tools",[])==[]
            assert len(body["messages"])==1
            srv.model_calls.append(body["messages"][0]["content"][0]["text"])
            raw=sse(text="虚构模型完整答复")
            self.send_response(200);self.send_header("Content-Type","text/event-stream")
            self.send_header("Content-Length",str(len(raw)));self.end_headers();self.wfile.write(raw)
        except Exception:
            srv.denied+=1;self.send_error(409)


@unittest.skipUnless(shutil.which("openssl"),"owned fake TLS requires openssl")
class NativeDirectAudio(unittest.TestCase):
    def make(self,*,prefix=False,rate=44100):
        path=Path(self.enterContext(TemporaryDirectory()));cert=path/"qa.crt";key=path/"qa.key"
        subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","1","-subj","/CN=127.0.0.1",
                        "-addext","subjectAltName=IP:127.0.0.1","-keyout",str(key),"-out",str(cert)],
                       capture_output=True,check=True,timeout=10)
        self.srv=self.enterContext(ThreadingHTTPServer(("127.0.0.1",0),DirectTextUpstream))
        ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.load_cert_chain(cert,key)
        self.srv.socket=ctx.wrap_socket(self.srv.socket,server_side=True)
        self.srv.model_calls=[];self.srv.search_calls=[];self.srv.denied=0
        self.srv.hold_search=False;self.srv.a_wait=Event();self.srv.a_release=Event()
        self.srv.search_wait=Event();self.srv.search_release=Event()
        t=Thread(target=self.srv.serve_forever,args=(.03,),daemon=True);t.start()
        self.addCleanup(lambda:(self.srv.a_release.set(),self.srv.search_release.set(),self.srv.shutdown(),t.join(2)))
        self.access=self.enterContext(NaturalDshAccess(UPSTREAM_KEY,deadline=time.monotonic()+120,
            fixture=LocalSearchTLS(self.srv.server_port,ssl.create_default_context(cafile=str(cert))),
            search_allowed=False,max_turns=1))
        self.h=Host(Assistant(path/"direct.sqlite3"),
             dsh=DshGateway("offline-fixture",fixture_port=self.access.port,native_text_only=True,natural_access=self.access),
             dsh_text_only=True)
        self.addCleanup(self.h.begin_shutdown)
        def exchange(owner,request_id,content,admit,*,current,on_progress,**kw):
            self.assertTrue(admit());self.assertTrue(current())
            self.access._relay._request(MODEL_PATH,self.access._active.token,_dump(wire_body(content["goal"],grant=False)))
            return "虚构模型完整答复"
        self.enterContext(patch.object(self.h.dsh,"_exchange",side_effect=exchange))
        self.driver=Driver(self,rate=rate,ordered=True);self.driver.device.time=0.
        self.owner=object();self.approval=fixture_approval(self.owner,prefix_allowed=prefix)
        with patch.object(type(self.approval),"real",new_callable=lambda:property(lambda _:True)):
            with self.assertRaises(ValueError):prepare_direct_audio_session(self.h,self.approval,self.owner)
        self.assertEqual(self.driver.device.names(),[])
        self.session,self.source=prepare_direct_audio_session(self.h,self.approval,self.owner)
        self.addCleanup(lambda:(self.session.withdraw(),self.session.join(3),self.source.stop(),self.source.join(3)))
        self.assertEqual(self.driver.device.names(),[])
        self.assertIsNone(self.source.take_ordinary_audio_proof(self.owner))
        self.assertIsNone(self.source._decoder);self.assertIsNone(self.source._decode)
        self.assertIsNone(self.source._detect_wake)

    def frames(self,values):
        for v in values:self.driver.push(self.driver.frame(v),missing=True)

    def open(self):
        self.assertTrue(self.h.command(dict(kind="voice_capture",enabled=True,captureRevision=1)))
        self.assertTrue(wait(lambda:self.session.view()["sourceOpened"] and self.session.view()["awake"]))
        self.assertTrue(self.session.view()["directOrdinaryAudioFixture"])
        self.assertFalse(self.session.view()["kwsReady"])
        self.assertEqual(self.session.view()["acousticWakes"],0)
        self.assertFalse(self.h.command(dict(kind="voice_attention",captureRevision=self.session.capture_view()["captureRevision"])))
        self.assertIsNone(self.source.take_ordinary_audio_proof(self.owner))
        self.frames([3400]*12)
        self.assertTrue(wait(lambda:self.driver.index==self.driver.scheduled))
        self.assertTrue(self.source.diagnostic_view()["gatePending"])
        self.assertEqual(self.source.diagnostic_view()["onsets"],0)
        self.assertIsNone(self.source.take_ordinary_audio_proof(self.owner))
        self.assertIsNone(self.h._dsh_task)
        self.frames([0]*(FOLLOW_SILENT_END+4))
        self.assertTrue(wait(lambda:not self.source.diagnostic_view()["gatePending"]))
        self.assertIsNone(self.source.take_ordinary_audio_proof(object()))
        found=[]
        def take():
            proof=self.source.take_ordinary_audio_proof(self.owner)
            if proof is not None:found.append(proof)
            return bool(found)
        self.assertTrue(wait(take));proof=self.proof=found[0]
        self.assertIs(type(proof),DirectAudioSourceProof)
        self.assertIs(proof.scope,self.source._scope);self.assertIs(proof.token,self.source._token)
        self.assertLessEqual(proof.deadline,time.monotonic()+30.)
        self.assertIsNone(self.source.take_ordinary_audio_proof(self.owner))
        self.assertFalse(self.source.ordinary_audio_proof_current(replace(proof)))
        self.assertIsNone(self.approval.bind_capture(self.owner,replace(proof)))
        self.assertIsNone(self.source.open_fixture_utterances(proof.token,object(),proof.deadline,fixture_only=True))
        self.assertIsNone(self.source.take_ordinary_audio_snapshot(self.owner,proof))
        self.grant=self.approval.bind_capture(self.owner,proof)
        self.assertIsNotNone(self.grant)
        self.assertTrue(self.approval.current(self.owner,self.grant))
        self.assertIsNone(self.approval.bind_capture(self.owner,proof))

    def snapshot(self):
        found=[]
        def take():
            result=self.source.take_ordinary_audio_snapshot(self.owner,self.proof)
            if result is not None:found.append(result)
            return bool(found)
        self.assertTrue(wait(take))
        item=found[0]
        self.assertIs(type(item),DirectAudioSnapshot)
        self.assertTrue(self.approval.snapshot_current(self.owner,self.grant,item))
        self.assertFalse(self.approval.snapshot_current(self.owner,self.grant,replace(item)))
        self.assertGreater(item.first_sequence,self.proof.quiet_floor)
        self.assertGreaterEqual(item.start.sequence,self.proof.quiet_floor)
        self.assertEqual(len(item.pcm),(item.last_sequence-item.first_sequence+1)*960)
        self.assertIsNone(self.source.take_ordinary_audio_snapshot(self.owner,self.proof))
        return item

    def test_one_actual_direct_open_prefix_final_original_dsh_then_close(self):
        self.make(prefix=True);self.open()
        raw=[]
        def receive(request):
            pcm=inspect(request);frames=len(pcm)//960
            raw.append(pcm)
            return reply("owned-"+str(len(raw)),frames,"写一个" if len(raw)==1 else "写一个日落短剧")
        owner,approval,grant,proof=self.owner,self.approval,self.grant,self.proof
        epoch=object()
        def current(token,key):
            return (token is proof.token and key is epoch and approval.current(owner,grant)
                    and self.session.view()["awake"])
        def activity_current(activity):
            return current(activity.source,activity.epoch) and self.source.current(proof.token,activity.ordinal)
        def receipt_current(item):
            r=item.receipt
            return (approval.snapshot_current(owner,grant,r) and activity_current(item.activity)
                    and r.ordinal==item.activity.ordinal and r.complete is item.complete
                    and r.pcm is item.pcm and r.first_sequence==item.first_sequence and r.last_sequence==item.last_sequence)
        batch=OrdinaryASRFixture(MemoryAsrHTTP(receive),owner=owner,source=proof.token,epoch=epoch,
            current=current,activity_current=activity_current,snapshot_current=receipt_current,
            retire_ingress=lambda:approval.revoke(owner),deadline=proof.deadline,preview=True)
        self.addCleanup(lambda:batch.revoke(owner))
        self.assertTrue(batch.start(owner,confirmed=True,awake=True))
        self.assertEqual(raw,[])
        self.frames([0]*7+[3100+i for i in range(37)])
        prefix=self.snapshot();self.assertFalse(prefix.complete)
        self.assertEqual(self.source.diagnostic_view()["decodeStarted"],0)
        activity=batch.begin(owner,prefix.ordinal,prefix.first_sequence)
        self.assertIsNotNone(activity)
        self.assertTrue(batch.submit(owner,BatchSnapshot(activity,False,prefix.first_sequence,prefix.last_sequence,prefix.pcm,prefix)))
        caption=batch.run_one(owner);self.assertTrue(batch.caption_current(owner,caption))
        self.assertEqual(self.srv.model_calls,[]);self.assertIsNone(self.h._dsh_task)
        self.frames([0]*(FOLLOW_SILENT_END+3))
        final=self.snapshot();self.assertTrue(final.complete);self.assertTrue(final.pcm.startswith(prefix.pcm))
        self.assertFalse(approval.snapshot_current(owner,grant,prefix))
        self.assertFalse(batch.caption_current(owner,caption))
        self.assertTrue(batch.submit(owner,BatchSnapshot(activity,True,final.first_sequence,final.last_sequence,final.pcm,final)))
        self.assertIsNone(batch.run_one(owner));candidate=batch.take_final(owner,activity)
        self.assertTrue(batch.candidate_current(owner,candidate))
        self.assertEqual(raw,[prefix.pcm,final.pcm])
        # No generic local final can route direct audio; require its receipt.
        self.assertFalse(self.session.on_final(proof.token,final.ordinal,final.start,final.end,"虚构绕过"))
        self.assertTrue(self.session._on_ordinary_direct_fixture_final(grant,final,candidate.text,veto=Event()))
        self.assertFalse(self.session._on_ordinary_direct_fixture_final(grant,final,candidate.text,veto=Event()))
        def reply_seen():
            if self.session.view()["naturalReplies"]==1:return True
            self.frames([0]);return False
        self.assertTrue(wait(reply_seen,4),dict(status=self.session.view()["status"],
                       failures=self.session.view()["naturalFailures"],reason=self.source.reason,
                       denied=self.srv.denied,models=len(self.srv.model_calls)))
        self.assertEqual(self.h._dsh_task.goal,"写一个日落短剧")
        self.assertEqual((self.access.report()["bound_turns"],self.access.report()["messages_validated"]),(1,1))
        self.assertEqual(len(self.srv.search_calls),0)
        self.assertEqual(len(raw),2)
        self.assertIsNone(self.source._decoder);self.assertEqual(self.source.diagnostic_view()["decodeStarted"],0)
        self.assertTrue(self.h.command(dict(kind="voice_capture",enabled=False,captureRevision=self.session.capture_view()["captureRevision"])))
        self.assertTrue(self.session.shutdown_confirmed(3));self.assertIs(self.source.release_known,True)
        self.assertFalse(approval.current(owner,grant));self.assertFalse(approval.snapshot_current(owner,grant,final))
        self.assertEqual((self.driver.device.names().count("open"),self.driver.device.names().count("close")),(1,1))

    def test_final_only_revoke_immediately_denies_held_snapshot_and_no_retry(self):
        self.make(prefix=False);self.open()
        self.frames([0]*7+[3000]*42)
        self.assertTrue(wait(lambda:self.driver.index==self.driver.scheduled))
        self.assertIsNone(self.source.take_ordinary_audio_snapshot(self.owner,self.proof))
        self.frames([0]*(FOLLOW_SILENT_END+3));final=self.snapshot()
        self.assertTrue(final.complete)
        self.assertTrue(self.approval.revoke(self.owner))
        self.assertFalse(self.approval.snapshot_current(self.owner,self.grant,final))
        self.assertFalse(self.session._on_ordinary_direct_fixture_final(self.grant,final,"旧答",veto=Event()))
        self.assertTrue(self.source.join(2));self.assertIs(self.source.release_known,True)
        self.assertEqual(self.driver.device.names().count("close"),1)
        self.assertIsNone(self.source.start(authorized=True))
        self.assertEqual(self.srv.model_calls,[]);self.assertEqual(self.access.report()["bound_turns"],0)

    def test_second_awake_onset_invalidates_one_completed_scope_no_followup(self):
        self.make(prefix=False);self.open()
        self.frames([0]*7+[3000]*12+[0]*(FOLLOW_SILENT_END+3))
        final=self.snapshot();self.assertTrue(final.complete)
        self.frames([3500]*12)
        self.assertTrue(wait(lambda:not self.approval.current(self.owner,self.grant)))
        self.frames([0]*(FOLLOW_SILENT_END+3))
        self.assertTrue(wait(lambda:self.driver.index==self.driver.scheduled))
        self.assertFalse(self.approval.snapshot_current(self.owner,self.grant,final))
        self.assertIsNone(self.source.take_ordinary_audio_snapshot(self.owner,self.proof))
        self.assertFalse(self.session._on_ordinary_direct_fixture_final(self.grant,final,"旧答",veto=Event()))
        self.assertEqual(self.source.diagnostic_view()["decodeStarted"],0)
        self.assertEqual(self.srv.model_calls,[])

    def test_late_driver_open_after_local_veto_never_starts_and_retires(self):
        self.make()
        retired=[]
        # Exact synthetic reserved key only; ensure local full retirement
        # follows the earlier lock-only veto, without a real ASR adapter.
        self.assertIsNotNone(self.approval.take_key(self.owner,"asr"))
        self.assertTrue(self.approval.register_asr_retire(self.owner,lambda:retired.append(True) or True))
        self.driver.device.open_hook=lambda:self.approval.veto(self.owner)
        self.assertTrue(self.h.command(dict(kind="voice_capture",enabled=True,captureRevision=1)))
        self.assertTrue(self.source.join(2));self.assertIs(self.source.release_known,True)
        self.assertIsNone(self.source.take_ordinary_audio_proof(self.owner))
        self.assertEqual(self.driver.device.names().count("open"),1)
        self.assertEqual(self.driver.device.names().count("start"),0)
        self.assertEqual(self.driver.device.names().count("close"),1)
        self.assertEqual(retired,[True])
        self.assertEqual(self.srv.model_calls,[])

    def test_unknown_driver_close_cannot_reopen_or_advertise_release(self):
        # Isolate the intentionally retained fake process slot, like original
        # mic.test_unconfirmed_close. Never force a real device release.
        self.enterContext(patch.object(Capture,"_active",Lock()))
        self.make();self.open()
        self.frames([0]*7+[3100]*12+[0]*(FOLLOW_SILENT_END+3))
        final=self.snapshot();self.assertTrue(final.complete)
        self.driver.device.fail_close=True
        self.assertTrue(self.h.command(dict(kind="voice_capture",enabled=False,captureRevision=self.session.capture_view()["captureRevision"])))
        self.assertTrue(self.source.join(2));self.assertIs(self.source.release_known,False)
        self.assertFalse(self.session.shutdown_confirmed(1))
        self.assertFalse(self.approval.snapshot_current(self.owner,self.grant,final))
        self.assertTrue(Capture._active.locked())
        self.assertEqual(self.driver.device.names().count("close"),1)
        self.assertIsNone(self.source.start(authorized=True))
        self.assertEqual(self.srv.model_calls,[])

    def test_preopen_revoke_never_opens_or_produces_proof(self):
        self.make();self.assertTrue(self.approval.revoke(self.owner))
        self.assertFalse(self.h.command(dict(kind="voice_capture",enabled=True,captureRevision=1)))
        self.assertEqual(self.driver.device.names(),[])
        self.assertIsNone(self.source._token);self.assertIsNone(self.source.take_ordinary_audio_proof(self.owner))
        self.assertIsNone(self.source.start(authorized=True))
        self.assertEqual(self.srv.model_calls,[])

if __name__=="__main__":unittest.main()
