"""One private pet view. No persisted approval; no default external destination."""
from contextlib import closing, contextmanager
from dataclasses import dataclass, field
import base64
import io
import math
import secrets
import sqlite3
import sys
import threading
import time
import weakref

from .native import ForegroundScreen, Surface
from .reference_evidence import Bounds, ReferenceWindow


class Platform:
    # Production device adapters; never infer a recipient from a user string,
    # environment, old grant, or model. External rollout has a separate gate.
    focus_delay = 3.
    destination = None
    point_slot = None  # explicitly commissioned, already active local sources only
    def open(self):
        if sys.platform not in ('win32','darwin'):
            raise PermissionError('single physical display and owner generation unproved')
        from .__main__ import open_screen
        return open_screen()
    def screen_lease(self):
        from .__main__ import lease
        return lease()


@dataclass(frozen=True)
class ScopeAccess:
    """Host ceiling, never a consent. Only the application owner supplies it."""
    platform: Platform
    modes: frozenset[str] = frozenset({'local'})

    def __post_init__(self):
        from .scope_relay import LoopbackReceiver, DeepSeekReceiver
        from .observed_vision import DirectVisionReceiver
        from .point_sources import PointSlot
        if (type(self.platform) is not Platform or type(self.modes) is not frozenset
                or not self.modes or not self.modes <= {'local', 'point', 'send', 'input'}):
            raise ValueError('invalid supervised modes')
        if 'point' in self.modes and type(self.platform.point_slot) is not PointSlot:
            raise ValueError('dedicated existing point sources required')
        if self.modes - {'local','point'} and type(self.platform.destination) not in (LoopbackReceiver, DeepSeekReceiver, DirectVisionReceiver):
            raise ValueError('a configured recipient is required')


def shot(frame):
    from PIL import Image
    with Image.open(io.BytesIO(frame.png),formats=('PNG',)) as im:
        image=im.convert('RGB')
        image.thumbnail((384,216))
        out=io.BytesIO()
        image.save(out,format='PNG')
    return 'data:image/png;base64,'+base64.b64encode(out.getvalue()).decode('ascii')


def target(screen):
    if not isinstance(screen,ForegroundScreen):
        raise PermissionError('no single-display instance witness')
    surface,scope=screen._observed()
    if not scope.generation or scope.display<=0:
        raise PermissionError('unproven generation')
    return surface


def review_target(screen, active):
    """Sample only identity before offering consent. This is not a focus lease."""
    if not active():
        raise PermissionError('selection withdrawn')
    first = target(screen)
    if not active() or target(screen) != first or not active():
        raise PermissionError('foreground changed during selection')
    return first


