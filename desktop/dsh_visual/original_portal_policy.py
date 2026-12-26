"""The explicitly selected, unmasked original Freefall Portal desktop.

No GNOME Shell policy/consent, window identity, fake focus, or app-launch/
drawing authority. The desktop is exactly the system-selected native stream.
Native protocol 2 independently checks the actual final source/crop and
Portal ownership at the write boundary; this is its local source witness.
"""
from dataclasses import dataclass
from io import BytesIO
import threading
import time

from PIL import Image,ImageChops,ImageStat

from .desktop_policy import canonical_pointer_command
from .freefall_native import NativeFrame,NativeFreefallWorker,NativeReviewScope,NativeUnavailable
from desktop.native.linux_qa_pointer_release import QAPointerRelease


def _yes(check):
    try:return check() is True
    except Exception:return False


@dataclass(frozen=True,repr=False)
class PortalObservation:
    # Actual bound worker/seat identity, not a claimed Shell policy.
    _policy:object
    _task:tuple
    serial:int
    ordinal:int
    pts_ns:int
    sampled_ns:int
    monitor:tuple
    width:int
    height:int

    def current(self):
        return self._policy.witness_current(self)


def portal_regions(command,frame):
    parts=command.split() if type(command) is str else []
    if parts and parts[0] in ('press','type'):
        # The user explicitly authorized the whole chosen desktop; RemoteDesktop
        # sends keyboard events to its actual current seat. No Window/focus
        # assertion is available. The entire current screen is the target.
        return (((0,0,frame.width,frame.height),),'none') if len(parts)>1 else (None,'keyboard_syntax_invalid')
    canonical=canonical_pointer_command(command)
    if canonical is None:return None,'pointer_syntax_invalid' if parts else 'action_kind_unsupported'
    parts=canonical.split()
    points=(tuple(map(int,parts[1:3])),tuple(map(int,parts[3:5]))) if parts[0]=='drag' else (tuple(map(int,parts[1:3])),)
    if any(not (0<=x<frame.width and 0<=y<frame.height) for x,y in points):return None,'pointer_outside_observation'
    # The actual reviewed target (including the drag path), not a token
    # pixel or invented rectangle. Native Rust checks the same region again.
    xs,ys=zip(*points)
    return ((max(0,min(xs)-28),max(0,min(ys)-28),min(frame.width,max(xs)+29),min(frame.height,max(ys)+29)),),'none'


def _source(witness,frame):
    return (type(witness) is PortalObservation and type(frame) is NativeFrame
            and (witness.serial,witness.monitor,witness.width,witness.height)==
                (frame.serial,tuple(frame.geometry),frame.width,frame.height))


class OriginalPortalPolicy:
    def __init__(self):
        self._worker=self._guard=self._identity=self._configured=None
        self._closed=threading.Event()
        self._review_reason='none'

    def attach(self,worker,guard,identity,configured):
        # Only the real worker *after* its actual Portal Open response; no
        # caller-provided Boolean can substitute for this live original grant.
        if (self._worker is not None or self._closed.is_set() or type(worker) is not NativeFreefallWorker
                or type(guard) is not QAPointerRelease or identity is None or not callable(configured)):
            return False
        self._worker,self._guard,self._identity,self._configured=worker,guard,identity,configured
        return self._grant_current()

    def _grant_current(self):
        w=self._worker
        return bool(not self._closed.is_set() and w is not None and w._opened is True
                    and w._release is None and w.alive() and self._guard.current(self._identity)
                    and _yes(self._configured))

    def withdrawn(self):
        # Before Open nothing is granted, but the ordinary setup watcher can
        # still stop the real pending Portal picker. After Open, lost physical
        # authority retires the exact peer.
        return self._closed.is_set() or self._worker is not None and not self._grant_current()

    def begin_task(self):
        return self._grant_current() and self._worker._task is not None

    def close(self):
        self._closed.set()
        try:
            from .freefall_draw_adapter import PortalFreefallDrawing
            PortalFreefallDrawing.close_permission(self)
        except Exception:pass  # Optional presentation cannot falsify actual native release.
        return True  # no Shell connection or physical input to release here

    def witness_current(self,witness):
        w=self._worker
        return bool(type(witness) is PortalObservation and witness._policy is self
                    and self._grant_current() and w._task==witness._task
                    and (w._serial,w._geometry)==(witness.serial,witness.monitor))

    def observe(self,frame):
        w=self._worker
        if not self.begin_task() or type(frame) is not NativeFrame or frame is not w._last_frame:
            raise NativeUnavailable('original Portal observation is not current')
        now=time.monotonic_ns()
        if ((w._serial,w._geometry)!=(frame.serial,tuple(frame.geometry))
                or not 0<frame.pts_ns<=now or len(frame.rgb)!=frame.width*frame.height*3):
            raise NativeUnavailable('original Portal source is not current')
        witness=PortalObservation(self,w._task,frame.serial,frame.ordinal,frame.pts_ns,now,
                                  tuple(frame.geometry),frame.width,frame.height)
        out=BytesIO();Image.frombytes('RGB',(frame.width,frame.height),frame.rgb).save(out,format='PNG')
        if not witness.current():raise NativeUnavailable('original Portal source retired')
        return witness,out.getvalue()

    def review_reason(self):return self._review_reason

    def admit(self,old,new,command,prior):
        return self.admit_original(old,new,command,prior,prior)

    def admit_original(self,original,new,command,prior,bridge):
        self._review_reason='review_frame_unavailable'
        if (not self.witness_current(prior) or not self.witness_current(bridge)
                or not _source(prior,original) or not _source(bridge,new)
                or (original.ordinal,original.pts_ns)!=(prior.ordinal,prior.pts_ns)
                or new.ordinal<bridge.ordinal or new.pts_ns<bridge.pts_ns
                or new.pts_ns>time.monotonic_ns()):
            return False
        boxes,reason=portal_regions(command,new)
        self._review_reason=reason
        if not boxes:return False
        # Reuse original target-local pixel comparison against the exact
        # mapped original observation, then the native worker independently
        # compares the actual reviewed and final target before physical write.
        a,b=(Image.frombytes('RGB',(f.width,f.height),f.rgb) for f in (original,new))
        for box in boxes:
            x,y=(im.crop(box).convert('L').resize((32,32)) for im in (a,b))
            if ImageStat.Stat(ImageChops.difference(x,y)).mean[0]>14:
                self._review_reason='review_target_changed';return False
        return self.witness_current(bridge)

    def native_scope_proof(self,frame,command,prior,current):
        if not self.witness_current(prior) or not _source(prior,frame) or not _yes(current):return None
        boxes,_=portal_regions(command,frame)
        if not boxes:return None
        def confirm(pts):
            # Actual local liveness/source sampling timestamp. The legacy
            # protocol field is named policy_sampled_ns; this is not a claimed
            # Shell sample. Rust checks its actual producer stamp/region match,
            # exact original Portal owner and stopped state independently.
            if not _yes(current) or not prior.current():return None
            now=time.monotonic_ns()
            if type(pts) is not int or not frame.pts_ns<=pts<=now:return None
            return now if prior.current() and _yes(current) else None
        return NativeReviewScope(frame.serial,frame.ordinal,frame.pts_ns,boxes,confirm)
