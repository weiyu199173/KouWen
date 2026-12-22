"""Synthetic audio/decoder, actual VAD, Host timeline and Chromium order page."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import time

from playwright.sync_api import expect, sync_playwright

from desktop.assistant import Assistant
from desktop.host import Host, make_server
from desktop.voice.controller import VoiceController, SILENT_END, FOLLOW_SILENT_END
from desktop.voice.test_partials import FeedMic


class TimedMic(FeedMic):
    def read_chunk(self, timeout):
        chunk = super().read_chunk(timeout)
        if chunk is not None:
            time.sleep(.005)
            self.frame_observed_ns = time.monotonic_ns()
        return chunk


class Preview:
    def feed(self, pcm):
        return "选这条"


def run():
    with TemporaryDirectory() as tmp:
        _run(Assistant(Path(tmp) / "fictional.db"))


def _run(assistant):
    host = Host(assistant, timeline=True)
    mic = TimedMic()
    answers = iter(["你好虚空", "选这条，算了", "你好虚空", "选这条"])
    stops, drafts = [], []
    host.voice = VoiceController(lambda _: mic, lambda _: next(answers), drafts.append,
                                 lambda: stops.append(True), timeline=host.timeline,
                                 preview_factory=Preview)
    with make_server(host) as server, sync_playwright() as pw:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            browser = pw.chromium.launch(executable_path=os.environ["CHROMIUM_BIN"], chromium_sandbox=True)
            pet, page = browser.new_page(), browser.new_page()
            posts = []
            def on_request(req):
                if req.method == "POST":
                    posts.append((req.url, req.post_data_json.get("kind")))
            for view in (pet, page):
                view.on("request", on_request)
            pet.goto(server.origin + "/#" + server.token)
            pet.locator("#summon").click()
            pet_out = pet.locator("#order-preview")
            page.goto(server.origin + "/timeline#" + server.token)
            expect(page.locator("#connection")).to_have_text("本机已连接")
            page.locator("summary").click()
            share = page.locator("#order-preview-share")
            share.click()
            expect(share).to_have_attribute("aria-pressed", "true")
            page.locator("#demo").evaluate("panel => panel.scrollIntoView({block: 'center'})")
            out = page.locator("#candidate")
            host.voice.toggle()
            for i, expected in enumerate(("已取消","B-025")):
                mic.push(10,SILENT_END)
                expect(page.locator("#events tr").first).to_contain_text("语句 " + str(2*i+1))
                box = page.locator("#orders > div").nth(i).bounding_box()
                page.mouse.move(box["x"] + box["width"]/2, box["y"] + box["height"]/2)
                expect(out).to_contain_text("按 P")
                if i == 0:
                    page.keyboard.press("p")
                    expect(out).to_contain_text("A-017")
                    expect(pet_out).to_contain_text("A-017")
                    expect(pet_out).to_be_visible()
                mic.push(10)
                expect(out).to_contain_text("临时转写中")
                expect(page.locator(".hit")).to_have_count(0)
                expect(pet_out).to_be_hidden()
                assert sum(kind == "commit" for _, kind in posts) == 1
                mic.push(0,FOLLOW_SILENT_END)
                expect(out).to_contain_text(expected)
                expect(page.locator(".hit")).to_have_count(i)
            expect(pet_out).to_contain_text("B-025")
            expect(pet_out).to_be_visible()
            assert sum(kind == "commit" for _, kind in posts) == 2
            assert all(url == server.origin + "/api/order-preview" for url, _ in posts)
            assert not stops and not host.task
            assert "选这条" not in str(host.timeline.snapshot())
            browser.close()
        finally:
            recording = host.voice.mute()
            if recording:
                recording.join(2)
            server.shutdown()
            worker.join(2)


if __name__ == "__main__":
    run()
