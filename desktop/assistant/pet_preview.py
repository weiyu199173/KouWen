"""One local start slot owned by the existing Host. No device/model defaults."""
from dataclasses import dataclass, field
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


class PetPreview:
    def __init__(self):
        self.attempt=None
        self._selected_platform=None
        # Production never supplies real capture, SDK or input here (2.2).
        # Tests supply only in-memory screen and model through the same runner.
        self._fixture_source=None

    @property
    def _platform(self):
        # Ordinary text-only Hosts need not load an image library or device.
        if self._selected_platform is None:
            from desktop.dsh_visual.pet_scope import Platform
            self._selected_platform=Platform()
        return self._selected_platform

    @_platform.setter
    def _platform(self,value):
        self._selected_platform=value

    def retire(self, task):
        a=self.attempt
        if a is not None and a.task is task:
            a.stop.set()
            if a.scope:a.scope.retire()
            a.status='cancelled'

    @staticmethod
    def matches(h,t):
        return (h._task_matches(t) and not h._dsh_paused and h._local_reply is None
                and h._dsh_lane_visible_locked() and delegation.current(h.assistant,t))

    def current(self,h,t):
        a=self.attempt
        if a is None:return None
        if (a.task is not t or h.assistant is not a.app or h._visual_selection is not a.selection):
            a.stop.set()
            self.attempt=None
            return None
        if a.status=='offered' and time.monotonic()>=a.deadline:
            a.stop.set()
            self.attempt=None
            return None
        return a

    def view(self,h,t):
        if not self.matches(h,t):return None
        a=self.current(h,t)
        return dict(taskId=t.task_id,revision=t.revision,status=a.status if a else 'ready')

    def command(self,h,p):
        kind=p.get('kind')
        if type(kind) is str and kind in SCOPE_KINDS:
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
                from desktop.dsh_visual.pet_scope import proof
                if (a is None or a.task is not t or type(p['revision']) is not int or
                        p['revision']!=t.revision or p['taskId']!=t.task_id or not proof(a.proof,p['offerId'])):return None
                if a.scope:a.scope.retire()
                a.stop.set()
                if not a.started:self.attempt=None
                else:a.status='cancelled'
                return {}
            if (not self.matches(h,t) or type(p['revision']) is not int or p['revision']!=t.revision
                    or type(p['taskId']) is not str or p['taskId']!=t.task_id):return None
            a=self.current(h,t)
            if kind=='dsh_preview_prepare':
                if a is not None or not delegation.allow_followup(h.assistant,t):return None
                if t.goal!=t.original_goal and len(t.goal)+len(t.original_goal)>2000:return None
                a=self.attempt=Attempt(t,h.assistant,h._visual_selection,time.monotonic()+30)
                return dict(previewOffer=dict(offerId=a.proof,taskId=t.task_id,revision=t.revision,
                                              project=t.project,goal=t.goal,originalGoal=t.original_goal))
            if (a is None or type(p['offerId']) is not str or len(p['offerId'])!=32
                    or not p['offerId'].isascii() or not secrets.compare_digest(a.proof,p['offerId'])):return None
            if a.started or a.status!='offered' or not delegation.allow_followup(h.assistant,t):return None
            a.started=True;a.status='starting'
            source=self._fixture_source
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
