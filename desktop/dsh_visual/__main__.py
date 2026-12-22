"""Supervised DSH visual entry. No credentials or external traffic in probe modes."""
import argparse
import os
from pathlib import Path
import sqlite3
import socket
import sys
import time
from threading import Condition, Event, Thread
from contextlib import closing, contextmanager

from desktop.control.cli import supervised
from desktop.control.readback import READBACK_NOTICES
from . import VisualModel, preview, task_goals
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


class _FrameSendCheck:
    """Single request. Only the screen-owning caller samples the real target."""
    def __init__(self):
        self.cv = Condition()
        self.pending = self.asked = self.granted = self.closed = False
        self.deadline = 0.

    def ask(self):
        # A worker must not query Xlib/native UI. Ask the screen owner to
        # inspect this original frame AFTER the task owner's response.
        with self.cv:
            if self.asked or self.closed:
                return False
            self.asked = self.pending = True
            self.deadline = time.monotonic() + .35
            self.cv.notify_all()
            while self.pending and not self.closed:
                left = self.deadline - time.monotonic()
                if left <= 0:
                    break
                self.cv.wait(left)
            return self.current()

    def ask_again(self):
        # Used only by the active supervised receiver before EACH request.
        # It cannot repurpose the first stdio admission or revive a closed frame.
        with self.cv:
            if self.pending or not self.asked or self.closed:return False
            self.asked=self.granted=False
        return self.ask()

    def current(self):
        with self.cv:
            return self.granted and not self.closed and time.monotonic() < self.deadline

    def close(self):
        with self.cv:
            self.closed = True
            self.cv.notify_all()


def cancellable(model, stop, current):
    """Interrupt blocked IPC; bind image admission to a fresh screen-owner sample."""
    def decide(goal, frame, history):
        gate = _FrameSendCheck()
        ready = Event()
        reply = []

        def request():
            try:
                reply.append(model.decide_observed(goal, frame, history, gate))
            except Exception as exc:
                reply.append(exc)
            finally:
                with gate.cv:
                    ready.set()
                    gate.cv.notify_all()

        def permitted():
            return (not stop.is_set() and 0 <= time.monotonic() - frame.captured < 25
                    and current(frame) is True and not stop.is_set())

        if not permitted():
            raise RuntimeError("Target retired")
        Thread(target=request, daemon=True, name="xk-visual-request").start()
        try:
            while True:
                with gate.cv:
                    gate.cv.wait_for(lambda: gate.pending or ready.is_set(), .1)
                    pending = gate.pending
                # Sample after observing the worker's challenge. Never use an
                # old poll result, never use a new image in lieu of this one.
                if not permitted():
                    raise RuntimeError("Visual request retired")
                if pending:
                    with gate.cv:
                        now = time.monotonic()
                        gate.granted = not gate.closed and now < gate.deadline
                        gate.deadline = min(gate.deadline, now + .05)
                        gate.pending = False
                        gate.cv.notify_all()
                if ready.is_set():
                    break
            if isinstance(reply[0], Exception):
                raise reply[0]
            return reply[0]
        except BaseException:
            gate.close()
            stop.set()
            model.reset()
            raise
        finally:
            gate.close()
    return decide


