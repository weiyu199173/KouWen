"""Dormant Linux native risk presentation.

No caller, CLI, HTTP/JS command or device capability. GTK native delivery is
NOT proof of physical user identity under X11/XWayland (XTEST can masquerade).
A future real owner must independently exclude its own input and the risk
window, obtain actual user consent, and enforce the original Scope gates.
"""
from dataclasses import dataclass
import math
import sys
from threading import Event,current_thread,main_thread
from time import monotonic
import weakref

from desktop.assistant.native_parent_risk import NativeRiskOwner,ParentRiskConfirmation
from .macos_overlay import local_origin,local_page


def _duration_choices(values,confirm_seconds):
    """Caller supplies the policy; no selected/default product duration."""
    try:
        valid=(type(values) is tuple and 0<len(values)<=6 and
               all(type(n) is int and 0<n<2**53 for n in values) and len(set(values))==len(values) and
               type(confirm_seconds) in (int,float) and math.isfinite(confirm_seconds) and confirm_seconds>0)
    except OverflowError:valid=False
    if not valid:raise ValueError("explicit finite native risk choices required")
    return values


def _duration_label(seconds):
    days,remainder=divmod(seconds,86400)
    hours,remainder=divmod(remainder,3600)
    minutes,secs=divmod(remainder,60)
    return "".join(f"{n}{unit}" for n,unit in ((days,"天"),(hours,"小时"),(minutes,"分钟"),(secs,"秒")) if n)


def _rect(rect):
    bounds=(rect.x,rect.y,rect.width,rect.height)
    if not all(type(n) is int for n in bounds) or bounds[2]<=0 or bounds[3]<=0:
        raise ValueError("unknown native workarea")
    return bounds


def _within(inner,outer):
    return (inner[0]>=outer[0] and inner[1]>=outer[1] and
            inner[0]+inner[2]<=outer[0]+outer[2] and inner[1]+inner[3]<=outer[1]+outer[3])


def _retired_dialog(alive,mapped,realized,window):
    # Exact software destruction/retirement only, never an input or device
    # release receipt. Unknown values cannot publish a confirmation fact.
    return alive is False and mapped is False and realized is False and window is None


@dataclass(frozen=True,slots=True,eq=False,repr=False)
class _Pointer:
    window:object
    master:object
    source:object
    time:int
    x:float
    y:float

    def same_event(self,other):
        return (type(other) is _Pointer and self.window is other.window and self.master is other.master and
                self.source is other.source and self.time==other.time and self.x==other.x and self.y==other.y)

    def following(self,press):
        # GDK 32-bit event times share the native clock; don't compare to the
        # Host's monotonic clock. A wrapped timestamp is valid within this
        # short press/release sequence only, not a permission lifetime.
        return (type(press) is _Pointer and self.window is press.window and self.master is press.master and
                self.source is press.source and 0<((self.time-press.time)&0xffffffff)<=5000)


def _event_pointer(Gdk,event,kind,window):
    """Only a bounded primary pointer event on the actual button event window."""
    try:
        if (not isinstance(event,(Gdk.Event,Gdk.EventButton)) or not isinstance(window,Gdk.Window) or
                event.get_event_type()!=kind or event.send_event!=0 or event.get_window() is not window):
            return None
        button=event.get_button()
        coords=event.get_coords()
        at=event.get_time()
        master,source=event.get_device(),event.get_source_device()
        if (button!=(True,1) or not coords[0] or len(coords)!=3 or type(at) is not int or
                not 0<at<=0xffffffff or master is None or source is None):return None
        x,y=coords[1:]
        if not (math.isfinite(x) and math.isfinite(y) and 0<=x<window.get_width() and 0<=y<window.get_height()):
            return None
        return _Pointer(window,master,source,at,x,y)
    except Exception:return None


