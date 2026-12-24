"""Actual direct source + actual official guard + original Host, software only.

Both official HTTPSConnection symbols are replaced before any connection;
all actual sockets terminate at owned numeric 127 TLS fixtures. _NATIVE_MINT
below is an explicit synthetic risk witness, not a native user's approval.
PortAudio and all audio/response text/keys are synthetic. No model service,
device, actual account credential, user data, screen, input, or native GUI.
"""
from dataclasses import replace
from http.client import HTTPSConnection as OwnedHTTPSConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event,Thread
from unittest.mock import patch
import shutil
import ssl
import subprocess
import time
import unittest

from desktop.assistant import Assistant
from desktop.assistant.dsh import DshGateway
from desktop.assistant.ordinary_audio_consent import OrdinaryAudioApproval,_NATIVE_MINT,fixture_approval
from desktop.assistant.ordinary_asr_official import OfficialAsrAccess,OFFICIAL_HOST,OFFICIAL_PORT
from desktop.assistant.public_search_wire import MODEL_PATH,_dump
from desktop.assistant.test_public_search_wire import wire_body
from desktop.assistant.test_ordinary_asr import reply
from desktop.assistant import test_ordinary_asr_wire as wire
from desktop.assistant.test_ordinary_asr_official import OfficialReceiver,SYNTHETIC
from desktop.host import Host
from desktop.qa.native_ordinary_direct_audio import prepare_direct_audio_session
from desktop.qa.test_native_ordinary_direct_audio import NativeDirectAudio,DirectTextUpstream
from desktop.voice.test_continuous import Driver,wait
from desktop.voice.controller import FOLLOW_SILENT_END

# Adapt the already-owned model fixture only for the same synthetic new key.
class DirectOfficialModel(DirectTextUpstream):
    def do_POST(self):
        import json
        srv=self.server
        try:
            body=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            assert self.path=="/anthropic/v1/messages" and self.headers.get("x-api-key")==SYNTHETIC
            assert self.headers.get("X-DeepSeek-Harness-Session-ID") is None
            assert body["max_tokens"]==1024 and body["thinking"]=={"type":"disabled"} and body.get("tools",[])==[]
            assert len(body["messages"])==1
            srv.model_calls.append(body["messages"][0]["content"][0]["text"])
            from desktop.qa.test_native_continuous_dsh import sse
            raw=sse(text="合成真实形态文本收件答复")
            self.send_response(200);self.send_header("Content-Type","text/event-stream")
            self.send_header("Content-Length",str(len(raw)));self.end_headers();self.wfile.write(raw)
        except Exception:
            srv.denied+=1;self.send_error(409)


