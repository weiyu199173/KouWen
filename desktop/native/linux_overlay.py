"""Existing pet + original loopback Host in a real, shaped X11/XWayland GTK window."""
import json
import math
import os
import signal
import sys
import time
from dataclasses import dataclass
from threading import current_thread, main_thread

from .macos_overlay import KEY, LAYOUT_BODY, hits, local_origin, local_page, validated_layout
from .x11_pet_shape import InputShape

# Linux alone chooses how the bounded transparent carrier opens around the
# *actual orb*. The work area and GTK pointer positions share logical units;
# XShape scales only its own in-window hit regions, never these coordinates.
@dataclass(frozen=True)
class OrbFrame:
    x:int
    y:int
    width:int
    height:int
    horizontal:str
    vertical:str
    center_x:float
    center_y:float
    margin_x:float=8
    margin_y:float=8
    rail:int=340


ANCHOR_MARGIN=8


def _axis_anchor(low,extent,center,orb,max_size,min_size):
    # Keep the complete orb inside the current monitor. On a genuinely
    # undersized work area leave the last usable layout rather than clipping
    # a control or asking the WM to put its transparent window off screen.
    if extent<min_size or not 0<orb<=max_size-2*ANCHOR_MARGIN:
        return None
    high=low+extent
    half=orb/2
    center=max(low+ANCHOR_MARGIN+half,min(high-ANCHOR_MARGIN-half,center))
    if center<low+extent/2:
        start=max(low,round(center-half-ANCHOR_MARGIN))
        size=min(max_size,high-start)
        side='low'
    else:
        end=min(high,round(center+half+ANCHOR_MARGIN))
        size=min(max_size,end-low)
        start=end-size
        side='high'
    if size<min_size:
        return None
    return start,size,side,center


def orb_frame(work,center,orb):
    """Bounded carrier, full orb and inward opening on either monitor edge."""
    try:
        l,t,w,h=work;cx,cy=center;ow,oh=orb
        values=(l,t,w,h,cx,cy,ow,oh)
        if any(type(v) not in (int,float) or not math.isfinite(v) or abs(v)>65535 for v in values):return None
        if any(type(v) is not int for v in (l,t,w,h)) or w<210 or h<200:return None
        # The shortened native controls fit the supported responsive rail.
        # On a thin monitor a move may be unavailable; never clip the orb.
        x=_axis_anchor(l,w,cx,ow,388,min(306,w))
        y=_axis_anchor(t,h,cy,oh,540,200)
        if x is None or y is None:return None
        return OrbFrame(x[0],y[0],x[1],y[1],
            'left' if x[2]=='low' else 'right',
            'top' if y[2]=='low' else 'bottom',x[3],y[3])
    except (ValueError,TypeError):return None


def _allocated_axis(low,extent,center,orb,allocated,preferred=None,required=0):
    """Keep the *actual* nonresizable GTK carrier inside its monitor."""
    if not 0<orb+2*ANCHOR_MARGIN<=allocated<=extent:return None
    high=low+extent;half=orb/2
    center=max(low+ANCHOR_MARGIN+half,min(high-ANCHOR_MARGIN-half,center))
    if preferred in ('low','high'):
        # The ball is not tied to either half of the screen. Keep its
        # existing direction unless the measured space for its surrounding
        # controls actually runs out; only then prefer the other side.
        capacity=min(allocated-orb-2*ANCHOR_MARGIN,high-center-half-ANCHOR_MARGIN)
        reverse=min(allocated-orb-2*ANCHOR_MARGIN,center-low-half-ANCHOR_MARGIN)
        available,other=(capacity,reverse) if preferred=='low' else (reverse,capacity)
        near_low=preferred=='low'
        if available+0.5<required and other>available+0.5:
            near_low=not near_low
    else:
        # First placement has no established direction.
        near_low=center<low+extent/2
    ideal=center-(half+ANCHOR_MARGIN if near_low else allocated-half-ANCHOR_MARGIN)
    origin=max(low,min(high-allocated,round(ideal)))
    margin=center-origin-half if near_low else origin+allocated-center-half
    return origin,'low' if near_low else 'high',center,margin


def allocated_orb_frame(work,center,orb,allocation,*,preferred=None,required=(0,0)):
    """Reposition inside the confirmed carrier, not a wished-for resize.

    Nonresizable Gtk3 may retain 388x540 despite resize(388,492); adjust
    the inner anchor margin when the full carrier cannot follow the orb.
    """
    try:
        l,t,w,h=work;cx,cy=center;ow,oh=orb;aw,ah=allocation
        values=(l,t,w,h,cx,cy,ow,oh,aw,ah)
        if any(type(v) not in (int,float) or not math.isfinite(v) or abs(v)>65535 for v in values):return None
        if any(type(v) is not int for v in (l,t,w,h,aw,ah)) or not 210<=aw<=388 or not 200<=ah<=540:return None
        preferred=preferred or (None,None)
        if len(preferred)!=2 or len(required)!=2:return None
        sx={'left':'low','right':'high'}.get(preferred[0])
        sy={'top':'low','bottom':'high'}.get(preferred[1])
        if any(type(n) not in (int,float) or not math.isfinite(n) or n<0 for n in required):return None
        x=_allocated_axis(l,w,cx,ow,aw,sx,required[0])
        y=_allocated_axis(t,h,cy,oh,ah,sy,required[1])
        if x is None or y is None:return None
        rail=max(0,min(340,math.floor(ah-y[3]-oh-8)))
        return OrbFrame(x[0],y[0],aw,ah,'left' if x[1]=='low' else 'right',
                        'top' if y[1]=='low' else 'bottom',x[2],y[2],x[3],y[3],rail)
    except (ValueError,TypeError):return None


def measured_orb_frame(work,target,box,frame,*,nearest=False):
    """Reconcile real local CSS center while retaining the entire carrier."""
    l,t,w,h=work;cx,cy=target;ol,ot,or_,ob=box
    halfw=(or_-ol)/2;halfh=(ob-ot)/2
    cx=max(l+ANCHOR_MARGIN+halfw,min(l+w-ANCHOR_MARGIN-halfw,cx))
    cy=max(t+ANCHOR_MARGIN+halfh,min(t+h-ANCHOR_MARGIN-halfh,cy))
    x=round(cx-(ol+or_)/2);y=round(cy-(ot+ob)/2)
    if not(l<=x<=l+w-frame.width and t<=y<=t+h-frame.height):
        if not nearest or frame.width>w or frame.height>h:return None
        x=max(l,min(l+w-frame.width,x));y=max(t,min(t+h-frame.height,y))
        cx=x+(ol+or_)/2;cy=y+(ot+ob)/2
    return OrbFrame(x,y,frame.width,frame.height,frame.horizontal,frame.vertical,cx,cy,
                    frame.margin_x,frame.margin_y,frame.rail)


def _layout_key(frame):
    return (frame.width,frame.height,frame.horizontal,frame.vertical,
            frame.margin_x,frame.margin_y,frame.rail)


def _inward_space(box,areas,frame):
    # Use the exact last validated native hit rectangles, not an assumed
    # toolbar size, a full transparent dock, or the monitor midpoint.
    l,t,r,b=box
    return (max([0]+[(a[2]-r if frame.horizontal=='left' else l-a[0]) for a in areas]),
            max([0]+[(a[3]-b if frame.vertical=='top' else t-a[1]) for a in areas]))


def motion_orb_frame(work,center,box,allocation,frame,areas=(),*,settled=False):
    """Translate the measured ball; only reflow when real space runs out."""
    ow,oh=box[2]-box[0],box[3]-box[1]
    if frame is None:return allocated_orb_frame(work,center,(ow,oh),allocation)
    measured=(measured_orb_frame(work,center,box,frame)
              if (frame.width,frame.height)==allocation else None)
    if not settled and measured is not None:
        # Native input shape translates with the window; do not ask the
        # browser to flip at any arbitrary display coordinate.
        if measured.rail<=max(0,math.floor(frame.height-frame.margin_y-oh-8)):
            return measured
    need_x,need_y=_inward_space(box,areas,frame)
    if settled:
        # Only after the gesture, reserve the future briefing track if the
        # other side genuinely offers space the current side lacks.
        need_x=max(need_x,allocation[0]-ow-2*ANCHOR_MARGIN)
        need_y=max(need_y,340)
    target=allocated_orb_frame(work,center,(ow,oh),allocation,
            preferred=(frame.horizontal,frame.vertical),required=(need_x,need_y))
    if settled and target is not None and measured is not None and (
            target.horizontal,target.vertical)==(frame.horizontal,frame.vertical):
        if measured.rail>=target.rail:return measured
    return target


def carrier_motion(work,center,box,allocation):
    """Translate the known local ball, then handle only the bounded residual."""
    l,t,w,h=work;cx,cy=center;aw,ah=allocation
    ol,ot,or_,ob=box;ow,oh=or_-ol,ob-ot
    if not (0<ow+2*ANCHOR_MARGIN<=aw<=w and 0<oh+2*ANCHOR_MARGIN<=ah<=h):
        return None
    cx=max(l+ANCHOR_MARGIN+ow/2,min(l+w-ANCHOR_MARGIN-ow/2,cx))
    cy=max(t+ANCHOR_MARGIN+oh/2,min(t+h-ANCHOR_MARGIN-oh/2,cy))
    x=max(l,min(l+w-aw,round(cx-(ol+or_)/2)))
    y=max(t,min(t+h-ah,round(cy-(ot+ob)/2)))
    return (x,y),(cx,cy)


def pinned_anchor_frame(origin,center,box,allocation,frame,areas,*,settled=False):
    """Arrange surroundings in the already observed carrier, never move it."""
    x,y=origin;cx,cy=center;aw,ah=allocation
    ow,oh=box[2]-box[0],box[3]-box[1]
    need_x,need_y=_inward_space(box,areas,frame)
    if settled:
        need_x=max(need_x,aw-ow-2*ANCHOR_MARGIN)
        need_y=max(need_y,340)
    target=allocated_orb_frame((0,0,aw,ah),(cx-x,cy-y),(ow,oh),allocation,
        preferred=(frame.horizontal,frame.vertical),required=(need_x,need_y))
    if target is None:return None
    return OrbFrame(x,y,aw,ah,target.horizontal,target.vertical,
        x+target.center_x,y+target.center_y,target.margin_x,target.margin_y,target.rail)


def _observed_frame(origin,box,frame):
    x,y=origin
    return OrbFrame(x,y,frame.width,frame.height,frame.horizontal,frame.vertical,
        x+(box[0]+box[2])/2,y+(box[1]+box[3])/2,frame.margin_x,frame.margin_y,frame.rail)


def _anchor_key(frame):
    return (*_layout_key(frame),round(frame.center_x-frame.x,3),round(frame.center_y-frame.y,3))


def _pin_matches(box,frame):
    ow,oh=box[2]-box[0],box[3]-box[1]
    x=max(8+ow/2,min(frame.width-8-ow/2,frame.center_x-frame.x))
    y=max(8+oh/2,min(frame.height-8-oh/2,frame.center_y-frame.y))
    return abs((box[0]+box[2])/2-x)<=1 and abs((box[1]+box[3])/2-y)<=1


class PlacementEpoch:
    """One native geometry transaction at a time; no queued old layouts."""
    def __init__(self):
        self.frame=None;self.number=0;self.waiting=False

    def request(self,frame):
        if self.waiting:return 'waiting'
        if self.frame is not None and _anchor_key(self.frame)==_anchor_key(frame):
            old=self.frame;self.frame=frame
            return 'same' if old==frame else 'move'
        self.frame=frame;self.number+=1;self.waiting=True
        return 'anchor'

    def revalidate(self):
        # A timed-out WM transaction may not accept old queued DOM rows.
        # Reissue the existing local pin under a fresh placement epoch,
        # never the unacknowledged requested global position.
        if self.frame is None:return False
        self.number+=1;self.waiting=True
        return True

    def acknowledge(self,number):
        if number!=self.number:return False
        self.waiting=False
        return True


def work_tuple(work):
    return work.x,work.y,work.width,work.height


