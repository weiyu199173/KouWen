"""One-shot no-device probe of the actual locked native DSH text worker.

NO real key, Host history, microphone, files tool or Internet provider.
The native-shaped Python relay's HTTPS factory is forcibly replaced by a
self-owned numeric loopback TLS receiver, using only a synthetic placeholder.
The original SDK process is NOT substituted; it must pass the original
private Node model/search loopback guard. This is application-layer guarding,
not an OS sandbox. A separate synthetic search-enabled baseline returns
only text, never makes a Search request. Each profile runs exactly once.
"""
import argparse
from contextlib import ExitStack
from http.client import HTTPSConnection as OwnedHTTPSConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import socket
import ssl
import subprocess
from tempfile import TemporaryDirectory
from threading import Event, Thread
import time
from unittest.mock import patch

from desktop.assistant.dsh import DshGateway, DshTurnFailure, _selected_node
from desktop.assistant.natural_dsh import NaturalDshAccess
from desktop.assistant import public_search_wire as wire
from desktop.qa.test_native_continuous_dsh import sse

SYNTHETIC = "unit-test-official-placeholder-not-a-credential"
GOAL = "写一个日落短剧"
ANSWER = "本机合成模型答复。"
_STAGES = ("handoff", "sdk_received", "model_step", "text_formed")


class Receiver(BaseHTTPRequestHandler):
    def log_message(self, *_): pass

    def do_POST(self):
        srv = self.server
        try:
            assert self.path == "/anthropic/v1/messages"
            assert self.headers.get("x-api-key") == SYNTHETIC
            assert self.headers.get("Authorization") is None
            n = int(self.headers["Content-Length"])
            assert 0 < n <= 65536
            data = json.loads(self.rfile.read(n))
            assert data["model"] == "deepseek-flash"
            assert data["messages"] == [{"role":"user","content":[{"type":"text","text":"用户目标\n"+GOAL}]}]
            assert data["max_tokens"] == 1024 and data["thinking"] == {"type":"disabled"}
            assert [x["name"] for x in data["tools"]] == (["web_search"] if srv.search_allowed else [])
            assert srv.model_calls == 0
            srv.model_calls += 1
            body = sse(text=ANSWER)
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except Exception:
            srv.rejected += 1
            try: self.send_error(409)
            except OSError: pass


def _admission_observer(directory, stop, output):
    # These are only the existing local plugin's three fixed counters in
    # THIS probe's disposable temp dir. Never read SDK logs or other files.
    while not stop.is_set():
        for path in directory.glob("xk-agent-*/public-admission.json"):
            try:
                if path.is_symlink() or path.stat().st_size > 512: continue
                data = json.loads(path.read_bytes())
                if (type(data) is dict and set(data)=={"streams","tools","denied"}
                        and all(type(v) is int and 0<=v<=10000 for v in data.values())):
                    output.update(data)
            except (OSError,ValueError): pass
        stop.wait(.002)


