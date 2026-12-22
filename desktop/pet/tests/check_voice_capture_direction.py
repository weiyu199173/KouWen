"""Real Host, production UI and Controller; synthetic microphone only."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
from time import monotonic
from urllib.parse import urlsplit
import os

from playwright.sync_api import sync_playwright, expect
from desktop.assistant import Assistant
from desktop.host import Host, Handler, make_server
from desktop.voice.controller import VoiceController
from desktop.voice.test_controller import Mic

def one_case(browser, fresh):
    with TemporaryDirectory() as folder:
        receipts=[]; opened=[]; stopped=[]
        holding, deliver, closing, release = (Event() for _ in range(4))
        def start(_):
            capture=Mic(); opened.append(capture); i=len(opened)
            original=capture.close
            def close():
                if i==1:
                    closing.set()
                    if not release.wait(4): raise RuntimeError("fixture close timed out")
                stopped.append(i)
                original()
            capture.close=close
            return capture
        def forbid(*_, **__): raise AssertionError("fixture cannot call a native executor or recognized Stop")
        core=Host(Assistant(Path(folder)/"db"), executor=forbid)
        core.voice=VoiceController(start, forbid, forbid, forbid)
        with make_server(core) as server:
            class Gate(Handler):
                def do_POST(self):
                    if (self.path=="/api/command" and self.headers.get("X-QA-Hold")=="1"
                        and self.right_host() and self.authorized() and not holding.is_set()):
                        self.is_held=True
                        holding.set()
                        if not deliver.wait(2.7): return self.reply(500,{"ok":False})
                    super().do_POST()
                def reply(self, status, value, mime="application/json"):
                    if getattr(self,"is_held",False): receipts.append((status,value))
                    return super().reply(status,value,mime)
            server.RequestHandlerClass=Gate
            worker=Thread(target=server.serve_forever, daemon=True); worker.start()
            a=browser.new_page(viewport={"width":410,"height":560},reduced_motion="reduce")
            b=browser.new_page(viewport={"width":410,"height":560},reduced_motion="reduce")
            sent=[]; polls=[]; errs=[]
            def button(p,label):
                target=p.locator("#voice")
                expect(target).to_have_attribute("aria-label",label)
                return target
            def wait(p,predicate):
                due=monotonic()+2.4
                while monotonic()<due:
                    if predicate():return
                    p.wait_for_timeout(30)
                raise AssertionError("fixture wait expired")
            try:
                for p in (a,b):
                    p.on("pageerror", lambda e: errs.append(str(e)))
                    p.route("**/*",lambda r:r.continue_() if r.request.url.startswith(server.origin+"/") else r.abort())
                    p.goto(server.origin+"/#"+server.token)
                    p.locator("#summon").click()
                    button(p,"开启本机语音")
                a.on("request",lambda q: sent.append(q.post_data_json) if urlsplit(q.url).path=="/api/command" else None)
                a.on("response",lambda q: polls.append(q.status) if urlsplit(q.url).path=="/api/state" else None)
                button(b,"开启本机语音").click()
                button(a,"语音静音")
                rev=core.voice.view()["captureRevision"]
                assert len(opened)==1 and rev>0
                a.set_extra_http_headers({"X-QA-Hold":"1"})
                button(a,"语音静音").click()
                wait(a,lambda: holding.is_set() and sent)
                assert sent==[{"kind":"voice_capture","enabled":False,"captureRevision":rev}]
                button(b,"语音静音").click()
                expect(button(b,"正在关闭麦克风")).to_be_disabled()
                assert closing.wait(1)
                release.set()
                button(b,"开启本机语音")
                expect(button(b,"开启本机语音")).to_be_enabled()
                if fresh:
                    button(b,"开启本机语音").click()
                    button(b,"语音静音")
                    assert core._store_voice_draft("新的合成草稿")
                assert len(opened)==(2 if fresh else 1) and stopped==[1]
                deliver.set()
                wait(a,lambda: bool(receipts))
                assert receipts==[(409,{"ok":False})],receipts
                expect(a.locator("#notice")).to_contain_text("未执行旧请求")
                n=len(polls); wait(a,lambda: len(polls)>=n+2)
                assert len(sent)==1 and len(opened)==(2 if fresh else 1) and stopped==[1]
                assert core.voice.view()["stage"]==("wake" if fresh else "off")
                if fresh: assert core.snapshot()["voiceDraft"]["text"]=="新的合成草稿"
                assert errs==[],errs
                print("PASS actual HTTP, Host, UI, VoiceController", "same newer capture kept + draft" if fresh else "no new capture when closed", "; old request rejected; no retry",flush=True)
                now=core.voice.view()["captureRevision"]
                current=button(a,"语音静音" if fresh else "开启本机语音")
                expect(current).to_be_enabled()
                current.click()
                wait(a, lambda: len(sent)==2)
                assert sent[-1]=={"kind":"voice_capture","enabled":not fresh,"captureRevision":now}
                button(a,"开启本机语音" if fresh else "语音静音")
            finally:
                deliver.set(); release.set()
                a.close();b.close()
                microphone=core.mute_voice()
                if microphone is not None: microphone.join(3)
                server.shutdown();worker.join(3)

def run():
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.environ["CHROMIUM_BIN"],chromium_sandbox=True)
        one_case(browser,False)
        one_case(browser,True)
        browser.close()

if __name__=="__main__":
    run()