def initial_monitor(disp,screen):
    # One native position observation on explicit application startup only,
    # to choose the display the user is working on. No polling or recording.
    try:
        ps,x,y=disp.get_default_seat().get_pointer().get_position()
        if ps==screen:
            chosen=disp.get_monitor_at_point(x,y)
            if chosen is not None:return chosen
    except (AttributeError,TypeError,ValueError,RuntimeError):pass
    return disp.get_primary_monitor() or disp.get_monitor(0)


def align_frame(work,center,orb,frame):
    """Correct measured responsive orb size without chasing viewport size."""
    l,t,w,h=work;cx,cy=center;ow,oh=orb
    cx=max(l+ANCHOR_MARGIN+ow/2,min(l+w-ANCHOR_MARGIN-ow/2,cx))
    cy=max(t+ANCHOR_MARGIN+oh/2,min(t+h-ANCHOR_MARGIN-oh/2,cy))
    x=round(cx-(ow/2+ANCHOR_MARGIN if frame.horizontal=='left' else frame.width-ow/2-ANCHOR_MARGIN))
    y=round(cy-(oh/2+ANCHOR_MARGIN if frame.vertical=='top' else frame.height-oh/2-ANCHOR_MARGIN))
    if x<l or y<t or x+frame.width>l+w or y+frame.height>t+h:return None
    return OrbFrame(x,y,frame.width,frame.height,frame.horizontal,frame.vertical,cx,cy)


def validated_linux_layout(message,placement):
    """The first hit region is the complete orb, for this exact placement."""
    try:
        if not isinstance(message,str) or len(message)>2350:return None
        obj=json.loads(message)
        if (not isinstance(obj,dict) or type(obj.get('placement')) is not int
                or obj.pop('placement')!=placement):return None
        orb=obj.pop('orb',None)
        data=validated_layout(json.dumps(obj))
        if data is None or not isinstance(orb,list) or len(orb)!=4 or not data[2]:return None
        if any(type(v) not in (int,float) or not math.isfinite(v) for v in orb):return None
        l,t,r,b=orb
        if tuple(orb)!=data[2][0][:4] or not(0<=l<r<=data[0] and 0<=t<b<=data[1]):return None
        return data,tuple(obj.get('focus',[])),tuple(orb)
    except (ValueError,TypeError,KeyError):return None


_BRIEFING_COUNTS=frozenset(("observations","hostA","projectedA","admittedA","paintedA",
    "holdHidden","holdPanel","holdHover","holdRail","birthBlocked",
    "lastCurrentA","lastVisibleA","lastQueued","lastRail","lastPanel"))

def validated_briefing_diagnostic(message):
    """Local aggregate renderer evidence only. Never accept content or authority."""
    if type(message) is not str or len(message)>1024:return None
    def unique(pairs):
        value=dict(pairs)
        if len(value)!=len(pairs):raise ValueError("duplicate field")
        return value
    try:row=json.loads(message,object_pairs_hook=unique)
    except (ValueError,TypeError):return None
    if (type(row) is not dict or set(row)!=_BRIEFING_COUNTS|{"schema"}
            or type(row["schema"]) is not int or row["schema"]!=1
            or any(type(row[k]) is not int or not 0<=row[k]<=1000000 for k in _BRIEFING_COUNTS)):
        return None
    return row

class _BriefingDiagnosticSampler:
    """One asynchronous own-renderer read, only on opt-in aggregate timing."""
    SCRIPT="JSON.stringify(window.XukongPet?.briefingDiagnostic?.()??null)"
    def __init__(self,GLib,core,view,current):
        self._glib,self._core,self._view,self._current=GLib,core,view,current
        self._closed=False;self._pending=False
        self._timer=GLib.timeout_add(2000,self.sample)
    def sample(self):
        if self._closed:return False
        if self._pending or not self._current():return True
        self._pending=True
        try:self._view.run_javascript(self.SCRIPT,None,self._received,None)
        except Exception:self._pending=False
        return True
    def _received(self,view,result,_):
        self._pending=False
        if self._closed or view is not self._view or not self._current():return
        try:row=validated_briefing_diagnostic(view.run_javascript_finish(result).get_js_value().to_string())
        except Exception:return
        if row is not None:self._core._native_briefing_diagnostic=row
    def close(self):
        self._closed=True
        if self._timer is not None:
            if self._glib.MainContext.default().find_source_by_id(self._timer):
                self._glib.source_remove(self._timer)
            self._timer=None

def start_briefing_diagnostic(GLib,core,view,current):
    if getattr(core,"_measure_native_first",False) is not True:return None
    return _BriefingDiagnosticSampler(GLib,core,view,current)


def compact_keyboard_origin(work,center,size):
    """Place only our own compact native editor clear of the measured ball."""
    l,t,w,h=work;cx,cy,oh=center;aw,ah=size
    if any(not math.isfinite(n) for n in (l,t,w,h,cx,cy,oh,aw,ah)) or min(w,h,aw,ah)<=0:
        return None
    if aw>w or ah>h:return None
    x=max(l,min(l+w-aw,round(cx-aw/2)))
    above=round(cy-oh/2-ah-8);below=round(cy+oh/2+8)
    y=above if above>=t else below
    return x,max(t,min(t+h-ah,y))


def native_first_pointer_event(Gtk,Gdk,gesture,view,*,pressed):
    """Current own-window GTK pointer witness, not proof of human identity."""
    try:
        event=gesture.get_last_event(gesture.get_current_sequence())
        current=Gtk.get_current_event()
        expected_type=Gdk.EventType.BUTTON_PRESS if pressed else Gdk.EventType.BUTTON_RELEASE
        target=Gtk.get_event_widget(current) if current is not None else None
        if (event is None or current is None or event.get_event_type()!=expected_type
                or current.get_event_type()!=expected_type or event.send_event!=0 or current.send_event!=0
                or event.get_button()!=current.get_button() or event.get_button()!=(True,1)
                or not 0<event.get_time()<2**32 or event.get_time()!=current.get_time()
                or event.get_window() is None or current.get_window() is not event.get_window()
                or event.get_source_device() is None or current.get_source_device() is not event.get_source_device()
                or not(target is view or target is not None and target.is_ancestor(view))):return None
        return event
    except Exception:return None


def native_first_release_matches(press,event,*,placement,slot,position,x,y):
    # Same exact source device/window/geometry after the captured, one-use
    # native press. No delayed action after layout/drag/focus retirement.
    try:
        kind,device,gwindow,then,place,original,pos=press
        return (kind in ("text","stop") and event is not None
                and event.get_source_device() is device and event.get_window() is gwindow
                and (event.get_time()-then)%(2**32)<=2000 and placement==place
                and original==slot and tuple(position)==tuple(pos) and hits(x,y,(original,)))
    except (AttributeError,TypeError,ValueError,RuntimeError):return False


def validated_native_first_layout(message,placement,*,native_mic):
    # Same original bounded hit layout. The renderer only proposes the
    # existing keyboard / Stop geometry; not a task or interaction grant.
    try:
        if not isinstance(message,str) or len(message)>2480:return None
        obj=json.loads(message)
        if type(obj) is not dict or "nativeKeyboard" not in obj or "nativeStop" not in obj:return None
        keyboard=obj.pop("nativeKeyboard");stop=obj.pop("nativeStop")
        if native_mic:
            pair=validated_native_mic_layout(json.dumps(obj),placement)
            if pair is None:return None
            parsed,mic=pair
        else:
            parsed=validated_linux_layout(json.dumps(obj),placement);mic=None
            if parsed is None:return None
        areas=parsed[0][2];focus=parsed[1]
        def slot(index,kind):
            if index==-1:return ()
            if type(index) is not int or not 0<index<len(areas):return None
            a=areas[index];l,t,r,b,_=a;w,h=r-l,b-t
            if kind=="keyboard":
                if index not in focus or not ((26<=w<=30 and 24<=h<=28) or (47<=w<=51 and 46<=h<=50)):return None
            elif index in focus or not (22<=w<=140 and 20<=h<=52):return None
            for i,q in enumerate(areas):
                if i!=index and min(r,q[2])>max(l,q[0]) and min(b,q[3])>max(t,q[1]):return None
            return a
        k=slot(keyboard,"keyboard");z=slot(stop,"stop")
        # Invalid proposed button slots are not authority; retain the safe
        # original right-click menu, without inventing hit geometry.
        return parsed,mic,k or (),z or ()
    except (ValueError,TypeError):return None


def validated_native_mic_layout(message,placement):
    from .native_mic_control import mic_slot
    try:
        if not isinstance(message,str) or len(message)>2400:return None
        obj=json.loads(message)
        if type(obj) is not dict or "nativeMic" not in obj:return None
        index=obj.pop("nativeMic")
        parsed=validated_linux_layout(json.dumps(obj),placement)
        if parsed is None:return None
        slot=mic_slot(parsed[0][2],index,parsed[1])
        if slot is None:return parsed,()
        return parsed,slot
    except (ValueError,TypeError):return None


# UserStyleSheet is the native host's own scoped geometry only. It does not
# set any surface fill or broaden XShape. Existing pet artwork, controls,
# text and the single brief trajectory remain in the original document.
ANCHOR_STYLE=r"""
body[data-kw-linux-anchor] #dock{max-width:calc(100% - var(--kw-anchor-x,8px) - 8px)!important;max-height:calc(100% - var(--kw-anchor-y,8px) - 8px)!important}
body[data-kw-linux-anchor][data-kw-x=left] #dock{left:var(--kw-anchor-x,8px)!important;right:auto!important;align-items:flex-start!important}
body[data-kw-linux-anchor][data-kw-x=right] #dock{right:var(--kw-anchor-x,8px)!important;left:auto!important;align-items:flex-end!important}
body[data-kw-linux-anchor][data-kw-y=top] #dock{top:var(--kw-anchor-y,8px)!important;bottom:auto!important;flex-direction:column-reverse!important}
body[data-kw-linux-anchor][data-kw-y=bottom] #dock{bottom:var(--kw-anchor-y,8px)!important;top:auto!important;flex-direction:column!important}
body[data-kw-linux-anchor][data-kw-x=left] .dockline{flex-direction:row-reverse!important}
body[data-kw-linux-anchor][data-kw-x=right] .dockline{flex-direction:row!important}
body[data-kw-linux-anchor][data-kw-x=left] #task-briefs .pet-brief{left:0!important;right:auto!important}
body[data-kw-linux-anchor][data-kw-y=top] #task-briefs .pet-brief{top:0!important;bottom:auto!important;transform:translateY(calc(0px - var(--brief-y,0px)))!important}
/* Only the native-pinned ordinary/official rail leaves dock flex flow.
   Its origin and available height follow the actual painted summon box,
   rather than the old WebP-sized carrier assumption. */
body[data-kw-linux-anchor]:is([data-plain-real-text=true],[data-renderer=horizon]) #task-briefs[data-kw-pinned-rail=true]{
 position:fixed!important;left:var(--kw-brief-left)!important;top:var(--kw-brief-top)!important;
 right:auto!important;bottom:auto!important;width:var(--kw-brief-width)!important;max-width:none!important;
 height:var(--kw-brief-height)!important;max-height:none!important;min-height:0!important;
}
body[data-kw-linux-anchor]:is([data-plain-real-text=true],[data-renderer=horizon]) #task-briefs[data-kw-pinned-rail=true][data-kw-pinned-empty=true]{display:none!important}
body[data-kw-linux-anchor]:is([data-plain-real-text=true],[data-renderer=horizon]) #task-briefs[data-kw-pinned-rail=true] .pet-brief{
 min-height:min(40px,var(--kw-brief-cap,106px))!important;max-height:var(--kw-brief-cap,106px)!important;
}
/* The exact quickbar (including the trusted native mic slot) must
   follow the measured ball as well. The old flex position is not the
   painted ball position after a native drag or size change. */
body[data-kw-linux-anchor][data-renderer=horizon] #pet-shortcuts[data-kw-pinned-shortcuts=true]{
 position:fixed!important;left:var(--kw-shortcut-left,8px)!important;top:var(--kw-shortcut-top,8px)!important;
 right:auto!important;bottom:auto!important;width:max-content!important;max-width:none!important;
 align-self:auto!important;z-index:3;pointer-events:none;
}
/* Both the reader and rail use the measured, pinned ball, not the
   untransformed flex location. The reader occupies its own available side. */
body[data-kw-linux-anchor][data-renderer=horizon] #panel[data-kw-pinned-reader=true]{
 position:fixed!important;left:var(--kw-reader-left)!important;right:auto!important;
 top:var(--kw-reader-top,auto)!important;bottom:var(--kw-reader-bottom,auto)!important;
 width:var(--kw-reader-width)!important;max-width:none!important;
 max-height:var(--kw-reader-height)!important;
}
body[data-kw-linux-anchor][data-renderer=horizon] #task-briefs[data-kw-pinned-rail=true][data-kw-pinned-side=top] .pet-brief{
 top:0!important;bottom:auto!important;transform:translateY(calc(0px - var(--brief-y,0px)))!important;
}
body[data-kw-linux-anchor][data-renderer=horizon] #task-briefs[data-kw-pinned-rail=true][data-kw-pinned-side=bottom] .pet-brief{
 bottom:0!important;top:auto!important;transform:translateY(var(--brief-y,0px))!important;
}
@media(max-height:350px){
 body[data-kw-linux-anchor][data-kw-y=top] #dock:has(#reminder:not([hidden])) #panel{grid-row:2!important}
 body[data-kw-linux-anchor][data-kw-y=top] #dock:has(#reminder:not([hidden])) :is(#reminder,.dockline){grid-row:1!important}
 body[data-kw-linux-anchor][data-kw-x=left] #dock:has(#reminder:not([hidden])){grid-template-columns:auto minmax(0,1fr)!important}
 body[data-kw-linux-anchor][data-kw-x=left] #dock:has(#reminder:not([hidden])) .dockline{grid-column:1!important}
 body[data-kw-linux-anchor][data-kw-x=left] #dock:has(#reminder:not([hidden])) #reminder{grid-column:2!important}
}
"""
_LAYOUT_ROW='const row = JSON.stringify({w,h,scale:visualViewport?.scale ?? 1,areas,focus});'
assert LAYOUT_BODY.count(_LAYOUT_ROW)==1
_LINUX_LAYOUT_START='    scheduled = false;'
assert LAYOUT_BODY.count(_LINUX_LAYOUT_START)==1
_LINUX_LAYOUT=LAYOUT_BODY.replace(_LINUX_LAYOUT_START,_LINUX_LAYOUT_START+'\n    syncOrbPin();').replace(_LAYOUT_ROW,r"""const q=document.getElementById('summon')?.getBoundingClientRect();
    const row=JSON.stringify({w,h,scale:visualViewport?.scale ?? 1,areas,focus,placement,
      orb:q?[q.left,q.top,q.right,q.bottom]:null});""")

