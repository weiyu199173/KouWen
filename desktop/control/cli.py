"""Linux supervised visual control. A single process owns the task and display."""
import argparse
import io
import os
import socket
import sys
import time
from threading import Event

from .loop import run
from .model import CLOUD, ProviderError, VisionModel
from .readback import READBACK_NOTICES
from .request_wait import WaitDeadline, WaitRevised, WaitUnavailable, available, wait_for_final
from .x11 import X11


def review(frame, choice, allow_input, goal="", revoke=None, *, stop_turn=None, stopped=lambda: False,
           handoff=False, previous_click=None, watch_stop=False):
    """Show a pending decision or a local-only observation, never both."""
    local_only = choice is None
    selecting = local_only and handoff and frame is None
    if local_only and stopped():
        return False
    import tkinter as tk
    window = tk.Tk()
    window.title("虚空叩问 · 本机核对")
    accepted = None
    callback_failure = None

    def on_callback_error(exc_type, _value, _tb):
        # Tk reports callback exceptions (even Ctrl+C) instead of propagating
        # them from mainloop. A later callback must never revive this permit.
        nonlocal callback_failure
        if issubclass(exc_type, KeyboardInterrupt):
            callback_failure = "interrupt"
        elif callback_failure is None:
            callback_failure = "error"
        window.quit()

    window.report_callback_exception = on_callback_error

    def accept():
        nonlocal accepted
        if callback_failure is None and accepted is None:
            accepted = True
        window.quit()

    def stop(_event=None):
        # Local, explicit gesture for this review only. Timer expiry and
        # model text are not user stop requests.
        nonlocal accepted
        accepted = False
        if stop_turn:
            stop_turn()
        window.quit()

    def revise():
        nonlocal accepted
        if accepted is False or callback_failure:
            return
        accepted = False
        revoke()
        window.quit()

    try:
        action = choice["action"] if choice is not None else None
        if selecting:
            tk.Label(window, text="原操作已暂停，结果未核实。不要重复操作。").pack()
            tk.Label(window, text="如果刚才出现的是你要查看的窗口，点下方按钮，再在 3 秒内切到该窗口。").pack()
            tk.Label(window, text="仅在本机查看一张新的整屏图，不发送、不输入、不接着执行。").pack()
        else:
            photo, image = review_image(window, frame, choice)
            tk.Label(window, image=photo).pack()
        if selecting:
            tk.Button(window, text="只在本机重看", command=accept).pack(side="right", padx=12, pady=8)
        elif local_only and handoff:
            tk.Label(window, text="新窗口 · 本机只读", font=("sans", 13, "bold")).pack()
            tk.Label(window, text="这张图不是上一笔操作的回执，也不会恢复输入权限。").pack()
        elif local_only:
            tk.Label(window, text="输入曾尝试发送，结果未知", font=("sans", 13, "bold")).pack()
            tk.Label(window, text="此图仅供本机查看，不确认成功，也不会重发。").pack()
        else:
            if revoke is not None:
                tk.Label(window, text="当前目标  " + goal, wraplength=max(320,image.width)).pack()
                tk.Button(window, text="打断并改口", command=revise).pack(side="left")
            label = action
            if "x" in choice:
                label += f"  ({choice['x']}, {choice['y']})"
            elif "key" in choice:
                label += "  " + choice["key"]
            elif action == "type_text":
                label = "输入短文本（不回车）"
            tk.Label(window, text="模型提议  " + label, font=("sans", 13, "bold")).pack()
            if previous_click is not None:
                x, y = previous_click
                tk.Label(window, text=f"上次点击 ({x}, {y}) 的结果未核实。请核对画面，"
                         "确认本次是新的操作。无法判断时请停止，避免重复点击。",
                         wraplength=max(320, image.width)).pack()
            if action == "type_text":
                tk.Label(window, text="拟输入原文：" + choice["text"],
                         wraplength=max(320, image.width)).pack()
            for title, key in (("画面依据", "evidence"), ("预期变化", "expected")):
                tk.Label(window, text=title+"  "+choice[key], wraplength=max(320,image.width)).pack()
        tk.Button(window, text="关闭" if local_only else "关闭并停止",
                  command=stop).pack(side="left", padx=12, pady=8)
        if allow_input and not local_only and action != "ask":
            text = "我已核实目标达成" if action == "done" else "允许这一步"
            tk.Button(window, text=text, command=accept).pack(side="right", padx=12, pady=8)
        window.bind("<Escape>", stop)
        window.protocol("WM_DELETE_WINDOW", stop)
        if selecting:
            # Quit alone still lets queued Tk callbacks turn None into approval
            # before teardown finishes. Latch the same refusal as an explicit close.
            window.after(20000, stop)
        else:
            window.after(30000, window.quit)
        if local_only or watch_stop:
            def close_if_stopped():
                if stopped():
                    window.quit()
                else:
                    window.after(100, close_if_stopped)

            if stopped():
                return False
            window.after(100, close_if_stopped)
        window.mainloop()
    finally:
        window.destroy()
        time.sleep(.25)
    # Destroy can itself dispatch callbacks; check only after cleanup.
    if callback_failure == "interrupt":
        raise KeyboardInterrupt
    if callback_failure:
        raise RuntimeError("local review callback failed")
    return None if action == "ask" and accepted is None else bool(accepted)