class BoundScreen:
    """Never grab a replacement target to determine whether it has changed."""
    requires_target_scope=True
    def __init__(self,screen,bound,live,input_enabled,present,owner,uncertain):
        self.references=None  # in-process only; never included in scope reads or model calls
        self.owner=owner
        self.uncertain=uncertain
        self.present=present
        self.raw,self.bound,self.live,self.input_enabled=screen,bound,live,input_enabled
        self._retired=threading.Event()
    @property
    def frame(self):return None if self._retired.is_set() else self.raw.frame
    @property
    def effect_gate(self):return getattr(self.raw,'effect_gate',None)
    @effect_gate.setter
    def effect_gate(self,value):self.raw.effect_gate=value
    def _retire(self):
        # Terminal, clear-on-loss source lifetime, adapted from Freefall's
        # FrameSlot (a85dec96, clients/linux/src/frames.rs, MIT). The raw
        # ForegroundScreen.close only clears local frame slots, not OS release
        # evidence. Latch first: an in-flight grab cannot revive this source.
        self._retired.set()
        self.raw.close()
        if self.references is not None:self.references.close()
        return False
    def current(self):
        if self._retired.is_set():return self._retire()
        try:
            ok=self.live() and target(self.raw)==self.bound and self.live()
        except Exception:
            self._retire()
            raise
        return True if ok and not self._retired.is_set() else self._retire()
    def capture(self):
        try:
            if self._retired.is_set() or not self.present() or not self.owner() or not self.current():raise PermissionError('scope changed')
            # Bind the actual pre-grab Surface, not just the preceding sample.
            before=time.monotonic_ns()
            frame=self.raw._capture(active=self.current,expected=self.bound)
            self.raw.frame=frame
            after=time.monotonic_ns()
            if frame is None or not self.current():raise PermissionError('scope changed')
            if self.references is not None:
                self.references.frame(self.references.origin,Bounds(before,after),
                                      (frame.width,frame.height))
            if self._retired.is_set():raise PermissionError('scope changed')
            return frame
        except Exception:
            self._retire()
            raise
    def _review_current(self,frame,slot,check):
        if not self.current():return False
        # Rejecting an arbitrary stale argument must not retire a genuinely
        # newer held frame; the raw driver clears its slot on observed drift.
        held=frame is not None and frame is getattr(self.raw,slot)
        try:
            if not check(frame):
                if held and getattr(self.raw,slot) is None:self._retire()
                return False
            return True if self.live() and not self._retired.is_set() else self._retire()
        except Exception:
            self._retire()
            raise
    def review_target_is_current(self,frame):
        return self._review_current(frame,'frame',self.raw.review_target_is_current)
    def review_capture_is_current(self,frame):
        return self._review_current(frame,'_review_frame',self.raw.review_capture_is_current)
    def capture_for_review(self,previous,active):
        # An uncertain previous input does not authorize even a local follow-up
        # observation on an abandoned page. Never put this gate on resource release.
        if self._retired.is_set():
            self._retire();return None
        if not active() or not self.present() or not self.owner() or not active() or not self.current():return None
        frame=self.raw.capture_for_review(previous,lambda:active() and self.current())
        if frame is None or not self.current():
            self._retire()
            return None
        return frame
    def supports_visible_text(self,frame,text):
        f=getattr(self.raw,'supports_visible_text',None)
        return self.input_enabled and self.current() and callable(f) and f(frame,text)
    def apply(self,frame,choice,stopped):
        if self._retired.is_set() or not self.input_enabled or not self.present() or not self.current():return False
        from desktop.control.loop import InputOutcomeUnknown
        try:
            return self.raw.apply(frame,choice,lambda:stopped() or self._retired.is_set() or not self.live())
        except (InputOutcomeUnknown,sqlite3.Error):
            # A receipt commit can fail after the OS boundary. Keep the written
            # intent in the P0 ledger; no reissue, no blocking retry, no invented
            # durable 'unknown' or success. A separate local projection is a warning.
            self.uncertain()
            raise


@dataclass(frozen=True, slots=True, eq=False, repr=False)
class LinkedSourceObservation:
    """Software context lifetime only. Not foreground, grant or effect proof.

    The weak references avoid retaining a retired source and its frame data.
    Future actual owners still need fresh native ownership, linked claim and
    permission witnesses for any active projection or action.
    """
    claim: object
    scope_ref: object
    screen_ref: object
    fence: object
    phase: str

    @property
    def context_closed(self):
        if self.phase=="closed":return True
        if self.phase=="claimed":return False
        return None


