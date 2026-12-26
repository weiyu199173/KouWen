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
from .product_desktop_consent import ProductDesktopConsent
from .freefall_native import NativeEffect, NativeRelease, NativeUnavailable, NativeObservationUnavailable
from .original_portal_policy import OriginalPortalPolicy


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
    'keyboard_focus_unavailable':'桌面当前没有核实可接收键盘的应用或输入框，未发送按键。',
    'keyboard_focus_protected':'当前键盘焦点属于已保护内容，没有发送按键。',
    'keyboard_syntax_invalid':'键盘操作格式未通过核对，没有发送按键。',
    'pointer_syntax_invalid':'指针操作格式未通过核对，没有发送输入。',
    'pointer_outside_observation':'操作坐标不在本次实际画面内，没有发送输入。',
    'pointer_protected_target':'操作位置碰到实际保护区域，没有发送输入。',
    'pointer_protected_drag':'拖动路径穿过实际保护区域，没有发送输入。',
    'action_kind_unsupported':'本机尚未支持这类电脑操作，没有发送输入。',
    'app_selection_unavailable':'未选中本机已核实的注册应用，没有启动。',
    'app_registration_changed':'本机应用注册信息已经变化，没有启动。',
    'app_launch_unconfirmed':'本机应用启动请求的结果尚未核实，不会自动重复。',
    'app_window_unavailable':'没能核实该应用的现有窗口或未运行状态，没有启动。',
    'app_already_focused':'该应用已是当前窗口，没有重复打开。',
    'app_activation_not_sent':'本次应用切换在发送前已拦下。',
    'app_readback_unavailable':'已提交应用启动或切换请求，但尚未核实窗口。',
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
    'task_journal':'本次任务的本机核对记录未能建立。',
    'native_bind':'本机桌面服务未确认接收本次任务。',
    'provider_bind':'已配置视觉服务未能接收本次任务。',
    'policy_before_capture':'读取画面前未能核对本机桌面保护状态。',
    'native_capture':'本机未取得当前桌面的可核实画面。',
    'policy_after_capture':'读取画面后未能核对本机桌面保护状态。',
    'protected_frame':'本机未能建立可安全发送的受保护画面。',
    'root_progress':'本次视觉任务的当前归属未通过核对。',
    'visual_provider':'本次视觉模型未取得可核实的答复。',
    'model_decision':'本次视觉模型答复未通过操作提议核对。',
    'native_input':'本次原生操作连接或回执未核实。',
    'native_unbind':'本机桌面服务未确认本次任务解绑。',
    'desktop_activity':'检测到本人桌面活动，已停止本次旧操作提议。',
    'task_change_requested':'已停止旧任务的后续操作，保留真实已提交记录。',
    'desktop_activity_unverified':'本机活动状态未核实，已停止本次旧操作提议。',
    'policy_revoked':'桌面控制权限已撤回。',
    'local_closed':'已请求关闭电脑操作。',
    'provider_scope_retired':'本次视觉模型任务的归属或授权已变化。',
    'provider_body_invalid':'本次受保护的模型图像请求未通过本机校验。',
    'provider_observation_old':'本次模型请求需要新的实际画面。',
    'provider_socket_unconfirmed':'本机与已配置视觉模型的私有连接未确认。',
    'provider_peer_unconfirmed':'已配置视觉模型的原进程身份未确认。',
    'provider_body_transfer':'本次视觉请求的私有传输未核实。',
    'provider_ready_unconfirmed':'本次视觉请求的模型连接尚未确认就绪。',
    'provider_owner_unconfirmed':'本次视觉模型请求没有通过当前任务归属核验。',
    'provider_result_unconfirmed':'视觉模型的答复未通过本机完整性和归属核验。',
    'provider_claim_unconfirmed':'本次视觉模型请求未通过原任务受理核验。',
    'provider_authorization_unconfirmed':'已配置视觉模型的官方授权未核实。',
    'provider_body_unconfirmed':'本次受保护图像请求未通过原服务核验。',
    'provider_tls_unconfirmed':'已配置视觉模型的安全连接未核实。',
    'provider_permit_unconfirmed':'本次视觉模型发送许可未核实。',
    'provider_response_unconfirmed':'已配置视觉模型未返回可核实的结果。',
    'provider_decision_invalid':'视觉模型答复未通过电脑操作提议核验。',
    'original_observation_identity':'本机没有核实原电脑任务的同一观察来源。',
    'original_frame_witness':'本次模型画面与实际桌面观察不一致，未发送输入。',
    'original_frame_encode':'当前已保护的桌面画面未能转换为原Freefall图像。',
    'original_display_changed':'屏幕布局已变化，原操作的坐标需要重新核实。',
    'original_session_start':'原Freefall会话未能建立或完成原协议握手。',
    'original_recipient_check':'原Freefall实际模型接收方未通过当前授权核对。',
    'original_frame_send':'本次已保护的桌面画面未能送达原Freefall会话。',
    'original_task_send':'原Freefall会话未确认接收本次任务。',
    'original_result_ack':'原Freefall未能核实本次原生操作的回执。',
    'original_event_receive':'原Freefall会话的当前事件连接中断。',
    'original_event_invalid':'原Freefall事件结构或当前会话身份未通过核对。',
    'original_command_invalid':'原Freefall操作格式未通过当前核对。',
    'original_command_duplicate':'检测到重复的原Freefall操作编号，未重复执行。',
    'original_command_future':'原Freefall操作引用了尚未取得的观察，未执行。',
    'original_command_review':'原Freefall操作与当前保护画面核对失败。',
    'original_confirm':'原Freefall本次重要操作的用户确认未能核实。',
    'original_task_state':'原Freefall任务状态未通过当前会话核对。',
    'original_draw_result':'原Freefall本次屏幕标记未取得实际绘制回执。',
    'original_owner_retired':'原Freefall任务或用户桌面授权已变化。',
    'original_session_closed':'原Freefall会话已关闭。',
    'original_session_stopped':'原Freefall已收到停止请求。',
    'original_brain_closed':'原Freefall处理服务已关闭。',
    'original_session_scope_unconfirmed':'原Freefall本次实际会话连接尚未核实。',
    'original_session_descriptor_changed':'原Freefall原会话的实际显示或能力配置已变化。',
    'original_brain_error':'原Freefall任务未取得完成结果。',
    'original_brain_task':'原Freefall任务执行中断。',
    'original_brain_instant':'原Freefall即时命令未能完成。',
    'original_brain_stuck':'原Freefall没有取得新的可执行进展。',
    'original_brain_unverified':'原Freefall未能核实实际操作结果。',
    'original_brain_max_turns':'原Freefall达到本次任务的原规划轮次上限。',
    'original_brain_timeout':'原Freefall本次任务超时。',
    'original_brain_agent_acting':'另一个原电脑操作正在占用实际输入。',
    'original_brain_acting_lock':'原电脑操作的实际输入占用状态未能核实。',
    'original_brain_dry_run_only':'当前原任务不能在此模式发送实际输入。',
    'original_brain_audio':'原Freefall语音输入未能核实。',
    'original_brain_provider':'原Freefall模型未返回可核实的结果。',
    'original_provider_unknown':'原Freefall已配置模型调用结果尚未核实。',
    'original_provider_http_400':'原Freefall模型未接受本次请求格式。',
    'original_provider_http_401':'原Freefall模型服务未接受实际认证。',
    'original_provider_http_403':'原Freefall模型服务或任务未获当前访问许可。',
    'original_provider_http_404':'原Freefall实际所选模型或服务端点未找到。',
    'original_provider_http_405':'原Freefall实际模型端点不接受本次请求方法。',
    'original_provider_http_413':'原Freefall本次真实请求超过所接入服务的传输容量。',
    'original_provider_body_limit':'原Freefall本次受保护图像请求超过本机传输容量。',
    'original_provider_sse_unconfirmed':'原Freefall模型没有返回可核实的原流式响应。',
    'original_provider_transport_unconfirmed':'原Freefall实际模型连接或传输未核实。',
    'original_provider_http_429':'原Freefall模型服务当前限流或额度不足。',
    'original_provider_http_500':'原Freefall模型服务当前发生错误。',
    'original_provider_http_502':'原Freefall模型连接返回网关错误。',
    'original_provider_http_503':'原Freefall模型服务当前不可用。',
    'original_provider_http_504':'原Freefall模型连接等待超时。',
}
def admission_message(reason):
    return ADMISSION_MESSAGES.get(reason,'') if type(reason) is str else ''