def review_image(window, frame, choice):
    from PIL import Image, ImageDraw, ImageTk

    image = Image.open(io.BytesIO(frame.png)).convert("RGB")
    image.thumbnail((int(window.winfo_screenwidth()*.7), int(window.winfo_screenheight()*.48)))
    if choice is not None and "x" in choice:
        x, y = choice["x"]*image.width/frame.width, choice["y"]*image.height/frame.height
        draw = ImageDraw.Draw(image)
        for radius, color in ((11, "white"), (9, "red")):
            draw.ellipse((x-radius,y-radius,x+radius,y+radius), outline=color, width=2)
    return ImageTk.PhotoImage(image, master=window), image


def local_handoff(screen, target, stopped, pause, clock=time.monotonic):
    """The prior turn is already closed. Only a one-shot observation is possible."""
    def active():
        return not stopped() and 0 <= clock() - target.captured < 30

    if not active():
        return
    try:
        if review(None, None, False, handoff=True, stopped=lambda: not active()) is not True:
            return
        if not active():
            return
        pause(3)
        if not active():
            return
        selected_at = clock()
        frame = screen.capture_for_review(target, active)
        if (frame and frame.png and active() and target.matches(frame)
                and selected_at <= frame.captured <= clock()):
            review(frame, None, False, handoff=True, stopped=stopped)
        elif not stopped():
            print("没有可核对的新图。原操作仍未核实，没有重发。")
    except Exception:
        print("无法在本机重看。原操作仍未核实，没有重发。")


def replacement(target, may_request_input):
    """The prior run has ended. Nothing is sent unless the user starts a new scope."""
    import tkinter as tk

    window = tk.Tk()
    window.title("虚空叩问 · 新目标")
    answer = None
    closed = False
    failure = None

    def abort(exc_type, _value, _tb):
        nonlocal closed, answer, failure
        closed, answer = True, None
        if failure is None or issubclass(exc_type, KeyboardInterrupt):
            failure = exc_type
        window.quit()

    window.report_callback_exception = abort

    def finish(submit=False):
        nonlocal answer, closed
        if closed:
            return
        if submit:
            goal = entry.get().strip()
            if len(goal) > 2000:
                hint.configure(text="新目标不能超过 2000 个字符。")
                return
            if goal:
                answer = (goal, may_request_input and with_input.get())
        closed = True
        window.quit()

    try:
        tk.Label(window, text="旧提议已撤销；已经提交的操作不会撤回。").pack()
        tk.Label(window, text=f"开始后 3 秒将向 {target} 发送新目标和新的整屏截图。").pack()
        entry = tk.Entry(window, width=55)
        entry.pack()
        entry.focus_set()
        hint = tk.Label(window, text="只输入新的完整目标。留空或停止不会恢复旧任务。")
        hint.pack()
        with_input = tk.BooleanVar(master=window, value=False)
        if may_request_input:
            tk.Checkbutton(window, text="为新目标开启逐步核对输入（默认仅预览）",
                           variable=with_input).pack()
        stop = lambda *_: finish()
        tk.Button(window, text="停止", command=stop).pack(side="left")
        tk.Button(window, text="同意发送并开始新目标", command=lambda: finish(True)).pack(side="right")
        window.bind("<Escape>", stop)
        window.protocol("WM_DELETE_WINDOW", stop)
        window.after(120000, stop)
        window.mainloop()
    finally:
        window.destroy()
    if failure:
        if issubclass(failure, KeyboardInterrupt):
            raise KeyboardInterrupt
        raise RuntimeError("goal revision callback failed")
    return answer


