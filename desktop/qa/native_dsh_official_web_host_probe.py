"""Original synthetic direct source/ASR/Host to the SAME official Web runtime.

Two strictly bounded fixture cases: one original accepted text delegation to
a real locked Web Session and a held-model original Stop. No real mic,
provider, screen, input, browser, existing DSH home, or true model credential.
The old natural relay remains the original admission/current capability; its
model wire is NOT used by this explicitly synthetic full-Web receiver.
"""
import argparse,json,os,re,subprocess,sys,time
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event,Lock,Thread
from types import MethodType
from unittest import TestSuite,TextTestRunner
from unittest.mock import patch

from desktop.assistant.dsh import DshGateway,_AGENT_PACKAGE
from desktop.assistant.ordinary_asr import BatchSnapshot,MemoryAsrHTTP,OrdinaryASRFixture
from desktop.assistant.test_ordinary_asr import inspect,reply
from desktop.qa.native_dsh_official_web_probe import _locked_web,_unauthenticated_rejected,_stop_owned
from desktop.qa.test_native_continuous_dsh import sse
from desktop.qa.test_native_ordinary_direct_audio import NativeDirectAudio
from desktop.voice.controller import FOLLOW_SILENT_END
from desktop.voice.test_continuous import wait

GOAL="写一个日落短剧"
ANSWER="虚构模型完整答复"


class ModelReceiver(BaseHTTPRequestHandler):
    def log_message(self,*_):pass
    def do_POST(self):
        srv=self.server
        with srv.lock:
            srv.attempts+=1;first=srv.attempts==1
        try:
            assert first and self.path=="/v1/messages"
            assert self.headers.get("x-api-key")=="offline-fixture"
            assert self.headers.get("Authorization") is None
            n=int(self.headers["Content-Length"]);assert 0<n<=512*1024
            data=json.loads(self.rfile.read(n))
            assert data["model"]=="deepseek-flash" and data["stream"] is True
            assert data["max_tokens"]==1024 and data["thinking"]=={"type":"disabled"}
            # This is the full official Web model's actual fixture request,
            # not the old production relay or an arbitrary forwarding proxy.
            assert any(m.get("role")=="user" and any(
                b.get("type")=="text" and b.get("text")==GOAL
                for b in m.get("content",[]) if type(b) is dict)
                for m in data["messages"] if type(m) is dict)
            cap=srv.access.context(srv.ticket)
            assert cap is not None and cap.scope==srv.scope and cap.goal==GOAL
            srv.entered.set()
            if srv.hold:assert srv.release.wait(10)
            # Original Host/cap independently vetoes late fixture results.
            # Do not trust the Web owner or model to authorize this send.
            cap=srv.access.context(srv.ticket)
            assert cap is not None and cap.scope==srv.scope and cap.goal==GOAL
            raw=sse(text=ANSWER)
            self.send_response(200);self.send_header("Content-Type","text/event-stream")
            self.send_header("Content-Length",str(len(raw)));self.end_headers();self.wfile.write(raw)
            with srv.lock:srv.validated+=1
        except Exception:
            with srv.lock:srv.rejected+=1
            try:self.send_error(403)
            except OSError:pass
        finally:srv.done.set()


