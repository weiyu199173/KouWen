"""Installed, explicitly configured native preview launcher.

No media or Brain is opened before the original native consent transaction.
The existing authenticated paired official DSH carrier is the sole D access.
One original brain/native process, its one pipe poller, and an owner scope
independent of microphone activation. No automatic receiver/screen fallback.
"""
from __future__ import annotations
import asyncio, concurrent.futures, os, re, secrets, stat, threading, time
from dataclasses import dataclass, field
from pathlib import Path
from .persistent_interaction_consent import InteractionReceiver, InteractionScope
from .official_desktop_speech import OfficialListeningAsrAccess
from .official_owner_access import OfficialOwnerAccess
from .official_first_dsh import OfficialDshConfiguration
from .native_first_application import NativeFirstApplication, NativeFirstCapability
from .native_c_trial import C_TRIAL_VOICE_KEYBOARD_MULTIACTION,C_TRIAL_GOAL_CONTINUOUS,C3_ACTION_PROFILE,C3_GOAL_MAX_ACTIONS,C3_GOAL_MAX_SECONDS,native_review_matches,valid_c_trial,direct_input_matches
from computer_engine.runtime.direct_first_provider import DirectFirstReceiver, KEY_SLOT, NAME
from computer_engine.runtime.direct_owner_bootstrap import DirectOwnerSelection
from computer_engine.runtime.native_frame_factory import local_clock_ref
from computer_engine.runtime.owner_generation import OwnerGeneration, BrainStartupExited, OwnerLaunchStageError, _check_python
from computer_engine.runtime.native_owner_process import verify_native_executable, NativeOwnerLaunchError

def direct_keyboard_scope(screen,signature=None,label=None):
    """The exact no-audio/no-input/no-D scope used by the native guide and Host."""
    r=DirectFirstReceiver()
    return InteractionScope(None,InteractionReceiver(r.provider,r.endpoint,r.configuration),screen,"none",
                            target_signature=signature,target_label=label)


def direct_voice_scope(screen,signature=None,label=None,*,c_trial=None,c3_max_actions=None,c3_max_seconds=None):
    """Independent voice + text; C1 range requires a fresh exact scope."""
    if c_trial==C_TRIAL_GOAL_CONTINUOUS and c3_max_actions is None and c3_max_seconds is None:
        c3_max_actions,c3_max_seconds=C3_GOAL_MAX_ACTIONS,C3_GOAL_MAX_SECONDS
    input_range="none" if c_trial is None else "selected-display"
    if not direct_input_matches(c_trial,screen,input_range,signature,label):
        raise ValueError("exact explicit direct interaction range required")
    from .direct_listening_asr import direct_recipient
    r=DirectFirstReceiver()
    return InteractionScope(direct_recipient(),InteractionReceiver(r.provider,r.endpoint,r.configuration),screen,input_range,
                            target_signature=signature,target_label=label,c_trial=c_trial,c3_max_actions=c3_max_actions,c3_max_seconds=c3_max_seconds)


@dataclass(frozen=True,slots=True,repr=False)
class InstalledDirectSelection:
    python:Path
    python_sha256:str
    native:Path
    native_sha256:str
    runtime_home:Path
    port:int
    workspace_id:str|None
    workspace_path:str|None
    agent_preset:str|None
    screen:str="selected-display"
    input:str="selected-display"
    display:int|None=None
    tokens:int=600
    target_signature:str|None=None
    target_label:str|None=None
    dsh_enabled:bool=True
    audio_enabled:bool=True
    audio_transport:str="paired"
    c_trial:str|None=None
    def __post_init__(self):
        # Explicit installed paths/digests and user-selected official workspace.
        # No search for a running brain, key, private DSH files or workspace.
        if (not isinstance(self.runtime_home,Path) or not self.runtime_home.is_absolute()
                or self.runtime_home.is_symlink() or self.runtime_home.resolve()!=self.runtime_home
                or not self.runtime_home.is_dir() or self.runtime_home.stat().st_uid!=os.getuid()
                or stat.S_IMODE(self.runtime_home.stat().st_mode)&0o077 or type(self.port) is not int or not 1<=self.port<=65535
                or type(self.dsh_enabled) is not bool or type(self.audio_enabled) is not bool
                or self.audio_transport not in ("paired","direct")
                or not valid_c_trial(self.c_trial)
                or self.c_trial is not None and (self.audio_transport!="direct" or self.display is None)
                or self.audio_transport=="direct" and (not self.audio_enabled or self.dsh_enabled
                    or not direct_input_matches(self.c_trial,self.screen,self.input,self.target_signature,self.target_label))
                or not self.audio_enabled and (self.dsh_enabled or self.input!="none")
                or type(self.tokens) is not int or not 1<=self.tokens<=16384
                or not ((not self.dsh_enabled and (self.workspace_id,self.workspace_path,self.agent_preset)==(None,None,None))
                    or (all(type(x) is str and x and len(x.encode())<=512 for x in (self.workspace_id,self.agent_preset))
                        and isinstance(self.workspace_path,str) and self.workspace_path.startswith("/")
                        and len(self.workspace_path.encode())<=4096))
                or self.screen not in ("none","selected-display") or self.input not in ("none","selected-display")
                or self.screen=="none" and (self.input!="none" or self.display is not None)
                or self.display is not None and (type(self.display) is not int or not 0<self.display<2**32)
                or (self.display is None)!=(self.target_signature is None)
                or self.target_signature is not None and (type(self.target_signature) is not str or not re.fullmatch("[0-9a-f]{64}",self.target_signature)
                    or type(self.target_label) is not str or not self.target_label or len(self.target_label.encode())>120 or not self.target_label.isprintable())):
            raise ValueError("explicit installed direct selection required")
        _check_python(self.python,self.python_sha256)
        verify_native_executable(self.native,self.native_sha256)

