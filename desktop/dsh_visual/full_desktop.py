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
import secrets

from desktop.assistant import delegation, visual_progress, task_history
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
    admission_reason: str = ''  # fixed local diagnosis only, no raw exception/goal

# No task text, paths, identifiers, frames, codes or credentials.
ADMISSION_MESSAGES={
    'helper_unavailable':'目前无法连接桌面保护服务，请核对GNOME扩展后再试。',
    'consent_cancelled':'本次桌面授权未确认，没有操作电脑。',
    'owner_changed':'本次任务或授权已变化，没有开始电脑操作。',
    'policy_not_admitted':'无法打开桌面保护确认，请关闭其他系统授权弹窗后再试。',
    'policy_cancelled':'桌面保护授权已取消或撤回，没有操作电脑。',
    'policy_timeout':'等待桌面保护授权超时，没有操作电脑。',
    'policy_unavailable':'桌面保护状态未能核实，没有操作电脑。',
    'worker_unavailable':'本机桌面操作服务未能启动，没有操作电脑。',
    'portal_unconfirmed':'系统屏幕或键鼠授权未完成或未核实，没有继续操作电脑。',
    'grant_unconfirmed':'电脑授权或任务绑定未能核实，没有继续操作电脑。',
    'native_proposal_invalid':'本次操作提议未通过本机核对。',
    'native_before_review':'原生桌面服务未能核对本次操作，没有发送键鼠输入。',
    'review_frame_unavailable':'没有核实用于本次操作的最新画面。',
    'policy_epoch_changed':'桌面保护范围或焦点已变化，未发送本次操作。',
    'protected_or_invalid_target':'目标在保护范围内，或坐标、按键格式未通过核对，没有发送本次操作。',
    'review_target_changed':'操作目标的画面已变化，没有发送本次操作。',
    'local_review_denied':'本机操作权限未通过最后的核对。',
    'local_review_failed':'本机未能完成操作目标核对。',
    'root_review_denied':'当前任务、桌面授权或键鼠焦点未通过核对。',
    'native_before_write_gate':'画面或原生桌面状态在操作前已变化，没有发送本次操作。',
    'receipt_reserve_denied':'本机未能建立操作回执，没有发送本次操作。',
    'receipt_gate_denied':'本机操作回执未通过当前任务核对，没有发送本次操作。',
    'owner_ack_denied':'任务最后的授权确认未通过，没有发送本次操作。',
    'native_before_write':'原生桌面服务确认此次没有发送键鼠输入。',
    'native_channel_failed':'本机桌面操作连接中断，未确认开始本次操作。',
}
def admission_message(reason):
    return ADMISSION_MESSAGES.get(reason,'') if type(reason) is str else ''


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
    def __init__(self,app,*,worker_factory,policy_factory,confirm_once,ask_factory,review_action,configured,release_guard,track_lease=False):
        if type(release_guard) is not QAPointerRelease or not all(callable(x) for x in (worker_factory,policy_factory,confirm_once,ask_factory,review_action,configured)):
            raise ValueError('trusted desktop capability setup required')
        self._app=app;self._factory=worker_factory;self._policy_factory=policy_factory
        self._confirm=confirm_once;self._ask_factory=ask_factory;self._review=review_action;self._configured=configured
        self._worker=self._policy=None
        self._closed=threading.Event();self._drained=threading.Event();self._drained.set()
        self._lock=threading.Lock();self._inflight=False;self._retired=False
        self._permission=False;self._release_guard=release_guard;self._release_identity=None
        self._release_lock=threading.Lock();self._release_result=None;self._lease_watch=None
        if type(track_lease) is not bool:raise ValueError("exact lease tracking mode")
        self._track_lease=track_lease;self._lease_nonce=None;self._lease_bindings=[]
        self._retained_task=None
        self._setup={'stage':'idle','reason':'none','protocol':0}

    def setup_diagnostic(self):return dict(self._setup)
    def _setup_note(self,stage,reason='none',protocol=None):
        self._setup={'stage':stage,'reason':reason,'protocol':self._setup['protocol'] if protocol is None else protocol}

    def available(self):
        return (not self._closed.is_set() and not self._retired and _yes(self._configured)
            and (self._release_guard.absent() if self._release_identity is None else self._release_guard.current(self._release_identity)))

    def recovery_available(self,recovery=None):
        # A retained permission is reusable ONLY by the exact original live
        # native object whose actual worker unbound that old known task.
        binding=getattr(recovery,'lease',None)
        with self._lock:
            if binding is not None and binding.state=='retained':
                return (self._track_lease and self.available() and self._permission and not self._inflight
                    and self._drained.is_set() and self._retained_task==recovery.task
                    and binding in self._lease_bindings and binding.lease_id==self._lease_nonce
                    and self._worker is not None and self._worker.alive() and self._worker._task is None
                    and self._policy is not None and not _yes(self._policy.withdrawn)
                    and self._release_identity is not None and self._release_guard.current(self._release_identity))
            # A fresh permission never inherits an unknown physical grant.
            return (self.available() and self._release_identity is None
                and self._worker is None and self._policy is None and not self._permission
                and not self._inflight and self._drained.is_set() and self._release_guard.absent())

    def reopen_available(self):
        # A later explicit task may build a fresh native object only after
        # actual positive closure of this exact former grant. Not an auto-open.
        with self._lock:
            return (self._retired and self._release_result is True and self._drained.is_set()
                and not self._inflight and not self._permission and self._worker is None
                and self._policy is None and self._release_identity is None
                and self._release_guard.absent() and _yes(self._configured))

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
                # Save the same actual lease closure *before* clearing the
                # exact marker. A missing write cannot open another seat.
                # Only real worker/policy close already confirmed above and
                # the original marker identity may establish this fact.
                known=known and self._release_guard.current(self._release_identity)
                if known and self._track_lease and self._lease_bindings:
                    known=False
                    for _ in range(3):  # retry local idempotent metadata ONLY
                        if task_history.record_visual_lease_release(self._app,tuple(self._lease_bindings),self._lease_nonce):
                            known=True;break
                        time.sleep(.05)
                known=known and self._release_guard.clear_owned(self._release_identity)
                if known:self._release_identity=None
            self._retained_task=None
            self._release_result=known;self._drained.set()
            return known

    def run(self,app,task,stop,*,progress=None):
        def result(status,known=False,retained=False,uncertain=False,receipts=(),changed=False,done=False,summary='',reason=''):
            return DesktopVisualResult(task.task_id,task.revision,status,known,retained,uncertain,tuple(receipts),changed,done,summary,reason)
        if (app is not self._app or type(task) is not delegation.Delegation or not isinstance(stop,threading.Event)
                or not callable(progress) or stop.is_set() or not self.available() or not delegation.current(app,task)):
            return result('awaiting_permissions',True)
        with self._lock:
            if self._inflight:return result('awaiting_permissions')
            self._inflight=True;self._drained.clear();self._retained_task=None
        receipts=[];record=None;watch_done=threading.Event();thread=None;worker=None;policy=None;ask=None
        # A repeated pre-write obstacle is a reason to stop, not to keep
        # charging for unchanged proposals. This is not a task/action quota.
        reobserved=set()
        status='unverified';changed=False;done=False;summary='';uncertain=False;task_known=False;retained=False;bound=False;admission_stage='helper_check';admission_reason=''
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
        def preinput_failure(reason):
            # No worker/portal has been opened. Retire only this exact
            # temporary policy once, with an actual release witness. A
            # known cancelled setup stays reusable for a later explicit
            # request; unknown cleanup must not be retried or called known.
            nonlocal policy
            known=policy is None
            if policy is not None:
                try:known=policy.close() is True
                except Exception:known=False
                with self._lock:self._policy=None
                policy=None
            if not known:
                self._retired=True;self._release_result=False
            self._setup_note('setup_ended',reason)
            return result('awaiting_permissions' if known else 'unverified',known,reason=reason)
        try:
            if self._worker is None:
                self._setup_note('helper_check',protocol=0)
                if not publish('confirming'):return preinput_failure('owner_changed')
                try:policy=self._policy_factory()
                except Exception:return preinput_failure('helper_unavailable')
                with self._lock:self._policy=policy
                modal=_yes(getattr(policy,'shell_consent_available',lambda:False))
                if modal:
                    admission_stage='shell_confirmation';self._setup_note(admission_stage,protocol=2)
                    # Actual v5 Shell modal is the only product permission
                    # prompt. No GTK dialog is invoked in this branch.
                    approved=_yes(lambda:policy.authorize_task(app,task,current))
                else:
                    admission_stage='native_confirmation';self._setup_note(admission_stage,protocol=1)
                    if not _yes(lambda:self._confirm(app,task,current)):
                        return preinput_failure('consent_cancelled' if current() else 'owner_changed')
                    if not current():return preinput_failure('owner_changed')
                    admission_stage='shell_confirmation';self._setup_note(admission_stage)
                    approved=_yes(lambda:policy.authorize_once(current))
                if not approved or not current():
                    get_reason=getattr(policy,'setup_reason',lambda:'policy_unavailable')
                    reason=get_reason() if current() else 'owner_changed'
                    if not admission_message(reason):reason='policy_unavailable'
                    return preinput_failure(reason)
                admission_stage='worker_start';self._setup_note(admission_stage)
                worker=self._factory()
                with self._lock:self._worker=worker
                thread=threading.Thread(target=watch,daemon=True);thread.start()
                admission_stage='portal_confirmation';self._setup_note(admission_stage)
                if not publish('os_consent'):raise NativeUnavailable('root scope withdrawn')
                # Acquire the same per-login physical-seat marker used by the
                # existing selected-window path, before the native grant.
                self._release_identity=self._release_guard.create()
                self._lease_nonce=secrets.token_hex(16)
                worker.open_authorized()
                if not current() or policy.withdrawn():raise NativeUnavailable('desktop permission withdrawn')
                self._permission=True
                self._setup_note('permission_active')
                self._lease_watch=threading.Thread(target=self._watch_permission,args=(worker,policy),daemon=True);self._lease_watch.start()
            else:
                worker,policy=self._worker,self._policy
                thread=threading.Thread(target=watch,daemon=True);thread.start()
            admission_stage='task_bind';self._setup_note(admission_stage)
            if not current() or not self._permission or policy.withdrawn():raise NativeUnavailable('desktop permission inactive')
            if not publish('selected'):raise NativeUnavailable('root progress withdrawn')
            # Existing one-task original activity/receipt slot; no separate
            # memory, model task, delegation or visual journal created here.
            record,withdrawn,fence=visual_progress.begin_linked(app,task)
            worker.bind(task);bound=True;self._setup_note('task_bound')
            ask=self._ask_factory(app,task,stop,lambda:current() and not withdrawn() and not policy.withdrawn())
            if not callable(ask):raise NativeUnavailable('root visual provider unavailable')
            after=0;previous=None;history=[];prior_pixels=None
            while current() and not withdrawn() and not policy.withdrawn():
                self._setup_note('observe',self._setup['reason'] if reobserved else 'none')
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
                self._setup_note(stage,self._setup['reason'] if reobserved else 'none')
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
                    done=question.kind=='done';summary=question.summary;status='needs_user_verification' if done and 'submitted' in receipts else 'observed' if done else 'needs_user';break
                if not question.command or not record('reviewing',live=True) or not publish('reviewing'):
                    raise NativeUnavailable('native review withdrawn')
                self._setup_note('reviewing')
                review_reason='none'
                def review(old,new,command):
                    nonlocal review_reason
                    if not current() or withdrawn() or policy.withdrawn():
                        review_reason='owner_changed';return False
                    if policy.admit(old,new,command,post) is not True:
                        code=getattr(policy,'review_reason',lambda:'local_review_denied')()
                        review_reason=code if code in ('owner_changed','review_frame_unavailable','policy_epoch_changed',
                            'protected_or_invalid_target','review_target_changed') else 'local_review_denied'
                        return False
                    if self._review(app,task,command,post,current) is not True:
                        review_reason='root_review_denied';return False
                    if not current():review_reason='owner_changed';return False
                    return True
                effect=worker.action(frame,question.command,review=review,current=lambda:current() and not withdrawn() and not policy.withdrawn(),effect_gate=fence)
                if type(effect) is not NativeEffect:raise NativeUnavailable('unknown native receipt')
                receipts.append(effect.state)
                if effect.state!='submitted':
                    uncertain=effect.state=='unknown'
                    status='input_outcome_unknown' if uncertain else 'stale_review'
                    if not uncertain:
                        cause=review_reason if effect.reason=='local_review_denied' and review_reason!='none' else effect.reason
                        cause=cause if admission_message(cause) else 'native_before_review'
                        # An exact negative pre-write result is NOT a possibly
                        # submitted operation. Discard the proposal and ask the
                        # same authorized model on a new actual producer frame.
                        # No old command is stored or reissued; no unknown or
                        # permission denial can enter this branch.
                        if (cause in ('policy_epoch_changed','review_target_changed','native_before_write_gate')
                                and cause not in reobserved and effect.review_pts_ns>=frame.pts_ns
                                and current() and not withdrawn() and not policy.withdrawn() and worker.alive()):
                            reobserved.add(cause);after=effect.review_pts_ns
                            self._setup_note('reobserving',cause)
                            continue
                        admission_reason=cause
                        self._setup_note('action_not_sent',cause)
                    break
                reobserved.clear()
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
            if not bound and not receipts:
                admission_reason={'helper_check':'helper_unavailable','shell_confirmation':'policy_unavailable',
                    'native_confirmation':'owner_changed','worker_start':'worker_unavailable',
                    'portal_confirmation':'portal_unconfirmed','task_bind':'grant_unconfirmed'}.get(admission_stage,'grant_unconfirmed')
                self._setup_note('setup_ended',admission_reason)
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
            if (task_known and retained and not uncertain and not stop.is_set() and not self._closed.is_set()
                    and self._track_lease):
                binding=task_history.bind_visual_retained(app,task,self._lease_nonce)
                if binding is None:
                    # Without exact original durable task binding, retain no
                    # permission that could later trap an unknown task.
                    retained=False
                else:
                    self._lease_bindings.append(binding);self._retained_task=task
            if not task_known or not retained or uncertain or stop.is_set() or self._closed.is_set() or policy is not None and _yes(policy.withdrawn) or worker is not None and not worker.alive():
                if worker is not None or self._worker is not None or self._policy is not None:
                    task_known=self._release_permission() and not uncertain
                    retained=False
                if bound and not task_known:uncertain=True
            watch_done.set()
            if thread is not None:thread.join(.2)
            with self._lock:self._inflight=False;self._drained.set()
        if admission_reason and task_known and not receipts and not uncertain:status='awaiting_permissions'
        if not admission_reason:self._setup_note('task_ended')
        return result(status,task_known,retained,uncertain,receipts,changed,done,summary,admission_reason)


def build_native_full_desktop(app, *, executable, sha256, ask_factory, review_action,
                              confirm_once, show_policy_code, configured, excluded=(),track_lease=False):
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
        configured=configured,release_guard=QAPointerRelease(runtime),track_lease=track_lease)
