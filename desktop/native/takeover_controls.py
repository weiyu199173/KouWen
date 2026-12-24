"""Trusted projection/gesture boundary for the original V5 takeover material.

No startup, model, capture, input simulation, browser command, or authorization.
A native owner must supply the *actual* active operation scope and an independent
current-state/action adapter. Render ACKs are paint evidence only. An unavailable
surface must not hide the original application's Stop or be counted as admitted.
"""
from dataclasses import dataclass, field
import ctypes as C
import math
import time

from .x11_pet_shape import Rect, bind, spans

PHASES = frozenset(("acting","listening","paused","waiting"))
MICROPHONES = frozenset(("recording","muted","muting","resuming","unknown"))


@dataclass(frozen=True, slots=True, eq=False)
class TakeoverState:
    """Trusted in-process facts, NOT a data model supplied by a WebView.

    Opaque stable authorization/session and actual task objects; serial is a
    monotonic Host projection version across the surface lifetime, including
    task/voice transitions. revision/turn still identify the exact current task.
    No field from the browser creates or extends an authorization.
    """
    session: object = field(repr=False)
    task: object = field(repr=False)
    display_owner: object = field(repr=False)
    revision: int
    turn: int
    serial: int
    deadline: float
    authorized: bool
    active: bool
    stop_allowed: bool
    phase: str
    microphone: str
    release_known: bool | None


@dataclass(frozen=True, slots=True)
class TakeoverAction:
    # The Host must compare identity/serial again under its actual transaction.
    state: TakeoverState = field(repr=False)
    action: str


@dataclass(frozen=True, slots=True)
class ControlLayout:
    width: int
    height: int
    scale: int
    microphone: tuple
    stop: tuple


@dataclass(frozen=True, slots=True)
class _Projection:
    state: TakeoverState = field(repr=False)
    layout: ControlLayout
    revision: int
    prepared_at: float


def layout(width,height,scale=1):
    """Exactly matches the original 286x76 recessed well, not DOM geometry."""
    if (type(width) is not int or type(height) is not int or type(scale) is not int
            or not 640<=width<=8192 or not 360<=height<=8192 or not 1<=scale<=4):
        raise ValueError("unsupported takeover workarea")
    x=(width-286+1)//2  # JS Math.round((w-286)/2), including odd widths
    result=ControlLayout(width,height,scale,(x+9,18,x+88,58,6),
                         (x+286-74,18,x+286-9,58,6))
    # Same X Shape helper and physical coordinate bounds as original pet.
    spans((result.microphone,result.stop),scale)
    return result


def _number(value):
    try:return type(value) in (int,float) and math.isfinite(value)
    except OverflowError:return False


def _opaque(value):
    return value is not None and not isinstance(value,(str,bytes,int,float,bool,tuple,list,dict))


def eligible(state,now):
    if type(state) is not TakeoverState:return False
    return (_opaque(state.session) and _opaque(state.task) and _opaque(state.display_owner)
            and all(type(i) is int and 0<i<2**53 for i in (state.revision,state.turn,state.serial))
            and _number(state.deadline) and now<state.deadline
            and state.authorized is True and state.active is True and state.stop_allowed is True
            and type(state.phase) is str and state.phase in PHASES
            and type(state.microphone) is str and state.microphone in MICROPHONES
            and (state.release_known is None or type(state.release_known) is bool))


def _binding(left,right):
    return (left.session is right.session and left.task is right.task and left.display_owner is right.display_owner
            and left.revision==right.revision and left.turn==right.turn)


def _same(left,right):
    return (_binding(left,right) and left.serial==right.serial and left.deadline==right.deadline
            and left.authorized is right.authorized and left.active is right.active
            and left.stop_allowed is right.stop_allowed and left.phase==right.phase
            and left.microphone==right.microphone and left.release_known is right.release_known)


def _mic(state):
    # 'muted' without hardware release is not verified mute or safe resume.
    return "unknown" if state.microphone=="muted" and state.release_known is not True else state.microphone


def _left_action(state):
    if _mic(state)=="recording":return "temporary_mute"
    if _mic(state)=="muted":return "resume_microphone"
    return None


