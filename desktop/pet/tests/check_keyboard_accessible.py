"""Keyboard and accessibility-media replay against the actual local Host and web bridge."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
import os

from playwright.sync_api import expect, sync_playwright

from desktop.assistant import Assistant
from desktop.host import Host, make_server


class ExecutorFixture:
    def __init__(self):
        self.entered=Event()
        self.release=Event()
        self.calls=[]

    def __call__(self, a, op, b, *, approved, cancelled, on_event):
        self.calls.append((a,op,b,approved))
        self.entered.set()
        if not self.release.wait(8):
            return {"status":"unverified"}
        # This is a synthetic stopped receipt; no OS input or app launch.
        return {"status":"stopped","submitted":["clear"]} if cancelled() else {"status":"unverified"}


def one(browser, profile, width, height, *, contrast):
    executor=ExecutorFixture()
    core=Host(Assistant(profile),executor=executor)
    server=make_server(core)
    thread=Thread(target=server.serve_forever,daemon=True);thread.start()
    page=browser.new_page(viewport={"width":width,"height":height},reduced_motion="reduce",
                          forced_colors=contrast)
    outside,errors=[],[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    def route(req):
        if req.request.url.startswith(server.origin+"/"):
            req.continue_()
        else:
            outside.append(req.request.url);req.abort()
    page.route("**/*",route)
    try:
        page.goto(f"{server.origin}/#{server.token}")
        expect(page.locator("#summon")).to_be_visible()
        expect(page.locator("#panel")).to_be_hidden()
        assert page.evaluate("()=>matchMedia('(prefers-reduced-motion: reduce)').matches")
        assert page.locator("#summon svg").evaluate("(e)=>getComputedStyle(e).animationName")=="none"
        page.keyboard.press("Tab")
        expect(page.locator("#summon")).to_be_focused()
        page.keyboard.press("Enter")
        expect(page.locator("#message")).to_be_focused()
        if contrast=="active":
            assert page.evaluate("()=>matchMedia('(forced-colors: active)').matches")
            assert page.locator(".input-line").evaluate("(e)=>getComputedStyle(e).outlineWidth")=="2px"
            assert page.locator("#panel").evaluate("(e)=>getComputedStyle(e).color!==getComputedStyle(e).backgroundColor")
        page.keyboard.type("37")
        # Insert the rest as keyboard text because Chromium's .type maps only ASCII.
        # Actual focus, submit, approval, stop and close all use keyboard keys.
        page.keyboard.press("Backspace")
        page.keyboard.press("Backspace")
        page.keyboard.insert_text("用计算器算 37*24".replace("用",""))
        page.keyboard.press("Enter")
        expect(page.locator("#phase-name")).to_have_text("等你授权")
        expect(page.locator("#phase-line")).to_be_focused(timeout=1200)
        page.keyboard.press("Enter")
        assert executor.calls==[], "readout focus must not turn a held Enter into an approval"
        page.keyboard.press("Tab")
        expect(page.locator("#approve")).to_be_focused()
        page.keyboard.press("Enter")
        expect(page.locator("#phase-name")).to_have_text("执行中")
        assert executor.entered.is_set()
        assert executor.calls==[(37,"*",24,True)]
        expect(page.locator("#phase-line")).to_be_focused()
        for selector in ("#message","#send","#voice","#stop"):
            page.keyboard.press("Tab")
            expect(page.locator(selector)).to_be_focused()
        page.keyboard.press("Enter")
        expect(page.locator("#phase-name")).to_have_text("停止中，等待回执")
        expect(page.locator("#phase-line")).to_be_focused()
        holder=page.locator("#phase-line").bounding_box()
        panel=page.locator("#panel").bounding_box()
        assert panel["y"]<=holder["y"]<=holder["y"]+holder["height"]<=panel["y"]+panel["height"]+.5
        assert not core.snapshot().get("receipt"), "blocked fixture has not acknowledged stop"
        executor.release.set()
        expect(page.locator("#phase-name")).to_have_text("已停止")
        page.keyboard.press("Escape")
        expect(page.locator("#panel")).to_be_hidden()
        expect(page.locator("#summon")).to_be_focused()
        expect(page.locator("#small-label")).to_be_visible()
        expect(page.locator("#small-label")).to_have_text("已停止")
        assert page.evaluate("()=>document.documentElement.scrollWidth<=innerWidth")
        assert outside==[] and errors==[]
    finally:
        executor.release.set()
        page.close()
        server.shutdown();server.server_close();thread.join()


def run():
    with TemporaryDirectory() as scratch, sync_playwright() as driver:
        browser=driver.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN"))
        for w,h,contrast in ((376,494,"none"),(320,240,"active"),(240,160,"active")):
            one(browser,Path(scratch)/f"profile-{w}.sqlite3",w,h,contrast=contrast)
            print(f"PASS keyboard Host+Chromium {w}x{h} forced_colors={contrast} reduced_motion=reduce")
        browser.close()


if __name__=="__main__":
    run()

