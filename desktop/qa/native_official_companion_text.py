"""Paired original black-hole keyboard and the official Desktop application.

Default remains an explicit one-shot local text preview. A separate
voice preview is a new direct-audio scope and requires its own native consent. Calls the existing original
Host, real native ball, official already-installed plugin and user's official
configured provider. It never reads a Key or owner cookie. No second DSH.
Production use is gated behind exact package/route review and user approval.
"""
import argparse,contextlib,hashlib,json,os,secrets,stat,subprocess,sys,tempfile,threading,time
from dataclasses import dataclass
from pathlib import Path
from desktop.assistant import Assistant
from desktop.assistant.official_desktop_link import OfficialDesktopLink
from desktop.assistant.official_appearance import read_official_appearance
from desktop.host import Host,make_server,serve_native,_prepare_native,_check_web_assets

APPIMAGE_VERSION="0.4.0-alpha.1"
SIZE=411320769
SHA=("08016a7678625a02b691cdc0ca8a6835b361a744697c986bdde653df98bd58f9cd8533865"
     "b4ff2e5ccb0e28ee382f6682b3a5e688eef1ee8ec85480476f014e0")

# Only the owner's already-registered canonical Desktop launcher. This
# opens/focuses (or normally cold-starts) that single official application,
# never a session, task, model request, URL or arbitrary command.
from desktop.native.input_method_env import DESKTOP_IM_ENV_KEYS

_WORKBENCH_ARGV=("/usr/bin/gtk-launch","deepseek-harness-kouwen")
_WORKBENCH_ENV=("PATH","HOME","USERPROFILE","SHELL","LANG","LANGUAGE","LC_ALL",
    "XDG_RUNTIME_DIR","XDG_CONFIG_HOME","XDG_DATA_HOME","XDG_CACHE_HOME","XDG_STATE_HOME",
    "XDG_CURRENT_DESKTOP","XDG_SESSION_TYPE","WAYLAND_DISPLAY","DISPLAY","XAUTHORITY","DBUS_SESSION_BUS_ADDRESS",*DESKTOP_IM_ENV_KEYS)


def _canonical_workbench_available():
    try:
        item=Path.home()/".local/share/applications/deepseek-harness-kouwen.desktop"
        state=item.lstat()
        return (sys.platform=="linux" and os.access(_WORKBENCH_ARGV[0],os.X_OK)
                and stat.S_ISREG(state.st_mode) and state.st_uid==os.getuid()
                and not state.st_mode&0o022)
    except (OSError,ValueError):
        return False


def _open_canonical_workbench():
    if not _canonical_workbench_available():
        return False
    # The existing .desktop wrapper owns the approved profile. Do not pass
    # any model key, companion secret, target or arbitrary environment option.
    env={k:os.environ[k] for k in _WORKBENCH_ENV if k in os.environ}
    # The application profile has private XDG data; the canonical launcher
    # was registered in the ordinary application-menu data location. The
    # fixed wrapper—not this pet—selects the same official private profile.
    env["XDG_DATA_HOME"]=str(Path.home()/".local/share")
    try:
        subprocess.run(list(_WORKBENCH_ARGV),env=env,stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True,timeout=4)
        return True # launcher accepted; not proof of an actually visible window
    except (OSError,subprocess.SubprocessError):
        return False


@dataclass(frozen=True,slots=True)
class NativeFirstInputBinding:
    # Only an installed, trusted launcher can furnish this concrete root
    # adapter. Missing readiness or admission never implies a DSH task.
    selected:object
    ready:object
    os_permission:object
    admit:object
    capture_hint:object=None  # private bounded scheduling hint, never grants access
    preflight:object=None  # read-only exact selected receiver/OS capability, no capture
    prepare:object=None  # actual original owner preparation AFTER review
    retire_preparation:object=None  # cancel only unadmitted preparation
    preparation_released:object=None  # actual owned pending resource cleanup
    revoke_owner:object=None  # exact original accepted owner, NOT microphone mute
    owner_released:object=None  # actual owning process reaped, not just ready=false
    current_ready_scope:object=None  # exact live ready + OS + signed ASR and selected scope in ONE fresh sample
    current_preflight_scope:object=None  # exact selected scope + signed ASR preflight in ONE fresh sample
    dialogue_scope_current:object=None  # actual independent Host intent ingress, no input grant
    audio_enabled:bool=True
    audio_transport:str="paired"
    c_trial:str|None=None
    def __post_init__(self):
        from desktop.assistant.native_c_trial import valid_c_trial
        prep=(self.preflight,self.prepare,self.retire_preparation,self.preparation_released)
        lifecycle=(self.revoke_owner,self.owner_released)
        if (type(self.audio_enabled) is not bool or not self.audio_enabled and self.prepare is None
                or self.audio_transport not in ("paired","direct") or self.audio_transport=="direct" and (not self.audio_enabled or self.prepare is None)
                or not valid_c_trial(self.c_trial) or self.c_trial is not None and self.audio_transport!="direct"
                or not all(callable(x) for x in (self.selected,self.ready,self.os_permission,self.admit))
                or self.capture_hint is not None and not callable(self.capture_hint)
                or self.dialogue_scope_current is not None and
                    (self.audio_transport!="direct" or self.prepare is None or not callable(self.dialogue_scope_current))
                or any(x is not None for x in prep) and not all(callable(x) for x in prep)
                or any(x is not None for x in lifecycle) and not all(callable(x) for x in lifecycle)
                or (self.current_ready_scope is not None or self.current_preflight_scope is not None)
                and (self.prepare is None or not callable(self.current_ready_scope) or not callable(self.current_preflight_scope))):
            raise ValueError("trusted first-decision owner required")


@dataclass(frozen=True,slots=True,repr=False)
class PreparedNativeFirstBinding:
    # Private installed launch factory returns this before opening the
    # original native computer owner. Not a renderer or task permission.
    owner:object
    binding:NativeFirstInputBinding
    close:object
    def __post_init__(self):
        if (type(self.owner) is not object or type(self.binding) is not NativeFirstInputBinding
                or self.binding.prepare is None or self.binding.revoke_owner is None or not callable(self.close)):
            raise ValueError("trusted lazy native first binding required")


@dataclass(frozen=True,slots=True,eq=False,repr=False)
class _NativeTextTicket:
    controller:object
    application:object
    profile:object
    project:object
    scope:object
    serial:int
    life:int
    source_epoch:int

@dataclass(frozen=True,slots=True,repr=False)
class NativeFirstStopChoice:
    application:object
    route:str
    task_id:str
    revision:int
    label:str
    intent_request_id:str|None=None