class OriginalSourceWeb(NativeDirectAudio):
    node=None;cli=None
    print_entry_url=False

    def prepare(self,*,hold):
        # Original actual synthetic Capture, quiet gate, fake ordinary ASR
        # approval and original Host/cap; unchanged prior narrow fixture.
        self.make(prefix=False)
        self.assertIs(type(self.h.dsh),DshGateway)
        self.assertFalse(self.access.real)
        self.assertEqual(self.access.max_turns,1)
        self.root=Path(self.enterContext(TemporaryDirectory(prefix="kw-host-web-proof-",dir="/dev/shm")))
        for name in ("home","dsh-home","workspace","cache","config","data"):
            (self.root/name).mkdir(mode=0o700)
        self.report_file=self.root/"host-proof.json"
        self.model=self.enterContext(ThreadingHTTPServer(("127.0.0.1",0),ModelReceiver))
        self.model.access=self.access;self.model.ticket=self.model.scope=None
        self.model.attempts=self.model.validated=self.model.rejected=0
        self.model.lock=Lock();self.model.hold=hold
        self.model.entered=Event();self.model.release=Event();self.model.done=Event()
        worker=Thread(target=self.model.serve_forever,kwargs={"poll_interval":.03},daemon=True)
        worker.start();self.addCleanup(lambda:(self.model.release.set(),self.model.shutdown(),worker.join(2)))
        self.launched=[]
        # Restore the actual original _exchange; it performs scope admission,
        # local-current checks, exact progress and returning receipt. Only
        # _start is replaced by the new official Web process connector.
        g=self.h.dsh
        self.enterContext(patch.object(g,"_exchange",new=MethodType(DshGateway._exchange,g)))
        self.enterContext(patch.object(g,"_start",new=self._web_start))
        # On a test assertion/launch failure retire the original capability
        # before releasing any fixture model hold and before tmp deletion.
        self.addCleanup(self._emergency_cleanup)

    def _emergency_cleanup(self):
        self.access.revoke();self.model.release.set()
        self.session.withdraw();self.h.begin_shutdown(wait_for_voice=True)
        self.h.dsh.natural_shutdown_confirmed(3)

    def _web_start(self):
        assert not self.launched
        assert self.access.real is False and self.access.search_allowed is False and self.access.max_turns==1
        launch=self.access.launch_config()
        assert launch["searchAllowed"] is False
        # No Host callback under the original Gateway worker guard. Only the
        # exact already-reserved opaque local ticket's witness is recorded.
        with self.access._lock:
            grant=self.access._active
            assert grant is not None and grant.token==launch["token"] and grant.goal==GOAL
            assert grant.scope[1]==1
            self.model.ticket=grant.token;self.model.scope=grant.scope
        origin=f"http://127.0.0.1:{self.model.server_port}"
        plugin=_AGENT_PACKAGE/"experiments/native-workbench/official-web-host-bridge.mjs"
        guard=_AGENT_PACKAGE/"experiments/native-workbench/official-web-proof-guard.mjs"
        # Only a disposable synthetic Web run; never a product Web preset.
        p=[
            {"id":name,"disabled":True} for name in ("session-title-llm","session-log-deepseek",
             "plugin-package-inventory-deepseek","llm-retry","session-telemetry-otel","desktop-product-telemetry","product-analytics")
        ]+[
            {"id":"web-runtime","config":{"surfaceContext":False,"printUrl":self.print_entry_url,"openBrowser":False}},
            {"id":"llm-deepseek","config":{"baseURL":origin,"apiKeyEnv":"DEEPSEEK_API_KEY","maxTokens":1024,"reasoningEffort":"off"}},
            {"insert":[{"id":"kouwen-official-web-host-bridge-proof","name":plugin.as_uri(),
                "config":{"root":str(self.root),"workspace":str(self.root/"workspace"),"reportFile":str(self.report_file)}}]}]
        patchfile=self.root/"host-qa.patch.yml"
        patchfile.write_text(json.dumps(p),encoding="utf-8");patchfile.chmod(0o600)
        # Two inherited anonymous pipes, no network command route or owner
        # browser credentials. Original Gateway owns only these pipe ends.
        child_in,parent_write=os.pipe();parent_read,child_out=os.pipe()
        proc=None
        try:
            env={"PATH":str(Path(self.node).parent)+os.pathsep+os.defpath,
                "HOME":str(self.root/"home"),"USERPROFILE":str(self.root/"home"),"DSH_HOME":str(self.root/"dsh-home"),
                "TMPDIR":str(self.root),"TMP":str(self.root),"TEMP":str(self.root),
                "XDG_CACHE_HOME":str(self.root/"cache"),"XDG_CONFIG_HOME":str(self.root/"config"),
                "XDG_DATA_HOME":str(self.root/"data"),"DEEPSEEK_API_KEY":"offline-fixture",
                "DEEPSEEK_BASE_URL":origin,"XK_TEAM_TEST_PORT":str(self.model.server_port),
                "XK_OFFICIAL_WEB_PROOF":"1","XK_WEB_HOST_BRIDGE_PROBE":"1",
                "XK_WEB_HOST_IN":str(child_in),"XK_WEB_HOST_OUT":str(child_out),
                "NODE_OPTIONS":"--import="+guard.as_uri(),"DSH_TELEMETRY_DISABLED":"1",
                "DSH_TELEMETRY_MODE":"DISABLED","DSH_PERMISSION_MODE":"read-only"}
            proc=self._launch_web_process([self.node,str(self.cli),"--profile","web","--patch",str(patchfile),
                "--no-open","--host","127.0.0.1","--port","0"],cwd=self.root/"workspace",env=env,
                stdin=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                pass_fds=(child_in,child_out),start_new_session=True)
            os.close(child_in);child_in=-1;os.close(child_out);child_out=-1
            proc.stdin=os.fdopen(parent_write,"wb");parent_write=-1
            proc.stdout=os.fdopen(parent_read,"rb");parent_read=-1
            self.launched.append(proc)
            return proc
        except Exception:
            if proc is not None:_stop_owned(proc)
            raise
        finally:
            for fd in (child_in,parent_write,parent_read,child_out):
                if fd>=0:os.close(fd)

    def _launch_web_process(self,args,**kw):
        # Existing unattended proof never emits or captures owner credentials.
        return subprocess.Popen(args,stdout=subprocess.DEVNULL,**kw)

    def _submit_complete_source(self):
        self.open() # real original quiet gate from scripted PortAudio, no actual mic
        owner,approval,grant,proof=self.owner,self.approval,self.grant,self.proof
        epoch=object()
        def current(token,key):
            return token is proof.token and key is epoch and approval.current(owner,grant) and self.session.view()["awake"]
        def activity_current(activity):
            return current(activity.source,activity.epoch) and self.source.current(proof.token,activity.ordinal)
        def snapshot_current(item):
            r=item.receipt
            return (approval.snapshot_current(owner,grant,r) and activity_current(item.activity) and
                r.ordinal==item.activity.ordinal and r.complete is item.complete and r.pcm is item.pcm and
                r.first_sequence==item.first_sequence and r.last_sequence==item.last_sequence)
        raw=[]
        def receive(request):
            pcm=inspect(request);raw.append(pcm);return reply("owned-final",len(pcm)//960,GOAL)
        batch=OrdinaryASRFixture(MemoryAsrHTTP(receive),owner=owner,source=proof.token,epoch=epoch,
                current=current,activity_current=activity_current,snapshot_current=snapshot_current,
                retire_ingress=lambda:approval.revoke(owner),deadline=proof.deadline,preview=False)
        self.addCleanup(batch.revoke,owner)
        self.assertTrue(batch.start(owner,confirmed=True,awake=True))
        self.frames([0]*7+[3300+i for i in range(45)]+[0]*(FOLLOW_SILENT_END+5))
        final=self.snapshot();self.assertTrue(final.complete)
        activity=batch.begin(owner,final.ordinal,final.first_sequence);self.assertIsNotNone(activity)
        self.assertTrue(batch.submit(owner,BatchSnapshot(activity,True,final.first_sequence,final.last_sequence,final.pcm,final)))
        self.assertIsNone(batch.run_one(owner));candidate=batch.take_final(owner,activity)
        self.assertTrue(batch.candidate_current(owner,candidate))
        self.assertEqual(raw,[final.pcm]);self.assertEqual(candidate.text,GOAL)
        self.assertFalse(self.session.on_final(proof.token,final.ordinal,final.start,final.end,GOAL))
        veto=Event()
        self.assertTrue(self.session._on_ordinary_direct_fixture_final(grant,final,candidate.text,veto=veto))
        self.assertFalse(self.session._on_ordinary_direct_fixture_final(grant,final,candidate.text,veto=veto))
        self.assertTrue(self._wait_source(lambda:self.session.view()["naturalAcceptedTurns"]==1))
        self.assertEqual(self.h._dsh_task.goal,GOAL)
        task=self.h._dsh_task
        self.task=(task.task_id,task.revision)
        self.assertEqual(self.access.report()["bound_turns"],1)

    def _wait_source(self,fn,seconds=17):
        # Keep the already-owned synthetic Driver delivering real software
        # quiet frames while the official Web runtime boots/waits. No device.
        def check():
            if fn():return True
            self.frames([0]);return False
        return wait(check,seconds)

    def _proof(self):
        p=json.loads(self.report_file.read_bytes())
        self.assertEqual((p["taskId"],p["revision"]),self.task)
        self.assertEqual((p["taskId"],p["revision"],p["requestId"]),self.model.scope)
        self.assertRegex(p["sessionId"],r"^session-[0-9a-f]{32}$")
        return p

    def _close_known(self):
        self.assertTrue(self.h.command(dict(kind="voice_capture",enabled=False,
                         captureRevision=self.session.capture_view()["captureRevision"])))
        self.assertTrue(self.session.shutdown_confirmed(3))
        self.assertTrue(self.source.release_known)
        self.h.begin_shutdown(wait_for_voice=True)
        self.assertTrue(self.h.dsh.natural_shutdown_confirmed(3))
        self.assertEqual((self.driver.device.names().count("open"),self.driver.device.names().count("close")),(1,1))
        self.assertEqual(len(self.launched),1)
        self.assertEqual(self.access.report()["messages_attempted"],0)
        self.assertEqual(self.srv.model_calls,[]) # the old relay is NOT the Web fixture wire

    def _completed_proof(self):
        self.assertTrue(self._wait_source(lambda:self.session.view()["naturalReplies"]==1),
                        self.access.termination_diagnostics())
        view=self.session.view();state=self.h.snapshot();p=self._proof()
        self.assertEqual((view["naturalAcceptedTurns"],view["naturalReplies"],view["naturalFailures"]),(1,1,0))
        self.assertEqual((state["dshTask"]["taskId"],state["dshTask"]["revision"]),self.task)
        self.assertEqual(state["replySource"],"dsh_text_reply");self.assertIn(ANSWER,state["detail"])
        self.assertEqual(p["stage"],"completed");self.assertFalse(p["failed"])
        self.assertTrue(all(p[k] is True for k in ("workspaceAttached","officialListed","followOpened",
                        "matchedInput","matchedAnswer","completedTerminal","promptAccepted")))
        self.assertEqual((p["streams"],p["deniedStreams"],p["deniedTools"]),(1,0,0))
        self.assertEqual((self.model.attempts,self.model.validated,self.model.rejected),(1,1,0))
        self.assertTrue(_unauthenticated_rejected(p["origin"]))
        self.assertEqual(self.access.report()["completed_text"],1)
        return p

    def test_original_source_host_one_official_web_session(self):
        self.prepare(hold=False);self._submit_complete_source()
        self._completed_proof()
        self._close_known()
        print(json.dumps(dict(case="same_official_web_session",completeSource=True,hostAccepted=1,
            hostReply=1,sameTaskAndRequest=True,officialListed=True,actualFollowTerminal=True,
            localWebModelAttempts=1,localWebModelValidated=1,oldRelayMessages=0,
            groupInactive=True,sourceReleased=True,realProvider=0,device=0,guiRendered=False)),flush=True)

    def test_exact_host_stop_blocks_held_official_web_model(self):
        self.prepare(hold=True);self._submit_complete_source()
        self.assertTrue(self._wait_source(self.model.entered.is_set))
        self.assertEqual(self.model.attempts,1)
        self.assertTrue(self.h.command(dict(kind="dsh_stop",taskId=self.task[0],revision=self.task[1])))
        self.assertIsNone(self.access.context(self.model.ticket))
        self.model.release.set();self.assertTrue(self.model.done.wait(4))
        self.assertEqual((self.model.attempts,self.model.validated,self.model.rejected),(1,0,1))
        self.assertEqual(self.session.view()["naturalReplies"],0)
        self.assertNotIn(ANSWER,self.h.snapshot()["detail"])
        self._close_known()
        print(json.dumps(dict(case="held_official_web_model_stop",hostAccepted=1,hostReply=0,
            exactLocalVeto=True,localWebModelAttempts=1,localWebModelValidated=0,
            lateRejected=1,oldRelayMessages=0,groupInactive=True,sourceReleased=True,
            realProvider=0,device=0,guiRendered=False)),flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--node-root",required=True,type=Path)
    args=p.parse_args()
    if sys.platform!="linux":return 2
    try:OriginalSourceWeb.node,OriginalSourceWeb.cli=_locked_web(args.node_root)
    except (OSError,ValueError,KeyError,TypeError):
        print(json.dumps(dict(lockedWebAssets=False,realProvider=0,device=0)));return 2
    suite=TestSuite([OriginalSourceWeb("test_original_source_host_one_official_web_session"),
                     OriginalSourceWeb("test_exact_host_stop_blocks_held_official_web_model")])
    result=TextTestRunner(verbosity=1).run(suite)
    return 0 if result.wasSuccessful() and result.testsRun==2 and not result.skipped else 2


if __name__=="__main__":raise SystemExit(main())
