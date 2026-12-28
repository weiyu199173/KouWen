"""Real-shaped new approval -> original direct Capture -> official ASR wire
-> exact original Host/DSH, with *all* actual device and receiver access
substituted. No actual UI, Key, microphone, SDK, external service or input.
The official HTTPS symbols are redirected only in this test to an owned TLS
receiver; native approval/source sounds are synthetic fixtures.
"""
from http.client import HTTPSConnection as OwnedHTTPSConnection
from http.server import BaseHTTPRequestHandler
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

from desktop.assistant import Assistant
from desktop.assistant.dsh import DshGateway
from desktop.assistant.ordinary_audio_consent import OrdinaryAudioApproval,_NATIVE_MINT
from desktop.assistant.ordinary_asr import FixtureRequest
from desktop.assistant.test_ordinary_asr import inspect,reply
from desktop.assistant.test_ordinary_asr_official import SYNTHETIC
from desktop.assistant import test_ordinary_asr_wire as owned
from desktop.assistant.public_search_wire import MODEL_PATH,_dump
from desktop.assistant.test_public_search_wire import stream,wire_body
from desktop.host import Host
from desktop.qa.native_ordinary_cloud_dsh import OrdinaryAudioWorker,_summary,_success
from desktop.voice.controller import FOLLOW_SILENT_END
from desktop.voice.test_continuous import Driver,wait


class PipelineReceiver(BaseHTTPRequestHandler):
    protocol_version="HTTP/1.1"
    def log_message(self,*_):pass
    def do_POST(self):
        self.server.calls+=1
        try:
            if self.path=="/v1/tools/asr":
                assert self.headers["Authorization"]=="Bearer "+SYNTHETIC
                req=FixtureRequest("POST",self.path,(("Authorization","Bearer offline-fixture-asr"),
                    ("Content-Type",self.headers["Content-Type"]),("Content-Length",self.headers["Content-Length"])),
                    self.rfile.read(int(self.headers["Content-Length"])))
                pcm=inspect(req);self.server.received.append(pcm)
                n=len(self.server.received)
                body=reply("owned-"+str(n),len(pcm)//960,
                           "写一个" if n==1 else "写一个日落短剧").body
                ct="application/json"
            elif self.path=="/anthropic/v1/messages":
                assert self.headers["x-api-key"]==SYNTHETIC
                data=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                assert data["tools"]==[] and data["max_tokens"]==1024 and data["thinking"]=={"type":"disabled"}
                goal=data["messages"][0]["content"][0]["text"]
                assert goal=="用户目标\n写一个日落短剧"
                self.server.model_calls.append(goal)
                body=stream(text="合成模型创作：落日的短剧。");ct="text/event-stream"
            else:raise ValueError("unknown endpoint")
            self.send_response(200);self.send_header("Content-Type",ct)
            self.send_header("Content-Length",str(len(body)));self.send_header("Connection","close");self.end_headers()
            self.wfile.write(body)
        except OSError:pass
        except Exception:
            self.server.rejected+=1
            try:self.send_error(409)
            except OSError:pass
        finally:self.close_connection=True