class CompanionHost(Host):
    def __init__(self,*args,canonical_workbench=False,appearance_data_root=None,plain_keyboard=False,**kwargs):
        if type(plain_keyboard) is not bool or plain_keyboard and kwargs.get("dsh_text_only") is not True:
            raise ValueError("Invalid one-text preview")
        self._plain_keyboard=plain_keyboard
        super().__init__(*args,**kwargs)
        self._canonical_workbench=(canonical_workbench is True and type(self.dsh) is OfficialDesktopLink
                                  and self.dsh.is_loopback_fixture is False)
        self._workbench_pending=False
        self._listening_fixture=None
        self._interaction_consent=None
        self._native_mic_notice_until=0.
        # Fixed aggregate-only local diagnostic; never a permission source.
        self._native_mic_events={k:0 for k in ("enableAttempt","enableAccepted","muteAttempt","muteAccepted",
            "missingSlotMuteAttempt","missingSlotMuteAccepted","revokeAttempt","revokeAccepted")}
        self._native_audio_enabled=True
        self._native_first_application=None
        self._native_first_start_activation=None
        self._native_enable_worker=None
        self._native_text_prompt=None;self._native_text_life=0;self._native_text_epoch=0
        # Only the actual paired launcher knows its official data root.
        # This is four cosmetic values, not a task or permission source.
        self._appearance_data_root=(appearance_data_root if self._canonical_workbench
            and isinstance(appearance_data_root,Path) and appearance_data_root.is_absolute() else None)

    def record_native_timing(self,summary):
        # Original trusted child stdout drain only; explicit local opt-in.
        if getattr(self,"_measure_native_first",False) is not True:return
        try:
            from computer_engine.runtime.direct_timing import PREFIX,checked_summary
            safe=checked_summary(PREFIX+json.dumps(summary,allow_nan=False).encode())
            if safe is not None:self._native_last_owner_timing=safe
        except (ValueError,TypeError,OSError):pass

    def bind_native_interaction_consent(self,owner,*,selected,ready,os_permission,start,retire,released,
                                        preflight=None,prepare=None,revoke_owner=None,owner_released=None,
                                        current_ready_scope=None,current_preflight_scope=None,dialogue_scope_current=None):
        # Private launcher binding only. The concrete installed adapter is
        # responsible for real provider readiness, native OS permissions,
        # device release, task authority and per-segment signed requests.
        # Binding does not review, persist, or open anything.
        from desktop.assistant.persistent_interaction_consent import NativeInteractionConsent
        with self.lock:
            if (self._closing or self._interaction_consent is not None
                    or self._listening_fixture is not None or self._continuous_voice is not None
                    or self.voice is not None or self._dictation_panel is not None
                    or not self._dsh_text_only or not (self._native_direct_only and self.dsh is None
                        or type(self.dsh) is OfficialDesktopLink and not self.dsh.voice_preview)):return False
            profile,link=self.assistant,self.dsh
            # The selected active Host/profile and exact paired recipient
            # remain part of scope, not merely the old SQLite object's path.
            def same_owner():
                return not self._closing and self.assistant is profile and self.dsh is link
            try:
                c=NativeInteractionConsent(profile,owner,
                    selected=lambda:selected() if same_owner() else None,
                    ready=lambda scope:same_owner() and ready(scope) is True,
                    os_permission=lambda scope:same_owner() and os_permission(scope) is True,
                    start=start,retire=retire,released=released,
                    preflight=None if preflight is None else lambda scope:same_owner() and preflight(scope) is True,
                    prepare=None if prepare is None else lambda a:same_owner() and prepare(a) is True,
                    revoke_owner=revoke_owner,owner_released=owner_released,
                    current_ready_scope=None if current_ready_scope is None else lambda scope:same_owner() and current_ready_scope(scope) is True and same_owner(),
                    current_preflight_scope=None if current_preflight_scope is None else lambda scope:same_owner() and current_preflight_scope(scope) is True and same_owner(),
                    dialogue_scope_current=None if dialogue_scope_current is None else lambda scope:same_owner() and dialogue_scope_current(scope) is True and same_owner())
            except (ValueError,OSError,TypeError):return False
            startup=getattr(self,"_native_startup_metrics",None)
            if startup is not None:c._native_startup_metrics=startup
            self._interaction_consent=c
            return True

    def native_interaction_scope_control(self,owner,action,*,expected_serial=None,missing_slot=False):
        with self.lock:
            c=self._interaction_consent
            if (self._closing or c is None or c.store.app is not self.assistant or
                    type(missing_slot) is not bool or missing_slot and action!="mute"):return False
            kind="missingSlotMute" if missing_slot else action
            measure=(owner is c._owner and getattr(self,"_measure_native_first",False) is True
                     and kind in ("enable","mute","missingSlotMute","revoke"))
            if measure:
                k=kind+"Attempt";self._native_mic_events[k]=min(2**31-1,self._native_mic_events[k]+1)
        if action=="enable":
            ok=c.enable(owner,expected_serial=expected_serial)
            with self.lock:
                if owner is c._owner and c is self._interaction_consent:
                    self._native_mic_notice_until=0. if ok else time.monotonic()+3.
        elif action=="mute":ok=c.mute(owner)
        elif action=="revoke":ok=c.revoke(owner)
        else:return False
        if measure and ok is True:
            with self.lock:
                k=kind+"Accepted";self._native_mic_events[k]=min(2**31-1,self._native_mic_events[k]+1)
        return ok

    def native_interaction_actions(self,*,native_async=False):
        # Only the trusted native runner obtains these local callbacks.
        # No renderer message or HTTP payload contains the private owner.
        with self.lock:
            c=self._interaction_consent
            if c is None or self._closing:return None
        def enable_async():
            # A real native GTK gesture owns only one bounded worker. Stop/
            # reload can change the serial BEFORE the worker enters enable.
            with self.lock:
                if self._closing or self._interaction_consent is not c or self._native_enable_worker is not None:return False
                with c._lock:
                    if c._closed or c._busy is not None:return False
                    serial=c._serial
                token=self._native_enable_worker=object()
            def work():
                try:self.native_interaction_scope_control(c._owner,"enable",expected_serial=serial)
                finally:
                    with self.lock:
                        if self._native_enable_worker is token:self._native_enable_worker=None
            try:threading.Thread(target=work,daemon=True,name="kouwen-native-enable").start()
            except RuntimeError:
                with self.lock:
                    if self._native_enable_worker is token:self._native_enable_worker=None
                return False
            return True # scheduling only; Capture projection is authoritative
        actions={action:(lambda a=action:self.native_interaction_scope_control(c._owner,a))
                 for action in ("enable","mute","revoke")}
        # Same private local mute path, marked only for anonymous diagnostics.
        # A disappearing UI safety control is not treated as a user gesture.
        actions["mute_missing_slot"]=lambda:self.native_interaction_scope_control(c._owner,"mute",missing_slot=True)
        if native_async:actions["enable"]=enable_async
        return actions

    def native_interaction_mic_view(self):
        # Native actual Capture projection, not saved scope or activation
        # liveness masquerading as a recording stream. No model/OS prompt.
        from desktop.native.native_mic_control import project_native_mic
        from dataclasses import replace
        with self.lock:
            c=self._interaction_consent
            if (self._closing or c is None or c.store.app is not self.assistant
                    or not (self._native_direct_only and self.dsh is None
                        or type(self.dsh) is OfficialDesktopLink and self.dsh.listening_native)):return None
            controller=self._listening_fixture
            failed=time.monotonic()<self._native_mic_notice_until
        v=project_native_mic(c,controller)
        if not self._native_audio_enabled:
            return replace(v,stage="off",active=False,action=None,hint="本轮仅键盘，麦克风未授权。")
        with c._lock:
            input_unknown=c._owner_release_unknown is not None
            active=c._active
        if input_unknown:
            if v.active and active is not None and c.dialogue_lane_available(active.scope):
                return replace(v,notice="电脑输入释放未核实；语音仍可用，暂不执行电脑操作。")
            return replace(v,stage="release_unknown",active=False,action=None,
                hint="电脑输入释放未核实，不能重新开启。请核对本机输入状态。",
                notice="电脑输入释放未核实，不能重新开启。请核对本机输入状态。")
        return replace(v,notice="本次未确认开启麦克风，请核对当前服务、系统权限和授权。") if failed and v.action=="enable" else v

    def bind_activated_listening_fixture(self,owner,*,selected,ready,os_permission,start_capture,admit):
        return self._bind_activated_listening(owner,selected=selected,ready=ready,
            os_permission=os_permission,start_capture=start_capture,admit=admit,real=False)

    def _remember_host_metrics(self,application):
        # Keep only the bounded numeric aggregation object from the exact
        # latest attached owner, not an application, trace, task or media.
        # serve_native() already confirms release before returning; that
        # correctly clears the application, but must not erase measurements.
        if getattr(self,"_measure_native_first",False) is True:
            from desktop.assistant.first_turn_metrics import FirstTurnMetrics
            m=application.ingress._metrics
            if type(m) is FirstTurnMetrics:
                self._native_last_host_metrics=m
                self._native_last_owner_timing=None
                self._native_last_portal_diagnostic=None

    def bind_native_first_application(self,application):
        # One actual original paired owner, including its release lifecycle.
        # No renderer or command-line argument can furnish this object.
        from desktop.assistant.native_first_application import NativeFirstApplication
        with self.lock:
            if (type(application) is not NativeFirstApplication or application.host is not self
                    or application.gateway is not self.dsh or self._native_first_application is not None
                    or self._closing):return False
            owner=object()
            if not self.bind_activated_listening_native(owner,application.native_binding()):return False
            self._native_first_application=application
            self._remember_host_metrics(application)
            return True

    def attach_prepared_native_first_application(self,owner,activation,application):
        # The actual private launch factory calls after reviewed scope and
        # actual authenticated original native owner are both established.
        # Binding creates no authority and cannot replace another owner.
        from desktop.assistant.native_first_application import NativeFirstApplication
        from desktop.assistant.persistent_interaction_consent import InteractionActivation
        if (type(activation) is not InteractionActivation or type(application) is not NativeFirstApplication
                or application.host is not self or application.gateway is not self.dsh
                or activation.controller._owner is not owner or not activation.starting_current()
                or application.selected()!=activation.scope or not application.ready(activation.scope)):return False
        with self.lock:
            c=self._interaction_consent
            if (self._closing or c is not activation.controller or c.store.app is not self.assistant
                    or application.gateway is not self.dsh or not activation.local_current()):return False
            with c._lock:
                if (c._active is not activation or not activation.preparing or c._busy is None
                        or c._closed or c._durable_unknown or not activation.local_current()):return False
                if self._native_first_application is application:return True
                if self._native_first_application is not None:return False
                self._native_first_application=application
                self._remember_host_metrics(application)
                self._native_first_start_activation=activation
            return True

    def native_first_user_actions(self):
        # Only the original local GTK runner receives these closures. No
        # renderer event, HTTP payload or model output contains the owner.
        with self.lock:
            c=self._interaction_consent
            if self._closing or c is None:return None
        return dict(begin_text=lambda:self._begin_native_text(c._owner),
                    cancel_text=lambda ticket:self._cancel_native_text(c._owner,ticket),
                    submit_text=lambda ticket,text,notify:self._submit_native_text(c._owner,ticket,text,notify),
                    stop_choices=lambda:self._native_stop_choices(c._owner),
                    stop_choice=lambda choice:self._native_stop_choice(c._owner,choice))

    def invalidate_native_text_gesture(self):
        # Actual native view reload/unmap/exit invalidates pending keyboard
        # preparation locally. No effect on already admitted independent tasks.
        with self.lock:
            self._native_text_life+=1;self._native_text_prompt=None

    @staticmethod
    def _text_lane_available(c,app):
        # A release failure forbids acquiring or using a physical owner.
        # Only the existing detached C3 dialogue may accept keyboard text.
        # Ingress independently rechecks the persisted scope and receiver.
        return (not c._closed and not c._durable_unknown and
                (c._owner_release_unknown is None or
                 app is not None and app.ingress._physical_detached))

    def _begin_native_text(self,owner):
        with self.lock:
            c=self._interaction_consent;app=self._native_first_application
            if (self._closing or c is None or owner is not c._owner or c.store.app is not self.assistant
                    or self._native_text_prompt is not None or self._native_enable_worker is not None):return None
            profile,project,life=self.assistant,self.dsh_project,self._native_text_life
            with c._lock:serial=c._serial
        scope=c._scope()
        if scope is None:return None
        with self.lock,c._lock:
            if (self._closing or self._interaction_consent is not c or self.assistant is not profile
                    or self.dsh_project!=project or self._native_first_application is not app
                    or self._native_text_life!=life or c._serial!=serial or not self._text_lane_available(c,app)
                    or c._busy is not None
                    or self._native_text_prompt is not None or self._native_enable_worker is not None
                    or self._native_text_epoch>=2**63-2):return None
            self._native_text_epoch+=1
            ticket=_NativeTextTicket(c,app,profile,project,scope,serial,life,self._native_text_epoch)
            self._native_text_prompt=ticket
            return ticket

    def _cancel_native_text(self,owner,ticket):
        with self.lock:
            c=self._interaction_consent
            if c is None or owner is not c._owner or self._native_text_prompt is not ticket:return False
            self._native_text_prompt=None;return True

    def _submit_native_text(self,owner,ticket,text,notify):
        if (type(ticket) is not _NativeTextTicket or type(text) is not str
                or not 0<len(text.strip())<=2000 or len(text)>2000 or not callable(notify)):return False
        with self.lock:
            c=self._interaction_consent
            if (self._native_text_prompt is not ticket or c is None or owner is not c._owner
                    or c is not ticket.controller):return False
            # Consume the actual local dialog ticket before any asynchronous
            # preparation. No replay after denial, timeout, error or success.
            self._native_text_prompt=None
            if (self._closing or self.assistant is not ticket.profile or self.dsh_project!=ticket.project
                    or self._native_text_life!=ticket.life or self._native_first_application is not ticket.application
                    or self._native_enable_worker is not None):return False
            with c._lock:
                if c._serial!=ticket.serial or not self._text_lane_available(c,ticket.application):return False
            token=self._native_enable_worker=object()
        def work():
            accepted=False;new_owner=None
            try:
                # Same exact scope owner may already be ready, including
                # while its microphone is muted. If not, the user explicitly
                # submitted local text and only prepares the owner (no mic).
                if c._scope()!=ticket.scope:return
                if ticket.application is None:
                    with c._lock:previous_owner=c._owner_authority
                    if not c.enable(owner,expected_serial=ticket.serial,text_only=True):return
                    with c._lock:
                        if c._owner_authority is not previous_owner:new_owner=c._owner_authority
                with self.lock:
                    if (self._closing or self._interaction_consent is not c or self.assistant is not ticket.profile
                            or self.dsh_project!=ticket.project or self._native_text_life!=ticket.life
                            or self._native_first_application is None
                            or ticket.application is not None and self._native_first_application is not ticket.application):return
                    if c._scope()!=ticket.scope:return
                    app=self._native_first_application
                    if app.ingress._physical_detached and not app.offline_scope_available(ticket.scope):return
                    accepted=self.native_first_text(owner,text,ticket.source_epoch) is True
            finally:
                # A cancelled/unadmitted first text must not leave a new
                # idle screen owner running behind a lost local gesture.
                # Existing accepted C/D owners are never withdrawn here.
                if new_owner is not None and not accepted:c._request_owner_retirement("activation_failed",expected=new_owner)
                with self.lock:
                    if self._native_enable_worker is token:self._native_enable_worker=None
                    live=not self._closing and self._native_text_life==ticket.life
                if live:
                    try:notify(accepted)
                    except Exception:pass
        try:threading.Thread(target=work,name="kouwen-native-text",daemon=True).start()
        except RuntimeError:
            with self.lock:
                if self._native_enable_worker is token:self._native_enable_worker=None
            return False
        return True # native local preparation scheduled; not a model result

    def _pending_c1_stop_binding(self,app,turn,*,verify):
        # A limited C1 reviewed input can still be pending BEFORE its
        # first model route/claim. Expose only the exact private fresh
        # binding, never treat it as an accepted C or stop other A turns.
        from desktop.assistant.native_c_trial import c_trial_source_allowed
        try:
            ticket=turn.ticket;b=ticket.binding;sel=ticket.selection;p=sel.target
            trial=getattr(ticket.scope,"c_trial",None)
            if (turn.accepted or turn.veto.is_set() or "new" in turn.target_veto
                    or app.ingress._turns.get(b.request_id) is not turn
                    or ticket.profile is not self.assistant or ticket.project!=self.dsh_project
                    or app.ingress._now()>=b.deadline_ns
                    or not c_trial_source_allowed(trial,ticket.input.source) or b.source!=ticket.input.source
                    or ticket.scope.screen!="selected-display" or ticket.scope.input!="selected-display"
                    or ticket.scope.dsh_receiver is not None
                    or getattr(p.capability,"c_trial",None)!=trial
                    or p.retired or p.route not in (None,"C")
                    or sel.allowed!=frozenset({("A",None),("C","new")})
                    or type(sel.targets) is not tuple or len(sel.targets)!=1
                    or (b.task_id,b.revision)!=(b.request_id,1)):return None
            target=sel.targets[0]
            if (target.alias!="new" or (target.task_id,target.revision)!=(b.task_id,b.revision)
                    or target.allowed!=frozenset({("C","new")})
                    or target.prior_revision is not None):return None
            # Snapshot may only reveal existing local state; the genuine
            # Stop gesture revalidates the actual grant before cancelling.
            if verify and app.grant_current(ticket) is not True:return None
            return b
        except (AttributeError,TypeError,ValueError,RuntimeError):return None

    def _native_stop_choices(self,owner):
        # Actual original C receipt and actual owned independent D tasks,
        # plus an exact pending C1-eligible reviewed binding. Ordinary A
        # and other unclassified first decisions never become Stop targets.
        from desktop.assistant import delegation
        from desktop.assistant.native_c_trial import C_TRIAL_GOAL_CONTINUOUS
        with self.lock:
            c=self._interaction_consent;app=self._native_first_application
            if (self._closing or c is None or owner is not c._owner or app is None
                    or app._closing or c.store.app is not self.assistant):return ()
            choices=[]
            for pending in tuple(app.ingress._turns.values()):
                b=self._pending_c1_stop_binding(app,pending,verify=True)
                if b is not None:
                    choices.append(NativeFirstStopChoice(app,"P",b.task_id,b.revision,"停止本次待判别指令"))
            plan=app.ingress._intent_wait
            if (plan is not None and plan.deadline>app.ingress._now()
                    and app.ingress._intent_live(plan.original)):
                target=plan.decision.envelope.target(plan.decision.alias)
                if not any((x.task_id,x.revision)==(target.task_id,target.revision) for x in choices):
                    choices.append(NativeFirstStopChoice(app,"P",target.task_id,target.revision,"取消等待中的电脑操作",
                                                        plan.original.binding.request_id))
            ref=app.native_c_prior()
            observed=getattr(app,"_c_observed",None)
            if ref is not None and observed is not None and len(observed)>9 and observed[9] in ("scheduled","running","handoff","goal_paused"):
                choices.append(NativeFirstStopChoice(app,"C",ref.task_id,ref.revision,"停止电脑操作（当前任务）"))
            # Actual accepted C3 claim may outlive the active model FIFO.
            # Keep the original reservation identity in the menu choice.
            for pending in tuple(app.ingress._turns.values()):
                selected=app.ingress.pending_claim_target(pending,verify=True)
                if selected is not None and not any((x.task_id,x.revision)==(selected.task_id,selected.revision) for x in choices):
                    choices.append(NativeFirstStopChoice(app,"C",selected.task_id,selected.revision,
                        "停止等待原生接纳的电脑操作",pending.ticket.binding.request_id))
            turn=app.ingress._active_turn
            if (turn is not None and turn.ticket.scope.c_trial!=C_TRIAL_GOAL_CONTINUOUS
                    and turn.accepted and not turn.veto.is_set()):
                permit=turn.ticket.selection.target;b=turn.ticket.binding
                if getattr(permit,"route",None)=="C" and app.grant_current(turn.ticket):
                    selected=getattr(permit,"selected_target",None)
                    if turn.target_tx is None or selected is not None and turn.accepted_alias==selected.alias:
                        ref=selected if turn.target_tx is not None else b
                        if not any((x.task_id,x.revision)==(ref.task_id,ref.revision) for x in choices):
                            choices.append(NativeFirstStopChoice(app,"C",ref.task_id,ref.revision,"停止已确认的电脑任务"))
            # Retained, already accepted C corrections may wait outside the
            # active FIFO for original release/new observation. Stop the
            # selected execution reference, not its fresh request Binding.
            prior=app.native_c_prior()
            for kept in app.ingress._kept_c.values():
                if (not kept.confirmed or prior is None or kept.prior!=prior
                        or kept.profile is not self.assistant or kept.project!=self.dsh_project
                        or kept.deadline<=time.monotonic_ns()):continue
                ref=kept.execution_ref or kept.binding
                if not any((x.task_id,x.revision)==(ref.task_id,ref.revision) for x in choices):
                    choices.append(NativeFirstStopChoice(app,"C",ref.task_id,ref.revision,"取消等待的新任务" if getattr(kept,"transition",None) in ("queue","replace") else "停止等待的改口任务"))
            if app.dsh is not None:
                # Original lifecycle views may contain both a still-live
                # submitted revision and a definitively unadmitted newer
                # correction. They are distinct execution identities. An
                # unknown newer revision never adopts an older proof.
                # Current delegation's text is only a label for its exact
                # revision, never a grant or a label for another revision.
                try:
                    v=app.view();rows=() if v is None else v["records"]
                    targets=dict.fromkeys((r["taskId"],r["revision"]) for r in rows if r.get("route")=="D")
                except Exception:targets={}
                try:
                    pending=app.pending_d_targets()
                    for target in pending:targets.setdefault(target,None)
                except Exception:pending=()
                try:
                    goals={(t.task_id,t.revision):t.goal
                           for t in delegation.native_owned_tasks(self.assistant,self.dsh_project,live=True)}
                except Exception:goals={}  # optional local display labels
                for task_id,revision in targets:
                    try:
                        # Real owner helper revalidates exact active/pending
                        # target, original durable proof, scope and receiver.
                        # Projection labels and unclassified A cannot mint it.
                        if app.stoppable_d_target(task_id,revision) is not True:continue
                    except Exception:continue
                    goal=goals.get((task_id,revision),"")
                    label="".join(ch for ch in goal if ch.isprintable()).strip()[:30]
                    if not label:
                        label=("待接纳任务" if (task_id,revision) in pending else "原执行任务")
                    choices.append(NativeFirstStopChoice(app,"D",task_id,revision,
                        f"停止专业任务：{label}（版本 {revision} · {task_id[-6:]}）"))
            return tuple(choices)

    def _native_stop_choice(self,owner,choice):
        if type(choice) is not NativeFirstStopChoice:return False
        with self.lock:
            current=self._native_stop_choices(owner)
            # A pending C1 choice may become the EXACT accepted fresh C
            # between the user's menu opening and clicking it. No other
            # route/revision/request may inherit that trusted choice.
            matched=next((x for x in current if x.application is choice.application
                and x.intent_request_id==choice.intent_request_id
                and (x.task_id,x.revision)==(choice.task_id,choice.revision)
                and (x.route==choice.route or choice.route=="P" and x.route=="C")),None)
            if matched is None:return False
            app=choice.application
            if matched.route=="P":
                return "pending_requested" if app.ingress.stop(choice.task_id,choice.revision) else "unconfirmed"
            if matched.route=="C" and choice.intent_request_id is not None:
                return "pending_requested" if app.ingress.stop_pending_claim(choice.intent_request_id,choice.task_id,choice.revision) else "unconfirmed"
            if matched.route=="D":
                # D's precise original Session local veto/Stop is independent
                # of an unclassified or ordinary A first request sharing an
                # uncommitted candidate revision. Never global Stop.
                try:
                    if app.stop_d_target(choice.task_id,choice.revision)!="local_requested":return "unconfirmed"
                except Exception:return "unconfirmed"
                return "dsh_requested" # exact local request; remote proof still pending
            return "computer_requested" if self.native_first_stop(owner,choice.task_id,choice.revision) else "unconfirmed"

    def native_first_text(self,owner,text,source_epoch):
        # Original trusted native keyboard gesture only, not an HTTP/renderer
        # grant or the old fixed-D text preview.
        with self.lock:
            c=self._interaction_consent;a=self._native_first_application
            if a is None or c is None or owner is not c._owner or self._closing:return False
            with c._lock:
                if c._active is not None and c._active.preparing:return False
                # No typed admission during the first new owner's short
                # Capture promotion/start gap; a failed initial activation
                # cannot leave an independently admitted task behind.
                if c._busy is not None and c._owner_authority is c._active:return False
                if not self._text_lane_available(c,a):return False
            return a.ingress.admit_text(text,source_epoch=source_epoch)

    def native_first_stop(self,owner,task_id,revision):
        with self.lock:
            c=self._interaction_consent;a=self._native_first_application
            if a is None or c is None or owner is not c._owner or self._closing:return False
        return a.stop_task(task_id,revision)

    def _retire_dsh_owner_locked(self):
        # Profile/project switch invalidates all exact original local
        # native D creator rows, not just the compatibility selected task.
        first=getattr(self,"_native_first_application",None)
        if first is not None and first.dsh is not None:
            first.dsh.retire_native_owned(self.assistant,self.dsh_project)
        return super()._retire_dsh_owner_locked()

    def _dsh_stop_locked(self,task):
        if self._native_first_application is not None and self._task_matches(task):
            # Native D Session is not the historical one-shot gateway. Local
            # revoke is exact; never reset the whole pairing for one task.
            return self._native_first_application.stop_task(task.task_id,task.revision)
        return super()._dsh_stop_locked(task)

    def bind_activated_listening_native(self,owner,binding):
        # The actual installed launcher supplies the current independent
        # first-decision owner (not a renderer or a guessed D route).
        from desktop.voice.mic import Capture
        if type(binding) is not NativeFirstInputBinding:return False
        return self._bind_activated_listening(owner,selected=binding.selected,ready=binding.ready,
            os_permission=binding.os_permission,start_capture=Capture.start,admit=binding.admit,real=True,
            capture_hint=binding.capture_hint,preflight=binding.preflight,prepare=binding.prepare,
            retire_preparation=binding.retire_preparation,preparation_released=binding.preparation_released,
            revoke_owner=binding.revoke_owner,owner_released=binding.owner_released,
            current_ready_scope=binding.current_ready_scope,current_preflight_scope=binding.current_preflight_scope,
            dialogue_scope_current=binding.dialogue_scope_current,
            audio_enabled=binding.audio_enabled,audio_transport=binding.audio_transport,c_trial=binding.c_trial)

    def _bind_activated_listening(self,owner,*,selected,ready,os_permission,start_capture,admit,real,capture_hint=None,
                                 preflight=None,prepare=None,retire_preparation=None,preparation_released=None,
                                 revoke_owner=None,owner_released=None,current_ready_scope=None,current_preflight_scope=None,
                                 dialogue_scope_current=None,audio_enabled=True,audio_transport="paired",c_trial=None):
        # One explicit private NativeInteractionConsent -> original ordered
        # Capture -> paired signed ASR -> exact original Host admission.
        from desktop.assistant.continuous_listening import ListeningFixtureController
        from desktop.assistant.official_desktop_speech import OfficialListeningAsrAccess
        from desktop.assistant.ordinary_audio_consent import activated_listening_fixture,activated_listening_native,activated_listening_direct
        from desktop.assistant.direct_listening_asr import direct_recipient,DirectListeningAsrAccess
        from desktop.assistant.native_c_trial import valid_c_trial,direct_input_matches
        from computer_engine.runtime.direct_first_provider import KEY_SLOT
        from desktop.voice.mic import Capture
        link=self.dsh
        direct=audio_transport=="direct"
        if (audio_transport not in ("direct","paired") or direct!=(self._native_direct_only and link is None)
                or not valid_c_trial(c_trial) or c_trial is not None and not direct
                or direct and (not real or not audio_enabled or prepare is None)
                or not direct and (type(link) is not OfficialDesktopLink or link.is_loopback_fixture is real
                    or link.voice_preview or link.listening_native is not real)
                or not all(callable(x) for x in (selected,ready,os_permission,start_capture,admit))
                or (start_capture==Capture.start) is not real
                or not real and (current_ready_scope is not None or current_preflight_scope is not None)):return False
        def audio_matches(scope):
            if not audio_enabled:return scope.audio_receiver is None
            if direct:
                # A configured fixed local receiver is not remote service
                # availability or an audio grant. Only the explicit native
                # activation admits a sealed utterance to the actual API.
                return (scope.audio_receiver==direct_recipient() and scope.dsh_receiver is None
                        and scope.c_trial==c_trial and direct_input_matches(c_trial,scope.screen,scope.input,scope.target_signature,scope.target_label)
                        and bool(os.environ.get(KEY_SLOT)))
            return scope.audio_receiver is not None and OfficialListeningAsrAccess.native_recipient(link)==scope.audio_receiver
        def selected_ready(scope):
            if ready(scope) is not True:return False
            if real:return audio_matches(scope)
            return OfficialListeningAsrAccess.status_ready(link)
        def selected_preflight(scope):
            # No provider invocation, microphone, screenshot or OS prompt.
            # Only original signed ASR descriptor and actual configured
            # direct-model/professional-recipient metadata are checked.
            return preflight(scope) is True and real and audio_matches(scope)
        def start(activation):
            # The native owner already checked old release and scope; no
            # dialog or task creation here. A delayed start cannot revive an
            # activation whose Event or durable scope was withdrawn.
            if (not audio_enabled or activation.scope.audio_receiver is None
                    or not (activation.dialogue_current() if direct else activation.authority_current())):return False
            if direct:
                if not audio_matches(activation.scope):return False
                approval=activated_listening_direct(owner,activation,c_trial=c_trial)
                key=os.environ.get(KEY_SLOT)
                if not key:return False
                try:access=DirectListeningAsrAccess(approval,owner,key)
                finally:del key
            else:
                approval=activated_listening_native(owner,activation,link) if real else activated_listening_fixture(owner,activation)
                access=OfficialListeningAsrAccess(approval,owner,link)
            if not access.provider_ready():return False
            with self.lock:
                if self._closing or self._interaction_consent is not activation.controller or self.dsh is not link:return False
                c=self._listening_fixture
                if c is None:
                    c=ListeningFixtureController(approval,owner,start_capture=start_capture,
                        transcribe=access,submit=lambda r:self._accept_listening_fixture(c,owner,r,admit),
                        capture_hint=capture_hint,
                        aggregate_timings=getattr(self,"_measure_native_first",False) is True if real else None)
                    self._listening_fixture=c
                    new=True
                else:new=False
            if not new and not c.rebind_activation(owner,approval,access):return False
            if not activation.local_current():c.revoke();return False
            return c.control(owner,"start",c.view()["captureRevision"])
        def retire(activation):
            c=self._listening_fixture
            if c is not None and c._approval.activation is activation:c.revoke()
            # C2 voice control is bounded by this exact mic activation.
            # Other routes/keyboard retain their prior independent behavior.
            from desktop.assistant.native_c_trial import voice_control_trial
            if voice_control_trial(activation.scope.c_trial) and not activation.text_only:
                app=self._native_first_application
                if app is not None:app.retire_voice_activation(activation)
            # Only pending startup resources belong to this activation.
            if activation.preparing and retire_preparation is not None:
                return retire_preparation(activation) is True
            return True
        def released(activation):
            if activation.preparing and preparation_released is not None:
                if preparation_released(activation) is not True:return False
                # Clear only the exact unadmitted owner this failed start
                # attached, AFTER the real owning callback confirmed release.
                with self.lock:
                    if self._native_first_start_activation is activation:
                        self._native_first_application=None
                        self._native_first_start_activation=None
            c=self._listening_fixture
            if c is None:return True
            prior=c._approval.activation
            if prior is not activation and (prior is None or prior.generation>=activation.generation):return False
            # A failed start may never have rebound the previously released
            # source. That is not a new unknown device.
            s=c._source
            return s is None or (s.join(0) and s.release_known is True)
        def original_owner_released(activation,*,preserve_dialogue=False):
            if owner_released(activation) is not True:return False
            with self.lock:
                # Clear only the exact original owner witness. Accepted C
                # tasks cannot survive a new owner/grant; D's actual local
                # and remote Session lifecycle remains separately controlled.
                if self._native_first_start_activation is activation:
                    if preserve_dialogue:
                        app=self._native_first_application
                        return app is not None and app._physical_detached
                    self._native_first_application=None
                    self._native_first_start_activation=None
                elif preserve_dialogue:return False
            return True
        bound=self.bind_native_interaction_consent(owner,selected=selected,ready=selected_ready,
            os_permission=os_permission,start=start,retire=retire,released=released,
            preflight=None if preflight is None else selected_preflight,prepare=prepare,
            revoke_owner=revoke_owner,owner_released=None if owner_released is None else original_owner_released,
            current_ready_scope=current_ready_scope,current_preflight_scope=current_preflight_scope,
            dialogue_scope_current=None if dialogue_scope_current is None else lambda scope:audio_matches(scope) and dialogue_scope_current(scope))
        if bound:self._native_audio_enabled=audio_enabled
        return bound

    def bind_listening_fixture(self,approval,owner,*,start_capture,transcribe,admit):
        """Trusted test installer only. Existing official QA remains one-shot."""
        from desktop.assistant.continuous_listening import ListeningFixtureController
        from desktop.assistant.official_desktop_speech import OfficialListeningAsrAccess
        if type(transcribe) is OfficialListeningAsrAccess and (
                transcribe._link is not self.dsh or transcribe._approval is not approval
                or transcribe._owner is not owner or not transcribe.provider_ready()):return False
        with self.lock:
            if (self._closing or self._listening_fixture is not None or self._interaction_consent is not None
                    or self._continuous_voice is not None
                    or self.voice is not None or self._dictation_panel is not None
                    or type(self.dsh) is not OfficialDesktopLink or self.dsh.is_loopback_fixture is not True
                    or self.dsh.voice_preview or not callable(admit)
                    or not self._dsh_text_only):return False
            try:
                controller=ListeningFixtureController(approval,owner,start_capture=start_capture,
                    transcribe=transcribe,submit=lambda r:self._accept_listening_fixture(controller,owner,r,admit))
            except (ValueError,TypeError):return False
            self._listening_fixture=controller
            return True

    def _accept_listening_fixture(self,controller,owner,receipt,admit):
        # The exact one-use receipt is accepted under the existing Host
        # input transaction. Callback may only admit synthetic local input;
        # it is not an official DSH/native control or authorization result.
        from desktop.assistant.ordinary_audio_consent import ListeningFinal
        activation=controller._approval.activation
        if activation is not None and not controller._approval.authority_current(owner):return False
        with self.lock:
            if (self._closing or self._listening_fixture is not controller
                    or activation is not None and (activation.controller is not self._interaction_consent
                        or activation.controller.store.app is not self.assistant)
                    or type(receipt) is not ListeningFinal or receipt.source is not controller._source
                    or not receipt.claim(owner)):return False
            return admit(receipt) is True

    def native_listening_fixture_control(self,owner,action,revision):
        # Private callable seam for an in-process synthetic native owner;
        # no public renderer/HTTP payload can contain the owner identity.
        with self.lock:
            controller=self._listening_fixture
            if (controller is None or self._closing or controller._approval.real
                    or controller._approval.activation is not None):return False
        return controller.control(owner,action,revision)

    def mute_voice(self):
        persistent=self._interaction_consent
        if persistent is not None:persistent.mute(persistent._owner)
        c=self._listening_fixture
        if c is not None and persistent is None:c.revoke()
        return super().mute_voice()

    def begin_shutdown(self,*,wait_for_voice=False):
        persistent=self._interaction_consent
        if persistent is not None:persistent.shutdown()
        c=self._listening_fixture
        if c is not None and persistent is None:c.revoke()
        first=self._native_first_application
        if first is not None:first.shutdown(wait=wait_for_voice)
        worker=super().begin_shutdown(wait_for_voice=wait_for_voice)
        if wait_for_voice and ((c is not None and persistent is None and not c.shutdown_confirmed()) or
                (persistent is not None and not persistent.shutdown_confirmed())):
            from desktop.host import _VOICE_SHUTDOWN_UNKNOWN
            if sys.stderr is not None:
                try:print(_VOICE_SHUTDOWN_UNKNOWN,file=sys.stderr)
                except OSError:pass
        return worker

    def snapshot(self,*,native=False):
        state=super().snapshot(native=native)
        with self.lock:
            root=self._appearance_data_root if not self._closing else None
        # Local read only; do not delay Stop under the Host lock. Bad/missing
        # cache supplies no new value, not a default or an accepted command.
        appearance=read_official_appearance(root) if root is not None else None
        with self.lock:
            state["officialWorkbench"]={"available":self._canonical_workbench and not self._closing
                and not self._workbench_pending and _canonical_workbench_available()}
            if (appearance is not None and not self._closing and self._canonical_workbench
                    and root is self._appearance_data_root):
                state["officialAppearance"]=appearance
            if self._plain_keyboard:
                # Remaining local admission only, not a provider-ready claim.
                state["officialTextPreview"]={"available":not self._closing and self.dsh.can_accept() is True}
        if native and self._interaction_consent is not None:
            state["interactionConsent"]=self._interaction_consent.status()
        if native and self._listening_fixture is not None:
            state["listeningFixture"]=self._listening_fixture.view()
        mic=self.native_interaction_mic_view()
        if mic is not None:
            # Renderer gets local evidence for the original slot/animation
            # only. Its HTTP voice commands remain explicitly disabled.
            state["nativeMicControl"]=True
            state["voice"]=mic.voice()
        first=self._native_first_application
        projection=None
        if first is not None:
            projection,conversation=first.views()
            if projection is not None:state["nativeFirstDecision"]=projection
            if conversation is not None:state["nativeConversation"]=conversation
        if mic is not None and self._interaction_consent is not None:
            # Visibility only. The actual GTK button revalidates a private
            # current target; no task ID or grant minted by this projection.
            c=self._interaction_consent
            with c._lock:
                text_ok=self._text_lane_available(c,first)
            rows=() if projection is None else projection["records"]
            stop_ok=any((r.get("route")=="C" and r.get("status") in ("computer_scheduled","computer_running","computer_deferred")
                         or r.get("route")=="D" and r.get("status") in ("dsh_submitted","dsh_queued","dsh_running","dsh_result_unknown"))
                        for r in rows)
            # Original three bubbles evict older progress when ordinary A
            # replies arrive. That is not retirement of an accepted C or
            # its retained correction. Keep the existing Stop icon visible
            # from the already-read local owner projection, never from a
            # new per-snapshot DB/remote check. The native gesture rechecks
            # the exact choice against live authority under Host.lock.
            with self.lock:
                if (not stop_ok and projection is not None and first is self._native_first_application
                        and not first._closing and first._display_scope==projection["scope"]):
                    e=first._c_observed
                    if (e is not None and len(e)>9 and e[9] in ("scheduled","running","handoff")
                            and first._display_key==(e[0],e[2],e[1],e[3],e[5])):
                        stop_ok=True
                    t=first.ingress._active_turn
                    if t is not None and t.accepted and not t.veto.is_set():
                        p=t.ticket.selection.target;x=getattr(p,"selected_target",None)
                        if (getattr(p,"route",None) in ("C","D") and
                                (t.target_tx is None or x is not None and t.accepted_alias==x.alias)):
                            stop_ok=True
                    if not stop_ok:
                        stop_ok=any(first.ingress.pending_claim_target(p,verify=False) is not None
                                    for p in first.ingress._turns.values())
                    if not stop_ok:
                        stop_ok=any(self._pending_c1_stop_binding(first,p,verify=False) is not None
                                    for p in first.ingress._turns.values())
                    if not stop_ok:
                        plan=first.ingress._intent_wait
                        stop_ok=(plan is not None and plan.deadline>first.ingress._now()
                                 and plan.original.profile is self.assistant and plan.original.project==self.dsh_project)
                    if not stop_ok:
                        stop_ok=any(k.confirmed and k.deadline>time.monotonic_ns()
                                    and k.profile is self.assistant and k.project==self.dsh_project
                                    for k in first.ingress._kept_c.values())
            state["nativeFirstControls"]={"text":text_ok,"stop":stop_ok}
        return state

    def command(self,payload):
        # The legacy fixed-D typed/voice paths are unavailable in the new
        # native mode until the independent root's typed/execution ingress
        # is bound. Never silently create a DSH session from raw input.
        if ((self._native_direct_only or type(self.dsh) is OfficialDesktopLink and self.dsh.listening_native)
                and isinstance(payload,dict) and payload.get("kind") in ("text","voice_capture","voice_attention","take_voice_draft")):
            return False
        if (self._interaction_consent is not None and type(payload) is dict
                and payload.get("kind") in ("voice_capture","voice_attention")):return False
        # A selected synthetic lane must not leak to old model/voice
        # paths. Public commands may not enable this test capability.
        if self._listening_fixture is not None and type(payload) is dict and payload.get("kind") in (
                "voice_capture","voice_attention","text","take_voice_draft"):return False
        if type(payload) is dict and payload.get("kind")=="official_workbench_focus":
            # No arbitrary argv/session/paths accepted. This has no access to
            # the model channel or its spent task slot.
            with self.lock:
                if (set(payload)!={"kind"} or not self._canonical_workbench or self._closing
                        or self._workbench_pending or not _canonical_workbench_available()):
                    return False
                self._workbench_pending=True
            try:
                return _open_canonical_workbench()
            finally:
                with self.lock:self._workbench_pending=False
        if not self._plain_keyboard or not isinstance(payload,dict) or payload.get("kind")!="text":
            return super().command(payload)
        # The explicitly selected original native text preview accepts one
        # arbitrary typed goal, not a local command, tool, or voice draft.
        # Preserve the original HTTP _TextSubmission object (and its actual
        # receipt slots); the private prefix is only the existing fresh-task
        # dispatcher, stripped by Host before the actual model sees the text.
        if set(payload)!={"kind","text"} or type(payload.get("text")) is not str:return False
        raw=payload["text"];text=raw.strip()
        prefix="DSH 新任务 "
        if not text or len(prefix+text)>2000 or "\x00" in text:return False
        try:
            if len(text.encode("utf-8"))>8000:return False
        except UnicodeError:return False
        with self.lock:
            # Reject exhausted/unknown single-shot attempts before the old
            # Host command can clear its previous genuine reply or history.
            # Same original Host lock serializes two local text submissions.
            if self._closing or self.dsh.can_accept() is not True:return False
            payload["text"]=prefix+text
            try:return super().command(payload)
            finally:payload["text"]=raw

    def _official_final_route(self,text):
        """This explicit one-shot preview offers D only, without a classifier.

        A unified Host must supply its own authorized first decision. Never
        derive a route from recognized words or a renderer command.
        """
        if type(self.dsh) is OfficialDesktopLink and self.dsh.voice_preview:
            return "D"
        return None

    def _ask_dsh_locked(self,prompt,note=None,**kw):
        if self._native_direct_only or type(self.dsh) is OfficialDesktopLink and self.dsh.listening_native:return False
        # Only the original user's plain typed, new task, once. An exhausted
        # batch does not overwrite the current receipt or create new DSH work.
        if not isinstance(prompt,str) or not prompt.strip() or len(prompt.encode())>8000 or note is not None or kw.get("revise") is not None:return False
        if type(self.dsh) is OfficialDesktopLink and self.dsh.voice_preview:
            from desktop.assistant.continuous_voice import ContinuousFixtureSession
            session=self._continuous_voice
            if (type(session) is not ContinuousFixtureSession or not session.official_desktop_voice
                    or kw.get("source")!="voice" or kw.get("fresh") is not True
                    or not session.reserve_official_voice(prompt,kw.get("voice_current"))):return False
        else:
            if kw.get("source","text")!="text" or kw.get("voice_current") is not None:return False
            if not self.dsh.reserve():return False
        return super()._ask_dsh_locked(prompt,note,**kw)

