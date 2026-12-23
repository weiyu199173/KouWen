"""One bounded real native pet / locked SDK / local fictional text QA.

No production flag can select this receiver. Start the explicitly prepared
Node runtime, original Host and original native pet using only a disposable
profile and an injected DshGateway fixture_port. The single accepted prompt
below is fictional; the HTTP receiver never calls another service.
"""
from argparse import ArgumentParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock, Thread, Timer
from unittest.mock import patch
import json
import os
import signal
import subprocess
import sys

from desktop import host
from desktop.assistant import dsh


GOAL="为虚构的蓝色小球乘纸船写一句短标题，只回复标题，不操作电脑"
ANSWER="蓝球乘纸舟（本机虚构回环答复，非真实模型）"


class OneTurn(BaseHTTPRequestHandler):
    def log_message(self,*_):pass

    def refuse(self):
        with self.server.lock:
            self.server.denied+=1
        self.send_error(409)

    def do_GET(self):
        with self.server.lock:self.server.received+=1
        self.refuse()

    def do_POST(self):
        with self.server.lock:self.server.received+=1
        try:
            self.connection.settimeout(4)
            n=int(self.headers.get("Content-Length","0"))
            if not 0<n<=32768 or self.path!="/v1/messages" or self.headers.get("x-api-key")!="offline-fixture":
                return self.refuse()
            body=json.loads(self.rfile.read(n))
            messages=body["messages"]
            if (len(messages)!=1 or messages[0]["role"]!="user" or body.get("max_tokens")!=1024
                    or body.get("thinking")!={"type":"disabled"} or body.get("tools")):
                return self.refuse()
            content=messages[0]["content"]
            if content!=[{"type":"text","text":"用户目标\n"+GOAL}]:
                return self.refuse()
        except (OSError,ValueError,KeyError,TypeError):
            return self.refuse()
        with self.server.lock:
            if self.server.accepted:
                already=True
            else:
                already=False
                self.server.accepted=1
        if already:return self.refuse()
        self.send_response(200)
        self.send_header("Content-Type","text/event-stream")
        self.end_headers()
        try:
            for event in [
                dict(type="message_start",message=dict(id="msg_fixture",model="deepseek-flash",
                    usage=dict(input_tokens=1,output_tokens=0))),
                dict(type="content_block_start",index=0,content_block=dict(type="text",text="")),
                dict(type="content_block_delta",index=0,delta=dict(type="text_delta",text=ANSWER)),
                dict(type="content_block_stop",index=0),
                dict(type="message_delta",delta=dict(stop_reason="end_turn"),usage=dict(output_tokens=1)),
                dict(type="message_stop"),
            ]:
                self.wfile.write(f"event: {event['type']}\ndata: {json.dumps(event)}\n\n".encode())
        except OSError:
            pass  # A previously accepted request is not magically unsent.


def run(node_root, *, seconds=90):
    if (sys.platform!="linux" or not 10<=seconds<=120 or
            not Path(node_root).is_absolute()):
        raise ValueError("仅 Linux 原生 QA，需要 Node 根目录绝对路径，时限10–120秒。")
    # Preserve only display, locale and OS prerequisites, and supply fake
    # credentials and a vetted local Node root. No real endpoint/token read.
    allowed={"DISPLAY","WAYLAND_DISPLAY","XAUTHORITY","HOME","PATH","XDG_RUNTIME_DIR",
             "DBUS_SESSION_BUS_ADDRESS","XDG_SESSION_TYPE","XDG_CURRENT_DESKTOP",
             "LANG","LANGUAGE","GDK_SCALE","GDK_DPI_SCALE","PYTHONUTF8"}
    env={k:os.environ[k] for k in os.environ if k in allowed or k.startswith("LC_")}
    env.update(DEEPSEEK_API_KEY="offline-fixture",XUKONG_DSH_NODE_ROOT=str(node_root),
               PYTHONDONTWRITEBYTECODE="1")
    real_gateway=dsh.DshGateway
    real_prepare=host._prepare_native
    owned=[];gateways=[]
    native_returned=False
    with TemporaryDirectory(prefix="kouwen-native-dsh-text-fixture-") as folder, \
            ThreadingHTTPServer(("127.0.0.1",0),OneTurn) as api:
        api.lock=Lock();api.received=api.accepted=api.denied=0
        worker=Thread(target=api.serve_forever,args=(.02,),daemon=True)
        worker.start()

        class ObservedGateway(real_gateway):
            def _start(self):
                p=super()._start();owned.append(p);return p

        def fixture_gateway(key,**kwargs):
            if key!="offline-fixture" or kwargs.get("native_text_only") is not True:
                raise RuntimeError("Invalid synthetic text-only gateway")
            g=ObservedGateway(key,fixture_port=api.server_port,**kwargs)
            gateways.append(g)
            return g

        def prepare():
            original=real_prepare()
            def runner(server):
                # Original native Linux shell handles SIGTERM by destroying
                # its own window; serve_native then revokes and closes Host.
                timer=Timer(seconds,lambda:os.kill(os.getpid(),signal.SIGTERM))
                timer.daemon=True;timer.start()
                try:return original(server)
                finally:timer.cancel()
            return runner

        print("本机虚构 DSH 文字回环（非真实模型）；只允许一轮，右键退出，最多"
              f"{seconds}秒。请在原小黑球短输入框发送：DSH {GOAL}",flush=True)
        try:
            with (patch.dict(os.environ,env,clear=True),
                  patch.object(sys,"argv",["desktop.host","--native","--dsh","--profile",folder]),
                  patch.object(dsh,"DshGateway",side_effect=fixture_gateway),
                  patch.object(host,"_prepare_native",side_effect=prepare)):
                host.main()
                native_returned=True
        finally:
            for g in gateways:g.reset()
            clean=True
            for p in owned:
                try:p.wait(timeout=4)
                except subprocess.TimeoutExpired:
                    clean=False
                    # Exact still-live process created by this fixture only.
                    if p.poll() is None:p.kill()
                    p.wait(timeout=2)
            api.shutdown();worker.join(2)
            exit_codes=[p.returncode for p in owned]
            clean=clean and all(code==0 for code in exit_codes)
            stats=dict(synthetic=True,receiver_requests=api.received,one_turn=api.accepted,
                       denied=api.denied,direct_children=len(owned),direct_exit_codes=exit_codes,
                       normal_direct_reap=clean,native_returned=native_returned,
                       real_model=0,real_media=0,input_executor=0)
            print(json.dumps(stats,ensure_ascii=False),flush=True)
        return 0 if native_returned and clean and api.received==api.accepted==len(owned)==1 else 2


def main():
    p=ArgumentParser(description=__doc__)
    p.add_argument("--node-root",required=True,type=Path)
    p.add_argument("--seconds",type=int,default=90,help="独立演练限时10–120秒")
    a=p.parse_args()
    return run(a.node_root,seconds=a.seconds)


if __name__=="__main__":
    raise SystemExit(main())
