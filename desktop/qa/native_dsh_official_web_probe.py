"""Independent official DSH Web runtime proof with ONE synthetic turn.

Uses the already installed locked official *full* Web profile and frontend,
not a new workbench, SDK child, or another Agent. This QA-only overlay
blocks external traffic/tools/auxiliary model work and uses a fresh private
HOME/workspace and sole self-owned 127 model substitute. It is NOT the
product's full-feature configuration or production session-authority bridge.
No actual credentials, audio, screen, user files, system input, or browser.
"""
from contextlib import ExitStack
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import argparse,json,os,re,signal,subprocess,sys,time
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from desktop.assistant.dsh import _AGENT_PACKAGE, _selected_node, DshGateway
from desktop.qa.test_native_continuous_dsh import sse

GOAL="本机虚构指令：写一句关于日落的话。"
ANSWER="本机合成答复：日落染红天际。"
STAGES=("not_ready","ready","frontend_read","workspace_created","session_created","model_selected",
        "follow_opened","input_accepted","matched_input","matched_answer","completed")
FLAGS=("failed","officialHtml","workspaceAttached","officialListed","followOpened","inputAccepted","matchedInput",
       "matchedAnswer","completedTerminal")
COUNTS=("streams","deniedStreams","deniedTools")
ORIGIN=re.compile(r"http://127\.0\.0\.1:([1-9][0-9]{0,4})\Z")


class Receiver(BaseHTTPRequestHandler):
    def log_message(self,*_):pass
    def do_POST(self):
        srv=self.server;srv.attempts+=1
        try:
            assert srv.attempts==1 and self.path=="/v1/messages"
            assert self.headers.get("x-api-key")=="offline-fixture"
            assert self.headers.get("Authorization") is None
            n=int(self.headers["Content-Length"]);assert 0<n<=512*1024
            data=json.loads(self.rfile.read(n))
            assert data["model"]=="deepseek-flash" and data["stream"] is True
            assert data["max_tokens"]==1024 and data["thinking"]=={"type":"disabled"}
            # Full official Web context is intentionally NOT the old strict
            # voice relay body. No production inputs or history enter this
            # disposable QA; only verify that the real selected synthetic
            # goal actually arrived.
            assert any(m.get("role")=="user" and any(
                b.get("type")=="text" and b.get("text")==GOAL
                for b in m.get("content",[]) if type(b) is dict)
                for m in data["messages"] if type(m) is dict)
            raw=sse(text=ANSWER);srv.validated+=1
            self.send_response(200);self.send_header("Content-Type","text/event-stream")
            self.send_header("Content-Length",str(len(raw)));self.end_headers();self.wfile.write(raw)
        except Exception:
            srv.rejected+=1
            try:self.send_error(409)
            except OSError:pass


def _locked_web(node_root):
    node=_selected_node(node_root)
    lock=json.loads((_AGENT_PACKAGE/"package-lock.json").read_text())["packages"]
    modules=_AGENT_PACKAGE/"node_modules"
    for name in ("dsh-web-app","dsh-web-frontend","dsh-api-session-controller","dsh-api-workspace-controller"):
        path="node_modules/@deepseek-ai/"+name
        p=json.loads((_AGENT_PACKAGE/path/"package.json").read_text())
        if p.get("name")!="@deepseek-ai/"+name or p.get("version")!=lock[path]["version"]:raise ValueError()
    cli=modules/"@deepseek-ai/dsh/lib/bin.js"
    frontend=modules/"@deepseek-ai/dsh-web-frontend/dist/index.html"
    if not cli.is_file() or not frontend.is_file():raise ValueError()
    return node,cli


