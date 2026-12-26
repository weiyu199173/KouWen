"""Independent-root full desktop capability, using Freefall native Drive.

No new task owner, fixed workflow, second assistant, DSH tool or secret.
One actual user/OS permission may survive completion of multiple root tasks;
new tasks have distinct original journal identities and actual observations.
This candidate has no default launcher. A trusted native consent, published
recipient and local protection policy are mandatory before any frame transfer.
"""
from dataclasses import dataclass
import threading
import time

from desktop.assistant import delegation, visual_progress
from desktop.native.linux_qa_pointer_release import QAPointerRelease
from .freefall_native import NativeEffect, NativeRelease, NativeUnavailable


@dataclass(frozen=True, repr=False)
class DesktopDecision:
    kind: str  # action, done, needs_user
    previous: str  # none, verified, not_applied, unknown
    command: str = ''   # original Freefall parser line; no OS command/shell
    summary: str = ''   # only actual model response for original root bubble


@dataclass(frozen=True)
class DesktopVisualResult:
    task_id: str
    revision: int
    status: str
    task_released: bool
    permission_retained: bool
    uncertain_input: bool
    receipts: tuple
    readback_changed: bool = False
    model_done: bool = False
    summary: str = ''


def _yes(test):
    try:return test() is True
    except Exception:return False