class LinuxParentRiskPresentation:
    """Explicit private GTK dialog, never constructed by the ordinary launcher.

    The actual original owner must create/show this on its GTK thread from an
    explicit native UI request. Only the dormant ConfirmedRiskFact can be read;
    not a parent execution grant. The currently supported confirmation gesture
    is a primary press/release, never a programmatic clicked/response signal.
    """
    def __init__(self,server,pet_window,web_view,*,duration_choices,confirm_seconds,qa_preview=None):
        if sys.platform!="linux" or current_thread() is not main_thread():
            raise RuntimeError("original Linux native main thread required")
        import gi
        for n,v in (("Gtk","3.0"),("Gdk","3.0"),("GdkX11","3.0"),("WebKit2","4.1")):
            gi.require_version(n,v)
        from gi.repository import Gtk,Gdk,GdkX11,GLib,WebKit2 as Web
        from desktop.host import Host
        if (type(getattr(server,"core",None)) is not Host or not local_origin(server.origin) or
                not isinstance(pet_window,Gtk.Window) or not isinstance(web_view,Web.WebView)):
            raise TypeError("actual original native Host/pet required")
        if qa_preview is not None:
            # QA wording can never hide a real provider/device permission.
            from desktop.qa.native_risk_card_support import RiskCardQA
            if type(qa_preview) is not RiskCardQA or not qa_preview.matches(server,pet_window,web_view):
                raise TypeError("exact read-only native risk QA owner required")
        self._qa_preview=qa_preview
        self.Gtk,self.Gdk,self.GdkX11,self.GLib,self.Web=Gtk,Gdk,GdkX11,GLib,Web
        self._host,self._origin=server.core,server.origin
        self._server=weakref.ref(server)
        self._pet,self._view=pet_window,web_view
        self._choices=_duration_choices(duration_choices,confirm_seconds)
        self._confirm_seconds=confirm_seconds
        self._thread=current_thread()
        self._retired=Event()
        self._closed=self._shown=self._dialog_alive=self._closing_dialog=False
        self._connections=[]
        self._timer=None
        self._slot=self._offer=self._fact=self._selected=self._pressed=None
        self._terms=self._deadline_text=""
        self._native,self._view_native,self._display,self._monitor,self._geometry,self._work,self._scale=self._native_scope()
        label=f"当前小球所在单显示器工作区（{self._work[2]}×{self._work[3]}，缩放 {self._scale}）"
        self._owner=NativeRiskOwner(self._native,object(),self._monitor,label)
        try:self._build()
        except Exception:
            self.close()
            raise

    def _native_scope(self):
        w,v=self._pet,self._view
        server=self._server()
        if (server is None or server.core is not self._host or server.origin!=self._origin or
                not w.get_mapped() or not v.get_mapped() or v.get_toplevel() is not w or
                not local_page(v.get_uri(),self._origin)):raise PermissionError("original pet not current")
        native,view_native,display=w.get_window(),v.get_window(),w.get_display()
        if (not isinstance(native,self.GdkX11.X11Window) or native.get_xid()<=1 or
                not isinstance(display,self.GdkX11.X11Display) or native.get_display() is not display or
                not isinstance(view_native,self.Gdk.Window) or view_native.get_display() is not display or
                display.get_n_monitors()!=1):
            raise PermissionError("native workarea not proved")
        monitor=display.get_monitor_at_window(native)
        if monitor is None or monitor is not display.get_monitor(0):
            raise PermissionError("native monitor changed")
        geometry,work=_rect(monitor.get_geometry()),_rect(monitor.get_workarea())
        scale=monitor.get_scale_factor()
        if not _within(work,geometry) or type(scale) is not int or scale<=0:
            raise PermissionError("native workarea not proved")
        return native,view_native,display,monitor,geometry,work,scale

    def _read_owner(self):
        if current_thread() is not self._thread or self._retired.is_set():return None
        try:
            if self._qa_preview is not None and not self._qa_preview.matches(self._server(),self._pet,self._view):
                self.withdraw();return None
            n,v,d,m,g,w,s=self._native_scope()
            if (n is self._native and v is self._view_native and d is self._display and m is self._monitor and
                    (g,w,s)==(self._geometry,self._work,self._scale)):
                return self._owner
        except Exception:pass
        self.withdraw()
        return None

    def _connect(self,obj,signal,fn):
        self._connections.append((obj,obj.connect(signal,fn)))

    def _build(self):
        Gtk,Gdk=self.Gtk,self.Gdk
        title="叩问 · 本次语音电脑操控风险确认"
        if self._qa_preview is not None:title="叩问 · 风险确认界面演练（不授权）"
        dialog=self._dialog=Gtk.Dialog(title=title,flags=Gtk.DialogFlags.MODAL)
        from desktop.native.vis_theme import skin_dialog
        skin_dialog(Gtk,dialog)
        self._dialog_alive=True
        dialog.set_transient_for(self._pet)
        dialog.set_destroy_with_parent(True)
        dialog.set_modal(True)
        dialog.set_default_size(min(460,max(200,self._work[2]-32)),-1)
        content=dialog.get_content_area()
        content.set_spacing(8)
        content.set_border_width(14)
        def label(text):
            w=Gtk.Label(label=text,xalign=0)
            w.set_line_wrap(True);w.set_max_width_chars(50)
            content.pack_start(w,False,False,0)
            return w
        if self._qa_preview is not None:
            label("界面演练：本次不会授予任何权限，不开麦、不看屏、不发模型、不操作电脑。"
                  "请选择演练期限，确认或取消仅验证本机卡片。")
        else:
            label("请本人选定本次授权上限并核对范围。普通本地待命不授电脑操控权限。")
        # No combo popup/focus-induced selection and no clicked handler.
        # Duration itself needs a current local event pair; no default.
        choices=Gtk.Grid(column_spacing=6,row_spacing=4)
        self._choice_buttons=[]
        for i,seconds in enumerate(self._choices):
            button=Gtk.Button(label=_duration_label(seconds))
            self._choice_buttons.append(button)
            choices.attach(button,i%2,i//2,1,1)
            button.add_events(Gdk.EventMask.BUTTON_PRESS_MASK|Gdk.EventMask.BUTTON_RELEASE_MASK|Gdk.EventMask.LEAVE_NOTIFY_MASK)
            button.connect("button-press-event",self._choice_press,i)
            button.connect("button-release-event",self._choice_release,i)
            button.connect("leave-notify-event",self._clear_press)
            button.connect("grab-broken-event",self._clear_press)
        content.pack_start(choices,False,False,0)
        self._details=label("尚未选择期限，未形成风险确认。")
        self._deadline=label("")
        self._confirm=Gtk.Button(label="确认演练（不授权限）" if self._qa_preview is not None else "确认所示本次范围")
        self._confirm.set_sensitive(False)
        # Not a Dialog OK response, default widget, or clicked grant handler.
        dialog.get_action_area().pack_start(self._confirm,False,False,0)
        dialog.add_button("取消",Gtk.ResponseType.CANCEL)
        dialog.set_default_response(Gtk.ResponseType.CANCEL)
        self._confirm.add_events(Gdk.EventMask.BUTTON_PRESS_MASK|Gdk.EventMask.BUTTON_RELEASE_MASK|Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self._confirm.connect("button-press-event",self._press)
        self._confirm.connect("button-release-event",self._release)
        self._confirm.connect("leave-notify-event",self._clear_press)
        self._confirm.connect("grab-broken-event",self._clear_press)
        dialog.connect("response",self._lost)
        dialog.connect("focus-out-event",self._dialog_focus_out)
        dialog.connect("unmap",self._dialog_unmapped)
        dialog.connect("destroy",self._dialog_destroyed)
        # Keep observing the original owner after a normal confirmed dialog
        # closes; a parent window/document/monitor generation change is veto.
        for obj,kind,fn in (
            (self._pet,"unmap",self._lost),(self._pet,"destroy",self._lost),
            (self._pet,"unrealize",self._lost),(self._pet,"screen-changed",self._lost),
            (self._pet,"configure-event",self._check_owner),
            (self._view,"unmap",self._lost),(self._view,"unrealize",self._lost),
            (self._view,"destroy",self._lost),(self._view,"hierarchy-changed",self._lost),
            (self._view,"load-changed",self._loading),(self._view,"load-failed",self._lost),
            (self._view,"web-process-terminated",self._lost),
            (self._display,"monitor-added",self._lost),(self._display,"monitor-removed",self._lost),
            (self._monitor,"notify::geometry",self._lost),(self._monitor,"notify::workarea",self._lost),
            (self._monitor,"notify::scale-factor",self._lost),
        ):self._connect(obj,kind,fn)

    def show(self):
        """Explicit actual native owner request; no default launcher call."""
        if self._shown or self._read_owner() is None or not self._dialog_alive:
            self.close()
            return False
        self._shown=True
        try:
            self._dialog.show_all()
            self._timer=self.GLib.timeout_add(250,self._tick)
            return True
        except Exception:
            self.close()
            return False

    def _choose(self,index):
        if self._slot is not None:self._slot.withdraw()
        self._slot=self._offer=self._selected=self._pressed=None
        self._confirm.set_sensitive(False)
        self._terms="尚未选择期限，未形成风险确认。"
        self._deadline_text=""
        self._details.set_text(self._terms);self._deadline.set_text(self._deadline_text)
        if not self._shown or not self._dialog_alive or self._read_owner() is None:return
        if type(index) is not int or not 0<=index<len(self._choices):return
        duration=self._choices[index]
        now=monotonic()
        cap=now+duration
        slot=ParentRiskConfirmation(self._host,self._owner,read_owner=self._read_owner,
                                    read_displayed=self._read_displayed)
        offer=slot.prepare(self._owner,cap_until=cap,confirm_until=min(cap,now+self._confirm_seconds))
        if offer is None or self._retired.is_set():
            slot.withdraw();self.close();return
        self._slot,self._offer,self._selected=slot,offer,index
        for i,button in enumerate(self._choice_buttons):
            button.set_label(("已选：" if i==index else "")+_duration_label(self._choices[i]))
        self._terms="\n".join((
            "工作区："+offer.owner.label, "项目："+(offer.project or "当前默认项目"),
            "实际配置接收方："+offer.recipient_label,
            "独立原权限候选路径："+", ".join(offer.recipient_paths),
            *offer.disclosure,
            f"你选择：{_duration_label(duration)}，从本次选择时起计算，不因确认续期。",
        ))
        self._details.set_text(self._terms)
        self._update_deadline()
        self._confirm.set_sensitive(True)

    def _update_deadline(self):
        if self._offer is not None:
            now=monotonic()
            self._deadline_text=(f"本次上限剩余 {max(0,math.ceil(self._offer.cap_until-now))} 秒；"
                                 f"此确认卡剩余 {max(0,math.ceil(self._offer.confirm_until-now))} 秒")
            self._deadline.set_text(self._deadline_text)

    def _dialog_current(self):
        try:
            d=self._dialog;native=d.get_window()
            return (self._read_owner() is self._owner and self._dialog_alive and
                    d.get_mapped() and d.is_active() and d.has_toplevel_focus() and
                    d.get_transient_for() is self._pet and isinstance(native,self.GdkX11.X11Window) and
                    native.get_display() is self._display and
                    self._display.get_monitor_at_window(native) is self._monitor and
                    _within(_rect(native.get_frame_extents()),self._work))
        except Exception:return False

    def _read_displayed(self):
        # Same offer, actual mapped modal dialog, complete visible current risk
        # content and selected duration. No field from a WebView or HTTP.
        try:
            o=self._offer
            widgets=(self._details,self._deadline,self._confirm,*self._choice_buttons)
            if (o is None or not self._dialog_current() or
                    not all(w.get_mapped() and w.get_visible() for w in widgets) or
                    not self._confirm.is_sensitive() or
                    any(b.get_label()!=(("已选：" if i==self._selected else "")+_duration_label(self._choices[i]))
                        for i,b in enumerate(self._choice_buttons)) or
                    self._details.get_text()!=self._terms or self._deadline.get_text()!=self._deadline_text or
                    not monotonic()<o.confirm_until):
                return None
            for label in (self._details,self._deadline):
                a=label.get_allocation()
                if a.width<=0 or a.height<label.get_preferred_height_for_width(a.width)[1]:return None
            return o
        except Exception:return None

    def _pointer(self,button,event,kind):
        try:
            w=button.get_event_window()
            mark=_event_pointer(self.Gdk,event,kind,w)
            # Current GTK event is a copy; equality of fields, not object equality.
            current=_event_pointer(self.Gdk,self.Gtk.get_current_event(),kind,w)
            return mark if mark is not None and mark.same_event(current) else None
        except Exception:return None

    def _arm(self,button,event,value):
        self._pressed=None
        if value is None or not button.get_mapped() or not button.is_sensitive():return True
        mark=self._pointer(button,event,self.Gdk.EventType.BUTTON_PRESS)
        if mark is not None:self._pressed=(button,value,mark,monotonic())
        return mark is None  # native pressed styling only for current delivery

    def _take_press(self,button,event,value):
        pressed,self._pressed=self._pressed,None
        if pressed is None or value is None or pressed[0] is not button or pressed[1] is not value:return False
        mark=self._pointer(button,event,self.Gdk.EventType.BUTTON_RELEASE)
        return mark is not None and mark.following(pressed[2]) and 0<monotonic()-pressed[3]<=5

    def _choice_press(self,button,event,index):
        return self._arm(button,event,button if self._dialog_current() else None)

    def _choice_release(self,button,event,index):
        if self._take_press(button,event,button if self._dialog_current() else None):
            self._choose(index)
        return True  # not a normal clicked grant path

    def _press(self,button,event):
        return self._arm(button,event,self._read_displayed())

    def _release(self,button,event):
        offer=self._read_displayed()
        if not self._take_press(button,event,offer):return True
        try:fact=self._slot.confirm_from_native_gesture(self._owner,offer)
        except Exception:fact=None
        if fact is None:
            self.close()
            return True
        # The fact remains a private unpublished candidate until the exact
        # intentional dialog destruction finishes. A failed/unknown disable,
        # timer removal, GTK close, or simultaneous owner veto must withdraw.
        try:
            self._confirm.set_sensitive(False)
            self._remove_timer()
            self._closing_dialog=True
            try:self._dialog.destroy()
            finally:self._closing_dialog=False
            if (not _retired_dialog(self._dialog_alive,self._dialog.get_mapped(),
                                     self._dialog.get_realized(),self._dialog.get_window()) or
                    self._retired.is_set() or self._slot.read_current(self._owner,fact) is not fact):
                raise PermissionError("risk dialog retirement unproved")
            self._fact=fact
        except Exception:
            self.close()
        return True

    def _clear_press(self,*_):
        self._pressed=None
        return False

    def _check_owner(self,*_):
        if self._read_owner() is None:self.close()
        return False

    def _loading(self,_view,event):
        if event==self.Web.LoadEvent.STARTED:self.close()

    def _dialog_focus_out(self,*_):
        # Only own synchronous destroy() permits focus/unmap signals from
        # that closing dialog. Cancel/response and original owner loss veto
        # even within the intentional destruction call.
        if not self._closing_dialog:self.close()
        return False

    def _dialog_unmapped(self,*_):
        if not self._closing_dialog:self.close()

    def _dialog_destroyed(self,widget):
        if widget is not self._dialog:
            self.close()
            return
        self._dialog_alive=False
        if not self._closing_dialog:self.close()

    def _lost(self,*_):
        self.close()
        return False

    def _tick(self):
        if self._read_owner() is None or (self._offer is not None and not monotonic()<self._offer.confirm_until):
            self._timer=None
            self.close()
            return False
        self._update_deadline()
        return self._dialog_alive

    def _remove_timer(self):
        timer,self._timer=self._timer,None
        if timer is not None and self.GLib.MainContext.default().find_source_by_id(timer):
            self.GLib.source_remove(timer)

    def read_fact(self):
        return self._slot.read_current(self._owner,self._fact) if self._read_owner() is self._owner and self._slot is not None else None

    def presentation_pending(self):
        """Read-only presentation liveness, not grant or physical-close proof."""
        return (self._shown and self._dialog_alive and self._fact is None and
                self._read_owner() is self._owner)

    def presentation_retired_known(self):
        """Same actual Gtk dialog's software destruction, not physical release."""
        if current_thread() is not self._thread:return False
        try:
            return _retired_dialog(self._dialog_alive,self._dialog.get_mapped(),
                                   self._dialog.get_realized(),self._dialog.get_window())
        except Exception:return False

    def withdraw(self):
        # Immediate veto only, no physical stop/release or grant, no GTK I/O.
        self._retired.set()
        if self._slot is not None:self._slot.withdraw()

    def close(self):
        self.withdraw()
        if current_thread() is not self._thread or self._closed:return
        self._closed=True
        self._remove_timer()
        for obj,serial in self._connections:
            try:obj.disconnect(serial)
            except Exception:pass
        self._connections.clear()
        if self._dialog_alive and not self._dialog.in_destruction():self._dialog.destroy()
