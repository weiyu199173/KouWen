"""Native opt-in visual capability for the ordinary independent root.

This is an in-process native authority, not a renderer command, a DSH tool
or another assistant. Startup configuration does not permit a frame/command.
One owner's explicitly confirmed task is followed by two real OS selections.
"""
import os
from pathlib import Path
import re
import stat
import threading
import time

from desktop.assistant import delegation
from .__main__ import Stop
from .gnome_live import SelectedWindowGrant, SelectedWindowResult, run_selected_window
from .observed_vision import DirectVisionReceiver
from .official_vision import OfficialRootVisionLink
from .gnome_scoped import GnomeScopedWindow

_NATIVE=object()


def _yes(check):
    try:return check() is True
    except Exception:return False


def _native_environment():
    # No account, profile, filesystem contents, display, pointer, or Key
    # discovery. Only the caller's actual login metadata.
    address=os.environ.get("DBUS_SESSION_BUS_ADDRESS","")
    runtime=os.environ.get("XDG_RUNTIME_DIR","")
    if (os.environ.get("XDG_SESSION_TYPE")!="wayland" or not os.environ.get("WAYLAND_DISPLAY")
            or not address.startswith("unix:") or ";" in address or len(address)>1024
            or not Path(runtime).is_absolute()):return None
    try:
        info=Path(runtime).lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid!=os.getuid() or info.st_mode&0o077:return None
    except OSError:return None
    return address,runtime


def _helper_ready(address):
    # Metadata-only private bus lookup, actual GNOME Shell executable/UID
    # and GetVersion; never Request, Capture, PointerLocal or device grant.
    source=None;ready=False
    try:
        source=GnomeScopedWindow(address=address,deadline=time.monotonic()+4,current=lambda:True)
        ready=source.helper_version==3
    except Exception:return False
    finally:
        if source is not None:
            try:source.close()
            except Exception:ready=False
    return ready


class NativeRootVisualCapability:
    """Exact trusted startup instance, private owner and explicit receiver.

    Available means the native setup was accepted and the system helper
    version checked, not that the user has selected a window, the model
    works, or the OS has given pointer access. Those follow a real Task.
    """
    def __init__(self,mint,app,receiver,environment,confirm):
        if (mint is not _NATIVE or type(receiver) not in (DirectVisionReceiver,OfficialRootVisionLink)
                or type(environment) is not tuple or len(environment)!=2
                or not callable(confirm)):
            raise PermissionError("trusted native setup required")
        self._app,self._receiver,self._environment=app,receiver,environment
        self._confirm=confirm
        self._closed=threading.Event()
        self._lock=threading.Lock()
        self._inflight=False
        self._drained=threading.Event();self._drained.set()

    def available(self):
        with self._lock:
            return not self._closed.is_set() and self._receiver is not None and (
                type(self._receiver) is DirectVisionReceiver or self._receiver.available())

    def uses_official(self):
        with self._lock:return type(self._receiver) is OfficialRootVisionLink

    def close(self):
        self._closed.set()
        with self._lock:self._receiver=None

    def join(self,timeout=4):
        """Called outside the original Host lock after local close/veto."""
        return self._drained.wait(timeout)

    def run(self,app,task,stop,*,progress=None,origin=None):
        """Called only by root worker after its actual Task CAS, never GTK.

        progress(stage, value=None) is the exact current task's existing
        Host projection. It must acknowledge displaying the selection
        challenge; nobody can grant a scope from a progress notification.
        """
        def result(status):
            return SelectedWindowResult(task.task_id,task.revision,status,True,False,())
        if (app is not self._app or type(task) is not delegation.Delegation
                or not isinstance(stop,threading.Event) or not callable(progress)
                or stop.is_set() or not delegation.current(app,task)):
            return result("awaiting_permissions")
        with self._lock:
            if self._inflight or self._closed.is_set() or self._receiver is None:
                return result("awaiting_permissions")
            self._inflight=True;self._drained.clear()
            receiver=self._receiver
        try:
            local_stop=Stop()
            def consent_live():
                # This is the actual root/native local withdrawal event.
                # Keep it independent of the scope's original SQLite owner
                # fence; asking the same Stop recursively as a separate
                # permission witness can exhaust the final short proof.
                return not stop.is_set() and not self._closed.is_set()
            local_stop.revoked=lambda:not consent_live()
            def current():
                return not local_stop.is_set() and delegation.current(app,task)
            def publish(stage,value=None):
                return current() and _yes(lambda:progress(stage,value)) and current()
            if (not publish("confirming") or not _yes(lambda:self._confirm(task,current))
                    or not current()):return result("awaiting_permissions")
            if type(receiver) is OfficialRootVisionLink:
                receiver=receiver.bind(app,task,origin)
            if not publish("os_consent"):return result("awaiting_permissions")
            def show(code):
                if not re.fullmatch(r"[0-9A-F]{6}",code) or not publish("select_window",code):
                    raise PermissionError("native selection challenge not projected")
            def selected(_):
                if not publish("selected"):raise PermissionError("selection retired")
                # Actual selected menu closes; the user places the pointer in
                # the chosen window, no fabricated position or global polling.
                until=time.monotonic()+2
                while current() and time.monotonic()<until:time.sleep(.05)
            def allowed(target):
                # Actual Shell selection and process pin define the user's
                # one current window. Exclude the assistant's own process.
                return current() and target.owner!=os.getpid()
            grant=SelectedWindowGrant(app,task,receiver,consent_live,allowed,show,selected,
                lambda _frame,choice:current() and choice is not None and choice.get("action")=="click",
                time.monotonic()+44,lambda stage:publish(stage))
            return run_selected_window(app,task,local_stop,grant,
                address=self._environment[0],runtime=self._environment[1])
        except PermissionError:
            return result("awaiting_permissions")
        finally:
            with self._lock:self._inflight=False;self._drained.set()