# A left click is still the original summon control. Only a deliberate drag
# moves our own window. Native GDK pointer coordinates are sampled only on
# that explicit drag to keep monitor geometry and HiDPI units consistent.
SCRIPT = "(() => { 'use strict';\n let placement=0;\n" + r"""
  // Keep the existing summon in the dock's normal flow, but give its
  // actual painted/hit box an independent native-local center. A dock
  // flip or another control changing size no longer moves the ball.
  let pin=null, shiftX=0, shiftY=0;
  function pinnedBriefTrack(){
    const rail=document.getElementById('task-briefs');
    if(!rail)return null;
    const enabled=document.body.dataset.renderer==='horizon';
    if(!enabled){
      if(rail.dataset.kwPinnedRail==='true'){
        delete rail.dataset.kwPinnedRail;delete rail.dataset.kwPinnedHeight;delete rail.dataset.kwPinnedEmpty;
        window.dispatchEvent(new Event('xukong-native-brief-reflow'));
      }
      return null;
    }
    // Remove the rail from dock flex before measuring/pinning the ball.
    if(rail.dataset.kwPinnedRail!=='true'){
      rail.dataset.kwPinnedRail='true';rail.dataset.kwPinnedEmpty='true';
    }
    return rail;
  }
  function setGeometry(node,props){
    for(const [k,v] of Object.entries(props))
      if(node.style.getPropertyValue(k)!==v)node.style.setProperty(k,v);
  }
  function pinnedReader(){
    const panel=document.getElementById('panel');
    if(!panel)return null;
    const active=document.body.dataset.renderer==='horizon'&&!panel.hidden&&panel.dataset.petView==='receipt';
    if(active){if(panel.dataset.kwPinnedReader!=='true')panel.dataset.kwPinnedReader='true';return panel;}
    if(panel.dataset.kwPinnedReader==='true')delete panel.dataset.kwPinnedReader;
    return null;
  }
  function pinnedShortcuts(){
    const bar=document.getElementById('pet-shortcuts');
    if(!bar)return null;
    if(document.body.dataset.renderer!=='horizon'){
      delete bar.dataset.kwPinnedShortcuts;return null;
    }
    if(bar.dataset.kwPinnedShortcuts!=='true')bar.dataset.kwPinnedShortcuts='true';
    return bar;
  }
  function alignPinnedShortcuts(bar,b,panel){
    if(!bar)return null;
    const q=bar.getBoundingClientRect(),w=q.width,h=q.height,gap=6,margin=8;
    if(!(w>0&&h>0&&w+2*margin<=innerWidth&&h+2*margin<=innerHeight))return null;
    const cx=(b.left+b.right)/2,cy=(b.top+b.bottom)/2;
    const clamp=(v,max)=>Math.max(margin,Math.min(max-margin,v));
    const y=clamp(cy-h/2,innerHeight-h),x=clamp(cx-w/2,innerWidth-w);
    const left=['left',Math.floor(b.left-gap-w),Math.round(y)],right=['right',Math.ceil(b.right+gap),Math.round(y)],
      above=['above',Math.round(x),Math.floor(b.top-gap-h)],below=['below',Math.round(x),Math.ceil(b.bottom+gap)];
    // Stay beside the orb whenever possible. A wide toolbar in a short
    // carrier may need the other side or a vertical fallback. No target
    // is invented if the real area cannot fit.
    const sideways=document.body.dataset.kwX==='left'?[right,left]:[left,right];
    const vertical=document.body.dataset.kwY==='top'?[above,below]:[below,above];
    const blockers=['panel','reminder'].map(id=>document.getElementById(id))
      .filter(node=>node&&node!==panel&&!node.hidden).map(node=>node.getBoundingClientRect());
    for(const [side,l,t] of [...sideways,...vertical]){
      if(l<margin||t<margin||l+w>innerWidth-margin||t+h>innerHeight-margin||
         blockers.some(r=>l<r.right&&l+w>r.left&&t<r.bottom&&t+h>r.top))continue;
      setGeometry(bar,{'--kw-shortcut-left':l+'px','--kw-shortcut-top':t+'px'});
      return {side,box:bar.getBoundingClientRect()};
    }
    return null;
  }
  function alignPinnedSurfaces(rail,panel,b,shortcuts){
    if(!rail&&!panel)return;
    const horizontal=document.body.dataset.kwX,vertical=document.body.dataset.kwY;
    const gap=8,low=Math.floor((shortcuts?.side==='above'?shortcuts.box.top:b.top)-gap),
      high=Math.ceil((shortcuts?.side==='below'?shortcuts.box.bottom:b.bottom)+gap);
    const above=Math.max(0,low-8),below=Math.max(0,innerHeight-8-high);
    // A native drag can preserve its carrier/ball pin while reducing room
    // on the original side. Reflow only the surroundings; prefer the native
    // direction unless it is too cramped, with an explicit dead band.
    const desired=vertical==='top',need=panel?160:120;
    const current=desired?below:above,other=desired?above:below;
    const down=current<need&&other>current+32?!desired:desired;
    const side=down?'top':'bottom';
    const leftFor=width=>Math.max(8,Math.min(innerWidth-8-width,horizontal==='left'?b.left:b.right-width));
    let anchor=down?high:low;
    if(panel){
      const width=Math.max(0,Math.min(332,innerWidth-16));
      const room=down?below:above;
      setGeometry(panel,{'--kw-reader-left':leftFor(width)+'px',
        '--kw-reader-width':width+'px','--kw-reader-height':room+'px',
        '--kw-reader-top':down?anchor+'px':'auto',
        '--kw-reader-bottom':down?'auto':innerHeight-anchor+'px'});
      const actual=panel.getBoundingClientRect();
      // Do not cover another task brief. If the reading surface needs all
      // available space its existing brief queue is temporarily held, not dismissed.
      anchor=down?Math.ceil(actual.bottom+gap):Math.floor(actual.top-gap);
    }
    if(!rail)return;
    const width=Math.max(0,Math.min(286,innerWidth-16)),left=leftFor(width);
    const height=Math.max(0,Math.floor(Math.min(innerHeight<=350?228:340,
      down?innerHeight-8-anchor:anchor-8)));
    const top=down?Math.min(innerHeight-8,anchor):Math.max(8,anchor-height);
    setGeometry(rail,{'--kw-brief-left':left+'px','--kw-brief-top':top+'px',
      '--kw-brief-width':width+'px','--kw-brief-height':height+'px'});
    const empty=String(height<36||width<100);
    if(rail.dataset.kwPinnedHeight!==String(height)||rail.dataset.kwPinnedEmpty!==empty||rail.dataset.kwPinnedSide!==side){
      rail.dataset.kwPinnedHeight=String(height);rail.dataset.kwPinnedEmpty=empty;rail.dataset.kwPinnedSide=side;
      window.dispatchEvent(new Event('xukong-native-brief-reflow'));
    }
  }
  function syncOrbPin(){
    const ball=document.getElementById('summon');
    if(!pin||!ball)return;
    const rail=pinnedBriefTrack(),panel=pinnedReader(),bar=pinnedShortcuts();
    const b=ball.getBoundingClientRect(),w=b.right-b.left,h=b.bottom-b.top;
    if(!(w>0&&h>0&&w+16<=innerWidth&&h+16<=innerHeight))return;
    const x=Math.max(8+w/2,Math.min(innerWidth-8-w/2,pin[0]));
    const y=Math.max(8+h/2,Math.min(innerHeight-8-h/2,pin[1]));
    // Previous shift is the sole transform on this own Linux summon.
    // Setting the new shift before measuring areas/painting keeps the
    // same button, pointer capture and child canvas; no second orb.
    const nextX=shiftX+x-(b.left+b.right)/2,nextY=shiftY+y-(b.top+b.bottom)/2;
    if(Math.abs(nextX-shiftX)>=.001||Math.abs(nextY-shiftY)>=.001){
      shiftX=nextX;shiftY=nextY;
      ball.style.setProperty('transition','none','important');
      ball.style.setProperty('transform','translate('+shiftX+'px,'+shiftY+'px)','important');
    }
    const actual=ball.getBoundingClientRect();
    const shortcuts=alignPinnedShortcuts(bar,actual,panel);
    alignPinnedSurfaces(rail,panel,actual,shortcuts);
  }
""" + _LINUX_LAYOUT + r"""
  const orb=document.getElementById('summon');
  if(!orb)return;
  window.__kwNativeReport=()=>{old='';layout();};
  window.__kwNativeAnchor=(n,x,y,mx,my,rail,px,py)=>{
    if(!Number.isSafeInteger(n)||n<=placement||!['left','right'].includes(x)||!['top','bottom'].includes(y)||
      !Number.isFinite(mx)||!Number.isFinite(my)||mx<0||my<0||mx>388||my>540||
      !Number.isSafeInteger(rail)||rail<0||rail>340||
      !Number.isFinite(px)||!Number.isFinite(py)||px<0||py<0||px>innerWidth||py>innerHeight)return;
    placement=n;pin=[px,py];
    document.body.dataset.kwLinuxAnchor='true';
    document.body.dataset.kwX=x;document.body.dataset.kwY=y;
    document.body.style.setProperty('--kw-anchor-x',mx+'px');
    document.body.style.setProperty('--kw-anchor-y',my+'px');
    document.body.dataset.kwRail=String(rail);
    // Direct native-owned element geometry also survives a stylesheet
    // load delay. No content or interactive target is invented.
    const dock=document.getElementById('dock');
    if(dock){
      dock.style.setProperty('left',x==='left'?mx+'px':'auto','important');
      dock.style.setProperty('right',x==='right'?mx+'px':'auto','important');
      dock.style.setProperty('top',y==='top'?my+'px':'auto','important');
      dock.style.setProperty('bottom',y==='bottom'?my+'px':'auto','important');
    }
    window.dispatchEvent(new Event('xukong-native-anchor-reflow'));
    old='';layout();sched();
  };
  let p=null, suppress=false, dragSerial=0;
  const post=(op,e,serial)=>webkit.messageHandlers.xukongPetMove.postMessage(
    JSON.stringify([op,serial,e.screenX,e.screenY,e.clientX,e.clientY]));
  orb.addEventListener('pointerdown',e=>{
    if(!e.isTrusted||!e.isPrimary||e.button!==0)return;
    p={id:e.pointerId,x:e.screenX,y:e.screenY,drag:false,serial:++dragSerial};
    suppress=false;orb.setPointerCapture(e.pointerId);post('begin',e,p.serial);
  });
  orb.addEventListener('pointermove',e=>{
    if(!p||!e.isTrusted||e.pointerId!==p.id||!(e.buttons&1))return;
    if(!p.drag&&Math.hypot(e.screenX-p.x,e.screenY-p.y)<7)return;
    p.drag=true;orb.dataset.drag='dragging';post('move',e,p.serial);
  });
  const end=e=>{
    if(!p||e.pointerId!==p.id||!e.isTrusted)return;
    suppress=p.drag;const serial=p.serial;p=null;delete orb.dataset.drag;post('end',e,serial);
  };
  orb.addEventListener('pointerup',end);orb.addEventListener('lostpointercapture',end);
  orb.addEventListener('pointercancel',end);
  orb.addEventListener('click',e=>{if(suppress&&e.detail>0){suppress=false;e.preventDefault();e.stopImmediatePropagation();}},true);
  // An opacity-zero mapped view may throttle a requestAnimationFrame.
  // The native startup may request this same exact DOM read again.
  window.__kwNativeReport();
})();"""