def one(node_root, directory, search_allowed):
    start=time.monotonic()
    tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.load_cert_chain(directory/"local.crt",directory/"local.key")
    verified=ssl.create_default_context(cafile=str(directory/"local.crt"))
    counts=dict(localPost=0,localOther=0,local403=0,local200=0,requestEntered=0,
                contextChecked=0,contextAccepted=0,turnRegistered=0,
                officialFactorySelected=0,numericConnects=0,blockedNonloopback=0)
    admission={}
    stages=[]
    stop=Event()
    with ExitStack() as stack:
        srv=stack.enter_context(ThreadingHTTPServer(("127.0.0.1",0),Receiver))
        srv.socket=tls.wrap_socket(srv.socket,server_side=True)
        srv.search_allowed=search_allowed;srv.model_calls=srv.rejected=0
        thread=Thread(target=srv.serve_forever,kwargs={"poll_interval":.03},daemon=True)
        thread.start();stack.callback(lambda:(srv.shutdown(),thread.join(2)))
        tmp=directory/("allowed" if search_allowed else "disabled")
        tmp.mkdir(mode=0o700)
        stack.enter_context(patch.dict(os.environ,{k:str(tmp) for k in ("TMPDIR","TEMP","TMP")}))
        watch=Thread(target=_admission_observer,args=(tmp,stop,admission),daemon=True)
        watch.start();stack.callback(lambda:(stop.set(),watch.join(.2)))

        def official_factory(host,port,*,timeout,context):
            if (host,port)!=("api.deepseek.com",443):
                raise RuntimeError("Unexpected endpoint")
            counts["officialFactorySelected"]+=1
            return OwnedHTTPSConnection("127.0.0.1",srv.server_port,timeout=min(timeout,3),context=verified)
        stack.enter_context(patch.object(wire,"HTTPSConnection",side_effect=official_factory))
        old_connect=socket.socket.connect;old_dns=socket.getaddrinfo
        def connect(sock,address):
            if not (type(address) is tuple and address[0]=="127.0.0.1"):
                counts["blockedNonloopback"]+=1;raise OSError("Nonloopback blocked")
            counts["numericConnects"]+=1
            return old_connect(sock,address)
        def dns(host,*args,**kwargs):
            if host!="127.0.0.1":
                counts["blockedNonloopback"]+=1;raise OSError("Nonloopback DNS blocked")
            return old_dns(host,*args,**kwargs)
        stack.enter_context(patch.object(socket.socket,"connect",connect))
        stack.enter_context(patch.object(socket,"getaddrinfo",dns))

        def local_server(address,handler):
            if address!=("127.0.0.1",0):raise RuntimeError("Unexpected bind")
            class Observed(handler):
                def do_POST(self):
                    counts["localPost"]+=1;return super().do_POST()
                def send_response(self,status,*args):
                    if status in (200,403):counts["local"+str(status)]+=1
                    else:counts["localOther"]+=1
                    return super().send_response(status,*args)
            return ThreadingHTTPServer(address,Observed)
        stack.enter_context(patch.object(wire,"ThreadingHTTPServer",side_effect=local_server))

        # Real profile shape, synthetic credential, all real destinations
        # forcibly redirected at constructor BEFORE any capability starts.
        access=stack.enter_context(NaturalDshAccess(SYNTHETIC,deadline=time.monotonic()+75,
                            confirmed=True,search_allowed=search_allowed,max_turns=1))
        relay=access._relay
        original_request=relay._request;original_context=relay._context_for;original_turn=relay._turn
        def context(token):
            counts["contextChecked"]+=1
            result=original_context(token);counts["contextAccepted"]+=1;return result
        def turn(ctx):
            result=original_turn(ctx);counts["turnRegistered"]+=1;return result
        def request(*args):
            counts["requestEntered"]+=1;return original_request(*args)
        stack.enter_context(patch.object(relay,"_request",side_effect=request))
        stack.enter_context(patch.object(relay,"_context_for",side_effect=context))
        stack.enter_context(patch.object(relay,"_turn",side_effect=turn))
        gateway=DshGateway("offline-fixture",fixture_port=access.port,runtime_root=node_root,
                           native_text_only=True,natural_access=access)
        scope=("a"*32,1);rid="b"*24;current=lambda:True
        ticket=access.reserve_local(GOAL,scope,rid,current,accepted=current)
        def progress(stage):
            if stage in _STAGES and stage not in stages:stages.append(stage)
        category="none";reply=False
        try:
            value=gateway.ask(object(),rid,GOAL,lambda:True,task_id=scope[0],revision=1,
                              current=current,on_progress=progress,natural_ticket=ticket)
            reply=isinstance(value,str) and value.endswith(ANSWER)
        except DshTurnFailure as error:
            category=("sdk_"+error.category if error.category in
                      ("credentials","quota","rate_limited","connection") else "sdk_unconfirmed")
        except ValueError:category="value_unconfirmed"
        except OSError:category="os_unconfirmed"
        except Exception:category="unconfirmed"
        finally:
            gateway.reset_task(*scope)
            reaped=gateway.natural_shutdown_confirmed(3)
        report=access.report()
        observed=relay.termination_observations().get(1)
        result=dict(searchAllowed=search_allowed,reply=reply,category=category,groupsReaped=reaped,
            elapsedMs=int((time.monotonic()-start)*1000),progress=stages,localAdmission=admission or None,
            local=counts,relay=observed,wire=report,ownedModelCalls=srv.model_calls,
            ownedRejected=srv.rejected,external=0)
        result["passed"]=(reply and reaped and report["messages_attempted"]==report["messages_validated"]==1
                          and report["completed_text"]==1 and report["search_attempted"]==0
                          and srv.model_calls==1 and srv.rejected==0 and counts["blockedNonloopback"]==0)
        return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--node-root",required=True,type=Path)
    args=parser.parse_args()
    # The selected real locked SDK and Node must already exist. Never install.
    try:
        _selected_node(args.node_root)
    except Exception:
        print(json.dumps({"lockedAssets":False,"external":0}));return 2
    try:
        with TemporaryDirectory(prefix="kw-locked-dsh-probe-",dir="/dev/shm") as folder:
            path=Path(folder)
            subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","1",
                            "-subj","/CN=127.0.0.1","-addext","subjectAltName=IP:127.0.0.1",
                            "-keyout",str(path/"local.key"),"-out",str(path/"local.crt")],
                           check=True,capture_output=True,timeout=10)
            results=[]
            for search_allowed in (False,True):
                result=one(args.node_root,path,search_allowed);results.append(result)
                print(json.dumps(result,separators=(",",":")),flush=True)
            return 0 if all(r["passed"] for r in results) else 2
    except Exception:
        # No environment paths, synthetic key, raw SDK output or error text.
        print(json.dumps({"probeSetupOrCleanup":"unconfirmed","external":0}))
        return 2


if __name__=="__main__": raise SystemExit(main())
