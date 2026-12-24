"""Real Linux Chromium and loopback Host, with synthetic task/mic/reminder data only."""
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
import os

from playwright.sync_api import expect, sync_playwright

from desktop.assistant import Assistant
from desktop.host import Host, MockTextFixture, make_server


class VoiceFixture:
    stage="starting"

    def view(self):
        return {"available": True, "active": True, "stage": self.stage,
                "captureRevision": 1 if self.stage=="starting" else 2,
                "hint": ("正在打开麦克风。" if self.stage=="starting" else
                         "本机麦克风已开启，等待唤醒词。" * 14)}


class TaskFixture:
    def __init__(self):
        self.entered, self.release = Event(), Event()

    def __call__(self, a, op, b, *, approved, cancelled, on_event):
        if (a, op, b, approved) != (37, "*", 24, True):
            raise AssertionError("Only the explicitly approved synthetic task is allowed")
        self.entered.set()
        if not self.release.wait(9) or not cancelled():
            return {"status":"unverified"}
        return {"status":"stopped","submitted":["clear"]}


class MockFixture:
    def respond(self, messages):
        assert [item["role"] for item in messages] == ["system","user"]
        return "这是本机模拟服务发来的长中文，并未操作计算机。" * 21


# Unlike Playwright's click(), this witness never scrolls an invisible button
# on our behalf. It checks its actual painted center and clipped panel bounds.
PAINTED = """(button) => {
  const r=button.getBoundingClientRect(), p=document.getElementById('panel').getBoundingClientRect();
  const hit=document.elementFromPoint((r.left+r.right)/2,(r.top+r.bottom)/2);
  return r.width>=44 && r.height>=44 && r.top>=p.top-.5 && r.bottom<=p.bottom+.5
      && r.top>=0 && r.bottom<=innerHeight+.5 && button.contains(hit);
}"""


