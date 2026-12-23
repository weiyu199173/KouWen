"""One private pet view. No persisted approval; no default external destination."""
from contextlib import closing, contextmanager
from dataclasses import dataclass, field
import base64
import io
import secrets
import sqlite3
import sys
import threading
import time

from .native import ForegroundScreen, Surface
from .reference_evidence import Bounds, ReferenceWindow


class Platform:
    # Production device adapters; never infer a recipient from a user string,
    # environment, old grant, or model. External rollout has a separate gate.
    focus_delay = 3.
    destination = None
    point_slot = None  # explicitly commissioned, already active local sources only
    # Only a trusted dedicated self-owned-window QA owner may set these.
    owned_window_only = False
    point_then_input = False
    real_batch_only = False  # explicit local voice-confirmed owned QA only
    point_source_owner = None  # provisioned by trusted dedicated fixture, never HTTP
    point_source_factory = None  # receives the exact accepted local point scope
    point_source_run = None  # trusted existing owner collection; returns a quiesce callback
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
        from .point_sources import PointSlot
        if (type(self.platform) is not Platform or type(self.modes) is not frozenset
                or not self.modes or not self.modes <= {'local', 'point', 'send', 'input'}):
            raise ValueError('invalid supervised modes')
        if 'point' in self.modes and type(self.platform.point_slot) is not PointSlot:
            raise ValueError('dedicated existing point sources required')
        if self.modes - {'local','point'} and type(self.platform.destination) not in (LoopbackReceiver, DeepSeekReceiver):
            raise ValueError('a configured recipient is required')
        if self.platform.real_batch_only:
            from .visual_batch import VisualBatch
            if (self.platform.owned_window_only is not True or self.platform.point_then_input
                    or self.modes!=frozenset({'input'}) or type(self.platform.destination) is not DeepSeekReceiver
                    or type(self.platform.destination.batch) is not VisualBatch):
                raise ValueError('exact local voice-confirmed real visual batch required')
        elif type(self.platform.destination) is DeepSeekReceiver and self.platform.destination.batch is not None:
            raise ValueError('bounded real batch requires its dedicated owned window')
        if (self.platform.point_then_input and
                (self.platform.owned_window_only is not True or self.modes != frozenset({'point','input'})
                 or type(self.platform.destination) is not LoopbackReceiver
                 or not callable(self.platform.point_source_factory) or not callable(self.platform.point_source_run))):
            raise ValueError('dedicated local point then input fixture required')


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
    def __init__(self,screen,bound,live,input_enabled,present,owner,uncertain,*,batch=None,scope=None):
        self.batch,self.scope=batch,scope
        self.references=None  # in-process only; never included in scope reads or model calls
        self.owner=owner
        self.uncertain=uncertain
        self.present=present
        self.raw,self.bound,self.live,self.input_enabled=screen,bound,live,input_enabled
    @property
    def frame(self):return self.raw.frame
    @property
    def effect_gate(self):return getattr(self.raw,'effect_gate',None)
    @effect_gate.setter
    def effect_gate(self,value):self.raw.effect_gate=value
    def current(self):
        ok=self.live() and target(self.raw)==self.bound and self.live()
        if not ok and self.references is not None:self.references.close()
        return ok
    def capture(self):
        if not self.present() or not self.owner() or not self.current():raise PermissionError('scope changed')
        # Bind the actual pre-grab Surface, not just the preceding sample.
        before=time.monotonic_ns()
        self.raw.frame=self.raw._capture(active=self.current,expected=self.bound)
        after=time.monotonic_ns()
        if self.raw.frame is None or not self.current():raise PermissionError('scope changed')
        if self.references is not None:
            self.references.frame(self.references.origin,Bounds(before,after),
                                  (self.raw.frame.width,self.raw.frame.height))
        return self.raw.frame
    def review_target_is_current(self,frame):
        return self.current() and self.raw.review_target_is_current(frame) and self.live()
    def review_capture_is_current(self,frame):
        return self.current() and self.raw.review_capture_is_current(frame) and self.live()
    def capture_for_review(self,previous,active):
        # An uncertain previous input does not authorize even a local follow-up
        # observation on an abandoned page. Never put this gate on resource release.
        if not active() or not self.present() or not self.owner() or not active() or not self.current():return None
        return self.raw.capture_for_review(previous,lambda:active() and self.current())
    def supports_visible_text(self,frame,text):
        f=getattr(self.raw,'supports_visible_text',None)
        return self.input_enabled and self.current() and callable(f) and f(frame,text)
    def apply(self,frame,choice,stopped):
        if not self.input_enabled or not self.present() or not self.current():return False
        from desktop.control.loop import InputOutcomeUnknown
        try:
            if self.batch is not None and not self.batch.reserve_input(self.scope,frame,choice):return False
            applied=self.raw.apply(frame,choice,lambda:stopped() or not self.live())
            if applied and self.batch is not None and not self.batch.input_submitted(self.scope):
                self.uncertain();raise InputOutcomeUnknown('real batch receipt retired')
            return applied
        except (InputOutcomeUnknown,sqlite3.Error):
            # A receipt commit can fail after the OS boundary. Keep the written
            # intent in the P0 ledger; no reissue, no blocking retry, no invented
            # durable 'unknown' or success. A separate local projection is a warning.
            self.uncertain()
            raise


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

    point_review_opt_in:bool=False
    point_review_owner:object=field(default_factory=object,repr=False)
    point_review:object=field(default=None,repr=False)
    point_review_card:dict|None=field(default=None,repr=False)
    point_review_choice:tuple|None=field(default=None,repr=False)
    point_review_signal:threading.Event=field(default_factory=threading.Event,repr=False)
    point_review_outcome:str|None=None
    # A local review receipt is evidence only. No image, input token or
    # outgoing permission survives the old scope.
    pair_confirmation:object=field(default=None,repr=False)
    reviewed_surface:object=field(default=None,repr=False)
    reviewed_source:tuple|None=field(default=None,repr=False)

    def clear_media(self):
        self.image=self.action=self.action_proof=None
        self.point_review_card=self.point_review_choice=self.point_review_outcome=None
        self.pair_confirmation=None
        self.reviewed_source=None
        if self.point_review is not None:self.point_review.close();self.point_review=None
        self.point_review_signal.set()
    def retire(self):
        self.stop.set()
        batch=getattr(self.destination,'batch',None)
        if batch is not None:batch.revoke(self)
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
            target=(f'本次自有测试窗口（{surface.width}×{surface.height}）' if (self.mode=='point' or self.provider.owned_window_only) and surface else f'显示器 {surface.display}（{surface.width}×{surface.height}），前台窗口 {surface.focus}'
                    if surface else None),image=self.image,outcome=self.outcome,
            action=self.action,actionId=self.action_proof,uncertainInput=self.uncertain_input)
        if self.provider.owned_window_only is True:result['ownedWindowOnly']=True
        if self.provider.point_then_input is True:result['pointThenInput']=True
        if self.provider.real_batch_only is True:result['realBatchOnly']=True
        if self.mode=='point':
            result['pointReviewOptIn']=self.point_review_opt_in
            result['pointReviewOutcome']=self.point_review_outcome
            # A cached already-prepared private DTO only, never wait for
            # source/owner/HTTP while holding the original Host lock.
            review=self.point_review
            if (self.phase=='point_review' and review is not None and self.point is not None
                    and self.point._pair_review is review and review.projection_live()):
                result['pointReview']=self.point_review_card
        return result

