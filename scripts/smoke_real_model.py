#!/usr/bin/env python3
"""Exercise the bundled app, real local GGUF and chat endpoint; contacts loopback only."""
import argparse
import http.cookiejar
import json
import os
import queue
import re
import signal
import subprocess
import threading
import time
from pathlib import Path
from urllib.request import HTTPCookieProcessor, ProxyHandler, Request, build_opener

p=argparse.ArgumentParser()
p.add_argument("bundle",type=Path)
p.add_argument("--model",type=Path)
p.add_argument("--startup",type=int,default=160)
p.add_argument("--question",default="只输出算术结果，不要解释：19 + 23 = ?")
p.add_argument("--expected",default="42")
a=p.parse_args()
bin_name="void.exe" if os.name=="nt" else "void"
cwd=a.bundle.resolve()
start=time.monotonic()
proc=subprocess.Popen([str(cwd/bin_name)] + (["-model", str(a.model.resolve())] if a.model else []),cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
    text=True,encoding="utf-8",errors="replace",
    creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name=="nt" else 0)
lines=queue.Queue()
threading.Thread(target=lambda:[lines.put(x.rstrip()) for x in proc.stdout],daemon=True).start()
try:
    origin=None
    while time.monotonic()-start<a.startup:
        try:
            line=lines.get(timeout=1)
            print(line,flush=True)
            m=re.search(r"http://127\.0\.0\.1:\d+",line)
            if m:
                origin=m[0]
                break
        except queue.Empty:
            if proc.poll() is not None: raise RuntimeError("application exited before local UI was ready")
    if not origin: raise RuntimeError("local UI not available")
    client=build_opener(ProxyHandler({}),HTTPCookieProcessor(http.cookiejar.CookieJar()))
    html=client.open(origin+"/",timeout=4).read().decode()
    m=re.search('name="void-csrf" content="([^"]+)"',html)
    if not m: raise RuntimeError("missing CSRF token in local UI")
    req=Request(origin+"/api/chat",
        data=json.dumps({"messages":[{"role":"user","content":a.question}]}).encode(),
        headers={"Content-Type":"application/json","Origin":origin, "X-Void-CSRF":m[1]})
    inference=time.monotonic()
    with client.open(req,timeout=130) as res:
        answer=json.load(res)["reply"]
    done=time.monotonic()
    if a.expected not in answer: raise RuntimeError("unexpected model reply: "+repr(answer))
    print(f"PASS real GGUF, {inference-start:.2f}s to UI, {done-inference:.2f}s for reply: {answer!r}",flush=True)
finally:
    if proc.poll() is None:
        proc.send_signal(signal.CTRL_BREAK_EVENT if os.name=="nt" else signal.SIGINT)
        try:
            proc.wait(timeout=12)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=8)
            raise RuntimeError("application did not shut down cleanly")
