"""One local start slot owned by the existing Host. No device/model defaults."""
from dataclasses import dataclass, field
import math
import secrets
import threading
import time
from desktop.assistant import delegation

SCOPE_KINDS=frozenset('dsh_scope_'+s for s in ('prepare','read','grant','step','discard','presence'))


@dataclass(eq=False)
class Attempt:
    task: object
    app: object
    selection: object
    deadline: float
    proof: str=field(default_factory=lambda:secrets.token_hex(16),repr=False)
    stop: threading.Event=field(default_factory=threading.Event,repr=False)
    status: str='offered'
    started: bool=False
    scope: object=None
    local_only: bool=False
    pair: object=field(default=None,repr=False)
    scope_veto_until: float|None=field(default=None,repr=False)
    parent_veto_check: object=field(default=None,repr=False)

    def can_review_again(self):
        # A specifically parent-bound attempt cannot escape its one-way
        # veto by recreating an offer for this very same task revision.
        return (self.parent_veto_check is None and self.local_only
                and (self.scope is None or not self.scope.used) and self.status in ('expired', 'cancelled'))

    def parent_veto_current(self):
        # Check only the trusted, in-process additional veto witness. This
        # is NEVER permission, nor a reason to resume a retired attempt.
        check=self.parent_veto_check
        if check is None:return True
        if self.stop.is_set():return False
        try:ok=check() is True
        except Exception:ok=False
        if not ok:self.stop.set()
        return ok and not self.stop.is_set()