def _hit(x,y,r):
    if not _number(x) or not _number(y):return False
    l,t,rr,b,rad=r
    if not (l<=x<rr and t<=y<b):return False
    dx=max(l+rad-x, x-(rr-rad),0)
    dy=max(t+rad-y, y-(b-rad),0)
    return dx*dx+dy*dy<=rad*rad


def _painted(projection):
    state=projection.state
    return dict(revision=projection.revision,phase=state.phase,mic=_mic(state),
                left_enabled=_left_action(state) is not None)


class TakeoverControls:
    """Native main-thread binding: Host facts → visual projection → own input.

    set_shape(areas,scale) and verify_shape(areas,scale) target only the actual
    own popup XID; native_live() must independently require unlocked, no focus,
    32-bit/composited, same monitor/workarea and matching popup capability.
    paint(presentation|None) is the private renderer (no action input).
    hide_surface() must unmap/destroy the own popup, even when shape fails.
    dispatch(TakeoverAction) is a synchronous *request* to the current trusted
    Host transaction; only it may decide/acknowledge actual mute, resume or Stop.
    on_unavailable(reason) tells Host not to use loss of the alert as authority.
    """
    _PAINT_LIMIT=1.25
    def __init__(self,*,read_state, set_shape, verify_shape, paint, hide_surface,
                 native_live, dispatch, on_unavailable, clock=time.monotonic):
        if not all(callable(f) for f in (read_state,set_shape,verify_shape,paint,hide_surface,
                                       native_live,dispatch,on_unavailable,clock)):
            raise TypeError("native takeover owner required")
        self._read,self._set,self._verify,self._paint,self._hide=read_state,set_shape,verify_shape,paint,hide_surface
        self._live,self._dispatch,self._unavailable,self._clock=native_live,dispatch,on_unavailable,clock
        self._ready=self._pending=self._retained_stop=self._pressed=None
        self._areas=();self._scale=1
        self._highest=0;self._retired=0;self._draw=0
        self._used=set()
        self._closed=False
        self._last_failure=None

    def _state(self):
        # Exact actual Host read, never data from a page.
        try:
            state=self._read()
            return state if eligible(state,self._clock()) else None
        except Exception:return None

    def _native(self):
        try:return self._live() is True
        except Exception:return False

    def _shape(self,areas,scale):
        self._set(tuple(areas),scale)
        if self._verify(tuple(areas),scale) is not True:raise RuntimeError("own input region not verified")
        self._areas,self._scale=tuple(areas),scale

    def _clear(self,reason=None,*,retire=True):
        had_projection=self._ready is not None or self._pending is not None or self._retained_stop is not None
        if retire:self._retired=max(self._retired,self._highest)
        self._ready=self._pending=self._retained_stop=self._pressed=None
        self._used.clear()
        try:self._shape((),self._scale)
        except Exception:
            reason=reason or "shape_unavailable"
        try:self._paint(None)
        except Exception:reason=reason or "paint_unavailable"
        if had_projection or reason or self._closed:
            # This top popup is one-use. A subsequent actual task needs a new
            # native owner/XID. Late callbacks must not query closed XDisplay.
            self._closed=True
            # Even if ShapeInput failed, an own native window must be hidden.
            try:self._hide()
            except Exception:reason=reason or "hide_unconfirmed"
        if reason is not None and reason!=self._last_failure:
            self._last_failure=reason
            try:self._unavailable(reason)
            except Exception:pass
        return False

    def close(self):
        """Permanent surface-owner exit/revocation; never a request to reopen."""
        if self._closed:return False
        self._closed=True
        return self._clear()

    def surface_lost(self, *, unexpected=True):
        """Native destroy notification: no requests against the now-dead XID."""
        if self._closed:return False
        self._closed=True
        self._ready=self._pending=self._retained_stop=self._pressed=None
        self._areas=()
        if unexpected:
            try:self._unavailable("native_surface_lost")
            except Exception:pass
        return True

    def refresh(self,width,height,scale=1):
        """Call on main loop with actual native allocation, never page geometry."""
        if self._closed:return False
        state=self._state()
        if state is None:
            if self._ready or self._pending or self._retained_stop or self._areas:return self._clear()
            return False
        if not self._native():return self._clear("native_unavailable")
        try:
            current_layout=layout(width,height,scale)
            if self._verify(self._areas,self._scale) is not True:
                return self._clear("shape_unavailable")
        except Exception:return self._clear("geometry_unavailable")
        prior=self._pending or self._ready
        if state.serial<self._highest or state.serial<=self._retired:
            return self._clear("stale_state")
        if prior is not None and state.serial==prior.state.serial:
            if not _same(state,prior.state):return self._clear("conflicting_state")
            if current_layout==prior.layout:
                if self._pending is not None and self._clock()-prior.prepared_at>self._PAINT_LIMIT:
                    return self._clear("paint_timeout")
                return self._ready is not None
        if state.serial==self._highest and prior is None:
            return self._clear("stale_state")
        is_new_serial=state.serial>self._highest
        self._highest=max(self._highest,state.serial)
        self._draw+=1
        proposal=_Projection(state,current_layout,self._draw,self._clock())
        # For the *same exact live task* and same visible geometry the right
        # Stop label cannot change. Keep only that already-painted region
        # clickable while a new microphone/status label is being painted.
        old=self._ready or self._retained_stop
        keep_stop=bool(old and _binding(old.state,state) and old.layout==current_layout)
        self._ready=None;self._pending=proposal;self._pressed=None
        self._retained_stop=proposal if keep_stop else None
        if is_new_serial:self._used.clear()
        try:
            self._shape((current_layout.stop,) if keep_stop else (),scale)
            self._paint(_painted(proposal))
        except Exception:return self._clear("paint_or_shape_unavailable")
        return False

    def rendered(self,revision,width,height,scale):
        """A strict page render ACK; proves no authority or compositor order."""
        p=self._pending
        if (self._closed or p is None or type(revision) is not int or revision!=p.revision
                or type(width) is not int or type(height) is not int or type(scale) is not int
                or (width,height,scale)!=(p.layout.width,p.layout.height,p.layout.scale)):
            return False
        if self._clock()-p.prepared_at>self._PAINT_LIMIT:return self._clear("paint_timeout")
        state=self._state()
        if state is None or not _same(p.state,state) or not self._native():
            return self._clear("view_no_longer_current")
        areas=([p.layout.microphone] if _left_action(state) else [])+[p.layout.stop]
        try:self._shape(areas,scale)
        except Exception:return self._clear("shape_unavailable")
        self._ready=p;self._pending=self._retained_stop=None
        self._last_failure=None
        return True

    @property
    def ready(self):
        p=self._ready
        if p is None or self._closed:return False
        current=self._state()
        try:return current is not None and _same(p.state,current) and self._native() and self._verify(self._areas,self._scale) is True
        except Exception:return False

    def cancel_press(self):
        self._pressed=None

    def _action_at(self,x,y):
        p=self._ready or self._retained_stop
        if p is None or self._closed:return None
        state=self._state()
        if state is None or not _same(p.state,state) or not self._native():
            self._clear("view_no_longer_current")
            return None
        try:
            if self._verify(self._areas,self._scale) is not True:
                self._clear("shape_unavailable");return None
        except Exception:self._clear("shape_unavailable");return None
        if p.layout.stop in self._areas and _hit(x,y,p.layout.stop):
            return p,"stop_operation"
        action=_left_action(state)
        if (self._ready is p and action and p.layout.microphone in self._areas
                and _hit(x,y,p.layout.microphone)):
            return p,action
        return None

    @staticmethod
    def _primary(button,event_time,native_event):
        return (type(button) is int and button==1 and type(event_time) is int
                and 0<event_time<=0xffffffff and native_event is True)

    def press(self,x,y,*,button,event_time,native_event):
        self._pressed=None
        if not self._primary(button,event_time,native_event):return False
        candidate=self._action_at(x,y)
        if candidate is None:return False
        projection,action=candidate
        if (projection.state.serial,action) in self._used:return False
        self._pressed=(projection,action,event_time)
        return True

    def release(self,x,y,*,button,event_time,native_event):
        old,self._pressed=self._pressed,None
        if old is None or not self._primary(button,event_time,native_event):return False
        p,action,pressed_at=old
        if ((event_time-pressed_at)&0xffffffff)>2000:return False
        candidate=self._action_at(x,y)
        if candidate is None or candidate[0] is not p or candidate[1]!=action:return False
        key=(p.state.serial,action)
        if key in self._used:return False
        self._used.add(key)
        try:receipt=self._dispatch(TakeoverAction(p.state,action))
        except Exception:
            receipt=None
        if receipt is True:return True
        if receipt is False:
            self._used.discard(key)  # explicit denial, not an unknown outcome
            return False
        # Missing or non-boolean response is as uncertain as an exception:
        # close this presentation and never issue the same-version intent again.
        return self._clear("dispatch_unknown")


