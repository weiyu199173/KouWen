"""Real browser and host. Synthetic wake, controllable PCM source and revisions."""
import os
from pathlib import Path
import tempfile
from threading import Thread
from playwright.sync_api import expect, sync_playwright

from desktop.assistant import Assistant
from desktop.host import Host, make_server
from desktop.voice.controller import VoiceController, SILENT_END, FOLLOW_SILENT_END
from desktop.voice.test_partials import FeedMic


def run():
    with tempfile.TemporaryDirectory() as folder, sync_playwright() as pw:
        host = Host(Assistant(Path(folder)/"db"), timeline=True)
        mic = FeedMic()
        final = iter(["你好虚空", "不要停止", "你好虚空"])
        stops = []

        class Preview:
            def __init__(self):
                self.count = 0

            def feed(self, pcm):
                self.count += 1
                return "停止" if self.count == 1 else "不要停止"

        host.voice = VoiceController(lambda _: mic, lambda _: next(final), host._store_voice_draft,
                                     lambda: stops.append(True), preview_factory=Preview,
                                     timeline=host.timeline)
        with make_server(host) as server:
            worker = Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN"), chromium_sandbox=True)
                page = browser.new_page(viewport={"width": 390, "height": 540})
                page.goto(server.origin+"/#"+server.token)
                page.locator("#summon").click()
                status = page.locator("#voice-status")
                button = page.locator("#voice")
                expect(button).to_have_attribute("aria-label", "开启本机语音")
                button.click()
                expect(status).to_contain_text("第 1 步")
                page.locator("#message").fill("保留我的手写内容")
                mic.push(12, SILENT_END)
                expect(status).to_contain_text("第 2 步")
                for text in ("停止", "不要停止"):
                    mic.push(8)
                    expect(status).to_be_visible()
                    expect(status).to_have_text("临时转写（未发送）　"+text)
                    expect(page.locator("#message")).to_have_value("保留我的手写内容")
                    expect(page.locator("#voice-draft")).to_be_hidden()
                    assert not stops and not host.task
                mic.push(0, FOLLOW_SILENT_END)
                expect(page.locator("#voice-draft-text")).to_contain_text("不要停止")
                expect(status).not_to_contain_text("临时转写")
                mic.push(12, SILENT_END)
                expect(status).to_contain_text("第 2 步")
                mic.push(8)
                expect(status).to_contain_text("临时转写")
                page.route("**/api/state", lambda route: route.abort())
                expect(button).to_have_attribute("aria-pressed", "mixed")
                expect(status).to_have_text("")
                page.unroute("**/api/state")
                expect(status).to_contain_text("临时转写")
                button.click()
                expect(button).to_have_attribute("aria-pressed", "false")
                expect(status).not_to_contain_text("临时转写")
                assert not stops and "停止" not in str(host.timeline.snapshot())
                browser.close()
            finally:
                host.mute_voice()
                server.shutdown()
                worker.join(2)


if __name__ == "__main__":
    run()
