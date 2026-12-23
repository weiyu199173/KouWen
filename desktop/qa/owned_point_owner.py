"""One already approved local point source for the exact private QA window.

In-process only. No device opener, HTTP event source, network, target selection,
input or second pixel source. Host privately grants and displays the point
pair. New input requires its own approval and fresh action frame.
"""
from dataclasses import dataclass, field
from threading import Event, Lock
from time import monotonic_ns

from desktop.dsh_visual.point_sources import BoardSource, PointFeed, PointTurn
from desktop.dsh_visual.point_voice import PointSpeechReader, PointSpeechDraft
from desktop.dsh_visual.point_pair_review import LocalPairConfirmation
from desktop.dsh_visual.reference_evidence import Bounds
from desktop.voice.local_asr import LocalASR
from desktop.voice.mic import Capture
from .owned_window_readback import OwnedBoundary
from .owned_xvfb_window import Window
from .owned_x11_point_clock import OwnedX11Pointer


@dataclass(frozen=True, eq=False, slots=True)
class SourceWitness:
    """Opaque local provenance, not an approval, pixel or action receipt."""
    task_id: str
    revision: int
    capture_id: int
    utterance: int
    origin: object = field(repr=False)
    turn: object = field(repr=False)
    board: object = field(repr=False)
    scope: object = field(repr=False)
    surface: object = field(repr=False)
    draft: PointSpeechDraft = field(repr=False)


