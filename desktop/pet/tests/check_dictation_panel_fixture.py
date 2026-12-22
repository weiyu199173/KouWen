"""Real Linux Host+Chromium, real timed Capture over synthetic PortAudio only."""
from pathlib import Path
from tempfile import TemporaryDirectory
import importlib
import os
import threading
import time
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright
from desktop.assistant import Assistant
from desktop.host import Host, make_server
from desktop.voice import mic
from desktop.voice.controller import DICTATION_SECONDS, FOLLOW_SILENT_END
from desktop.voice.dictation_panel_fixture import DictationPanelFixture, LEASE_SECONDS
from desktop.voice.test_dictation import HEAD, OLD, QUIET, TAIL
from desktop.voice.test_mic import Abort, PortAudio

DRAFT = "停止；这只是听写，不要自动发送。<b>文字</b>"

class Synthetic:
    def __init__(self):
        self.devices, self.owned, self.decodes = [], [], []
        self.fail_next_close = False
        self.open_gate, self.decode_gate = threading.Event(), threading.Event()
        self.open_gate.set()
        self.decode_gate.set()
    def start(self, event):
        self.open_gate.wait(2)
        device = PortAudio(48000)
        self.devices.append(device)
        device.fail_close, self.fail_next_close = self.fail_next_close, False
        device.start_hook = lambda: device.feed(OLD[:2]*1440, adc=29.99)
        real = importlib.import_module
        with patch.object(mic.importlib,"import_module",side_effect=lambda n,*a,**k: device if n=="sounddevice" else real(n,*a,**k)):
            capture=mic.Capture.start(authorized=True,cancelled=event,seconds=DICTATION_SECONDS)
            self.owned.append(capture)
            return capture
    def decode(self, pcm):
        assert self.devices[-1].names().count("close")==1
        assert OLD not in pcm and HEAD in pcm and TAIL in pcm
        self.decodes.append(len(pcm))
        self.decode_gate.wait(3)
        return DRAFT
    def feed(self, page):
        device=self.devices[-1]
        for i, frame in enumerate([HEAD]*8+[QUIET]*22+[TAIL]*7+[QUIET]*FOLLOW_SILENT_END):
            try:
                device.feed(frame[:2]*1440, adc=30.015+i*.030)
            except Abort:
                # Controller may finish on the last sampled silence.
                if i < 8+22+7+FOLLOW_SILENT_END-1:
                    raise
            page.wait_for_timeout(4)