def _yes(test):
    try:return test() is True
    except Exception:return False


APP_STARTUP_GRACE_NS=5_000_000_000  # native UI readiness only, no model/task/action budget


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
    def __init__(self,app,*,worker_factory,policy_factory,confirm_once,ask_factory,review_action,configured,release_guard,track_lease=False,app_catalog_factory=None,product_consent=None,original_portal_only=False):
        if type(release_guard) is not QAPointerRelease or not all(callable(x) for x in (worker_factory,policy_factory,confirm_once,ask_factory,review_action,configured)):
            raise ValueError('trusted desktop capability setup required')
        if type(original_portal_only) is not bool or original_portal_only and product_consent is not None:
            raise ValueError('exact original Portal-only setup required')
        self._portal_original=original_portal_only
        self._app=app;self._factory=worker_factory;self._policy_factory=policy_factory
        self._confirm=confirm_once;self._ask_factory=ask_factory;self._review=review_action;self._configured=configured
        if app_catalog_factory is not None and not callable(app_catalog_factory):raise ValueError('trusted app catalog factory required')
        self._app_catalog_factory=app_catalog_factory
        if product_consent is not None and type(product_consent) is not ProductDesktopConsent:raise ValueError("trusted product consent required")
        self._product=product_consent;self._product_generation=product_consent.generation() if product_consent is not None else None
        self._worker=self._policy=None
        self._closed=threading.Event();self._drained=threading.Event();self._drained.set()
        self._lock=threading.Lock();self._inflight=False;self._retired=False
        self._active_interrupt=None
        self._permission=False;self._release_guard=release_guard;self._release_identity=None
        self._release_lock=threading.Lock();self._release_result=None;self._lease_watch=None
        if type(track_lease) is not bool:raise ValueError("exact lease tracking mode")
        self._track_lease=track_lease and not self._portal_original;self._lease_nonce=None;self._lease_bindings=[]
        self._retained_task=None
        self._setup={'stage':'idle','reason':'none','protocol':0}
        self._result_diag=self._empty_result_diagnostic()

    @staticmethod
    def _empty_result_diagnostic():
        return dict(protocol=1,proposal_route='none',submitted_route='none',submitted=False,new_frame=False,
            changed=False,app_focus='unknown',model_readback='none',terminal='none',
            native_effect='none',native_refusal='none',provider_failure='none')
    def result_diagnostic(self):return dict(self._result_diag)
    def _result_note(self,**fields):self._result_diag={**self._result_diag,**fields}
    def setup_diagnostic(self):return dict(self._setup)
    def _setup_note(self,stage,reason='none',protocol=None):
        self._setup={'stage':stage,'reason':reason,'protocol':self._setup['protocol'] if protocol is None else protocol}

    def available(self):
        return (not self._closed.is_set() and not self._retired and _yes(self._configured)
            and (self._product is None or self._product.current(self._product_generation))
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
                and self._release_guard.absent() and _yes(self._configured)
                and (self._product is None or self._product.current(self._product.generation())))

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

    def interrupt_task(self,app,task):
        # A task-only local veto, not a grant and not permission Stop. Only
        # the exact original bound active task may be interrupted; the
        # currently admitted native batch must first return its actual receipt.
        with self._lock:
            selected=self._active_interrupt;worker=self._worker
            if (app is not self._app or type(task) is not delegation.Delegation or selected is None
                    or selected[0] is not task or not self._inflight or not self._permission
                    or self._closed.is_set() or self._retired or worker is None or not worker.alive()
                    or worker._task!=(task.task_id,task.revision) or self._policy is None):return False
            selected[1].set()
            return True

    def close(self):
        self._closed.set()
        with self._lock:worker=self._worker;inflight=self._inflight
        if worker is not None:worker.request_stop()
        if not inflight:
            self._drained.clear()
            threading.Thread(target=self._release_permission,daemon=True).start()

    def join(self,timeout=17):return self._drained.wait(timeout)

    def _release_permission(self,*,keep_product=False):
        with self._release_lock:
            if self._release_result is not None:return self._release_result
            was_permission=self._permission
            self._permission=False;self._retired=True
            with self._lock:worker,policy=self._worker,self._policy;self._worker=self._policy=None
            result=NativeRelease(False,True,True,True);policy_known=True
            try:
                if worker is not None:result=worker.close()
            except Exception:result=NativeRelease(True,False,False,False)
            # Product approval is an independent old Shell peer, never a
            # physical held-seat grant. Only after positive exact worker close
            # and durable native lease retirement may that same peer be parked.
            candidate=(keep_product and was_permission and result.known and self._product is not None
                and worker is not None and policy is not None and self._release_identity is not None
                and not self._closed.is_set() and self._product.current(self._product_generation))
            def close_policy():
                try:return policy is None or policy.close() is True
                except Exception:return False
            if not candidate:policy_known=close_policy()
            known=result.known and policy_known;parked=False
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
                if candidate:
                    parked=known and not self._closed.is_set() and self._product.park(self._product_generation,policy)
                    if not parked:known=close_policy() and known
                known=known and self._release_guard.clear_owned(self._release_identity)
                if known:self._release_identity=None
                elif parked:self._product.discard(self._product_generation,policy)
            self._retained_task=None
            self._release_result=known;self._drained.set()
            return known

    def run(self,app,task,stop,*,progress=None):
        def result(status,known=False,retained=False,uncertain=False,receipts=(),changed=False,done=False,summary='',reason=''):
            return DesktopVisualResult(task.task_id,task.revision,status,known,retained,uncertain,tuple(receipts),changed,done,summary,reason)
        if (app is not self._app or type(task) is not delegation.Delegation or not isinstance(stop,threading.Event)
                or not callable(progress) or stop.is_set() or not self.available() or not delegation.current(app,task)
                or self._portal_original and not delegation.is_original_portal_owner(app,task)):
            return result('awaiting_permissions',True)
        with self._lock:
            if self._inflight:return result('awaiting_permissions')
            self._inflight=True;self._drained.clear();self._retained_task=None
            self._result_diag=self._empty_result_diagnostic()
            task_change=threading.Event();interrupt_slot=(task,task_change);self._active_interrupt=interrupt_slot
        def seal_interrupt():
            # No late interruption can race the last terminal/unbind branch.
            # An accepted event remains latched for this run; a later task
            # receives an entirely new event and cannot inherit it.
            with self._lock:
                if self._active_interrupt is interrupt_slot:self._active_interrupt=None
        receipts=[];record=withdrawn=fence=None;watch_done=threading.Event();thread=None;worker=None;policy=None;ask=None
        # A repeated pre-write obstacle is a reason to stop, not to keep
        # charging for unchanged proposals. This is not a task/action quota.
        from .desktop_policy import canonical_pointer_command,CORRECTABLE_REVIEW_REASONS
        from .registered_app import RegisteredDesktopApps,is_app_open
        reobserved=set();correction_reason=None;refused_command=None
        status='unverified';changed=False;done=False;summary='';uncertain=False;task_known=False;retained=False;bound=False;admission_stage='helper_check';admission_reason=''
        attempt='helper_check';task_started=False;retire_no_input=False;original_brain=False
        app_wait_deadline=0;app_wait_armed=False;app_focus=None
        def live():return (not stop.is_set() and not self._closed.is_set() and not self._retired and _yes(self._configured)
                and (self._product is None or self._product.current(self._product_generation)))
        def permission_task_current():return live() and (self._release_identity is None or self._release_guard.current(self._release_identity)) and delegation.current(app,task)
        def task_interrupted():
            if task_change.is_set():return True
            try:
                check=getattr(policy,'task_interrupted',None)
                return task_started and callable(check) and check() is not False
            except Exception:return True
        def interruption_reason():
            if task_change.is_set():return 'task_change_requested'
            try:
                reason=getattr(policy,'task_interruption_reason',lambda:'desktop_activity')()
                if admission_message(reason):return reason
            except Exception:pass
            return 'desktop_activity'
        def policy_live():
            try:return policy is not None and policy.withdrawn() is False
            except Exception:return False
        def current():return permission_task_current() and not task_interrupted()
        def scope_withdrawn():
            if self._portal_original:return not delegation.current(app,task)
            return not callable(withdrawn) or withdrawn()
        def final_owner():
            # Actual original Root/Host owner; no journal stand-in, no grant
            # manufactured by a successful local status or model callback.
            return (self._portal_original and current() and policy_live()
                and worker is self._worker and worker is not None and worker.alive()
                and worker._task==(task.task_id,task.revision)
                and delegation.confirm_native_session(app,task,final=True) is True)
        def can_unbind_known_batch():
            # A genuine current task/permission and exact known native owner.
            # Do not call scope_withdrawn() after writing a terminal linked checkpoint:
            # a terminal run is intentionally no longer an active input grant.
            return (permission_task_current() and self._permission and policy_live() and
                worker is not None and worker.alive() and self._worker is worker and self._policy is policy
                and self._release_identity is not None and self._release_guard.current(self._release_identity)
                and bound and (not self._portal_original or worker._task==(task.task_id,task.revision))
                and (self._portal_original or record is not None) and not uncertain and not done
                and all(x in ('not_sent','submitted') for x in receipts))
        def publish(stage):
            return current() and _yes(lambda:progress(stage)) and current()
        def publish_activity(stage):
            # Direct original activity projection, no fabricated local journal.
            if self._portal_original:return publish(stage)
            return callable(record) and record(stage,live=True) is True and publish(stage)
        def watch():
            # Cheap local Stop path, no repeated DB calls, no await-model lock.
            # A task interruption stops the ORIGINAL planner immediately but
            # does not tear down a still-current actual native permission.
            from .freefall_brain_client import FreefallDesktopAsk
            task_notified=False
            while not watch_done.wait(.03):
                if stop.is_set() or self._closed.is_set() or policy is not None and _yes(policy.withdrawn):
                    if worker is not None:worker.request_stop()
                    if type(ask) is FreefallDesktopAsk:ask.request_stop('permission' if self._closed.is_set() or policy is not None and _yes(policy.withdrawn) else 'escape')
                    break
                if task_change.is_set() and not task_notified and type(ask) is FreefallDesktopAsk:
                    task_notified=True
                    ask.request_stop('user-input')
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
                if self._product is not None:policy=self._product.checkout(self._product_generation)
                reused=policy is not None
                if not reused:
                    if self._product is not None and not self._product.current(self._product_generation):return preinput_failure('policy_unavailable')
                    if not self._portal_original and not publish('confirming'):return preinput_failure('owner_changed')
                    try:policy=self._policy_factory()
                    except Exception:return preinput_failure('helper_unavailable')
                with self._lock:self._policy=policy
                modal=_yes(getattr(policy,'shell_consent_available',lambda:False))
                if self._portal_original:
                    # Explicit trusted app configuration selected the original
                    # unmasked screen/recipient. Only the real Portal chooser/
                    # restore below grants capture/input; no Shell approval.
                    if type(policy) is not OriginalPortalPolicy or not current():return preinput_failure('owner_changed')
                    # No synthetic approval; actual permission is still false.
                elif reused:
                    # Real already-approved product peer, not a new consent
                    # or actual OS sharing. The ordinary real Portal remains.
                    admission_stage='shell_confirmation';self._setup_note(admission_stage,protocol=2 if modal else 1)
                    approved=_yes(policy.retained_consent_current)
                elif modal:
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
                if (not self._portal_original and not approved) or not current():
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
                self._lease_nonce=secrets.token_hex(16) if self._track_lease else None
                worker.open_authorized()
                if self._portal_original and (not worker.supports_target_review() or not policy.attach(worker,self._release_guard,self._release_identity,self._configured)):
                    raise NativeUnavailable('original Portal grant unconfirmed')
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
            # The original Portal carrier binds the actual current native
            # owner directly. Only the earlier protected/legacy route keeps
            # its existing journal.
            if not self._portal_original:
                attempt='task_journal';record,withdrawn,fence=visual_progress.begin_linked(app,task)
            attempt='native_bind';worker.bind(task);bound=True;self._setup_note('task_bound')
            # Only a newly committed exact linked Task can clear a previous
            # task's local user-activity veto. It never recreates permission.
            begin_task=getattr(policy,'begin_task',None)
            if callable(begin_task) and begin_task() is not True:raise NativeUnavailable('desktop task not admitted')
            task_started=True
            attempt='provider_bind'
            def provider_current():return current() and not scope_withdrawn() and policy_live()
            if task.native_only is True:
                # Original protocol/provider liveness is not a memory DB
                # read lock. All frame disclosure and actual writes below
                # retain their strict current/withdrawn/journal checks.
                def native_lifetime():
                    return (live() and not task_interrupted() and policy_live()
                        and self._permission and worker is self._worker and worker.alive()
                        and self._release_identity is not None and self._release_guard.current(self._release_identity)
                        and (delegation.current(app,task) if self._portal_original else withdrawn.native_lifetime_current(app,task)))
                provider_current.native_lifetime=native_lifetime
            ask=self._ask_factory(app,task,stop,provider_current)
            if not callable(ask):raise NativeUnavailable('root visual provider unavailable')
            apps=None
            if self._app_catalog_factory is not None and current() and (self._portal_original or _yes(getattr(policy,'app_launch_supported',lambda:False))):
                try:
                    candidate=self._app_catalog_factory(app,task,lambda:current() and not scope_withdrawn() and policy_live())
                    if type(candidate) is RegisteredDesktopApps and (not self._portal_original or callable(getattr(candidate,'submit_original_portal',None))):apps=candidate
                except Exception:pass # absent app capability must not block ordinary visual input
            # Only the exact original Brain carrier can request extra native
            # observation ticks or emit its distinct 'observed' (not verified)
            # readback state. Old provider behavior is unchanged.
            from .freefall_brain_client import FreefallDesktopAsk
            original_brain=type(ask) is FreefallDesktopAsk
            if original_brain:
                ask.attach_native_review(policy);ask.attach_drawing(policy)
                if self._portal_original and apps is not None:ask.attach_registered_apps(apps)
            last_model_stage=None
            after=0;previous=None;history=[];prior_pixels=None
            while current() and not scope_withdrawn() and not policy.withdrawn():
                self._setup_note('observe',self._setup['reason'] if reobserved else 'none')
                attempt='policy_before_capture';pre=None if self._portal_original else policy.sample()
                attempt='native_capture'
                try:frame=worker.observe(after if self._portal_original else max(after,pre.epoch_started_ns))
                except NativeObservationUnavailable:
                    if app_wait_deadline:
                        status='unverified';admission_reason='app_readback_unavailable';self._setup_note('runtime_failed',admission_reason);break
                    raise
                # Both local policy witnesses bracket the actual SOURCE PTS;
                # no frame goes to the model unless the protection epoch and
                # monitor remain stable, the source is current, and masking
                # has already taken place locally.
                attempt='policy_after_capture'
                if self._portal_original:
                    # Actual selected unmasked Portal frame; no fabricated
                    # GNOME mask, window focus, or privacy claim.
                    post,protected=policy.observe(frame)
                else:
                    post=policy.sample()
                    attempt='protected_frame';protected=policy.protect(frame,pre,post)
                if protected is None:
                    # A changing protection epoch discards local pixels only.
                    # No model/physical retry; request a new actual observation.
                    if app_wait_deadline and time.monotonic_ns()>=app_wait_deadline:
                        status='unverified';admission_reason='app_readback_unavailable';self._setup_note('runtime_failed',admission_reason);break
                    continue
                if previous is not None:
                    if frame.pts_ns<=after:raise NativeUnavailable('post-action producer frame missing')
                    different=protected!=prior_pixels;changed=changed or different
                    self._result_note(new_frame=True,changed=changed)
                    if app_wait_deadline:
                        app_focus=apps.focus_readback(policy,post)
                        self._result_note(app_focus='matched' if app_focus is True else 'not_matched' if app_focus is False else 'unknown')
                        # A native app-start ACK is not the visible window.
                        # Coalesce fresh LOCAL frames until exact selected
                        # app focus, not a model call per startup frame; never
                        # launch again or wait a fixed time when ready.
                        if app_focus is not True and time.monotonic_ns()<app_wait_deadline:
                            after=frame.pts_ns;stop.wait(.035);continue
                        app_wait_deadline=0
                        if app_wait_armed:
                            policy.end_wait();app_wait_armed=False
                stage='waiting_after_observation' if previous is not None else 'waiting_model'
                attempt='root_progress'
                if not original_brain or stage!=last_model_stage:
                    if not publish_activity(stage):raise NativeUnavailable('root visual owner retired')
                    last_model_stage=stage
                self._setup_note(stage,self._setup['reason'] if reobserved else 'none')
                if not current() or scope_withdrawn() or policy.withdrawn():raise NativeUnavailable('desktop permission retired')
                # `ask` is the actual authorized existing root provider. It
                # receives only protected bytes and relative frame facts; no
                # raw image/history, peer/device token or credentials here.
                attempt='visual_provider'
                begin_wait=getattr(policy,'begin_wait',None);end_wait=getattr(policy,'end_wait',None)
                if callable(begin_wait):begin_wait()
                try:
                    if not current() or not policy_live():raise NativeUnavailable('desktop activity takeover')
                    facts={'width':frame.width,'height':frame.height,'ordinal':frame.ordinal,'after_action':previous is not None}
                    if correction_reason is not None:facts['review_refusal']=correction_reason
                    if not self._portal_original and previous is not None and is_app_open(history[-1]['command']):
                        facts['after_app_focus']='matched' if app_focus is True else 'not_matched' if app_focus is False else 'unknown'
                    if apps is not None:
                        choices=apps.choices()
                        if choices:facts['available_apps']=choices
                    if original_brain:ask.native_observation(frame,post)
                    question=ask(protected,facts,tuple(history))
                finally:
                    if callable(end_wait):end_wait()
                if not current() or scope_withdrawn() or policy.withdrawn():raise NativeUnavailable('root task withdrawn')
                attempt='model_decision'
                if (type(question) is not DesktopDecision or question.kind not in
                        (('action','done','needs_user','observe') if original_brain else ('action','done','needs_user'))
                        or question.previous not in
                        (('none','verified','not_applied','unknown','observed') if original_brain else ('none','verified','not_applied','unknown'))
                        or type(question.command) is not str or type(question.summary) is not str):raise NativeUnavailable('unknown visual proposal')
                if previous is not None:
                    self._result_note(model_readback=question.previous)
                    original_observed=original_brain and question.previous=='observed'
                    if ((question.previous not in ('verified','not_applied') and not original_observed)
                            or (not self._portal_original and is_app_open(history[-1]['command']) and ((question.previous!='verified' and not original_observed) or app_focus is not True))):
                        status='unverified';summary=question.summary
                        if is_app_open(history[-1]['command']):admission_reason='app_readback_unavailable';self._setup_note('runtime_failed',admission_reason)
                        break
                    history[-1]={**history[-1],'state':'readback_observed' if original_observed else 'readback_verified' if question.previous=='verified' else 'readback_not_applied'}
                    after=0;previous=None
                elif question.previous!='none':raise NativeUnavailable('no previous native submission')
                if original_brain and question.kind=='observe':
                    if question.command or question.summary:raise NativeUnavailable('observation tick contains input')
                    after=frame.pts_ns
                    continue
                if question.kind!='action':
                    if question.command:raise NativeUnavailable('terminal visual answer contains input')
                    done=question.kind=='done';summary=question.summary;status='needs_user_verification' if done and 'submitted' in receipts else 'observed' if done else 'needs_user';break
                if not question.command or not publish_activity('reviewing'):
                    raise NativeUnavailable('native review withdrawn')
                self._setup_note('reviewing')
                command=canonical_pointer_command(question.command) or question.command
                route='registered_app' if is_app_open(command) else 'native_pointer' if canonical_pointer_command(command) else 'native_keyboard' if command.split()[:1] in (['type'],['press']) else 'native_other'
                self._result_note(proposal_route=route)
                if not original_brain and correction_reason is not None and command==refused_command:
                    # A fresh image is not permission to replay the rejected
                    # proposal. No native attempt or new receipt is created.
                    status='stale_review';admission_reason=correction_reason
                    self._setup_note('action_not_sent',admission_reason);break
                review_reason='none'
                def review(old,new,command):
                    nonlocal review_reason
                    if not current() or scope_withdrawn() or policy.withdrawn():
                        review_reason='owner_changed';return False
                    admitted=ask.native_review(old,new,command,post,policy) if original_brain else None
                    if admitted is None:admitted=policy.admit(old,new,command,post)
                    if admitted is not True:
                        code=getattr(policy,'review_reason',lambda:'local_review_denied')()
                        review_reason=code if code in ('owner_changed','review_frame_unavailable','policy_epoch_changed',
                            'protected_or_invalid_target','review_target_changed') or code in CORRECTABLE_REVIEW_REASONS else 'local_review_denied'
                        return False
                    if self._review(app,task,command,post,current) is not True:
                        review_reason='root_review_denied';return False
                    if not current():review_reason='owner_changed';return False
                    if _yes(getattr(worker,'supports_target_review',lambda:False)):
                        from .desktop_policy import GnomeDesktopProtection
                        if type(policy) in (GnomeDesktopProtection,OriginalPortalPolicy):
                            proof=policy.native_scope_proof(new,command,post,lambda:current() and not scope_withdrawn())
                            if proof is None:review_reason='review_frame_unavailable';return False
                            return proof
                    return True
                attempt='native_input'
                if is_app_open(command):
                    # Native application activation is addressed to an exact
                    # registered desktop ID, never a screen coordinate or
                    # keyboard focus. It still requires the SAME authorized
                    # task, live native desktop scope, Root review and receipt.
                    if apps is None:effect=NativeEffect('not_sent',reason='action_kind_unsupported',review_pts_ns=frame.pts_ns)
                    else:
                        def review_open(cmd):
                            try:
                                now=post if self._portal_original else policy.sample()
                                return (tuple(frame.geometry)==now.monitor and (not self._portal_original or now.current())
                                    and policy_live() and worker.alive() and current()
                                    and self._review(app,task,cmd,now,current) is True and current())
                            except Exception:return False
                        app_current=lambda:current() and not scope_withdrawn() and policy_live() and worker.alive()
                        if self._portal_original:
                            effect=apps.submit_original_portal(frame,command,review=review_open,current=app_current,owner_confirm=final_owner)
                        else:effect=apps.submit(frame,command,review=review_open,current=app_current,effect_gate=fence,activation=policy)
                elif self._portal_original:
                    effect=worker.action_original_portal(frame,command,review=review,current=lambda:current() and not scope_withdrawn() and not policy.withdrawn(),owner_confirm=final_owner)
                else:effect=worker.action(frame,command,review=review,current=lambda:current() and not scope_withdrawn() and not policy.withdrawn(),effect_gate=fence)
                if type(effect) is not NativeEffect:raise NativeUnavailable('unknown native receipt')
                receipts.append(effect.state);attempt='root_progress'
                # Keep the actual native result even if the later original
                # Brain ACK/event fails during re-observation. A proposal
                # route alone is not proof that an input was sent.
                self._result_note(native_effect=effect.state)
                cause='none'
                if effect.state=='not_sent':
                    cause=review_reason if effect.reason=='local_review_denied' and review_reason!='none' else effect.reason
                    cause=cause if admission_message(cause) else 'native_before_review'
                    self._result_note(native_refusal=cause)
                if effect.state=='submitted':
                    self._result_note(submitted=True,submitted_route=route,new_frame=False,app_focus='unknown',model_readback='none')
                if effect.state=='unknown':uncertain=True
                if original_brain:ask.native_effect(frame,command,effect)
                if effect.state!='submitted':
                    uncertain=effect.state=='unknown'
                    status='input_outcome_unknown' if uncertain else 'stale_review'
                    if not uncertain:
                        # A known native not_sent result has no input effect.
                        # For the actual original Freefall client, give the
                        # original Brain its negative ACK and next genuine
                        # protected observation. It owns the next ORIGINAL
                        # command ID, retry/settle and repeat limits. Do not
                        # import the former JSON planner's one-cause or
                        # same-line suppression into this original protocol.
                        # Every subsequent action still passes our real mask,
                        # fresh observation, owner, native receipt and Stop.
                        if (original_brain and (cause in ('policy_epoch_changed','review_target_changed','native_before_write_gate')
                                or cause in CORRECTABLE_REVIEW_REASONS) and effect.review_pts_ns>=frame.pts_ns
                                and current() and not scope_withdrawn() and not policy.withdrawn() and worker.alive()):
                            reobserved.add(cause);after=effect.review_pts_ns
                            self._setup_note('reobserving',cause)
                            continue
                        # Former JSON planner's original one-cause/correction
                        # gates remain unchanged for that legacy provider.
                        if (not original_brain and cause in ('policy_epoch_changed','review_target_changed','native_before_write_gate','app_activation_not_sent')
                                and cause not in reobserved and effect.review_pts_ns>=frame.pts_ns
                                and current() and not scope_withdrawn() and not policy.withdrawn() and worker.alive()):
                            reobserved.add(cause);after=effect.review_pts_ns
                            self._setup_note('reobserving',cause)
                            continue
                        if (not original_brain and cause in CORRECTABLE_REVIEW_REASONS and correction_reason is None
                                and effect.review_pts_ns>=frame.pts_ns and current() and not scope_withdrawn()
                                and not policy.withdrawn() and worker.alive()):
                            correction_reason=cause;refused_command=command;after=effect.review_pts_ns
                            self._setup_note('reobserving',cause);continue
                        admission_reason=cause
                        self._setup_note('action_not_sent',cause)
                    break
                reobserved.clear();correction_reason=None;refused_command=None
                if route=='registered_app':
                    route=apps.last_mode()
                    if not self._portal_original:
                        app_wait_deadline=time.monotonic_ns()+APP_STARTUP_GRACE_NS;app_focus=None
                        wait=getattr(policy,'begin_wait',None)
                        if callable(wait):app_wait_armed=wait() is True
                    # Original Portal-only has no external window-focus claim.
                    # The actual later producer frame reaches the Brain for
                    # independent visual evaluation, just like a pointer action.
                self._result_note(submitted=True,submitted_route=route,new_frame=False,app_focus='unknown',model_readback='none')
                if not publish_activity('reading_back'):raise NativeUnavailable('readback owner retired')
                after=effect.after_pts_ns;previous=effect;prior_pixels=protected
                history.append({'state':'submitted','command':command})
                # Native worker requires a producer frame after the exact
                # dispatch and cannot use this old decision again. No step count
                # or arbitrary task/provider time budget; root/OS Stop governs.
            seal_interrupt()
            if task_interrupted() and permission_task_current() and policy_live():
                # Physical user activity or an exact explicit task-change
                # event discards the old proposal. No new native action or
                # model-triggered resume; actual known batch unbind only.
                status='unverified';admission_reason=interruption_reason()
                if task_change.is_set():done=False;summary=''
                retire_no_input=can_unbind_known_batch()
                self._setup_note('runtime_failed',admission_reason)
            elif not current() or not policy_live():status='interrupted'
            if status not in ('interrupted','input_outcome_unknown') and current():
                # Task ends but user desktop permission can remain active.
                attempt='native_unbind';worker.unbind();bound=False;task_known=True;retained=True
        except Exception as exc:
            seal_interrupt()
            status='input_outcome_unknown' if uncertain else 'interrupted' if not live() else 'unverified'
            if task_interrupted() and permission_task_current() and policy_live() and not uncertain:
                status='unverified'
            if (not task_started if self._portal_original else record is None) and not bound and not receipts:
                admission_reason={'helper_check':'helper_unavailable','shell_confirmation':'policy_unavailable',
                    'native_confirmation':'owner_changed','worker_start':'worker_unavailable',
                    'portal_confirmation':'portal_unconfirmed','task_bind':'grant_unconfirmed'}.get(admission_stage,'grant_unconfirmed')
                self._setup_note('setup_ended',admission_reason)
            else:
                # Only a fixed local stage goes to the UI. Never exception
                # text, screenshots, credentials or actual user input.
                admission_reason=attempt if admission_message(attempt) else 'grant_unconfirmed'
                if attempt in ('provider_bind','visual_provider'):
                    from .official_desktop_vision import provider_failure_reason
                    code=provider_failure_reason(exc)
                    if not admission_message(code):
                        # Exact original adapter class returns only its fixed
                        # protocol/Brain enum. Arbitrary exception strings,
                        # original model text and user content never escape.
                        if original_brain and ask is not None:
                            from .freefall_brain_client import FreefallDesktopAsk
                            if type(ask) is FreefallDesktopAsk:
                                try:code=ask.failure_reason(exc)
                                except Exception:code=None
                        elif attempt=='provider_bind':
                            try:
                                from desktop.assistant.freefall_provider_lease import freefall_provider_failure_reason
                                code=freefall_provider_failure_reason(exc)
                            except Exception:code=None
                    if admission_message(code):admission_reason=code
                    self._result_note(provider_failure=admission_reason)
                if policy is not None:
                    reason_fn=getattr(policy,'retirement_reason',None) if not policy_live() else interruption_reason if task_interrupted() else None
                    if callable(reason_fn):
                        try:
                            reason=reason_fn()
                            if admission_message(reason):admission_reason=reason
                        except Exception:pass
                self._setup_note('runtime_failed',admission_reason)
                # A native input RPC that raised or a failed unbind is not a
                # safe protocol state. Known native batches have no pending
                # physical write, but a previously submitted effect still
                # requires its original durable hold and remains unverified.
                known_protocol=(attempt not in ('native_input','native_unbind','native_capture') or
                    attempt=='native_capture' and type(exc) is NativeObservationUnavailable)
                retire_no_input=(status=='unverified' and known_protocol and can_unbind_known_batch())
        finally:
            seal_interrupt()
            if app_wait_armed:
                try:policy.end_wait()
                except Exception:pass
            checkpoint_known=False
            if record is not None:
                outcome={'needs_user_verification':'unverified','observed':'unverified','needs_user':'needs_user','stale_review':'stale_review','input_outcome_unknown':'input_outcome_unknown','interrupted':'interrupted'}.get(status,'unverified')
                try:
                    checkpoint_known=record(outcome) is True
                    if not checkpoint_known:task_known=False;status='unverified';done=False;summary=''
                except Exception:task_known=False;status='unverified';done=False;summary=''
            if retire_no_input and (self._portal_original or checkpoint_known) and can_unbind_known_batch():
                try:
                    if self._portal_original:
                        # Exact actual returned native batches, in this live
                        # worker/task only; no persistent record can authorize
                        # a replay or substitute for a real unbind receipt.
                        known_batch=all(x in ('not_sent','submitted') for x in receipts)
                    else:
                        with delegation._db(app) as (db,_,__):
                            submitted_count=receipts.count("submitted")
                            known_batch=(visual_progress.known_submitted_checkpoint_in(app,db,task,submitted_count=submitted_count)
                                if submitted_count else visual_progress.no_submit_checkpoint_in(app,db,task))
                    if known_batch and can_unbind_known_batch():
                        # An actual same-worker unbound acknowledgement is
                        # mandatory; an old/late pipe response, timeout, or
                        # contradictory receipt instead reaches normal close.
                        worker.unbind();bound=False
                        task_known=retained=permission_task_current() and policy_live() and worker.alive()
                except Exception:task_known=retained=False
            if ask is not None:
                try:
                    reset=getattr(ask,'reset',None)
                    if callable(reset):
                        from .freefall_brain_client import FreefallDesktopAsk
                        if type(ask) is FreefallDesktopAsk:reset(native_known=task_known and not bound and not uncertain)
                        else:reset()
                except Exception:task_known=False
            if self._portal_original and task_known and retained and not bound and not uncertain:
                self._retained_task=task  # actual same in-memory worker, not a stored lease.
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
                    # A spontaneous OS/peer loss or unknown batch cannot
                    # carry product authority. A known local task teardown
                    # can preserve its already-authorized same Shell peer;
                    # no physical Terminal grant is reused from this route.
                    keep_product=(not self._closed.is_set() and not uncertain and policy_live()
                        and worker is not None and (worker.alive() or stop.is_set()))
                    task_known=self._release_permission(keep_product=keep_product) and not uncertain
                    retained=False
                if bound and not task_known:uncertain=True
            watch_done.set()
            if thread is not None:thread.join(.2)
            with self._lock:self._inflight=False;self._drained.set()
        if (not task_started if self._portal_original else record is None) and admission_reason and task_known and not receipts and not uncertain:status='awaiting_permissions'
        if not admission_reason:self._setup_note('task_ended')
        self._result_note(terminal=status)
        return result(status,task_known,retained,uncertain,receipts,changed,done,summary,admission_reason)


def build_native_full_desktop(app, *, executable, sha256, ask_factory, review_action,
                              confirm_once, show_policy_code, configured, excluded=(),track_lease=False,app_catalog_factory=None,product_consent=None,restore_profile=None,original_portal_only=False):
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
    return NativeDesktopCapability(app,worker_factory=lambda:NativeFreefallWorker(executable,sha256,restore_profile=restore_profile),
        policy_factory=OriginalPortalPolicy if original_portal_only else lambda:GnomeDesktopProtection(address,show_policy_code,excluded=excluded),
        confirm_once=confirm_once,ask_factory=ask_factory,review_action=review_action,
        configured=configured,release_guard=QAPointerRelease(runtime),track_lease=track_lease,app_catalog_factory=app_catalog_factory,product_consent=product_consent,original_portal_only=original_portal_only)
