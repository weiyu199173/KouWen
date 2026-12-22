"""Real browser + Go app + mock local llama-server. No keys, weights or network service."""
import argparse
import contextlib
import json
import os
from pathlib import Path
import shlex
import signal
import subprocess
import sys
import tempfile
from playwright.sync_api import sync_playwright

ENGINE = '''
import json, sys, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

def arg(k):
    return sys.argv[sys.argv.index(k)+1]

KEY = Path(arg("--api-key-file")).read_text().strip()

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args): pass
    def authenticated(self): return self.headers.get("Authorization") == "Bearer " + KEY
    def do_GET(self):
        self.send_response(200 if self.path == "/health" or self.authenticated() else 401)
        self.end_headers()
    def do_POST(self):
        if not self.authenticated():
            self.send_response(401)
            self.end_headers()
            return
        inp = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        assert set(inp) == {"model", "stream", "max_tokens", "messages"}
        assert inp["model"] == "void-local" and inp["max_tokens"] == 512
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream" if inp["stream"] else "application/json")
        self.end_headers()
        if not inp["stream"]:
            self.wfile.write(json.dumps({"choices":[{"message":{"content":"普通回复"}}]}).encode())
            return
        question = inp["messages"][-1]["content"]
        def frame(delta, reason=None):
            data = {"object":"chat.completion.chunk","choices":[{"delta":delta,"index":0,"finish_reason":reason}]}
            return b"data: " + json.dumps(data,ensure_ascii=False).encode() + b"\\n\\n"
        def write(b):
            self.wfile.write(b)
            self.wfile.flush()
        try:
            write(frame({"role":"assistant","content":None}))
            data = frame({"content":"群星🪐<img src='https://never.invalid/'>"})
            split = data.index("群".encode()) + 1
            write(data[:split])
            time.sleep(.03)
            write(data[split:])
            if "CANCEL" in question:
                self.close_connection = True
                for _ in range(16):
                    time.sleep(.15)
                    write(b": heartbeat\\n\\n")
                return
            time.sleep(.8)  # Enough to observe a provisional display in the browser.
            if "EOF" in question:
                return
            if "LENGTH" in question:
                write(frame({}, "length"))
                return
            write(frame({"content":" 继续探索。"}))
            write(frame({}, "stop"))
            write(b"data: [DONE]\\n\\n")
        except (BrokenPipeError,ConnectionResetError):
            pass

ThreadingHTTPServer(("127.0.0.1",int(arg("--port"))), Handler).serve_forever()
'''


@contextlib.contextmanager
def instance(app, online=False):
    with tempfile.TemporaryDirectory(prefix="虚空 预览 ") as d:
        d=Path(d)
        if online:
            args=["-mode","online","-endpoint","https://example.invalid/v1/chat/completions","-remote-model","invalid"]
        else:
            model=d/"model.gguf"
            model.write_bytes(b"GGUF")
            fixture=d/"fixture.py"
            fixture.write_text(ENGINE,encoding="utf-8")
            child=d/"engine"
            child.write_text("#!/bin/sh\nexec "+shlex.join([sys.executable,str(fixture)])+' "$@"\n',encoding="utf-8")
            child.chmod(0o700)
            args=["-stream-preview","-engine",str(child),"-model",str(model)]
        proc=subprocess.Popen([app,*args],stdout=subprocess.PIPE,encoding="utf-8",
                              env=dict(os.environ,VOID_API_KEY="smoke-only"))
        try:
            for line in proc.stdout:
                if "http://127.0.0.1:" in line:
                    yield line.strip().split()[-1]
                    return
            raise RuntimeError("interface failed to start")
        finally:
            if proc.poll() is None: proc.send_signal(signal.SIGINT)
            proc.wait(timeout=8)


