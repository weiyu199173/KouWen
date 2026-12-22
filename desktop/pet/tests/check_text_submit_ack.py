"""Real Chromium + local Host: composer retains exact editing across delayed/lost receipts."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import os

from playwright.sync_api import expect, sync_playwright

from desktop.assistant import Assistant
from desktop.host import Host, make_server


def run():
    with TemporaryDirectory() as tmp, sync_playwright() as p:
        assistant=Assistant(Path(tmp)/"session.sqlite3")
        core=Host(assistant)
        s=make_server(core)
        thread=Thread(target=s.serve_forever,daemon=True);thread.start()
        browser=p.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN"))
        page=browser.new_page(viewport={"width":376,"height":494})
        errors, held, issued, outside=[],[],[],[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        def route(req):
            if not req.request.url.startswith(s.origin+"/"):
                outside.append(req.request.url);req.abort();return
            if req.request.url.endswith("/api/command"):
                data=req.request.post_data_json
                issued.append(data)
                if data.get("kind")=="text":
                    held.append(req);return
            req.continue_()
        page.route("**/*",route)
        try:
            page.goto(f"{s.origin}/#{s.token}")
            page.locator("#summon").click()
            field=page.locator("#message")
            send=page.locator("#send")
            feedback=page.locator("#composer-status")
            def fire(body, *, keyboard=False):
                field.fill(body)
                count=len(issued)
                with page.expect_request(lambda r:r.url.endswith("/api/command")):
                    if keyboard:field.press("Enter")
                    else:send.click()
                assert len(issued)==count+1
                assert issued[-1]=={"kind":"text","text":body.strip()}
                assert len(held)==1
                return held.pop()
            def accepted(req):
                real=req.fetch()
                assert real.status==200 and real.json()=={"ok":True}
                req.fulfill(response=real)

            # Genuine busy Host denial from pending native approval; no execution.
            assert core.command({"kind":"text","text":"计算 8 + 13"})
            expect(page.locator("#phase-name")).to_have_text("等你授权")
            pending=core.snapshot()["taskId"]
            body="明天上午九点提醒我浇花"
            req=fire(body)
            real=req.fetch()
            assert real.status==409 and real.json()=={"ok":False}
            req.fulfill(response=real)
            expect(field).to_have_value(body,timeout=1100)
            expect(feedback).to_contain_text("未接收")
            assert core.snapshot()["taskId"]==pending
            assert core.stop(pending,deny=True)
            expect(page.locator("#phase-name")).to_have_text("已取消，未开始")

            # Only a successful exact receipt clears the untouched sent input.
            assert core._store_voice_draft("不要在正常提交等待期间填入")
            voice_pick=page.locator("#use-voice-draft")
            expect(voice_pick).to_be_enabled()
            body="  你好  "
            req=fire(body)
            expect(field).to_have_value(body)
            expect(send).to_be_disabled()
            expect(voice_pick).to_be_disabled()
            before=len(issued)
            field.press("Enter")
            page.locator("#composer").evaluate("(f)=>f.requestSubmit()")
            assert len(issued)==before
            accepted(req)
            expect(field).to_have_value("")
            expect(feedback).to_contain_text("确认接收")
            expect(voice_pick).to_be_enabled()

            body="记住先提交的内容"
            req=fire(body,keyboard=True)
            field.fill("这段是新的手动文字")
            accepted(req)
            expect(field).to_have_value("这段是新的手动文字")
            expect(feedback).to_contain_text("保留当前编辑")

            body="记住编辑回原值也不清空"
            req=fire(body)
            field.fill("临时修改")
            field.fill("")
            field.fill(body)
            accepted(req)
            expect(field).to_have_value(body)
            expect(feedback).to_contain_text("保留当前编辑")

            # Host accepts and may act, but transport loses the reply. No auto retry.
            body="记住只有一次的合成连接故障"
            req=fire(body)
            real=req.fetch()
            assert real.status==200 and real.json()=={"ok":True}
            after=len(issued)
            req.abort("failed")
            expect(feedback).to_contain_text("未能确认")
            expect(field).to_have_value(body)
            expect(page.locator("#detail")).to_contain_text("已记住")
            assert len(issued)==after
            page.set_viewport_size({"width":240,"height":160})
            assert feedback.evaluate("""(e)=>{e.style.fontSize='21px';return e.clientWidth>0&&
                   e.scrollWidth<=e.clientWidth+1&&e.getBoundingClientRect().height>27;}""")
            assert page.evaluate("()=>document.documentElement.scrollWidth<=innerWidth")
            assert not field.evaluate("(e)=>e.readOnly")
            page.set_viewport_size({"width":376,"height":494})

            body="记住坏回执不是成功"
            req=fire(body)
            real=req.fetch()
            assert real.status==200
            req.fulfill(response=real,json={"ok":False})
            expect(feedback).to_contain_text("未能确认")
            expect(field).to_have_value(body)

            body="记住晚到确认不得清空"
            req=fire(body)
            real=req.fetch()
            assert real.status==200
            after=len(issued)
            expect(feedback).to_contain_text("超时",timeout=5000)
            try:req.abort("timedout")
            except Exception:pass
            expect(field).to_have_value(body)
            assert len(issued)==after

            # Do not turn an IME-confirmation Enter into submit. Chromium
            # receives real keyboard events surrounded by synthetic composition.
            field.fill("真实输入仍可继续")
            field.dispatch_event("compositionstart")
            before=len(issued)
            field.press("Enter")
            page.locator("#composer").evaluate("(f)=>f.requestSubmit()")
            assert len(issued)==before
            expect(field).to_have_value("真实输入仍可继续")
            field.dispatch_event("compositionend")
            with page.expect_request(lambda r:r.url.endswith("/api/command")):
                field.press("Enter")
            assert len(held)==1
            accepted(held.pop())
            expect(field).to_have_value("")
            assert core.snapshot()["taskId"] is None
            assert outside==[] and errors==[]
            print("PASS actual Host + Chromium: 409 preserve, exact receipt clear, in-flight dedupe, edits and restored text, lost actual acceptance, bad ACK, deadline, IME; no external HTTP")
        finally:
            page.close();browser.close();s.shutdown();s.server_close();thread.join()


if __name__=="__main__":
    run()

