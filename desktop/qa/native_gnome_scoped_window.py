"""Explicit read-only native GNOME acceptance entry (no model, no files/input)."""
import argparse
import os
import secrets
import time
from threading import Event

from desktop.control.readback import shows_after_dispatch
from desktop.dsh_visual.gnome_scoped import GnomeScopedWindow


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-read-only-window-share",action="store_true",
                        help="Request one explicit Shell menu approval; no automatic capture.")
    args=parser.parse_args(argv)
    if not args.confirm_read_only_window_share:
        parser.error("需要明确选择一次仅本地单窗口共享，不会打开麦克风或模型。")
    if (os.environ.get("XDG_SESSION_TYPE")!="wayland" or not os.environ.get("WAYLAND_DISPLAY")
            or not os.environ.get("DBUS_SESSION_BUS_ADDRESS")):
        print("未找到原 GNOME Wayland 会话；不会切换桌面或使用全屏。",flush=True)
        return 2
    stop=Event();source=screen=None
    result=2
    try:
        source=GnomeScopedWindow(address=os.environ["DBUS_SESSION_BUS_ADDRESS"],
                                 deadline=time.monotonic()+44,current=lambda:not stop.is_set())
        code=secrets.token_hex(3).upper()
        source.request(code)
        print(f"请切换到要共享的一个窗口，打开 GNOME 顶栏叩问图标，核对 {code} 后点击允许。",flush=True)
        while not source.poll():time.sleep(.3)
        screen=source.open()
        first=screen.capture()
        if not screen.review_target_is_current(first):raise PermissionError
        boundary=time.monotonic()
        time.sleep(.15)
        second=screen.capture_for_review(first,lambda:not stop.is_set())
        if (second is None or not shows_after_dispatch(second,boundary,time.monotonic())
                or not screen.review_capture_is_current(second)):
            raise PermissionError
        print("两次独立的单窗口本地观察完成。未发送图像、模型请求或输入。",flush=True)
        result=0
    except (Exception,KeyboardInterrupt):
        print("单窗口共享未完成或已撤回。未尝试其他窗口、全屏或输入。",flush=True)
    finally:
        stop.set()
        if screen:screen.close()
        if source:
            try:source.close()
            except Exception:
                print("共享停止状态未能核实，请先用 GNOME 顶栏停止共享；不要重试。",flush=True)
                result=2
    return result


if __name__=="__main__":raise SystemExit(main())
