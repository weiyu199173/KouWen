"""Developer flag + real CLI child + sandboxed Chromium, with no provider."""
from contextlib import contextmanager
import os
from pathlib import Path
import re
import select
import signal
import socket
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from desktop.smoke.mock_session import EXAMPLES, EXPLAIN, FAILURE, FALLBACK, FOLLOWUPS, LITERAL

# Audit the CLI child, not the browser process. Any outbound connect, DNS,
# datagram, external command, or non-ephemeral/non-loopback bind hard-fails.
_AUDITED_ENTRY = """
import os, runpy, sys
def audit(event,args):
    if event in {
        'socket.connect','socket.getaddrinfo','socket.gethostbyaddr','socket.gethostbyname',
        'socket.gethostbyname_ex','socket.sendto','subprocess.Popen','os.system','os.exec',
    } or (event=='socket.bind' and args[1]!=('127.0.0.1',0)):
        os._exit(86)
sys.addaudithook(audit)
runpy.run_module('desktop.smoke.mock_session',run_name='__main__',alter_sys=True)
"""
_FLAGS = ("--confirm-test-only", "--no-browser")
_MARKER = "只保留在这次临时会话里的合成记忆"


def _not_started(env):
    module = [sys.executable, "-B", "-m", "desktop.smoke.mock_session"]
    for flags in ((), ("--confirm-test-only",), ("--no-browser",),
                  (*_FLAGS, "--profile", "/do-not-touch"),
                  (*_FLAGS, "--local-endpoint", "https://not-a-configurable-service.invalid"),
                  (*_FLAGS, "--editor-draft")):
        child = subprocess.run([*module,*flags],env=env,capture_output=True,timeout=4)
        assert child.returncode == 2 and child.stdout == b""