class NativeDesktopCapability:
    """Trusted original root constructs exactly one instance in its launcher.

    `worker_factory` creates the verified Freefall binary client;
    `policy_factory` supplies the actual GNOME current desktop mask/permission
    (local only, no provider or persistence); `confirm_once` is a real user UI;
    `ask_factory(app,task,stop,current)` binds the configured official model to
    THIS original root task, never opens another brain/session. Its returned
    function takes (protected_png, frame_facts, receipt_summary) and returns an
    exact DesktopDecision. `review_action` is the root's actual risk gate, not
    model-controlled permission. The configured model must not accept raw
    unredacted frame or arbitrary commands.
    """
    def __init__(self,app,*,worker_factory,policy_factory,confirm_once,ask_factory,review_action,configured,release_guard):
        if type(release_guard) is not QAPointerRelease or not all(callable(x) for x in (worker_factory,policy_factory,confirm_once,ask_factory,review_action,configured)):
            raise ValueError('trusted desktop capability setup required')
        self._app=app;self._factory=worker_factory;self._policy_factory=policy_factory
        self._confirm=confirm_once;self._ask_factory=ask_factory;self._review=review_action;self._configured=configured
        self._worker=self._policy=None
        self._closed=threading.Event();self._drained=threading.Event();self._drained.set()
        self._lock=threading.Lock();self._inflight=False;self._retired=False
        self._permission=False;self._release_guard=release_guard;self._release_identity=None
        self._release_lock=threading.Lock();self._release_result=None;self._lease_watch=None

    def available(self):
        return (not self._closed.is_set() and not self._retired and _yes(self._configured)
            and (self._release_guard.absent() if self._release_identity is None else self._release_guard.current(self._release_identity)))

    def recovery_available(self):
        # Only a fresh capability without inherited permission. The native
        # per-login write-ahead release marker must be absent; known task
        # release alone is not physical seat release.
        with self._lock:
            return (self.available() and self._release_identity is None
                and self._worker is None and self._policy is None and not self._permission
                and not self._inflight and self._drained.is_set() and self._release_guard.absent())

    def permission_active(self):
        # This is only the local grant's current state; never a model request or
        # a claim of known physical-user takeover / actual task completion.
        return self.available() and self._permission and self._worker is not None and self._worker.alive()

    def permission_state(self):
        # Render only these native facts. No renderer becomes authority.
        active=self.permission_active()
        return {'permission_active':active,'operation_active':active and self._inflight,'stop_pending':not active and self._release_identity is not None}

    def _watch_permission(self,worker,policy):
        while not self._retired:
            if (self._closed.wait(.1) or not worker.alive() or _yes(policy.withdrawn) or not _yes(self._configured)
                    or self._release_identity is None or not self._release_guard.current(self._release_identity)):
                worker.request_stop()
                # Handle close exactly during the last task-finally edge.
                while not self._retired:
                    with self._lock:running=self._inflight
                    if not running:self._release_permission();break
                    time.sleep(.03)
                return

    def close(self):
        self._closed.set()
        with self._lock:worker=self._worker;inflight=self._inflight
        if worker is not None:worker.request_stop()
        if not inflight:
            self._drained.clear()
            threading.Thread(target=self._release_permission,daemon=True).start()

    def join(self,timeout=17):return self._drained.wait(timeout)

    def _release_permission(self):
        with self._release_lock:
            if self._release_result is not None:return self._release_result
            self._permission=False;self._retired=True
            with self._lock:worker,policy=self._worker,self._policy;self._worker=self._policy=None
            result=NativeRelease(False,True,True,True);policy_known=True
            try:
                if worker is not None:result=worker.close()
            except Exception:result=NativeRelease(True,False,False,False)
            try:
                if policy is not None:policy_known=policy.close() is True
            except Exception:policy_known=False
            known=result.known and policy_known
            if self._release_identity is not None:
                known=known and self._release_guard.clear_owned(self._release_identity)
                if known:self._release_identity=None
            self._release_result=known;self._drained.set()
            return known

    def run(self,app,task,stop,*,progress=None):
        def result(status,known=False,retained=False,uncertain=False,receipts=(),changed=False,done=False,summary=''):
            return DesktopVisualResult(task.task_id,task.revision,status,known,retained,uncertain,tuple(receipts),changed,done,summary)
        if (app is not self._app or type(task) is not delegation.Delegation or not isinstance(stop,threading.Event)
                or not callable(progress) or stop.is_set() or not self.available() or not delegation.current(app,task)):
            return result('awaiting_permissions',True)
        with self._lock:
            if self._inflight:return result('awaiting_permissions')
            self._inflight=True;self._drained.clear()
        receipts=[];record=None;watch_done=threading.Event();thread=None;worker=None;policy=None;ask=None
        status='unverified';changed=False;done=False;summary='';uncertain=False;task_known=False;retained=False;bound=False
        def live():return not stop.is_set() and not self._closed.is_set() and not self._retired and _yes(self._configured)
        def current():return live() and (self._release_identity is None or self._release_guard.current(self._release_identity)) and delegation.current(app,task)
        def publish(stage):
            return current() and _yes(lambda:progress(stage)) and current()
        def watch():
            # Cheap local Stop path, no repeated DB calls, no await-model lock.
            while not watch_done.wait(.03):
                if stop.is_set() or self._closed.is_set() or policy is not None and _yes(policy.withdrawn):
                    if worker is not None:worker.request_stop()
                    break
        try:
            if self._worker is None:
                if not publish('confirming') or not _yes(lambda:self._confirm(app,task,current)) or not current():
                    return result('awaiting_permissions',True)
                policy=self._policy_factory()
                if not policy.authorize_once(current) or not current():
                    try:policy.close()
                    except Exception:pass
                    return result('awaiting_permissions',True)
                with self._lock:self._policy=policy
                worker=self._factory()
                with self._lock:self._worker=worker
                thread=threading.Thread(target=watch,daemon=True);thread.start()
                if not publish('os_consent'):raise NativeUnavailable('root scope withdrawn')
                # Acquire the same per-login physical-seat marker used by the
                # existing selected-window path, before the native grant.
                self._release_identity=self._release_guard.create()
                worker.open_authorized()
                if not current() or policy.withdrawn():raise NativeUnavailable('desktop permission withdrawn')
                self._permission=True
                self._lease_watch=threading.Thread(target=self._watch_permission,args=(worker,policy),daemon=True);self._lease_watch.start()
            else:
                worker,policy=self._worker,self._policy
                thread=threading.Thread(target=watch,daemon=True);thread.start()
            if not current() or not self._permission or policy.withdrawn():raise NativeUnavailable('desktop permission inactive')
            if not publish('selected'):raise NativeUnavailable('root progress withdrawn')
            # Existing one-task original activity/receipt slot; no separate
            # memory, model task, delegation or visual journal created here.
            record,withdrawn,fence=visual_progress.begin_linked(app,task)
            worker.bind(task);bound=True
            ask=self._ask_factory(app,task,stop,lambda:current() and not withdrawn() and not policy.withdrawn())
            if not callable(ask):raise NativeUnavailable('root visual provider unavailable')
            after=0;previous=None;history=[];prior_pixels=None
            while current() and not withdrawn() and not policy.withdrawn():
                pre=policy.sample()
                frame=worker.observe(max(after,pre.epoch_started_ns))
                # Both local policy witnesses bracket the actual SOURCE PTS;
                # no frame goes to the model unless the protection epoch and
                # monitor remain stable, the source is current, and masking
                # has already taken place locally.
                post=policy.sample()
                protected=policy.protect(frame,pre,post)
                if protected is None:
                    # A changing protection epoch discards local pixels only.
                    # No model/physical retry; request a new actual observation.
                    continue
                if previous is not None:
                    if frame.pts_ns<=after:raise NativeUnavailable('post-action producer frame missing')
                    changed=changed or protected!=prior_pixels
                stage='waiting_after_observation' if previous is not None else 'waiting_model'
                if not record(stage,live=True) or not publish(stage):raise NativeUnavailable('root visual owner retired')
                if not current() or withdrawn() or policy.withdrawn():raise NativeUnavailable('desktop permission retired')
                # `ask` is the actual authorized existing root provider. It
                # receives only protected bytes and relative frame facts; no
                # raw image/history, peer/device token or credentials here.
                begin_wait=getattr(policy,'begin_wait',None);end_wait=getattr(policy,'end_wait',None)
                if callable(begin_wait):begin_wait()
                try:
                    if policy.withdrawn():raise NativeUnavailable('desktop activity takeover')
                    question=ask(protected,{'width':frame.width,'height':frame.height,'ordinal':frame.ordinal,
                        'after_action':previous is not None},tuple(history))
                finally:
                    if callable(end_wait):end_wait()
                if not current() or withdrawn() or policy.withdrawn():raise NativeUnavailable('root task withdrawn')
                if (type(question) is not DesktopDecision or question.kind not in ('action','done','needs_user')
                        or question.previous not in ('none','verified','not_applied','unknown')
                        or type(question.command) is not str or type(question.summary) is not str):raise NativeUnavailable('unknown visual proposal')
                if previous is not None:
                    if question.previous not in ('verified','not_applied'):
                        status='unverified';summary=question.summary;break
                    history[-1]={**history[-1],'state':'readback_verified' if question.previous=='verified' else 'readback_not_applied'}
                    after=0;previous=None
                elif question.previous!='none':raise NativeUnavailable('no previous native submission')
                if question.kind!='action':
                    if question.command:raise NativeUnavailable('terminal visual answer contains input')
                    done=question.kind=='done';summary=question.summary;status='needs_user_verification' if done and receipts else 'observed' if done else 'needs_user';break
                if not question.command or not record('reviewing',live=True) or not publish('reviewing'):
                    raise NativeUnavailable('native review withdrawn')
                def review(old,new,command):
                    return (current() and not withdrawn() and not policy.withdrawn()
                        and policy.admit(old,new,command,post) is True
                        and self._review(app,task,command,post,current) is True and current())
                effect=worker.action(frame,question.command,review=review,current=lambda:current() and not withdrawn() and not policy.withdrawn(),effect_gate=fence)
                if type(effect) is not NativeEffect:raise NativeUnavailable('unknown native receipt')
                receipts.append(effect.state)
                if effect.state!='submitted':
                    uncertain=effect.state=='unknown';status='input_outcome_unknown' if uncertain else 'stale_review';break
                if not record('reading_back',live=True) or not publish('reading_back'):raise NativeUnavailable('readback owner retired')
                after=effect.after_pts_ns;previous=effect;prior_pixels=protected
                history.append({'state':'submitted','command':question.command})
                # Native worker requires a producer frame after the exact
                # dispatch and cannot use this old decision again. No step count
                # or arbitrary task/provider time budget; root/OS Stop governs.
            if not current() or policy.withdrawn():status='interrupted'
            if status not in ('interrupted','input_outcome_unknown') and current():
                # Task ends but user desktop permission can remain active.
                worker.unbind();bound=False;task_known=True;retained=True
        except Exception:
            status='input_outcome_unknown' if uncertain else 'interrupted' if not live() else 'unverified'
        finally:
            if record is not None:
                outcome={'needs_user_verification':'unverified','observed':'unverified','needs_user':'needs_user','stale_review':'stale_review','input_outcome_unknown':'input_outcome_unknown','interrupted':'interrupted'}.get(status,'unverified')
                try:
                    if record(outcome) is not True:task_known=False;status='unverified';done=False;summary=''
                except Exception:task_known=False;status='unverified';done=False;summary=''
            if ask is not None:
                try:
                    reset=getattr(ask,'reset',None)
                    if callable(reset):reset()
                except Exception:task_known=False
            if not task_known or not retained or uncertain or stop.is_set() or self._closed.is_set() or policy is not None and _yes(policy.withdrawn) or worker is not None and not worker.alive():
                if worker is not None or self._worker is not None or self._policy is not None:
                    task_known=self._release_permission() and not uncertain
                    retained=False
                if bound and not task_known:uncertain=True
            watch_done.set()
            if thread is not None:thread.join(.2)
            with self._lock:self._inflight=False;self._drained.set()
        return result(status,task_known,retained,uncertain,receipts,changed,done,summary)


def build_native_full_desktop(app, *, executable, sha256, ask_factory, review_action,
                              confirm_once, show_policy_code, configured, excluded=()):
    """Real Linux/GNOME setup for the trusted original native launcher only.

    `confirm_once` is the product's actual local whole-desktop/recipient UI.
    `show_policy_code` displays the one-time actual Shell protection request.
    No new task or native system permission is opened by this factory.
    """
    from .root_visual import _native_environment
    from .desktop_policy import GnomeDesktopProtection
    from .freefall_native import NativeFreefallWorker
    environment=_native_environment()
    if environment is None:return None
    address,runtime=environment
    return NativeDesktopCapability(app,worker_factory=lambda:NativeFreefallWorker(executable,sha256),
        policy_factory=lambda:GnomeDesktopProtection(address,show_policy_code,excluded=excluded),
        confirm_once=confirm_once,ask_factory=ask_factory,review_action=review_action,
        configured=configured,release_guard=QAPointerRelease(runtime))
