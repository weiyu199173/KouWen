"""Independent compact status strip for the actual temporarily muted parent.

No automatic display, mic access, startup, show-on-normal-standby, system IME
integration, or movement with the pet. The original Host owns parent grant,
task completion and the fresh-source resume transaction. A future native
owner uses its own ordinary utility window (never above secure/system IME
layers) with exact workarea/position, no focus or global input, and the
existing InputShape plus own XID proof. This component is a pure state/layout/
native gesture binding and native Gtk.Label layout; it opens no native window.
"""
from dataclasses import dataclass,field
import time

from .takeover_controls import _number,_opaque,_hit,TakeoverControls,bind_native_primary
from .takeover_overlay import GrantedWorkarea,same_area
from .x11_pet_shape import spans

_STATES=frozenset(("recording","standby","off","muted","muting","resuming","unknown"))
_LABELS={"muted":"语音已静音","muting":"正在静音","resuming":"正在恢复","unknown":"麦克风释放未核实"}
_WIDTH=236
_HEIGHT=34
_MARGIN=12


@dataclass(frozen=True,slots=True,eq=False)
class MutedNotice:
    """Only original trusted parent/ended-task facts, never page or timer fake."""
    owner:object=field(repr=False)
    display_owner:object=field(repr=False)
    ended_task:object|None=field(repr=False)
    serial:int
    deadline:float
    parent_authorized:bool
    operation_active:bool
    task_ended:bool
    necessary_notice:bool
    microphone:str
    release_known:bool|None


@dataclass(frozen=True,slots=True)
class ResumeMicrophone:
    # Only a request; Host must revalidate exact current parent/expiry,
    # actual previous physical release, one fresh source and its own version.
    state:MutedNotice=field(repr=False)


@dataclass(frozen=True,slots=True)
class StripLayout:
    x:int
    y:int
    width:int
    height:int
    scale:int
    resume:tuple


@dataclass(frozen=True,slots=True)
class _Shown:
    state:MutedNotice=field(repr=False)
    placement:StripLayout
    revision:int
    prepared_at:float


def placement(area):
    """No pet position or IME state argument; fixed within authorized workarea."""
    if (type(area) is not GrantedWorkarea or not _opaque(area.display_owner)
            or not all(type(v) is int for v in (area.x,area.y,area.width,area.height,area.scale))
            or not 640<=area.width<=8192 or not 360<=area.height<=8192 or not 1<=area.scale<=4):
        raise ValueError("unknown authorized workarea")
    # Workarea excludes desktop panel. It is deliberately not an IME widget,
    # topmost popup or a new taskbar. Actual OS IME/security layering requires
    # independent native proof; do not query or modify system IME.
    result=StripLayout(area.x+area.width-_WIDTH-_MARGIN,
                       area.y+area.height-_HEIGHT-_MARGIN,
                       _WIDTH,_HEIGHT,area.scale,(143,4,232,30,5))
    spans((result.resume,),area.scale)
    return result


def microphone_state(state):
    return "unknown" if state.microphone=="muted" and state.release_known is not True else state.microphone


def visible(state,now):
    if type(state) is not MutedNotice:return False
    if (not _opaque(state.owner) or not _opaque(state.display_owner)
            or type(state.serial) is not int or not 0<state.serial<2**53
            or not _number(state.deadline) or now>=state.deadline
            or state.parent_authorized is not True or state.operation_active is not False
            or type(state.task_ended) is not bool or type(state.necessary_notice) is not bool
            or type(state.microphone) is not str or state.microphone not in _STATES
            or state.release_known is not None and type(state.release_known) is not bool):
        return False
    mic=microphone_state(state)
    if state.task_ended:
        return _opaque(state.ended_task) and mic in _LABELS
    # Outside an actual ended-task mute, allow only a trusted necessary
    # physical release warning. A normal standby or recording state is hidden.
    return state.necessary_notice is True and mic=="unknown"