BASE={'kind','taskId','revision','offerId'}
def proof(left,right):
    return type(right) is str and len(right)==32 and right.isascii() and secrets.compare_digest(left,right)


def scope_command(lane,h,p):
    from desktop.assistant import delegation
    kind=p['kind']
    fields=BASE|({'scopeId','presenceId'} if kind=='dsh_scope_presence' else {'mode'} if kind=='dsh_scope_prepare' else
                  {'scopeId','actionId','accept'} if kind=='dsh_scope_step' else
                  {'scopeId','reviewId','choice','selection'} if kind=='dsh_scope_pair_decide' else
                  {'scopeId'} if kind in ('dsh_scope_grant','dsh_scope_discard') else set())
    point_opt=(kind=='dsh_scope_prepare' and set(p)==fields|{'pointReviewOptIn'}
               and p.get('mode')=='point' and p['pointReviewOptIn'] is True)
    handoff_opt=(kind=='dsh_scope_prepare' and set(p)==fields|{'referenceScopeId'} and p.get('mode')=='input')
    if set(p)!=fields and not(kind=='dsh_scope_read' and set(p)==BASE|{'scopeId'}) and not point_opt and not handoff_opt:return None
    if kind == 'dsh_scope_read':
        # Never hold up cancellation while SQLite is finishing a write.
        with h.lock:
            pending = lane.attempt
            if pending is None or pending.stop.is_set() or not proof(pending.proof, p['offerId']):
                return None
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
        if s and s.phase not in ('cancelled','expired') and ((not s.used and time.monotonic()>=s.deadline) or
                    (s.used and time.monotonic()>=s.active_until)):
            s.retire();s.phase='expired'
        if kind=='dsh_scope_prepare':
            mode=p['mode']
            if type(mode) is not str or mode not in lane.modes or a.status not in ('awaiting_permissions','scoped') or not delegation.allow_followup(a.app,t):return None
            if mode=='point' and lane._platform.point_then_input is True and not point_opt:return None
            if s and s.used and s.phase not in ('local_viewed','point_shown','point_missing','point_review_declined','unavailable','expired'):return None
            plat=lane._platform
            reviewed=None
            if handoff_opt or (plat.point_then_input and mode=='input'):
                if (plat.point_then_input is not True or not handoff_opt or s is None
                        or s.mode!='point' or s.phase!='point_shown' or not s.point_review_opt_in
                        or s.point_review_outcome!='confirmed_local_only' or s.pair_confirmation is None or s.reviewed_source is None
                        or not proof(s.token,p['referenceScopeId']) or not live_locked(lane,h,a,s)):
                    return None
                reviewed=s.surface
                source_witness=s.reviewed_source
            else:source_witness=None
            if s:s.retire()
            # Mode changes cannot renew an unapproved 2.1 offer.
            deadline = time.monotonic() + 30
            if a.status == 'awaiting_permissions':
                deadline = min(deadline, a.deadline)
            if time.monotonic() >= deadline:
                return None
            s=a.scope=Scope(mode,plat,None if mode=='point' else plat.destination,deadline)
            s.reviewed_surface=reviewed;s.reviewed_source=source_witness
            if mode=='point':
                s.point_feed=None if plat.point_then_input is True else plat.point_slot.feed
                s.point_review_opt_in=point_opt
            def selected():
                try:
                    if mode=='point' and not plat.point_then_input:
                        f=s.point_feed
                        with h.lock:
                            if f is not None and f is plat.point_slot.feed and f.matches(a.app,t) and not f.used and live_locked(lane,h,a,s):
                                s.surface=f.board.surface;s.phase='offered'
                            else:s.phase='point_missing'
                        return
                    if mode not in ('local','point') and s.destination is None:raise PermissionError('remote not commissioned')
                    if s.stop.wait(plat.focus_delay) or not live(lane,h,a,s):return
                    if s.reviewed_source is not None:
                        owner,witness=s.reviewed_source
                        if owner is not plat.point_source_owner or not owner.window_current(witness,current=lambda:live(lane,h,a,s)):
                            raise PermissionError('original reviewed window unavailable')
                    with closing(plat.open()) as raw:
                        sample=review_target(raw, lambda: live(lane,h,a,s))
                    if s.reviewed_surface is not None and sample!=s.reviewed_surface:
                        raise PermissionError('local reference source changed')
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
                                (s.phase in ('accepted','step','observation','point_shown','point_review','point_review_pending','point_handoff_closing') or s.uncertain_input)):
                            s.retire();s.phase='disconnected';return
                    s.stop.wait(min(remaining,.25))
            launch(expire)
            launch(selected)
            return {'permissionScope':s.detail(a)}
        if s is None:return None
        if s.provider is not lane._platform or (s.mode not in ('local','point') and s.provider.destination is not s.destination):
            s.retire();s.phase='cancelled'
        if s.used and (s.phase in ('accepted','step','observation','point_shown','point_review','point_review_pending','point_handoff_closing') or s.uncertain_input) and time.monotonic()>=s.page_until:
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
        if kind=='dsh_scope_pair_decide':
            card=s.point_review_card
            if (not s.used or s.mode!='point' or not s.point_review_opt_in or s.phase!='point_review'
                    or card is None or s.point_review is None or s.point is None
                    or s.point._pair_review is not s.point_review or not s.point_review.projection_live()
                    or not live_locked(lane,h,a,s) or not proof(card['reviewId'],p['reviewId'])):return None
            selection=p['selection'];choice=p['choice']
            if type(choice) is not str or type(selection) is not list:return None
            if choice=='reject':
                if selection:return None
                chosen=()
            elif choice=='confirm_both':
                if len(selection)!=2 or any(type(row) is not dict or set(row)!={'role','ordinal','sha256'}
                      or type(row['role']) is not str or type(row['ordinal']) is not int
                      or type(row['sha256']) is not str for row in selection):return None
                chosen=tuple((row['role'],row['ordinal'],row['sha256']) for row in selection)
                if chosen!=tuple((row['role'],row['ordinal'],row['sha256']) for row in card['images']):return None
            else:return None
            # ACK only means this one choice was accepted into the existing
            # point worker. The worker alone can run a new presence challenge.
            s.point_review_choice=(p['reviewId'],choice,chosen)
            s.point_review_card=None;s.phase='point_review_pending';s.point_review_signal.set()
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
        if now >= s.deadline:
            s.retire()
            s.phase = 'expired'
            return None
        if s.provider.real_batch_only is True:
            batch=getattr(s.destination,'batch',None)
            if batch is None or not batch.bind(a,s):return None
        a.status='scoped';s.used=True;s.phase='accepted';s.active_until=now+(15 if s.mode=='point' else 90);s.page_until=now+1.5
        launch(lambda:operate(lane,h,a,s))
        return {}


