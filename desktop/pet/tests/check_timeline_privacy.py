"""Observation page privacy. Real Host, real Chromium, synthetic display capture.

复现步骤（失败时按此逐条核对，不要放宽断言）：
1. 从仓库根目录运行 `CHROMIUM_BIN=/usr/local/bin/chromium python3 -m desktop.pet.tests.check_timeline_privacy`。
2. 脚本用真实 Host 起本机服务，打开桌宠页面，再点「时间轴」打开观察页；共享来源替换为合成画布，
   只报告 displaySurface 为 window，因此不会接触真实窗口。
3. 场景一：观察中把指针移进预览图，点「停止观察」，再重新开始共享。断言新一次共享不继承上一次
   的指针：`#pointer` 不再出现「横向」百分比，`#location` 回到「等待指示」，此时报一次语音段只能
   得到「无可用指针」。
4. 场景二：观察中把 `/api/timeline` 的响应人为延迟 350 ms，超过页面 200 ms 的往返上限。断言页面
   立即清空：`#status` 变为「观察已禁用」、`#pointer` 不再显示坐标、预览画布回到 1×1、合成轨道已被
   停止、连接状态标为不可用。
5. 全程记录页面发出的每个请求。断言请求只打到本机来源、全是无正文的 GET、且不含 surfaceX/clientX/
   pointer 之类的坐标字段或 data:image 之类画面内容。

这里只证明本机观察页在上述合成条件下的行为。它不证明真实窗口共享、真实指针事件、真实时钟，也不
代表 Win10/macOS 14 的原生浮窗。
"""
import os
import re
import time
from pathlib import Path
import tempfile
from threading import Thread

from playwright.sync_api import expect, sync_playwright

from desktop.assistant import Assistant
from desktop.host import Host, make_server

FIXTURE = """() => {
  window.surface = 'window';
  window.source = document.createElement('canvas');
  source.width = 320; source.height = 180;
  window.draw = color => {
    const ctx = source.getContext('2d');
    ctx.fillStyle = color; ctx.fillRect(0, 0, 320, 180);
  };
  navigator.mediaDevices.getDisplayMedia = async () => {
    const stream = source.captureStream(10);
    window.track = stream.getVideoTracks()[0];
    track.getSettings = () => ({displaySurface: surface});
    draw('red');
    return stream;
  };
}"""


def run():
    with tempfile.TemporaryDirectory() as root, sync_playwright() as pw:
        host = Host(Assistant(Path(root) / "profile"), timeline=True)
        host.timeline.begin_voice_capture() # Scope for the injected speech diagnostic below.
        with make_server(host) as server:
            worker = Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN"),
                                             chromium_sandbox=True)
                context = browser.new_context()
                page = context.new_page()
                requests = []
                page.on("request", lambda item: requests.append(
                    (item.url, item.method, item.post_data)))
                page.goto(server.origin + "/#" + server.token)
                with context.expect_page() as opened:
                    page.locator("#timeline-link").click(timeout=4000)
                panel = opened.value
                panel.wait_for_load_state()
                panel.on("request", lambda item: requests.append(
                    (item.url, item.method, item.post_data)))
                errors = []
                panel.on("pageerror", lambda error: errors.append(str(error)))
                panel.evaluate(FIXTURE)
                panel.locator("#start").click(timeout=4000)
                expect(panel.locator("#status")).to_contain_text("正在观察")
                panel.evaluate("window.pulse = setInterval(() => draw('red'), 70)")
                expect(panel.locator("#stats")).to_contain_text("关键帧")
                box = panel.locator("#live").bounding_box()

                def point(fraction):
                    panel.mouse.move(box["x"] + fraction * box["width"],
                                     box["y"] + box["height"] / 2)

                point(0.45)
                expect(panel.locator("#pointer")).to_contain_text(re.compile("横向 4[0-9]%"))

                # 场景一 · 停止再共享不继承指针
                panel.locator("#stop").click()
                expect(panel.locator("#pointer")).to_have_text("未记录指针")
                expect(panel.locator("#stats")).to_have_text("无保留画面")
                assert panel.evaluate("document.querySelector('#live').width") == 1
                assert panel.evaluate("track.readyState") == "ended"
                panel.locator("#start").click()
                expect(panel.locator("#status")).to_contain_text("正在观察")
                expect(panel.locator("#pointer")).not_to_contain_text("横向")
                expect(panel.locator("#location")).to_have_text("等待指示")
                expect(panel.locator("#stats")).to_contain_text("关键帧")
                host.timeline.record(1, "voice", "speech")
                expect(panel.locator("#location")).to_contain_text("无可用指针")

                # 场景二 · 往返超时即失同步并清空
                panel.evaluate("clearInterval(pulse); window.pulse = setInterval(() => draw('blue'), 70)")
                expect(panel.locator("#stats")).to_contain_text("关键帧")
                point(0.6)
                expect(panel.locator("#pointer")).to_contain_text("横向")

                def slow(route):
                    time.sleep(.35)
                    route.continue_()

                panel.route("**/api/timeline", slow)
                expect(panel.locator("#status")).to_have_text("观察已禁用", timeout=6000)
                expect(panel.locator("#pointer")).not_to_contain_text("横向")
                expect(panel.locator("#stats")).to_have_text("无保留画面")
                expect(panel.locator("#connection")).to_have_text("连接或时钟不可用")
                assert panel.evaluate("document.querySelector('#live').width") == 1
                assert panel.evaluate("track.readyState") == "ended"

                # 页面请求不含画面或坐标
                assert requests, "没有捕捉到任何请求"
                assert any("/api/timeline" in url for url, _, _ in requests), "没有轮询请求"
                forbidden = ("surfaceX", "surfaceY", "clientX", "clientY", "x=", "y=",
                             "pointer", "data:image", "横向", "base64")
                for url, method, body in requests:
                    assert url.startswith(server.origin + "/"), url
                    assert method == "GET", (method, url)
                    assert body is None, (body, url)
                    assert not any(word in url for word in forbidden), url
                assert not errors, errors
                browser.close()
            finally:
                server.shutdown()
                worker.join(2)


if __name__ == "__main__":
    run()
