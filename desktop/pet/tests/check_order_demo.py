"""Real Chromium and Host, fictional rows and injected speech timing only."""
import json
import os
from threading import Thread
import time

from playwright.sync_api import expect, sync_playwright

from desktop.host import Host, make_server


def run():
    host = Host(None, timeline=True)
    with make_server(host) as server, sync_playwright() as pw:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN"), chromium_sandbox=True)
            page = browser.new_page()
            errors, payloads = [], []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on("request", lambda req: payloads.append(req.post_data) if req.method == "POST" else None)
            page.goto(server.origin + "/timeline#" + server.token)
            expect(page.locator("#connection")).to_have_text("本机已连接")
            page.locator("summary").click()
            page.locator("#demo").evaluate("panel => panel.scrollIntoView({block: 'center'})")
            page.evaluate("new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
            out = page.locator("#candidate")
            rows = page.locator("#orders > div")

            def point(index, offset=0):
                box = rows.nth(index).bounding_box()
                page.mouse.move(box["x"] + box["width"]/2 + offset, box["y"] + box["height"]/2)
                expect(out).to_contain_text("按 P")

            def probe(index, expected):
                point(index)
                page.keyboard.press("p")
                expect(out).to_contain_text(expected)
                expect(page.locator(".hit")).to_have_count(1)

            expect(out).to_contain_text("重新指示")
            assert not payloads
            # Simulate a visible but inactive page, then regain focus without
            # another pointer sample. P must not reuse that observation.
            page.evaluate("Object.defineProperty(document, 'hasFocus', {configurable:true, value:()=>false}); void 0")
            box = rows.first.bounding_box()
            page.mouse.move(box["x"] + 12, box["y"] + 10)
            expect(out).to_contain_text("失去焦点")
            page.evaluate("delete document.hasFocus")
            page.keyboard.press("p")
            expect(out).to_contain_text("失去焦点")
            assert not payloads
            probe(0, "A-017")
            expect(out).to_contain_text("只命中这一行")
            probe(1, "B-025")
            page.locator("#reorder").click()
            expect(out).to_contain_text("订单布局或内容已变化")
            page.keyboard.press("p")
            expect(page.locator(".hit")).to_have_count(0)
            expect(out).to_contain_text("重新指示")
            probe(0, "B-025")
            page.locator("#orders").evaluate("list => list.scrollTop = list.scrollHeight")
            expect(page.locator(".hit")).to_have_count(0)
            probe(5, "F-063")
            page.locator("#cards").click()
            page.evaluate("document.body.style.zoom = '1.25'; document.querySelector('#demo').scrollIntoView({block:'center'})")
            page.wait_for_timeout(100)
            probe(1, "A-017")
            host.timeline.record(1, "voice", "preview")
            expect(out).to_contain_text("临时转写中")
            expect(page.locator(".hit")).to_have_count(0)
            # Reuse the original sample, never a new point from a late decode.
            page.wait_for_timeout(100)
            end = time.monotonic_ns()
            host.timeline.record(1, "voice", "speech", end-50000000, last_voiced_ns=end)
            expect(out).to_contain_text("等待整句识别")
            expect(page.locator(".hit")).to_have_count(0)
            host.timeline.record(1, "voice", "decoded", order_cue="select")
            expect(out).to_contain_text("语句 1")
            expect(out).to_contain_text("A-017")
            # A moved pointer cannot be used for the previous utterance.
            point(0)
            host.timeline.record(2, "voice", "speech", end-50000000, last_voiced_ns=end)
            expect(out).to_contain_text("重新指示")

            for revision, cue, message in ((3, "reject", "排除"), (4, "cancel", "已取消"),
                                           (5, "unknown", "指代不明确")):
                point(1, revision * 2)
                page.wait_for_timeout(110)
                end = time.monotonic_ns()
                host.timeline.record(revision, "voice", "speech", end-50000000, last_voiced_ns=end)
                host.timeline.record(revision, "voice", "decoded", order_cue=cue)
                host.timeline.record(revision, "voice", "decoded", order_cue="select")
                expect(out).to_contain_text(message)
                expect(page.locator(".hit")).to_have_count(0)

            # A different dataset reuses the same DOM IDs. Overlapping rows
            # must stay ambiguous, even if one paints over the other.
            page.evaluate("""() => {
              const [first, second] = document.querySelectorAll('[data-row]');
              first.textContent = '流云工坊 X-121';
              second.textContent = '流云工坊 Y-832';
              first.style.gridArea = second.style.gridArea = '1 / 1';
            }""")
            page.evaluate("new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
            point(0, 10)
            page.keyboard.press("p")
            expect(out).to_contain_text("多个候选")
            expect(out).to_contain_text("X-121")
            expect(out).to_contain_text("Y-832")
            expect(page.locator(".hit")).to_have_count(2)
            rows.nth(0).evaluate("row => row.style.visibility = 'hidden'")
            expect(page.locator(".hit")).to_have_count(0)
            probe(1, "Y-832")
            page.evaluate("""() => {
              for (const row of document.querySelectorAll('[data-row]')) row.removeAttribute('style');
            }""")
            page.evaluate("new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")

            # Refuse one poll: clear the preview locally, without creating a task.
            page.route("**/api/timeline", lambda route: route.fulfill(status=503, body=""))
            expect(page.locator("#connection")).to_have_text("连接或时钟不可用")
            expect(out).to_contain_text("本机连接或时钟不可用")
            expect(page.locator(".hit")).to_have_count(0)
            page.unroute("**/api/timeline")
            expect(page.locator("#connection")).to_have_text("本机已连接")
            page.keyboard.press("p")
            expect(page.locator(".hit")).to_have_count(0)

            # Delay completion until the DOM order has changed.
            page.evaluate("""() => {
              const original = window.fetch;
              window.fetch = async (...args) => {
                const res = await original(...args);
                if (args[0] === '/api/order-demo') await new Promise(r => { window.release = r; document.body.dataset.held = 'yes'; });
                return res;
              };
            }""")
            point(1)
            page.keyboard.press("p")
            expect(page.locator("body")).to_have_attribute("data-held", "yes")
            page.evaluate("document.getElementById('orders').prepend(document.querySelectorAll('[data-row]')[1])")
            expect(out).to_contain_text("重新指示")
            page.evaluate("release()")
            page.wait_for_timeout(100)
            expect(page.locator(".hit")).to_have_count(0)
            # Even an intercepted success delivered after the existing 1.5s timeout is stale.
            page.evaluate("delete document.body.dataset.held")
            point(1, 5)
            page.keyboard.press("p")
            expect(page.locator("body")).to_have_attribute("data-held", "yes")
            expect(out).to_contain_text("本机核对超时")
            page.evaluate("release()")
            page.wait_for_timeout(100)
            expect(out).to_contain_text("本机核对超时")
            expect(page.locator(".hit")).to_have_count(0)
            page.locator("summary").click()
            before = len(payloads)
            page.keyboard.press("p")
            assert len(payloads) == before and not host.task and not errors, errors
            for body in payloads:
                assert set(json.loads(body)) == {"layout", "x", "y", "rows"}
            browser.close()
        finally:
            server.shutdown()
            worker.join(2)


if __name__ == "__main__":
    run()
