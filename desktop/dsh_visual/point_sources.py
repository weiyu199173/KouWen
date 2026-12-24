"""Private, one-turn test-window observation. No device opener, public event route,
model, system input, audio playback, screenshot command or persistent storage.
"""
from collections import deque
from itertools import count
import io
import math
from threading import Event,RLock
import time

from PIL import Image,ImageDraw
from desktop.control.loop import Frame
from desktop.control.readback import HOST_MONOTONIC
from desktop.voice.mic import Capture,TimedFrame
from .reference_evidence import Bounds,ReferenceWindow


class ClockMap:
    """Bound a source timestamp between two *sampled* values of the same
    monotonic clock. No universal offset, extrapolation or receipt timestamps."""
    def __init__(self):self.marks=deque(maxlen=128)
    @staticmethod
    def _valid_sample(value,bounds):
        try:
            return (type(value) in (int,float) and math.isfinite(value) and
                    type(bounds) is Bounds and bounds.domain==HOST_MONOTONIC and
                    type(bounds.lo) is int and type(bounds.hi) is int and
                    0<=bounds.lo<=bounds.hi<=time.monotonic_ns())
        except OverflowError:return False
    def add(self,value,bounds):
        if (not self._valid_sample(value,bounds) or
                self.marks and (value<=self.marks[-1][0] or bounds.lo<self.marks[-1][1].hi)):
            return False
        self.marks.append((value,bounds))
        return True
    def bound(self,value):
        # Original BoardSource/SourceTick32 route; the native X11 adapter
        # separately requires strict inside-ticks. No behavior expansion.
        before=next((b for v,b in reversed(self.marks) if v<=value),None)
        after=next((b for v,b in self.marks if v>=value),None)
        if before and after and 0<=after.hi-before.lo<=120_000_000:
            return Bounds(before.lo,after.hi)
    def strict_bound(self,value):
        """Audio support needs two strictly ordered real stream-clock probes.

        A value equal to a reading can occupy a plateau/quantization interval.
        Do not fabricate zero-width timing or substitute callback arrival.
        Keep the existing maximum 120ms observation bracket.
        """
        try:
            if type(value) not in (int,float) or not math.isfinite(value):return None
        except OverflowError:return None
        before=next((b for v,b in reversed(self.marks) if v<value),None)
        after=next((b for v,b in self.marks if v>value),None)
        if before and after and 0<=after.hi-before.lo<=120_000_000:
            return Bounds(before.lo,after.hi)


class BoardSource:
    """Owned, pre-existing *test content*, never an OS pointer or screen grant.
    The registered document/window owner supplies event timestamps and clock
    probes for that exact document. Replace the instance on reload/resize."""
    def __init__(self,surface,*,owner):
        surface.witness()
        if owner is None:raise ValueError("missing concrete test-window incarnation")
        self._owner=owner;self._pointer_attached=False
        self.surface=surface
        self.clock=ClockMap()
        self.port=None;self.alive=True
    def owns(self,owner):return self.alive and owner is self._owner
    def claim_pointer(self,owner):
        if not self.owns(owner) or self._pointer_attached:return False
        self._pointer_attached=True
        return True
    def clock_sample(self,owner,seconds,bounds):
        return self.owns(owner) and self.clock.add(seconds,bounds)
    def pointer(self,owner,seconds,x,y):
        p=self.port
        if not self.owns(owner) or p is None:return False
        b=self.clock.bound(seconds)
        return bool(b and p.pointer(self,b,x,y))
    def observed(self,owner,frame,span):
        p=self.port
        return self.owns(owner) and p is not None and p.frame(self,frame,span)
    def retire(self):
        self.alive=False
        p=self.port
        if p:p.close()
        self.port=None
        self.clock.marks.clear()


class PointSlot:
    """Host configuration, not page data. An empty slot cannot open a source."""
    def __init__(self):self.feed=None
    def install(self,feed):
        if type(feed) is not PointFeed:raise ValueError('preauthorised feed required')
        self.clear()
        self.feed=feed
    def clear(self):
        old=self.feed
        self.feed=None
        if old and old.board.port:old.board.port.close()


_capture_ids=count(1)
_utterance_ids=count(1)
class PointFeed:
    """Provisioned solely by a trusted local source owner for one existing task.
    Capture was opened independently, armed for pointing, and already has a
    reader. Application must not prepare/arm it as a result of a page request."""
    def __init__(self,app,task,board,capture,scope):
        if (type(board) is not BoardSource or type(capture) is not Capture or
            not capture.point_scope_is_live(scope)):
            raise ValueError('a separate active pointing capture and known board are required')
        self.app,self.task,self.board=app,task,board
        self.capture,self.scope=capture,scope
        self.used=False;self.capture_id=next(_capture_ids)
    def matches(self,app,task):
        return (self.app is app and self.task is task and self.board.alive and self.capture.point_scope_is_live(self.scope))
    def resolve_utterance(self,scope,utterance,disposition):
        # Called only by the owner of the separately approved local voice
        # pipeline AFTER its control/Stop/correction routing. Never from HTTP
        # or a model. An undecoded voice, VAD alone or early reply cannot opt in.
        p=self.board.port
        return (p is not None and p.feed is self and
                p.resolve(scope,utterance,disposition))
    def begin(self,app,task,live,present):
        if self.used or not self.matches(app,task) or not live():return None
        self.used=True
        turn=PointTurn(self,live,present)
        if not self.capture.observe_point(self.scope,turn):return None
        self.board.port=turn
        return turn


