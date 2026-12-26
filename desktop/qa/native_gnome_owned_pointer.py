"""Explicit one-click GNOME fixture trial. Whole-seat pointer authorization.

No arbitrary app/coordinates, motion, real model, personal files, desktop
capture, or automatic retry. The standard OS button is seat-global, not
target-locked; obtain operator's separate informed consent before this test.
"""
import argparse
import os
from pathlib import Path
import secrets
import select
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event
import time

from .owned_xvfb_window import WIDTH,HEIGHT,BUTTON,MARK,BEFORE,AFTER
from .gnome_owned_click import POINT, OwnedClickBackend, execute_fixture


def _inside(x,y):
    return BUTTON[0]<=x<BUTTON[0]+BUTTON[2] and BUTTON[1]<=y<BUTTON[1]+BUTTON[3]


def fixture():
    # Only called in the newly created child on an explicitly allowed
    # graphical test session. No other application or ambient screen access.
    import gi
    gi.require_version("Gtk","3.0")
    from gi.repository import Gtk,Gdk,GLib
    Gtk.init([])
    window=Gtk.Window(title="叩问 · 自有按钮测试")
    window.set_decorated(False);window.set_resizable(False)
    window.set_default_size(WIDTH,HEIGHT)
    area=Gtk.DrawingArea();area.set_size_request(WIDTH,HEIGHT)
    state={"armed":False,"down":False,"done":False}
    def fill(cr,rect,color):
        r,g,b=color.to_bytes(3,"big")
        cr.set_source_rgb(r/255,g/255,b/255);cr.rectangle(*rect);cr.fill()
    def draw(_widget,cr):
        fill(cr,(0,0,WIDTH,HEIGHT),0x182B3C)
        fill(cr,BUTTON,0xD5EAF6)
        fill(cr,MARK,AFTER if state["done"] else BEFORE)
        x,y=POINT
        fill(cr,(x-1,y-9,3,19),0x182B3C);fill(cr,(x-9,y-1,19,3),0x182B3C)
        return False
    def press(_widget,event):
        if state["armed"] and not state["done"]:
            state["down"]=(event.button==1 and not event.send_event and _inside(event.x,event.y))
        return True
    def release(_widget,event):
        if (state["armed"] and state["down"] and not state["done"] and event.button==1
                and not event.send_event and _inside(event.x,event.y)):
            state["done"]=True;state["armed"]=False
            area.queue_draw()
            print("CLICK",flush=True)
        state["down"]=False
        return True
    def command(*_):
        line=sys.stdin.readline()
        if line=="ARM\n" and not state["done"]:
            state["armed"]=True;state["down"]=False;return True
        Gtk.main_quit();return False
    area.add_events(Gdk.EventMask.BUTTON_PRESS_MASK|Gdk.EventMask.BUTTON_RELEASE_MASK)
    area.connect("draw",draw);area.connect("button-press-event",press);area.connect("button-release-event",release)
    window.add(area);window.connect("destroy",lambda *_:Gtk.main_quit())
    GLib.io_add_watch(sys.stdin.fileno(),GLib.PRIORITY_DEFAULT,GLib.IO_IN|GLib.IO_HUP,command)
    window.show_all();print("READY",flush=True)
    Gtk.main()
    return 0


def _line(child,timeout):
    # Independent exact child-owned app event, bounded; no arbitrary content
    # forwarded. This channel cannot trigger the fixture's marker repaint.
    if child.stdout is None or not select.select([child.stdout],[],[],timeout)[0]:return None
    return child.stdout.readline(32).strip()


