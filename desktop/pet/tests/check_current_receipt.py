"""Actual Host + Chromium: an old task receipt cannot headline newer replies."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
import os

from playwright.sync_api import expect, sync_playwright

from desktop.assistant import Assistant
from desktop.host import Host, MockTextFixture, make_server
from desktop.native.macos_overlay import SCRIPT as MAC_PANEL_RELAY
from desktop.native.stop_projection import windows_labels
from desktop.native.windows_projection import PHASES


class CalculatorReceiptFixture:
    """Only explicit synthetic local readbacks; no desktop discovery or input."""
    def __init__(self):
        self.started, self.release = Event(), Event()
        self.calls = []

    def __call__(self, a, op, b, *, approved, cancelled, on_event):
        self.calls.append((a,op,b,approved))
        assert approved is True and op=="+" and (a,b) in {(3,4),(9,1),(2,8)}
        on_event({"stage":"target","control":"clear","space":"macos-ax-screen",
                  "screen_x":120,"screen_y":110})
        on_event({"stage":"invoked","control":"clear"})
        self.started.set()
        assert self.release.wait(8) and cancelled()
        if a==3:
            return {"status":"verified","evidence":"native-calculator-display",
                    "result":7,"submitted":["clear","3","+","4","="]}
        return {"status":"stopped" if a==9 else "unverified","submitted":["clear"]}


def run():
    with TemporaryDirectory() as scratch, sync_playwright() as p:
        fixture=CalculatorReceiptFixture()
        mock_calls=[]
        def synthetic_mock_error(messages):
            mock_calls.append(messages)
            raise RuntimeError("synthetic fixture only")
        core=Host(Assistant(Path(scratch)/"state.sqlite3"),executor=fixture,
                  external_mock=MockTextFixture(synthetic_mock_error))
        server=make_server(core)
        thread=Thread(target=server.serve_forever,daemon=True);thread.start()
        browser=p.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN"))
        page=browser.new_page(viewport={"width":376,"height":494})
        errors, outside=[],[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.route("**/*",lambda r:r.continue_() if r.request.url.startswith(server.origin+"/") else
                   (outside.append(r.request.url),r.abort()))
        try:
            page.goto(f"{server.origin}/#{server.token}")
            # Run the exact Mac panel's JS spread relay under Chromium. This
            # is not a test of AppKit/WKWebView or macOS window behavior.
            page.evaluate("""() => {
                window.webkit={messageHandlers:{xukongOverlayLayout:{postMessage() {}}}};
            }""")
            page.evaluate(MAC_PANEL_RELAY)
            page.locator("#summon").click()
            field=page.locator("#message")
            headline=page.locator("#phase-name")
            detail=page.locator("#detail")
            def send(text):
                field.fill(text)
                page.locator("#send").click()
                expect(field).to_have_value("")
            def stop_case(query, final, receipt_status):
                fixture.started.clear()
                fixture.release.clear()
                send(query)
                expect(headline).to_have_text("等你授权")
                tid=core.snapshot()["taskId"]
                assert tid
                page.locator("#approve").click()
                expect(headline).to_have_text("执行中")
                assert fixture.started.is_set()
                assert core.pointer()["taskId"]==tid
                page.locator("#stop").click()
                expect(headline).to_have_text("停止中，等待回执")
                pending=core.snapshot(native=True)
                assert pending["taskId"]==tid and core.pointer() is None
                assert not pending["receipt"]
                fixture.release.set()
                expect(headline).to_have_text(final)
                state=core.snapshot(native=True)
                receipt=state["receipt"]
                assert receipt["taskId"]==tid and receipt["status"]==receipt_status
                assert receipt["stopRequested"] is True
                assert receipt["stopConfirmed"] is (receipt_status=="stopped")
                return receipt
            def windows_state(expected,current):
                state=core.snapshot(native=True)
                assert state["receiptCurrent"] is current
                status,chip,accessible,tooltip=windows_labels(state,PHASES[state["phase"]])
                assert status==expected and expected in accessible and expected in tooltip
                return state

            late=stop_case("计算 3 + 4","已完成，停止未赶上","verified")
            assert late["result"]==7
            assert windows_state("已完成，停止未赶上",True)["receipt"]==late
            assert not core.command({"kind":"text","text":" "})
            assert windows_state("已完成，停止未赶上",True)["receipt"]==late
            # Baseline root defect: this heading still used the older receipt.
            send("查看提醒")
            expect(detail).to_contain_text("提醒")
            expect(headline).to_have_text("已完成",timeout=1300)
            assert windows_state("已完成",False)["receipt"]==late
            assert not core.snapshot()["taskId"]
            send("你能做什么")
            expect(detail).to_contain_text("本机文字")
            expect(headline).to_have_text("已完成")
            assert windows_state("已完成",False)["receipt"]==late

            send("在系统编辑器写一份未保存草稿：只是合成案例")
            expect(detail).to_contain_text("未启用")
            expect(headline).to_have_text("未完成")
            assert windows_state("未完成",False)["receipt"]==late
            page.locator("#voice").click()
            expect(detail).to_contain_text("麦克风未开启")
            expect(headline).to_have_text("未完成")
            assert windows_state("未完成",False)["receipt"]==late
            assert len(fixture.calls)==1

            stopped=stop_case("计算 9 + 1","已停止","stopped")
            assert windows_state("已停止",True)["receipt"]==stopped
            send("功能说明")
            expect(headline).to_have_text("已完成")
            assert windows_state("已完成",False)["receipt"]==stopped

            unknown=stop_case("计算 2 + 8","未能确认停止","unverified")
            assert windows_state("未能确认停止",True)["receipt"]==unknown
            send("在系统编辑器写一份未保存草稿：另一个合成案例")
            expect(headline).to_have_text("未完成")
            assert windows_state("未完成",False)["receipt"]==unknown

            field.fill("联调服务的合成失败")
            page.locator("#external-preview").click()
            expect(page.locator("#external-payload")).to_have_text("联调服务的合成失败")
            assert not mock_calls
            page.locator("#external-confirm").click()
            expect(detail).to_contain_text("没有收到可用的模拟答复")
            expect(headline).to_have_text("未完成")
            windows_state("未完成",False)
            assert len(mock_calls)==1 and len(fixture.calls)==3

            send("计算 7 + 6")
            expect(headline).to_have_text("等你授权")
            old=core.snapshot()["taskId"]
            page.locator("#deny").click()
            expect(headline).to_have_text("已取消，未开始")
            assert windows_state("已取消，未开始",True)["receipt"]=={"taskId":old,"status":"not-started"}
            assert len(fixture.calls)==3 and not core.snapshot()["taskId"]
            assert errors==[] and outside==[]
            print("PASS actual Host + Chromium: receipt pending/late/stopped/unverified/denied, help/list/known errors retain history without old headline; Windows pure projection + Mac JS relay in Chromium")
        finally:
            fixture.release.set()
            page.close();browser.close();server.shutdown();server.server_close();thread.join()


if __name__=="__main__":
    run()

