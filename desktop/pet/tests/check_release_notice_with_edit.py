"""One focused Chromium case with release, missing, late, and missing-revoke variants."""
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic

from playwright.sync_api import Error, expect, sync_playwright
from desktop.assistant import Assistant
from desktop.host import Host, make_server
from desktop.pet.tests.check_dictation_panel_fixture import Synthetic
from desktop.voice.dictation_panel_fixture import DictationPanelFixture

MANUAL = "手动改写，不应该被覆盖"


def run(browser, mode):
    with TemporaryDirectory() as folder:
        fake = Synthetic()
        fake.fail_next_close = True
        core = Host(Assistant(Path(folder)/"db"), dictation_fixture=DictationPanelFixture(fake.start, fake.decode))
        with make_server(core) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            page = browser.new_page(viewport={"width":376, "height":494}, reduced_motion="reduce")
            sent, outside, held_revoke, held_status, observed = [], [], [], [], []
            revoke_at = None
            editing = True

            def route(r):
                nonlocal revoke_at
                request = r.request
                if not request.url.startswith(server.origin+"/"):
                    outside.append(request.url)
                    r.abort()
                    return
                if request.method != "POST":
                    r.continue_()
                    return
                body = request.post_data_json
                op = body.get("op") or body.get("kind")
                sent.append((op, body))
                if op == "revoke" and revoke_at is None:
                    revoke_at = len(sent)-1
                    held_revoke.append((r, r.fetch()))
                    return
                if editing and op == "status" and revoke_at is not None:
                    # Read the actual HTTP receipt, not one written by the test.
                    raw = r.fetch()
                    observed.append((raw.status, raw.json()))
                    if mode == "late":
                        held_status.append((r, raw))
                    elif mode == "missing":
                        r.abort()
                    else:
                        r.fulfill(response=raw)
                    return
                r.continue_()

            def wait(fn, deadline=3):
                end = monotonic()+deadline
                while not fn() and monotonic()<end:
                    page.wait_for_timeout(20)
                assert fn()

            page.route("**/*", route)
            try:
                page.goto(core._dictation_panel.url_for_test(server.origin, server.token))
                page.locator("#summon").click()
                control, status, field = (page.locator("#"+i) for i in
                   ("one-dictation-start", "one-dictation-status", "message"))
                expect(control).to_be_enabled()
                control.click()
                expect(status).to_contain_text("正在接收本次合成音频")
                expect(field).to_have_value("")
                field.fill(MANUAL)
                field.fill(MANUAL+"。")  # repeated edits must not schedule more reads
                field.fill(MANUAL)
                field.press("ArrowLeft")
                cursor = field.evaluate("e=>e.selectionStart")
                wait(lambda: bool(held_revoke))
                wait(lambda: core._dictation_panel._controller.view()["stage"] == "dictation_release_unknown")
                page.wait_for_timeout(120)
                assert revoke_at is not None and observed == [], "must not observe before revoke ACK"
                pending, reply = held_revoke.pop()
                assert reply.status==200 and reply.json()=={"ok":True}
                if mode == "missing-revoke":
                    pending.abort()
                else:
                    pending.fulfill(response=reply)
                if mode in ("normal","late","missing"):
                    wait(lambda:len(observed)==1)
                if mode == "late":
                    wait(lambda:len(held_status)==1)
                    page.wait_for_timeout(700)  # genuine read now exceeds the real 550ms request deadline
                    delayed, receipt = held_status[0]
                    try:
                        delayed.fulfill(response=receipt)
                    except Error:
                        pass  # disposed after actual client abort is expected
                page.wait_for_timeout(760)
                expect(field).to_have_value(MANUAL)
                expect(field).to_be_focused()
                assert field.evaluate("e=>e.selectionStart") == cursor
                expect(control).to_be_disabled()
                expect(page.locator("#one-dictation-text")).to_be_hidden()
                expect(page.locator("#one-dictation-take")).to_be_hidden()
                warning = page.get_by_role("status").filter(has_text="未能确认合成录音已释放，不能再开始")
                has_warning = warning.count()==1 and warning.is_visible()
                reads = [b for op,b in sent[revoke_at+1:] if op=="status"]
                if mode in ("normal","late","missing"):
                    assert len(reads)==1 and len(observed)==1
                    old = sent[revoke_at][1]
                    assert reads[0] == {"op":"status","page":old["page"],"generation":old["generation"]}
                    assert observed[0]==(200,{"ok":True,"generation":old["generation"],"stage":"dictation_release_unknown",
                                             "lease":False,"grant":None,"draft":None,"attempt":None,"taken":None})
                else:
                    assert not reads and not observed
                if mode in ("legacy","missing-revoke","late","missing"):
                    assert not has_warning
                    if mode!="legacy":
                        expect(status).to_have_text("已保留当前输入。本次听写不会填入，录音释放尚未核实。")
                else:
                    expect(warning).to_be_visible()
                assert "已关闭" not in status.text_content()
                print(f"{mode}: edited value/focus/caret untouched; unknown warning={has_warning}; old-generation read-only status POSTs={len(reads)}",flush=True)
                # Explicitly clear this synthetic user input only after checking
                # retention. With the usual eligibility requirement met again,
                # release-unknown still suppresses real pointer activation.
                editing = False
                field.fill("")
                expect(warning).to_be_visible()
                expect(control).to_be_disabled()
                expect(page.locator("#one-dictation-cancel")).to_be_hidden()
                control.scroll_into_view_if_needed()
                box = control.bounding_box()
                assert box is not None
                page.mouse.click(box["x"]+box["width"]/2, box["y"]+box["height"]/2)
                page.wait_for_timeout(400)
                actions = [op for op,_ in sent if op!="status"]
                assert actions==["start","revoke"],sent
                assert len(fake.devices)==1 and not fake.decodes and not outside
                assert core.snapshot()["taskId"] is None
                print(f"{mode}: zero restart/take/text/approve, one synthetic capture, zero decodes",flush=True)
            finally:
                fake.open_gate.set()
                fake.decode_gate.set()
                core.begin_shutdown()
                for device in fake.devices:
                    device.fail_close=False
                for capture in fake.owned:
                    capture.close()
                browser.close()
                server.shutdown()
                thread.join(3)


if __name__ == "__main__":
    with sync_playwright() as playwright:
        for mode in sys.argv[1:] or ["normal","missing","late","missing-revoke"]:
            browser = playwright.chromium.launch(executable_path=os.environ["CHROMIUM_BIN"], chromium_sandbox=True)
            run(browser, mode)