def launch(fn):
    threading.Thread(target=fn,name='kouwen-bound-visual-scope',daemon=True).start()


def _final_local_reference(a,s):
    # Scope still has its original short deadline and page presence. This is
    # only a handoff witness for the already shown local review. The released
    # audio source is never reopened or read through it.
    from .point_pair_review import LocalPairConfirmation
    proof=s.pair_confirmation
    f=s.point_feed
    return (s.provider.point_then_input is True and s.phase in ('point_shown','point_handoff_closing')
            and type(proof) is LocalPairConfirmation and f.app is a.app and f.task is a.task
            and proof.task_id==a.task.task_id and proof.revision==a.task.revision
            and proof.origin is not None and f.board.alive and f.board.surface==s.surface)


def _point_live(a,s):
    p=s.provider
    if p.point_slot is None:return False
    if (p.point_then_input is True and s.point_feed is None and
            callable(p.point_source_factory) and s.point_review_opt_in):
        # Only identity selection and new explicit point grant may reach this
        # pre-source stage. Never treat this as a live microphone or frame.
        return s.phase in ('selecting','offered','accepted')
    return (s.point_feed is not None and s.point_feed is p.point_slot.feed and
            (s.point_feed.matches(a.app,a.task) or _final_local_reference(a,s)))


def live_locked(lane,h,a,s):
    return (s.mode in lane.modes and lane.attempt is a and lane._platform is s.provider and a.scope is s and not a.stop.is_set() and not s.stop.is_set()
            and a.selection is h._visual_selection and a.app is h.assistant and lane.matches(h,a.task)
            and (s.mode=='local' or s.mode=='point' and _point_live(a,s) or s.destination is not None and s.provider.destination is s.destination)
            and (not s.used or time.monotonic()<s.page_until)
            and time.monotonic()<(s.active_until if s.used else s.deadline))