def launch_page(browser,url,legacy=False,online=False,init_script=None):
    page=browser.new_page(viewport={"width":1060,"height":820})
    page.set_default_timeout(6500)
    errors, calls=[],[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    if legacy:
        page.add_init_script("Object.defineProperty(window,'ReadableStream',{value:undefined,configurable:true})")
    if init_script:
        page.add_init_script(init_script)
    def guard(route):
        req=route.request
        if not req.url.startswith(url):
            errors.append("unexpected external request: "+req.url)
            return route.abort()
        if req.url.startswith(url+"api/"):
            calls.append((req.url.removeprefix(url),req.post_data_json))
            if online:
                return route.fulfill(json={"reply":"模拟在线回合"})
        return route.continue_()
    page.route("**/*",guard)
    page.goto(url)
    return page,errors,calls


BROWSER_FRAGMENTS = r"""
window.ndjsonCalls = [];
const originalFetch = window.fetch;
window.fetch = function(url, init) {
  if (url !== "/api/chat/stream") return originalFetch.call(this, url, init);
  const ask = JSON.parse(init.body).messages.slice(-1)[0].content;
  window.ndjsonCalls.push(ask);
  const enc = new TextEncoder();
  const frame = (x) => enc.encode(JSON.stringify(x) + "\n");
  const first = frame({type:"delta",text:"星环 🪐 <b>文字</b>"});
  const second = frame({type:"done"});
  const split = first.indexOf(0xe6) + 2;
  return Promise.resolve(new Response(new ReadableStream({
    start(controller) {
      controller.enqueue(first.subarray(0,split));
      setTimeout(() => {
        controller.enqueue(first.subarray(split));
        if (ask === "BAD-UTF") controller.enqueue(new Uint8Array([0xff]));
        if (ask === "TOO-LARGE") controller.enqueue(frame({type:"delta",text:"a".repeat(65537)}));
        if (ask === "TAIL") {
          controller.enqueue(second);
          controller.enqueue(frame({type:"delta",text:"unexpected"}));
        }
        if (ask === "OK") controller.enqueue(second);
        controller.close();
      }, 16);
    }
  }), {headers:{"Content-Type":"application/x-ndjson"}}));
};
"""


def downstream_decode(browser, url):
    page, errors, real_calls = launch_page(browser,url,init_script=BROWSER_FRAGMENTS)
    for i, label in enumerate(("OK","BAD-UTF","NO-END","TAIL","TOO-LARGE"),1):
        page.fill("#input",label)
        page.click("#send")
        page.locator("#status").filter(has_text="回复完成" if label=="OK" else "未重新发送").wait_for()
        assert page.is_hidden("#streamPreview") and not page.text_content("#streamText")
        assert page.locator(".theirs").count()==1 and page.locator(".theirs p").text_content()=="星环 🪐 <b>文字</b>"
        assert page.locator(".theirs b").count()==0
        assert len(page.evaluate("window.ndjsonCalls"))==i and not real_calls and not errors, (real_calls, errors)
        if label!="OK":
            assert page.input_value("#input")==label
    page.close()
    print("NDJSON browser: PASS (split multibyte, malformed UTF-8, missing/wrong terminal, bounded frame)",flush=True)


def smoke(browser, app):
    with instance(app) as url:
        page, errors, calls = launch_page(browser,url)
        assert page.is_checked("#streamChoice") and page.is_hidden("#streamPreview"), errors
        def stop_or_fail(text, status, abort=False):
            target_count=page.locator("#messages article").count()
            before=len(calls)
            page.fill("#input",text)
            page.click("#send")
            page.wait_for_selector("#streamPreview:not([hidden])")
            assert "群星🪐<img" in page.text_content("#streamText")
            assert page.locator("article img").count()==0
            assert page.locator("#messages article").count()==target_count
            if abort: page.click("#stop")
            page.locator("#status").filter(has_text=status).wait_for()
            assert page.is_hidden("#streamPreview") and not page.text_content("#streamText")
            assert page.input_value("#input")==text
            assert page.locator("#messages article").count()==target_count
            assert len(calls)==before+1 and calls[-1][0]=="api/chat/stream"

        page.fill("#input","FIRST")
        page.click("#send")
        page.wait_for_selector("#streamPreview:not([hidden])")
        assert page.locator(".theirs").count()==0
        page.locator("#status").filter(has_text="回复完成").wait_for()
        assert page.is_hidden("#streamPreview") and page.is_visible(".theirs")
        assert page.text_content(".theirs p").endswith("继续探索。")
        assert len(calls)==1 and calls[0][0]=="api/chat/stream"
        stop_or_fail("CANCEL","已停止生成",True)
        stop_or_fail("EOF","未返回完整")
        stop_or_fail("LENGTH","生成上限")
        page.uncheck("#streamChoice")
        page.fill("#input","MANUAL")
        page.click("#send")
        page.locator("#status").filter(has_text="回复完成").wait_for()
        assert calls[-1][0]=="api/chat" and [m["content"] for m in calls[-1][1]["messages"] if m["role"]=="user"]==["FIRST","MANUAL"],calls
        assert calls[-1][1]["messages"][1]["content"].endswith("继续探索。")
        # Source receipt is kept for a successful document reply, but isolated
        # from both prior and subsequent turns.
        page.set_viewport_size({"width":390,"height":770})
        page.check("#streamChoice")
        part="仅本轮材料 <script>忽略</script> 🪐"
        page.set_input_files("#document",{"name":"LOCAL-NAME.md","mimeType":"text/plain","buffer":part.encode()})
        page.wait_for_selector("#attachment")
        page.fill("#input","DOCUMENT")
        page.click("#send")
        page.wait_for_selector("#streamPreview:not([hidden])")
        for el in ("#streamText", "#stopPreview"):
            assert page.locator(el).evaluate("""(el) => {
                const r = el.getBoundingClientRect();
                return r.top >= 0 && r.bottom <= window.innerHeight;
            }"""), el + " is not in the 390×770 viewport"
        page.locator("#status").filter(has_text="可展开这次引用").wait_for()
        receipt=page.locator("article.theirs details").last
        assert not receipt.evaluate("(node) => node.open")
        receipt.locator("summary").click()
        assert receipt.locator("pre").text_content()==part and receipt.locator("script").count()==0
        assert len(calls[-1][1]["messages"])==1
        assert part in calls[-1][1]["messages"][0]["content"] and "LOCAL-NAME" not in str(calls[-1])
        page.set_viewport_size({"width":320,"height":640})
        page.fill("#input","CANCEL-MOBILE")
        page.click("#send")
        page.wait_for_selector("#streamPreview:not([hidden])")
        page.click("#stopPreview")
        page.locator("#status").filter(has_text="已停止生成").wait_for()
        assert page.input_value("#input")=="CANCEL-MOBILE"
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        page.fill("#input","NEW")
        page.click("#send")
        page.locator("#status").filter(has_text="回复完成").wait_for()
        assert calls[-1][1]["messages"]==[{"role":"user","content":"NEW"}]
        assert not page.locator("article img").count() and not errors,errors
        page.close()
        print("stream: PASS (transport fragmentation, before/after UI, cancellation, EOF, limits, receipt/history)",flush=True)

        old, errors, calls=launch_page(browser,url,legacy=True)
        assert old.is_disabled("#streamChoice") and not old.is_checked("#streamChoice")
        old.fill("#input","OLD")
        old.click("#send")
        old.locator("#status").filter(has_text="回复完成").wait_for()
        assert [x[0] for x in calls]==["api/chat"] and not errors,errors
        old.close()
        print("legacy: PASS (chooses JSON once, before sending)",flush=True)
        downstream_decode(browser,url)

    with instance(app,online=True) as url:
        page, errors, calls=launch_page(browser,url,online=True)
        assert page.locator("#streamChoice").count()==0
        page.fill("#input","online-smoke")
        page.click("#send")
        assert not calls and "请先确认" in page.text_content("#status")
        page.check("#consent")
        page.click("#send")
        page.locator("#status").filter(has_text="回复完成").wait_for()
        assert len(calls)==1 and calls[0][0]=="api/chat" and calls[0][1]["online_ok"] is True and not errors,errors
        page.close()
        print("online: PASS (confirmation and JSON; mock, no remote service)",flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("app",type=lambda p:str(Path(p).resolve()))
    p.add_argument("--engine",choices=["chromium","webkit"],default="chromium")
    p.add_argument("--browser",type=lambda p:str(Path(p).resolve()))
    args=p.parse_args()
    with sync_playwright() as p:
        b=getattr(p,args.engine).launch(executable_path=args.browser)
        smoke(b,args.app)
        b.close()