def _image(path):
    try:
        if not path.is_absolute() or path.resolve()!=path or path.is_symlink():return False
        with path.open("rb") as stream:
            s=os.fstat(stream.fileno())
            return stat.S_ISREG(s.st_mode) and s.st_size==SIZE and bool(s.st_mode&0o111) and hashlib.file_digest(stream,"sha512").hexdigest()==SHA
    except OSError:return False

def submit_fixed_text(core,gateway):
    # Same trusted ordinary Host.command path as keyboard text, fixed one
    # generic fictional goal only. Never reads user's official UI/profile.
    accepted=core.command(dict(kind="text",text="DSH 用一句话解释事件视界")) is True
    deadline=time.monotonic()+90
    terminal=False;reply=False
    if accepted:
        while time.monotonic()<deadline:
            with core.lock:
                phase=core.phase
                if phase in ("done","error"):
                    terminal=True;reply=phase=="done" and gateway.model_posts==1 and gateway.session_id is not None
                    break
            time.sleep(.1)
    print(json.dumps(dict(oneFixedTextAccepted=accepted,hostTerminal=terminal,hostReply=reply,
        sameOfficialTask=reply,sessionFrameReceived=gateway.session_id is not None,modelPosts=gateway.model_posts,localDiagnostic=getattr(gateway,"diagnostic",None),screen=0,input=0,voice=0),separators=(",",":")),flush=True)