class _LinkedSourceLifetime:
    """Single original runner writes; read-only immutable snapshots."""
    __slots__=("_claim","_scope","_screen","_fence","_phase","_review","_runner","_step_taken")

    def __init__(self,scope,screen,fence,claim,review):
        self._claim=claim
        self._scope=weakref.ref(scope)
        self._screen=weakref.ref(screen)
        self._fence=fence
        self._phase="claimed"
        self._review=review
        self._runner=threading.get_ident()
        self._step_taken=False

    def take_single_step(self,scope,app,task,screen):
        """Original source thread only, once; returns the original private review.

        This is neither a permission nor a backend factory. An ordinary
        linked runner never calls it. The actual approved scope still owns input.
        """
        if (threading.get_ident()!=self._runner or self._step_taken or self._phase!="claimed"
                or self.view(scope,app,task,screen) is None):
            return None
        self._step_taken=True
        review,self._review=self._review,None
        return review

    def begin_exit(self):
        self._review=None
        if self._phase=="claimed":self._phase="closing"

    def finish_exit(self,normal):
        if self._phase=="closing":self._phase="closed" if normal is True else "unknown"

    def view(self,scope,app,task,screen=None):
        try:
            original=self._screen()
            if (self._scope() is not scope or scope._linked_source is not self or
                    self._claim.app is not app or self._claim.task is not task or
                    screen is not None and original is not screen or
                    original is not None and original.effect_gate is not self._fence or
                    self._fence.linked_identity(app,task) is not self._claim):
                return None
            phase=self._phase
            if phase=="claimed" and original is None:return None
            return LinkedSourceObservation(self._claim,self._scope,self._screen,self._fence,phase)
        except Exception:return None


@dataclass(eq=False)
class Scope:
    mode:str
    provider:object
    destination:object
    deadline:float
    phase:str='selecting'
    token:str=field(default_factory=lambda:secrets.token_hex(16),repr=False)
    surface:object=None
    active_until:float=0.
    image:str|None=None
    outcome:str|None=None
    stop:threading.Event=field(default_factory=threading.Event,repr=False)
    action:dict|None=None
    action_proof:str|None=field(default=None,repr=False)
    action_reply:bool|None=None
    action_until:float=0.
    answer:threading.Event=field(default_factory=threading.Event,repr=False)
    uncertain_input:bool=False
    used:bool=False
    # Private observing page only: absence is a veto, presence is NOT consent.
    page_until:float=0.
    request_id:str|None=None
    observed:threading.Event=field(default_factory=threading.Event,repr=False)

    point:object=field(default=None,repr=False)
    point_feed:object=field(default=None,repr=False)
    references:ReferenceWindow|None=field(default=None,repr=False)
    # Optional in-process veto only, copied from an already-bound Attempt.
    # It cannot replace private grants and is never writable by a page.
    scope_veto_until:float|None=field(default=None,repr=False)
    parent_veto_check:object=field(default=None,repr=False)
    _linked_source:_LinkedSourceLifetime|None=field(default=None,repr=False)

    def linked_source_view(self,app,task,*,screen=None):
        """Internal only; never included in permissionScope or page state."""
        lifetime=self._linked_source
        return lifetime.view(self,app,task,screen) if type(lifetime) is _LinkedSourceLifetime else None

    def clear_media(self):
        self.image=self.action=self.action_proof=None
    def retire(self):
        self.stop.set()
        if self.point is not None:
            self.point.close();self.point=None
        if self.references is not None:
            self.references.close();self.references=None
        self.answer.set();self.observed.set();self.request_id=None
        self.clear_media()

    def detail(self,a):
        dest=self.destination
        surface=self.surface
        # The 2.1 proof, grant and per-step proof have distinct functions.
        result=dict(taskId=a.task.task_id,revision=a.task.revision,mode=self.mode,
            goal=a.task.goal,originalGoal=a.task.original_goal,project=a.task.project,
            phase=self.phase,presenceId=self.request_id,remainingMs=max(0,int(((min(self.active_until,self.action_until) if self.phase=='step' else self.active_until if self.used else self.deadline)-time.monotonic())*1000)),scopeId=self.token,offerSeconds=30,activeSeconds=15 if self.mode=='point' else 90,
            recipient=dest.label if dest is not None and self.mode not in ('local','point') else None,
            routePaths=list(dest.paths) if dest is not None and self.mode not in ('local','point') else [],
            target=(f'本次自有测试窗口（{surface.width}×{surface.height}）' if self.mode=='point' and surface else f'显示器 {surface.display}（{surface.width}×{surface.height}），前台窗口 {surface.focus}'
                    if surface else None),image=self.image,outcome=self.outcome,
            action=self.action,actionId=self.action_proof,uncertainInput=self.uncertain_input)
        return result

