"""Explicit real-model, real selected-window acceptance test.

Reuses the existing owned GTK fixture, same local Task / checked input ledger,
real GNOME actor capture and standard OS pointer grant. No fixed proposal.
It is not the ordinary root UI ingress and is not arbitrary desktop control.
"""
import argparse
from getpass import getpass
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from .native_gnome_owned_pointer import _line
from .owned_xvfb_window import WIDTH,HEIGHT,BEFORE,AFTER


def trial():
    from desktop.assistant.session import Assistant
    from desktop.assistant import delegation
    from desktop.dsh_visual.gnome_scoped import _ProcessPin
    from desktop.dsh_visual.gnome_live import SelectedWindowGrant,run_selected_window
    from desktop.dsh_visual.observed_vision import DirectVisionReceiver
    from desktop.dsh_visual.__main__ import Stop
    from .gnome_owned_click import marker
    import time

    print("本次只允许刚创建的虚构窗口：屏幕图像仅内联发给 DeepSeek "
          "https://api.deepseek.com（deepseek-flash，每次最多 1024 输出 token，至多两次）。"
          "云端会处理图像，本地不保存图片，不上传 Files。系统授予整个座席的鼠标设备"
          "（非原子单窗锁），实际只尝试一次定位移动及一次鼠标左键按下/松开，"
          "焦点竞态仍可能存在。切换窗口、撤回系统共享、Ctrl+C 可终止；未知不重试。"
          "不读取其他 Key、历史、窗口、屏幕、键盘设备。",flush=True)
    try:
        if input("同意这一次测试请输入 YES：")!="YES":return 2
        goal=input("说出你对此虚构按钮窗口的实际任务：").strip()
        if not goal or len(goal)>400 or not goal.isprintable():return 2
        receiver=DirectVisionReceiver(getpass("仅本次视觉 API Key（不回显/不保存）："),1024,"none")
    except (EOFError,KeyboardInterrupt,ValueError):return 2
    stop=Stop();child=pin=app=None
    facts={"readback":False,"actual_button":False}
    with TemporaryDirectory(prefix="kouwen-owned-vision-qa-") as directory:
        try:
            app=Assistant(Path(directory)/"state.sqlite3")
            task=delegation.start(app,"KouWen-QA",goal)
            # Same proven synthetic GTK fixture as prior local input tests.
            # The child receives no key/goal and cannot send a device effect.
            child=subprocess.Popen([sys.executable,"-B","-m","desktop.qa.native_gnome_owned_pointer",
                                    "--owned-fixture-child"],stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,bufsize=1,
                                   env={k:v for k,v in os.environ.items() if k in (
                                       "PATH","HOME","XDG_RUNTIME_DIR","WAYLAND_DISPLAY","XDG_SESSION_TYPE",
                                       "XDG_DATA_DIRS","XDG_CONFIG_DIRS","DBUS_SESSION_BUS_ADDRESS","LANG","LC_ALL"
                                   )}|{"GDK_BACKEND":"wayland"})
            if _line(child,4)!="READY":raise PermissionError("owned window unavailable")
            pin=_ProcessPin(child.pid)
            def target_allowed(target):
                return (pin.current() and target.owner==pin.pid
                        and target.generation==pin.identity[2]
                        and (target.width,target.height)==(WIDTH,HEIGHT))
            def show(code):
                print(f"请切到刚打开的虚构按钮小窗，在 GNOME 顶栏叩问菜单核对 {code}，"
                      "允许本次选窗和鼠标位置核验；随后将鼠标放在小窗内任意位置。"
                      "不要自己点击，程序根据实际画面理解你的任务。",flush=True)
            def selected(_):
                child.stdin.write("ARM\n");child.stdin.flush()
                # Time to finish the actual menu and place pointer inside.
                until=time.monotonic()+2
                while not stop.is_set() and time.monotonic()<until:time.sleep(.05)
            def review(frame,choice):
                if choice is None or frame is None:return False
                if choice["action"]=="click":
                    return marker(frame)==BEFORE
                if choice["action"] in ("done","ask"):
                    # Original loop offers this only on its actual currently
                    # observed frame; never turn the model claim into proof.
                    if marker(frame)==AFTER:
                        facts["readback"]=True
                        facts["actual_button"]=_line(child,.3)=="CLICK"
                return False
            print("请在系统 RemoteDesktop 弹窗仅授予本次鼠标设备（不选屏幕/键盘）；"
                  "不接受即关闭。",flush=True)
            grant=SelectedWindowGrant(app,task,receiver,
                lambda:not stop.is_set() and child.poll() is None,
                target_allowed,show,selected,review,time.monotonic()+44)
            result=run_selected_window(app,task,stop,grant,
                address=os.environ["DBUS_SESSION_BUS_ADDRESS"],runtime=os.environ["XDG_RUNTIME_DIR"])
            if (result.cleanup_known and not result.uncertain_input
                    and result.receipts in (("submitted",),("submitted","submitted"))
                    and facts["readback"] and facts["actual_button"]):
                print("同一原委托实际模型决策后：收到本地输入、应用自身按钮回执、"
                      "新选窗画面核验和系统共享关闭回执。请人工核对目标是否真的完成。"
                      "不补点、不重试。",flush=True)
                return 0
            if not result.cleanup_known:
                print("共享或设备释放未核实；先在系统共享控制停止及核实，禁止重试。",flush=True)
            else:
                print("未能核实完整闭环；若已尝试输入结果仍须查看，不会补点或重发。",flush=True)
            return 2
        except (Exception,KeyboardInterrupt):
            print("本次已终止；不重试。如果尝试过输入请核对原窗口及系统共享。",flush=True)
            return 2
        finally:
            stop.set()
            if pin:pin.close()
            if child:
                child.terminate()
                try:child.wait(2)
                except subprocess.TimeoutExpired:
                    child.kill();child.wait(2)
                for stream in (child.stdin,child.stdout):
                    if stream:stream.close()
            if app:app._dsh_live_creator.close()


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-owned-vision-and-seat-risk",action="store_true",
                        help="Interactive one-trial explicit screen recipient and seat-wide pointer consent")
    args=parser.parse_args(argv)
    if not args.confirm_owned_vision_and_seat_risk:parser.error("必须明确选择单窗视觉和全座席鼠标设备测试风险")
    if (os.environ.get("XDG_SESSION_TYPE")!="wayland" or not os.environ.get("WAYLAND_DISPLAY")
            or not os.environ.get("DBUS_SESSION_BUS_ADDRESS") or not os.environ.get("XDG_RUNTIME_DIR")
            or not sys.stdin.isatty() or not sys.stderr.isatty()):
        print("需要本机 GNOME Wayland 和本人终端确认。未开启任何窗口、模型或设备。",flush=True)
        return 2
    return trial()

if __name__=="__main__":raise SystemExit(main())
