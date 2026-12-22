"""Loopback Host + stock Chromium + fake silent capture, QA only.

Wire gating never changes the direction/revision command or VoiceController.
Three ordinary recovery cases use synthetic faults on completed replies only.
"""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
from time import monotonic
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright, expect
from desktop.assistant import Assistant
from desktop.host import Host, Handler, make_server
from desktop.voice.controller import VoiceController
from desktop.voice.test_controller import Mic

def case(browser, fault):
    with TemporaryDirectory() as folder:
        captures, commands, server_acks, browser_acks, failures, page_errors = ([] for _ in range(6))
        ack_ready, ack_release, stale_ready, stale_release, fresh_ready, fresh_release = (Event() for _ in range(6))
        held_states = []
        def start(_):
            unit = Mic()
            captures.append(unit)
            return unit
        def forbid(*_, **__):
            raise AssertionError("Fixture may not decode, execute, or stop a desktop task")
        host = Host(Assistant(Path(folder) / "state.sqlite"), executor=forbid)
        host.voice = VoiceController(start, forbid, forbid, forbid)
        with make_server(host) as server:
            class RecoveryGate(Handler):
                def reply(self, status, value, mime="application/json"):
                    if self.path == "/api/command":
                        server_acks.append((status, value))
                        if not ack_ready.is_set() and status == 200:
                            ack_ready.set()
                            if fault == "disconnect":
                                self.close_connection = True  # server already accepted; no reply sent
                                return
                            if not ack_release.wait(8):
                                raise TimeoutError("Fixture did not release old ACK")
                    if (self.path == "/api/state" and status == 200 and fault.startswith("stale")
                            and self.headers.get("X-QA-Stall") == "1"):
                        if not stale_ready.is_set():
                            held_states.append(value["voice"])
                            stale_ready.set()
                            if not stale_release.wait(8):
                                raise TimeoutError("Fixture did not release captured old GET")
                        elif not fresh_ready.is_set():
                            held_states.append(value["voice"])
                            fresh_ready.set()
                            if not fresh_release.wait(8):
                                raise TimeoutError("Fixture did not release captured fresh GET")
                    try:
                        return super().reply(status, value, mime)
                    except (BrokenPipeError, ConnectionResetError):
                        if self.path not in ("/api/command", "/api/state"):
                            raise
                        # Aborted browser may already have closed its connection, as intended.
            server.RequestHandlerClass = RecoveryGate
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            p = browser.new_page(viewport={"width": 410, "height": 560}, reduced_motion="reduce")
            endpoint = lambda url: urlsplit(url).path == "/api/command"
            p.on("pageerror", lambda e: page_errors.append(str(e)))
            p.on("request", lambda req: commands.append(req.post_data_json) if endpoint(req.url) else None)
            p.on("response", lambda res: browser_acks.append(res.status) if endpoint(res.url) else None)
            p.on("requestfailed", lambda req: failures.append(req.failure) if endpoint(req.url) else None)
            p.route("**/*", lambda route: route.continue_() if route.request.url.startswith(server.origin + "/") else route.abort())
            def wait(predicate, timeout=4):
                end = monotonic() + timeout
                while monotonic() < end:
                    if predicate():
                        return
                    p.wait_for_timeout(20)
                raise AssertionError("fixture did not reach expected state")
            def voice(label, enabled=True):
                button = p.locator("#voice")
                expect(button).to_have_attribute("aria-label", label, timeout=4000)
                if enabled: expect(button).to_be_enabled(timeout=4000)
                return button
            try:
                p.goto(server.origin + "/#" + server.token)
                p.locator("#summon").click()
                voice("开启本机语音")
                revision_a = host.voice.view()["captureRevision"]
                if fault.startswith("stale"):
                    p.set_extra_http_headers({"X-QA-Stall": "1"})
                    wait(stale_ready.is_set)
                    assert held_states[0]["captureRevision"] == revision_a
                if fault == "stale-conflict":
                    # A second real page deliberately changes the recording. The
                    # first has not seen that mutation because its GET is held.
                    ack_release.set()
                    other = browser.new_page(viewport={"width": 410, "height": 560}, reduced_motion="reduce")
                    try:
                        other.route("**/*", lambda route: route.continue_() if route.request.url.startswith(server.origin + "/") else route.abort())
                        other.goto(server.origin + "/#" + server.token)
                        other.locator("#summon").click()
                        expect(other.locator("#voice")).to_have_attribute("aria-label", "开启本机语音")
                        other.locator("#voice").click()
                        expect(other.locator("#voice")).to_have_attribute("aria-label", "语音静音")
                        revision_b = host.voice.view()["captureRevision"]
                        assert revision_b > revision_a and len(captures) == 1
                        assert server_acks == [(200, {"ok": True})]
                        voice("开启本机语音").click()
                        expect(p.locator("#notice")).to_contain_text("未执行旧请求")
                        wait(fresh_ready.is_set, timeout=1.8)
                        assert held_states[-1]["captureRevision"] == revision_b
                        assert commands == [{"kind": "voice_capture", "enabled": True, "captureRevision": revision_a}]
                        assert server_acks[-1] == (409, {"ok": False})
                        stale_release.set()
                        p.wait_for_timeout(380)
                        expect(p.locator("#voice")).to_be_disabled()
                        assert len(commands) == 1 and len(captures) == 1 and not captures[0].closed.is_set()
                        fresh_release.set()
                        voice("语音静音").click()
                        wait(lambda: host.voice.view()["stage"] == "off")
                        assert commands[-1] == {"kind": "voice_capture", "enabled": False, "captureRevision": revision_b}
                        assert len(commands) == 2 and browser_acks == [409, 200] and captures[0].closed.is_set()
                        print("PASS 409: one conflict; no replay or unlock from stale GET; first fresh click correctly closes", flush=True)
                    finally:
                        other.close()
                    return
                if fault == "stale-read-deadline":
                    expect(p.locator("#detail")).to_contain_text("未能确认执行状态", timeout=5000)
                    wait(fresh_ready.is_set)
                    expect(p.locator("#voice")).to_be_disabled()
                    assert commands == [] and captures == []
                    # No POST recovery has been triggered. The autonomous bounded
                    # GET stream has abandoned its stalled read and issued a new one.
                    stale_release.set()
                    p.wait_for_timeout(350)
                    expect(p.locator("#voice")).to_be_disabled()
                    ack_release.set()
                    fresh_release.set()
                    voice("开启本机语音").click()
                    wait(lambda: len(browser_acks) == 1 and len(captures) == 1)
                    assert browser_acks == [200] and commands == [
                        {"kind": "voice_capture", "enabled": True, "captureRevision": revision_a}]
                    voice("语音静音")
                    print("PASS bounded GET: unresponsive read cannot freeze serial polling; no POST before trusted click", flush=True)
                    return
                voice("开启本机语音").click()
                wait(lambda: ack_ready.is_set() and host.voice.view()["stage"] == "wake")
                assert server_acks == [(200, {"ok": True})]
                expect(p.locator("#notice")).to_contain_text("暂未确认本次操作", timeout=4300)
                assert commands == [{"kind": "voice_capture", "enabled": True, "captureRevision": revision_a}]
                assert len(captures) == 1 and not captures[0].closed.is_set()
                revision_b = host.voice.view()["captureRevision"]
                assert revision_b > revision_a
                wait(lambda: bool(failures))
                assert not browser_acks, browser_acks

                if fault == "stale":
                    expect(p.locator("#voice")).to_be_disabled()
                    p.wait_for_timeout(550)  # more than one normal poll cadence
                    assert not fresh_ready.is_set(), "queued poll must not have bypassed hung GET"
                    ack_release.set()
                    stale_release.set()
                    wait(fresh_ready.is_set)  # keep the next, genuinely fresh state back
                    assert held_states[1]["captureRevision"] == revision_b
                    voice("开启本机语音").click() # visible control has accepted the old GET
                    wait(lambda: len(server_acks) == 2)
                    assert server_acks[1] == (409, {"ok": False})
                    assert commands[1] == commands[0]  # second *explicit* click, not transport replay
                    expect(p.locator("#notice")).to_contain_text("未执行旧请求")
                    assert len(captures) == 1 and not captures[0].closed.is_set()
                    print("OBSERVED stale state: frozen GET prevents recovery until delivered; first click from older projection returns 409; no extra capture", flush=True)
                    fresh_release.set()
                elif fault == "stale-fresh":
                    # Holding the older response is not allowed to block issue
                    # of the post-timeout refresh. Crucially do not release it yet.
                    wait(fresh_ready.is_set, timeout=1.8)
                    expect(p.locator("#voice")).to_be_disabled()
                    assert held_states[1]["captureRevision"] == revision_b
                    assert len(commands) == 1 and not captures[0].closed.is_set()
                    # The old bytes and the previously accepted ACK may arrive
                    # now, but only the newer still-gated GET may unlock.
                    stale_release.set()
                    ack_release.set()
                    p.wait_for_timeout(400)
                    expect(p.locator("#voice")).to_be_disabled()
                    assert len(commands) == 1 and not captures[0].closed.is_set()
                    fresh_release.set()
                elif fault == "stale-reload":
                    expect(p.locator("#voice")).to_be_disabled()
                    ack_release.set()
                    p.set_extra_http_headers({})
                    p.reload()
                    p.locator("#summon").click()
                    stale_release.set()
                    fresh_release.set()
                    assert len(commands) == 1
                elif fault == "late":
                    # The rejected window just expired. Release its actual 200 while
                    # opening/closing is driven exclusively by current Host state.
                    ack_release.set()
                else:
                    # Reload uses the same HTTP origin and sessionStorage; it must
                    # only issue GET before the next trusted explicitly scoped click.
                    p.reload()
                    p.locator("#summon").click()
                current = voice("语音静音")
                p.wait_for_timeout(640)
                before = 2 if fault == "stale" else 1
                assert len(commands) == before, commands
                assert len(captures) == 1 and not captures[0].closed.is_set()
                current.click()
                wait(lambda: len(commands) == before + 1 and captures[0].closed.is_set() and host.voice.view()["stage"] == "off")
                assert commands[-1] == {"kind": "voice_capture", "enabled": False, "captureRevision": revision_b}
                if fault != "stale":
                    assert browser_acks == [200], browser_acks
                voice("开启本机语音")
                assert not page_errors, page_errors
                print(f"PASS {fault}: original POST accepted once despite lost ACK; no automatic POST; first click on truly fresh revision closes the only capture", flush=True)
            finally:
                ack_release.set()
                stale_release.set()
                fresh_release.set()
                p.close()
                capture_thread = host.mute_voice()
                if capture_thread:
                    capture_thread.join(3)
                server.shutdown()
                thread.join(3)

if __name__ == "__main__":
    import sys
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.environ["CHROMIUM_BIN"], chromium_sandbox=True)
        for fault in sys.argv[1:] or ["stale-fresh", "late", "disconnect", "stale-reload", "stale-read-deadline", "stale-conflict"]:
            case(browser, fault)
        browser.close()