class OwnedPointOwner:
    # Fresh native witness is a veto only; not a page challenge or grant.
    MAX_NATIVE_AGE_NS=120_000_000

    def __init__(self,boundary,*,app,task,capture,scope,asr,owner_current):
        if (type(boundary) is not OwnedBoundary or type(boundary.native) is not Window
                or type(capture) is not Capture or type(asr) is not LocalASR
                or asr._decoder is None or not callable(owner_current)
                or owner_current() is not True):
            raise ValueError("already authorized point source and prewarmed recognizer required")
        self.boundary,self.native=boundary,boundary.native
        self.app,self.task,self.capture,self.scope=app,task,capture,scope
        self.task_id,self.revision=task.task_id,task.revision
        self.asr,self.owner_current=asr,owner_current
        self.screen=boundary.open()
        self.board=BoardSource(boundary.initial.surface,owner=self.native)
        self.feed=PointFeed(app,task,self.board,capture,scope)
        self.turn=self.reader=self.pointer=None
        self._last=0
        self._stopped=Event()
        self._audio,self._visual,self._frame,self._release_lock=Lock(),Lock(),Lock(),Lock()
        self._ticket=None
        self._witness=None
        self._finished=False
        self._release=None

    def _identity(self):
        return (self.feed.app is self.app and self.feed.task is self.task
                and self.task.task_id==self.task_id and self.task.revision==self.revision
                and self.feed.board is self.board and self.feed.capture is self.capture
                and self.feed.scope is self.scope and self.boundary.native is self.native
                and self.board.owns(self.native) and not self.boundary.retired
                and not self.native.closed and not self.native.retired
                and self.board.surface==self.boundary.initial.surface)

    def current(self):
        """Nonblocking source/consent veto; NEVER a fresh page challenge."""
        try:
            return (not self._stopped.is_set() and self._identity()
                    and self.turn is not None and self.board.port is self.turn
                    and self.turn.feed is self.feed and self.turn.available()
                    and self.owner_current() is True
                    and 0<=monotonic_ns()-self._last<=self.MAX_NATIVE_AGE_NS)
        except Exception:
            return False

    def attach(self):
        """Only AFTER the original Host created the exact PointFeed port."""
        if self.turn is not None or self._stopped.is_set():return False
        try:
            turn=self.board.port
            if (not self._identity() or type(turn) is not PointTurn or turn.feed is not self.feed
                    or self.owner_current() is not True or not turn.available()):raise ValueError
            self.turn=turn
            self.pointer=OwnedX11Pointer(self.native,self.board)
            self._last=monotonic_ns()
            self.reader=PointSpeechReader(turn,self.asr,source_current=self.current)
            if not self.current():raise ValueError
            return True
        except Exception:
            self.cancel()
            return False

    def audio_step(self,timeout=.03):
        # Independent of slow page/image challenge and native source clock.
        if self.reader is None or not self._audio.acquire(blocking=False):return None
        try:
            draft=self.reader.step(timeout)
            if self.reader.retired() or not self.current():
                self.cancel();return None
            return draft
        finally:
            self._audio.release()

    def pointer_begin(self):
        if self.pointer is None or not self._visual.acquire(blocking=False):return None
        try:
            if not self.current():raise ValueError
            ticket=self.pointer.begin()
            if ticket is None:raise ValueError
            self._last=monotonic_ns()
            self._ticket=ticket
            return ticket
        except Exception:
            self._visual.release();self.cancel();return None

    def pointer_finish(self,ticket):
        if ticket is None or ticket is not self._ticket:
            self.cancel();return False
        try:
            if not self.current() or not self.pointer.finish(ticket):raise ValueError
            self._last=monotonic_ns()
            return True
        except Exception:
            self.cancel();return False
        finally:
            self._ticket=None;self._visual.release()

    def observe_frame(self):
        """Original same-window pixels, never a held action frame."""
        if self.turn is None or not self._frame.acquire(blocking=False):return False
        try:
            if not self._visual.acquire(blocking=False):return False
            try:
                if not self.current():raise ValueError
                lo=monotonic_ns()
                frame=self.screen._capture(active=self.current,expected=self.board.surface)
                hi=monotonic_ns()
                if frame is None or frame.target_scope!=self.board.surface.witness():raise ValueError
                self._last=hi
            finally:
                self._visual.release()
            # Original frame path challenges the private page. Never block
            # the audio reader or source-clock worker while waiting for it.
            if not self.board.observed(self.native,frame,Bounds(lo,hi)) or not self.current():raise ValueError
            return True
        except Exception:
            self.cancel();return False
        finally:
            self._frame.release()

    def resolve(self,draft,disposition,*,owner_current):
        """Exact local owner route, never infer intent from recognized text."""
        if self.reader is None or not self._audio.acquire(blocking=False):
            self.cancel();return False
        try:
            if (self._witness is not None or not self.current()
                    or not self.reader.resolve(draft,disposition,owner_current=owner_current)):
                self.cancel();return False
            self._witness=SourceWitness(self.task_id,self.revision,self.feed.capture_id,
                draft.utterance,draft.origin,self.turn,self.board,self.scope,self.board.surface,draft)
            if not self.current():self.cancel();return False
            return True
        finally:
            self._audio.release()

    def source_witness(self):
        if self.current() and self.reader is not None and not self.reader.retired():return self._witness

    def finish(self,witness,*,confirmation):
        """End original point capture after actual explicit local pair confirmation.

        Outside Host lock, with source workers quiescent. Unknown device release,
        changed source or unresolved speech cannot yield continuity. Does not
        close the actual owned test window.
        """
        locks=[]
        try:
            for lock in (self._audio,self._frame,self._visual):
                if not lock.acquire(blocking=False):raise ValueError
                locks.append(lock)
            if (witness is None or witness is not self.source_witness() or self._ticket is not None
                    or type(confirmation) is not LocalPairConfirmation
                    or confirmation.origin is not witness.origin or confirmation.task_id!=self.task_id
                    or confirmation.revision!=self.revision):raise ValueError
            review=self.turn._pair_review
            # Inspect the actual existing local confirmation, not a forged DTO.
            # This method performs no additional private-page challenge.
            if review is None or review.confirmation(self.task,review.page)!=confirmation:raise ValueError
            if not self.reader._drain_quiet() or not self.current():raise ValueError
            if not self.pointer.finish_collection():raise ValueError
            self._last=monotonic_ns()
            if not self.current() or not self.reader._drain_quiet():raise ValueError
            self.capture.seal_timed(self.scope,require_empty=True)
            self._stopped.set()
            self.reader.cancel()
            self.screen.close()
            if (not self._release_capture() or self.capture._fault is not None
                    or self.capture._timed_fault or not self._identity()
                    or self.board.port is not None):raise ValueError
            self._finished=True
            return True
        except Exception:
            self.cancel()
            self._release_capture()
            return False
        finally:
            for lock in reversed(locks):lock.release()

    def window_current(self,witness,*,current):
        """Same-window identity veto for a separately admitted new scope."""
        try:
            if (not self._finished or self._release is not True or witness is not self._witness
                    or not self._identity() or not callable(current) or current() is not True
                    or self.boundary.surface()!=witness.surface or current() is not True):raise ValueError
            return self._identity()
        except Exception:
            self.board.retire();return False

    def cancel(self):
        # Immediate veto before native/reader teardown; no restart/fallback.
        self._stopped.set();self._finished=False
        self.capture.request_stop()
        if self.reader is not None:self.reader.cancel()
        self.board.retire()
        try:
            if self.pointer is not None:self.pointer.close()
        except Exception:
            # Never revive a losing source or stop attempting microphone release.
            self.board.retire()
        finally:
            self.screen.close()

    def _release_capture(self):
        with self._release_lock:
            if self._release is not None:return self._release
            try:
                self.capture.close()
                self._release=True
            except Exception:
                self._release=False
            return self._release

    def close(self):
        """Final retirement; device release is separate from current/Stop."""
        self.cancel()
        return self._release_capture()
