"""Supervised DSH visual entry. No credentials or external traffic in probe modes."""
import argparse
import os
from pathlib import Path
import sqlite3
import socket
import sys
import time
from threading import Event, Thread
from contextlib import closing, contextmanager

from desktop.control.cli import supervised
from desktop.control.readback import READBACK_NOTICES
from . import VisualModel, preview
from .native import ForegroundScreen


class Stop(Event):
    """An unavailable or superseded local control record revokes this run."""
    revoked = None

    def is_set(self):
        if not super().is_set() and self.revoked is not None:
            try:
                if self.revoked():
                    self.set()
            except (sqlite3.Error, OSError, ValueError):
                self.set()
        return super().is_set()


def open_screen():
    if sys.platform == "win32":
        from .windows import Windows
        return ForegroundScreen(Windows())
    if sys.platform == "darwin":
        from .macos import Mac
        return ForegroundScreen(Mac())
    if sys.platform.startswith("linux"):
        from desktop.control.x11 import X11
        return X11()
    raise RuntimeError("Unsupported platform")


@contextmanager
def lease():
    # Match the legacy X11 lease exactly. Windows and macOS never listen.
    linux = sys.platform.startswith("linux")
    with socket.socket(socket.AF_UNIX if linux else socket.AF_INET) as guard:
        if linux:
            display = os.environ["DISPLAY"]
            guard.bind("\0xukong-control-" + str(os.getuid()) + "-" +
                       str(int(display[1:].split(".")[0])))
        else:
            if sys.platform == "win32":
                guard.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            guard.bind(("127.0.0.1", 49378))
        yield


def cancellable(model, stop, current):
    """Keep the UI thread interruptible even on a blocked Windows pipe read."""
    def decide(goal, frame, history):
        ready = Event()
        reply = []

        def request():
            try:
                reply.append(model(goal, frame, history))
            except Exception as exc:
                reply.append(exc)
            finally:
                ready.set()

        if stop.is_set() or not current(frame):
            raise RuntimeError("Target retired")
        Thread(target=request, daemon=True, name="xk-visual-request").start()
        try:
            while not ready.wait(.1):
                if stop.is_set() or not current(frame) or time.monotonic() - frame.captured >= 25:
                    raise RuntimeError("Visual request retired")
            if stop.is_set() or not current(frame):
                raise RuntimeError("Late visual reply")
            if isinstance(reply[0], Exception):
                raise reply[0]
            return reply[0]
        except BaseException:
            stop.set()
            model.reset()
            raise
    return decide


def main(argv=None):
    p = argparse.ArgumentParser(description="DSH 单屏监督实验。仅在隔离的虚构测试桌面运行。")
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--probe", action="store_true", help="本机检查前台和单屏采集，不保存、不上传、不输入")
    mode.add_argument("--probe-owned-input", action="store_true", help="只在自有测试窗验证一次点击与新画面，不联网")
    mode.add_argument("--upload-screen-to-files", action="store_true",
                      help="允许向 DeepSeek Files 和模型发送整屏、目标与动作历史，可能留存及计费")
    p.add_argument("--allow-input", action="store_true", help="逐步人工确认后允许输入")
    p.add_argument("--progress-profile", type=Path, help="与桌宠共用本机档案，记录阶段并接收按编号停止")
    p.add_argument("--steps", type=int, choices=range(1, 13), default=4)
    args = p.parse_args(argv)
    if args.allow_input and not args.upload_screen_to_files:
        p.error("--allow-input 只适用于模型模式")
    if args.probe_owned_input and sys.platform not in ("win32", "darwin"):
        p.error("自有窗探针仅用于 Windows 和 macOS。Linux 请使用隔离 Xvfb 测试。")
    if args.upload_screen_to_files and not os.environ.get("DEEPSEEK_API_KEY", "").strip():
        p.error("缺少 DEEPSEEK_API_KEY，未采集画面。")
    if args.progress_profile and not args.upload_screen_to_files:
        p.error("只有真实模型模式可以记录任务进度")
    stop = Stop()
    record = model = None
    status = "interrupted"

    def progress(stage):
        if record and not record(stage, live=True):
            stop.set()

    try:
        with lease(), closing(open_screen()) as screen:
            if args.probe_owned_input:
                from .probe import check
                return check(screen)
            if args.probe:
                print("3 秒后仅本机采集一帧。请切到测试窗口。", flush=True)
                time.sleep(3)
                frame = screen.capture()
                small = preview(frame)
                if not screen.review_target_is_current(frame):
                    raise RuntimeError("Target changed")
                print(f"采集通过 {frame.width}×{frame.height}，模型预览 {small.width}×{small.height}。未发送。")
                return 0
            print("将向 DeepSeek 发送整屏、目标和本次动作历史。Files 可能远端留存。"
                  "仅使用虚构内容。核对窗可停止，终端 Ctrl+C 中断。")
            goal = input("输入目标后 3 秒开始，留空退出：").strip()
            if not goal:
                return 0
            if args.progress_profile:
                from desktop.assistant.visual_progress import begin
                record, stop.revoked = begin(args.progress_profile.expanduser().absolute(), dsh=True)
            time.sleep(3)
            model = VisualModel(os.environ["DEEPSEEK_API_KEY"], stop.is_set)
            decide = cancellable(model, stop, screen.review_target_is_current)
            status = supervised(goal, screen, decide, stop.is_set, steps=args.steps, wait_polls=6, progress=progress,
                                allow_input=args.allow_input, target="DeepSeek（含 Files）")
            print(READBACK_NOTICES.get(status, status))
            return 0 if status in ("user_verified", "needs_user", "stopped") else 1
    except KeyboardInterrupt:
        print("已中断。请核对已发出的请求和实际操作结果。")
        return 130
    except Exception as exc:
        print(f"已停止（{type(exc).__name__}）。检查权限、显示环境和依赖，已提交的结果需核对。", file=sys.stderr)
        return 2
    finally:
        stop.set()
        if model is not None:
            model.reset()
        if record:
            try:
                if not record(status):
                    print("看屏进度已更替，未覆盖新记录。", file=sys.stderr)
            except (OSError, ValueError, sqlite3.Error):
                print("进度未写入，请在本机核对。", file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