def run_case(browser, profile, width, height, font):
    assistant=Assistant(profile)
    assistant.handle("一秒后提醒我"+"请看这条很长的普通中文测试提醒。" * 27,
                     now=datetime.now().astimezone()-timedelta(seconds=30))
    task=TaskFixture()
    core=Host(assistant,executor=task,external_mock=MockTextFixture(MockFixture().respond))
    core.voice=VoiceFixture()
    core._store_voice_draft("一条不会被自动填入的较长中文听写。" * 27)
    s=make_server(core)
    t=Thread(target=s.serve_forever,daemon=True);t.start()
    page=browser.new_page(viewport={"width":width,"height":height},reduced_motion="reduce")
    outside,errors=[],[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.route("**/*",lambda r:r.continue_() if r.request.url.startswith(s.origin+"/") else
               (outside.append(r.request.url),r.abort()))
    try:
        page.goto(f"{s.origin}/#{s.token}")
        expect(page.locator("#reminder")).to_be_visible()
        expect(page.locator("#voice-draft-text")).to_contain_text("自动填入")
        page.locator("#summon").click()
        # Explicit font-only magnification, independent of native/DPI behaviour.
        page.evaluate("""size=>{for(const e of document.querySelectorAll(
          '#panel p,#panel button,#panel label,#voice-draft-text'))
          e.style.fontSize=size+'px';}""",font)
        mic=page.locator("#voice")
        expect(mic).to_have_attribute("aria-label","取消开启本机语音")
        expect(mic).not_to_contain_text("麦克风已开")
        assert mic.evaluate(PAINTED)
        core.voice.stage="wake"
        expect(mic).to_have_attribute("aria-label","语音静音")
        expect(page.locator("#voice-wide")).to_contain_text("麦克风已开")
        field=page.locator("#message")
        field.fill("计算器算 37*24")
        page.locator("#send").click()
        expect(page.locator("#phase-name")).to_have_text("等你授权")
        page.locator("#approve").click()
        expect(page.locator("#phase-name")).to_have_text("执行中")
        assert task.entered.is_set()
        # Long content has explicitly been scrolled back to its beginning.
        page.evaluate("""()=>{const p=document.querySelector('#panel-scroll')||document.querySelector('#panel');
          if(p.scrollHeight<=p.clientHeight)throw new Error('fixture must scroll');p.scrollTop=0;}""")
        stop=page.locator("#stop")
        voice=page.locator("#voice")
        assert stop.evaluate(PAINTED),f"Stop button clipped in {width}x{height} at {font}px"
        assert voice.evaluate(PAINTED),f"Mic button clipped in {width}x{height} at {font}px"
        expect(voice).to_have_attribute("aria-pressed","true")
        field.fill("正在手动编辑，不要改动")
        # Neither scrolling nor state updates pull focus away from an editor.
        page.evaluate("""()=>document.getElementById('panel-scroll').scrollTo(0,8)""")
        expect(field).to_be_focused()
        assert stop.evaluate(PAINTED)
        assert voice.evaluate(PAINTED)
        if width == 240:
            page.locator("#appearance-open").click()
            expect(page.locator("#appearance-settings")).to_be_visible()
            nav_rects = page.locator("[data-appearance-jump]").evaluate_all(
                "(nodes)=>nodes.map(node=>{const r=node.getBoundingClientRect();return [r.width,r.height]})")
            print("240x160 settings navigation (width x height):", nav_rects, flush=True)
            assert len(nav_rects) == 3 and all(w >= 44 and h >= 44 for w,h in nav_rects), nav_rects
            scroller = page.locator("#panel-scroll")
            scroller.evaluate("(p)=>{p.scrollTop=p.scrollHeight;if(!p.scrollTop)throw Error('not scrolled')}")
            assert stop.evaluate(PAINTED) and voice.evaluate(PAINTED)
            expect(page.locator("#reminder")).to_be_visible()
            for selector in ("#panel", "#reminder"):
                assert "blur(" in page.locator(selector).evaluate("e=>getComputedStyle(e).backdropFilter")
            page.emulate_media(forced_colors="active")
            for selector in ("#panel", "#reminder"):
                assert page.locator(selector).evaluate("e=>getComputedStyle(e).backdropFilter") == "none"
            page.emulate_media(forced_colors="none")
        # Mouse at already visible coordinates, never Playwright auto-scroll.
        b=stop.bounding_box()
        page.mouse.click(b["x"]+b["width"]/2,b["y"]+b["height"]/2)
        expect(page.locator("#phase-name")).to_have_text("停止中，等待回执")
        expect(stop).to_be_disabled()
        assert stop.evaluate(PAINTED)
        if width == 240:
            expect(page.locator("#appearance-settings")).to_be_hidden()
        expect(field).to_have_value("正在手动编辑，不要改动")
        assert not core.snapshot().get("receipt")
        task.release.set()
        expect(page.locator("#phase-name")).to_have_text("已停止")
        assert core.snapshot()["receipt"]["stopConfirmed"] is True
        expect(page.locator("#reminder")).to_be_visible()
        expect(field).to_have_value("正在手动编辑，不要改动")

        field.fill("合成模拟请求")
        page.locator("#external-preview").click()
        expect(page.locator("#external-payload")).to_have_text("合成模拟请求")
        page.locator("#external-confirm").click()
        expect(page.locator("#reply-source")).to_be_visible()
        scroller=page.locator("#panel-scroll")
        scroller.evaluate("(p)=>p.scrollTop=Math.floor(p.scrollHeight/2)")
        assert voice.evaluate(PAINTED) and stop.evaluate(PAINTED)
        expect(voice).to_have_attribute("aria-pressed","true")
        expect(stop).to_be_disabled()
        assert page.evaluate("()=>document.documentElement.scrollWidth<=innerWidth")
        assert outside==[] and errors==[]
    finally:
        task.release.set();page.close();s.shutdown();s.server_close();t.join()


def run():
    with TemporaryDirectory() as scratch, sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN"),chromium_sandbox=True)
        for width,height,font in ((376,494,22),(320,240,23),(240,160,21)):
            run_case(browser,Path(scratch)/f"profile-{width}.sqlite3",width,height,font)
            print(f"PASS compact stop/mic, reminder+mock, actual Host+Chromium {width}x{height} font={font}px")
        browser.close()


if __name__=="__main__":
    run()

