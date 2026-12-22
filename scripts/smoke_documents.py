"""Browser UI tests: start the real app; no network service, API key or weights needed.

Run on a POSIX test machine with Playwright Python and Chromium or WebKit.
The fake engine answers only the readiness checks. All app chat submissions are
intercepted in the test browser, before they could reach any inference provider.
"""
import argparse
import contextlib
import json
import os
from pathlib import Path
import shlex
import signal
import subprocess
import sys
import tempfile
from playwright.sync_api import sync_playwright


FAKE_ENGINE = '''
import sys
from pathlib import Path
from http.server import BaseHTTPRequestHandler, HTTPServer
def arg(k):
    return sys.argv[sys.argv.index(k) + 1]
key = Path(arg("--api-key-file")).read_text().strip()
class Handler(BaseHTTPRequestHandler):
    def check(self):
        auth = self.headers.get("Authorization") == "Bearer " + key
        code = 200 if self.path == "/health" or (auth and self.path == "/v1/models") else 401
        self.send_response(code)
        self.end_headers()
    do_GET = do_POST = check
HTTPServer(("127.0.0.1", int(arg("--port"))), Handler).serve_forever()
'''


@contextlib.contextmanager
def run_app(app, online, *, engine_code=FAKE_ENGINE):
    env = dict(os.environ, VOID_API_KEY="not-a-real-key")
    with tempfile.TemporaryDirectory() as d:
        if online:
            args = ["-mode", "online", "-endpoint", "https://example.invalid/v1/chat/completions",
                    "-remote-model", "invalid"]
        else:
            model = Path(d) / "model.gguf"
            model.write_bytes(b"GGUF")
            stub = Path(d) / "stub.py"
            stub.write_text(engine_code, encoding="utf-8")
            engine = Path(d) / "test engine"
            engine.write_text("#!/bin/sh\nexec " + shlex.join([sys.executable, str(stub)]) + ' "$@"\n', encoding="utf-8")
            engine.chmod(0o700)
            args = ["-engine", str(engine), "-model", str(model)]
        proc = subprocess.Popen([app, *args], env=env, stdout=subprocess.PIPE, encoding="utf-8")
        try:
            for line in proc.stdout:
                if "http://127.0.0.1:" in line:
                    yield line.strip().split()[-1]
                    return
            raise RuntimeError("The local UI did not start.")
        finally:
            if proc.poll() is None:
                proc.send_signal(signal.SIGINT)
            proc.wait(timeout=8)


