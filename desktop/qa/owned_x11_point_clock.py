"""QA-only native MotionNotify clock from the exact privately owned Xvfb window.

No XQueryPointer, global select, system display, arbitrary XID, input injection,
screen capture, voice opening or production capability. Actual test motion
comes only from the already isolated Window fixture, not this source.
"""
import ctypes as C
from time import monotonic_ns

from desktop.dsh_visual.point_sources import BoardSource
from desktop.dsh_visual.reference_evidence import Bounds
from desktop.dsh_visual.source_ticks import SourceTick32
from .owned_xvfb_window import Window, _Event as _WindowEvent, _bind

I,P,L,U=C.c_int,C.c_void_p,C.c_ulong,C.c_uint
_COMMON=[("type",I),("serial",L),("send_event",I),("display",P),("window",L)]


class _Motion(C.Structure):
    _fields_=_COMMON+[("root",L),("subwindow",L),("time",L),("x",I),("y",I),
                      ("x_root",I),("y_root",I),("state",U),("is_hint",C.c_char),("same_screen",I)]


class _Property(C.Structure):
    _fields_=_COMMON+[("atom",L),("time",L),("state",I)]


class _Event(C.Union):
    _fields_=[("type",I),("motion",_Motion),("property",_Property),("pad",C.c_long*24)]