def _read_report(path):
    try:
        if path.is_symlink() or path.stat().st_size>4096:return None
        r=json.loads(path.read_bytes())
        if (type(r) is not dict or set(r)!={"stage","origin",*FLAGS,*COUNTS}
                or r["stage"] not in STAGES or any(type(r[k]) is not bool for k in FLAGS)
                or any(type(r[k]) is not int or not 0<=r[k]<=256 for k in COUNTS)):return None
        if r["origin"] is not None:
            m=ORIGIN.fullmatch(r["origin"]) if type(r["origin"]) is str else None
            if m is None or int(m[1])>65535:return None
        return r
    except (OSError,ValueError):return None


def _unauthenticated_rejected(origin):
    m=ORIGIN.fullmatch(origin)
    if m is None:return False
    client=HTTPConnection("127.0.0.1",int(m[1]),timeout=3)
    try:
        client.request("GET","/",headers={"Accept":"text/html"})
        with client.getresponse() as reply:
            reply.read(4096)
            # A real HTTP listener must reject an anonymous request for its
            # protected root. The actual HTML read is separate, in-process.
            # No secret launch token, cookie or GUI integration exposed.
            return reply.status==401
    except OSError:return False
    finally:client.close()


def _stop_owned(proc):
    # Observe the retained exact group leader; never signal another process
    # or equate a requested SIGTERM with known release.
    try:
        if os.getpgid(proc.pid)!=proc.pid or os.getsid(proc.pid)!=proc.pid:return False
        if not DshGateway._natural_leader_exited(proc):os.killpg(proc.pid,signal.SIGTERM)
        until=time.monotonic()+3
        while time.monotonic()<until:
            if DshGateway._natural_leader_exited(proc) and not DshGateway._natural_group_live(proc.pid):
                return type(proc.wait(timeout=.1)) is int
            time.sleep(.03)
        if DshGateway._natural_group_live(proc.pid):os.killpg(proc.pid,signal.SIGKILL)
        until=time.monotonic()+2
        while time.monotonic()<until:
            if DshGateway._natural_leader_exited(proc) and not DshGateway._natural_group_live(proc.pid):
                return type(proc.wait(timeout=.1)) is int
            time.sleep(.03)
    except (OSError,ValueError,RuntimeError,subprocess.TimeoutExpired):pass
    return False


