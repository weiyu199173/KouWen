"""Real Chromium: two pages of one Host. Only fictional data and explicit read-only planning."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import expect, sync_playwright
from desktop.assistant import Assistant
from desktop.grounding.plan_preview_fixture import canned_stream
from desktop.host import Host, make_server


def run():
    for fixture in (None, canned_stream):
        check_pages(fixture)


def check_pages(fixture):
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        host = Host(Assistant(Path(tmp)/"db"), timeline=True, plan_fixture=fixture)
        with make_server(host) as server:
            worker = Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                browser = pw.chromium.launch(executable_path=os.environ["CHROMIUM_BIN"], chromium_sandbox=True)
                pet, page = browser.new_page(), browser.new_page()
                errors, calls = [], []
                for view in (pet, page):
                    view.on("pageerror", lambda err: errors.append(str(err)))
                    view.on("request", lambda req: calls.append(req.url) if req.method=="POST" else None)
                pet.goto(server.origin+"/#"+server.token)
                pet.locator("#summon").click()
                page.goto(server.origin+"/timeline#"+server.token)
                expect(page.locator("#connection")).to_have_text("本机已连接")
                page.locator("summary").click()
                share = page.locator("#order-preview-share")
                share.click()
                expect(share).to_have_attribute("aria-pressed","true")
                page.locator("#demo").evaluate("el => el.scrollIntoView({block:'center'})")
                page.evaluate("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
                candidate = pet.locator("#order-preview")
                out = page.locator("#candidate")
                row = page.locator("#orders > div").first
                def probe(offset):
                    box = row.bounding_box()
                    page.mouse.move(box["x"]+offset,box["y"]+box["height"]/2)
                    expect(out).to_contain_text("按 P")
                    page.keyboard.press("p")
                probe(25)
                expect(candidate).to_be_visible()
                expect(candidate).to_contain_text("A-017")
                plan = page.locator("#order-plan-fixture")
                if fixture is None:
                    page.keyboard.press("Shift+p")
                    expect(plan).to_be_hidden()
                else:
                    expect(plan).to_contain_text("Shift+P")
                    page.keyboard.press("Shift+p")
                    expect(plan).to_contain_text("核对当前只读指向；显示未确认的只读摘要")
                    assert host.task is None
                    page.keyboard.press("Escape")
                    expect(plan).to_contain_text("宿主已确认取消规划")
                row.evaluate("el=>el.textContent='新订单 X-121'")
                expect(candidate).to_be_hidden()
                probe(35)
                expect(out).to_contain_text("X-121")
                page.wait_for_timeout(500)
                assert "orderPreview" not in host.snapshot()
                expect(candidate).to_be_hidden()
                pet.locator("#order-preview-stop").click()
                expect(share).to_have_attribute("aria-pressed","false")
                assert host.order_preview_scope() is None
                assert calls and all(url==server.origin+"/api/order-preview" for url in calls)
                assert host.task is None and not errors, errors
                browser.close()
            finally:
                server.shutdown()
                worker.join(2)


if __name__ == "__main__":
    run()