def _local_performance_summary(core):
    # Only a user-selected native launcher prints. No renderer, external
    # telemetry, private IDs or profile DB. Missing measurements are null,
    # never fabricated zero HTTP/Files/device-action counts.
    try:
        with core.lock:
            app=core._native_first_application
            controller=core._listening_fixture
            source=None if controller is None else controller._source
            latest=getattr(core,"_native_last_host_metrics",None)
            mic_events=dict(getattr(core,"_native_mic_events",{}))
        first=(app.ingress.performance_snapshot() if app is not None else
               latest.snapshot() if latest is not None else None)
        # Use the existing ASR aggregate; do not create a second voice lane
        # or export diagnostic messages, identities, transcripts or media.
        src=None if source is None else source.diagnostic_view()
        voice=None if src is None else {"jobStarted":src.get("decodeStarted"),
               "accepted":src.get("decodeAccepted"),"latency":src.get("listeningLatency"),
               "endpoint":src.get("listeningEndpoint")}
        startup=getattr(core,"_native_startup_metrics",None)
        return {"kouwenLocalTiming":1,"first":first,"voiceLatestActivation":voice,
                "startup":None if startup is None else startup.snapshot(),
                "briefing":getattr(core,"_native_briefing_diagnostic",None),"micControls":mic_events,
                "voiceActivations":None if controller is None else controller.activation_diagnostics()}
    except Exception:
        # Broken pipe, diagnostic unavailability etc must not block Stop/
        # resource reclamation or change accepted task outcomes.
        pass