@unittest.skipUnless(shutil.which("openssl"),"owned TLS requires openssl")
class DirectOfficialGate(unittest.TestCase):
    frames=NativeDirectAudio.frames
    snapshot=NativeDirectAudio.snapshot
    def prepare(self,*,prefix=True):
        path=Path(self.enterContext(TemporaryDirectory()));cert=path/"model.crt";key=path/"model.key"
        subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","1","-subj","/CN=127.0.0.1",
                        "-addext","subjectAltName=IP:127.0.0.1","-keyout",str(key),"-out",str(cert)],
                       capture_output=True,check=True,timeout=10)
        self.model=self.enterContext(ThreadingHTTPServer(("127.0.0.1",0),DirectOfficialModel))
        ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.load_cert_chain(cert,key)
        self.model.socket=ctx.wrap_socket(self.model.socket,server_side=True)
        self.model.denied=0;self.model.model_calls=[]
        t=Thread(target=self.model.serve_forever,args=(.03,),daemon=True);t.start()
        self.addCleanup(lambda:(self.model.shutdown(),t.join(2)))
        mctx=ssl.create_default_context(cafile=str(cert))
        self.model_plans=[]
        def model_connect(host,port=None,*,timeout,context,**kwargs):
            self.assertIn(host,("api.deepseek.com",))
            self.assertIn(port,(None,443))
            self.assertTrue(context.check_hostname);self.assertEqual(int(context.verify_mode),2)
            self.model_plans.append(host)
            return OwnedHTTPSConnection("127.0.0.1",self.model.server_port,timeout=timeout,context=mctx)
        self.enterContext(patch("desktop.assistant.public_search_wire.HTTPSConnection",side_effect=model_connect))
        self.owner=object()
        self.approval=OrdinaryAudioApproval(_NATIVE_MINT,self.owner,SYNTHETIC,prefix_allowed=prefix)
        self.access=self.approval.make_dsh_access(self.owner)
        self.assertIsNotNone(self.access);self.assertTrue(self.approval.dsh_current(self.owner,self.access))
        self.enterContext(self.access)
        self.h=Host(Assistant(path/"actual-shaped.sqlite3"),
            dsh=DshGateway("offline-fixture",fixture_port=self.access.port,native_text_only=True,natural_access=self.access),
            dsh_text_only=True)
        self.addCleanup(self.h.begin_shutdown)
        def exchange(owner,request_id,content,admit,*,current,on_progress,**kw):
            self.assertTrue(admit());self.assertTrue(current())
            self.access._relay._request(MODEL_PATH,self.access._active.token,_dump(wire_body(content["goal"],grant=False)))
            return "合成真实形态文本收件答复"
        self.enterContext(patch.object(self.h.dsh,"_exchange",side_effect=exchange))
        def respond(h,n):
            raw=reply("owned-"+str(h.server.calls),n,"写一个" if prefix and h.server.calls==1 else "写一个日落短剧").body
            wire.response(h,n,body=raw)
        with patch.object(wire,"ASRReceiver",OfficialReceiver):
            wire.LoopbackASRWire.server(self,respond)
        self.asr_server=self.srv
        self.asr_plans=[]
        def audio_connect(host,port,*,timeout,context):
            self.assertEqual((host,port),(OFFICIAL_HOST,OFFICIAL_PORT))
            self.assertTrue(context.check_hostname);self.assertEqual(int(context.verify_mode),2)
            self.asr_plans.append((host,port))
            return OwnedHTTPSConnection("127.0.0.1",self.asr_server.server_port,timeout=timeout,context=self.ctx)
        self.enterContext(patch("desktop.assistant.ordinary_asr_official.HTTPSConnection",side_effect=audio_connect))
        self.driver=Driver(self,rate=44100,ordered=True);self.driver.device.time=0.
        with self.assertRaises(ValueError):
            prepare_direct_audio_session(self.h,fixture_approval(object()),object())
        another=OrdinaryAudioApproval(_NATIVE_MINT,object(),SYNTHETIC,prefix_allowed=False)
        with self.assertRaises(ValueError):prepare_direct_audio_session(self.h,another,self.owner)
        self.assertEqual(self.driver.device.names(),[]);self.assertEqual(self.model_plans,[]);self.assertEqual(self.asr_plans,[])
        self.session,self.source=prepare_direct_audio_session(self.h,self.approval,self.owner)
        self.addCleanup(lambda:(self.session.withdraw(),self.session.join(3),self.source.stop(),self.source.join(3)))

    def start(self):
        self.assertEqual(self.driver.device.names(),[])
        self.assertTrue(self.h.command(dict(kind="voice_capture",enabled=True,captureRevision=1)))
        self.assertTrue(wait(lambda:self.session.view()["sourceOpened"] and self.session.view()["awake"]))
        self.assertTrue(self.session.view()["directOrdinaryAudio"])
        self.assertFalse(self.session.view()["kwsReady"])
        self.assertIsNone(self.source._decoder)
        self.frames([3400]*12)
        self.assertTrue(wait(lambda:self.driver.index==self.driver.scheduled))
        self.assertIsNone(self.source.take_ordinary_audio_proof(self.owner));self.assertEqual(self.asr_plans,[])
        self.frames([0]*(FOLLOW_SILENT_END+4))
        self.assertTrue(wait(lambda:not self.source.diagnostic_view()["gatePending"]))
        proof=self.source.take_ordinary_audio_proof(self.owner);self.assertIsNotNone(proof)
        self.proof=proof;self.grant=self.approval.bind_capture(self.owner,proof)
        self.assertIsNotNone(self.grant)
        self.official=OfficialAsrAccess(self.approval,self.owner,self.grant)
        self.addCleanup(self.official.revoke,self.owner)
        self.assertEqual(self.asr_plans,[])

    def test_actual_shaped_source_official_snapshot_partial_then_one_original_host(self):
        self.prepare();self.start()
        self.frames([0]*7+[3100+i for i in range(37)])
        prefix=self.snapshot();self.assertFalse(prefix.complete)
        partial=self.official.send_snapshot(self.owner,prefix);self.assertIsNotNone(partial)
        self.assertTrue(self.session._on_ordinary_direct_partial(self.official,partial,self.grant))
        state=self.session.view();self.assertEqual(state["transcriptKind"],"partial")
        self.assertEqual(state["transcript"],partial.text);self.assertEqual(state["localFinals"],0)
        self.assertIsNone(self.h._dsh_task);self.assertEqual(self.model.model_calls,[])
        self.assertFalse(self.session._on_ordinary_direct_final(self.official,partial,self.grant))
        self.assertFalse(self.session._on_ordinary_direct_partial(self.official,replace(partial),self.grant))
        self.frames([0]*(FOLLOW_SILENT_END+3))
        final=self.snapshot();self.assertTrue(final.complete)
        self.assertIsNone(self.session.view()["transcript"])
        self.assertIsNone(self.official.send_snapshot(self.owner,final))
        receipt=self.official.take_final(self.owner);self.assertIsNotNone(receipt)
        self.assertFalse(self.session._on_ordinary_direct_final(self.official,replace(receipt),self.grant))
        self.assertFalse(self.session._on_ordinary_direct_final(object(),receipt,self.grant))
        self.assertFalse(self.session._on_ordinary_direct_fixture_final(self.grant,final,receipt.text,veto=Event()))
        self.assertFalse(self.session.on_final(self.proof.token,final.ordinal,final.start,final.end,receipt.text))
        self.assertTrue(self.session._on_ordinary_direct_final(self.official,receipt,self.grant))
        self.assertFalse(self.session._on_ordinary_direct_final(self.official,receipt,self.grant))
        self.assertEqual(self.session.view()["localFinals"],1)
        def finished():
            if self.session.view()["naturalReplies"]==1:return True
            self.frames([0]);return False
        self.assertTrue(wait(finished,4),dict(denied=self.model.denied,asr=self.asr_server.calls,model_calls=len(self.model.model_calls)))
        self.assertEqual(self.h._dsh_task.goal,"写一个日落短剧")
        self.assertEqual((self.access.report()["bound_turns"],self.access.report()["messages_validated"]),(1,1))
        self.assertEqual(self.asr_server.received,[prefix.pcm,final.pcm])
        self.assertEqual((len(self.asr_plans),len(self.model_plans)),(2,1))
        self.assertEqual(self.model.denied,0);self.assertEqual(self.asr_server.rejected,0)
        self.assertEqual(self.source.diagnostic_view()["decodeStarted"],0)
        self.assertTrue(self.h.command(dict(kind="voice_capture",enabled=False,captureRevision=self.session.capture_view()["captureRevision"])))
        self.assertTrue(self.session.shutdown_confirmed(3));self.assertIs(self.source.release_known,True)
        self.assertFalse(self.approval.current(self.owner,self.grant));self.assertIsNone(self.official._key)

    def test_actual_local_revoke_after_receipt_before_host_admission(self):
        self.prepare(prefix=False);self.start()
        self.frames([0]*7+[3100]*12+[0]*(FOLLOW_SILENT_END+3))
        final=self.snapshot();self.assertTrue(final.complete)
        self.assertIsNone(self.official.send_snapshot(self.owner,final))
        receipt=self.official.take_final(self.owner);self.assertIsNotNone(receipt)
        # Hold just after the actual provider candidate check. Original
        # Host's exact approval/Event transaction must remain decisive.
        entered,release=Event(),Event()
        real=self.official.candidate_current
        def held(owner,r):
            result=real(owner,r);entered.set();release.wait(2);return result
        accepted=[]
        with patch.object(self.official,"candidate_current",side_effect=held):
            t=Thread(target=lambda:accepted.append(self.session._on_ordinary_direct_final(self.official,receipt,self.grant)),daemon=True)
            t.start();self.assertTrue(entered.wait(1))
            self.assertTrue(self.h.command(dict(kind="voice_capture",enabled=False,captureRevision=self.session.capture_view()["captureRevision"])))
            self.assertTrue(self.session.shutdown_confirmed(3))
            release.set();t.join(1);self.assertFalse(t.is_alive())
        self.assertEqual(accepted,[False])
        self.assertFalse(self.approval.is_current(self.owner))
        self.assertEqual(self.access.report()["bound_turns"],0);self.assertEqual(self.model_plans,[])
        self.assertEqual(self.asr_server.calls,1)

if __name__=="__main__":unittest.main()
