"""Test-only consumer of original visual-claim and mocked Capture facts.

Never a real parent grant or production initializer. This module deliberately
depends on repository test doubles. It cannot start any speech source, open
an actual window, send a model request or inject input. Real Host wiring must
use separately authorized native owner/voice facts and action transactions.
"""
import math
import threading
import time
from unittest.mock import Mock

from desktop.assistant import visual_progress
from desktop.dsh_visual.native import ForegroundScreen
from desktop.dsh_visual.pet_scope import BoundScreen, Scope, live_locked
from desktop.host import Host
from desktop.native.muted_status_strip import ResumeMicrophone
from desktop.native.takeover_controls import TakeoverAction
from desktop.native.takeover_scope_projection import ControlParentView, TakeoverScopeProjection
from desktop.test_dsh_delegation_flow import Gateway
from desktop.voice.continuous import ContinuousSpeechSource
from desktop.voice.mic import Capture
from desktop.voice.test_mic import PortAudio


class FixtureControlParentOwner:
    """One explicitly synthetic parent, one original operation.

    No production caller. The parent token is TEST ONLY. Existing original
    SQLite/Scope and actual scripted PortAudio/Capture facts are consumed,
    rather than assigning a parent view per scenario. The source's private
    internals are checked solely to bar real drivers in this test seam.
    """
    def __init__(self,host,lane,attempt,scope,screen,*,source,token,deadline,
                 visual_current,visual_closed,fixture_only=False):
        if (fixture_only is not True or type(host) is not Host or type(host.dsh) is not Gateway
                or host._continuous_voice is not None or type(scope) is not Scope
                or type(screen) is not BoundScreen or type(screen.raw) is not ForegroundScreen
                or not isinstance(screen.raw.backend,Mock)
                or not isinstance(getattr(scope.destination,"model",None),Mock)
                or not callable(visual_current) or not callable(visual_closed)
                or type(deadline) not in (int,float) or not math.isfinite(deadline)
                or not time.monotonic()<deadline<=scope.active_until):
            raise PermissionError("explicit isolated speech/visual test fixture required")
        self._host,self._lane,self._attempt,self._scope,self._screen=host,lane,attempt,scope,screen
        self._app,self._selection,self._task=attempt.app,attempt.selection,attempt.task
        self._surface,self._fence=scope.surface,screen.effect_gate
        self._scope_limit,self._deadline=scope.active_until,deadline
        self._visual_current,self._visual_closed=visual_current,visual_closed
        self._lock=threading.RLock()
        self._owner,self._display_owner=object(),object()  # deliberately not a user grant
        self._source,self._token=source,token
        if not self._mock_source_current(source,token):
            raise PermissionError("exact already-open scripted timed source required")
        self._authorized=True
        self._mute_requested=False
        self._resume_ticket=None
        self._resume_kind=None
        self._stop_confirmed=False
        self._version=0;self._last=None
        stamp=self._claim()
        if (stamp is None or stamp.view.outcome not in visual_progress._LIVE
                or not self._matches(stamp,active=True)):
            raise PermissionError("original linked visual claim required")
        self._claim_key=(stamp.view.run,stamp.view.serial)
        self.projection=TakeoverScopeProjection(host,lane,attempt,scope,screen,
            read_parent=self.read_parent,source_current=visual_current,source_closed=visual_closed)

    def _mock_source_current(self,source,token):
        # No device import or begin call; only check this already-open
        # original source. Refuse a real driver, untimed/chat-only or old token.
        if type(source) is not ContinuousSpeechSource or source.read_mode!="timed":
            return False
        with source._cond:
            capture=source._capture
            return (type(capture) is Capture and type(capture._stream) is PortAudio
                    and source._deadline==self._deadline and source.current(token) is True)

    def _claim(self):
        stamp=visual_progress.witness(self._app,self._app.path,project=self._task.project)
        if (stamp.view is None or stamp.view.link!=(self._task.task_id,self._task.revision,self._task.project)
                or hasattr(self,"_claim_key") and (stamp.view.run,stamp.view.serial)!=self._claim_key):
            return None
        return stamp

    def _matches(self,stamp,*,active):
        return (callable(getattr(self._fence,"matches_linked_stamp",None))
                and self._fence.matches_linked_stamp(self._app,self._task,stamp,active=active) is True)

    def _operation(self):
        h,a,s,lane=self._host,self._attempt,self._scope,self._lane
        if not self._authorized or time.monotonic()>=self._deadline:
            return None
        if not h.lock.acquire(blocking=False):return None
        try:
            if (h._closing or h.assistant is not self._app or h._visual_selection is not self._selection
                    or h._continuous_voice is not None or h._dsh_task is not None and h._dsh_task is not self._task
                    or self._screen.effect_gate is not self._fence or s.active_until!=self._scope_limit):
                return None
            stamp=self._claim()
            if stamp is None:return None
            visual=(self._visual_current(),self._visual_closed())
            if (h._task_matches(self._task) and a.scope is s and a.started is True and a.status=="scoped"
                    and s.mode=="input" and s.used is True and not s.uncertain_input
                    and s.phase in ("accepted","step","observation") and live_locked(lane,h,a,s)
                    and visual[0] is True and visual[1] is False
                    and stamp.view.outcome in visual_progress._LIVE and self._matches(stamp,active=True)):
                return "active"
            if ((s.phase in ("finished","cancelled","disconnected","expired","unavailable")
                    or s.stop.is_set() or a.stop.is_set()) and visual[0] is False and visual[1] is True
                    and stamp.view.outcome in visual_progress._TERMINAL and self._matches(stamp,active=False)):
                return "ended"
            return None
        finally:h.lock.release()

    def _released(self):
        return (self._source.current(self._token) is False
                and self._source.reason=="temporary_mute"
                and self._source.join(0) is True and self._source.release_known is True)

    def _microphone(self):
        if self._mute_requested:
            if self._source.reason!="temporary_mute" or self._source.current(self._token) is not False:
                return None
            if self._source.join(0) is not True:
                return ("muting",None)
            if self._source.release_known is not True:
                return ("unknown",False if self._source.release_known is False else None)
            return ("resuming" if self._resume_ticket is not None else "muted",True)
        if self._source.reason is None and self._mock_source_current(self._source,self._token):
            return ("recording",False)
        return None  # unexpected source retirement cannot project live controls

    def read_parent(self):
        # Local fixture metadata only. No task/source action occurs on a read.
        if not self._lock.acquire(blocking=False):return None
        try:
            op=self._operation();mic=self._microphone()
            if op is None or mic is None:return None
            signature=(op,mic,self._token)
            if signature!=self._last:
                self._version+=1;self._last=signature
            return ControlParentView(self._owner,self._app,self._selection,self._display_owner,
                self._surface,self._task,self._scope,self._token,self._version,self._deadline,True,
                op=="active",self._task if op=="ended" else None,op=="ended",op=="active",*mic)
        except Exception:return None
        finally:self._lock.release()

    def temporary_mute(self,request):
        with self._lock:
            if (type(request) is not TakeoverAction or request.action!="temporary_mute"
                    or self._mute_requested or not self.projection.validates(request)):
                return False
            self._mute_requested=True
            if self._source.stop("temporary_mute") is True:return True
            self.withdraw_parent()  # no stale source can be restored on an unknown transition
            return False

    def begin_resume(self,request):
        with self._lock:
            if (not self._authorized or self._resume_ticket is not None or not self._mute_requested
                    or not self._released() or not self.projection.validates(request)
                    or not (type(request) is ResumeMicrophone or type(request) is TakeoverAction
                            and request.action=="resume_microphone")):
                return None
            self._resume_ticket=object()
            self._resume_kind="strip" if type(request) is ResumeMicrophone else "top"
            return self._resume_ticket  # request only; NEVER starts a source

    def accept_resume(self,ticket,source,token):
        with self._lock:
            if (not self._authorized or ticket is None or ticket is not self._resume_ticket
                    or not self._released() or source is self._source or token is self._token
                    or self._operation() is None or not self._mock_source_current(source,token)):
                return False
            # Revalidate the exact requesting presentation lifetime too. An
            # original retired top/strip does not revive on leave-and-return
            # or become the other presentation after operation completion.
            if self._resume_kind=="top":current=self.projection.read_state()
            elif self._resume_kind=="strip":current=self.projection.read_notice()
            else:return False
            if (current is None or current.microphone!="resuming" or current.release_known is not True
                    or not self._released() or not self._mock_source_current(source,token)):
                return False
            self._source,self._token=source,token
            self._resume_ticket=self._resume_kind=None;self._mute_requested=False
            return True

    def _stop_exact(self):
        # Never select the latest task. Release/cleanup stays outside the
        # Host lock. False means no confirmation, not a successful Stop.
        h=self._host
        if not h.lock.acquire(blocking=False):return False
        try:
            if self._stop_confirmed:return h._dsh_task is None
            if not h._task_matches(self._task):return False
            self._stop_confirmed=h._dsh_stop_locked(self._task) is True
            return self._stop_confirmed
        finally:h.lock.release()

    def stop_operation(self,request):
        with self._lock:
            if (type(request) is not TakeoverAction or request.action!="stop_operation"
                    or not self.projection.validates(request)):
                return False
            self._resume_ticket=self._resume_kind=None  # pending source admission never survives Stop
            stopped=self._stop_exact()
            if stopped and not self._mute_requested:
                if self._source.standby(self._token) is not True:
                    self.withdraw_parent()
            return stopped

    def withdraw_parent(self):
        """Fixture local withdrawal first; return original Stop confirmation.

        It does not report physical release, and never stops a successor.
        """
        with self._lock:
            if not self._authorized:return False
            self._authorized=False;self._resume_ticket=self._resume_kind=None
            # Do not put an admitted operation's existing Stop behind a
            # speech driver/callback that may stall. Release remains a
            # separate, explicitly unconfirmed-until-proven lifecycle.
            try:return self._stop_exact()
            finally:self._source.stop("withdrawn")

    def consume_retired(self,source,token):
        """Explicit fixture worker checkpoint, never source's sync I/O callback."""
        with self._lock:
            if (not self._authorized or source is not self._source or token is not self._token
                    or source.current(token) is not False or source.reason is None):
                return False
            if self._mute_requested and source.reason=="temporary_mute":
                return True  # planned microphone retirement, not operation retirement
            return self.withdraw_parent()