def _verified_x11_preview_selection(selection,env):
    # Private installer entrance only. Verify the actual current readonly
    # native metadata again before opening the original official app/profile.
    # Do not change normal Wayland preview or silently fallback between them.
    import asyncio
    from desktop.assistant.direct_native_launcher import InstalledDirectSelection
    from computer_engine.runtime.x11_display_preflight import preflight_x11_displays
    if (type(selection) is not InstalledDirectSelection or selection.screen!="selected-display"
            or selection.display is None or selection.target_signature is None
            or env.get("XDG_SESSION_TYPE","").lower()!="x11" or env.get("WAYLAND_DISPLAY")
            or not env.get("DISPLAY")):return False
    try:
        actual=asyncio.run(preflight_x11_displays(executable=selection.native,
            expected_sha256=selection.native_sha256,desktop_env=dict(env)))
        exact=[d for d in actual if (d.id,d.target_signature,d.label)==
               (selection.display,selection.target_signature,selection.target_label)]
        return len(exact)==1
    except (OSError,ValueError,RuntimeError,asyncio.TimeoutError):return False


def main(*,native_first_owner_factory=None,native_x11_selection=None,native_startup_metrics=None,native_direct_only=False):
    # This callable is supplied only by the trusted installed launcher.
    # Direct CLI invocation cannot acquire a first-decision adapter from
    # flags, paths, renderer messages or a synthetic fallback.
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--appimage",type=Path)
    p.add_argument("--official-dsh-home",type=Path)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--confirmed-one-official-text-preview",action="store_true")
    mode.add_argument("--confirmed-one-official-voice-preview",action="store_true",
        help="Experimental one complete direct utterance; separate native raw-audio consent required")
    mode.add_argument("--confirmed-native-continuous-preview",action="store_true",
        help="Trusted installed launcher only; currently bound first-decision owner and existing private profile required")
    p.add_argument("--local-aggregate-timings",action="store_true",
        help="Print local aggregate timings at native preview exit; no media, text, keys, task identifiers or remote export")
    p.add_argument("--assistant-profile",type=Path,
        help="Existing app-private Assistant database (native continuous mode only)")
    p.add_argument("--existing-official-app-normally-exited",action="store_true")
    p.add_argument("--submit-once",action="store_true",help="Send only the fixed fictional one-line event-horizon question through the original Host, once")
    args=p.parse_args()
    native=args.confirmed_native_continuous_preview
    if type(native_direct_only) is not bool:return 2
    if native_direct_only:
        from desktop.assistant.direct_native_launcher import InstalledDirectSelection
        from desktop.assistant.native_c_trial import direct_input_matches
        if (not native or type(native_x11_selection) is not InstalledDirectSelection
                or native_x11_selection.audio_transport!="direct" or native_x11_selection.dsh_enabled
                or not native_x11_selection.audio_enabled
                or not direct_input_matches(native_x11_selection.c_trial,native_x11_selection.screen,
                    native_x11_selection.input,native_x11_selection.target_signature,native_x11_selection.target_label)):return 2
    elif getattr(native_x11_selection,"audio_transport",None)=="direct":return 2
    startup=None
    if native and args.local_aggregate_timings:
        from desktop.assistant.first_turn_metrics import NativeStartupMetrics
        if native_startup_metrics is not None and type(native_startup_metrics) is not NativeStartupMetrics:return 2
        startup=NativeStartupMetrics() if native_startup_metrics is None else native_startup_metrics
        startup.preflight_attempt()
    native_profile=None
    ozone_platform="wayland"
    if native_x11_selection is not None and not native:return 2
    if native:
        if (not callable(native_first_owner_factory) or args.submit_once or args.assistant_profile is None):
            print("连续语音首决策入口未接通；没有启动本次语音、开麦或外发。",file=sys.stderr)
            return 2
        if native_x11_selection is not None:
            if not _verified_x11_preview_selection(native_x11_selection,os.environ):
                print("X11 实验预览需要当前真实选屏指纹；未启动原工作台或采集。",file=sys.stderr)
                return 2
            from desktop.assistant.direct_native_launcher import installed_factory
            # Same exact verified config; a separate injected factory cannot
            # substitute another owner for this X11 selection.
            native_first_owner_factory=installed_factory(native_x11_selection)
            ozone_platform="x11"
            print("已选 X11 限权独立首脑与 ASR。" if native_direct_only else "已选 X11 实验预览；官方 AppImage 的实际桌面兼容性仍需本机验收。",file=sys.stderr)
        elif not os.environ.get("WAYLAND_DISPLAY"):
            print("默认官方桌面预览仍仅验证 Wayland。纯 X11 需显式实验预览和真实选屏；未启动。",file=sys.stderr)
            return 2
        profile=args.assistant_profile
        if not profile.is_absolute() or profile.is_symlink() or profile.resolve()!=profile or not profile.is_file():return 2
    elif args.assistant_profile is not None or args.local_aggregate_timings:return 2
    if (sys.platform!="linux" or args.confirmed_one_official_voice_preview and args.submit_once or
            not native_direct_only and (args.appimage is None or args.official_dsh_home is None
                or not args.existing_official_app_normally_exited or not _image(args.appimage))):return 2
    # This is the already-configured official Home selected by the owner,
    # not a new official profile. Check metadata only; do not read files.
    dsh_home=args.official_dsh_home
    if not native_direct_only and (not dsh_home.is_absolute() or dsh_home.resolve()!=dsh_home or dsh_home.is_symlink() or not dsh_home.is_dir()):return 2
    runtime=Path(os.environ.get("XDG_RUNTIME_DIR",""))
    if not runtime.is_absolute() or runtime.resolve()!=runtime or not runtime.is_dir() or runtime.stat().st_uid!=os.getuid():return 2
    if ozone_platform=="wayland" and not os.environ.get("WAYLAND_DISPLAY"):return 2
    data=Path(os.environ.get("XDG_DATA_HOME",str(Path.home()/".local/share")))
    workspace=data/"kouwen"/"desktop-text-workspace"
    if not native:
        workspace.mkdir(parents=True,mode=0o700,exist_ok=True)
        if workspace.resolve()!=workspace or workspace.is_symlink() or workspace.stat().st_uid!=os.getuid() or stat.S_IMODE(workspace.stat().st_mode)!=0o700 or any(workspace.iterdir()):return 2
    root=process=gateway=None
    if not native_direct_only:
        pair=secrets.token_hex(16);secret=secrets.token_hex(32)
        root=runtime/("kouwen-dsh-"+pair);root.mkdir(mode=0o700)
    # Existing official app settings and credential storage remain exactly
    # where the user configured them. No environment API key is read/copied.
    allowed=("PATH","HOME","USERPROFILE","SHELL","LANG","LANGUAGE","XDG_RUNTIME_DIR","XDG_CONFIG_HOME","XDG_DATA_HOME","XDG_CACHE_HOME","XDG_STATE_HOME",
             "XDG_CURRENT_DESKTOP","XDG_SESSION_TYPE","WAYLAND_DISPLAY","DISPLAY","XAUTHORITY","DBUS_SESSION_BUS_ADDRESS",*DESKTOP_IM_ENV_KEYS)
    env={k:os.environ[k] for k in allowed if k in os.environ}
    if not native_direct_only:
        env.update(DSH_HOME=str(dsh_home),DSH_KOUWEN_PAIR_ID=pair,DSH_KOUWEN_PAIR_SECRET=secret,APPIMAGE_EXTRACT_AND_RUN="1",XDG_DATA_HOME=str(data))
        if args.confirmed_one_official_voice_preview:env["DSH_KOUWEN_VOICE_PREVIEW"]="1"
        if native:env.update(DSH_KOUWEN_NATIVE_LISTENING="1",DSH_KOUWEN_DIRECT_FIRST="1")
    try:
        if not native_direct_only:subprocess.run(["unshare","-Ur","true"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True,timeout=5)
        _check_web_assets(timeline=False);runner=_prepare_native()
        # Do not open or initialize the persistent profile before all
        # actual launch preflights have succeeded.
        if native:native_profile=Assistant(profile)
    except (OSError,ValueError,RuntimeError,subprocess.SubprocessError):
        if root is not None:root.rmdir()
        return 2
    if startup is not None:startup.preflight_verified()
    if not native_direct_only:
        # The owner explicitly confirmed the previous normal app fully exited.
        # Launch the same trusted official AppImage and same existing Home, once.
        try:
            if startup is not None:startup.spawn_attempt()
            process=subprocess.Popen([str(args.appimage),"--ozone-platform="+ozone_platform],env=env,
                        stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
        except OSError:
            try:root.rmdir()
            except OSError:pass
            print("未能启动已校验的官方工作台；未开启麦克风或采集。",file=sys.stderr)
            return 2
        if startup is not None:startup.spawned()
        gateway=OfficialDesktopLink(root,secret,process,voice_preview=args.confirmed_one_official_voice_preview,listening_native=native)
    resources=None
    audio_worker=audio_session=audio_source=core=prepared=None
    try:
        state_context=contextlib.nullcontext(native_profile.path.parent) if native else tempfile.TemporaryDirectory(
            prefix="kw-native-paired-voice-" if gateway.voice_preview else "kw-native-paired-text-")
        with state_context as local:
            app=native_profile if native else Assistant(Path(local)/"state.sqlite3")
            core=CompanionHost(app,dsh=gateway,dsh_text_only=True,native_direct_only=native_direct_only,canonical_workbench=not native_direct_only,
                               appearance_data_root=data,plain_keyboard=not (native or args.submit_once or gateway.voice_preview))
            if native:
                core._measure_native_first=args.local_aggregate_timings
                core._native_startup_metrics=startup
                if args.local_aggregate_timings:
                    from desktop.qa.native_first_resources import RootResources
                    try:resources=RootResources(core,process).start()
                    except (OSError,ValueError,RuntimeError):pass
                # Only a lazy private actual launcher can provide metadata
                # before the user review. No original native computer owner
                # or capture is constructed by this main before that review.
                try:prepared=native_first_owner_factory(core,gateway)
                except Exception:prepared=None
                if (type(prepared) is not PreparedNativeFirstBinding or
                        not core.bind_activated_listening_native(prepared.owner,prepared.binding)):
                    print("实际首决策接入未就绪；未开启麦克风或发送。",file=sys.stderr)
                    return 2
            if gateway is not None and gateway.voice_preview:
                # Same original official process, no additional window or
                # microphone. A missing loaded row must fail before consent
                # and source creation, not after the user has spoken.
                ready=gateway.wait_voice_provider()
                print(json.dumps(dict(officialVoiceProviderReady=ready,rawAudioOpened=False,realProvider=0,device=0),
                    separators=(",",":")),flush=True)
                if ready is not True:return 2
                from desktop.assistant.ordinary_audio_consent import present_native_desktop_audio_approval
                from desktop.qa.native_ordinary_direct_audio import prepare_direct_audio_session
                from desktop.qa.native_ordinary_cloud_dsh import OrdinaryAudioWorker
                owner=object();approval=present_native_desktop_audio_approval(owner,gateway)
                if approval is None:return 2
                audio_session,audio_source=prepare_direct_audio_session(core,approval,owner)
                audio_worker=OrdinaryAudioWorker(audio_session,audio_source,approval,owner)
                audio_worker.start() # source remains closed until original mic click
            with make_server(core) as server:
                if native:
                    # This is a private native-menu/delete-event callback,
                    # never renderer/HTTP input. Report intent even if a
                    # later cleanup returns an error; the exit status is
                    # still observed and preserved separately by the guide.
                    announced=False
                    def user_exit():
                        nonlocal announced
                        if announced:return
                        announced=True
                        try:print('{"kouwenLocalLifecycle":1,"event":"user_exit"}',flush=True)
                        except OSError:pass
                    server._native_user_exit=user_exit
                if args.submit_once:
                    # Native UI is still the original app. No synthetic
                    # keyboard/input injection or alternate model client.
                    worker=threading.Thread(target=submit_fixed_text,args=(core,gateway),daemon=True)
                    worker.start()
                serve_native(server,runner)
    finally:
        local_summary=None
        if native and args.local_aggregate_timings and core is not None:
            local_summary=_local_performance_summary(core)
        if native and core is not None and not core._closing:core.begin_shutdown(wait_for_voice=True)
        if type(prepared) is PreparedNativeFirstBinding:
            # Release local factory resources only; no second process/owner.
            try:prepared.close()
            except Exception:pass
        if native and args.local_aggregate_timings and core is not None:
            try:
                if local_summary is not None:print(json.dumps(local_summary,allow_nan=False,separators=(",",":")),flush=True)
                print(json.dumps({"kouwenLocalResources":1,"roots":None if resources is None else resources.finish()},
                                 allow_nan=False,separators=(",",":")),flush=True)
            except (OSError,ValueError):pass
            # All original owners have had an opportunity to report actual
            # close. Unknown/missing result (including forced exit) stays null.
            try:print(json.dumps({"kouwenLocalNativeTiming":1,"owner":getattr(core,"_native_last_owner_timing",None)},
                                 allow_nan=False,separators=(",",":")),flush=True)
            except (OSError,ValueError):pass
            # Separate diagnostic-only schema: never an input grant or
            # verified captured frame. Absence remains null; no raw media.
            try:
                report=getattr(core,"_native_last_portal_diagnostic",None)
                if report is not None:
                    from computer_engine.runtime.portal_report import validate_portal_report
                    report=validate_portal_report(report)
                print(json.dumps({"kouwenLocalPortalDiagnostic":1,"report":report},
                                 allow_nan=False,separators=(",",":")),flush=True)
            except (OSError,ValueError,TypeError):pass
        if audio_worker is not None:audio_worker.stop()
        if audio_session is not None:audio_session.withdraw();audio_session.join(3)
        if audio_source is not None:audio_source.stop();audio_source.join(3)
        if gateway is not None:gateway.reset()
        # Only the paired launch has a scratch directory; never touch the
        # user's official app/profile/workspace from independent A/voice.
        if root is not None:
            for path in root.iterdir():
                if path.name in ("bridge.sock","grant.json","grant.tmp","speech.sock","speech-grant.json","speech-grant.tmp","speech-provider-status.json","speech-provider-status.tmp") or path.name.startswith("used-") or native and path.name in (
                        "listening-speech.sock","listening-speech-grant.json","listening-speech-grant.tmp",
                        "native-listening-provider-status.json","native-listening-provider-status.tmp"):
                    if not path.is_dir():path.unlink(missing_ok=True)
            try:root.rmdir()
            except OSError:pass
    return 0

if __name__=="__main__":raise SystemExit(main())
