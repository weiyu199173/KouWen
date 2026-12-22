"""Real HTTP/Chromium, synthetic local microphone and desktop task only."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
from time import monotonic
from unittest.mock import patch
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from desktop.assistant import Assistant
from desktop.host import Handler, Host, make_server
from desktop.voice import mic
from desktop.voice.controller import VoiceController
from desktop.voice.test_mic import PortAudio

EDITED = "已经修改，但尚未发送的中文草稿"


def case(browser, size):
    with TemporaryDirectory() as folder:
        device = PortAudio()
        worker_started, worker_release, losing, restore, restore_wait, restore_release = (Event() for _ in range(6))
        attempted, failures, posted, navigations, outside = [], [], [], [], []

        class LinkFault(Handler):
            def do_GET(self):
                if self.path == "/api/state" and self.right_host() and self.authorized() and losing.is_set():
                    if not restore.is_set():
                        # Failure of the real loopback link response, not a fake
                        # browser render or a fake successful Host snapshot.
                        self.close_connection = True
                        return
                    if not restore_wait.is_set():
                        restore_wait.set()
                        if not restore_release.wait(5):
                            self.close_connection = True
                            return
                super().do_GET()

        def start(e):
            with patch.object(mic.importlib, "import_module", return_value=device):
                return mic.Capture.start(authorized=True, cancelled=e)

        def no_decode(_):
            raise AssertionError("no audio sample ought to be decoded")

        def execute(a, op, b, *, approved, cancelled, on_event):
            assert approved and (a, op, b) == (8, "+", 13)
            attempted.append((a, op, b))
            worker_started.set()
            assert worker_release.wait(12), "fixture release missing"
            return {"status": "stopped" if cancelled() else "unverified", "submitted": []}

        host = Host(Assistant(Path(folder)/"db"), executor=execute)
        host.voice = VoiceController(start, no_decode, None, None,
            deliver_passive=host._store_passive_voice_draft,
            bind_passive_stop=host._bind_passive_voice_stop)
        with make_server(host) as server:
            server.RequestHandlerClass = LinkFault
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            page = browser.new_page(viewport={"width":size[0],"height":size[1]}, reduced_motion="reduce")
            def route(req):
                if req.request.url.startswith(server.origin+"/"):
                    req.continue_()
                else:
                    outside.append(req.request.url)
                    req.abort()
            page.route("**/*", route)
            page.on("request", lambda q: posted.append(q.post_data_json) if urlsplit(q.url).path=="/api/command" else None)
            page.on("requestfailed", lambda q: failures.append(q.failure) if urlsplit(q.url).path=="/api/state" else None)
            page.on("request", lambda q: navigations.append(q) if q.is_navigation_request() and q.resource_type == "document" else None)
            def wait(predicate, seconds=4):
                end = monotonic()+seconds
                while monotonic()<end:
                    if predicate():
                        return
                    page.wait_for_timeout(25)
                raise AssertionError("fixture stage did not arrive")
            try:
                page.goto(server.origin+"/#"+server.token)
                page.locator("#summon").click()
                voice, stop, field = (page.locator("#"+id) for id in ("voice", "stop", "message"))
                expect(voice).to_have_attribute("aria-label", "开启本机语音")
                voice.click()
                expect(voice).to_have_attribute("aria-label", "语音静音")
                rev = host.voice.view()["captureRevision"]
                assert host.voice.view()["stage"] == "wake" and rev > 0
                assert host.command({"kind":"text","text":"计算 8 + 13"})
                task = host.snapshot()["taskId"]
                assert host.approve(task) and worker_started.wait(2)
                expect(stop).to_be_enabled()
                field.fill(EDITED)
                field.press("ArrowLeft")
                position = field.evaluate("e=>e.selectionStart")
                expect(field).to_be_focused()

                losing.set()
                wait(lambda:bool(failures))
                expect(page.locator("#detail")).to_contain_text("未能确认执行状态")
                expect(voice).to_be_disabled()
                expect(stop).to_be_disabled()  # existing web error state, not a new policy
                expect(page.locator("#voice-feedback")).to_be_hidden()
                expect(voice).to_have_attribute("aria-label", "麦克风状态未确认")
                expect(voice).to_have_attribute("aria-pressed", "mixed")
                expect(page.locator("#voice-wide")).to_have_text("麦克风状态未确认")
                expect(page.locator("#voice-tight")).to_have_text("待核实")
                expect(field).to_have_value(EDITED)
                expect(field).to_be_focused()
                assert field.evaluate("e=>e.selectionStart")==position
                assert host.snapshot()["taskId"]==task and not host.cancel.is_set()

                # Leave normal GET polling enabled, but hold the next GET
                # before Host takes its fresh snapshot.
                restore.set()
                wait(restore_wait.is_set)
                expect(voice).to_be_disabled()
                expect(voice).to_have_attribute("aria-label", "麦克风状态未确认")
                assert len(posted)==1 and device.names().count("open")==1
                assert len(navigations)==1
                restore_release.set()
                expect(voice).to_have_attribute("aria-label", "语音静音")
                expect(voice).to_have_attribute("aria-pressed", "true")
                expect(voice).to_be_enabled()
                expect(stop).to_be_enabled()
                expect(field).to_have_value(EDITED)
                expect(field).to_be_focused()
                assert field.evaluate("e=>e.selectionStart")==position
                assert host.snapshot()["taskId"]==task and not host.cancel.is_set()
                assert posted==[{"kind":"voice_capture", "enabled":True, "captureRevision":0}]
                assert device.names().count("open")==1 and len(navigations)==1

                # Single explicit fresh click closes the original capture.
                voice.click()
                expect(voice).to_have_attribute("aria-label", "开启本机语音")
                assert posted[-1]=={"kind":"voice_capture","enabled":False,"captureRevision":rev}
                assert len(posted)==2 and device.names().count("close")==1
                assert not host.cancel.is_set()

                # Stop remains independent after current state returns.
                stop.click()
                expect(page.locator("#phase-name")).to_have_text("停止中，等待回执")
                assert posted[-1]=={"kind":"stop","taskId":task}
                assert len(posted)==3 and host.cancel.is_set()
                worker_release.set()
                expect(page.locator("#phase-name")).to_have_text("已停止")
                receipt = host.snapshot()["receipt"]
                assert receipt["taskId"]==task and receipt["stopConfirmed"] is True and receipt["submittedCount"]==0
                expect(field).to_have_value(EDITED)
                assert len(attempted)==1 and not outside
                print(f"{size[0]}x{size[1]} PASS fresh same-page GET before re-enable; no auto POST; exact edit/caret; independent Stop and same-ID confirmed zero submits", flush=True)
            finally:
                losing.clear()
                restore_release.set()
                worker_release.set()
                page.close()
                worker = host.mute_voice()
                if worker:
                    worker.join(3)
                if host._worker:
                    host._worker.join(3)
                server.shutdown()
                thread.join(3)


if __name__ == "__main__":
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=os.environ["CHROMIUM_BIN"], chromium_sandbox=True)
        for size in ((410,560),(240,160)):
            case(b, size)
        b.close()