@contextmanager
def running(env, tmp, interrupt):
    child = subprocess.Popen([sys.executable, "-B", "-c", _AUDITED_ENTRY, *_FLAGS],
                             env=env, stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    url = None
    try:
        readable, _, _ = select.select([child.stdout],[],[],5)
        assert readable and child.poll() is None, "test-only CLI did not start"
        url = child.stdout.readline().strip()
        assert re.fullmatch(r"http://127\.0\.0\.1:[0-9]+/#[A-Za-z0-9_-]{43}",url), "missing local capability"
        profiles = list(tmp.glob("xukong-mock-*"))
        assert len(profiles) == 1 and profiles[0].is_dir() and not profiles[0].is_symlink()
        assert stat.S_IMODE(profiles[0].stat().st_mode) == 0o700
        db = profiles[0] / "state.sqlite3"
        assert db.is_file() and stat.S_IMODE(db.stat().st_mode) == 0o600
        yield url
    finally:
        if child.poll() is None:
            child.send_signal(interrupt)  # the exclusive child PID; no process-group signal
        try:
            extra, errors = child.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            child.kill()  # fixture child only; leave an assertion, not a false success
            child.communicate()
            raise AssertionError("test-only CLI did not stop after signal") from None
        assert child.returncode == 0, ("CLI child failed",child.returncode)
        assert not extra and "不要分享" in errors
        assert not list(tmp.iterdir()), "temporary private profile was not removed"
        if url:
            assert urlsplit(url).fragment not in errors, "capability leaked to stderr"
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
                probe.settimeout(.3)
                assert probe.connect_ex(("127.0.0.1",urlsplit(url).port)) != 0, "old listener still open"


def run():
    with TemporaryDirectory() as scratch, sync_playwright() as pw:
        tmp, home = Path(scratch)/"temp", Path(scratch)/"home"
        tmp.mkdir(mode=0o700)
        home.mkdir(mode=0o700)
        env = {**os.environ,"TMPDIR":str(tmp),"HOME":str(home),"PYTHONDONTWRITEBYTECODE":"1"}
        _not_started(env)
        assert not list(tmp.iterdir()) and not list(home.iterdir())
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN"),chromium_sandbox=True,
                                    args=["--disable-background-networking","--disable-component-update",
                                          "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1"])
        try:
            with running(env,tmp,signal.SIGTERM) as url:
                origin = url.split("/#",1)[0]
                page = browser.new_page(viewport={"width":376,"height":494})
                outside, errors = [], []
                page.on("pageerror", lambda error:errors.append(str(error)))
                def inside(route):
                    if route.request.url.startswith(origin+"/"):
                        route.continue_()
                    else:
                        outside.append(True); route.abort()
                page.route("**/*",inside)
                try:
                    page.goto(url)
                    assert page.evaluate("location.hash") == ""
                    assert page.request.get(origin+"/api/state").status == 404
                    page.locator("#summon").click()
                    detail, heading, composer = page.locator("#detail"), page.locator("#phase-name"), page.locator("#message")
                    preview, confirm, source = page.locator("#external-preview"), page.locator("#external-confirm"), page.locator("#reply-source")
                    expect(detail).to_contain_text("请只输入合成文字")
                    expect(source).to_be_hidden()
                    def local(text):
                        composer.fill(text)
                        page.locator("#send").click()
                    def stage(text):
                        composer.fill(text)
                        preview.click()
                        expect(page.locator("#external-payload")).to_have_text(text)
                        expect(confirm).to_be_enabled()
                        expect(source).to_be_hidden()
                        expect(page.locator("#approval")).to_be_hidden()
                    local("记住："+_MARKER)
                    expect(detail).to_contain_text(_MARKER)
                    local(EXPLAIN)
                    expect(detail).to_contain_text("没有把这句话发送给其他服务")
                    expect(source).to_be_hidden()

                    stage(FOLLOWUPS)
                    confirm.evaluate("(button)=>button.click()")  # not a trusted user's click
                    expect(heading).to_have_text("等你授权")
                    expect(detail).not_to_contain_text("核对星图标注")
                    page.locator("#external-decline").click()
                    expect(heading).to_have_text("已取消，未发送")
                    expect(source).to_be_hidden()

                    for prompt in (FOLLOWUPS, EXPLAIN, LITERAL, "任意合成问题不回显"):
                        stage(prompt)
                        expect(detail).not_to_have_text(EXAMPLES.get(prompt,FALLBACK))
                        confirm.click()
                        expect(detail).to_have_text(EXAMPLES.get(prompt,FALLBACK))
                        expect(source).to_contain_text("非真实模型 API")
                        expect(page.locator("#approval")).to_be_hidden()
                        expect(detail.locator("b")).to_have_count(0)
                    stage(FAILURE)
                    confirm.click()
                    expect(detail).to_contain_text("没有收到可用的模拟答复")
                    expect(heading).to_have_text("未完成")
                    expect(source).to_be_hidden()

                    local("计算 8 + 13")
                    expect(page.locator("#composer-status")).to_contain_text("本次文字未接收")
                    expect(composer).to_have_value("计算 8 + 13")
                    expect(page.locator("#approval")).to_be_hidden()
                    page.locator("#voice").click()
                    expect(detail).to_contain_text("麦克风未开启")
                    assert not outside and not errors
                finally:
                    page.close()
            with running(env,tmp,signal.SIGINT) as url:
                origin = url.split("/#",1)[0]
                page = browser.new_page()
                page.route("**/*",inside)
                page.goto(url)
                page.locator("#summon").click()
                page.locator("#message").fill("查看记忆")
                page.locator("#send").click()
                expect(page.locator("#detail")).to_have_text("没有你让我记住的事。")
                page.close()
            assert not outside
            assert not list(home.iterdir()), "CLI wrote to simulated user home"
        finally:
            browser.close()
    print("PASS explicit source flags, private disposable profile, sandboxed browser preview/confirm/deny, literal tool shape, failure/fallback, no implicit model or hardware, no CLI outbound/DNS, both SIGTERM and SIGINT close/clean")


if __name__ == "__main__":
    run()