def run():
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        capture=Synthetic()
        core=Host(Assistant(Path(tmp)/"state.sqlite3"),dictation_fixture=DictationPanelFixture(capture.start,capture.decode))
        standard=Host(Assistant(Path(tmp)/"normal.sqlite3"))
        for h in (core,standard):
            assert h.voice is None
        servers=[make_server(c) for c in (core,standard)]
        server,normal=servers
        threads=[threading.Thread(target=s.serve_forever,daemon=True) for s in servers]
        for t in threads:t.start()
        browser=pw.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN"),chromium_sandbox=True)
        fresh=browser.new_page(viewport={"width":376,"height":494})
        page=browser.new_page(viewport={"width":376,"height":494})
        outbound, failures, all_requests, held, filter_ops = [], [], [], [], set()
        page.on("pageerror",lambda e:failures.append(str(e)))
        def intercept(route):
            req=route.request
            if not req.url.startswith(server.origin+"/"):
                outbound.append(req.url); route.abort(); return
            if req.method=="POST":
                op=req.post_data_json.get("op") or req.post_data_json.get("kind")
                all_requests.append(op)
                if op in filter_ops:
                    held.append(route); return
            route.continue_()
        page.route("**/*",intercept)
        status=page.locator("#one-dictation-status")
        control=page.locator("#one-dictation-start")
        button=page.locator("#one-dictation-take")
        field=page.locator("#message")
        opened=page.locator("#summon")
        def pump_until(pred, label, duration=4):
            end=time.monotonic()+duration
            while not pred() and time.monotonic()<end:
                page.wait_for_timeout(20)
            assert pred(), (label, status.text_content(), all_requests[-18:], failures)
        def begin(decoding_barrier=False):
            expect(control).to_be_enabled(timeout=5500)
            if decoding_barrier:capture.decode_gate.clear()
            control.click()
            expect(status).to_contain_text("正在接收本次合成音频",timeout=4000)
            capture.feed(page)
            pump_until(lambda: len(capture.decodes)==len(capture.devices),"local decode complete")
            if decoding_barrier:
                expect(status).to_contain_text("合成录音已关闭",timeout=2000)
            else:
                expect(page.locator("#one-dictation-text")).to_have_text(DRAFT,timeout=3000)
        try:
            # Feature default-off even for crafted engineering fragment on a normal host.
            fresh.goto(f"{normal.origin}/#{normal.token}.{'x'*43}")
            fresh.locator("#summon").click()
            expect(fresh.locator("#one-dictation")).to_be_hidden()
            result=fresh.evaluate("""({key,ticket})=>fetch('/api/dictation',{method:'POST',
               headers:{'X-Xukong-Key':key,'X-Xukong-Dictation':ticket,'Content-Type':'application/json'},
               body:JSON.stringify({op:'status',page:'a'.repeat(32),generation:1})}).then(r=>r.status)""",
               {"key":normal.token,"ticket":"x"*43})
            assert result==404 and not capture.devices
            bad=fresh.context.request.post(normal.origin+"/api/dictation",headers={
                "Origin":normal.origin,"X-Xukong-Key":normal.token,"X-Xukong-Dictation":"x"*43,
                "Content-Type":"application/json"},data="{")
            assert bad.status==404 and not capture.devices  # check before parsing an unauthorized body
            fresh.close()
            fixture_url=core._dictation_panel.url_for_test(server.origin,server.token)
            page.goto(fixture_url)
            assert page.evaluate("location.hash")=="" and not all_requests
            expect(page.locator("#one-dictation")).to_be_hidden()
            opened.click()
            expect(control).to_be_enabled()
            control.evaluate("(b)=>b.click()")
            page.wait_for_timeout(240)
            assert "start" not in all_requests and not capture.devices

            capture.open_gate.clear()
            control.click()
            expect(status).to_contain_text("尚未开始采集")
            assert not capture.devices
            capture.open_gate.set()
            expect(status).to_contain_text("正在接收本次合成音频")
            capture.decode_gate.clear()
            capture.feed(page)
            expect(status).to_contain_text("合成录音已关闭")
            assert capture.devices[-1].names().count("close")==1
            # Literal stop text and markup never route into the task/composer.
            capture.decode_gate.set()
            expect(page.locator("#one-dictation-text")).to_have_text(DRAFT)
            expect(page.locator("#one-dictation-text").locator("b")).to_have_count(0)
            assert core.snapshot()["voiceDraft"] is None and core.snapshot()["taskId"] is None
            expect(field).to_have_value("")
            assert set(all_requests)<={"status","start"}
            # Same session without the privately conveyed fragment has no UI.
            unauth=page.context.request.post(server.origin+"/api/dictation",headers={"Origin":server.origin,"X-Xukong-Key":server.token},
                    data={"op":"status","page":"b"*32,"generation":1})
            assert unauth.status==404
            # Even another holder of the fixture capability cannot replace the bound document.
            other=page.context.request.post(server.origin+"/api/dictation",
                    headers={"Origin":server.origin,"X-Xukong-Key":server.token,
                             "X-Xukong-Dictation":fixture_url.split(".")[-1]},
                    data={"op":"status","page":"b"*32,"generation":1})
            assert other.status==409 and other.json()=={"ok":False}
            filter_ops.add("take")
            button.click()
            pump_until(lambda:bool(held),"hold take")
            pending=held.pop()
            exact=pending.fetch()
            assert exact.status==200 and exact.json()["ok"] is True
            expect(field).to_have_value("")
            pending.fulfill(response=exact)
            filter_ops.clear()
            expect(field).to_have_value(DRAFT,timeout=3000)
            assert "text" not in all_requests and core.snapshot()["taskId"] is None
            field.fill("")

            begin(decoding_barrier=True)
            field.fill("手动输入")
            field.fill("")
            capture.decode_gate.set()
            pump_until(lambda: "revoke" in all_requests,"edit revocation posted")
            expect(page.locator("#one-dictation-text")).to_be_hidden(timeout=2000)
            expect(field).to_have_value("")

            begin()
            filter_ops.add("take")
            button.click()
            pump_until(lambda:bool(held),"second take")
            pending=held.pop()
            exact=pending.fetch()
            assert exact.status==200
            # Host takeover while polling is blind: old exact ACK cannot refill on its own.
            assert core.command({"kind":"text","text":"计算 8 + 13"})
            pending.fulfill(response=exact)
            filter_ops.clear()
            expect(page.locator("#approval")).to_be_visible()
            expect(field).to_have_value("")
            tid=core.snapshot()["taskId"]
            assert tid and core.stop(tid,deny=True)

            begin(decoding_barrier=True)
            # Lose both browser-close revocation and heartbeat. The server scope still expires.
            filter_ops.update(("status","revoke"))
            page.locator("#close-panel").click()
            page.wait_for_timeout(round(LEASE_SECONDS*1000)+350)
            capture.decode_gate.set()
            for r in held[:]:r.abort()
            held.clear();filter_ops.clear()
            opened.click()
            expect(page.locator("#one-dictation-text")).to_be_hidden()
            expect(field).to_have_value("")
            expect(control).to_be_enabled(timeout=5000)
            begin()
            expect(page.locator("#one-dictation-text")).to_have_text(DRAFT)
            assert not outbound and not failures,(outbound,failures)
            assert all(d.names().count("close")==1 for d in capture.devices)
            page.locator("#one-dictation-cancel").click()
            expect(control).to_be_enabled(timeout=5000)

            # A delayed start cannot open a capture after same-turn cancellation.
            filter_ops.add("start")
            control.click()
            pump_until(lambda:bool(held), "delayed start")
            pending=held.pop()
            page.locator("#one-dictation-cancel").click()
            devices=len(capture.devices)
            # Wait for the definitive local revoke, without resubmitting the click.
            page.wait_for_timeout(240)
            reply=pending.fetch()
            assert reply.status==409 and len(capture.devices)==devices
            try: pending.fulfill(response=reply)
            except Exception: pass  # the browser may already have aborted its wait
            filter_ops.clear()

            # Unconfirmed driver teardown has no draft and no second capture.
            expect(control).to_be_enabled(timeout=5000)
            capture.fail_next_close=True
            control.click()
            expect(status).to_contain_text("正在接收本次合成音频")
            capture.feed(page)
            expect(status).to_contain_text("未能确认合成录音已释放")
            expect(page.locator("#one-dictation-text")).to_be_hidden()
            expect(control).to_be_disabled()
            expect(field).to_have_value("")
            assert len(capture.devices)==devices+1 and len(capture.decodes)==devices
            print("PASS default-off, fresh trusted press, start/capture/close-before-ASR states, 48kHz pause and literal output, single owner, exact take ACK, edit/revert, task takeover, close+lost heartbeat, fresh next generation, delayed start canceled, unconfirmed release denied; no task start, outside request or real device")
        finally:
            capture.open_gate.set();capture.decode_gate.set()
            core.begin_shutdown()
            for device in capture.devices:device.fail_close=False
            for owned in capture.owned:owned.close()  # synthetic fixture cleanup only
            browser.close()
            for s in servers:s.shutdown();s.server_close()
            for t in threads:t.join()

if __name__=="__main__":
    run()