BASE={'kind','taskId','revision','offerId'}
def proof(left,right):
    return type(right) is str and len(right)==32 and right.isascii() and secrets.compare_digest(left,right)


def _scope_veto_matches(a,s=None):
    limit=a.scope_veto_until
    if s is not None and (type(s.scope_veto_until) is not type(limit) or s.scope_veto_until!=limit
                          or s.parent_veto_check is not a.parent_veto_check):
        return False
    if limit is None:return True
    try:return type(limit) in (int,float) and math.isfinite(limit)
    except OverflowError:return False


def _scope_veto_current(a,s=None,*,now=None):
    return (_scope_veto_matches(a,s) and a.parent_veto_current() and (a.scope_veto_until is None
            or (time.monotonic() if now is None else now)<a.scope_veto_until))


def scope_command(lane,h,p):
    from desktop.assistant import delegation
    kind=p['kind']
    fields=BASE|({'scopeId','presenceId'} if kind=='dsh_scope_presence' else {'mode'} if kind=='dsh_scope_prepare' else
                  {'scopeId','actionId','accept'} if kind=='dsh_scope_step' else
                  {'scopeId'} if kind in ('dsh_scope_grant','dsh_scope_discard') else set())
    if set(p)!=fields and not(kind=='dsh_scope_read' and set(p)==BASE|{'scopeId'}):return None
    if kind == 'dsh_scope_read':
        # Never hold up cancellation while SQLite is finishing a write.
        with h.lock:
            pending = lane.attempt
            if pending is None or not proof(pending.proof, p['offerId']):
                return None
            if not lane._observe_parent_veto(pending) or pending.stop.is_set():return None
            pending_scope = pending.scope
            if pending_scope is None:
                return None
        if not delegation.projection_ready(pending.app, pending.task):
            return None
    with h.lock:
        t=h._dsh_task
        if not lane.matches(h,t) or type(p['revision']) is not int or p['revision']!=t.revision or p['taskId']!=t.task_id:return None
        a=lane.current(h,t)
        if a is None or not a.started or a.stop.is_set() or not proof(a.proof,p['offerId']):return None
        s=a.scope
        if kind == 'dsh_scope_read' and (a is not pending or s is not pending_scope):
            return None
        if s and not _scope_veto_matches(a,s):
            s.retire();s.phase='cancelled'
        if s and s.phase not in ('cancelled','expired') and ((not s.used and time.monotonic()>=s.deadline) or
                    (s.used and time.monotonic()>=s.active_until) or not _scope_veto_current(a,s)):
            s.retire();s.phase='expired'
        if kind=='dsh_scope_prepare':
            mode=p['mode']
            if (type(mode) is not str or mode not in lane.modes or a.status not in ('awaiting_permissions','scoped')
                    or not _scope_veto_current(a,s) or not delegation.allow_followup(a.app,t)):return None
            if s and s.used and s.phase not in ('local_viewed','point_shown','point_missing','unavailable','expired'):return None
            if s:s.retire()
            plat=lane._platform
            # Mode changes cannot renew an unapproved 2.1 offer.
            deadline = time.monotonic() + 30
            if a.status == 'awaiting_permissions':
                deadline = min(deadline, a.deadline)
            if a.scope_veto_until is not None:deadline=min(deadline,a.scope_veto_until)
            if time.monotonic()>=deadline or a.stop.is_set() or not _scope_veto_current(a,s):
                return None
            s=a.scope=Scope(mode,plat,None if mode=='point' else plat.destination,deadline,
                            scope_veto_until=a.scope_veto_until,parent_veto_check=a.parent_veto_check)
            if mode=='point':s.point_feed=plat.point_slot.feed
            def selected():
                try:
                    if mode=='point':
                        f=s.point_feed
                        with h.lock:
                            if f is not None and f is plat.point_slot.feed and f.matches(a.app,t) and not f.used and live_locked(lane,h,a,s):
                                s.surface=f.board.surface;s.phase='offered'
                            else:s.phase='point_missing'
                        return
                    if mode!='local' and s.destination is None:raise PermissionError('remote not commissioned')
                    if s.stop.wait(plat.focus_delay) or not live(lane,h,a,s):return
                    with closing(plat.open()) as raw:
                        sample=review_target(raw, lambda: live(lane,h,a,s))
                    if not live(lane,h,a,s):return
                    with h.lock:
                        if live_locked(lane,h,a,s):
                            s.surface=sample;s.phase='offered'
                except Exception:
                    unavailable(h,a,s)
            def expire():
                while not s.stop.is_set():
                    with h.lock:
                        remaining=(s.active_until if s.used else s.deadline)-time.monotonic()
                        if remaining<=0:
                            s.retire();s.phase='expired';return
                        if (s.used and time.monotonic()>=s.page_until and
                                (s.phase in ('accepted','step','observation','point_shown') or s.uncertain_input)):
                            s.retire();s.phase='disconnected';return
                    s.stop.wait(min(remaining,.25))
            launch(expire)
            launch(selected)
            return {'permissionScope':s.detail(a)}
        if s is None:return None
        if s.provider is not lane._platform or (s.mode not in ('local','point') and s.provider.destination is not s.destination):
            s.retire();s.phase='cancelled'
        if s.used and (s.phase in ('accepted','step','observation','point_shown') or s.uncertain_input) and time.monotonic()>=s.page_until:
            s.retire();s.phase='disconnected'
        if s.mode=='point' and s.used and not live_locked(lane,h,a,s):
            s.retire()
            if s.phase not in ('expired','disconnected','cancelled'):s.phase='point_missing'
        if kind=='dsh_scope_read':
            if 'scopeId' not in p:
                # A local association may observe completion but cannot recover
                # the grant, step proof, private target, pixels or heartbeat.
                return {'permissionScope': dict(phase=s.phase, uncertainInput=s.uncertain_input,
                                                image=None, actionId=None)}
            if not proof(s.token,p['scopeId']):return None
            if s.used and not s.stop.is_set():s.page_until=min(s.active_until,time.monotonic()+1.5)
            return {'permissionScope':s.detail(a)}
        if not proof(s.token,p['scopeId']):return None
        if kind=='dsh_scope_presence':
            if (not s.used or not s.request_id or not proof(s.request_id,p['presenceId'])
                    or not live_locked(lane,h,a,s)):return None
            s.request_id=None;s.observed.set()
            return {}
        if kind=='dsh_scope_discard':
            s.retire();s.phase='cancelled'
            if not s.used:a.scope=None
            return {}
        if kind=='dsh_scope_step':
            if (not s.used or s.mode!='input' or s.phase!='step' or s.action_proof is None or time.monotonic()>=s.action_until or
                    not proof(s.action_proof,p['actionId']) or type(p['accept']) is not bool or not live_locked(lane,h,a,s)):return None
            s.action_reply=p['accept'];s.action_proof=None;s.answer.set()
            return {}
        if (s.used or s.phase!='offered' or not live_locked(lane,h,a,s)
                or not delegation.allow_followup(a.app,t)):return None
        # A slow final ledger check cannot turn an expired offer into a grant.
        now = time.monotonic()
        if a.stop.is_set() or s.stop.is_set() or not _scope_veto_matches(a,s):
            s.retire();s.phase='cancelled';return None
        if now>=s.deadline or not _scope_veto_current(a,s,now=now):
            s.retire();s.phase='expired';return None
        until=now+(15 if s.mode=='point' else 90)
        if s.scope_veto_until is not None:until=min(until,s.scope_veto_until)
        a.status='scoped';s.used=True;s.phase='accepted';s.active_until=until;s.page_until=now+1.5
        if s.scope_veto_until is not None:s.page_until=min(s.page_until,until)
        launch(lambda:operate(lane,h,a,s))
        return {}


