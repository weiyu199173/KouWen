"""Actual Host + real Chromium: a fresh edit must keep its focus during polling."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread

from playwright.sync_api import expect, sync_playwright

from desktop.assistant import Assistant
from desktop.host import Host, make_server

FIRST = "计算 8 + 13"
NEWER = "这条新草稿要继续输入"
BASELINE = os.getenv("XUKONG_EXPECT_FOCUS_REGRESSION") == "1"

class Executor:
    def __init__(self):
        self.entered, self.release = Event(), Event()
        self.calls = []
    def __call__(self,a,op,b,*,approved,cancelled,on_event):
        self.calls.append((a,op,b,approved))
        self.entered.set()
        if self.release.wait(8) and cancelled():
            return {"status":"stopped","submitted":["clear"]}
        return {"status":"unverified"}

def run():
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        fixture=Executor()
        core=Host(Assistant(Path(tmp)/"scratch.sqlite3"),executor=fixture)
        server=make_server(core)
        thread=Thread(target=server.serve_forever,daemon=True)
        thread.start()
        browser=pw.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN"),chromium_sandbox=True)
        page=browser.new_page(viewport={"width":240,"height":160},reduced_motion="reduce",forced_colors="active")
        errors, outside, held, outbound = [], [], [], []
        hold=True
        frozen=None
        def route(req):
            if not req.request.url.startswith(server.origin+"/"):
                outside.append(True);req.abort();return
            if frozen is not None and req.request.url.endswith("/api/state"):
                req.fulfill(json=frozen);return
            if req.request.url.endswith("/api/command"):
                outbound.append(req.request.post_data_json)
                if hold and req.request.post_data_json.get("kind")=="text":
                    held.append(req);return
            req.continue_()
        def wait_request():
            for _ in range(80):
                if held:break
                page.wait_for_timeout(10)
            assert len(held)==1
            return held.pop()
        page.route("**/*",route)
        page.on("pageerror",lambda e:errors.append(str(e)))
        try:
            page.goto(f"{server.origin}/#{server.token}")
            field, readout, state = page.locator("#message"), page.locator("#phase-line"), page.locator("#phase-name")
            page.keyboard.press("Tab")
            expect(page.locator("#summon")).to_be_focused()
            page.keyboard.press("Enter")
            expect(field).to_be_focused()
            page.keyboard.insert_text(FIRST)
            page.keyboard.press("Enter")
            request=wait_request()
            assert core.snapshot()["taskId"] is None
            assert request.request.post_data_json == {"kind":"text","text":FIRST}
            page.keyboard.press("Control+a")
            page.keyboard.insert_text(NEWER)
            page.keyboard.press("ArrowLeft")
            cursor=field.evaluate("i=>i.selectionStart")
            expect(field).to_be_focused()
            response=request.fetch()
            assert response.status==200
            if BASELINE:
                assert response.json()=={"ok":True}
            else:
                assert response.json()=={"ok":True,"reviewTaskId":core.snapshot()["taskId"]}
            # Poll the real pending task before delivering the original HTTP ACK.
            expect(state).to_have_text("等你授权")
            if BASELINE:
                expect(readout).to_be_focused()
                expect(field).to_have_value(NEWER)
                print("BASELINE reproduced: fresh draft still present but focused message becomes phase-line on poll before ACK")
                request.fulfill(response=response)
                return
            expect(field).to_be_focused()
            request.fulfill(response=response)
            expect(page.locator("#composer-status")).to_contain_text("保留当前编辑")
            expect(field).to_be_focused()
            assert field.evaluate("i=>i.selectionStart")==cursor and fixture.calls==[]
            page.keyboard.insert_text("继续")
            assert "继续" in field.input_value()
            expect(field).to_be_focused()

            # The exact same pending task may be denied out of band; the
            # acknowledgement still has no authority to interrupt the editor.
            tid=core.snapshot()["taskId"]
            assert core.stop(tid,deny=True)
            expect(state).to_have_text("已取消，未开始")
            expect(field).to_be_focused()

            # Changing then restoring identical text is still an edit.
            # A user going elsewhere (here Mic without activating it) also
            # deliberately relinquishes the original focus handoff.
            for mode in ("undo-by-retyping", "switch-focus"):
                field.focus()
                page.keyboard.press("Control+a")
                page.keyboard.insert_text(FIRST)
                page.keyboard.press("Enter")
                request=wait_request()
                if mode=="undo-by-retyping":
                    page.keyboard.press("Control+a")
                    page.keyboard.insert_text("放弃这次输入")
                    page.keyboard.press("Control+a")
                    page.keyboard.insert_text(FIRST)
                    current=field
                else:
                    page.keyboard.press("Tab")  # Send is pending; next is Mic, not an approval
                    current=page.locator("#voice")
                expect(current).to_be_focused()
                response=request.fetch()
                assert response.status==200 and response.json()=={"ok":True,"reviewTaskId":core.snapshot()["taskId"]}
                expect(state).to_have_text("等你授权")
                expect(current).to_be_focused()
                request.fulfill(response=response)
                expect(page.locator("#composer-status")).to_contain_text("确认接收")
                expect(current).to_be_focused()
                if mode=="undo-by-retyping":
                    expect(field).to_have_value(FIRST)
                assert not fixture.calls
                assert core.stop(core.snapshot()["taskId"],deny=True)
                expect(state).to_have_text("已取消，未开始")

            # Test browser composition events and actual Enter/CJK input,
            # not a physical OS IME. No pending task is authorized by IME.
            field.focus()
            page.keyboard.press("Control+a")
            field.dispatch_event("compositionstart")
            page.keyboard.insert_text("输入法还没提交")
            count=len(outbound)
            page.keyboard.press("Enter")
            page.wait_for_timeout(100)
            assert len(outbound)==count and not held
            assert core.command({"kind":"text","text":FIRST})
            expect(state).to_have_text("等你授权")
            expect(field).to_be_focused()
            expect(field).to_have_value("输入法还没提交")
            assert not fixture.calls
            field.dispatch_event("compositionend")
            assert core.stop(core.snapshot()["taskId"],deny=True)
            expect(state).to_have_text("已取消，未开始")

            # With poll first, an untouched composer remains active until
            # the actual ACK for that exact pending review is delivered.
            page.keyboard.press("Control+a")
            page.keyboard.insert_text(FIRST)
            page.keyboard.press("Enter")
            request=wait_request()
            response=request.fetch()
            tid=core.snapshot()["taskId"]
            assert response.status==200 and response.json()=={"ok":True,"reviewTaskId":tid}
            expect(state).to_have_text("等你授权")
            expect(field).to_be_focused()
            request.fulfill(response=response)
            expect(readout).to_be_focused()
            assert core.stop(tid,deny=True)
            expect(state).to_have_text("已取消，未开始")
            field.focus()

            # Missing, malformed and well-formed wrong IDs may still mean
            # ordinary text was accepted. None owns this task's focus.
            for replacement in (None, "A"*24, "0"*24):
                page.keyboard.insert_text(FIRST)
                page.keyboard.press("Enter")
                request=wait_request()
                response=request.fetch()
                tid=core.snapshot()["taskId"]
                assert response.status==200 and response.json()=={"ok":True,"reviewTaskId":tid}
                expect(state).to_have_text("等你授权")
                verdict = {"ok":True}
                if replacement is not None:
                    verdict["reviewTaskId"] = replacement if replacement!=tid else "1"*24
                request.fulfill(response=response,json=verdict)
                expect(page.locator("#composer-status")).to_contain_text("本机助手已确认接收")
                expect(field).to_have_value("")
                expect(field).to_be_focused()
                assert not fixture.calls
                assert core.stop(tid,deny=True)
                expect(state).to_have_text("已取消，未开始")

            # An untouched local keyboard submission moves to the
            # non-actionable readout only after both exact local ACK and
            # a matching pending task, even when ACK is the first to arrive.
            hold=False
            frozen=core.snapshot()
            page.keyboard.press("Control+a")
            page.keyboard.insert_text(FIRST)
            page.keyboard.press("Enter")
            expect(page.locator("#composer-status")).to_contain_text("本机助手已确认接收")
            expect(field).to_be_focused()
            expect(state).to_have_text("已取消，未开始")
            frozen=None
            expect(state).to_have_text("等你授权")
            expect(readout).to_be_focused()
            page.keyboard.press("Enter")
            assert not fixture.calls
            page.keyboard.press("Tab")
            expect(page.locator("#approve")).to_be_focused()
            page.keyboard.press("Enter")
            expect(state).to_have_text("执行中")
            assert fixture.entered.is_set() and fixture.calls==[(8,"+",13,True)]

            # A pause/stop requested by an independent control is live status,
            # but never takes focus or a caret away from a fresh edit.
            field.focus()
            page.keyboard.insert_text(NEWER)
            page.keyboard.press("ArrowLeft")
            cursor=field.evaluate("i=>i.selectionStart")
            assert core.stop_current()
            expect(state).to_have_text("停止中，等待回执")
            expect(page.locator("#detail")).to_have_attribute("role","status")
            expect(page.locator("#detail")).to_contain_text("等待执行器")
            assert "status:" in page.locator("#detail").aria_snapshot()
            expect(page.locator("#stop")).to_have_accessible_name("等待停止回执")
            expect(page.locator("#stop")).to_be_visible()
            expect(field).to_be_focused()
            assert field.evaluate("i=>i.selectionStart")==cursor
            assert not core.snapshot()["receipt"]
            fixture.release.set()
            expect(state).to_have_text("已停止")
            expect(field).to_be_focused()
            expect(field).to_have_value(NEWER)
            assert core.snapshot()["receipt"]["stopConfirmed"] is True
            page.keyboard.press("Escape")
            expect(page.locator("#panel")).to_be_hidden()
            expect(page.locator("#summon")).to_be_focused()

            # Two actual browser contexts: A's ordinary Help ACK is no
            # authority for B's independently-created Calculator review.
            page.keyboard.press("Enter")
            expect(field).to_be_focused()
            hold=True
            frozen=core.snapshot()
            page.keyboard.press("Control+a")
            page.keyboard.insert_text("你能做什么")
            page.keyboard.press("Enter")
            request=wait_request()
            response=request.fetch()
            assert response.status==200 and response.json()=={"ok":True}
            assert core.snapshot()["taskId"] is None
            other=browser.new_page(viewport={"width":240,"height":160})
            def second_route(r):
                if r.request.url.startswith(server.origin+"/"):
                    r.continue_()
                else:
                    outside.append(True);r.abort()
            other.route("**/*",second_route)
            other.on("pageerror",lambda e:errors.append(str(e)))
            try:
                other.goto(f"{server.origin}/#{server.token}")
                other.locator("#summon").click()
                other.keyboard.insert_text(FIRST)
                other.keyboard.press("Enter")
                expect(other.locator("#phase-name")).to_have_text("等你授权")
                other_task = core.snapshot()["taskId"]
                assert other_task is not None
                frozen=None
                expect(state).to_have_text("等你授权")
                expect(field).to_be_focused()
                request.fulfill(response=response)
                expect(page.locator("#composer-status")).to_contain_text("本机助手已确认接收")
                expect(field).to_have_value("")
                expect(field).to_be_focused()
                assert core.snapshot()["taskId"]==other_task and len(fixture.calls)==1
                assert core.stop(other_task,deny=True)
            finally:
                other.close()
            assert not outside and not errors
            print("PASS actual Host + sandboxed Chromium 240x160: exact review ID in both ACK/poll orders; missing/bad/mismatched and cross-panel IDs cannot move focus; draft/caret, manual Tab, composition, trusted approval and stop unaffected")
        finally:
            fixture.release.set()
            page.unroute_all(behavior="ignoreErrors")
            page.close();browser.close()
            server.shutdown();server.server_close();thread.join()

if __name__=="__main__":
    run()
