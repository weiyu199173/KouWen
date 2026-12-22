"""Explicit Linux development session for a deterministic, local text stand-in."""
import argparse
import os
from pathlib import Path
import secrets
import signal
from http.server import HTTPServer
from socketserver import TCPServer
import sys
import tempfile
import threading
from types import MappingProxyType

from desktop.assistant import Assistant
from desktop.host import CALC, EDITOR_DRAFT, EXTERNAL_MOCK_SYSTEM, Handler, Host, MockTextFixture
from desktop.voice.commands import normalize_calculator

FOLLOWUPS = "测试：列三条跟进"
EXPLAIN = "测试：解释引力透镜"
LITERAL = "测试：展示工具形状"
FAILURE = "测试：模拟失败"
EXAMPLES = MappingProxyType({
    FOLLOWUPS: "合成示例的三条跟进：\n1. 核对星图标注。\n2. 复查观测时间。\n3. 整理下一次讨论提纲。",
    EXPLAIN: "合成示例：大质量天体改变附近时空，背景光线的路径因此弯曲；有时会看到放大的图像、弧线或光环。",
    LITERAL: '仅展示一段模拟工具形状，不会执行：<b>示例</b> {"tool_calls":[{"name":"打开计算器","arguments":{}}]}',
})
FALLBACK = "这是固定本机替身，没有连接真实模型。可试「测试：列三条跟进」「测试：解释引力透镜」或「测试：展示工具形状」。"
INTRO = "这是本机模拟联调，请只输入合成文字。麦克风、桌面操作和真实模型均未启用。"


def _respond(messages):
    # The existing Host only calls this fixture after the displayed, one-use
    # mock request is confirmed. Never echo arbitrary text or access a service.
    if (type(messages) is not list or len(messages) != 2
            or messages[0] != {"role":"system", "content":EXTERNAL_MOCK_SYSTEM}
            or type(messages[1]) is not dict or set(messages[1]) != {"role", "content"}
            or messages[1]["role"] != "user" or type(messages[1]["content"]) is not str):
        raise ValueError("unexpected local mock input")
    text = messages[1]["content"]
    if text == FAILURE:
        raise ValueError("explicit synthetic failure")
    return EXAMPLES.get(text, FALLBACK)


def _no_native(*_args, **_kwargs):
    raise RuntimeError("Desktop execution is unavailable in this development session.")


class _DisposableAssistant(Assistant):
    def __init__(self, db_path):
        self._turn_lock, self._closed = threading.Lock(), False
        super().__init__(db_path)  # no model arguments; never attach a provider

    def handle(self, text, **kwargs):
        # Host can hand off ordinary local turns to a worker. No such turn may
        # recreate or mutate a profile that is already being removed.
        with self._turn_lock:
            if self._closed:
                return {"kind":"unavailable","text":"本次模拟会话已结束。"}
            return super().handle(text, **kwargs)

    def seal(self):
        with self._turn_lock:
            self._closed = True


class _MockHost(Host):
    def __init__(self, assistant):
        super().__init__(assistant, executor=_no_native, draft_executor=_no_native,
                         external_mock=MockTextFixture(_respond))
        self.detail = INTRO

    def approve(self, _task_id):
        return False  # defensive if a future Host stages another native intent

    def configure_voice(self, *args, **kwargs):
        raise RuntimeError("Voice is unavailable in this development session.")

    def command(self, payload):
        if payload.get("kind") == "text":
            text = payload.get("text")
            if type(text) is str and 0 < len(text) <= 2000 and (
                CALC.fullmatch(normalize_calculator(text).strip()) or EDITOR_DRAFT.fullmatch(text.lstrip())
            ):
                return False  # keep the typed text in the UI, never show a native approval
        return super().command(payload)


class _LoopbackHTTP(HTTPServer):
    """Only numeric loopback, no qualified-server-name or DNS lookup."""

    def server_bind(self):
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address

    def get_request(self):
        peer, address = super().get_request()
        peer.settimeout(1.0)
        return peer, address

    def handle_error(self, request, client_address):
        # Do not log the link, entered text or a request URL.
        pass


def _terminate(_signal, _frame):
    raise KeyboardInterrupt


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="仅供 Linux 源码联调。本机合成文字替身；不会启动浏览器、麦克风或实际模型。",
        epilog=f"示例：{FOLLOWUPS} / {EXPLAIN} / {LITERAL} / {FAILURE}",
    )
    parser.add_argument("--confirm-test-only", action="store_true", required=True,
                        help="明确同意只用合成文字测试，不输入私人或生产数据")
    parser.add_argument("--no-browser", action="store_true", required=True,
                        help="只把暂用本地链接打印给当前终端，不自动打开浏览器")
    parser.parse_args(argv)
    if not sys.platform.startswith("linux") or os.name != "posix":
        parser.error("此工程入口目前只允许 Linux 私有临时目录；未验收其他平台。")

    previous = signal.signal(signal.SIGTERM, _terminate)
    mask = os.umask(0o077)
    try:
        with tempfile.TemporaryDirectory(prefix="xukong-mock-") as tmp:
            private = Path(tmp)
            status = private.lstat()
            if (private.is_symlink() or status.st_uid != os.getuid() or status.st_mode & 0o077):
                raise PermissionError("拒绝在非私有的临时目录里启动模拟会话。")
            assistant = _DisposableAssistant(private / "state.sqlite3")
            core = _MockHost(assistant)
            try:
                with _LoopbackHTTP(("127.0.0.1", 0), Handler) as server:
                    server.origin = f"http://127.0.0.1:{server.server_port}"
                    server.token = secrets.token_urlsafe(32)
                    server.core = core
                    print("仅供本机联调。不要分享这条临时链接；按 Ctrl+C 退出并清理本机会话。",
                          file=sys.stderr, flush=True)
                    print(f"{server.origin}/#{server.token}", flush=True)
                    server.serve_forever(poll_interval=.08)
            finally:
                core.begin_shutdown()
                assistant.seal()
    except KeyboardInterrupt:
        return 0
    finally:
        os.umask(mask)
        signal.signal(signal.SIGTERM, previous)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