def launch(fn):
    threading.Thread(target=fn,name='kouwen-bound-visual-scope',daemon=True).start()


def live_locked(lane,h,a,s):
    return (a.parent_veto_current() and s.mode in lane.modes and lane.attempt is a and lane._platform is s.provider and a.scope is s and not a.stop.is_set() and not s.stop.is_set()
            and a.selection is h._visual_selection and a.app is h.assistant and lane.matches(h,a.task)
            and (s.mode=='local' or s.mode=='point' and s.provider.point_slot is not None and s.point_feed is s.provider.point_slot.feed and s.point_feed is not None and s.point_feed.matches(a.app,a.task) or s.destination is not None and s.provider.destination is s.destination)
            and (not s.used or time.monotonic()<s.page_until)
            and _scope_veto_current(a,s) and not a.stop.is_set() and not s.stop.is_set()
            and time.monotonic()<(s.active_until if s.used else s.deadline))


def live(lane,h,a,s):
    with h.lock:
        ok=live_locked(lane,h,a,s)
        if not ok:
            if s.used and s.phase not in ('cancelled','expired') and time.monotonic()>=s.page_until:
                s.phase='disconnected'
            s.retire()
        return ok


def linked_effect_brief(lane,h,a,s):
    """Read-only exact original claim/terminal journal projection for the pet.

    Called under Host.lock by the existing view, not by a renderer command.
    No source reopen, new receipt, input, model, permission or history write.
    A known driver submission (even with a fresh frame) is not goal success.
    """
    from desktop.assistant import delegation,visual_progress
    if (a is not lane.attempt or a.app is not h.assistant or a.task is not h._dsh_task
            or a.selection is not h._visual_selection or a.scope is not s
            or a.stop.is_set() or s.stop.is_set() or s.provider is not lane._platform
            or s.mode!="input" or s.used is not True or s.phase not in ("finished","unavailable")):
        return None
    view=s.linked_source_view(a.app,a.task)
    if view is None or view.phase not in ("closed","unknown"):return None
    if s.phase=="unavailable" and view.context_closed is True:return None
    claim=view.claim
    from desktop.assistant.visual_progress import _LinkedClaimIdentity
    if (type(claim) is not _LinkedClaimIdentity or claim.app is not a.app or claim.task is not a.task
            or claim.link!=(a.task.task_id,a.task.revision,a.task.project)):
        return None
    try:
        stamp=visual_progress.witness(a.app,a.app.path,project=a.task.project,requested=claim.serial)
        if (stamp.view is None or stamp.view.outcome not in visual_progress._TERMINAL
                or s.phase=="finished" and stamp.view.outcome!=s.outcome
                or stamp.view.run!=claim.run or stamp.view.serial!=claim.serial or stamp.view.link!=claim.link
                or not 1<=len(stamp.effects)<=12):
            return None
        seen=set();states=[];verified=[]
        for run,serial,step,task_id,revision,state,goal_verified in stamp.effects:
            if (run!=claim.run or serial!=claim.serial or task_id!=a.task.task_id
                    or type(revision) is not int or revision!=a.task.revision
                    or type(step) is not int or not 1<=step<=12 or step in seen
                    or state not in ("intent","unknown","submitted","not_sent")
                    or type(goal_verified) is not int or goal_verified not in (0,1)):
                return None
            seen.add(step);states.append(state);verified.append(goal_verified)
        if not view.fence.matches_linked_stamp(a.app,a.task,stamp,active=False):return None
        if (lane.attempt is not a or a.scope is not s or a.stop.is_set() or s.stop.is_set()
                or a.task is not h._dsh_task or a.app is not h.assistant or a.selection is not h._visual_selection
                or not delegation.current(a.app,a.task)):
            return None
    except (OSError,ValueError,TypeError,RuntimeError,sqlite3.Error):
        return None
    if view.context_closed is not True or any(f in ("intent","unknown") for f in states):
        return "unknown"
    if all(f=="not_sent" for f in states):return "not_sent"
    # Existing explicitly human-verified goal receipt, NOT independently
    # verified individual actions or current target state.
    if stamp.view.outcome=="user_verified" and all(verified):return "user_verified"
    return "submitted_unverified"