def main(argv=None):
    p = argparse.ArgumentParser(description="DSH 单屏监督实验。仅在隔离的虚构测试桌面运行。")
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--probe", action="store_true", help="本机检查前台和单屏采集，不保存、不上传、不输入")
    mode.add_argument("--probe-owned-input", action="store_true", help="只在自有测试窗验证一次点击与新画面，不联网")
    mode.add_argument("--upload-screen-to-files", action="store_true",
                      help="允许向 DeepSeek Files 和模型发送整屏、目标与动作历史，可能留存及计费")
    p.add_argument("--allow-input", action="store_true", help="逐步人工确认后允许输入")
    p.add_argument("--progress-profile", type=Path, help="与桌宠共用本机档案，保存阶段与最小动作回执，可按轮查询、遗忘或停止")
    p.add_argument("--delegation-project", metavar="PROJECT",
                   help="仅本次：选取同档案该项目的活动 DSH 委托，在本机核对原文及修订后使用")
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
    if args.delegation_project is not None and not (args.progress_profile and args.upload_screen_to_files):
        p.error("--delegation-project 需要明确选择 --progress-profile 和 --upload-screen-to-files")
    if args.progress_profile:
        print("已选择本机进度档案：保留最新阶段及逐轮最小输入回执，可按轮查看、忘掉。"
              "未知不重发。不保存画面、键值、目标原文或可复用授权到动作账本。")
    stop = Stop()
    app = task = None
    record = model = None
    status = "interrupted"

    def progress(stage):
        if record and not record(stage, live=True):
            stop.set()

    try:
        if args.delegation_project is not None:
            from desktop.assistant import delegation
            from desktop.assistant.session import Assistant
            from desktop.assistant.visual_progress import UnresolvedVisualOwnership
            path = args.progress_profile.expanduser().absolute() / "state.sqlite3"
            if not path.is_file() or path.is_symlink() or path.parent.is_symlink():
                raise ValueError("No existing local delegation profile")
            app = Assistant(path)
            task = delegation.latest(app, args.delegation_project)
            if task is None:
                print("该项目没有可确认的活动委托。未看屏、未发送、未输入。")
                return 1
            try:
                task_goals(task)
            except ValueError:
                print("原始目标和本次修订合计超出 2000 字，请回桌宠明确一个较短的新委托。未看屏或发送。")
                return 1
            print(f"项目 {task.project!r} · 委托 {task.task_id} · 修订 {task.revision}")
            if task.goal != task.original_goal:
                print(f"同时发送的原始目标（仅供理解，不再是当前指令）：{task.original_goal!r}")
            print(f"本次唯一有效目标：{task.goal!r}")
            print("本次将向 DeepSeek Files 和模型发送整屏、上述目标和本轮操作历史，可能留存及计费。"
                  "仅使用虚构内容。" + ("每步输入仍需另行人工核对。" if args.allow_input else "仅预览，不输入。"))
            if input("仅同意上述修订请输「确认此修订」，其他输入退出：").strip() != "确认此修订":
                print("已取消，未看屏或发送。")
                return 0
            if not delegation.current(app, task):
                print("该修订已失效；未看屏或发送。")
                return 1
            from .linked import run_linked
            @contextmanager
            def source():
                with lease(), closing(open_screen()) as screen:
                    yield screen, lambda stop, bound, check: VisualModel(os.environ["DEEPSEEK_API_KEY"],
                        stop.is_set,task=bound,owner_check=check)
            def countdown():
                print("3 秒后开始。请切到测试窗口。Ctrl+C 停止。",flush=True)
                time.sleep(3)
            try:
                status=run_linked(app,task,stop,source,steps=args.steps,allow_input=args.allow_input,startup=countdown)
            except UnresolvedVisualOwnership:
                print("旧看屏记录归属无法核实，原记录已保留。请先核对并备份档案；本次未发送或输入。",file=sys.stderr)
                return 1
            except ValueError:
                print("该修订已接入过或已失效，不会重复。请核实原结果，回桌宠明确新修订。")
                return 1
            print(READBACK_NOTICES.get(status,status))
            return 0 if status in ("user_verified","needs_user","stopped") else 1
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
                from desktop.assistant.visual_progress import UnresolvedVisualOwnership, begin
                try:
                    record, stop.revoked = begin(args.progress_profile.expanduser().absolute(), dsh=True)
                    screen.effect_gate = record.input_fence
                except UnresolvedVisualOwnership:
                    print("旧看屏记录归属无法核实，原记录已保留。请先核对并备份档案；本次未发送或输入。", file=sys.stderr)
                    return 1
            time.sleep(3)
            if stop.is_set():
                return 1
            model = VisualModel(os.environ["DEEPSEEK_API_KEY"], stop.is_set,
                                **({"task": task, "owner_check": lambda: delegation.responsive(app, task)}
                                   if task is not None else {}))
            decide = cancellable(model, stop, screen.review_target_is_current)
            status = supervised(goal, screen, decide, stop.is_set, steps=args.steps, wait_polls=6, progress=progress,
                                allow_input=args.allow_input, target="DeepSeek（含 Files）", fixed_goal=task is not None)
            if record is not None:
                # Do not print stale success if the task changed after final readback.
                if not record(status):
                    status = "interrupted"
                    print("原委托、修订或本机进度已失效，不能确认完成。请核实已发出的请求及操作。")
                record = None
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
