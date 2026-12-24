"""Read-only bridge between an actual linked input scope and the native views.

Not called by a default/ordinary Host. The missing real voice-control owner
must supply its exact grant, current source incarnation and release facts.
This does not open a window, acquire a screen/mic/input lease, grant a step,
mutate a task, send a provider request, or implement temporary microphone mute.
"""
from dataclasses import dataclass, field
import math
import threading
import time

from desktop.assistant import delegation, visual_progress
from desktop.assistant.pet_preview import Attempt, PetPreview
from desktop.dsh_visual.native import ForegroundScreen, Surface
from desktop.dsh_visual.pet_scope import BoundScreen, Scope, live_locked
from desktop.dsh_visual.scope_relay import DeepSeekReceiver
from .takeover_controls import TakeoverAction, TakeoverState, eligible, _left_action, _opaque, _same
from .muted_status_strip import MutedNotice, ResumeMicrophone, visible, can_resume, _same as _same_notice


@dataclass(frozen=True, slots=True, eq=False)
class ControlParentView:
    """In-process owner facts, never a page/SDK/renderer-provided JSON object.

    The real parent controller is NOT present in the ordinary natural-voice
    chat channel. It must own a true control grant, fresh source epoch and
    physical release, not infer these from an utterance, model or Scope alone.
    """
    owner: object = field(repr=False)
    app: object = field(repr=False)
    selection: object = field(repr=False)
    display_owner: object = field(repr=False)
    surface: Surface = field(repr=False)
    task: object = field(repr=False)
    scope: Scope = field(repr=False)
    capture_epoch: object = field(repr=False)
    version: int
    deadline: float
    authorized: bool
    operation_active: bool
    ended_task: object | None = field(repr=False)
    end_confirmed: bool
    stop_allowed: bool
    microphone: str
    release_known: bool | None


def _finite(value):
    try:return type(value) in (float,int) and math.isfinite(value)
    except OverflowError:return False


def _parent_shape(view, now):
    return (type(view) is ControlParentView and _opaque(view.owner)
            and _opaque(view.display_owner) and _opaque(view.capture_epoch)
            and type(view.task) is delegation.Delegation and type(view.scope) is Scope
            and type(view.surface) is Surface and type(view.version) is int and 0<view.version<2**53
            and _finite(view.deadline) and now<view.deadline
            and view.authorized is True and type(view.operation_active) is bool
            and type(view.end_confirmed) is bool and type(view.stop_allowed) is bool
            and type(view.microphone) is str and view.microphone in ("recording","muted","muting","resuming","unknown")
            and (view.release_known is None or type(view.release_known) is bool))


def _bool(callback):
    try:return callback() is True
    except Exception:return False


def _signature(view):
    return (view.version,view.deadline,view.operation_active,view.end_confirmed,
            view.stop_allowed,view.microphone,view.release_known,id(view.ended_task),
            id(view.capture_epoch))