def unavailable(h,a,s):
    with h.lock:
        if a.scope is s and not s.stop.is_set():
            s.clear_media();s.phase='unavailable'


def operate(lane,h,a,s):
    from desktop.assistant import delegation, visual_progress
    from .__main__ import Stop
    from .linked import run_linked
    active=lambda:live(lane,h,a,s)
    def present():
        # Each source open, capture, guarded HTTP write or administered action
        # must have an answer to its own fresh private challenge. A cached
        # heartbeat, a previous gesture or a different page cannot answer.
        with h.lock:
            if not live_locked(lane,h,a,s) or s.request_id is not None:return False
            question=secrets.token_hex(16);s.observed.clear();s.request_id=question
        replied=s.observed.wait(1.25)
        with h.lock:
            answer=replied and s.request_id is None and live_locked(lane,h,a,s)
            if not answer:
                s.request_id=None;s.retire();s.phase='disconnected'
        return answer
    try:
        if s.mode=='point':
            # No screen.open/lease, mic.start/read, model construction or input.
            # This explicit local purpose does not change ordinary speech onset.
            if not present() or not active() or not delegation.responsive(a.app,a.task):return
            def current():
                # No host lock while an observer holds its data lock. The original
                # private gate checks full Host/SQLite ownership again on result.
                return (not h._closing and not h._dsh_paused and not s.stop.is_set() and
                        not a.stop.is_set() and h.assistant is a.app and h._dsh_task is a.task and
                        h._visual_selection is a.selection and a.scope is s and
                        s.provider.point_slot is not None and s.provider.point_slot.feed is s.point_feed and
                        _scope_veto_current(a,s) and time.monotonic()<min(s.page_until,s.active_until))
            turn=s.point_feed.begin(a.app,a.task,current,present)
            if not turn:raise PermissionError('point source unavailable')
            try:
                with h.lock:
                    if not live_locked(lane,h,a,s):return
                    s.point=turn
                end=time.monotonic()+8
                while current() and time.monotonic()<end and not turn.done.wait(.05):pass
                if not active() or not present() or not active():return
                image=turn.result()
                with h.lock:
                    if live_locked(lane,h,a,s):
                        s.image='data:image/png;base64,'+base64.b64encode(image).decode('ascii') if image else None
                        s.phase='point_shown' if image else 'point_missing'
            finally:
                turn.close()
                with h.lock:
                    if s.point is turn:s.point=None
            return
        if s.stop.wait(s.provider.focus_delay) or not active() or not delegation.responsive(a.app,a.task) or not active():
            raise PermissionError('owner lost')
        candidate_screen=linked_lifetime=None

        def claim_attached():
            # Original linked startup occurs only AFTER begin_linked commits.
            # Metadata never creates an authority, extra database gate or
            # another source. This single worker attaches only to its own
            # original input scope; failure leaves the evidence unavailable.
            nonlocal linked_lifetime
            try:
                screen=candidate_screen
                if (s.mode!='input' or not s.used or a.scope is not s or s._linked_source is not None
                        or type(screen) is not BoundScreen or screen.input_enabled is not True
                        or screen.bound!=s.surface):
                    return
                fence=screen.effect_gate
                identity=getattr(fence,'linked_identity',None)
                claim=identity(a.app,a.task) if callable(identity) else None
                if (type(claim) is not visual_progress._LinkedClaimIdentity
                        or claim.app is not a.app or claim.task is not a.task
                        or claim.link!=(a.task.task_id,a.task.revision,a.task.project)):
                    return
                linked_lifetime=_LinkedSourceLifetime(s,screen,fence,claim,review)
                s._linked_source=linked_lifetime
            except Exception:
                return

        @contextmanager
        def source():
            nonlocal candidate_screen
            body_returned=inner_returned=normal=False
            if not present() or not active():raise PermissionError
            try:
                # Two flags, not a terminal checkpoint: an outer lease may
                # suppress a failing body/inner close. That is still unknown.
                with s.provider.screen_lease():
                    with closing(s.provider.open()) as raw:
                        def uncertain():
                            with h.lock:s.uncertain_input=True
                        screen=BoundScreen(raw,s.surface,active,s.mode=='input',present,
                                           lambda:delegation.responsive(a.app,a.task),uncertain)
                        candidate_screen=screen
                        if not screen.current():raise PermissionError('original foreground required')
                        def make_model(stop,bound,owner_check):
                            if not active():raise PermissionError
                            model=s.destination.model(stop,bound,owner_check)
                            model._page_witness=present
                            return model
                        # Only inside the original granted runner/source. No provider,
                        # screenshot, audio/pointer subscription or current-frame refresh.
                        def readable():
                            with h.lock:return live_locked(lane,h,a,s)
                        refs=ReferenceWindow(a.task,s.surface,live=readable)
                        with h.lock:
                            # Do not add a second database/permission gate to the
                            # original operation just to attach optional metadata.
                            if not s.stop.is_set() and not a.stop.is_set() and a.scope is s:
                                screen.references=s.references=refs
                            else:
                                refs.close()
                        try:
                            yield screen,make_model
                            body_returned=True
                        finally:
                            if linked_lifetime is not None:linked_lifetime.begin_exit()
                            with h.lock:
                                refs.close()
                                if s.references is refs:s.references=None

                    inner_returned=body_returned
                normal=inner_returned
            finally:
                candidate_screen=None
                if linked_lifetime is not None:linked_lifetime.finish_exit(normal)
        stop=Stop();stop.revoked=lambda:not active()
        if s.mode=='local':
            # A local-only observation must not consume the model/side-effect claim
            # or create a model. A later remote mode always needs a new private grant.
            with source() as (screen,_):
                frame=screen.capture()
                png=shot(frame)
                if not screen.review_target_is_current(frame) or not delegation.responsive(a.app,a.task) or not screen.review_target_is_current(frame):
                    raise PermissionError
                with h.lock:
                    if live_locked(lane,h,a,s):
                        s.image=png;s.phase='local_viewed'
            return
        def review(frame,choice,can_input,*,step_current=None,**_):
            # An additional original caller Stop is a veto only; it cannot
            # grant, prolong or make a second copy of the original step proof.
            def caller_current():
                if step_current is None:return True
                try:return step_current() is True
                except Exception:return False
            def eligible():return caller_current() and active() and caller_current()
            if not eligible():return False
            png=shot(frame)
            with h.lock:
                if not live_locked(lane,h,a,s) or not caller_current():return False
                s.image=png;s.action=dict(choice) if choice is not None else None
                # Read-only suggestions, ask and uncertain outcomes can never
                # mint an input or completion permission.
                if s.mode!='input' or not can_input or not choice or choice['action']=='ask':
                    s.phase='observation'
                    return False
                s.action_proof=secrets.token_hex(16)
                s.action_reply=None;s.action_until=frame.captured+25;s.answer.clear();s.phase='step'
            while eligible() and time.monotonic()-frame.captured<25 and not s.answer.wait(.08):pass
            with h.lock:
                accepted=s.action_reply is True and caller_current() and live_locked(lane,h,a,s) and caller_current()
                s.action_proof=None;s.action_reply=None;s.clear_media()
                if accepted:s.phase='accepted'
            # Never activate/focus a target. Allow the user to switch back.
            return accepted and not s.stop.wait(s.provider.focus_delay) and eligible()
        status=run_linked(a.app,a.task,stop,source,steps=2,allow_input=s.mode=='input',private_review=review,
                          startup=claim_attached if s.mode=='input' else None)
        with h.lock:
            if live_locked(lane,h,a,s):
                s.outcome=status
                if s.phase!='observation':s.clear_media()
                s.phase='finished'
    except Exception:
        unavailable(h,a,s)
