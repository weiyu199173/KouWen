"""Actual loopback Host and Chromium: only the still-current successful draft handoff fills."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import os

from playwright.sync_api import expect, sync_playwright

from desktop.assistant import Assistant
from desktop.host import Host, make_server


class SyntheticVoice:
    def __init__(self):
        self.active=True

    def view(self):
        return {"available":True,"active":self.active,"stage":"wake" if self.active else "off","hint":""}

    def mute(self):
        self.active=False


def run():
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        core=Host(Assistant(Path(tmp)/"state.sqlite3"))
        core.voice=SyntheticVoice()
        server=make_server(core)
        thread=Thread(target=server.serve_forever,daemon=True);thread.start()
        browser=pw.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN"),chromium_sandbox=True)
        page=browser.new_page(viewport={"width":376,"height":494})
        held, outgoing, outside, errors=[],[],[],[]
        page.on("pageerror",lambda event:errors.append(str(event)))
        def intercept(route):
            request=route.request
            if not request.url.startswith(server.origin+"/"):
                outside.append(request.url);route.abort();return
            if request.url==server.origin+"/api/command":
                payload=request.post_data_json
                outgoing.append(payload)
                if payload["kind"]=="take_voice_draft":
                    held.append(route);return
            route.continue_()
        page.route("**/*",intercept)
        try:
            page.goto(f"{server.origin}/#{server.token}")
            page.locator("#summon").click()
            field=page.locator("#message")
            button=page.locator("#use-voice-draft")
            notice=page.locator("#notice")
            def draft(body):
                assert core._store_voice_draft(body)
                expect(page.locator("#voice-draft-text")).to_have_text("听写："+body)
                expect(button).to_be_enabled()
                return core.snapshot()["voiceDraft"]["id"]
            def click(expected):
                with page.expect_request(lambda r:r.url.endswith("/api/command")) as sent:
                    button.click()
                assert sent.value.post_data_json=={"kind":"take_voice_draft","draftId":expected}
                # The request event can be delivered before its route handler.
                # Pump the browser until the intercepted request is held,
                # rather than accidentally checking the previous request.
                for _ in range(100):
                    if held: break
                    page.wait_for_timeout(10)
                assert len(held)==1
                route=held.pop()
                assert route.request.post_data_json==sent.value.post_data_json
                return route
            def finish(route, status=200, body=None):
                real=route.fetch()
                assert real.status==status,real.text()
                if body is None:
                    route.fulfill(response=real)
                else:
                    route.fulfill(response=real,json=body)

            old=draft("旧听写文字")
            route=click(old)
            # Baseline fills already, even though Host has not seen the request.
            expect(field).to_have_value("",timeout=700)
            assert core._store_voice_draft("更新的听写")
            finish(route,409)
            expect(field).to_have_value("")
            expect(page.locator("#voice-draft-text")).to_have_text("听写：更新的听写")
            expect(button).to_be_enabled()

            # A typed value, including whitespace, is never eligible for handoff.
            field.fill(" ")
            count=len(outgoing)
            button.click()
            expect(notice).to_contain_text("先处理当前输入")
            assert len(outgoing)==count
            expect(field).to_have_value(" ")
            field.fill("")
            button.evaluate("(b)=>b.click()")
            assert len(outgoing)==count,"untrusted synthetic click must not send"

            current=core.snapshot()["voiceDraft"]["id"]
            route=click(current)
            expect(button).to_be_disabled()
            count=len(outgoing)
            button.evaluate("(b)=>b.click()")
            assert len(outgoing)==count
            expect(field).to_have_value("")
            # Host consumes it before fully delivering HTTP. A null polling
            # snapshot here must not reject the exact pending success.
            result=route.fetch()
            assert result.status==200 and result.json()=={"ok":True}
            expect(page.locator("#voice-draft")).to_be_hidden()
            expect(field).to_have_value("")
            route.fulfill(response=result)
            expect(field).to_have_value("更新的听写")
            assert core.snapshot()["taskId"] is None

            for case in ("typed", "typed_erased", "closed_opened", "newer_draft", "mute", "network", "bad_ack", "timeout"):
                field.fill("")
                rid=draft("不应自动重现："+case)
                route=click(rid)
                expect(field).to_have_value("")
                if case in ("typed","typed_erased"):
                    field.fill("我的手动内容")
                    if case=="typed_erased": field.fill("")
                    finish(route)
                    expect(field).to_have_value("我的手动内容" if case=="typed" else "")
                elif case=="closed_opened":
                    page.get_by_role("button",name="收起对话",exact=True).click()
                    page.locator("#summon").click()
                    finish(route)
                elif case=="newer_draft":
                    result=route.fetch()
                    assert result.status==200
                    assert core._store_voice_draft("新听写已抵达")
                    expect(page.locator("#voice-draft-text")).to_have_text("听写：新听写已抵达")
                    route.fulfill(response=result)
                elif case=="mute":
                    core.mute_voice()
                    expect(page.locator("#voice-draft")).to_be_hidden()
                    finish(route,409)
                    core.voice.active=True
                elif case=="network":
                    route.abort("failed")
                    expect(notice).to_contain_text("未能确认")
                elif case=="bad_ack":
                    finish(route,200,{"ok":False})
                    expect(notice).to_contain_text("未能确认")
                elif case=="timeout":
                    expect(notice).to_contain_text("超时",timeout=5200)
                    try:route.abort("timedout")
                    except Exception:pass  # Fetch is already aborted by the web bridge.
                if case!="typed":
                    expect(field).to_have_value("")
                assert core.snapshot()["taskId"] is None
            assert [o["kind"] for o in outgoing]==["take_voice_draft"]*len(outgoing)
            assert outside==[] and errors==[]
            print("PASS actual Host+Chromium: exact draft success, 409, typing/erase, switch, new ID, mute, disconnect, bad JSON, timeout; no auto-send")
        finally:
            page.close();browser.close();server.shutdown();server.server_close();thread.join()


if __name__=="__main__":
    run()

