"""Actual browser bridge and pet test. Routes execute no OS action or external request."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
from threading import Thread

from playwright.sync_api import expect, sync_playwright

WEB = Path(__file__).resolve().parents[1] / "web"


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def run():
    server=ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=str(WEB)))
    t=Thread(target=server.serve_forever,daemon=True); t.start()
    try:
        with sync_playwright() as driver:
            browser=driver.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN"))
            page=browser.new_page(viewport={"width":376,"height":494})
            errors=[]
            page.on("pageerror",lambda event:errors.append(event))
            state={"phase":"acting","taskId":"A","x":40,"y":45,"detail":"正在工作"}
            requests=[]
            def get(req):
                req.fulfill(content_type="application/json",body=json.dumps(state))
            def post(req):
                requests.append(req.request.post_data_json)
                req.fulfill(status=409,content_type="application/json",body="{}")
            page.route("**/api/state",get)
            page.route("**/api/command",post)
            page.goto(f"http://127.0.0.1:{server.server_port}/#"+"k"*43)
            expect(page.locator("#agent-pointer")).to_be_visible()
            page.evaluate("window.XukongPet.open()")
            page.get_by_role("button",name="停止任务",exact=True).click()
            expect(page.locator("#notice")).to_have_text(re.compile("未被确认"))
            assert requests == [{"kind":"stop","taskId":"A"}]
            assert page.locator("#phase-name").text_content()=="执行中"

            def show(wanted, **record):
                state.clear();state.update(record)
                expect(page.locator("#phase-name")).to_have_text(wanted)
                assert page.locator("#agent-pointer").is_hidden()
                assert wanted in page.locator("#summon").get_attribute("aria-label")

            show("停止中，等待回执",phase="stopping",taskId="A",x=60,y=65)
            assert page.get_by_role("button",name="等待停止回执").is_disabled()
            page.keyboard.press("Escape")
            assert page.locator("#panel").is_visible()
            assert len(requests)==1
            show("已停止",phase="paused",taskId=None,
                receiptCurrent=True,receipt={"taskId":"A","status":"stopped","stopConfirmed":True},
                reminder={"id":1,"text":"合成提醒"})
            assert page.locator("#reminder").is_visible()
            page.evaluate("""() => window.dispatchEvent(new CustomEvent('xukong-command',
                {detail:{kind:'stop',taskId:'A'},cancelable:true}))""")
            expect(page.locator("#notice")).to_have_text(re.compile("未被确认"))
            assert page.locator("#phase-name").text_content()=="已停止"
            show("已取消，未开始",phase="paused",taskId=None,receiptCurrent=True,receipt={"taskId":"B","status":"not-started"})
            show("已完成，停止未赶上",phase="done",taskId=None,
                receiptCurrent=True,receipt={"taskId":"C","status":"verified","stopRequested":True})
            show("停止状态未确认",phase="paused",taskId=None,detail="错误的已停止模拟")
            assert page.locator("#detail").text_content()=="没有可核验的停止回执。"
            show("未能确认停止",phase="error",taskId=None,
                receiptCurrent=True,receipt={"taskId":"C","status":"unverified","stopRequested":True})
            assert errors == [],errors
            browser.close()
    finally:
        server.shutdown();server.server_close();t.join()
    print("PASS Chromium: stop ack, cancellation, late finish, missing receipt, stale 409, pointer and reminder")


if __name__=="__main__":
    run()