def _confirm_task_on_main(task,current):
    """A true one-task native choice before any capture/device permission.

    GTK work lives on the original UI thread. The worker may be withdrawn
    while waiting; a late affirmative response cannot revive it.
    """
    from gi.repository import Gtk,GLib
    answered=threading.Event()
    accepted=[]
    expires=time.monotonic()+60
    def alive():return _yes(current) and time.monotonic()<expires and not answered.is_set()
    def display():
        if not alive():
            answered.set();return False
        dialog=Gtk.Dialog(title="叩问 · 本次电脑操作",flags=Gtk.DialogFlags.MODAL)
        dialog.add_button("取消",Gtk.ResponseType.CANCEL)
        dialog.add_button("继续选窗",Gtk.ResponseType.OK)
        box=dialog.get_content_area();box.set_border_width(14)
        text=("目标："+task.goal+"\n\n本人将选择一个真实前台窗口。本次为首次有界能力，"
              "仅一次低风险鼠标点击及必要的定位移动/新画面核验；系统授予的是整个座席鼠标设备，"
              "不是原子单窗锁。所选窗口图像经明确配置的 DeepSeek 视觉服务处理。"
              "请不要选择含密码、财务、隐私等敏感内容或不可逆操作的窗口。")
        label=Gtk.Label(label=text);label.set_line_wrap(True);label.set_max_width_chars(62)
        label.set_xalign(0);box.pack_start(label,True,True,0)
        cb=Gtk.CheckButton(label="本人同意这一目标、所选窗口图像与低风险点击范围")
        box.pack_start(cb,False,False,0)
        dialog.set_default_response(Gtk.ResponseType.CANCEL)
        dialog.set_keep_above(True)
        def tick():
            if alive():return True
            dialog.response(Gtk.ResponseType.CANCEL)
            return False
        source=GLib.timeout_add(100,tick)
        try:
            dialog.show_all();dialog.present()
            if (dialog.run()==Gtk.ResponseType.OK and cb.get_active() is True
                    and alive()):accepted.append(True)
        finally:
            if GLib.MainContext.default().find_source_by_id(source) is not None:GLib.source_remove(source)
            dialog.destroy();answered.set()
        return False
    GLib.idle_add(display)
    while alive() and not answered.wait(.05):pass
    return answered.is_set() and accepted==[True] and _yes(current)


def present_native_visual_capability(app,*,official=None,allow_manual=True):
    """Only original native main startup, explicitly requested by owner.

    Prefer the already configured exact official API-key route when its
    signed presence is known; otherwise the explicit manual transient
    configuration remains available. No API call or image at startup.
    """
    environment=_native_environment()
    if environment is None or not _helper_ready(environment[0]):return None
    from gi.repository import Gtk
    use_official=type(official) is OfficialRootVisionLink and official.available()
    if not use_official and allow_manual is not True:return None
    dialog=Gtk.Dialog(title="叩问 · 电脑操作能力",flags=Gtk.DialogFlags.MODAL)
    dialog.add_button("仅普通交流",Gtk.ResponseType.CANCEL)
    dialog.add_button("启用选窗能力",Gtk.ResponseType.OK)
    box=dialog.get_content_area();box.set_border_width(14)
    label=Gtk.Label(label=("本次开启叩问电脑操作候选，仅在实际电脑操作任务时确认并选定单个窗口。"
          "图像以内联方式发送 DeepSeek https://api.deepseek.com，deepseek-flash（每次最多1024输出 token）"
          "用于视觉理解；云端会处理图片。本地不保存图像，不上传 Files。"+
          ("复用当前 DSH 已配置的 DeepSeek 官方 API-key 路由，密钥不离开官方进程。" if use_official else
           "当前官方 API-key 路由未就绪；可以明确配置仅本次视觉密钥，不读取旧密钥，不自动回退。")+
          "系统鼠标设备是全座席许可；当前首个能力仅一次低风险点击，非原子目标锁。"
          "可随时撤回/停止；未知不重试。本次配置不自动开启屏幕、鼠标或任务。"))
    label.set_line_wrap(True);label.set_max_width_chars(62);label.set_xalign(0)
    box.pack_start(label,True,True,0)
    entry=None
    if not use_official:
        entry=Gtk.Entry();entry.set_visibility(False);entry.set_placeholder_text("仅本次进程的独立视觉 API Key")
        box.pack_start(entry,False,False,0)
    cb=Gtk.CheckButton(label="本人明确同意此视觉收件方与选窗鼠标风险")
    box.pack_start(cb,False,False,0)
    dialog.set_default_response(Gtk.ResponseType.CANCEL)
    dialog.set_keep_above(True)
    try:
        dialog.show_all();dialog.present()
        if dialog.run()!=Gtk.ResponseType.OK or cb.get_active() is not True:return None
        try:
            if use_official:
                if not official.available():return None
                receiver=official
            else:receiver=DirectVisionReceiver(entry.get_text(),1024,"none")
        except ValueError:return None
        return NativeRootVisualCapability(_NATIVE,app,receiver,environment,_confirm_task_on_main)
    finally:
        if entry is not None:entry.set_text("")
        dialog.destroy()