def _row_coverage(rows):
    """Canonical occupied pixels for small own XShape areas, merged per scanline."""
    result={}
    for x,y,w,h in rows:
        if not (0<=x<4096 and 0<=y<4096 and 0<w<=4096-x and 0<h<=4096-y):
            raise ValueError("unexpected own region")
        # Native controls occupy only a short top band. Do not expand
        # unexpected fullscreen rectangles into arbitrary memory.
        if h>256 or w>400 or y+h>256:raise ValueError("unexpected broad input region")
        for yy in range(y,y+h):result.setdefault(yy,[]).append((x,x+w))
    output=[]
    for y,items in sorted(result.items()):
        merged=[]
        for x,r in sorted(items):
            if merged and x<=merged[-1][1]:merged[-1][1]=max(merged[-1][1],r)
            else:merged.append([x,r])
        output.append((y,tuple(map(tuple,merged))))
    return tuple(output)


def own_shape_matcher(shape,xid):
    """Query only an existing own InputShape/XID (no desktop or pointer query)."""
    ext,xlib=C.CDLL("libXext.so.6"),C.CDLL("libX11.so.6")
    ptr,pint=C.c_void_p,C.POINTER(C.c_int)
    query=bind(ext,"XShapeGetRectangles",ptr,[ptr,C.c_ulong,C.c_int,pint,pint])
    free=bind(xlib,"XFree",C.c_int,[ptr])
    def match(areas,scale):
        count,order=C.c_int(-1),C.c_int()
        value=query(shape.display,xid,2,C.byref(count),C.byref(order))
        try:
            if not 0<=count.value<=2048 or count.value and not value:return False
            data=C.cast(value,C.POINTER(Rect)) if value else None
            actual=[(data[i].x,data[i].y,data[i].w,data[i].h) for i in range(count.value)]
            return _row_coverage(actual)==_row_coverage(spans(areas,scale))
        except Exception:return False
        finally:
            if value:free(value)
    return match


def bind_native_primary(Gtk,Gdk,widget,gate):
    """Own GTK view only; no DOM/HTTP input bridge, focus, or global capture."""
    gesture=Gtk.GestureMultiPress.new(widget);gesture.set_button(1)
    gesture.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
    def handle(action,kind):
        def event(current,count,x,y):
            if count!=1:return gate.cancel_press()
            try:
                ev=current.get_last_event(current.get_current_sequence())
                # On X11 send_event=False is NOT proof of a physical person;
                # never treat it as a new capability. Keep the Host guard.
                genuine=(ev is not None and ev.type==kind and not ev.send_event)
                button=int(ev.button) if genuine else 0
                stamp=int(ev.get_time()) if genuine else 0
            except Exception:return gate.cancel_press()
            action(x,y,button=button,event_time=stamp,native_event=genuine)
        return event
    gesture.connect("pressed",handle(gate.press,Gdk.EventType.BUTTON_PRESS))
    gesture.connect("released",handle(gate.release,Gdk.EventType.BUTTON_RELEASE))
    gesture.connect("cancel",lambda *_:gate.cancel_press())
    return gesture