def supervised(goal, screen, decide, stopped, *, steps, allow_input, target, pause=None,
               allow_handoff=False, progress=None, wait_polls=0, fixed_goal=False, preview_review=None, local_review=None):
    """One synchronous run per goal, sharing only the original request budget."""
    if preview_review is not None and (allow_input or not fixed_goal):
        raise ValueError("preview review cannot authorize input or change the goal")
    if pause is None:
        pause = time.sleep
    remaining = steps

    def counted(*request):
        nonlocal remaining
        remaining -= 1
        return decide(*request)

    def one_turn(goal, input_enabled):
        # Never clear or reuse this event for another goal.
        revoked = Event()
        declined = False
        next_target = None
        previous_click = None

        def note_handoff(candidate):
            nonlocal next_target
            next_target = candidate

        def confirm(choice):
            nonlocal declined, previous_click
            # Another proposal in this turn is possible only after successful
            # dispatch and readback. Do not infer success from a small offset.
            click = (choice["x"], choice["y"]) if choice["action"] == "click" else None
            context = {"previous_click": previous_click} if click and previous_click else {}
            if wait_polls:
                context.update(stopped=stopped, watch_stop=True)
            if preview_review is not None:
                preview_review()  # projection only; cannot approve a key/click/done result
                return False
            answer = (local_review(screen.frame,choice,input_enabled,**context) if local_review is not None
                      else review(screen.frame,choice,input_enabled,goal,revoked.set,**context))
            previous_click = click if answer is True else None
            declined = answer is False and not revoked.is_set()
            return answer is True and input_enabled and not revoked.is_set()

        try:
            status = run(goal, screen, counted, confirm, lambda: stopped() or revoked.is_set(),
                         steps=remaining, pause=pause,
                         review_unknown=(lambda frame: (local_review or review)(frame, None, False, stopped=stopped))
                         if input_enabled else None,
                         progress=progress, handoff_target=note_handoff if input_enabled and allow_handoff else None,
                         **({"wait_polls": wait_polls} if wait_polls else {}))
            return ("stopped" if declined else status), revoked.is_set(), next_target
        except WaitRevised:
            # The interrupted request has already spent its slot. No result or
            # old inputs escape this turn; reuse the existing empty scope editor.
            return "request_revised", True, None
        finally:
            revoked.set()

    input_enabled = allow_input
    while remaining > 0:
        status, revision_requested, next_target = one_turn(goal, input_enabled)
        if stopped():
            return "stopped"
        if not revision_requested:
            if next_target is not None:
                # one_turn's finally has revoked the old input scope. This
                # receiver has no decide/apply/confirm callback or goal.
                local_handoff(screen, next_target, stopped, pause)
            return status
        if fixed_goal:
            print("此看屏授权仅限原委托修订。请回桌宠改口，并重新确认要查看的修订。", flush=True)
            return "stopped"
        if status == "request_revised":
            print("旧提议已在本机作废，已发请求仍可能在远端处理。新目标仅可预览。", flush=True)
            allow_input = False  # A request-stage veto cannot resume input in this launch.
        if not remaining:
            return "limit"
        revised = replacement(target, allow_input)
        if revised is None or stopped():
            return "stopped"
        goal, new_permission = revised
        input_enabled = allow_input and new_permission is True
        pause(3)  # User can focus the new target only after closing the empty editor.
    return "limit"