_MIC_ENTRY="return [{area:[l,t,r,end,radius],focus:['panel','pet-keyboard'].includes(node.id)}];"
_MIC_ROW="orb:q?[q.left,q.top,q.right,q.bottom]:null});"
assert SCRIPT.count(_MIC_ENTRY)==1 and SCRIPT.count(_MIC_ROW)==1
NATIVE_MIC_SCRIPT=SCRIPT.replace(_MIC_ENTRY,
    "return [{area:[l,t,r,end,radius],focus:['panel','pet-keyboard'].includes(node.id),mic:node.id==='voice'}];").replace(
    _MIC_ROW,"orb:q?[q.left,q.top,q.right,q.bottom]:null,nativeMic:entries.findIndex(e=>e.mic)});")
# The renderer reserves exactly the same DOM geometry; it draws no second
# mic and cannot receive pointer activation at that slot.
NATIVE_MIC_PLACEHOLDER="#voice{opacity:0!important;pointer-events:none!important}"


def _native_first_script(script):
    entry=_MIC_ENTRY if _MIC_ENTRY in script else "return [{area:[l,t,r,end,radius],focus:['panel','pet-keyboard'].includes(node.id),mic:node.id==='voice'}];"
    assert script.count(entry)==1
    script=script.replace(entry,entry.replace("}];",",keyboard:node.id==='pet-keyboard',firstStop:node.id==='stop'}];"))
    row=_MIC_ROW if _MIC_ROW in script else "orb:q?[q.left,q.top,q.right,q.bottom]:null,nativeMic:entries.findIndex(e=>e.mic)});"
    assert script.count(row)==1
    return script.replace(row,row.replace("});",",nativeKeyboard:entries.findIndex(e=>e.keyboard),nativeStop:entries.findIndex(e=>e.firstStop)});"))

NATIVE_FIRST_PLACEHOLDER="#pet-keyboard,#stop{pointer-events:none!important}"

def scoped_script(origin,*,native_mic=False,native_first=False):
    # WebKitGTK's extension-style URL patterns do not reliably match an
    # explicit ephemeral port. Use the real top document's origin (port
    # included) before attaching even an observer or a pointer listener.
    if not local_origin(origin):
        raise ValueError('not the current loopback Host')
    script=NATIVE_MIC_SCRIPT if native_mic else SCRIPT
    if native_first:script=_native_first_script(script)
    return ("if(window===window.top && location.origin===" + json.dumps(origin) +
            " && location.pathname==='/' && !location.search) {\n" + script + "\n}")


def prepare_startup():
    if sys.platform != 'linux' or current_thread() is not main_thread():
        raise RuntimeError('Linux 原生浮球须在 Linux 主线程启动。')
    if not os.environ.get('DISPLAY'):
        raise RuntimeError('未找到 X11 / XWayland 显示。不会改系统设置，也不会改用浏览器。')
    try:
        import gi
        # Older distro GI imports Gtk with legacy auto-init; choose the backend
        # before importing Gdk, without changing the login session or its settings.
        os.environ['GDK_BACKEND']='x11'
        for name, version in [('Gdk','3.0'),('GdkX11','3.0'),('Gtk','3.0'),('WebKit2','4.1')]:
            gi.require_version(name,version)
        from gi.repository import Gdk
        Gdk.set_allowed_backends('x11') # this process only; no session preference change
        from gi.repository import GdkX11, GLib, Gtk, WebKit2 as Web
        initialized = Gtk.init_check(None)
        if not (initialized[0] if isinstance(initialized,tuple) else initialized):
            raise RuntimeError('无法打开 X11 / XWayland。请在已登录的图形桌面中启动。')
        disp = Gdk.Display.get_default()
        screen = Gdk.Screen.get_default()
        if (not isinstance(disp,GdkX11.X11Display) or not disp.supports_input_shapes()
                or not screen.get_rgba_visual() or not screen.is_composited()
                or not screen.supports_net_wm_hint(Gdk.Atom.intern('_NET_WM_STATE_ABOVE',False))):
            raise RuntimeError('此桌面未提供可核对的 X11 透明、置顶和鼠标穿透，不会用普通窗口代替。')
        # Validate the region extension before Host opens any profile.
        InputShape(disp.get_name()).close()
    except (ValueError, ImportError, OSError, AttributeError) as exc:
        raise RuntimeError('Linux 原生浮球需要系统 Python 的 GTK 3、WebKitGTK 4.1、GdkX11 与 XShape。') from exc
    return lambda server: _run(server,Gdk,GLib,Gtk,Web,disp,screen)


def bind_voice_lifecycle(core, window, view, load_started):
    """Native-only revoke hooks; never a browser permission or audio opener.

    Return a GTK-native mute action when the original voice owner is present.
    A window unmap, document load/failure or renderer exit invalidates that
    owner's capture/draft. An ordinary collapse or focus change is not an
    unmap and does not silently reopen or extend listening.
    """
    continuous=getattr(core,"_continuous_voice",None)
    if (getattr(core,"voice",None) is None and continuous is None
            and getattr(core,"_interaction_consent",None) is None):return None
    first_load=True

    def mute(*_):
        invalidate=getattr(core,"invalidate_native_text_gesture",None)
        if callable(invalidate):invalidate()
        core.mute_voice()  # request only; the original controller reports release

    def lost(*_):
        mute()
        return False  # allow the original GTK/WebKit failure cleanup

    def loading(_view, event):
        nonlocal first_load
        if event == load_started:
            # A trusted isolated continuous fixture has not opened anything
            # on its first document load. All later loads revoke it, and a
            # first load with a requested capture revokes as usual.
            if first_load and continuous is not None and not continuous.view()['requested']:
                first_load=False;return
            first_load=False
            mute()

    window.connect('unmap-event', lost)
    view.connect('load-changed', loading)
    view.connect('load-failed', lost)
    view.connect('web-process-terminated', lost)
    return mute