class TakeoverScopeProjection:
    """One real operation binding, no authorization or effect from projection.

    Only the original linked runner may bind AFTER creating its visual claim
    and entering its own BoundScreen source. source_current must be an exact,
    nonblocking current-source/foreground/workarea witness from that owner;
    source_closed must positively witness that original operation has retired
    its source. Neither callback may start capture or send input. The future
    parent manager supplies read_parent, not the browser or stored history.

    GTK read_state / read_notice obtain a no-wait projection. An actual Host
    action transaction must still compare the returned binding and parent
    capture epoch before doing anything, and use its original Stop/mic path.
    This module intentionally provides no dispatch implementation.
    """
    def __init__(self, host, lane, attempt, scope, screen, *, read_parent,
                 source_current, source_closed, clock=time.monotonic):
        if not all(callable(f) for f in (read_parent,source_current,source_closed,clock)):
            raise PermissionError("missing exact operation owner")
        if (type(lane) is not PetPreview or type(attempt) is not Attempt
                or type(scope) is not Scope or type(screen) is not BoundScreen
                or type(screen.raw) is not ForegroundScreen or screen.input_enabled is not True
                or type(attempt.task) is not delegation.Delegation or attempt.task.source!="voice"
                or type(scope.destination) is not DeepSeekReceiver
                or type(scope.surface) is not Surface or screen.bound!=scope.surface
                or not callable(screen.effect_gate) or not callable(getattr(screen.effect_gate,"reserve",None))
                or not callable(getattr(screen.effect_gate,"matches_linked_stamp",None))):
            raise PermissionError("not an actual bound input source")
        scope.surface.witness()
        self._host,self._lane,self._attempt,self._scope,self._screen=host,lane,attempt,scope,screen
        self._task,self._app,self._selection=attempt.task,attempt.app,attempt.selection
        self._surface,self._fence=scope.surface,screen.effect_gate
        self._scope_limit=scope.active_until
        self._read_parent,self._source_current,self._source_closed,self._clock=read_parent,source_current,source_closed,clock
        self._lock=threading.Lock()
        self._serial=0;self._last=None;self._parent_version=0;self._parent_signature=None
        self._ended=False;self._retired=False;self._top_retired=False;self._strip_retired=False
        initial=self._read_active()
        if initial is None:
            raise PermissionError("actual owner, input grant and visual claim required")
        parent,stamp=initial
        self._owner,self._display_owner,self._parent_limit=parent.owner,parent.display_owner,parent.deadline
        self._run,self._turn=stamp.view.run,stamp.view.serial
        self._parent_version=parent.version;self._parent_signature=_signature(parent);self._parent_epoch=parent.capture_epoch

    def _parent(self):
        try:view=self._read_parent()
        except Exception:return None
        if not _parent_shape(view,self._clock()):return None
        if (view.app is not self._app or view.selection is not self._selection
                or view.task is not self._task or view.scope is not self._scope
                or view.surface!=self._surface):return None
        if hasattr(self,"_owner") and (view.owner is not self._owner
                or view.display_owner is not self._display_owner or view.deadline>self._parent_limit
                or view.version<self._parent_version
                or view.version==self._parent_version and _signature(view)!=self._parent_signature):
            return None
        return view

    def _claim(self):
        # Actual existing roll-journal read, timeout=0. Never obtain a write
        # fence or trust a user-visible "last progress" string as liveness.
        stamp=visual_progress.witness(self._app,self._app.path,project=self._task.project)
        view=stamp.view
        if (view is None or view.link!=(self._task.task_id,self._task.revision,self._task.project)
                or type(view.serial) is not int or not 0<view.serial<2**53
                or hasattr(self,"_run") and (view.run!=self._run or view.serial!=self._turn)):
            return None
        return stamp

    def _matches_claim(self,stamp,*,active):
        # Re-read through the actual begin_linked fence bound to this exact
        # app/task/nonce/serial; do not reserve, acquire a write lock, or use
        # a previously returned visual_progress.witness as a current lease.
        return self._fence.matches_linked_stamp(self._app,self._task,stamp,active=active) is True

    def _source_matches(self,*,active):
        # A failed/unknown source-current check is not proof of closure;
        # positive but contradictory owner reports cannot show a view.
        return (self._source_current() is active and self._source_closed() is (not active))

    def _host_active(self):
        h,a,s,lane=self._host,self._attempt,self._scope,self._lane
        if not h.lock.acquire(blocking=False):return False
        try:
            return (h._pet_preview is lane and lane.attempt is a and a.scope is s
                    and a.started is True and a.status=="scoped"
                    and s.mode=="input" and s.used is True
                    and s.phase in ("accepted","step","observation")
                    and s.uncertain_input is False and s.surface==self._surface
                    and _finite(s.active_until) and s.active_until==self._scope_limit
                    and self._screen.bound==self._surface and self._screen.effect_gate is self._fence
                    and live_locked(lane,h,a,s) is True)
        finally:h.lock.release()

    def _same_host_after_end(self):
        h=self._host
        if not h.lock.acquire(blocking=False):return False
        try:
            return (not h._closing and h.assistant is self._app
                    and h._visual_selection is self._selection
                    and (h._dsh_task is None or h._dsh_task is self._task)
                    and self._app._profile_file_current(self._app.path))
        finally:h.lock.release()

    def _read_active(self):
        try:
            p=self._parent()
            if (p is None or p.operation_active is not True or p.end_confirmed
                    or p.stop_allowed is not True or p.ended_task is not None
                    or not self._host_active() or not self._source_matches(active=True)):return None
            claim=self._claim()
            if claim is None or claim.view.outcome not in visual_progress._LIVE:return None
            if not self._host_active() or not self._source_matches(active=True):return None
            p2=self._parent()
            if p2 is None or p2.owner is not p.owner or p2.display_owner is not p.display_owner or _signature(p2)!=_signature(p):
                return None
            if not self._matches_claim(claim,active=True):return None
            return p2,claim
        except Exception:return None

    def _advance(self,parent,kind,phase,deadline):
        key=(kind,phase,deadline,_signature(parent))
        with self._lock:
            if parent.version<self._parent_version or (parent.version==self._parent_version
                    and _signature(parent)!=self._parent_signature):
                return None
            if parent.deadline>self._parent_limit:return None
            self._parent_limit=min(self._parent_limit,parent.deadline)
            self._parent_version=parent.version;self._parent_signature=_signature(parent)
            self._parent_epoch=parent.capture_epoch  # retain previous identity, not a recyclable address
            if key!=self._last:
                self._serial+=1;self._last=key
            return self._serial if 0<self._serial<2**53 else None

    def read_state(self):
        """None on missing/expired/withdrawn/uncertain scope; never hide Stop elsewhere."""
        if self._retired or self._ended or self._top_retired:return None
        item=self._read_active()
        if item is None:
            # Once the visible input-owner proof is lost, the old surface and
            # its clicks cannot become current again on a leave-and-return.
            # A new genuine native owner may build a fresh view; the strip's
            # separately confirmed operation-end handoff remains possible.
            self._top_retired=True
            return None
        p,claim=item
        # The original durable runner only reports open, waiting_model,
        # waiting_after_observation, reviewing and reading_back. It has no
        # actual dispatch-enter event yet, so do not invent "acting".
        phase="paused" if self._scope.phase=="step" else "waiting"
        deadline=min(p.deadline,self._scope.active_until)
        serial=self._advance(p,"top",phase,deadline)
        last=self._parent()
        if (serial is None or self._retired or self._ended
                or last is None or _signature(last)!=_signature(p)
                or not self._host_active() or not _bool(lambda:self._source_matches(active=True))
                or not _bool(lambda:self._matches_claim(claim,active=True))):
            self._top_retired=True
            return None
        value=TakeoverState(p.owner,self._task,p.display_owner,self._task.revision,self._turn,
                            serial,deadline,True,True,True,phase,p.microphone,p.release_known)
        if not eligible(value,self._clock()):
            self._top_retired=True
            return None
        return value

    def _terminal_scope(self):
        # The original Scope itself must have ended or been explicitly
        # retired. A terminal record alone is not proof that its live source
        # and private supervision path have actually relinquished ownership.
        s=self._scope
        return (s.phase in ("finished","cancelled","disconnected","expired","unavailable")
                or s.stop.is_set() or self._attempt.stop.is_set())

    def finish(self):
        """Only a positively ended original operation may hand off to the strip.

        Requested stop alone, stale checkpoint, unknown source close, changing
        owner, or ordinary standby do not confirm that this operation ended.
        """
        if self._retired or self._ended:return False
        try:
            p=self._parent();claim=self._claim()
            if (p is None or p.operation_active is not False or p.end_confirmed is not True
                    or p.ended_task is not self._task or claim is None
                    or claim.view.outcome not in visual_progress._TERMINAL
                    or not self._terminal_scope() or not self._source_matches(active=False)
                    or not self._same_host_after_end()):return False
            last=self._parent()
            if (last is None or _signature(last)!=_signature(p) or not self._terminal_scope()
                    or not self._source_matches(active=False) or not self._same_host_after_end()
                    or not self._matches_claim(claim,active=False)):return False
            self._ended=True
            return True
        except Exception:return False

    def read_notice(self):
        if self._retired or not self._ended or self._strip_retired:return None
        p=self._parent()
        claim=None
        try:claim=self._claim()
        except Exception:pass
        if (p is None or p.operation_active is not False or p.end_confirmed is not True
                or p.ended_task is not self._task or claim is None
                or claim.view.outcome not in visual_progress._TERMINAL
                or not self._terminal_scope() or not _bool(lambda:self._source_matches(active=False))
                or not self._same_host_after_end()):
            self._strip_retired=True
            return None
        serial=self._advance(p,"strip",p.microphone,p.deadline)
        last=self._parent()
        if (serial is None or self._retired or last is None or _signature(last)!=_signature(p)
                or not self._terminal_scope() or not _bool(lambda:self._source_matches(active=False))
                or not self._same_host_after_end()
                or not _bool(lambda:self._matches_claim(claim,active=False))):
            self._strip_retired=True
            return None
        value=MutedNotice(p.owner,p.display_owner,self._task,serial,p.deadline,True,False,
                          True,False,p.microphone,p.release_known)
        if not visible(value,self._clock()):
            self._strip_retired=True
            return None
        return value

    def validates(self,request):
        """A view gesture remains a request. Actual owner must recheck at effect."""
        if type(request) is TakeoverAction and type(request.state) is TakeoverState:
            state=self.read_state()
            return state is not None and _same(state,request.state) and (
                request.action=="stop_operation" or (request.action in ("temporary_mute","resume_microphone")
                and request.action==_left_action(state)))
        if type(request) is ResumeMicrophone and type(request.state) is MutedNotice:
            state=self.read_notice()
            return state is not None and _same_notice(state,request.state) and can_resume(state)
        return False

    def retire(self):
        """Presentation retirement only; not a Stop, scope or microphone command."""
        self._retired=True