def exercise(browser, app, online, shots):
    with run_app(app, online) as url:
        page = browser.new_page(viewport={"width": 960, "height": 780})
        page.set_default_timeout(6000)
        errors, requests, chats = [], [], []
        page.on("pageerror", lambda e: errors.append(str(e)))

        def handle(route):
            req = route.request
            requests.append(req.url)
            if not req.url.startswith(url):
                errors.append("Non-local request: " + req.url)
                return route.abort()
            if req.url == url + "api/chat":
                chats.append(req.post_data_json)
                if "RETRY" in chats[-1]["messages"][-1]["content"]:
                    return route.fulfill(status=502, json={"error": "当前推理服务返回 HTTP 400；未切换服务"})
                return route.fulfill(json={"reply": "答复" + str(len(chats)) + " <img src='https://example.invalid/'>"})
            return route.continue_()

        page.route("**/*", handle)
        page.goto(url)
        assert page.is_visible("#consent") == online
        assert not errors, errors

        def upload(name, data):
            page.set_input_files("#document", {"name": name, "mimeType": "text/plain", "buffer": data})

        def submit(text, n):
            page.fill("#input", text)
            if online:
                assert not page.is_checked("#consent")
                page.check("#consent")
            page.click("#send")
            page.wait_for_selector("article.theirs:nth-of-type(" + str(n * 2) + ")")
            assert len(chats) == n
            assert chats[-1]["online_ok"] == online
            assert not page.locator("article img").count()

        def fits():
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")

        if shots:
            page.screenshot(path=str(Path(shots) / f"empty-{online}.png"), full_page=True)
        submit("previous-secret", 1)
        submit("ordinary", 2)
        assert len(chats[-1]["messages"]) == 3
        before = len(requests)
        if online:
            page.check("#consent")
        upload("secret-filename.md", ("不可外发🪐" * 220 + "\n允许发送\n需要删改\n").encode())
        page.wait_for_selector("#attachment")
        assert not page.is_disabled("#next")
        page.click("#next")
        page.click("#prev")
        page.fill("#search", "允许发送")
        page.press("#search", "Enter")
        assert "允许发送" in page.input_value("#excerpt")
        if online:
            assert not page.is_checked("#consent")
            page.check("#consent")
        edited = "允许发送 <img src='https://example.invalid/'>"
        page.fill("#excerpt", edited)
        assert len(requests) == before, requests[before:]
        if online:
            assert not page.is_checked("#consent")
            page.fill("#input", "总结")
            page.click("#send")
            assert len(chats) == 2 and "请先确认" in page.text_content("#status")
        fits()
        if shots:
            page.screenshot(path=str(Path(shots) / f"document-{online}.png"), full_page=True)
        page.set_viewport_size({"width": 320, "height": 568})
        fits()
        if shots:
            page.screenshot(path=str(Path(shots) / f"narrow-{online}.png"), full_page=True)
        submit("总结", 3)
        body = json.dumps(chats[-1], ensure_ascii=False)
        assert len(chats[-1]["messages"]) == 1 and "允许发送" in body and "总结" in body
        assert all(t not in body for t in ["不可外发", "需要删改", "previous-secret", "secret-filename", "ordinary"])
        assert page.is_hidden("#attachment")
        receipt = page.locator("article .excerptReceipt")
        assert receipt.count() == 1
        assert not receipt.locator("pre").is_visible()
        receipt.locator("summary").click()
        assert receipt.locator("pre").is_visible() and receipt.locator("pre").text_content() == edited
        assert not receipt.locator("img").count()
        assert "secret-filename" not in receipt.text_content()
        submit("new-topic", 4)
        assert chats[-1]["messages"] == [{"role": "user", "content": "new-topic"}]
        fits()
        for name, data in [("a.pdf", b"unknown"), ("a.txt", b"a"*524289), ("a.md", b"")]:
            upload(name, data)
            assert page.is_hidden("#attachment") and "512 KiB" in page.text_content("#status")
        for data in [b"invalid\xff", b"nul\0", b" \t"]:
            upload("bad.txt", data)
            page.locator("#status").filter(has_text="UTF-8").wait_for()
            assert page.is_hidden("#attachment")
        upload("a.txt", b"text")
        page.wait_for_selector("#attachment")
        page.click("#remove")
        assert page.is_hidden("#attachment") and page.input_value("#excerpt") == ""
        upload("b.md", b"hello")
        page.wait_for_selector("#attachment")
        page.fill("#input", "RETRY")
        if online:
            page.check("#consent")
        page.click("#send")
        page.locator("#status").filter(has_text="请缩短").wait_for()
        assert page.input_value("#excerpt") == "hello" and page.input_value("#input") == "RETRY"
        if online:
            assert not page.is_checked("#consent")
        page.click("#clear")
        assert not page.locator("article,.excerptReceipt").count() and page.is_hidden("#attachment")
        assert not page.input_value("#input") and not page.input_value("#excerpt")
        assert not errors, errors
        print(("online" if online else "offline") + ": PASS (local UI, mock answers, no external page requests)")
        page.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("app", type=lambda p: str(Path(p).resolve()))
    parser.add_argument("--engine", choices=["chromium", "webkit"], default="chromium")
    parser.add_argument("--browser", type=lambda p: str(Path(p).resolve()))
    parser.add_argument("--shots")
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = getattr(pw, args.engine).launch(executable_path=args.browser)
        for online in (False, True):
            exercise(browser, args.app, online, args.shots)
        browser.close()