@unittest.skipUnless(shutil.which("openssl"),"owned TLS receiver requires openssl")
class OrdinaryCloudPipeline(unittest.TestCase):
    def exercise(self,profile):
        from desktop.qa.native_ordinary_direct_audio import prepare_direct_audio_session
        # Actual native risk decision is NOT made in this test. The private
        # synthetic shape is necessary to exercise real-only branches with
        # the outgoing socket factory already redirected to the local TLS.
        owner=object();approval=OrdinaryAudioApproval(_NATIVE_MINT,owner,SYNTHETIC,prefix_allowed=True,profile=profile)
        self.addCleanup(approval.revoke,owner)
        with patch.object(owned,"ASRReceiver",PipelineReceiver):
            owned.LoopbackASRWire.server(self)
        self.srv.model_calls=[];plans=[]
        def connection(host,port,*,timeout,context):
            self.assertEqual((host,port),("api.deepseek.com",443));plans.append((host,port))
            return OwnedHTTPSConnection("127.0.0.1",self.srv.server_port,timeout=timeout,context=self.ctx)
        self.enterContext(patch("desktop.assistant.ordinary_asr_official.HTTPSConnection",side_effect=connection))
        self.enterContext(patch("desktop.assistant.public_search_wire.HTTPSConnection",side_effect=connection))
        access=approval.make_dsh_access(owner);self.assertTrue(approval.bind_dsh_access(owner,access))
        self.enterContext(access)
        folder=Path(self.enterContext(TemporaryDirectory()))
        h=Host(Assistant(folder/"state.sqlite3"),
               dsh=DshGateway("offline-fixture",fixture_port=access.port,native_text_only=True,natural_access=access),
               dsh_text_only=True)
        self.addCleanup(h.begin_shutdown)
        def exchange(host_owner,request_id,content,admit,*,current,on_progress,**kw):
            self.assertTrue(admit());self.assertTrue(current())
            access._relay._request(MODEL_PATH,access._active.token,_dump(wire_body(content["goal"],grant=False)))
            return "合成模型创作：落日的短剧。"
        self.enterContext(patch.object(h.dsh,"_exchange",side_effect=exchange))
        driver=Driver(self,rate=44100,ordered=True)
        session,source=prepare_direct_audio_session(h,approval,owner)
        self.addCleanup(lambda:(session.withdraw(),session.join(3),source.join(3)))
        worker=OrdinaryAudioWorker(session,source,approval,owner)
        self.addCleanup(worker.stop)
        ready = source._ordinary_ready
        published = self.enterContext(patch.object(ready, "set", wraps=ready.set))
        waited = self.enterContext(patch.object(ready, "wait", wraps=ready.wait))
        self.assertTrue(worker.start())
        self.assertTrue(wait(lambda: waited.called))
        self.assertFalse(published.called)
        self.assertEqual(driver.device.names(),[]);self.assertEqual(self.srv.calls,0);self.assertEqual(plans,[])
        self.assertTrue(h.command(dict(kind="voice_capture",enabled=True,captureRevision=1)))
        self.assertTrue(wait(lambda:session.view()["sourceOpened"]))
        # Fresh actual receive-order quiet gate; not physical ADC proof.
        for _ in range(FOLLOW_SILENT_END+3):driver.push(driver.frame(0))
        self.assertTrue(wait(lambda:worker.report()["source_proof_bound"]))
        self.assertEqual(self.srv.calls,0);self.assertEqual(access.report()["bound_turns"],0)
        for _ in range(7):driver.push(driver.frame(0))
        for i in range(160 if profile=="long" else 39):driver.push(driver.frame(3300+i))
        self.assertTrue(wait(lambda:session.view().get("transcript")=="写一个"))
        self.assertEqual(len(self.srv.received),1);self.assertEqual(self.srv.model_calls,[])
        self.assertEqual(access.report()["bound_turns"],0)
        if profile=="long":
            # Actual original FIR/VAD, not a guessed raw-frame timestamp.
            # A normal >0.9s pause stays one utterance under the explicit
            # long profile's 50 physically *received quiet frames*.
            for _ in range(39):driver.push(driver.frame(0))
            self.assertTrue(wait(lambda:source.diagnostic_view()["consecutiveQuiet"]>=31))
            d=source.diagnostic_view()
            self.assertLess(d["consecutiveQuiet"],50);self.assertEqual((d["onsets"],d["segments"]),(1,0))
            self.assertEqual(self.srv.model_calls,[]);self.assertEqual(access.report()["bound_turns"],0)
            for i in range(199):driver.push(driver.frame(3900-i))
        for _ in range((50 if profile=="long" else FOLLOW_SILENT_END)+5):driver.push(driver.frame(0))
        self.assertTrue(wait(lambda:session.view()["naturalReplies"]==1,5),worker.report())
        self.assertEqual(session.view()["naturalAcceptedTurns"],1)
        # Proof, prefix and final wake the same worker. Stop has not run.
        self.assertGreaterEqual(published.call_count, 3)
        self.assertEqual(h._dsh_task.goal,"写一个日落短剧")
        self.assertEqual(h.snapshot()["replySource"],"dsh_text_reply")
        self.assertEqual(len(self.srv.received),2)
        self.assertTrue(self.srv.received[1].startswith(self.srv.received[0]))
        if profile=="long":
            self.assertEqual(len(self.srv.received[0]),34*960)
            self.assertGreater(len(self.srv.received[1]),245*960)
            self.assertLessEqual(len(self.srv.received[1]),666*960)
            d=source.diagnostic_view()
            self.assertEqual((d["onsets"],d["segments"]),(1,1))
            self.assertEqual(d["hardFinalQuietFrames"],50)
            # The new same-task handoff physically stopped the actual
            # synthetic stream before the first model request; later frames
            # are not read at all (the old test expected discarded reads).
            self.assertTrue(source.join(1));self.assertIs(source.release_known,True)
            self.assertEqual(source.reason,"complete_released")
            self.assertFalse(session.view()["listening"])
            before=driver.index
            for _ in range(10):driver.push(driver.frame(3600))
            self.assertTrue(source.join(1));self.assertEqual(driver.index,before)
            self.assertEqual(source.diagnostic_view()["onsets"],1)
            self.assertEqual(access.report()["bound_turns"],1)
        self.assertEqual(self.srv.model_calls,["用户目标\n写一个日落短剧"])
        self.assertEqual(self.srv.rejected,0)
        self.assertEqual(plans,[("api.deepseek.com",443)]*3)
        self.assertEqual(source.diagnostic_view()["decodeStarted"],0)
        self.assertFalse(session.view()["controlAuthorized"])
        self.assertTrue(h.command(dict(kind="voice_capture",enabled=False,captureRevision=session.capture_view()["captureRevision"])))
        h.begin_shutdown(wait_for_voice=True)
        joined=session.shutdown_confirmed(3);groups=h.dsh.natural_shutdown_confirmed(3);worker_joined=worker.stop(3)
        self.assertEqual((driver.device.names().count("open"),driver.device.names().count("close")),(1,1))
        summary=_summary(access,session,source,worker,returned=True,joined=joined,groups_reaped=groups,worker_joined=worker_joined)
        self.assertTrue(_success(summary),summary)
        self.assertEqual(summary["raw_audio_post_attempts"],2)
        times=summary["audio"]["worker_stage_elapsed_ms"]
        observed=[times[k] for k in ("proof_taken","proof_bound","prefix_taken","prefix_returned",
                    "prefix_caption","final_taken","final_returned","host_handoff","host_accepted","exit")]
        self.assertTrue(all(type(v) is int and 0<=v<=180000 for v in observed))
        self.assertEqual(observed,sorted(observed));self.assertIsNone(times["failure"])
        self.assertEqual(summary["audio"]["worker_exit_reason"],"host_handed")
        self.assertGreater(summary["local_source_diagnostic"]["validFrames"],0)
        self.assertEqual(summary["local_source_diagnostic"]["segments"],1)
        self.assertEqual(summary["host_feedback_kind"],"reply")
        self.assertGreaterEqual(summary["host_feedback_elapsed_ms"],times["host_handoff"])
        if profile=="long":
            self.assertEqual(summary["audio"]["profile"],"long")
            self.assertEqual(summary["audio"]["capture_seconds"],60)
            self.assertLessEqual(summary["audio"]["asr"]["roundedUploadSeconds"],22)
            self.assertEqual(summary["local_source_diagnostic"]["hardFinalQuietFrames"],50)

        self.assertNotIn(SYNTHETIC,repr(summary))

    def test_actual_original_direct_source_to_exact_real_shaped_host_and_bounded_close(self):
        self.exercise("short")

    def test_long_natural_sentence_across_pause_auto_final_and_original_dsh_feedback(self):
        self.exercise("long")