class PetPreview:
    def __init__(self, access=None, *, enabled=True, paired_fixture=False):
        if (type(enabled) is not bool or type(paired_fixture) is not bool
                or not enabled and access is not None or paired_fixture and (not enabled or access is None)):
            raise ValueError('invalid preview configuration')
        self.enabled=enabled
        self.paired_fixture=paired_fixture
        self.attempt=None
        # No native rollout until the original window and device pass review.
        self._platform = None
        self.modes = frozenset()
        if access is not None:
            from desktop.dsh_visual.pet_scope import ScopeAccess
            if type(access) is not ScopeAccess:
                raise TypeError('expected trusted ScopeAccess')
            self._platform = access.platform
            self.modes = access.modes
        # Production never supplies real capture, SDK or input here (2.2).
        # Tests supply only in-memory screen and model through the same runner.
        self._fixture_source=None

    def bind_scope_veto(self,h,task,deadline,*,parent_current=None):
        """Narrow one exact voice attempt; never provide a permission.

        Trusted in-process owner only, before any Scope exists. The returned
        one-way setter vetoes this existing Attempt, never a successor. It is
        not a task Stop confirmation, capture/source permit, or new grant.
        """
        try:
            valid=type(deadline) in (int,float) and math.isfinite(deadline)
        except OverflowError:
            return None
        if not valid or parent_current is not None and not callable(parent_current):return None
        with h.lock:
            a=self.attempt
            if (h._pet_preview is not self or not self.enabled or self._platform is None
                    or type(task) is not delegation.Delegation or task.source!="voice"
                    or a is None or a.task is not task or a.app is not h.assistant
                    or a.selection is not h._visual_selection or a.status!="awaiting_permissions"
                    or a.started is not True or a.local_only is not True or a.scope is not None
                    or a.scope_veto_until is not None or a.parent_veto_check is not None
                    or a.stop.is_set() or not self.matches(h,task)):
                return None
            # Check the original offer and external cap *after* the original
            # exact delegation witness. Neither can be prolonged here.
            now=time.monotonic()
            try:
                current=(type(a.deadline) in (int,float) and math.isfinite(a.deadline)
                         and now<min(a.deadline,deadline))
            except OverflowError:
                return None
            if not current or a.stop.is_set():return None
            if parent_current is not None:
                try:live=parent_current() is True
                except Exception:live=False
                if not live or a.stop.is_set() or time.monotonic()>=min(a.deadline,deadline):return None
            a.scope_veto_until=deadline
            a.parent_veto_check=parent_current
            return a.stop.set

    def retire(self, task):
        a=self.attempt
        if a is not None and a.task is task:
            a.stop.set()
            if a.scope:a.scope.retire()
            a.status='cancelled'

    @staticmethod
    def _observe_parent_veto(a):
        # Original Host lock required for retiring scope/media. The local
        # setter itself never waits for this cleanup. Check even before a
        # failed delegation/file witness could hide an observed config loss.
        if a is None or a.parent_veto_check is None or a.parent_veto_current():
            return True
        if a.scope:a.scope.retire()
        a.status='cancelled'
        return False

    @staticmethod
    def matches(h,t):
        lane=h._pet_preview
        a=lane.attempt
        if (a is not None and a.task is t and h._dsh_task is t
                and not lane._observe_parent_veto(a)):
            return False
        if lane.paired_fixture:
            pair=h.dsh.visual_for(h,t)
            if pair is None or a is not None and (a.pair is not pair or pair.attempt is not a):
                return False
            return (h._dsh_paired_visual_fixture and h._task_matches(t) and not h._dsh_paused
                    and h._dsh_lane_visible_locked() and delegation.current(h.assistant,t)
                    and pair.for_host(h,t))
        return (h._task_matches(t) and not h._dsh_paused and h._local_reply is None
                and h._dsh_lane_visible_locked() and delegation.current(h.assistant,t))

    def current(self,h,t):
        a=self.attempt
        if a is None:return None
        if (a.task is not t or h.assistant is not a.app or h._visual_selection is not a.selection):
            a.stop.set()
            if a.scope:a.scope.retire()
            self.attempt=None
            return None
        if not self._observe_parent_veto(a):return a
        if (a.local_only and a.status in ('starting', 'awaiting_permissions')
                and time.monotonic() >= a.deadline):
            if a.scope:
                a.scope.retire()
            a.stop.set()
            a.status = 'expired'
        if a.status=='offered' and time.monotonic()>=a.deadline:
            a.stop.set()
            self.attempt=None
            return None
        return a

    def view(self,h,t):
        a=self.attempt
        if a is not None and a.task is t and not self._observe_parent_veto(a):return None
        if not self.enabled or not self.matches(h,t):return None
        a=self.current(h,t)
        view = dict(taskId=t.task_id, revision=t.revision, status=a.status if a else 'ready')
        if a and a.can_review_again() and delegation.allow_followup(h.assistant, t):
            view['canReviewAgain'] = True
        if self._platform is not None:
            view['scopeAvailable'] = True
            view['scopeModes'] = sorted(self.modes)
        return view

    def command(self,h,p):
        a=self.attempt
        if a is not None and a.parent_veto_check is not None:
            # Before the existing disabled/platform/SQLite early exits:
            # a real observed incompatible configuration must not revive
            # this bound attempt if the configuration is later restored.
            with h.lock:
                if self.attempt is a:self._observe_parent_veto(a)
        if not self.enabled:return None
        kind=p.get('kind')
        if type(kind) is str and kind in SCOPE_KINDS:
            if self._platform is None:
                return None
            from desktop.dsh_visual.pet_scope import scope_command
            return scope_command(self,h,p)
        base={'kind','taskId','revision'}
        if kind not in ('dsh_preview_prepare','dsh_preview_start','dsh_preview_cancel'):return None
        if set(p)!=(base if kind=='dsh_preview_prepare' else base|{'offerId'}):return None
        with h.lock:
            t=h._dsh_task
            if kind=='dsh_preview_cancel':
                # Revocation does not need a healthy archive or a fresh model
                # admission. The private token can only veto this exact slot.
                a=self.attempt
                if (a is None or a.task is not t or type(p['revision']) is not int or
                        p['revision']!=t.revision or p['taskId']!=t.task_id or type(p['offerId']) is not str
                        or len(p['offerId'])!=32 or not p['offerId'].isascii()
                        or not secrets.compare_digest(a.proof,p['offerId'])):return None
                if a.scope:a.scope.retire()
                a.stop.set()
                if not a.started:self.attempt=None
                else:a.status='cancelled'
                return {}
            if (not self.matches(h,t) or type(p['revision']) is not int or p['revision']!=t.revision
                    or type(p['taskId']) is not str or p['taskId']!=t.task_id):return None
            a=self.current(h,t)
            if kind=='dsh_preview_prepare':
                if a is not None and not a.can_review_again():return None
                if not delegation.allow_followup(h.assistant,t):return None
                if t.goal!=t.original_goal and len(t.goal)+len(t.original_goal)>2000:return None
                a=Attempt(t,h.assistant,h._visual_selection,time.monotonic()+30)
                if self.paired_fixture:
                    pair=h.dsh.visual_for(h,t)
                    if pair is None or not pair.bind_attempt(a):return None
                    a.pair=pair
                    a.scope_veto_until=pair.deadline
                    a.parent_veto_check=pair.current
                    a.deadline=min(a.deadline,pair.deadline)
                self.attempt=a
                return dict(previewOffer=dict(offerId=a.proof,taskId=t.task_id,revision=t.revision,
                                              project=t.project,goal=t.goal,originalGoal=t.original_goal))
            if (a is None or type(p['offerId']) is not str or len(p['offerId'])!=32
                    or not p['offerId'].isascii() or not secrets.compare_digest(a.proof,p['offerId'])):return None
            if a.started or a.status!='offered' or not delegation.allow_followup(h.assistant,t):return None
            a.started=True;a.status='starting'
            source=self._fixture_source
            # Keep the original 30-second deadline. Only a metadata-only run
            # may be replaced, never a provider run with possible effects.
            a.local_only = source is None
            def withdrawn():
                with h.lock:
                    lost=(self.attempt is not a or h._visual_selection is not a.selection or
                          not self.matches(h,t))
                    if lost:a.stop.set()   # A retired lane cannot become current again for this attempt.
                    return lost
            def work():
                observed=[]
                try:
                    from desktop.dsh_visual.__main__ import Stop
                    from desktop.dsh_visual.linked import run_linked
                    stop=Stop();stop.revoked=lambda: a.stop.is_set() or withdrawn()
                    status=run_linked(a.app,t,stop,source,steps=1,
                                      reviewer=lambda:observed.append(True))
                    if status=='awaiting_permissions':result=status
                    elif observed and status in ('stopped','needs_user'):result='previewed'
                    else:result='unavailable'
                except Exception:
                    result='unavailable'
                with h.lock:
                    if (self.attempt is a and a.status=='starting' and not a.stop.is_set() and
                            h._visual_selection is a.selection and self.matches(h,t)):
                        a.status=result
            try:threading.Thread(target=work,name='kouwen-supervised-preview',daemon=True).start()
            except RuntimeError:a.stop.set();a.status='unavailable';return None
            return {}