def main(argv=None, *, begin_progress=None):
    parser = argparse.ArgumentParser(description="Linux X11 看屏操作实验。默认只预览。Ctrl+C 停止。")
    destination = parser.add_mutually_exclusive_group()
    destination.add_argument("--provider", choices=tuple(CLOUD), help="云端服务，默认 openai。DeepSeek 固定 deepseek-flash")
    parser.add_argument("--model", help="实际支持图像输入和 JSON 输出的模型 ID")
    destination.add_argument("--local-port", type=int, help="使用本机回环 Chat Completions 服务，不带云端密钥")
    parser.add_argument("--effort", choices=["none", "low", "high", "max"], help="DeepSeek 默认 none，其他服务仅可显式选择 low")
    parser.add_argument("--steps", type=int, choices=range(1,13), default=5)
    parser.add_argument("--allow-input", action="store_true", help="允许逐步确认后发送键鼠输入")
    parser.add_argument("--terminal-revision", action="store_true",
                        help="实验：仅等待模型时，前台启动终端 Ctrl+Z 不再挂起程序，而是作废并改文字目标")
    parser.add_argument("--local-handoff", action="store_true",
                        help="输入后若焦点不同，可手动选择只在本机重看新窗口；不自动续做")
    parser.add_argument("--send-screen", action="store_true", required=True,
                        help="同意向所选服务发送完整屏幕、用户目标与本轮操作历史")
    args = parser.parse_args(argv)
    if sys.platform != "linux":
        parser.error("目前仅支持 Linux X11")
    local = args.local_port is not None
    if not local and args.provider != "deepseek" and (args.model or "").strip().lower().startswith("deepseek"):
        parser.error("DeepSeek 需显式指定 --provider deepseek，不会将图像转发到其他服务")
    if local:
        target, token = f"127.0.0.1:{args.local_port}", None
    else:
        target, _, variable = CLOUD[args.provider or "openai"]
        token = os.environ.get(variable)
        if not token:
            parser.error(f"缺少 {variable}，不采集屏幕")
    try:
        model = VisionModel(args.model, provider=args.provider, token=token,
                            local_port=args.local_port, effort=args.effort)
    except ValueError:
        parser.error("请核对服务、模型、档位和凭据。DeepSeek 请指定 --provider deepseek。")
    try:
        lease = socket.socket(socket.AF_UNIX)
    except OSError:
        print("无法取得本机控制会话，未采集屏幕或发出请求。", file=sys.stderr)
        return 2
    screen = None
    stopped = Event()
    finish_progress = None

    def mark_progress(stage):
        try:
            finish_progress(stage, live=True)
        except Exception:
            pass  # Keep the last recorded checkpoint rather than stopping the task.

    def finish_status(status):
        if finish_progress is not None:
            try:
                if not finish_progress(status):
                    print("本次结束状态未覆盖较新的本机记录。", file=sys.stderr)
                    return False
            except Exception:
                print("结束状态未能写入桌宠档案；档案结果仍需核对。", file=sys.stderr)
                return False
        return True

    with lease:
        try:
            available(terminal_revision=args.terminal_revision)  # Before opening the display.
            screen = X11()
            lease.bind("\0xukong-control-" + str(os.getuid()) + "-" +
                       str(int(os.environ["DISPLAY"][1:].split(".")[0])))
            print(f"将向 {target} 发送全屏、目标和操作历史，最多 {args.steps} 次。请关闭敏感内容。")
            print("等待模型时，切回此终端按 Ctrl+C 可在本机停止；远端可能仍在处理。", flush=True)
            if args.terminal_revision:
                print("实验模式：仅在等待模型时，启动终端的 Ctrl+Z 会作废旧请求并改口，而非挂起。"
                      "其他阶段保留终端原行为；Ctrl+C 停止。", flush=True)
            if begin_progress is not None:
                print("已选择本机进度档案：保留最新阶段及逐轮最小输入回执，可按轮查看、忘掉。未知不重发。不保存画面、键值、目标原文或可复用授权。")
            goal = input("输入任务，回车后 3 秒开始采集，留空退出：").strip()
            if not goal:
                return 0
            finish_progress = begin_progress() if begin_progress is not None else None
            if finish_progress is not None:
                screen.effect_gate = finish_progress.input_fence
            time.sleep(3)

            samples = []

            def decide(goal, frame, history):
                try:
                    return wait_for_final(model, goal, frame, history, stopped,
                                          terminal_revision=args.terminal_revision)
                except ProviderError:
                    # This history is constructed by the host after a submitted input,
                    # not from model claims. Only report what was actually observed.
                    if any("submitted" in step and step.get("verified") is False for step in history):
                        print("此前已有输入提交，结果尚未核实。重新开始前请检查原窗口，勿重复提交。", file=sys.stderr)
                    raise
                finally:
                    if model.metrics:
                        samples.append(model.metrics)

            status = supervised(goal, screen, decide, stopped.is_set, steps=args.steps,
                                allow_input=args.allow_input, target=target, allow_handoff=args.local_handoff,
                                progress=mark_progress if finish_progress is not None else None)
            # Output only after capture ends. A terminal update can invalidate the frame.
            for n, sample in enumerate(samples, 1):
                print(f"请求 {n}", sample)
            if not finish_status(status) and status == "user_verified":
                status = "interrupted"
            if status in READBACK_NOTICES:
                print(READBACK_NOTICES[status])
            print("本次状态", status)
            if status == "text_input_unavailable":
                print("当前驱动不支持向此可见目标逐字输入这段原文；本步未输入，也未改写或重发。")
            if status == "input_outcome_unknown":
                print("输入曾尝试发送，结果未知。已停止，未重发。请先检查目标窗口。")
            return 0 if status == "user_verified" else 1
        except (KeyboardInterrupt, EOFError):
            stopped.set()
            finish_status("interrupted")
            print("本机已停止。此前提交的输入可能已生效；已发出的请求可能仍在远端处理。")
            return 130
        except WaitUnavailable:
            if args.terminal_revision:
                print("改口实验需要标准 Ctrl+Z 的前台交互终端和可独占信号；已停止。", file=sys.stderr)
                return 2
            print("本机停止信号或计时器不可独占，本次不发起模型请求。", file=sys.stderr)
            return 2
        except WaitDeadline:
            finish_status("wait_expired")
            print("本机等待时限已到，本次没有采用回复或重试。远端可能仍在处理。", file=sys.stderr)
            return 2
        except ProviderError as exc:
            print(f"模型服务返回 HTTP {exc.status}，未重试或换服务。", file=sys.stderr)
            return 2
        except Exception as exc:
            print("未核实，已停止。请检查显示、模型与网络。", type(exc).__name__, file=sys.stderr)
            return 2
        finally:
            if screen is not None:
                try:
                    screen.close()
                except Exception:
                    # A failed connection can also fail close; preserve the result.
                    print("本机显示连接无法正常关闭。", file=sys.stderr)