@dataclass(eq=False,slots=True,repr=False)
class _Owned:
    activation:object
    scope:InteractionScope
    generation:int
    selection:object=field(default_factory=object)
    process:object=None
    application:object=None
    poller:object=None
    monitor:object=None
    launching:bool=True
    retiring:bool=False
    released:bool=False
    reaped:bool=False              # actual native + brain exits
    input_possible:bool=False      # direct Gate allowed physical input
    release_unknown:bool=False    # reaped != actual confirmed input release
    retire_dsh:bool=False          # explicit scope/profile/app retirement only
    closing:object=None
    dialogue_detached:bool=False
    reconnecting:bool=False
    reconnect_requested:bool=False

class DirectNativeLauncher:
    # Metadata refresh is local authenticated official IPC only, never a
    # model call or media. All UI and Host hot paths use the immutable sample.
    METADATA_TTL=80.
    def __init__(self,host,gateway,config:InstalledDirectSelection):
        if (type(config) is not InstalledDirectSelection or host.dsh is not gateway
                or config.runtime_home==host.assistant.path.parent.resolve()):
            raise ValueError("installed original paired Host required")
        direct=config.audio_transport=="direct"
        if direct!=(gateway is None and getattr(host,"_native_direct_only",False) is True):
            raise ValueError("exact direct-only or paired Host required")
        self.host,self.gateway,self.config=host,gateway,config
        self.official_process=None if direct else gateway.process
        self.profile=host.assistant;self.project=host.dsh_project
        self.owner=object();self.access=None if direct else OfficialOwnerAccess(gateway)
        self.lock=threading.RLock();self.state=None;self.closed=False;self._loop_stop_requested=False
        # Launcher-lifetime logical ingress (explicitly bound by the actual
        # Host assembly, never selected by model, user text or renderer).
        # No callback => preserve the existing complete-retirement path.
        self._offline_intent=None;self._offline_retire=None;self._offline_available=None;self._offline_detach=None;self._voice_highwater=None
        self._last_capture_hint=None
        self._meta=None;self._meta_at=0.
        self.loop=asyncio.new_event_loop()
        # Keep the actual owned-process cleanup alive on ordinary app exit.
        # Do not abandon a still-running original native/brain child just
        # because a GUI close timeout expired.
        self._thread=threading.Thread(target=self._run_loop,name="kouwen-native-owner-loop",daemon=False)
        self._thread.start()
        self._metadata=asyncio.run_coroutine_threadsafe(self._metadata_loop(),self.loop)
    def _run_loop(self):
        asyncio.set_event_loop(self.loop)
        try:self.loop.run_forever()
        finally:
            # This private event loop belongs only to this installed owner.
            # Let cancellations complete; never abandon live asyncio tasks.
            pending=asyncio.all_tasks(self.loop)
            for task in pending:task.cancel()
            if pending:self.loop.run_until_complete(asyncio.gather(*pending,return_exceptions=True))
            self.loop.run_until_complete(self.loop.shutdown_asyncgens())
            self.loop.run_until_complete(self.loop.shutdown_default_executor())
            self.loop.close()
    def _base_current(self):
        h=self.host
        if (self.closed or h._closing or h.dsh is not self.gateway
                or h.assistant is not self.profile or h.dsh_project!=self.project):return False
        if self.config.audio_transport=="direct":
            return self.gateway is None and h._native_direct_only is True
        if self.gateway.process is not self.official_process:return False
        # Signed ASR status may survive an abrupt process death. A cached
        # descriptor never proves that a dead/replaced official pair is live.
        try:return self.official_process.poll() is None
        except (AttributeError,OSError,RuntimeError):return False
    def _read_metadata(self):
        if not self._base_current():return None
        stat=self.access.status(self._base_current)
        if type(stat) is not dict:return None # unavailable is not changed
        r=stat.get("dReceiver")
        if stat.get("first") is not None:
            with self.lock:self._meta=None
            return None
        if stat.get("dService") is not True or type(r) is not dict:
            # A temporarily unready D service cannot authorize a new D post.
            # It also is not evidence the previously reviewed recipient
            # changed; do not break unrelated A/C or require repeated review.
            with self.lock:self._meta_at=0.
            return None
        # Actual signed receiver change retires the old scope immediately;
        # a busy/failed metadata read alone is not evidence of a new scope.
        with self.lock:
            old=self._meta
            if old is not None and (old.provider,old.model,old.reasoning_effort,old.endpoint,old.configuration)!=(
                    r.get("provider"),r.get("model"),r.get("reasoningEffort"),r.get("endpoint"),r.get("configuration")):
                self._meta=None
        args=dict(workspaceId=self.config.workspace_id,workspacePath=self.config.workspace_path,
            agentPreset=self.config.agent_preset,provider=r["provider"],model=r["model"],reasoningEffort=r["reasoningEffort"])
        d=self.access.describe_d(args,self._base_current)
        if type(d) is not dict or d["configuration"]!=r["configuration"] or d["endpoint"]!=r["endpoint"]:return None
        return OfficialDshConfiguration(d["workspaceId"],d["workspacePath"],d["agentPreset"],d["provider"],d["model"],
            d["reasoningEffort"],d["configuration"],d["endpoint"])
    async def _metadata_loop(self):
        if not self.config.dsh_enabled:return
        while self._base_current():
            try:
                m=await asyncio.to_thread(self._read_metadata)
                if m is not None and self._base_current():
                    with self.lock:self._meta=m;self._meta_at=time.monotonic()
                    startup=getattr(self.host,"_native_startup_metrics",None)
                    if startup is not None:startup.paired_observed("d")
            except asyncio.CancelledError:raise
            except Exception:pass # absence/expiry is not a grant
            await asyncio.sleep(15. if self._meta is not None else 2.)
    def describe_d(self):
        if not self.config.dsh_enabled:return None
        with self.lock:
            return self._meta if self._base_current() and time.monotonic()-self._meta_at<self.METADATA_TTL else None
    def selected(self):
        if not self._base_current() or not os.environ.get(KEY_SLOT) or not local_clock_ref():return None
        if self.config.audio_transport=="direct":
            return direct_voice_scope(self.config.screen,self.config.target_signature,self.config.target_label,
                                      c_trial=self.config.c_trial)
        asr=OfficialListeningAsrAccess.native_recipient(self.gateway) if self.config.audio_enabled else None
        # Scope preserves the last *actual positively verified* recipient;
        # describe_d() separately expires authorization for D submissions.
        with self.lock:selected=self._meta
        if self.config.audio_enabled and asr is None or self.config.dsh_enabled and selected is None:return None
        r=DirectFirstReceiver()
        scope=(direct_keyboard_scope(self.config.screen,self.config.target_signature,self.config.target_label)
               if not self.config.audio_enabled else
               InteractionScope(asr,InteractionReceiver(r.provider,r.endpoint,r.configuration),self.config.screen,
                   self.config.input,dsh_receiver=InteractionReceiver(selected.provider,selected.endpoint,selected.configuration) if self.config.dsh_enabled else None,
                   target_signature=self.config.target_signature,target_label=self.config.target_label))
        startup=getattr(self.host,"_native_startup_metrics",None)
        if startup is not None:startup.paired_observed("scope")
        return scope
    def preflight(self,scope):
        # Exact local config, metadata and original artifact verification.
        # No permission file writes, capture, provider request or subprocess.
        return self.selected()==scope and self._base_current()
    def bind_offline_intent(self,handler,retire,available,detach):
        """Private installed Host intent arbiter, never a native-input grant.

        Handler is responsible for strict same-receiver model intent,
        one-send ledger and logical projection; it must not route an input
        through the retired owner. Retire cancels that independent carrier.
        """
        if (self.config.c_trial!=C_TRIAL_GOAL_CONTINUOUS or self.gateway is not None
                or not all(callable(x) for x in (handler,retire,available,detach)) or not self._base_current()):return False
        with self.lock:
            if self.closed or self._offline_intent is not None:return False
            self._offline_intent,self._offline_retire=handler,retire
            self._offline_available,self._offline_detach=available,detach
            return True

    def dialogue_scope_current(self,scope):
        # Positive *configured text/ASR path* and same scope only. Actual
        # durable review remains separately freshly checked by consent.
        with self.lock:available=self._offline_available
        return (available is not None and self.config.c_trial==C_TRIAL_GOAL_CONTINUOUS
                and self._base_current() and self.selected()==scope and self.gateway is None
                and available(scope) is True)

    def _clear_offline_binding(self,reason):
        with self.lock:
            retire=self._offline_retire
            self._offline_intent=self._offline_retire=self._offline_available=self._offline_detach=None
        if retire is not None:
            try:retire(reason)
            except Exception:pass

    def _physical_scope_matches_or_absent(self,s):
        # EOF/dead process/no fresh native evidence can detach the physical
        # lane. Actual positive mismatching OS/target evidence is not this.
        try:
            if s.process is None:return True
            e=s.process.owner.direct_evidence
            if e is None:return True
            r=e["review"]
            return (r["scope_revision"]==s.activation.revision and r["receiver"]["owner_generation"]==s.generation
                    and r["screen"]==s.scope.screen and r["input"]==s.scope.input
                    and native_review_matches(s.scope.c_trial,r)
                    and r["receiver"]["configuration"]==s.scope.model_receiver.configuration
                    and r.get("target_signature")==self.config.target_signature
                    and e.get("target_signature")==self.config.target_signature)
        except (ValueError,KeyError,AttributeError,TypeError):return False

    def _evidence(self,s):
        if (s is None or s.retiring or s.released or s.process is None or not self._base_current()
                or s.process.brain.returncode is not None or s.process.client.process.returncode is not None):return None
        e=s.process.owner.direct_evidence
        if e is None:return None
        r=e["review"]
        if (r["scope_revision"]!=s.activation.revision or r["receiver"]["owner_generation"]!=s.generation
                or r["screen"]!=s.scope.screen or r["input"]!=s.scope.input
                or not native_review_matches(s.scope.c_trial,r)
                or r["receiver"]["configuration"]!=s.scope.model_receiver.configuration
                or r.get("target_signature")!=self.config.target_signature or e.get("target_signature")!=self.config.target_signature):return None
        return e
    def os_permission(self,scope):
        with self.lock:s=self.state
        return s is not None and s.scope==scope and self.selected()==scope and self._evidence(s) is not None
    def ready(self,scope):
        with self.lock:s=self.state
        return bool(s is not None and s.application is not None and self.os_permission(scope))
    def _capability(self,s):
        if self.state is not s or self._evidence(s) is None or self.selected()!=s.scope:return None
        return NativeFirstCapability(s.selection,s.generation,s.scope.model_receiver,NAME,s.scope.screen,s.scope.input,
            True,self.config.tokens,dsh_receiver=s.scope.dsh_receiver,
            target_signature=s.scope.target_signature,target_label=s.scope.target_label,
            context_allowed=True,multi_target=True,audio_enabled=self.config.audio_enabled,audio_transport=self.config.audio_transport,
            c_trial=self.config.c_trial, **({"c3_max_actions":s.scope.c3_max_actions,"c3_max_seconds":s.scope.c3_max_seconds} if s.scope.c_trial==C_TRIAL_GOAL_CONTINUOUS else {}))
    def _current_capability(self,s,value):
        return value is not None and self._capability(s)==value and value.selection is s.selection
    def _authorize(self,s,ticket,proposal,reserved,c_prior,d_prior):
        # Host original active authenticated reservation is the sole source.
        # An authorized pending C is not yet an executed action or a task ref.
        a=s.application
        if a is None or not self.os_permission(s.scope):return False
        t=a.ingress._turns.get(ticket.binding.request_id)
        return bool(t is not None and t is a.ingress._active_turn and t.ticket is ticket and t.reserved==reserved
                    and a.ingress.authoritative_reservation(t.header))
    def _claimed(self,s,ticket,prior):
        a=s.application
        if a is None or not self.os_permission(s.scope):return False
        t=a.ingress._turns.get(ticket.binding.request_id)
        return bool(t is not None and (t is a.ingress._active_turn or a.ingress._claim_lane(t)) and t.ticket is ticket and t.accepted
                    and not t.veto.is_set() and ticket.selection.target.route=="C")
    def _stop_c(self,s,task_id,revision):
        a=s.application
        # Use the actual claimed request/nonce/header/manifest, not a
        # reusable native task number. A delayed Stop can never land on
        # the same native task's newer revision.
        if a is None or self.state is not s or self._evidence(s) is None:return False
        cancel=a.native_c_cancel(task_id,revision)
        if cancel is None:return False
        async def stop():
            try:await s.process.owner.send("kouwen.first.v1",cancel)
            except Exception:pass # independently observed result, not proof of Stop
        asyncio.run_coroutine_threadsafe(stop(),self.loop)
        return True
    async def _poll(self,s):
        metric=getattr(s.activation,"startup_trace",None)
        def observed(name):
            if metric is not None:metric.owner_failure(name)
        try:
            while self.state is s and not s.retiring:
                event=await s.process.owner.poll()
                if event is False:
                    if not s.retiring:observed("ownerPollEOF")
                    break
                # The original private pipe consumes/validates this metadata
                # itself. Opt-in retain the last observed copy only for the
                # local exit report; never feed it to the model or authority.
                if (event is None and self.state is s and not s.retiring
                        and getattr(self.host,"_measure_native_first",False) is True):
                    diagnostic=s.process.owner.portal_diagnostic
                    if diagnostic is not None:self.host._native_last_portal_diagnostic=diagnostic
        except asyncio.CancelledError:raise
        except Exception:
            if not s.retiring:
                observed("ownerPollFirstWireRejected" if getattr(s.process.owner,"first_reply_wire_rejected",0)>0 else "ownerPollProtocolRejected")
        finally:
            if not s.retiring:
                s.activation.owner_lost(physical_loss=self._physical_scope_matches_or_absent(s))
                await self._release(s)
    async def _monitor(self,s):
        while self.state is s and not s.retiring:
            # Preparing is not execution authority. The consent controller
            # promotes only after actual ready; ordinary mute later does not
            # invalidate this original owner authority.
            if not s.activation.preparing:
                scope=s.activation.owner_scope_current()
                if not scope or self._evidence(s) is None:
                    metric=getattr(s.activation,"startup_trace",None)
                    if metric is not None:metric.owner_failure("ownerMonitorEvidenceLost" if scope else "ownerMonitorScopeLost")
                    s.activation.owner_lost(physical_loss=bool(scope and self._physical_scope_matches_or_absent(s)))
                    await self._release(s)
                    return
            await asyncio.sleep(.15)
    async def _prepare(self,a,*,reconnect_app=None):
        metric=getattr(a,"startup_trace",None)
        def failed(reason):
            if metric is not None:metric.owner_failure(reason)
            return False
        if not a.starting_current() or self.selected()!=a.scope:return failed("ownerPreflightRejected")
        with self.lock:
            old=self.state
            if old is not None:
                if metric is not None:metric.owner_attempt(reused=True)
                ok=bool(not old.retiring and old.scope==a.scope and self.ready(a.scope))
                if ok and metric is not None:metric.owner_ready()
                return ok if ok else failed("ownerReuseRejected")
            generation=secrets.randbits(62) or 1
            if reconnect_app is not None:
                while generation in reconnect_app.ingress._owner_generations:generation=secrets.randbits(62) or 1
            s=self.state=_Owned(a,a.scope,generation,reconnecting=reconnect_app is not None,dialogue_detached=reconnect_app is not None)
            if metric is not None:metric.owner_attempt(reused=False)
        # A fresh explicit activation after positive old physical release
        # must never inherit the retired native application/controller.
        if reconnect_app is None:self._clear_offline_binding("new_activation")
        stage="selection"
        try:
            # Recovery is limited to one *proved* pre-native brain exit in
            # the direct-only P0. No fresh scope, no new gesture, no provider
            # or media transmission, no existing owner replacement.
            for attempt in range(2):
                stage="selection"
                clock=local_clock_ref()
                selected=DirectOwnerSelection(s.generation,clock,self.config.tokens,
                    **({"c_trial":self.config.c_trial} if self.config.c_trial is not None else {}),
                    **({"c3_max_actions":a.scope.c3_max_actions,"c3_max_seconds":a.scope.c3_max_seconds,"c3_action_profile":C3_ACTION_PROFILE} if a.scope.c_trial==C_TRIAL_GOAL_CONTINUOUS else {}))
                receiver=DirectFirstReceiver()
                review=dict(receiver=dict(provider=receiver.provider,provider_name=receiver.provider_name,
                    endpoint=receiver.endpoint,configuration=receiver.configuration,owner_generation=s.generation),
                    scope_revision=a.revision,screen=a.scope.screen,input=a.scope.input,target_signature=self.config.target_signature)
                if a.scope.c_trial==C_TRIAL_GOAL_CONTINUOUS:
                    review["action_profile"]=C3_ACTION_PROFILE
                elif a.scope.c_trial==C_TRIAL_VOICE_KEYBOARD_MULTIACTION:
                    review["c2_focus"]=True
                if not a.starting_current() or s.retiring:return failed("ownerActivationRetired")
                key=os.environ.get(KEY_SLOT)
                if not key:return failed("ownerKeyUnavailable")
                stage="launch"
                try:
                    try:
                        g=await OwnerGeneration.launch(python=self.config.python,python_sha256=self.config.python_sha256,
                            native=self.config.native,native_sha256=self.config.native_sha256,runtime_home=self.config.runtime_home,
                            desktop_env=os.environ,provider=NAME,decider="local",provider_env={KEY_SLOT:key},
                            port=self.config.port,mode="dry-run" if a.scope.screen=="none" else ("drive" if a.scope.input=="selected-display" else "guide"),
                            drive_selected=a.scope.input=="selected-display",display=self.config.display,
                            direct_selection=selected,direct_review=review,direct_activation_current=a.starting_current,
                            local_timing_sink=self.host.record_native_timing if getattr(self.host,"_measure_native_first",False) else None,
                            **({"c3_max_actions":a.scope.c3_max_actions,"c3_max_seconds":a.scope.c3_max_seconds} if a.scope.c_trial==C_TRIAL_GOAL_CONTINUOUS else {}))
                    except BrainStartupExited:
                        failed("ownerLaunchBrainExited")
                        with self.lock:
                            recover=(attempt==0 and self.config.audio_transport=="direct" and a.scope.input=="none"
                                     and self.state is s and not s.retiring and s.process is None
                                     and s.application is None and not s.input_possible)
                        if not recover or not a.starting_current() or self.selected()!=a.scope:return False
                        # OwnerGeneration attests that it actually reaped
                        # the original brain BEFORE any native client. Give
                        # the replacement its own fresh generation identity.
                        s.generation=(s.generation%(2**62-1))+1
                        if metric is not None:metric.owner_launch_retry()
                        continue
                finally:del key
                break
            stage="gate"
            s.process=g;s.launching=False
            if metric is not None:metric.generation_launched()
            pipe=g.owner
            async def await_ready():
                while a.starting_current() and not s.retiring:
                    event=await pipe.poll()
                    if event is False:return False
                    if event is None:continue
                    if event["type"]=="direct_consent_request":
                        # The pipe can deliver a positive typed Gate reply
                        # before drain completes. Conservatively latch any
                        # possible physical input before attempting that reply.
                        if a.scope.input!="none":s.input_possible=True
                        if not await pipe.direct_consent_reply(event["id"],event["evidence"],True,
                                current=lambda:a.starting_current() and self.selected()==a.scope and not s.retiring):return False
                    if event["type"]=="ready":return self._evidence(s) is not None
                    if event["type"] in ("error","stopped"):return False
                return False
            if not await asyncio.wait_for(await_ready(),60.) or not a.starting_current():return failed("ownerGateRejected")
            if metric is not None:metric.owner_ready()
            stage="attach"
            if reconnect_app is not None:
                # Only the new actual native Gate has become ready; the
                # same logical app and microphone have never shut down.
                s.application=reconnect_app
                if not a.controller.promote_physical_recovery(a):return failed("ownerAttachRejected")
                # A speech onset while detached still blocks stale physical
                # actions on the new Gate. Replay only the newest exact
                # *cue* (no audio/text/old native command), then switch the
                # physical lane atomically with cue observation and Host.
                sent=None
                while True:
                    if s.retiring or self.closed or not a.activation.local_current():return failed("ownerActivationRetired")
                    with self.lock:cue=self._last_capture_hint
                    if cue is not None and cue[0]!=a.activation.generation:cue=None
                    if cue is not None and cue!=sent:
                        await pipe.send("kouwen.capture.hint",dict(generation=cue[0],ordinal=cue[1],active=cue[2]))
                        sent=cue
                    with self.host.lock,self.lock:
                        current=self._last_capture_hint
                        if current is not None and current[0]!=a.activation.generation:current=None
                        if current!=cue:continue
                        if not reconnect_app.reattach_physical(a,pipe=pipe,owner_generation=s.generation,clock_ref=clock,
                                capability=lambda:self._capability(s),capability_current=lambda c:self._current_capability(s,c),
                                os_permission=self.os_permission,authorize_owner=lambda *args:self._authorize(s,*args),
                                claimed_c_current=lambda *args:self._claimed(s,*args),stop_c=lambda *args:self._stop_c(s,*args),
                                close_owner=lambda:self._release(s)):return failed("ownerAttachRejected")
                        s.dialogue_detached=False;s.reconnecting=False
                        break
                s.poller=asyncio.create_task(self._poll(s));s.monitor=asyncio.create_task(self._monitor(s))
                return True
            app=NativeFirstApplication(self.host,self.gateway,pipe=pipe,loop=self.loop,owner_generation=s.generation,
                clock_ref=clock,ttl_ns=60_000_000_000,capability=lambda:self._capability(s),
                capability_current=lambda c:self._current_capability(s,c),os_permission=self.os_permission,
                authorize_owner=lambda *args:self._authorize(s,*args),claimed_c_current=lambda *args:self._claimed(s,*args),
                retire_input=lambda selection,reason:None,stop_c=lambda *args:self._stop_c(s,*args),
                close_owner=lambda:self._release(s),
                dsh_describe=self.describe_d if self.config.dsh_enabled else None,
                dsh_dispatch=self.access.dispatch if self.config.dsh_enabled else None,
                dsh_owner_access=self.access if self.config.dsh_enabled else None,
                enable_intent_only=self.config.c_trial==C_TRIAL_GOAL_CONTINUOUS)
            s.application=app
            if not self.host.attach_prepared_native_first_application(self.owner,a,app):return failed("ownerAttachRejected")
            if self.config.c_trial==C_TRIAL_GOAL_CONTINUOUS:
                if not self.bind_offline_intent(app.admit_offline,lambda reason:app.shutdown(wait=False,retire_dsh=False),
                        app.offline_scope_available,app.detach_physical):return failed("ownerAttachRejected")
            s.poller=asyncio.create_task(self._poll(s));s.monitor=asyncio.create_task(self._monitor(s))
            return True
        except (OSError,ValueError,RuntimeError,asyncio.TimeoutError) as exc:
            if stage=="launch":
                if isinstance(exc,(OwnerLaunchStageError,NativeOwnerLaunchError)):
                    # Both types expose only a checked fixed stage, no
                    # exception text, paths, key, screen or task identity.
                    reason="ownerLaunch"+exc.stage[0].upper()+exc.stage[1:]
                elif isinstance(exc,asyncio.TimeoutError):reason="ownerLaunchTimedOut"
                elif isinstance(exc,ValueError):reason="ownerLaunchConfigRejected"
                elif isinstance(exc,OSError):reason="ownerLaunchOSFailed"
                else:reason="ownerLaunchOtherFailed"
            else:reason={"selection":"ownerSelectionFailed","gate":"ownerGateRejected",
                         "attach":"ownerAttachRejected"}.get(stage,"ownerPrepareFailed")
            return failed(reason)
        finally:
            s.launching=False
            if s.poller is None:
                # An application can exist before attach/ready succeeds.
                # Retire its exact local ingress and observer too, not just
                # the hardware process. No newly admitted D exists here.
                if reconnect_app is not None:
                    a.controller.retire_failed_physical_recovery(a)
                elif s.application is not None:s.application.shutdown(wait=False,retire_dsh=s.retire_dsh)
                await self._release(s)
    def prepare(self,a):
        try:
            return asyncio.run_coroutine_threadsafe(self._prepare(a),self.loop).result(timeout=80.) is True
        except (RuntimeError,concurrent.futures.TimeoutError) as exc:
            metric=getattr(a,"startup_trace",None)
            if metric is not None:
                metric.owner_failure("ownerPrepareTimedOut" if isinstance(exc,concurrent.futures.TimeoutError)
                                     else "ownerPrepareFailed")
            return False
    async def _release(self,s):
        if s.released:return True
        if s.reaped:return False # physical input release unknown; no fake success
        s.retiring=True
        if s.launching:return False # the live launch coroutine retains ownership
        if s.closing is not None and s.closing is not asyncio.current_task():
            await asyncio.shield(s.closing)
            return s.released
        s.closing=asyncio.current_task()
        metric=getattr(s.activation,"startup_trace",None)
        def observed(name):
            if metric is not None:metric.owner_failure(name)
        try:
            if s.application is not None and not s.dialogue_detached:
                s.application.shutdown(wait=False,retire_dsh=s.retire_dsh)
            confirmed=True
            if s.process is not None:
                code=await s.process.close()
                if code is None:code=await s.process.wait_exit()
                native=s.process.client.process.returncode
                if type(code) is not int or native!=code or s.process.brain.returncode is None:
                    observed("ownerReleaseNotReaped")
                    return False # actual process release not yet established
                if (getattr(s.scope,"c_trial",None)==C_TRIAL_GOAL_CONTINUOUS and s.input_possible and code!=0
                        and not s.process.owner.stopped_observed):
                    # Reaping precedes this bounded terminal-only drain.
                    # No fabricated release, no command, no new owner.
                    await s.process.owner.consume_closed_c3_stop_receipt()
                # The exact direct native artifact uses checked Stop before
                # emitting Stopped / exiting normally. An abnormal exit
                # after the input Gate can leave physical key/button state
                # unverified even though OS process resources are gone.
                confirmed=(not s.input_possible or code==0 or s.process.owner.stopped_observed is True)
            for task in (s.poller,s.monitor):
                if task is not None and task is not asyncio.current_task() and not task.done():task.cancel()
            rest=[task for task in (s.poller,s.monitor) if task is not None and task is not asyncio.current_task()]
            if rest:await asyncio.gather(*rest,return_exceptions=True)
            s.reaped=True
            if not confirmed:
                observed("ownerReleaseUnknown")
                s.release_unknown=True
                s.activation.controller.note_owner_release_unknown(s.activation)
                return False
            if s.process is not None:
                observed("ownerReleaseClean" if code==0 else "ownerReleaseStopped")
            s.released=True
            with self.lock:
                if self.state is s:self.state=None
                recover=(not self.closed and s.dialogue_detached and not s.reconnecting and not s.reconnect_requested
                         and s.application is not None and self.state is None)
                if recover:s.reconnect_requested=True
            if recover:asyncio.create_task(self._recover_physical(s))
            return True
        except Exception:
            # Keep the exact process handle. A later explicit revoke/close
            # can retry the same cleanup, never allocate a replacement.
            return False
        finally:s.closing=None
    async def _recover_physical(self,old):
        # Actual clean reaping and checked physical release from _release
        # is the only source of automatic fresh owner preparation.
        if self.closed or not old.released or not old.reaped or old.release_unknown:return False
        with self.lock:
            if self.state is not None or self._offline_intent is None:return False
        app=old.application;c=old.activation.controller
        w=c.begin_physical_recovery(self.owner,old.activation)
        if w is None:return False
        with self.host.lock:
            if self.host._native_first_application is not app or self.host._closing:
                c.retire_failed_physical_recovery(w);return False
            self.host._native_first_start_activation=w
        result=False
        try:
            result=await self._prepare(w,reconnect_app=app)
            return result
        except (RuntimeError,ValueError,OSError):return False
        finally:
            if not result:c.retire_failed_physical_recovery(w)

    def _retire(self,a,reason="preparation_cancelled"):
        with self.lock:s=self.state
        if s is None:
            if reason!="native_owner_lost_keep_dialogue":self._clear_offline_binding(reason)
            return True
        if s.activation is not a:return False
        s.retiring=True
        retire_dsh=reason in ("revoked","shutdown")
        if reason=="scope_changed":
            # Missing ASR/native readiness is not evidence that an already
            # accepted independent professional D task was revoked. A real
            # changed durable/selected scope is different.
            selected=self.selected()
            retire_dsh=not a.controller.store.current(a.scope,a.revision) or (selected is not None and selected!=a.scope)
        with self.lock:
            if self.state is not s:return True
            s.retire_dsh=s.retire_dsh or retire_dsh
        keep=reason=="native_owner_lost_keep_dialogue"
        if keep and not s.dialogue_detached:
            with self.lock:detach=self._offline_detach
            try:s.dialogue_detached=detach is not None and detach() is True
            except Exception:s.dialogue_detached=False
        if not keep or not s.dialogue_detached:
            self._clear_offline_binding(reason)
            if s.application is not None:s.application.shutdown(wait=False,retire_dsh=s.retire_dsh)
            s.dialogue_detached=False
        # Do not rely exclusively on an earlier app.shutdown future: a
        # transient local process close failure must be explicitly retryable.
        job=self._release(s)
        try:asyncio.run_coroutine_threadsafe(job,self.loop)
        except RuntimeError:job.close();return False
        return not keep or s.dialogue_detached
    def released(self,a):
        with self.lock:s=self.state
        return s is None or s.activation is not a or s.released
    def admit(self,r):
        # Callback is already behind the original Host ListeningFinal.claim.
        # Select exactly ONE transport while this final is still current,
        # never try the other carrier if admission/backpressure/error occurs.
        if self.config.c_trial==C_TRIAL_GOAL_CONTINUOUS:
            from .ordinary_audio_consent import ListeningFinal
            from desktop.voice.continuous import ContinuousSpeechSource
            if type(r) is not ListeningFinal or type(r.source) is not ContinuousSpeechSource:return False
            source=r.source
            try:
                with source._cond:
                    if (source._stream_receipt is not r or source._stream_claimed is not True
                            or source._listening_owner is not self.owner or r.token is not source._token):return False
                    a=source._listening.approval.activation
                if a is None or not a.dialogue_current():return False
                order=(r.generation,r.epoch,r.ordinal)
                with self.lock:
                    last=self._voice_highwater
                    if (last is not None and (order<=last[0] or
                            order[:2]==last[0][:2] and (source is not last[1] or r.token is not last[2]))):return False
                    self._voice_highwater=(order,source,r.token)
                    s=self.state;offline=self._offline_intent
                if s is not None and not s.retiring and not s.reconnecting and s.application is not None:
                    return s.application.ingress.admit(r) is True
                if offline is None or not self.dialogue_scope_current(a.scope):return False
                return offline(r) is True
            except Exception:return False
        with self.lock:s=self.state
        return bool(s is not None and not s.retiring and s.application is not None and s.application.ingress.admit(r))
    def capture_hint(self,generation,ordinal,active=True):
        if self.config.c_trial==C_TRIAL_GOAL_CONTINUOUS:
            # Store only the original VAD's latest ordered safety cue while
            # no physical pipe exists. It can inhibit, never authorize input.
            if (type(generation) is not int or generation<=0 or type(ordinal) is not int or ordinal<=0
                    or type(active) is not bool):return
            with self.lock:
                old=self._last_capture_hint;cue=(generation,ordinal,active)
                if old is not None and (cue[:2]<old[:2] or cue[:2]==old[:2] and active):return
                self._last_capture_hint=cue;s=self.state
        else:
            with self.lock:s=self.state
        if s is not None and s.application is not None and not s.retiring and not s.reconnecting:
            s.application.capture_hint(generation,ordinal,active)
    def close(self):
        self.closed=True;self._metadata.cancel()
        self._clear_offline_binding("shutdown")
        with self.lock:s=self.state
        if s is not None:
            self._retire(s.activation,"shutdown")
            end=time.monotonic()+3.
            if threading.current_thread() is not self._thread:
                while not self.released(s.activation) and not s.reaped and time.monotonic()<end:time.sleep(.03)
        with self.lock:
            if not self._loop_stop_requested:
                self._loop_stop_requested=True
                async def stop_after_release():
                    while self.state is not None and not self.state.reaped:await asyncio.sleep(.1)
                    self.loop.call_soon(self.loop.stop)
                job=stop_after_release()
                try:asyncio.run_coroutine_threadsafe(job,self.loop)
                except RuntimeError:job.close()
        if (self.state is None or self.state.reaped) and threading.current_thread() is not self._thread:self._thread.join(3.)
    def binding(self):
        from desktop.qa.native_official_companion_text import NativeFirstInputBinding,PreparedNativeFirstBinding
        return PreparedNativeFirstBinding(self.owner,NativeFirstInputBinding(self.selected,self.ready,self.os_permission,
            self.admit,self.capture_hint,preflight=self.preflight,prepare=self.prepare,
            retire_preparation=self._retire,preparation_released=self.released,
            revoke_owner=lambda a,reason:self._retire(a,reason if self.config.c_trial==C_TRIAL_GOAL_CONTINUOUS else "preparation_cancelled"),
            owner_released=self.released,
            # ready() already verifies exact live OS evidence, original app
            # and the same selected signed ASR receiver on EVERY call;
            # preflight() independently checks exactly the same selection.
            # Only periodic authoritative reads use these combined checks.
            current_ready_scope=self.ready,current_preflight_scope=self.preflight,
            dialogue_scope_current=self.dialogue_scope_current if self.config.c_trial==C_TRIAL_GOAL_CONTINUOUS else None,
            audio_enabled=self.config.audio_enabled,
            audio_transport=self.config.audio_transport,c_trial=self.config.c_trial),self.close)

def installed_factory(config):
    if type(config) is not InstalledDirectSelection:raise ValueError("installed configuration required")
    def create(host,gateway):return DirectNativeLauncher(host,gateway,config).binding()
    return create