def run(node_root):
    if sys.platform!="linux":return 2
    try:node,cli=_locked_web(node_root)
    except (OSError,ValueError,KeyError,TypeError):
        print(json.dumps(dict(lockedWebAssets=False,realProvider=0,device=0)));return 2
    if not hasattr(os,"WNOWAIT") or not Path("/proc/self/stat").is_file():return 2
    with ExitStack() as stack:
        root=Path(stack.enter_context(TemporaryDirectory(prefix="kw-official-web-proof-",dir="/dev/shm")))
        for name in ("home","dsh-home","workspace","cache","config","data"):
            (root/name).mkdir(mode=0o700)
        report=root/"proof.json"
        receiver=stack.enter_context(ThreadingHTTPServer(("127.0.0.1",0),Receiver))
        receiver.attempts=receiver.validated=receiver.rejected=0
        thread=Thread(target=receiver.serve_forever,kwargs={"poll_interval":.03},daemon=True)
        thread.start();stack.callback(lambda:(receiver.shutdown(),thread.join(2)))
        # Every row below is for THIS isolated fixture only. The product
        # must preserve the official full workbench, its real features and
        # updates, while the KouWen connector owns only its selected Session.
        model_origin=f"http://127.0.0.1:{receiver.server_port}"
        plugin=_AGENT_PACKAGE/"experiments/native-workbench/official-web-proof.mjs"
        guard=_AGENT_PACKAGE/"experiments/native-workbench/official-web-proof-guard.mjs"
        patch=[
            {"id":"session-title-llm","disabled":True},
            {"id":"session-log-deepseek","disabled":True},
            {"id":"plugin-package-inventory-deepseek","disabled":True},
            {"id":"llm-retry","disabled":True},
            {"id":"session-telemetry-otel","disabled":True},
            {"id":"desktop-product-telemetry","disabled":True},
            {"id":"product-analytics","disabled":True},
            {"id":"web-runtime","config":{"surfaceContext":False,"printUrl":False,"openBrowser":False}},
            {"id":"llm-deepseek","config":{"baseURL":model_origin,"apiKeyEnv":"DEEPSEEK_API_KEY",
                "maxTokens":1024,"reasoningEffort":"off"}},
            {"insert":[{"id":"kouwen-official-web-proof","name":plugin.as_uri(),
                "config":{"root":str(root),"workspace":str(root/"workspace"),"reportFile":str(report)}}]}
        ]
        patch_file=root/"qa.patch.yml";patch_file.write_text(json.dumps(patch),encoding="utf-8");patch_file.chmod(0o600)
        env={"PATH":str(Path(node).parent)+os.pathsep+os.defpath,
             "HOME":str(root/"home"),"USERPROFILE":str(root/"home"),"DSH_HOME":str(root/"dsh-home"),
             "TMPDIR":str(root),"TEMP":str(root),"TMP":str(root),"XDG_CACHE_HOME":str(root/"cache"),
             "XDG_CONFIG_HOME":str(root/"config"),"XDG_DATA_HOME":str(root/"data"),
             "DEEPSEEK_API_KEY":"offline-fixture","DEEPSEEK_BASE_URL":model_origin,
             "XK_TEAM_TEST_PORT":str(receiver.server_port),"XK_OFFICIAL_WEB_PROOF":"1",
             "NODE_OPTIONS":"--import="+guard.as_uri(),"DSH_TELEMETRY_DISABLED":"1",
             "DSH_TELEMETRY_MODE":"DISABLED","DSH_PERMISSION_MODE":"read-only"}
        proc=subprocess.Popen([node,str(cli),"--profile","web","--patch",str(patch_file),
                              "--no-open","--host","127.0.0.1","--port","0"],
                              cwd=root/"workspace",env=env,stdin=subprocess.DEVNULL,
                              stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
        evidence=None;http_rejected=False;reaped=False
        try:
            deadline=time.monotonic()+30
            while time.monotonic()<deadline and not DshGateway._natural_leader_exited(proc):
                evidence=_read_report(report)
                if evidence and evidence["failed"]:break
                if evidence and evidence["stage"]=="completed":
                    http_rejected=bool(evidence["origin"] and _unauthenticated_rejected(evidence["origin"]))
                    break
                time.sleep(.05)
        finally:
            reaped=_stop_owned(proc)
        evidence=_read_report(report) or evidence
        if evidence:evidence={k:v for k,v in evidence.items() if k!="origin"}
        result=dict(lockedWebAssets=True,officialFrontendRead=bool(evidence and evidence["officialHtml"]),
            officialUnauthenticatedListenerRejected=http_rejected,
            exactOfficialSession=evidence,localModelAttempts=receiver.attempts,
            localModelValidated=receiver.validated,localModelRejected=receiver.rejected,
            ownedGroupInactive=reaped,realProvider=0,device=0,guiRendered=False)
        print(json.dumps(result,ensure_ascii=False,separators=(",",":")),flush=True)
        good=(http_rejected and reaped and evidence and evidence["stage"]=="completed"
              and evidence["failed"] is False and all(evidence[k] is True for k in FLAGS if k!="failed") and evidence["streams"]==1
              and evidence["deniedStreams"]==evidence["deniedTools"]==0
              and receiver.attempts==receiver.validated==1 and receiver.rejected==0)
        return 0 if good else 2


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--node-root",required=True,type=Path)
    args=p.parse_args()
    try:return run(args.node_root)
    except Exception:
        # No raw runtime/SDK logs, credential, device or private path.
        print(json.dumps(dict(probeSetupOrCleanup="unconfirmed",realProvider=0,device=0)));return 2


if __name__=="__main__":raise SystemExit(main())