class OwnedX11Pointer:
    """A separate event connection to exactly one preexisting QA target.

    Separate connection prevents the fixture's normal geometry/paint event
    drain from consuming our pointer leave or source clock events. The
    source is valid only within a bounded poll; no ambient event listener.
    One unambiguous native motion per slice; bursts reject (not yet a
    general continuous production pointer adapter).
    """
    def __init__(self, window, board):
        self.window,self.board=window,board
        self.d=None
        self.closed=False
        self.ticket=None
        self._motions=[]
        if type(window) is not Window or type(board) is not BoardSource or not board.owns(window):
            raise ValueError("exact owned window board required")
        # Use the existing Window binding's XEvent storage. ctypes pointer
        # types are nominal even when two unions have identical C ABI.
        if (C.sizeof(_Event)!=C.sizeof(_WindowEvent)
                or C.alignment(_Event)!=C.alignment(_WindowEvent)):
            raise ValueError("native event ABI mismatch")
        with window.lock:
            self.witness=window.sample()
            if (board.surface!=self.witness.surface or board.port is None or not board.port.available()
                    or not board.claim_pointer(window)):
                raise ValueError("no live point observation for the exact window")
            self.turn=board.port
            self.clock=SourceTick32(board,window)
            try:
                # Window.sample already authenticated the private xvfb-run
                # sibling. Never use an arbitrary display or target.
                window.private._check_current()
                self.d=window.open(window.private.name.encode("ascii"))
                if not self.d:raise PermissionError("private source display unavailable")
                self.intern=_bind(window.x,"XInternAtom",L,P,C.c_char_p,I)
                self.change=_bind(window.x,"XChangeProperty",I,P,L,L,L,I,I,C.POINTER(C.c_ubyte),I)
                self.atom=self.intern(self.d,b"_KOUWEN_QA_POINT_CLOCK",0)
                if not self.atom:raise RuntimeError("private clock marker unavailable")
                # Leave, pointer motion, structure, focus, property: own XID
                # only, never root/global events, no button or keyboard mask.
                window.select(self.d,window.target,(1<<5)|(1<<6)|(1<<17)|(1<<21)|(1<<22))
                self._sync()
            except Exception:
                self.close()
                raise

    def _sync(self):
        self.window.sync(self.d,0)
        if self.window.errors:raise PermissionError("private X server error")

    def _current(self):
        w=self.window
        return (not self.closed and not w.closed and not w.retired and self.board.port is self.turn
                and self.turn.available() and w.sample()==self.witness)

    def _drain(self, *, probe=False, motion=False):
        w=self.window
        markers=[]
        # No unbounded event drain; stale/ambiguous bursts retire the source.
        for _ in range(16):
            if not w.pending(self.d):break
            raw=_WindowEvent()
            w.next(self.d,C.byref(raw))
            e=_Event.from_buffer_copy(raw)
            if e.type==28 and probe:
                p=e.property
                if (p.window!=w.target or p.atom!=self.atom or p.send_event or
                        p.state!=0 or p.display!=self.d):raise ValueError("foreign clock marker")
                markers.append(p.time)
            elif e.type==6 and motion:
                m=e.motion
                if (m.window!=w.target or m.root!=w.root or m.subwindow!=0 or m.send_event
                        or m.display!=self.d or m.same_screen!=1 or m.is_hint!=b"\0" or m.state
                        or not 0<=m.x<self.board.surface.width or not 0<=m.y<self.board.surface.height):
                    raise ValueError("not the same native pointer source")
                self._motions.append((m.time,m.x,m.y))
            else:
                # FocusOut, Leave, configure, destroy, unrelated markers,
                # unsampled motion etc. No leave-return revival.
                raise ValueError("private source became uncertain")
        if w.pending(self.d):raise ValueError("private source backlog")
        if probe:
            if len(markers)!=1:raise ValueError("unsampled or ambiguous source clock")
            return markers[0]
        return None

    def _probe(self, *, motion):
        # A new property only on the existing own QA XID generates a real
        # PropertyNotify timestamp on the same X server as MotionNotify.
        # Bracket that actual round trip with host monotonic samples.
        byte=C.c_ubyte(1)
        lo=monotonic_ns()
        self.change(self.d,self.window.target,self.atom,31,8,0,C.byref(byte),1)
        self._sync()
        tick=self._drain(probe=True,motion=motion)
        hi=monotonic_ns()
        if not self.clock.mark(tick,Bounds(lo,hi)):
            raise ValueError("source clock not bounded")

    def begin(self):
        """Open a bounded observation slice. No source creation or input."""
        with self.window.lock:
            try:
                if self.ticket is not None or not self._current():raise ValueError
                self._sync()
                self._drain()  # no motion before the actual opening probe
                self._motions=[]
                self._probe(motion=False)
                self.deadline=monotonic_ns()+65_000_000
                self.ticket=object()
                return self.ticket
            except Exception:
                self.close()
                return None

    def finish(self,ticket):
        with self.window.lock:
            try:
                if ticket is None or ticket is not self.ticket or monotonic_ns()>=self.deadline or not self._current():
                    raise ValueError
                self._probe(motion=True)
                if not self._current():raise ValueError
                # Consume any native loss/late motion accumulated during the
                # independent window witness; do not silently drop it.
                self._sync()
                self._drain()
                if len(self._motions)>1:raise ValueError("ambiguous native motion burst")
                if self._motions:
                    raw,x,y=self._motions[0]
                    value=self.clock.inside(raw)
                    if value is None or not self.board.pointer(self.window,value,x,y):
                        raise ValueError("native motion was not certainly bracketed")
                self.ticket=None
                self._motions=[]
                return True
            except Exception:
                self.close()
                return False

    def finish_collection(self):
        """Normal end of the *point observation* only; never a new grant.

        Caller seals an explicitly confirmed local pair while the original
        turn is still live. Preserve our actual own-window incarnation for
        a separately authorized fresh observation/input; no pointer capture
        or readback from this old connection after closure.
        """
        with self.window.lock:
            try:
                if self.ticket is not None or not self._current():
                    raise ValueError("point source not quiescent")
                self._sync()
                self._drain()
                d,self.d=self.d,None  # do not retry an uncertain close
                self.window.close_display(d)
                self.closed=True
                return True
            except Exception:
                # On earlier validation failure also close the still-open
                # separate event connection. No continuity on any failure.
                try:self.close()
                except Exception:pass
                self.board.retire()
                return False

    def close(self):
        with self.window.lock:
            if self.closed:return
            self.closed=True
            self.ticket=None
            self._motions=[]
            self.board.retire()
            if self.d:
                self.window.close_display(self.d)
                self.d=None