class PointTurn:
    def __init__(self,feed,live,present):
        self.feed=feed;self.live=live;self.present=present
        self.window=ReferenceWindow(feed.task,feed.board.surface,live=live)
        self.clock=ClockMap();self.lock=RLock();self.done=Event()
        self.images={};self.closed=False;self.first=self.last=None
        self._first_support=self._last_support=None
        self._clock_reject=None;self._last_probe_hi=None
        self.voiced=0;self.quiet=0;self.ended=False;self.utterance=None;self.verdict=None
        self._pair_review=None;self._pair_review_issued=False
    def available(self):
        return (not self.closed and self._clock_reject is None and self.live() and
                self.feed.matches(self.feed.app,self.feed.task))
    def close(self):
        with self.lock:
            self.closed=True;self.done.set()
            self.window.close();self.images.clear();self.clock.marks.clear()
            review=self._pair_review;self._pair_review=None
            self.first=self.last=None
            self._first_support=self._last_support=None;self._last_probe_hi=None
            if self.feed.board.port is self:self.feed.board.port=None
            self.feed.capture.forget_point(self)
        if review is not None:review.close()
    def clock_rejection(self):
        """Fixed local reason only; no original audio/clock values."""
        with self.lock:return self._clock_reject
    def _refresh_audio_bounds(self):
        # Keep the already-bracketed onset across the bounded mark ring.
        # The latest voiced end must use its own support value, never the
        # preceding frame's bound. A later real probe can resolve equality.
        if self.first is None and self._first_support is not None:
            self.first=self.clock.strict_bound(self._first_support)
        if self.last is None and self._last_support is not None:
            self.last=self.clock.strict_bound(self._last_support)
    def anchor(self,scope,value,lo,hi):
        if scope is not self.feed.scope or not self.available():return False
        rejected=False
        with self.lock:
            if self.closed or self._clock_reject is not None:return False
            b=Bounds(lo,hi)
            previous=self.clock.marks[-1] if self.clock.marks else None
            if (not self.clock._valid_sample(value,b) or value<=0 or
                    self._last_probe_hi is not None and lo<self._last_probe_hi):
                self._clock_reject="audio_anchor_invalid"
            elif previous and value<previous[0]:
                self._clock_reject="audio_clock_regressed"
            elif previous and value==previous[0]:
                # Benign repeated numeric reading only. It supplies no strict
                # before/after bound and cannot refresh the old sample.
                # Still retain host-order metadata for the next probe.
                self._last_probe_hi=hi
                return True
            elif not self.clock.add(value,b):
                self._clock_reject="audio_anchor_invalid"
            else:
                self._last_probe_hi=hi
                self._refresh_audio_bounds()
                return True
            rejected=self._clock_reject is not None
        if rejected:self.close()
        return False
    def audio(self,scope,frame,loud):
        from desktop.voice.controller import MIN_VOICED,SILENT_END
        if (scope is not self.feed.scope or type(frame) is not TimedFrame or frame.scope is not scope
                or type(loud) is not bool or not self.available()):return
        with self.lock:
            if self.closed or self._clock_reject is not None or self.ended:return
            if loud:
                if not self.voiced:
                    self._first_support=frame.support_start_s;self.utterance=next(_utterance_ids)
                self._last_support=frame.support_end_s
                self.last=None
                self._refresh_audio_bounds()
                self.voiced+=1;self.quiet=0
            elif self.voiced:
                self.quiet+=1
                if self.quiet>=SILENT_END:
                    self.ended=True
                    self._refresh_audio_bounds()
                    first=self.first;last=self.last
                    if self.voiced>=MIN_VOICED and (first is None or last is None):
                        self._clock_reject="audio_strict_bracket_missing"
                    if (self.voiced<MIN_VOICED or not first or not last or
                        not self.window.speech(self.window.origin,self.feed.capture_id,self.utterance,first,last)):
                        self.done.set()
                    else:self._check()
    def resolve(self,scope,utterance,disposition):
        if (scope is not self.feed.scope or type(utterance) is not int or
            disposition not in ('read_only_reference','control_or_ambiguous') or not self.available()):return False
        with self.lock:
            if self.closed or self._clock_reject is not None or utterance!=self.utterance:return False
            if disposition=='control_or_ambiguous':
                self.verdict='refused';self.done.set();return True
            if not self.ended or self.verdict is not None:return False
            self.verdict='read_only_reference'
            self._check()
            return True
    def pointer(self,board,span,x,y):
        return (board is self.feed.board and self.available() and
                self.window.pointer(self.window.origin,span,x,y))
    def frame(self,board,frame,span):
        surface=self.feed.board.surface
        if (board is not self.feed.board or type(frame) is not Frame or type(span) is not Bounds or
            frame.focus!=surface.focus or frame.clock_domain!=HOST_MONOTONIC or
            frame.target_scope!=surface.witness() or
            (frame.width,frame.height)!=(surface.width,surface.height) or
            type(frame.png) is not bytes or len(frame.png)>4_000_000 or not self.available() or
            not self.present() or not self.available()):return False
        if (type(frame.captured) not in (float,int) or not math.isfinite(frame.captured)
            or not span.lo-2<=round(frame.captured*1e9)<=span.hi+2):return False
        # Only a previously captured owned board frame; never access OS pixels.
        try:
            with Image.open(io.BytesIO(frame.png),formats=('PNG',)) as im:
                if im.size!=(frame.width,frame.height) or im.n_frames!=1 or im.width*im.height>2_000_000:return False
                im.thumbnail((240,160))
                clean=im.convert('RGB')
        except (OSError,ValueError):
            return False
        with self.lock:
            if self.closed or self._clock_reject is not None or not self.window.frame(self.window.origin,span,(frame.width,frame.height)):return False
            if len(self.images)>=4:self.images.pop(next(iter(self.images)))
            self.images[self.window.ordinal]=(span,clean)
            review=self._pair_review;self._pair_review=None
            self._check()
        # A separately arriving newer frame invalidates any reviewed pair
        # without waiting for a page poll. No review starts another capture.
        if review is not None:review.close()
        return True
    def _check(self):
        if self.ended and self.verdict=='read_only_reference' and self.window.view(self.window.origin,self.feed.capture_id,self.utterance).current is not None:
            self.done.set()
    def _point_pair(self):
        # Shared LOCAL selection. No new acquisition, bytes from HTTP or model
        # choice. Return the exact two already-rendered thumbnails with roles.
        if not self.available():return None
        v=self.window.view(self.window.origin,self.feed.capture_id,self.utterance)
        with self.lock:
            if self.closed or self._clock_reject is not None or self.verdict!='read_only_reference' or v.status!='associated' or len(v.candidates)!=1:return None
            first=self.images.get(v.candidates[0]);second=self.images.get(v.current)
            if first is None or second is None:return None
            span,old=first;_,new=second
            if not (v.trajectory[0][0].hi <= span.lo and span.hi <= v.trajectory[-1][0].lo):
                return None  # pointing samples must bracket the candidate, not just the sentence
            # Ambiguous motion across the board isn't a reliable pointing target.
            xy=[p[1:] for p in v.trajectory]
            w,h=self.feed.board.surface.width,self.feed.board.surface.height
            if (max(x for x,y in xy)-min(x for x,y in xy)>max(3,w*.07) or
                max(y for x,y in xy)-min(y for x,y in xy)>max(3,h*.07)):return None
            # Draw the bounded observed pointer on THEN only. Never derive an action.
            old=old.copy();x,y=xy[-1];x=x*old.width//w;y=y*old.height//h
            ImageDraw.Draw(old).ellipse((x-4,y-4,x+4,y+4),outline='#d4371e',width=2)
            new=new.copy()
        # A newer capture or changed source must not leave a stale pair.
        if not self.available() or self.window.view(self.window.origin,self.feed.capture_id,self.utterance)!=v:return None
        return v,old,new

    def result(self):
        # Original local composite is unchanged; neither task success nor grant.
        pair=self._point_pair()
        if pair is None:return None
        _,old,new=pair
        sheet=Image.new('RGB',(old.width+new.width+2,max(old.height,new.height)),'white')
        sheet.paste(old);sheet.paste(new,(old.width+2,0))
        out=io.BytesIO();sheet.save(out,'PNG')
        return out.getvalue()

    def begin_pair_review(self,task,page,deadline,owns):
        # Trusted original private Host may create ONE local review while this
        # SAME point scope is live. No production new mode/transport connected.
        # The caller supplies its existing scope deadline and ownership challenge.
        from .point_pair_review import PointPairReview
        with self.lock:
            if self.closed or self._clock_reject is not None or self._pair_review_issued:return None
            self._pair_review_issued=True
        try:review=PointPairReview(self,task,page,deadline,owns)
        except (ValueError,PermissionError):return None
        with self.lock:
            if self.closed or self._clock_reject is not None or self.window.ordinal!=review.current_ordinal:
                review.close();return None
            self._pair_review=review
        return review