def _trial():
    from desktop.assistant.session import Assistant
    from desktop.assistant import delegation
    from desktop.dsh_visual.gnome_scoped import GnomeScopedWindow,_ProcessPin
    from desktop.native.linux_owned_pointer_portal import OwnedPointerPortal
    from desktop.native.linux_qa_pointer_release import QAPointerRelease
    stop=Event();source=portal=child=pin=app=None
    result=2
    try:
        marker=QAPointerRelease(os.environ["XDG_RUNTIME_DIR"])
        release_identity=marker.create()
    except (KeyError,OSError,ValueError):
        print("已有不明的鼠标释放状态或本机隔离不可用；先核对系统共享，不会再次操作。",flush=True)
        return 2
    cleanup_known=True
    with TemporaryDirectory(prefix="kouwen-owned-pointer-qa-") as directory:
        try:
            app=Assistant(Path(directory)/"state.sqlite3")
            task=delegation.start(app,"KouWen-QA","核对新建虚构按钮的一次本机点击")
            active=lambda:not stop.is_set() and marker.current(release_identity) and delegation.current(app,task)
            # Fixed same-code child, no arbitrary app/argv supplied by caller.
            child=subprocess.Popen([sys.executable,"-B","-m","desktop.qa.native_gnome_owned_pointer","--owned-fixture-child"],
                                   stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                                   text=True,bufsize=1,
                                   env={k:v for k,v in os.environ.items() if k in (
                                       "PATH","HOME","XDG_RUNTIME_DIR","WAYLAND_DISPLAY","XDG_SESSION_TYPE",
                                       "XDG_DATA_DIRS","XDG_CONFIG_DIRS",
                                       "DBUS_SESSION_BUS_ADDRESS","LANG","LC_ALL"
                                   )}|{"GDK_BACKEND":"wayland"})
            if _line(child,4)!="READY":raise PermissionError("owned window unavailable")
            pin=_ProcessPin(child.pid)
            source=GnomeScopedWindow(address=os.environ["DBUS_SESSION_BUS_ADDRESS"],
                                     deadline=time.monotonic()+44,current=active)
            if source.helper_version not in (2,3):raise PermissionError("point check helper required")
            portal=OwnedPointerPortal(source)
            print("请在系统原远程桌面弹窗只允许本次鼠标设备；不同意即取消。不会共享屏幕或键盘。",flush=True)
            portal.prepare()
            code=secrets.token_hex(3).upper()
            source.request(code,pointer_check=True)
            print(f"切到刚开的虚构按钮小窗，打开 GNOME 顶栏叩问，核对 {code} 并允许；"
                  "再将鼠标放回十字中心，停住鼠标，不要自己点击。",flush=True)
            while not source.poll():time.sleep(.25)
            backend=OwnedClickBackend(source,portal,pin,active)
            # One explicit placement interval, no global mouse polling.
            time.sleep(3)
            if not backend.ready(backend.target,POINT):
                raise PermissionError("fixture point unavailable")
            child.stdin.write("ARM\n");child.stdin.flush()
            status,facts=execute_fixture(app,task,backend,active=active,
                                         receipt=lambda:_line(child,.3)=="CLICK")
            if (status=="needs_user" and facts["readback"] and facts["fixture_receipt"]
                    and facts["submission_receipt"] and portal.press_ack and portal.release_ack):
                print("本次有同委托提交回执、应用自身按钮回执及同窗口新画面；未发送第二次输入。",flush=True)
                result=0
            else:print("本次未能核实；不会补点、重试或改用其他窗口。",flush=True)
        except (Exception,KeyboardInterrupt):
            print("终止本次单窗口试验。若已尝试输入，结果未知；不要重复点击。",flush=True)
        finally:
            stop.set()
            if portal:
                try:known=portal.close()
                except Exception:known=False
                if not known or portal.attempted and not portal.release_ack:
                    cleanup_known=False
                    print("鼠标设备释放未核实，请先在系统共享控制处停止；勿重试。",flush=True)
                    result=2
            if source:
                try:source.close()
                except Exception:
                    cleanup_known=False
                    print("所选窗口共享停止未核实，请用叩问顶栏停止。",flush=True);result=2
            if pin:pin.close()
            if child:
                # Only child process created above; no other process scan/kill.
                child.terminate()
                try:child.wait(2)
                except subprocess.TimeoutExpired:
                    child.kill();child.wait(2)
                for stream in (child.stdin,child.stdout):
                    if stream:stream.close()
            if app:app._dsh_live_creator.close()
    if cleanup_known:
        if not marker.clear_owned(release_identity):
            print("本次释放记录无法清理；不要再次试验。",flush=True)
            return 2
    else:
        print("已保留本次登录会话的未知释放阻塞；不会自动恢复。",flush=True)
    return result


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-seat-pointer-test-risk",action="store_true",
        help="The OS pointer grant is desktop-wide; even a focused test-window click can race with focus/hover changes.")
    parser.add_argument("--owned-fixture-child",action="store_true",help=argparse.SUPPRESS)
    args=parser.parse_args(argv)
    if args.owned_fixture_child:
        # The child cannot request input or capture. It only paints a fictional
        # local test window. In cloud/no display it refuses without opening.
        if os.environ.get("GDK_BACKEND")!="wayland" or not os.environ.get("WAYLAND_DISPLAY"):return 2
        return fixture()
    if not args.confirm_seat_pointer_test_risk:
        parser.error("需单独确认：系统授予的是整体桌面鼠标设备权限，目标切换竞态仍可能存在；仅执行自有虚构窗口的一次测试。")
    if (os.environ.get("XDG_SESSION_TYPE")!="wayland" or not os.environ.get("WAYLAND_DISPLAY")
            or not os.environ.get("DBUS_SESSION_BUS_ADDRESS")):
        print("无原 GNOME Wayland 会话，不开窗口或输入。",flush=True);return 2
    return _trial()


if __name__=="__main__":raise SystemExit(main())