def _same(a,b):
    return (a.owner is b.owner and a.display_owner is b.display_owner and
            a.ended_task is b.ended_task and all(getattr(a,k)==getattr(b,k) for k in
            ("serial","deadline","parent_authorized","operation_active","task_ended",
             "necessary_notice","microphone","release_known")))


def can_resume(state):
    return state.task_ended is True and microphone_state(state)=="muted" and state.release_known is True


def presentation(shown):
    mic=microphone_state(shown.state)
    return dict(revision=shown.revision, microphone=mic,
                label=_LABELS[mic], resume=can_resume(shown.state))


class MutedStatusStrip:
    """Local owner binding. Renderer draws fixed labels; only actual native
    click on verified resume region can request same-parent new microphone.
    No automatic start/recovery, task Stop (task ended), or new authority.
    paint(presentation_or_None, placement_or_None), set/verify_shape(areas,scale)
    are trusted own-surface adapters. native_live(placement) checks actual
    no-focus/unlocked/unchanged workarea and own utility surface; hide_surface
    must hide even if shape removal fails.
    """
    _PAINT_LIMIT=1.25
    def __init__(self,*,read_state,read_workarea,native_live,paint,set_shape,
                 verify_shape,hide_surface,dispatch,on_unavailable,clock=time.monotonic):
        if not all(callable(f) for f in (read_state,read_workarea,native_live,paint,
             set_shape,verify_shape,hide_surface,dispatch,on_unavailable,clock)):
            raise TypeError("trusted native strip owner required")
        self._read,self._workarea,self._live,self._paint=read_state,read_workarea,native_live,paint
        self._set,self._verify,self._hide,self._dispatch=set_shape,verify_shape,hide_surface,dispatch
        self._notify,self._clock=on_unavailable,clock
        self._pending=self._ready=self._pressed=None
        self._regions=();self._scale=1
        self._max_serial=self._retired=self._draw=0
        self._requested=set()
        self._closed=False

    def _state_layout(self):
        try:
            state=self._read()
            if not visible(state,self._clock()):return None
            area=self._workarea(state)
            if type(area) is not GrantedWorkarea or area.display_owner is not state.display_owner:return None
            return state,placement(area)
        except Exception:return None

    def _native(self,p):
        try:return self._live(p) is True
        except Exception:return False

    def _shape(self,regions,scale):
        self._set(tuple(regions),scale)
        if self._verify(tuple(regions),scale) is not True:raise RuntimeError("own strip shape not verified")
        self._regions,self._scale=tuple(regions),scale

    def _clear(self,reason=None):
        had=self._pending or self._ready
        self._retired=max(self._retired,self._max_serial)
        self._pending=self._ready=self._pressed=None;self._requested.clear()
        try:self._shape((),self._scale)
        except Exception:reason=reason or "strip_shape_unavailable"
        try:self._paint(None,None)
        except Exception:reason=reason or "strip_paint_unavailable"
        if had or reason or self._closed:
            try:self._hide()
            except Exception:reason=reason or "strip_hide_unconfirmed"
        if reason:
            try:self._notify(reason)
            except Exception:pass
        return False

    def close(self):
        if self._closed:return False
        self._closed=True
        return self._clear()

    def surface_lost(self, *, unexpected=True):
        """An actual native destroy means no later query of the dead XID."""
        if self._closed:return False
        self._closed=True
        self._ready=self._pending=self._pressed=None
        self._regions=()
        if unexpected:
            try:self._notify("strip_surface_lost")
            except Exception:pass
        return True

    def refresh(self):
        if self._closed:return False
        view=self._state_layout()
        if view is None:
            if self._pending or self._ready or self._regions:return self._clear()
            return False
        state,p=view
        if not self._native(p):return self._clear("strip_native_unavailable")
        try:
            if self._verify(self._regions,self._scale) is not True:return self._clear("strip_shape_unavailable")
        except Exception:return self._clear("strip_shape_unavailable")
        old=self._pending or self._ready
        if state.serial<self._max_serial or state.serial<=self._retired:return self._clear("strip_stale")
        if old is not None and old.state.serial==state.serial:
            if not _same(old.state,state):return self._clear("strip_conflict")
            if old.placement==p:
                if self._pending and self._clock()-old.prepared_at>self._PAINT_LIMIT:
                    return self._clear("strip_paint_timeout")
                return self._ready is not None
        if state.serial==self._max_serial and old is None:return self._clear("strip_stale")
        if state.serial>self._max_serial:self._requested.clear()
        self._max_serial=max(self._max_serial,state.serial);self._draw+=1
        self._pending=_Shown(state,p,self._draw,self._clock())
        self._ready=self._pressed=None
        try:
            self._shape((),p.scale)
            self._paint(presentation(self._pending),p)
        except Exception:return self._clear("strip_paint_or_shape_unavailable")
        return False

    def rendered(self,revision,placement_actual):
        p=self._pending
        if (p is None or type(revision) is not int or p.revision!=revision
                or type(placement_actual) is not StripLayout or placement_actual!=p.placement):return False
        current=self._state_layout()
        if (current is None or not _same(p.state,current[0]) or p.placement!=current[1]
                or not self._native(p.placement) or self._clock()-p.prepared_at>self._PAINT_LIMIT):
            return self._clear("strip_view_not_current")
        try:self._shape((p.placement.resume,) if can_resume(p.state) else (),p.placement.scale)
        except Exception:return self._clear("strip_shape_unavailable")
        self._ready=p;self._pending=None
        return True

    def _action_at(self,x,y):
        ready=self._ready
        if ready is None or not can_resume(ready.state) or ready.state.serial in self._requested:return None
        current=self._state_layout()
        if (current is None or not _same(ready.state,current[0]) or ready.placement!=current[1]
                or not self._native(ready.placement)):self._clear("strip_view_not_current");return None
        try:
            if self._verify(self._regions,self._scale) is not True:self._clear("strip_shape_unavailable");return None
        except Exception:self._clear("strip_shape_unavailable");return None
        if ready.placement.resume in self._regions and _hit(x,y,ready.placement.resume):return ready
        return None

    def cancel_press(self):self._pressed=None

    def press(self,x,y,*,button,event_time,native_event):
        self._pressed=None
        if not TakeoverControls._primary(button,event_time,native_event):return False
        p=self._action_at(x,y)
        if p is None:return False
        self._pressed=(p,event_time);return True

    def release(self,x,y,*,button,event_time,native_event):
        old,self._pressed=self._pressed,None
        if old is None or not TakeoverControls._primary(button,event_time,native_event):return False
        p,stamp=old
        if ((event_time-stamp)&0xffffffff)>2000 or self._action_at(x,y) is not p:return False
        self._requested.add(p.state.serial)
        try:receipt=self._dispatch(ResumeMicrophone(p.state))
        except Exception:receipt=None
        if receipt is True:return True
        if receipt is False:
            self._requested.discard(p.state.serial)  # explicit denial only
            return False
        return self._clear("strip_resume_unknown")