def live(lane,h,a,s):
    with h.lock:
        ok=live_locked(lane,h,a,s)
        if not ok:
            if s.used and s.phase not in ('cancelled','expired') and time.monotonic()>=s.page_until:
                s.phase='disconnected'
            s.retire()
        return ok


def unavailable(h,a,s):
    with h.lock:
        if a.scope is s and not s.stop.is_set():
            s.clear_media();s.phase='unavailable'


def operate(lane,h,a,s):
    from desktop.assistant import delegation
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
            # Ordinary point uses only independently commissioned sources. In
            # the isolated explicit QA ceiling this grant is separately
            # labeled as a new local mic start, never a background request.
            if not present() or not active() or not delegation.responsive(a.app,a.task):return
            owner=None;quiesce=None;released=False;turn=None
            def current():
                # No host lock while an observer holds its data lock. The original
                # private gate checks full Host/SQLite ownership again on result.
                return (not h._closing and not h._dsh_paused and not s.stop.is_set() and
                        not a.stop.is_set() and h.assistant is a.app and h._dsh_task is a.task and
                        h._visual_selection is a.selection and a.scope is s and
                        s.provider.point_slot is not None and s.provider.point_slot.feed is s.point_feed and time.monotonic()<min(s.page_until,s.active_until))
            if s.provider.point_then_input is True:
                owner=s.provider.point_source_factory(a,s,current)
                if owner is None:raise PermissionError('dedicated local source unavailable')
                try:
                    with h.lock:
                        if (not live_locked(lane,h,a,s) or not owner.feed.matches(a.app,a.task)
                                or owner.feed.board.surface!=s.surface):
                            raise PermissionError('local source changed during explicit start')
                        s.provider.point_slot.install(owner.feed)
                        s.provider.point_source_owner=owner;s.point_feed=owner.feed
                except Exception:
                    owner.close()
                    raise
            try:
                turn=s.point_feed.begin(a.app,a.task,current,present)
                if not turn:raise PermissionError('point source unavailable')
                with h.lock:
                    if not live_locked(lane,h,a,s):return
                    s.point=turn
                if owner is not None:
                    if owner.attach() is not True:raise PermissionError('local pointer source unavailable')
                    quiesce=s.provider.point_source_run(owner,current)
                    if not callable(quiesce):raise PermissionError('dedicated source runner unavailable')
                end=time.monotonic()+8
                while current() and time.monotonic()<end and not turn.done.wait(.05):pass
                if not s.point_review_opt_in:
                    if not active() or not present() or not active():return
                    image=turn.result()
                    with h.lock:
                        if live_locked(lane,h,a,s):
                            s.image='data:image/png;base64,'+base64.b64encode(image).decode('ascii') if image else None
                            s.phase='point_shown' if image else 'point_missing'
                else:
                    if not active():return
                    def owns(candidate,task,page):
                        with h.lock:
                            return (candidate is turn and task is a.task and page is s.point_review_owner
                                    and s.point is turn and live_locked(lane,h,a,s))
                    review=turn.begin_pair_review(a.task,s.point_review_owner,s.active_until,owns)
                    # This is the worker, OUTSIDE h.lock; page remains free to
                    # poll and answer the review's one fresh presence request.
                    card=review.view(a.task,s.point_review_owner) if review is not None else None
                    with h.lock:
                        if not live_locked(lane,h,a,s):return
                        if card is None or turn._pair_review is not review or not review.projection_live():
                            s.phase='point_missing';return
                        s.point_review=review;s.point_review_card=card;s.phase='point_review'
                    while current() and review.projection_live() and not s.point_review_signal.wait(.05):pass
                    with h.lock:
                        if not live_locked(lane,h,a,s):return
                        choice=s.point_review_choice;s.point_review_choice=None;s.point_review_card=None
                    if choice is None:
                        with h.lock:
                            if live_locked(lane,h,a,s):s.phase='point_missing'
                        return
                    review_id,decision,selection=choice
                    ok=review.decide(a.task,s.point_review_owner,review_id,decision,selection)
                    if not active():return
                    image=None;outcome=None
                    if ok and decision=='confirm_both':
                        receipt=review.confirmation(a.task,s.point_review_owner)
                        if receipt is not None:
                            image=turn.result()
                            if image and review.confirmation(a.task,s.point_review_owner)==receipt:
                                outcome='confirmed_local_only'
                            else:image=None
                    elif ok and decision=='reject':
                        outcome='declined'
                    if outcome=='confirmed_local_only' and s.provider.point_then_input is True:
                        owner=s.provider.point_source_owner
                        if owner is None or owner.feed is not s.point_feed:
                            raise PermissionError('missing dedicated source owner')
                        if quiesce is None or quiesce() is not True:raise PermissionError('source collection not settled')
                        quiesce=None
                        witness=owner.source_witness()
                        if witness is None:raise PermissionError('missing source witness')
                        with h.lock:
                            if not live_locked(lane,h,a,s):return
                            s.pair_confirmation=receipt
                            # Release actual capture before any new scope.
                            # No pending input consent can be accepted here.
                            s.phase='point_handoff_closing'
                        if owner.finish(witness,confirmation=receipt) is not True:
                            raise PermissionError('capture release unconfirmed')
                        released=True
                        with h.lock:
                            if not live_locked(lane,h,a,s):return
                            s.reviewed_source=(owner,witness)
                    with h.lock:
                        if live_locked(lane,h,a,s):
                            s.point_review_outcome=outcome
                            s.image='data:image/png;base64,'+base64.b64encode(image).decode('ascii') if image else None
                            s.phase='point_shown' if image else 'point_review_declined' if outcome=='declined' else 'point_missing'
            finally:
                if quiesce is not None:quiesce()
                if owner is not None and not released:owner.close()
                if turn is not None:turn.close()
                with h.lock:
                    if s.point is turn:s.point=None
                    s.point_review=None;s.point_review_card=None;s.point_review_choice=None
            return
        if s.stop.wait(s.provider.focus_delay) or not active() or not delegation.responsive(a.app,a.task) or not active():
            raise PermissionError('owner lost')
        @contextmanager
        def source():
            if not present() or not active():raise PermissionError
            if s.reviewed_source is not None:
                owner,witness=s.reviewed_source
                if owner is not s.provider.point_source_owner or not owner.window_current(witness,current=active):
                    raise PermissionError('reviewed source changed before input scope')
            with s.provider.screen_lease(),closing(s.provider.open()) as raw:
                def uncertain():
                    with h.lock:
                        s.uncertain_input=True
                        if lane.attempt is a and a.scope is s:a.visual_terminal='unknown'
                screen=BoundScreen(raw,s.surface,active,s.mode=='input',present,
                                   lambda:delegation.responsive(a.app,a.task),uncertain,
                                   batch=getattr(s.destination,'batch',None),scope=s)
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
                finally:
                    with h.lock:
                        refs.close()
                        if s.references is refs:s.references=None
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
        def review(frame,choice,can_input,**_):
            if not active():return False
            png=shot(frame)
            with h.lock:
                if not live_locked(lane,h,a,s):return False
                s.image=png;s.action=dict(choice) if choice is not None else None
                batch=getattr(s.destination,'batch',None)
                if batch is not None and not batch.proposal_allowed(s,frame,choice):
                    s.action=None;s.phase='observation';return False
                # Read-only suggestions, ask and uncertain outcomes can never
                # mint an input or completion permission.
                if s.mode!='input' or not can_input or not choice or choice['action']=='ask':
                    s.phase='observation'
                    return False
                s.action_proof=secrets.token_hex(16)
                s.action_reply=None;s.action_until=frame.captured+25;s.answer.clear();s.phase='step'
            while active() and time.monotonic()-frame.captured<25 and not s.answer.wait(.08):pass
            with h.lock:
                accepted=s.action_reply is True and live_locked(lane,h,a,s)
                s.action_proof=None;s.action_reply=None;s.clear_media()
                if accepted:s.phase='accepted'
            # Never activate/focus a target. Allow the user to switch back.
            return accepted and not s.stop.wait(s.provider.focus_delay) and active()
        status=run_linked(a.app,a.task,stop,source,steps=2,allow_input=s.mode=='input',private_review=review)
        with h.lock:
            if live_locked(lane,h,a,s):
                s.outcome=status
                if s.mode=='input':
                    a.visual_terminal='user_verified' if status=='user_verified' and not s.uncertain_input else 'unknown' if s.uncertain_input or status=='input_outcome_unknown' else 'unverified'
                if s.phase!='observation':s.clear_media()
                s.phase='finished'
    except Exception:
        unavailable(h,a,s)
    finally:
        batch=getattr(s.destination,'batch',None)
        if batch is not None:batch.revoke(s)
