"""Production UI/Host/Capture; synthetic PCM and ASR, zero physical device access."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
from time import monotonic
from unittest.mock import patch
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright
from desktop.assistant import Assistant
from desktop.host import Host, make_server
from desktop.voice import mic
from desktop.voice.controller import FOLLOW_SILENT_END, SILENT_END, VoiceController
from desktop.voice.test_controller import LOUD, QUIET
from desktop.voice.test_mic import Abort, PortAudio

DRAFT = "这是待审的合成听写"
EDITED = "人工改写，必须保留"

def scenario(browser, size):
    with TemporaryDirectory() as tmp:
        device = PortAudio()
        chose_to_finish_decode, decoder_entered = Event(), Event()
        calls, defects, outside, decode_count = [], [], [], 0
        def start(e):
            with patch.object(mic.importlib, "import_module", return_value=device):
                return mic.Capture.start(authorized=True, cancelled=e)
        def decoder(_unused):
            nonlocal decode_count
            decode_count += 1
            if decode_count == 1:
                return "你好虚空"
            if decode_count == 2:
                decoder_entered.set()
                if not chose_to_finish_decode.wait(6):
                    raise RuntimeError("fixture decoder was not released")
                return DRAFT
            raise AssertionError("fixture produced unexpected recognition")
        def forbid(*_, **__):
            raise AssertionError("fixture may not touch an actual desktop application")
        host = Host(Assistant(Path(tmp)/"db"), executor=forbid)
        host.voice = VoiceController(start, decoder, None, None,
            deliver_passive=host._store_passive_voice_draft,
            bind_passive_stop=host._bind_passive_voice_stop)
        with make_server(host) as server:
            worker = Thread(target=server.serve_forever, daemon=True)
            worker.start()
            page = browser.new_page(viewport={"width":size[0], "height":size[1]}, reduced_motion="reduce")
            def route(r):
                if r.request.url.startswith(server.origin+"/"):
                    r.continue_()
                else:
                    outside.append(r.request.url)
                    r.abort()
            page.route("**/*", route)
            page.on("request",lambda q: calls.append(q.post_data_json) if urlsplit(q.url).path=="/api/command" else None)
            def wait(fn, seconds=3):
                until=monotonic()+seconds
                while monotonic()<until:
                    if fn():
                        return
                    page.wait_for_timeout(12)
                raise AssertionError("fixture stage didn't arrive")
            position = 30.0
            def send_frames(quiet):
                nonlocal position
                c = host.voice._capture
                for frame in [LOUD]*12+[QUIET]*quiet:
                    device.feed(frame, adc=position)
                    position+=.03
                    wait(lambda: not c._queue)
            def status(label, hint):
                marker = page.locator("#voice-status")
                expect(marker).to_contain_text(hint,timeout=2000)
                if not marker.is_visible():
                    assert page.locator("#voice-feedback").evaluate("node=>node.hidden")
                    defects.append(f"{label}: hint entered DOM but outer voice-feedback remains hidden")
                else:
                    marker.scroll_into_view_if_needed()
                    expect(marker).to_be_in_viewport()
            def check_controls():
                for name in ("voice", "stop"):
                    q = page.locator("#"+name)
                    expect(q).to_be_enabled()
                    box = q.bounding_box()
                    assert box is not None and box["width"]>=43.5 and box["height"]>=43.5, (name,box)
                    assert box["x"]>=0 and box["y"]>=0 and box["x"]+box["width"]<=size[0] and box["y"]+box["height"]<=size[1], (name, box)
                    assert q.evaluate("""e=>{
                        const r=e.getBoundingClientRect();
                        return document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)?.closest('button')===e;
                    }"""), name
            try:
                page.goto(server.origin+"/#"+server.token)
                page.locator("#summon").click()
                voice = page.locator("#voice")
                field = page.locator("#message")
                expect(voice).to_have_attribute("aria-label","开启本机语音")
                expect(voice).to_have_attribute("aria-pressed","false")
                expect(page.locator("#voice-feedback")).to_be_hidden()
                assert device.names()==[]
                voice.click()
                wait(lambda:host.voice.view()["stage"]=="wake")
                status("listening", "等状态")
                expect(page.locator("#voice-draft")).to_be_hidden()
                send_frames(SILENT_END)
                wait(lambda:host.voice.view()["stage"]=="instruction")
                status("instruction","第 2 步：请说指令")
                expect(page.locator("#voice-status")).to_contain_text("本轮只尝试听写")
                expect(page.locator("#voice-draft")).to_be_hidden()
                send_frames(FOLLOW_SILENT_END)
                wait(decoder_entered.is_set)
                assert host.voice.view()["stage"]=="decoding" and host.snapshot()["voiceDraft"] is None
                status("decoding","正在本机识别")
                expect(page.locator("#voice-draft")).to_be_hidden()
                expect(field).to_have_value("")
                chose_to_finish_decode.set()
                expect(page.locator("#voice-draft")).to_be_visible()
                expect(page.locator("#voice-draft-text")).to_contain_text(DRAFT)
                expect(field).to_have_value("")
                assert host.snapshot()["taskId"] is None
                page.locator("#use-voice-draft").click()
                expect(field).to_have_value(DRAFT)
                field.fill(EDITED)
                assert host.snapshot()["voiceDraft"] is None and host.snapshot()["taskId"] is None
                # Stage a safe QA approval (no dispatch). Voice and task Stop
                # must both remain reachable with a long status in the scroll area.
                assert host.command({"kind":"text","text":"计算 8 + 13"})
                expect(page.locator("#stop")).to_be_enabled()
                check_controls()
                # Inject an input callback status fault; this is the repository
                # fake PortAudio, not a real microphone operation.
                try:
                    device.feed(QUIET, status=True, adc=position)
                except Abort:
                    pass
                wait(lambda:host.voice.view()["stage"]=="error")
                status("failure","本次语音输入中断")
                expect(voice).to_have_attribute("aria-label","开启本机语音")
                expect(voice).to_have_attribute("aria-pressed","false")
                expect(field).to_have_value(EDITED)
                expect(page.locator("#voice-draft")).to_be_hidden()
                check_controls()
                assert [c["kind"] for c in calls]==["voice_capture","take_voice_draft"],calls
                assert host.snapshot()["phase"]=="awaiting_approval"
                assert device.names().count("open")==1 and device.names().count("close")==1
                assert not outside, outside
                prefix=f"{size[0]}×{size[1]}"
                for d in defects:
                    print(f"{prefix} OBSERVED {d}",flush=True)
                print(f"{prefix} PASS ready draft only via manual fill; fault preserved exact edit; actual Mic/Stop hit tests; no task approval or text send",flush=True)
                return len(defects)
            finally:
                chose_to_finish_decode.set()
                page.close()
                t=host.mute_voice()
                if t:
                    t.join(3)
                server.shutdown()
                worker.join(3)

if __name__ == "__main__":
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.environ["CHROMIUM_BIN"],chromium_sandbox=True)
        total=sum(scenario(browser,size) for size in ((410,560),(240,160)))
        browser.close()
    assert total == 0, f"{total} eagerly rendered voice states are not visible"