def _valid_presentation(shown,expected_layout):
    return (type(shown) is dict and set(shown)=={"revision","microphone","label","resume"}
            and type(shown["revision"]) is int and 0<shown["revision"]<2**53
            and type(shown["microphone"]) is str and shown["microphone"] in _LABELS
            and shown["label"]==_LABELS[shown["microphone"]]
            and type(shown["resume"]) is bool and shown["resume"]==(shown["microphone"]=="muted")
            and type(expected_layout) is StripLayout)


_CSS=b"""
#kouwen-muted-shell {
  background-color: rgba(11,10,16,.89);
  border: none;
  border-radius: 7px;
  box-shadow: none;
}
#kouwen-muted-text, #kouwen-muted-resume {
  color: #fff1db;
  font-family: "Noto Sans CJK SC", "Microsoft YaHei", sans-serif;
  font-size: 13px;
  padding: 0;
}
#kouwen-muted-resume {
  font-weight: 600;
  background-color: rgba(28,24,31,.75);
  border: 1px solid rgba(211,186,143,.36);
  border-radius: 5px;
  box-shadow: none;
}
"""


class StripWidget:
    """Actual native Gtk labels and local styling, no web or Cairo GI bridge.

    Create only in the trusted GTK main thread, inside the future independent
    ordinary utility/status surface. This widget does not create that window,
    map any desktop surface, pull focus, or choose monitor. No GTK Button
    action, keyboard activation, URL or implicit click. The native owner
    binds bind_native_primary(Gtk,Gdk,widget,strip_gate), own shape, and
    calls strip_gate.rendered only after actual mapped allocation returned by
    native_allocated and independent native geometry/secure checks.
    """
    def __init__(self,Gtk,Pango):
        self.widget=Gtk.EventBox()
        self.widget.set_name("kouwen-muted-shell")
        self.widget.set_can_focus(False)
        self.widget.set_size_request(_WIDTH,_HEIGHT)
        self.fixed=Gtk.Fixed()
        self.fixed.set_can_focus(False)
        self.fixed.set_size_request(_WIDTH,_HEIGHT)
        self.widget.add(self.fixed)
        self.status=Gtk.Label()
        self.status.set_name("kouwen-muted-text")
        self.resume=Gtk.Label()
        self.resume.set_name("kouwen-muted-resume")
        for label in (self.status,self.resume):
            label.set_can_focus(False);label.set_selectable(False)
            label.set_xalign(.5);label.set_yalign(.5)
            label.set_ellipsize(Pango.EllipsizeMode.END)
        self.fixed.put(self.status,5,4)
        self.fixed.put(self.resume,143,4)
        self.resume.set_size_request(89,26)
        provider=Gtk.CssProvider();provider.load_from_data(_CSS)
        self._provider=provider  # same resource lifetime as widget
        for widget in (self.widget,self.status,self.resume):
            widget.get_style_context().add_provider(provider,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self._shown=self._layout=None
        self.widget.hide()

    def paint(self,presentation_value,placement_value):
        if presentation_value is None:
            self._shown=self._layout=None
            self.widget.hide()
            return
        if not _valid_presentation(presentation_value,placement_value):
            raise ValueError("invalid strip presentation")
        self._shown=dict(presentation_value);self._layout=placement_value
        self.status.set_text(presentation_value["label"])
        self.status.set_size_request(130 if presentation_value["resume"] else 226,26)
        self.resume.set_text("恢复麦克风")
        self.fixed.show();self.status.show()
        if presentation_value["resume"]:self.resume.show()
        else:self.resume.hide()
        self.widget.show()
        self.widget.queue_draw()

    def native_allocated(self):
        """Return exact own mapped labels/layout, not a compositor/pixel proof."""
        shown,p=self._shown,self._layout
        if shown is None or p is None or not self.widget.get_mapped() or not self.status.get_mapped():return None
        alloc=self.widget.get_allocation()
        if (alloc.width,alloc.height)!=(p.width,p.height) or self.status.get_text()!=shown["label"]:return None
        if shown["resume"]:
            if not self.resume.get_mapped() or self.resume.get_text()!="恢复麦克风":return None
            r=self.resume.get_allocation()
            # Gtk.Fixed allocation is widget local; use translate_coordinates
            # where available to avoid mistaking top-level allocation offsets.
            pos=self.resume.translate_coordinates(self.widget,0,0)
            if not isinstance(pos,tuple) or len(pos)!=3 or pos[0] is not True:return None
            if (pos[1],pos[2],r.width,r.height)!=(143,4,89,26):return None
        elif self.resume.get_visible():return None
        return shown["revision"],p
