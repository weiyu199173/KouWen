"""Real Host and Chromium. Synthetic window, source coordinates and speech timing."""
import os
import re
import time
from pathlib import Path
import tempfile
from threading import Thread
from playwright.sync_api import expect, sync_playwright
from desktop.assistant import Assistant
from desktop.host import Host, make_server
from unittest.mock import patch
from desktop.voice import mic, local_asr
from desktop.voice.test_mic import PortAudio
from desktop.voice.test_controller import wait


def run():
    with tempfile.TemporaryDirectory() as root, sync_playwright() as pw:
        host = Host(Assistant(Path(root)/"profile"), timeline=True)
        host.timeline.begin_voice_capture() # Scoped synthetic timing for direct fixture events.
        with make_server(host) as server:
            worker = Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN"), chromium_sandbox=True)
                context = browser.new_context()
                page = context.new_page()
                page.goto(server.origin + "/#" + server.token)
                with context.expect_page() as new:
                    page.locator("#timeline-link").click(timeout=4000)
                panel = new.value
                panel.wait_for_load_state()
                errors = []
                panel.on("pageerror", lambda error: errors.append(str(error)))
                fixture = """() => {
                  window.surface = 'monitor';
                  window.source = document.createElement('canvas');
                  source.width = 320; source.height = 180;
                  window.draw = color => {
                    const ctx = source.getContext('2d');
                    ctx.fillStyle = color; ctx.fillRect(0,0,320,180);
                  };
                  navigator.mediaDevices.getDisplayMedia = async options => {
                    window.controller = options.controller;
                    const stream = source.captureStream(10);
                    window.track = stream.getVideoTracks()[0];
                    track.getSettings = () => ({displaySurface:surface});
                    draw('red');
                    return stream;
                  };
                }"""
                panel.evaluate(fixture)
                panel.locator("#start").click(timeout=4000)
                expect(panel.locator("#status")).to_contain_text("仅支持可用的单个窗口，已停止")
                assert panel.evaluate("track.readyState") == "ended"
                panel.locator("#scope").select_option("monitor")
                panel.locator("#start").click()
                expect(panel.locator("#status")).to_contain_text("正在观察")
                panel.evaluate("draw('blue'); track.requestFrame()")
                expect(panel.locator("#stats")).to_contain_text("关键帧")
                panel.keyboard.press("Escape")
                assert panel.evaluate("track.readyState") == "ended"
                panel.locator("#scope").select_option("window")
                panel.evaluate("surface = 'window'")
                panel.locator("#start").click()
                expect(panel.locator("#status")).to_contain_text("正在观察")
                panel.evaluate("track.requestFrame(); draw('red')")
                expect(panel.locator("#stats")).to_contain_text("关键帧 1")
                panel.wait_for_timeout(250)
                panel.evaluate("draw('red')")
                expect(panel.locator("#stats")).to_contain_text("采样 2 帧 · 关键帧 1")
                host.timeline.record(1, "voice", "speech")
                expect(panel.locator("#match")).to_contain_text("语句 1")
                panel.wait_for_timeout(250)
                panel.evaluate("draw('blue')")
                expect(panel.locator("#stats")).to_contain_text("关键帧 2")
                assert panel.evaluate("document.querySelector('#anchor').getContext('2d').getImageData(5,5,1,1).data[0]") > 200
                # Report speech late, after the user has moved to a different target.
                panel.evaluate("window.pulse = setInterval(() => draw('blue'), 70)")
                box = panel.locator("#live").bounding_box()

                def point(fraction):
                    panel.mouse.move(box["x"] + fraction * box["width"], box["y"] + box["height"]/2)

                point(.25)
                expect(panel.locator("#pointer")).to_contain_text(re.compile("横向 2[45]%"))
                panel.wait_for_timeout(300)
                onset = time.monotonic_ns()
                panel.wait_for_timeout(60)
                point(.75)
                panel.wait_for_timeout(60)
                host.timeline.record(2, "voice", "speech", onset, last_voiced_ns=time.monotonic_ns())
                expect(panel.locator("#span")).to_contain_text("指针移动或离开")
                expect(panel.locator("#location")).to_contain_text(re.compile("横向 2[45]%"))
                expect(panel.locator("#pointer")).to_contain_text(re.compile("横向 7[45]%"))
                assert panel.evaluate("""() => {
                  const c = document.querySelector('#anchor').getContext('2d');
                  return c.getImageData(68,88,24,4).data.some((v,i) => i%4===1 && v>150);
                }""")
                panel.evaluate("source.width = 180")
                expect(panel.locator("#location")).to_have_text("等待指示")
                expect(panel.locator("#span")).to_be_empty()
                point(.5)
                expect(panel.locator("#pointer")).to_contain_text("横向")
                point(.1)  # outside the square picture, still inside the canvas
                expect(panel.locator("#pointer")).to_have_text("指针已离开")
                panel.wait_for_timeout(80)
                host.timeline.record(3, "voice", "speech")
                expect(panel.locator("#location")).to_contain_text("无可用指针")
                expect(panel.locator("#span")).to_contain_text("仅有起点")
                panel.evaluate("clearInterval(pulse)")
                host.timeline.record(4, "voice", "untimed")
                expect(panel.locator("#match")).to_contain_text("没有可信")
                assert panel.evaluate("document.querySelector('#anchor').width") == 1
                host.command({"kind":"text","text":"算3+4"})
                host.stop(host.task.id, deny=True)
                expect(panel.locator("#summary")).to_contain_text("已取消")
                panel.locator("#stop").click()
                assert panel.evaluate("track.readyState") == "ended"
                assert panel.evaluate("document.querySelector('#live').width") == 1
                panel.locator("#start").click()
                expect(panel.locator("#status")).to_contain_text("正在观察")
                panel.evaluate("track.dispatchEvent(new Event('ended'))")
                expect(panel.locator("#status")).to_contain_text("已清空")
                assert panel.evaluate("track.readyState") == "ended"
                # Supply a synthetic controller on browsers without captured mouse events.
                panel.add_init_script("""
                  window.CaptureController = class {};
                  CaptureController.prototype.oncapturedmousechange = null;
                """)
                panel.reload()
                panel.evaluate(fixture)
                panel.evaluate("surface = 'window'")
                panel.select_option("#mode", "surface")
                panel.locator("#start").click()
                panel.evaluate("window.pulse = setInterval(() => draw('red'), 70)")
                expect(panel.locator("#stats")).to_contain_text("关键帧 1")
                panel.evaluate("""() => {
                  window.moveSource = x => controller.oncapturedmousechange({
                    isTrusted:true, surfaceX:x, surfaceY:x
                  });
                  moveSource(125);
                }""")
                panel.wait_for_timeout(100)
                host.timeline.record(5, "voice", "speech")
                expect(panel.locator("#location")).to_contain_text("源窗口 (125, 125)")
                panel.evaluate("moveSource(-1)")
                panel.wait_for_timeout(100)
                host.timeline.record(6, "voice", "speech")
                expect(panel.locator("#location")).to_contain_text("无可用指针")
                panel.locator("#stop").click()
                assert panel.evaluate("controller.oncapturedmousechange === null")
                driver = PortAudio()
                with patch.object(local_asr, "LocalASR") as decoder:
                    host.configure_voice(Path(root))
                panel.select_option("#mode", "preview")
                panel.select_option("#scope", "supervised")
                panel.evaluate("surface = 'monitor'")
                with patch.object(mic.importlib, "import_module", return_value=driver):
                    panel.locator("#start").click()
                    expect(panel.locator("#status")).to_contain_text("整屏监督中")
                    wait(lambda: host.voice.view()["stage"] == "wake")
                panel.wait_for_timeout(600)
                panel.keyboard.press("Escape")
                wait(lambda: driver.closed)
                assert panel.evaluate("track.readyState") == "ended"
                assert not errors, errors
                browser.close()
            finally:
                server.shutdown()
                worker.join(2)


if __name__ == "__main__":
    run()
