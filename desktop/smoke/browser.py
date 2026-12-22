"""Real browser + real durable local state; no mock success from target OS."""
import os
from pathlib import Path
import sys
import tempfile
import threading

from playwright.sync_api import expect, sync_playwright
from desktop.assistant import Assistant
from desktop.host import Host, make_server

def main():
    with tempfile.TemporaryDirectory() as t, sync_playwright() as p:
        db = Path(t) / "state.db"
        s = make_server(Host(Assistant(db),enable_draft=True))
        thread = threading.Thread(target=s.serve_forever, daemon=True)
        thread.start()
        browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM", "/usr/bin/chromium"))
        try:
            for width, height in ((320, 580), (1280, 760)):
                page = browser.new_page(viewport={"width": width,"height":height})
                errors=[]
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.goto(s.origin + "/#" + s.token)
                expect(page.locator("#phase-name")).to_have_text("待命" if width == 320 else ("未完成" if sys.platform.startswith("linux") else "已完成"))
                page.locator("#summon").click()
                def send(text):
                    page.locator("#message").fill(text)
                    page.locator("#send").click()
                assert s.core._store_voice_draft("打开计算器，算三十七乘二十四")
                expect(page.locator("#voice-draft-text")).to_contain_text("三十七乘二十四")
                st = page.locator("#phase-name").inner_text()
                page.locator("#use-voice-draft").click()
                expect(page.locator("#message")).to_have_value("打开计算器，算三十七乘二十四")
                expect(page.locator("#phase-name")).to_have_text(st)
                assert s.core.snapshot()["taskId"] is None
                page.locator("#send").click()
                expect(page.locator("#phase-name")).to_have_text("等你授权")
                page.locator("#deny").click()
                expect(page.locator("#detail")).to_contain_text("未操作")
                send("记住浏览器宽度是" + str(width))
                expect(page.locator("#detail")).to_contain_text("已记住")
                assert str(width) in Assistant(db).handle("查看记忆")["text"]
                send("一秒后提醒我喝水")
                expect(page.locator("#detail")).to_contain_text("本地提醒")
                expect(page.locator("#reminder-text")).to_have_text("喝水")
                page.locator("#dismiss").click()
                expect(page.locator("#reminder")).to_be_hidden()
                assert not Assistant(db).due()
                if sys.platform.startswith("linux"):
                    send("计算37×24")
                    page.locator("#approve").click()
                    expect(page.locator("#detail")).to_contain_text("本系统没有可用")
                    assert "888" not in Assistant(db).handle("上次结果")["text"]
                if sys.platform.startswith("linux"):
                    send("在系统编辑器写未保存草稿：测试草稿")
                    expect(page.locator("#phase-name")).to_have_text("等你授权")
                    expect(page.locator("#detail")).to_contain_text("草稿恢复数据")
                    page.locator("#deny").click()
                    expect(page.locator("#detail")).to_have_text("已取消，未操作系统编辑器。")
                    send("在系统编辑器写未保存草稿：同一份测试草稿")
                    page.locator("#approve").click()
                    expect(page.locator("#detail")).to_contain_text("没有可用的系统编辑器")
                    assert s.core.snapshot()["receipt"]["status"] == "unavailable"
                    assert "同一份测试草稿" not in str(s.core.snapshot())
                assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
                assert not errors, errors
                page.close()
                print(f"{width}x{height}: real UI + local DB + approval/denial/unsupported path passed")
        finally:
            browser.close()
            s.shutdown()
            s.server_close()

if __name__ == "__main__":
    main()