def _run(server,Gdk,GLib,Gtk,Web,disp,screen):
    if not local_origin(server.origin) or not KEY.fullmatch(server.token):
        raise RuntimeError('本机桌宠会话无效。')
    risk_qa=getattr(server,"_native_risk_card_qa",None)
    if risk_qa is not None:
        from desktop.qa.native_risk_card_support import RiskCardQA
        if type(risk_qa) is not RiskCardQA or not risk_qa.matches(server):
            raise RuntimeError("只读风险卡演练配置不可用。")
    window=Gtk.Window(type=Gtk.WindowType.TOPLEVEL)
    window.set_title('虚空叩问');window.set_name('kouwen-pet-float')
    window.set_decorated(False);window.set_resizable(False);window.set_app_paintable(True)
    window.set_visual(screen.get_rgba_visual());window.set_keep_above(True)
    window.set_type_hint(Gdk.WindowTypeHint.UTILITY);window.set_skip_taskbar_hint(True)
    window.set_skip_pager_hint(True);window.set_focus_on_map(False)
    css=Gtk.CssProvider()
    from desktop.native.vis_theme import gtk_priority,native_editor_css,native_menu_css,native_mic_css,set_native_theme,skin_dialog,round_native_surface,skin_menu_shell
    css.load_from_data(b'#kouwen-pet-float, #kouwen-pet-float.background, #kouwen-pet-float decoration {background-color:transparent; background-image:none; box-shadow:none; border:none;}')
    Gtk.StyleContext.add_provider_for_screen(screen,css,gtk_priority(Gtk))
    monitor=initial_monitor(disp,screen)
    work=monitor.get_workarea()
    width,height=min(388,work.width-16),min(540,work.height-16)
    if width<210 or height<200:raise RuntimeError('桌面工作区太小，无法显示原浮球和面板。')
    window.set_default_size(width,height)
    # The first actual orb rectangle establishes the centered placement.
    # No lower-corner flash or rectangular hit region while it is pending.
    window.set_opacity(0)
    window.move(work.x+(work.width-width)//2,work.y+(work.height-height)//2)
    mgr=Web.UserContentManager();context=Web.WebContext.new_ephemeral()
    view=Web.WebView(web_context=context,user_content_manager=mgr)
    clear=Gdk.RGBA();clear.parse('rgba(0,0,0,0)');view.set_background_color(clear)
    settings=view.get_settings()
    settings.set_enable_developer_extras(False);settings.set_javascript_can_open_windows_automatically(False)
    for prop in ('enable-media-stream','enable-webrtc','enable-media','enable-page-cache','allow-file-access-from-file-urls'):
        if settings.find_property(prop):settings.set_property(prop,False)
    # Keep the application's existing self-only CSP. Refuse navigation/new
    # pages, browser-initiated downloads, local file choosers and permissions.
    def policy(v,decision,kind):
        if kind==Web.PolicyDecisionType.NEW_WINDOW_ACTION:
            decision.ignore();return True
        if kind==Web.PolicyDecisionType.NAVIGATION_ACTION:
            if not local_page(decision.get_navigation_action().get_request().get_uri(),server.origin):
                decision.ignore();return True
        return False
    view.connect('decide-policy',policy)
    view.connect('permission-request',lambda v,request:(request.deny(),True)[1])
    view.connect('run-file-chooser',lambda v,r:(r.cancel(),True)[1])
    context.connect('download-started',lambda ctx,d:d.cancel())
    core=getattr(server,"core",None)
    from pathlib import Path
    from desktop.assistant import quick_appearance as quick
    appearance_path=getattr(server,"_quick_appearance_path",None)
    if appearance_path is None:
        assistant_path=getattr(getattr(core,"assistant",None),"path",None)
        if isinstance(assistant_path,Path):appearance_path=assistant_path.parent/"quick-appearance.json"
    quick_preferences=quick.read(appearance_path) or dict(quick.DEFAULT)
    material=Gtk.CssProvider()
    def refresh_material():
        orb,panel=quick_preferences["orb"],quick_preferences["panel"]
        set_native_theme(orb,panel)
        material.load_from_data(native_editor_css(orb,panel)+native_menu_css(orb,panel)+native_mic_css(orb,panel))
    refresh_material()
    Gtk.StyleContext.add_provider_for_screen(screen,material,gtk_priority(Gtk))
    window.connect("destroy",lambda *_:Gtk.StyleContext.remove_provider_for_screen(screen,material))
    window.connect("destroy",lambda *_:Gtk.StyleContext.remove_provider_for_screen(screen,css))
    def vis_menu():
        return skin_menu_shell(Gtk,Gtk.Menu())
    mute_voice=bind_voice_lifecycle(core,window,view,Web.LoadEvent.STARTED)
    selected=getattr(core,"native_interaction_actions",None)
    interaction_actions=selected(native_async=True) if callable(selected) else None
    native_user=getattr(core,"native_first_user_actions",None)
    first_actions=native_user() if callable(native_user) else None
    conversation_reader=None
    if first_actions is not None:
        from gi.repository import Pango
        from .conversation_window import NativeConversationWindow
        conversation_reader=NativeConversationWindow(Gtk,GLib,Pango,view,
            lambda:revealed and not failure and window.get_mapped() and not getattr(core,"_closing",False)
                and local_page(view.get_uri(),server.origin),lambda:quick_preferences)
        # One real top-level window, never part of the floating XShape.
        # Local origin change, original renderer loss/unmap or application
        # shutdown invalidates its private current-session view.
        window.connect("destroy",lambda *_:conversation_reader.close())
        window.connect("unmap",lambda *_:conversation_reader.close())
        view.connect("load-changed",lambda _v,event:conversation_reader.close() if event==Web.LoadEvent.STARTED else None)
        view.connect("load-failed",lambda *_:(conversation_reader.close(),False)[1])
        def open_conversation_from_page(_manager,result):
            try:
                if result.get_js_value().to_string()=="open":conversation_reader.open()
            except (ValueError,TypeError,RuntimeError):pass
        mgr.connect("script-message-received::xukongConversationOpen",open_conversation_from_page)
        mgr.register_script_message_handler("xukongConversationOpen")
    mic_state=getattr(core,"native_interaction_mic_view",None)
    native_mic=None;mic_overlay=None;mic_area=None;mic_hotkey=None
    if interaction_actions is not None and callable(mic_state) and mic_state() is not None:
        from .native_mic_control import NativeMicButton
        mic_overlay=Gtk.Overlay()
        mic_overlay.add(view)
        native_mic=NativeMicButton(Gtk,Gdk,window,view,mic_overlay,interaction_actions,mic_state,
                                   lambda:local_page(view.get_uri(),server.origin),hits,
                                   allow_enable=lambda:revealed and layout_ready and pin_verified
                                       and not position.waiting and pending_move is None and drag is None)
    if risk_qa is not None:risk_qa.bind(server,window,view,GLib)
    shape=InputShape(disp.get_name());xid=None;drag=None;layout_ready=False;regions=();focus_regions=();failure=[]
    position=PlacementEpoch();orb_box=None;desired_center=None;desired_work=work_tuple(work);revealed=False
    last_areas=();last_drag=0;settle=False;pin_verified=False
    retained_orb=False;verified_scale=None
    layout_probe=0;layout_probe_epoch=-1;layout_probe_attempts=0
    pending_move=None;motion_poll=0;motion_deadline=0.;advancing=False
    mic_recovery_pending=False;motion_recovering=False
    first_key_area=first_stop_area=();first_pending=None
    layout_frames=0;startup_stage='await_layout';last_probe=0.0;probes=0
    def shortcut_mic_state():
        # A passive native chord survives focus changes, but not an
        # unmapped/reloading/retired local shell. Enable still uses the
        # same current pin/placement and trusted Host consent controls.
        if (native_mic is None or not revealed or failure or not window.get_mapped()
                or getattr(core,"_closing",False) or view.is_loading()):return None
        return native_mic.shortcut_state()
    def shortcut_mic_toggle(expected):
        s=shortcut_mic_state()
        return s is not None and s.key==expected.key and native_mic.shortcut_toggle(expected)
    def start_native_mic_hotkey():
        nonlocal mic_hotkey
        if mic_hotkey is not None or native_mic is None or getattr(core,"_native_audio_enabled",False) is not True:return
        from .x11_mic_hotkey import NativeMicHotkey
        mic_hotkey=NativeMicHotkey(GLib,disp.get_name(),shortcut_mic_state,shortcut_mic_toggle,native_mic.set_shortcut_hint)
        mic_hotkey.start()
    def close_native_mic_hotkey(*_):
        if mic_hotkey is not None:mic_hotkey.close()
    def invalidate_native_mic_hotkey(*_):
        if mic_hotkey is not None:mic_hotkey.invalidate()
    window.connect("destroy",close_native_mic_hotkey)
    window.connect("unmap",invalidate_native_mic_hotkey)
    view.connect("load-changed",lambda _v,event:invalidate_native_mic_hotkey() if event==Web.LoadEvent.STARTED else None)
    def user_exit(*_):
        # Intent is separate from eventual shutdown/owner-release status.
        # Report only the owned UI's explicit exit action, before teardown.
        callback=getattr(server,"_native_user_exit",None)
        if callable(callback):callback()
        window.destroy()
        return True
    def fail(reason):
        if not failure:failure.append(reason)
        window.destroy()
        return False
    def retire_action_slots(*,translated_mic=False):
        nonlocal first_pending,first_key_area,first_stop_area,mic_area,mic_recovery_pending
        first_pending=None;first_key_area=first_stop_area=()
        if native_mic is not None:
            if translated_mic:native_mic.gesture.invalidate()
            else:
                # Retirement of a real, previously accepted slot can
                # require a fresh report after the carrier is re-observed.
                # Absence alone is NOT a recovery request.
                if revealed and mic_area and native_mic.slot is not None:mic_recovery_pending=True
                mic_area=None;native_mic.hide_slot()
    def set_shape(areas=(),scale=1):
        if failure:return False
        shape.set(xid,areas,scale)
        return True
    def current_scale():
        return view.get_scale_factor()
    def actual_origin():
        # Query the undecorated own native surface, not a requested GTK move.
        # GDK root coordinates and pointer/workarea use the same logical units.
        try:
            if native.is_destroyed():return None
            result=native.get_origin()
            if len(result)==3:
                ok,x,y=result
                if not ok:return None
            elif len(result)==2:x,y=result
            else:return None
            if all(type(n) is int and abs(n)<=65535 for n in (x,y)):return (x,y)
        except (AttributeError,TypeError,ValueError,RuntimeError,NameError):pass
        return None
    def exact_same_pin(frame):
        # The *same* old measured first region may remain interactive
        # only if the own actual carrier, allocation, scale and exact
        # local center are unchanged. A different pin or unknown size
        # never inherits any old input shape.
        if not revealed or not pin_verified or orb_box is None or not regions or frame is None:
            return False
        if (tuple(orb_box)!=regions[0][:4] or type(verified_scale) is not int or
                not 1<=verified_scale<=4 or verified_scale!=current_scale()):
            return False
        a=view.get_allocation()
        if (a.width,a.height)!=(frame.width,frame.height) or actual_origin()!=(frame.x,frame.y):
            return False
        l,t,r,b=orb_box
        return abs((l+r)/2-(frame.center_x-frame.x))<.001 and abs((t+b)/2-(frame.center_y-frame.y))<.001

    def exact_mic_carrier(origin,*,allocated=False):
        # An X11 shape and its actual GTK child translate as ONE carrier.
        # No new DOM slot, permission or layout may be inferred from motion.
        frame=position.frame
        if (native_mic is None or not revealed or not layout_ready or not pin_verified
                or position.waiting or frame is None or origin is None or not mic_area
                or mic_area not in regions or not regions or orb_box!=regions[0][:4]
                or not _pin_matches(orb_box,frame) or verified_scale!=current_scale()
                or type(verified_scale) is not int or not 1<=verified_scale<=4):
            return False
        a=view.get_allocation()
        if (a.width,a.height)!=(frame.width,frame.height):return False
        # While a WM translation is outstanding, only a witnessed original
        # or requested origin can retain the already verified local shape.
        origins=[(frame.x,frame.y)]+([pending_move] if pending_move is not None else [])
        if not any(all(abs(a-b)<=1 for a,b in zip(origin,p)) for p in origins):return False
        slot=native_mic.slot
        return bool(slot is not None and slot[0]==position.number and slot[1]==mic_area
                    and (not allocated or native_mic._allocated()))

    def send_anchor(frame):
        view.run_javascript('window.__kwNativeAnchor?.('+','.join(json.dumps(v) for v in
            (position.number,frame.horizontal,frame.vertical,frame.margin_x,frame.margin_y,frame.rail,
             frame.center_x-frame.x,frame.center_y-frame.y))+')',None,None,None)

    def schedule_layout_recovery():
        nonlocal layout_probe,layout_probe_epoch,layout_probe_attempts
        if not revealed:return # existing bounded startup probe owns startup
        if layout_probe_epoch!=position.number:
            layout_probe_epoch=position.number;layout_probe_attempts=0
        if layout_probe or layout_probe_attempts>=6:return
        def retry():
            nonlocal layout_probe,layout_probe_epoch,layout_probe_attempts,retained_orb,drag,settle,regions,focus_regions
            if not local_page(view.get_uri(),server.origin) or failure or (layout_ready and pin_verified and not position.waiting):
                layout_probe=0;return False
            if layout_probe_epoch!=position.number:
                layout_probe_epoch=position.number;layout_probe_attempts=0
            if layout_probe_attempts>=6:
                # A renderer that never re-confirms cannot keep an old
                # hit region or deferred gesture indefinitely.
                if retained_orb:
                    retire_action_slots()
                    retained_orb=False;regions=focus_regions=()
                    if not set_shape():return False
                drag=None;settle=False
                layout_probe=0;return False
            layout_probe_attempts+=1
            if retained_orb and not exact_same_pin(position.frame):
                retire_action_slots()
                retained_orb=False;regions=focus_regions=()
                if not set_shape():return False
                drag=None;settle=False
            if position.waiting and position.frame is not None:
                send_anchor(position.frame)
            # Force the exact existing DOM report past its row dedup even
            # if the first report was lost/rejected on a GTK resize.
            view.run_javascript('window.__kwNativeReport?.()',None,None,None)
            return True
        layout_probe=GLib.timeout_add(90,retry)

    def apply_frame(frame):
        nonlocal layout_ready,regions,focus_regions,retained_orb
        action=position.request(frame)
        if action=='waiting':return False
        if action in ('same','move'):return True
        retire_action_slots()
        # Releasing a drag can flip the surrounding rail without changing
        # the actual ball pin; retain ONLY that original first region.
        # Never retain panel/button/bubble hits through a reflow.
        retained_orb=layout_ready and pending_move is None and exact_same_pin(frame)
        regions=regions[:1] if retained_orb else ()
        layout_ready=False;focus_regions=()
        if not (set_shape(regions,verified_scale) if retained_orb else set_shape()):return False
        # A visible layout transaction never requests a native move. It
        # pins the measured orb within the already confirmed carrier.
        send_anchor(frame)
        schedule_layout_recovery()
        return True
    def recover_expired_motion():
        nonlocal pending_move,drag,settle,layout_ready,pin_verified,regions,focus_regions
        nonlocal retained_orb,motion_recovering,mic_recovery_pending
        # A refusal or clamp by the WM does not keep the old pointer gesture
        # or requested global position alive. Until the fresh placement is
        # checked, only the exact previously witnessed local orb may remain.
        retained_orb=(layout_ready and not position.waiting and
                      local_page(view.get_uri(),server.origin) and exact_same_pin(position.frame))
        pending_move=None;drag=None;settle=False
        retire_action_slots();mic_recovery_pending=False
        layout_ready=False;focus_regions=();regions=regions[:1] if retained_orb else ()
        if not retained_orb:pin_verified=False
        if not (set_shape(regions,verified_scale) if retained_orb else set_shape()):return
        motion_recovering=True
        if position.revalidate():
            send_anchor(position.frame)
            schedule_layout_recovery()

    def schedule_motion_check():
        nonlocal motion_poll,motion_deadline
        if motion_poll:return
        motion_deadline=time.monotonic()+.5
        def poll():
            nonlocal motion_poll
            advance_motion()
            if pending_move is not None and time.monotonic()<motion_deadline:return True
            motion_poll=0
            if pending_move is not None:recover_expired_motion()
            return False
        motion_poll=GLib.timeout_add(20,poll)
    def advance_motion():
        nonlocal pending_move,settle,advancing,mic_recovery_pending
        if (failure or advancing or not revealed or orb_box is None or position.frame is None or
                not (pending_move is not None or settle or (drag is not None and drag[3]))):return
        if pending_move is not None and motion_poll and time.monotonic()>=motion_deadline:
            return # only the bounded motion poll retires this expired transaction
        advancing=True
        try:
            origin=actual_origin()
            if origin is None:
                retire_action_slots();return
            if pending_move is not None:
                if native_mic is not None and mic_area and not exact_mic_carrier(origin):
                    retire_action_slots()
                if any(abs(a-b)>1 for a,b in zip(origin,pending_move)):return
                pending_move=None
            if position.waiting or not (settle or (drag is not None and drag[3])):return
            a=view.get_allocation();allocation=(a.width,a.height)
            if allocation!=(position.frame.width,position.frame.height) or verified_scale!=current_scale():
                retire_action_slots()
                view.run_javascript('window.__kwNativeReport?.()',None,None,None);return
            if not pin_verified or not layout_ready:return
            movement=carrier_motion(desired_work,desired_center,orb_box,allocation)
            if movement is None:return
            destination,center=movement
            # First move the *unchanged* local box within the real carrier
            # bounds. Never write a compensating local position while the
            # WM has yet to acknowledge this move.
            if any(abs(a-b)>1 for a,b in zip(origin,destination)):
                retire_action_slots(translated_mic=exact_mic_carrier(origin,allocated=True))
                pending_move=destination
                window.move(*destination)
                origin=actual_origin()
                if native_mic is not None and mic_area and not exact_mic_carrier(origin):
                    retire_action_slots()
                if origin is None or any(abs(a-b)>1 for a,b in zip(origin,destination)):
                    schedule_motion_check();return
                pending_move=None
            position.frame=_observed_frame(origin,orb_box,position.frame)
            # Only the residual inside this confirmed fixed carrier uses
            # CSS. Surroundings choose their available side independently;
            # neither orientation nor briefing rail may move the carrier.
            frame=pinned_anchor_frame(origin,center,orb_box,allocation,position.frame,last_areas,settled=settle)
            if frame is None:return
            settling=settle
            settle=False
            apply_frame(frame)
            if not position.waiting and (settling or mic_recovery_pending):
                # Consume the transition BEFORE dispatch. A current
                # report with no valid mic is an ordinary geometry fact,
                # not a reason to force itself again on the same drag.
                mic_recovery_pending=False
                view.run_javascript('window.__kwNativeReport?.()',None,None,None)
        finally:advancing=False
    def layout(manager,result):
        nonlocal layout_ready,regions,focus_regions,orb_box,desired_center,desired_work,layout_frames,startup_stage,last_areas,pin_verified,drag,settle,pending_move,retained_orb,verified_scale,layout_probe_attempts,mic_area,first_key_area,first_stop_area,first_pending,mic_recovery_pending,motion_recovering
        if failure or not xid or not local_page(view.get_uri(),server.origin):return
        message=result.get_js_value().to_string()
        layout_frames=min(999,layout_frames+1)
        try:
            raw=json.loads(message)
            if not isinstance(raw,dict) or raw.get('placement')!=position.number:return
        except (ValueError,TypeError):return
        key_candidate=stop_candidate=()
        if first_actions is not None:
            values=validated_native_first_layout(message,position.number,native_mic=native_mic is not None)
            parsed,mic_candidate,key_candidate,stop_candidate=values if values is not None else (None,None,(),())
        elif native_mic is not None:
            pair=validated_native_mic_layout(message,position.number)
            parsed,mic_candidate=pair if pair is not None else (None,None)
        else:parsed=validated_linux_layout(message,position.number);mic_candidate=None
        a=view.get_allocation()
        if parsed is None or abs(a.width-parsed[0][0])>1 or abs(a.height-parsed[0][1])>1:
            startup_stage='invalid_layout' if parsed is None else 'allocation_mismatch'
            retire_action_slots()
            retained_orb=False;regions=focus_regions=();layout_ready=False;pin_verified=False
            if not set_shape():return
            drag=None;settle=False;schedule_layout_recovery();return
        data,focus,box=parsed
        # A current report can race ahead of the configure/recovery
        # callback. Revalidate the OLD exact retained geometry BEFORE
        # replacing it with the new measured box/scale or consuming the
        # deferred gesture. A fresh valid region is not proof that a
        # gesture accepted against different coordinates remains valid.
        if retained_orb and (tuple(box)!=tuple(orb_box) or not exact_same_pin(position.frame)):
            retire_action_slots()
            drag=None;settle=False;regions=focus_regions=()
            if not set_shape():return
        orb_box=box;last_areas=data[2];retained_orb=False
        was_waiting=position.waiting
        position.acknowledge(position.number)
        allocation=(a.width,a.height);ow,oh=box[2]-box[0],box[3]-box[1]
        if desired_center is None:
            l,t,w,h=desired_work;desired_center=(l+w/2,t+h/2)
            target=allocated_orb_frame(desired_work,desired_center,(ow,oh),allocation)
            if target is None:return fail('当前工作区不足以安全居中显示浮球和快捷区域。')
            startup_stage='anchor_requested';apply_frame(target);return
        expected=position.frame
        if expected is not None:
            if not revealed:
                # Startup alone is opacity-zero, so its initial carrier and
                # inner pin may be positioned before verified reveal.
                if allocation!=(expected.width,expected.height):
                    revised=allocated_orb_frame(desired_work,desired_center,(ow,oh),allocation)
                    if revised is not None:apply_frame(revised)
                    return
                if not _pin_matches(box,expected):
                    startup_stage='pin_mismatch';return
                pin_verified=True
                measured=measured_orb_frame(desired_work,desired_center,box,expected)
                if measured is None:return
                position.frame=measured;window.move(measured.x,measured.y)
            else:
                # Ordinary idle card/animation layout reports need no
                # additional round-trip to the X server. Geometry may be
                # reconciled only during an actual placement or size change.
                moving=motion_recovering or was_waiting or settle or pending_move is not None or (drag is not None and drag[3])
                origin=(actual_origin() if moving or allocation!=(expected.width,expected.height)
                        else (expected.x,expected.y))
                if allocation!=(expected.width,expected.height):
                    # Actual allocation can change across monitors. Never
                    # reuse a previous-sized region or pretend resize ACK.
                    retire_action_slots()
                    layout_ready=False;pin_verified=False;regions=focus_regions=()
                    if not set_shape():return
                    drag=None;settle=False;schedule_layout_recovery()
                    if origin is None:return
                    if pending_move is not None:
                        if any(abs(a-b)>1 for a,b in zip(origin,pending_move)):return
                        pending_move=None
                    revised=pinned_anchor_frame(origin,(origin[0]+(box[0]+box[2])/2,
                        origin[1]+(box[1]+box[3])/2),box,allocation,expected,last_areas)
                    if revised is not None:apply_frame(revised)
                    return
                pin_verified=_pin_matches(box,expected)
                if motion_recovering and (origin is None or not pin_verified
                        or type(current_scale()) is not int or not 1<=current_scale()<=4):
                    retire_action_slots()
                    pin_verified=False;layout_ready=False;regions=focus_regions=()
                    drag=None;settle=False
                    if not set_shape():return
                    schedule_layout_recovery();return
                if not pin_verified:
                    # Keep the complete real hit rectangle usable, but no
                    # drag can interpret a nonmatching visual as a known pin.
                    retire_action_slots()
                    drag=None;settle=False
                elif origin is not None:
                    position.frame=_observed_frame(origin,box,expected)
                    if motion_recovering:
                        # New actual origin, not GTK's stale last move request.
                        desired_center=(position.frame.center_x,position.frame.center_y)
                        motion_recovering=False
        startup_stage='layout_current' if pin_verified else 'pin_mismatch'
        regions=data[2];focus_regions=tuple(regions[i] for i in focus)
        if pin_verified:
            if (first_key_area,first_stop_area)!=(key_candidate,stop_candidate):first_pending=None
            first_key_area,first_stop_area=key_candidate,stop_candidate
            mic_area=mic_candidate
        else:retire_action_slots()
        verified_scale=current_scale()
        if failure:return
        if revealed and not set_shape(regions,verified_scale):return
        layout_ready=True
        if pin_verified:layout_probe_attempts=0
        else:schedule_layout_recovery()
        if native_mic is not None:
            # A current, validated local slot remains a real control while
            # the orb is held. Only an uncertain WM move/reflow can hide it;
            # the native widget independently rejects enable during drag.
            origin_known=(pending_move is None or (motion_poll and time.monotonic()<motion_deadline
                          and origin is not None and (origin==(expected.x,expected.y)
                          or all(abs(a-b)<=1 for a,b in zip(origin,pending_move)))))
            native_mic.update_layout(position.number,mic_area,revealed and pin_verified
                                     and origin_known and not position.waiting)
            if revealed and pin_verified:
                # An exact current layout satisfies any earlier recovery,
                # even when the reported mic is genuinely absent. Only a
                # valid candidate withheld for an outstanding WM ACK needs
                # another report when that motion actually completes.
                mic_recovery_pending=bool(mic_area and pending_move is not None and not origin_known)
            if revealed and native_mic.slot is None:mic_area=None
        if revealed:advance_motion()
    def move(manager,result):
        nonlocal drag,desired_center,desired_work,last_drag,settle
        if failure or not xid or not local_page(view.get_uri(),server.origin):return
        try:
            s=result.get_js_value().to_string()
            if len(s)>180:return
            op,serial,x,y,cx,cy=json.loads(s)
            if type(serial) is not int or not 0<serial<2**53:return
            if not all(type(n) in (float,int) and math.isfinite(n) and abs(n)<=65535 for n in (x,y,cx,cy)):return
        except (TypeError,ValueError):return
        if op=='begin':
            confirmed=layout_ready and pin_verified and not position.waiting
            # Immediate second grab on a verified unchanged ball can be
            # remembered during an exact same-pin reflow. advance_motion
            # STILL waits for full current placement/layout confirmation.
            stable_pending=retained_orb and position.waiting and exact_same_pin(position.frame)
            if (serial<=last_drag or not revealed or not (confirmed or stable_pending) or
                    orb_box is None or not hits(cx,cy,regions[:1])):return
            l,t,r,b=orb_box
            last_drag=serial;drag=(serial,(l+r)/2-cx,(t+b)/2-cy,False);settle=False
            if native_mic is not None:native_mic.gesture.invalidate();native_mic.refresh()
        elif drag is not None and serial==drag[0] and op=='end':
            moved=drag[3];drag=None
            if native_mic is not None:native_mic.gesture.invalidate()
            if moved:settle=True;advance_motion()
            if native_mic is not None:native_mic.refresh()
        elif op=='move' and drag is not None and serial==drag[0] and orb_box is not None:
            try:
                ptr=disp.get_default_seat().get_pointer();ptr_screen,px,py=ptr.get_position()
                if ptr_screen!=screen:return
                monitor_now=disp.get_monitor_at_point(px,py)
                if monitor_now is None:return
                candidate_work=work_tuple(monitor_now.get_workarea())
                candidate_center=(px+drag[1],py+drag[2])
                a=view.get_allocation()
                if carrier_motion(candidate_work,candidate_center,orb_box,(a.width,a.height)) is None:return
            except (AttributeError,TypeError,ValueError,RuntimeError):return
            desired_work,desired_center=candidate_work,candidate_center
            drag=(*drag[:3],True)
            advance_motion()
    def configured(*_args):
        nonlocal retained_orb,regions,focus_regions,drag,settle
        if retained_orb and not exact_same_pin(position.frame):
            retire_action_slots()
            retained_orb=False;regions=focus_regions=()
            if not set_shape():return False
            drag=None;settle=False;schedule_layout_recovery()
        if revealed:advance_motion()
        return False
    window.connect('configure-event',configured)
    for handler,callback in [('xukongOverlayLayout',layout),('xukongPetMove',move)]:
        mgr.connect('script-message-received::'+handler,callback);mgr.register_script_message_handler(handler)
    mgr.add_style_sheet(Web.UserStyleSheet.new(ANCHOR_STYLE,Web.UserContentInjectedFrames.TOP_FRAME,
        Web.UserStyleLevel.USER,['http://127.0.0.1/*'],None))
    if native_mic is not None:
        mgr.add_style_sheet(Web.UserStyleSheet.new(NATIVE_MIC_PLACEHOLDER,Web.UserContentInjectedFrames.TOP_FRAME,
            Web.UserStyleLevel.USER,['http://127.0.0.1/*'],None))
    if first_actions is not None:
        mgr.add_style_sheet(Web.UserStyleSheet.new(NATIVE_FIRST_PLACEHOLDER,Web.UserContentInjectedFrames.TOP_FRAME,
            Web.UserStyleLevel.USER,['http://127.0.0.1/*'],None))
    mgr.add_script(Web.UserScript.new(scoped_script(server.origin,native_mic=native_mic is not None,native_first=first_actions is not None),Web.UserContentInjectedFrames.TOP_FRAME,
        Web.UserScriptInjectionTime.END,['http://127.0.0.1/*'],None))
    quick_script=("if(window===window.top && location.origin==="+json.dumps(server.origin)+
        " && location.pathname==='/' && !location.search){const apply=()=>window.XukongPet?.applyQuickAppearance?.("+
        json.dumps(quick_preferences,separators=(',',':'))+");window.addEventListener('xukong-pet-ready',apply,{once:true});apply();}")
    mgr.add_script(Web.UserScript.new(quick_script,Web.UserContentInjectedFrames.TOP_FRAME,
        Web.UserScriptInjectionTime.END,['http://127.0.0.1/*'],None))
    # A mapped transparent utility window must not take the user's keyboard.
    # Mutter/XWayland may also decline implicit focus on a normal click. Use
    # an actual local GTK primary-button event with its WM user timestamp;
    # never activate on a timer, JS message, mere motion, or global key grab.
    presses=Gtk.GestureMultiPress.new(view);presses.set_button(1)
    presses.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
    def cancel_first_press(*_):
        nonlocal first_pending
        first_pending=None
        return False
    window.connect("focus-out-event",cancel_first_press)
    presses.connect("stopped",cancel_first_press)
    active_editor=[None]
    editor_cache=[None]  # same GTK Entry and IM context, no retained draft/ticket
    def on_press(gesture,count,x,y):
        nonlocal first_pending
        first_pending=None
        if first_actions is not None and layout_ready and revealed and pin_verified and not position.waiting and pending_move is None and drag is None and count==1 and local_page(view.get_uri(),server.origin):
            slot=first_key_area if first_key_area and hits(x,y,(first_key_area,)) else ()
            kind="text"
            if not slot and first_stop_area and hits(x,y,(first_stop_area,)):slot=first_stop_area;kind="stop"
            if slot:
                event=native_first_pointer_event(Gtk,Gdk,gesture,view,pressed=True)
                origin=actual_origin()
                if event is not None and origin is not None:
                    first_pending=(kind,event.get_source_device(),event.get_window(),event.get_time(),position.number,slot,origin)
                    gesture.set_state(Gtk.EventSequenceState.CLAIMED)
                return
        # A click on the pet outside its keyboard shortcut dismisses the
        # non-modal input draft, then the regular pet interaction proceeds.
        if active_editor[0] is not None:close_native_keyboard()
        # Only a genuine press on the explicit keyboard shortcut or a
        # visible full/compact panel requests focus. A collapsed orb,
        # transparent gaps and passive briefing bubbles never present us.
        if not hits(x,y,focus_regions):
            return
        ev=gesture.get_last_event(gesture.get_current_sequence())
        if ev is not None and ev.get_time():
            window.present_with_time(ev.get_time())
            view.grab_focus()
    def on_release(gesture,count,x,y):
        nonlocal first_pending
        p=first_pending;first_pending=None
        if (p is None or first_actions is None or not layout_ready or not revealed or not pin_verified or position.waiting or pending_move is not None or drag is not None or count!=1
                or not local_page(view.get_uri(),server.origin)):return
        kind=p[0]
        event=native_first_pointer_event(Gtk,Gdk,gesture,view,pressed=False)
        actual=first_key_area if kind=="text" else first_stop_area
        if not native_first_release_matches(p,event,placement=position.number,slot=actual,
                position=actual_origin(),x=x,y=y):return
        if kind=="text":open_native_keyboard(event.get_time())
        else:open_native_stop_menu(event)
    presses.connect('pressed',on_press)
    presses.connect('released',on_release)
    view.connect("load-changed",lambda _v,event:close_native_keyboard() if event==Web.LoadEvent.STARTED else None)
    window.connect("unmap",lambda *_:close_native_keyboard())
    def show_local_view(js):
        if local_page(view.get_uri(),server.origin):
            view.run_javascript(js,None,None,None)
    def native_first_notice(message):
        if not local_page(view.get_uri(),server.origin) or not window.get_mapped():return
        d=Gtk.MessageDialog(transient_for=window,modal=True,destroy_with_parent=True,
                            message_type=Gtk.MessageType.INFO,buttons=Gtk.ButtonsType.NONE,text=message)
        d.add_button("关闭",Gtk.ResponseType.CLOSE)
        skin_dialog(Gtk,d)
        try:d.run()
        finally:d.destroy()

    def close_native_keyboard():
        d=active_editor[0]
        if d is not None:d.response(Gtk.ResponseType.CANCEL)

    def open_native_keyboard(event_time=None):
        if active_editor[0] is not None:
            close_native_keyboard();return
        # Only an actual own-window native gesture may create a new ticket.
        # Reuse the *widgets*, never the previous draft, ticket or lifecycle.
        if first_actions is None or not local_page(view.get_uri(),server.origin):return
        ticket=first_actions["begin_text"]()
        if ticket is None:
            native_first_notice("当前文字入口或会话准备未就绪，请稍后重试。未发送内容，也未开启麦克风。")
            return
        from .native_editor_lifecycle import NativeEditorLifecycle
        def notify(accepted):
            if not accepted:
                def show():
                    native_first_notice("本次文字尚未接纳；请稍后重试或核对当前服务与会话状态。未接纳不等于授权已撤销。")
                    return False
                GLib.idle_add(show)
        if editor_cache[0] is None:
            # Keep one realized native Entry/IM context across show/hide. A
            # fresh Gtk.Entry each time creates a fresh Fcitx/IBus context,
            # which may start in the default input method instead of the
            # one the person selected for this application.
            d=Gtk.Dialog(title="叩问 · 键盘输入",transient_for=window,modal=False,destroy_with_parent=True)
            d.set_decorated(False);d.set_resizable(False);d.set_skip_taskbar_hint(True)
            d.set_name("kw-native-editor");d.set_opacity(1.0);d.set_default_size(280,36)
            round_native_surface(d,"compactInput")
            box=d.get_content_area();box.set_border_width(0);box.set_spacing(0)
            row=Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL,spacing=0);row.set_name("kw-native-input-line")
            entry=Gtk.Entry();entry.set_name("kw-native-text");entry.set_max_length(2000);entry.set_width_chars(25)
            entry.set_placeholder_text("输入内容")
            send=Gtk.Button(label="↑");send.set_name("kw-native-send");send.set_tooltip_text("发送 / Enter")
            send.set_valign(Gtk.Align.CENTER);send.get_accessible().set_name("发送");send.set_sensitive(False)
            row.pack_start(entry,True,True,0);row.pack_end(send,False,False,0);box.pack_start(row,True,True,0)
            composing=[False];life_ref=[None]
            def update_send(*_):send.set_sensitive(life_ref[0] is not None and bool(entry.get_text().strip()) and not composing[0])
            def preedit(_entry,text):
                composing[0]=bool(text) and life_ref[0] is not None;update_send()
            def submit_editor(*_):
                if active_editor[0] is d and not composing[0] and entry.get_text().strip():d.response(Gtk.ResponseType.OK)
            def cancel_editor(_d,event):
                if active_editor[0] is d and event.keyval==Gdk.KEY_Escape and not composing[0]:
                    d.response(Gtk.ResponseType.CANCEL);return True
                return False
            def finish(_d,response):
                life=life_ref[0]
                if active_editor[0] is not d or life is None:return
                active_editor[0]=None;life_ref[0]=None
                text=entry.get_text()
                attempted=response==Gtk.ResponseType.OK and bool(text.strip())
                submitted=False
                try:submitted=life.finish(response==Gtk.ResponseType.OK and not composing[0],text)
                finally:
                    # Discard all private draft/preedit text. Hide rather than
                    # destroy the native widget, so its own IM context survives.
                    if composing[0]:entry.reset_im_context()
                    composing[0]=False;entry.set_text("");send.set_sensitive(False);d.hide()
                if attempted and not submitted:
                    native_first_notice("本次文字未被接纳；未发送，也未开启麦克风。")
            def destroyed(*_):
                if active_editor[0] is d:active_editor[0]=None
                if editor_cache[0] is not None and editor_cache[0][0] is d:editor_cache[0]=None
                life=life_ref[0];life_ref[0]=None
                if life is not None:life.finish(False,"")
            def focus_in(*_):
                life=life_ref[0]
                if life is not None and active_editor[0] is d:life.focused()
                return False
            def focus_out(*_):
                # A stale focus timeout from an earlier opening must not
                # dismiss the next ticket on the same reusable native dialog.
                life=life_ref[0];token=life.focus_lost() if life is not None else None
                if token is not None:
                    def settle():
                        if (active_editor[0] is d and life_ref[0] is life
                                and life.dismiss_on_blur(token,d.is_active())):
                            close_native_keyboard()
                        return False
                    GLib.timeout_add(100,settle)
                return False
            entry.connect("changed",update_send);entry.connect("preedit-changed",preedit);entry.connect("activate",submit_editor)
            send.connect("clicked",submit_editor);d.connect("key-press-event",cancel_editor)
            d.connect("response",finish);d.connect("destroy",destroyed)
            d.connect("delete-event",lambda *_:(close_native_keyboard(),True)[1])
            d.connect("focus-in-event",focus_in);d.connect("focus-out-event",focus_out)
            editor_cache[0]=(d,entry,send,composing,life_ref)
        d,entry,send,composing,life_ref=editor_cache[0]
        # New authorization and exactly one isolated lifecycle each opening.
        life_ref[0]=NativeEditorLifecycle(
            submit=lambda text:first_actions["submit_text"](ticket,text,notify),
            cancel=lambda:first_actions["cancel_text"](ticket),
            current=lambda:local_page(view.get_uri(),server.origin))
        active_editor[0]=d
        composing[0]=False;entry.set_text("");send.set_sensitive(False)
        d.show_all();d.get_action_area().hide()
        origin=actual_origin()
        if origin is not None and orb_box is not None:
            l,t,r,b=orb_box
            point=compact_keyboard_origin(desired_work,(origin[0]+(l+r)/2,origin[1]+(t+b)/2,b-t),d.get_size())
            if point is not None:d.move(*point)
        entry.grab_focus()
        when=event_time or Gtk.get_current_event_time()
        if when:d.present_with_time(when)

    def do_native_stop(choice):
        if not local_page(view.get_uri(),server.origin):return
        result=first_actions["stop_choice"](choice)
        if result=="dsh_requested":
            native_first_notice("已请求阻断这条专业任务；原工作台是否停止仍以实际执行回执为准。")
        elif result not in ("computer_requested","pending_requested"):
            native_first_notice("未确认这条任务的停止请求；没有替你停止其他任务。")
    def open_native_stop_menu(event):
        close_native_keyboard()
        if first_actions is None or not local_page(view.get_uri(),server.origin):return
        choices=first_actions["stop_choices"]()
        if not choices:
            native_first_notice("当前没有可核验的电脑或专业任务停止目标。")
        elif len(choices)==1:do_native_stop(choices[0])
        else:
            menu=vis_menu()
            for choice in choices:
                item=Gtk.MenuItem(label=choice.label)
                item.connect("activate",lambda *_,c=choice:do_native_stop(c));menu.append(item)
            menu.show_all();menu.attach_to_widget(window,None);menu.popup_at_pointer(event)
    def context_menu(_view,_menu,event,_hit,qa_menu=False):
        close_native_keyboard()
        menu=vis_menu()
        # Local visual preferences: only this own native pet's explicit
        # right-click menu writes the private cosmetic file; all changes are
        # display-only and cannot mint a task or permission.
        def choose(key,value):
            if not local_page(view.get_uri(),server.origin):return
            new={**quick_preferences,key:value}
            if not quick.write(appearance_path,new):
                native_first_notice("外观设置未能保存；当前偏好保留。");return
            quick_preferences.update(new)
            refresh_material()
            if conversation_reader is not None:conversation_reader.refresh_theme()
            show_local_view('window.XukongPet?.applyQuickAppearance?.('+json.dumps(quick_preferences,separators=(',',':'))+')')
        def group(parent,label,key,options):
            head=Gtk.MenuItem(label=label);sub=vis_menu()
            for caption,value in options:
                item=Gtk.MenuItem(label=("✓ " if quick_preferences[key]==value else "")+caption)
                if quick_preferences[key]==value:item.get_style_context().add_class("kw-choice-current")
                item.connect('activate',lambda *_args,k=key,v=value:choose(k,v));sub.append(item)
            head.set_submenu(sub);parent.append(head)
        look=Gtk.MenuItem(label="外观设置");settings=vis_menu()
        colors=Gtk.MenuItem(label="配色");color_menu=vis_menu()
        group(color_menu,"浮球主体","orb",(("熔金视界","black"),("冰蓝脉冲","white"),("银蓝时痕","silver"),("永恒炼狱","inferno")))
        group(color_menu,"气泡 / 输入底色","panel",(("浅色","light"),("深色","dark")))
        colors.set_submenu(color_menu);settings.append(colors)
        group(settings,"主体大小","size",(("跟随 DSH",None),("小",80),("默认",100),("大",120)))
        group(settings,"动画速度","rate",(("跟随 DSH",None),("慢",75),("正常",100),("快",125)))
        if getattr(core,"_canonical_workbench",False) is True:
            item=Gtk.MenuItem(label="在 DSH 中高级设置")
            item.connect('activate',lambda *_:show_local_view('window.XukongPet?.openSettings?.()'))
            settings.append(item)
        look.set_submenu(settings);menu.append(look)
        # One read-only conversation surface, independent of transient
        # notifications and task permissions. No action ticket is minted.
        if first_actions is not None:
            item=Gtk.MenuItem(label="对话详情")
            item.connect("activate",lambda *_:conversation_reader.open())
            menu.append(item)
        # Only unconfigured standby installs this local native callback.
        # A user menu click closes the read-only pet before reopening setup.
        startup_settings=getattr(server,"_native_startup_settings",None)
        if callable(startup_settings):
            item=Gtk.MenuItem(label="启动设置 · 配置 API 与权限")
            def reopen_setup(*_):
                if not local_page(view.get_uri(),server.origin):return
                startup_settings();window.destroy()
            item.connect("activate",reopen_setup);menu.append(item)
        if risk_qa is not None and qa_menu:
            title,enabled=risk_qa.menu_state(server,window,view)
            item=Gtk.MenuItem(label=title);item.set_sensitive(enabled)
            item.connect('activate',lambda *_:risk_qa.present(server,window,view));menu.append(item)
        if menu.get_children():menu.append(Gtk.SeparatorMenuItem())
        if first_actions is not None and qa_menu:
            item=Gtk.MenuItem(label="键盘输入")
            item.connect("activate",lambda *_:open_native_keyboard());menu.append(item)
            for choice in first_actions["stop_choices"]():
                item=Gtk.MenuItem(label=choice.label)
                item.connect("activate",lambda *_,c=choice:do_native_stop(c));menu.append(item)
        if interaction_actions is not None and qa_menu:
            if mic_hotkey is not None:
                from .x11_mic_hotkey import CHORD_LABEL
                label=("麦克风快捷键 · "+CHORD_LABEL if mic_hotkey.reason=="ready" else
                       "麦克风快捷键不可用 · "+CHORD_LABEL)
                item=Gtk.MenuItem(label=label)
                item.set_tooltip_text(mic_hotkey.hint)
                item.set_sensitive(mic_hotkey.reason!="ready")
                if mic_hotkey.reason!="ready":
                    item.connect("activate",lambda *_:native_first_notice(mic_hotkey.hint))
                menu.append(item)
            # Real native-right-click fallback while the mic icon's private
            # activation seam is being integrated. No WebKit/JS context
            # menu request can expose these new authorization callbacks.
            items=(("撤销持续交互授权","revoke"),) if native_mic is not None else (
                ("开启麦克风","enable"),("暂停麦克风","mute"),("撤销持续交互授权","revoke"))
            for title,action in items:
                item=Gtk.MenuItem(label=title)
                def use_native_scope(*_args,action=action):
                    if not local_page(view.get_uri(),server.origin):return
                    if action=="revoke" and conversation_reader is not None:conversation_reader.close()
                    if interaction_actions[action]() is not True and action=="revoke":
                        d=Gtk.MessageDialog(transient_for=window,modal=True,
                            message_type=Gtk.MessageType.WARNING,buttons=Gtk.ButtonsType.CLOSE,
                            text="当前本机授权已阻断，持久撤销尚未确认。请再次撤销。")
                        skin_dialog(Gtk,d)
                        try:d.run()
                        finally:d.destroy()
                item.connect("activate",use_native_scope);menu.append(item)
        elif mute_voice is not None and interaction_actions is None:
            item=Gtk.MenuItem(label='关闭本机语音')
            item.connect('activate',mute_voice);menu.append(item)
        item=Gtk.MenuItem(label='退出虚空叩问')
        item.connect('activate',user_exit);menu.append(item);menu.show_all()
        menu.attach_to_widget(window,None);menu.popup_at_pointer(event)
        return True
    view.connect('context-menu',context_menu)
    if mute_voice is not None or risk_qa is not None or interaction_actions is not None:
        # Only the original own-window GTK right press can expose the QA
        # menu item; WebKit's context-menu signal always uses qa_menu=False.
        # A current native event is not proof of physical identity (XTEST).
        def qa_right_press(event):
            try:
                current=Gtk.get_current_event()
                target=Gtk.get_event_widget(current) if current is not None else None
                return ((risk_qa is not None or interaction_actions is not None) and local_page(view.get_uri(),server.origin) and
                    isinstance(event,(Gdk.Event,Gdk.EventButton)) and isinstance(current,(Gdk.Event,Gdk.EventButton)) and
                    event.get_event_type()==Gdk.EventType.BUTTON_PRESS and
                    current.get_event_type()==event.get_event_type() and event.send_event==0 and
                    current.send_event==0 and event.get_button()==current.get_button()==(True,3) and
                    event.get_time()>0 and current.get_time()==event.get_time() and
                    event.get_window() is not None and current.get_window() is event.get_window() and
                    event.get_source_device() is not None and current.get_source_device() is event.get_source_device() and
                    (target is view or target is not None and target.is_ancestor(view)))
            except Exception:return False
        def native_context(_view,event):
            # Gdk.Event union and Gdk.EventButton have different Python
            # representations; use the checked get_button() path for QA,
            # never the union's .button member as a numeric prerequisite.
            if (risk_qa is not None or interaction_actions is not None) and qa_right_press(event):
                return context_menu(_view,None,event,None,qa_menu=True)
            if event.button==3:
                return context_menu(_view,None,event,None)
            return False
        view.connect('button-press-event',native_context)
    view.connect('web-process-terminated',lambda *_:fail('桌宠界面进程已退出，请手动重新打开。'))
    window.connect('delete-event',user_exit)
    window.connect('destroy',lambda *_: Gtk.main_quit() if Gtk.main_level() else None)
    window.add(mic_overlay if mic_overlay is not None else view);window.realize();native=window.get_window()
    disp.sync();xid=native.get_xid();shape.set(xid) # initially click-through, even while loading
    window.show_all();view.load_uri(server.origin+'/#'+server.token)
    since=time.monotonic()
    def check():
        nonlocal revealed,last_probe,probes
        # Wait for an actual WM state and bounded interaction regions, rather
        # than claiming set_keep_above() or an ordinary rectangular webview is enough.
        above=bool(native.get_state() & Gdk.WindowState.ABOVE)
        expected=position.frame
        if layout_ready and pin_verified and not position.waiting and above and expected is not None:
            x,y=window.get_position()
            if abs(x-expected.x)<=2 and abs(y-expected.y)<=2 and orb_box is not None:
                l,t,w,h=desired_work;ol,ot,or_,ob=orb_box
                # Initial focus is still disabled; expose only the first
                # actual centered orb with its own confirmed shaped region.
                if abs(x+(ol+or_)/2-(l+w/2))<=2 and abs(y+(ot+ob)/2-(t+h/2))<=2:
                    window.set_opacity(1);shape.set(xid,regions,view.get_scale_factor());revealed=True
                    if native_mic is not None:native_mic.update_layout(position.number,mic_area,True)
                    start_native_mic_hotkey()
                    return False
        now=time.monotonic()
        if now-since<12:
            # Bounded local startup probes: never a model, audio, screenshot or
            # global listener. Force the same DOM report if rAF is throttled.
            if probes<24 and now-last_probe>=.5 and local_page(view.get_uri(),server.origin):
                last_probe=now;probes+=1
                view.run_javascript('window.__kwNativeReport?.()',None,None,None)
            return True
        diagnostic=dict(stage=startup_stage,frames=layout_frames,probes=probes,
                        above=above,currentLayout=layout_ready,anchorRequested=expected is not None)
        if expected is not None:
            x,y=window.get_position();a=view.get_allocation()
            diagnostic['allocationDelta']=[min(4096,abs(a.width-expected.width)),min(4096,abs(a.height-expected.height))]
            diagnostic['positionDelta']=[min(4096,abs(x-expected.x)),min(4096,abs(y-expected.y))]
            if orb_box is not None:
                l,t,w,h=desired_work;ol,ot,or_,ob=orb_box
                diagnostic['centerDelta']=[min(4096,round(abs(x+(ol+or_)/2-(l+w/2)))),
                                           min(4096,round(abs(y+(ot+ob)/2-(t+h/2))))]
        if not above:return fail('窗口管理器未确认置顶，已关闭。'+json.dumps(diagnostic,separators=(',',':')))
        return fail('原生浮球尚未核实居中或有效点击区域，已关闭。'+json.dumps(diagnostic,separators=(',',':')))
    timer=GLib.timeout_add(150,check)
    def refresh_native_mic():
        if (mic_area and (drag is not None or pending_move is not None)
                and not exact_mic_carrier(actual_origin())):
            retire_action_slots()
        return native_mic.refresh()
    mic_timer=GLib.timeout_add(150,refresh_native_mic) if native_mic is not None else None
    briefing_sampler=start_briefing_diagnostic(GLib,core,view,
        lambda:revealed and not failure and window.get_mapped() and local_page(view.get_uri(),server.origin))
    signals=[GLib.unix_signal_add(GLib.PRIORITY_DEFAULT,n,lambda:(window.destroy(),False)[1])
             for n in (signal.SIGINT,signal.SIGTERM)]
    try:Gtk.main()
    finally:
        close_native_mic_hotkey()
        if briefing_sampler is not None:briefing_sampler.close()
        if conversation_reader is not None:conversation_reader.close()
        for source in [timer,*([mic_timer] if mic_timer is not None else []),*([layout_probe] if layout_probe else []),*([motion_poll] if motion_poll else []),*signals]:
            if GLib.MainContext.default().find_source_by_id(source):GLib.source_remove(source)
        try:
            if risk_qa is not None:risk_qa.close()
        finally:
            if native_mic is not None:native_mic.close()
            shape.close();Gtk.StyleContext.remove_provider_for_screen(screen,css)
            window.destroy()
    if failure:raise RuntimeError(failure[0])
