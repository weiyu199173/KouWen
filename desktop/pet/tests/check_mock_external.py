"""Browser+actual Host mock harness; no real provider, external network or OS operations."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
import os
import re

from playwright.sync_api import expect, sync_playwright
from desktop.assistant import Assistant
from desktop.host import EXTERNAL_MOCK_SYSTEM, Host, MockTextFixture, make_server


class FixtureProvider:
    def __init__(self):
        self.calls=[]
        self.entered=Event()
        self.release=Event()

    def respond(self, messages):
        self.calls.append(messages)
        body=messages[-1]["content"]
        if body=="延迟答复测试":
            self.entered.set()
            if not self.release.wait(4):
                raise RuntimeError("fixture release failed")
            return "这条迟到答复不能出现"
        return "这是一条模拟答复 <b>不是网页元素</b>"


def init(browser, owner):
    app=make_server(owner)
    thread=Thread(target=app.serve_forever,daemon=True);thread.start()
    page=browser.new_page(viewport={"width":376,"height":494})
    outside=[]
    def restrict(route):
        if route.request.url.startswith(app.origin+"/"):
            route.continue_()
        else:
            outside.append(route.request.url);route.abort()
    page.route("**/*",restrict)
    page.goto(f"{app.origin}/#{app.token}")
    page.get_by_role("button",name="虚空叩问：待命，打开对话").click()
    return app,thread,page,outside


def close(app,thread,page,outside):
    page.close()
    app.shutdown();app.server_close();thread.join()
    assert outside==[]


def run():
    with TemporaryDirectory() as tmp, sync_playwright() as driver:
        browser=driver.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN"), chromium_sandbox=True)
        normal=Host(Assistant(Path(tmp)/"normal.sqlite3"))
        app,thread,page,outside=init(browser,normal)
        try:
            expect(page.locator("#external-tools")).to_be_hidden()
            expect(page.locator("#reply-source")).to_be_hidden()
        finally:
            close(app,thread,page,outside)

        fixture=FixtureProvider()
        mock=Host(Assistant(Path(tmp)/"mock.sqlite3"),external_mock=MockTextFixture(fixture.respond))
        app,thread,page,outside=init(browser,mock)
        errors=[]
        page.on("pageerror",lambda event:errors.append(str(event)))
        try:
            source=page.locator("#reply-source")
            content=page.get_by_label("给虚空叩问的指令")
            preview=page.get_by_role("button",name="预览模拟请求",exact=True)
            confirm=page.get_by_role("button",name="确认交给模拟服务",exact=True)
            decline=page.get_by_role("button",name="不发送",exact=True)
            cancel=page.get_by_role("button",name="取消等待",exact=True)
            previous="这条本地对话不可送给模拟服务"
            assert mock.command({"kind":"text","text":"记住"+previous})
            text="仅测试 <b>显示为文字</b>"
            content.fill(text)
            preview.click()
            expect(page.locator("#external-payload")).to_have_text(text)
            expect(page.locator("#external-payload b")).to_have_count(0)
            expect(page.get_by_text("接收方：本机模拟服务",exact=True)).to_be_visible()
            expect(page.locator("#approval")).to_be_hidden()
            assert fixture.calls==[]
            expect(page.get_by_role("button",name="发送指令",exact=True)).to_be_disabled()
            assert content.evaluate("(e)=>e.readOnly")
            decline.click()
            expect(page.locator("#phase-name")).to_have_text("已取消，未发送")
            expect(page.locator("#detail")).to_have_text("已取消，文字未交给模拟服务。")
            assert fixture.calls==[]
            assert not content.evaluate("(e)=>e.readOnly")

            content.fill("一条明确批准的合成文本")
            preview.click()
            expect(confirm).to_be_enabled()
            confirm.click()
            expect(source).to_be_visible()
            expect(page.locator("#detail")).to_have_text("这是一条模拟答复 <b>不是网页元素</b>")
            expect(page.locator("#detail b")).to_have_count(0)
            assert fixture.calls==[[
              {"role":"system","content":EXTERNAL_MOCK_SYSTEM},
              {"role":"user","content":"一条明确批准的合成文本"},
            ]]
            assert previous not in repr(fixture.calls)
            assert not mock.snapshot()["taskId"]

            content.fill("延迟答复测试")
            preview.click()
            confirm.click()
            assert fixture.entered.wait(1.0)
            expect(cancel).to_be_enabled()
            cancel.click()
            expect(page.locator("#phase-name")).to_have_text("已取消模拟等待")
            expect(page.locator("#detail")).to_have_text(re.compile("服务可能已收到文字"))
            expect(page.locator("#external-busy")).to_be_visible()
            expect(preview).to_be_disabled()
            content.fill("你好")
            page.get_by_role("button",name="发送指令",exact=True).click()
            expect(page.locator("#detail")).to_have_text(re.compile("我在"))
            local_reply=page.locator("#detail").text_content()
            fixture.release.set()
            expect(page.locator("#external-busy")).to_be_hidden()
            expect(page.locator("#detail")).to_have_text(local_reply)
            expect(source).to_be_hidden()
            expect(page.get_by_text("这条迟到答复不能出现",exact=True)).to_have_count(0)
            assert len(fixture.calls)==2
            assert page.evaluate("()=>document.documentElement.scrollWidth<=innerWidth")
            assert errors==[]
        finally:
            fixture.release.set()
            close(app,thread,page,outside);browser.close()
    print("PASS actual Host + Chromium: mock-only UI, single-turn approval, no pre-send, decline/cancel, late reply rejected, source attribution, no external network")


def run_hermes():
    # The fake service itself stores synthetic chat history by opaque session;
    # the browser and Host never resend prior messages or receive the session ID.
    from desktop.assistant.hermes_text_fixture import HermesTextFixture, SESSION_HEADER
    from desktop.assistant.test_hermes_text_fixture import StoreFixture
    fixture=StoreFixture()
    with TemporaryDirectory() as tmp, sync_playwright() as driver:
        browser=driver.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN"), chromium_sandbox=True)
        host=Host(Assistant(Path(tmp)/"hermes.sqlite3"),external_mock=HermesTextFixture(fixture.exchange))
        app,thread,page,outside=init(browser,host)
        try:
            content=page.get_by_label("给虚空叩问的指令")
            preview=page.get_by_role("button",name="预览模拟请求",exact=True)
            confirm=page.get_by_role("button",name="确认交给模拟服务",exact=True)
            for i,(utterance,reply) in enumerate((("第一轮","上下文：第一轮"),("第二轮","上下文：第一轮/第二轮"))):
                content.fill(utterance)
                preview.click()
                expect(page.locator("#external-payload")).to_have_text(utterance)
                expect(page.locator("#detail")).to_contain_text("Hermes 文字会话")
                expect(confirm).to_be_enabled()
                assert len(fixture.calls)==i
                confirm.click()
                expect(page.locator("#detail")).to_have_text(reply)
                expect(page.locator("#reply-source")).to_be_visible()
            first,second=fixture.calls
            sid=first[1][SESSION_HEADER]
            assert second[1]==first[1]
            assert second[2]["messages"]==[{"role":"user","content":"第二轮"}]
            assert sid not in page.locator("body").inner_text()
            assert host.snapshot()["taskId"] is None
        finally:
            close(app,thread,page,outside);browser.close()
    print("PASS actual Host + Chromium: named Hermes fixture, two approved same-session turns, no real API")


if __name__=="__main__":
    run()
    run_hermes()

