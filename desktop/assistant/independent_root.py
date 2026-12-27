"""One original Host-owned conversation ingress; models only propose.

No new archive, provider, credentials, renderer authority or DSH session for
plain replies. The trusted launcher supplies the selected model and permission
callbacks; this module does not discover a service or enable network/device use.
"""
from contextlib import closing
from dataclasses import dataclass,field,replace
import sqlite3
import secrets
import json
import threading

from . import delegation,dsh_project,task_history
from .root_intent import RootIntent,RootProposal,ROOT_HISTORY_BYTES,ROOT_PROPOSAL_FAILURES
from .session import Assistant,_append_recent_turn


def _selected_root_history(db,*,byte_limit=ROOT_HISTORY_BYTES):
    """Whole latest dialogue turns only within the physical IPC envelope.

    All original rows remain in the same private SQLite archive; no fixed
    count, character clipping, deletion, automatic notes export or implicit
    provider context expansion. A later actual provider context fit may omit
    older complete pairs; the caller explicitly marks a partial history.
    """
    if type(byte_limit) is not int or byte_limit<=0:raise ValueError("invalid local transport")
    cur=iter(db.execute("SELECT role,body FROM recent ORDER BY id DESC"))
    reversed_pairs=[];size=2
    for answer in cur:
        user=next(cur,None)
        if (user is None or answer[0]!="assistant" or user[0]!="user" or
                type(user[1]) is not str or type(answer[1]) is not str):
            raise ValueError("unpaired original private dialogue")
        pair=(user,answer)
        n=sum(len(json.dumps({"role":r,"text":b},ensure_ascii=False,separators=(",",":")).encode())+1 for r,b in pair)
        if size+n>byte_limit:return tuple(row for p in reversed(reversed_pairs) for row in p),True
        size+=n;reversed_pairs.append(pair)
    return tuple(row for p in reversed(reversed_pairs) for row in p),False


@dataclass(frozen=True,slots=True,repr=False)
class _RootTurn:
    intent:RootIntent
    turn:object
    profile:Assistant
    epoch:int
    stamp:object
    previous:object
    voice:object
    explicit_new:bool
    visual_recovery:object|None=None
    detached_backend:object=None
    visual_replacement_of:object=None
    original_direct:tuple|None=None
    stale_visual:object|None=None


@dataclass(frozen=True,slots=True,repr=False)
class RootDispatch:
    """Private, one-use original Host proposal admission, never renderer data."""
    owner:object
    job:_RootTurn
    proposal:RootProposal
    fresh:bool
    backend_only:bool=False
    physical_fence:tuple|None=None

    def epoch_current(self):
        return self.owner._epoch_current(self.job)


@dataclass(eq=False,slots=True,repr=False)
class _RootWork:
    job:_RootTurn
    task:object
    proposal:RootProposal
    kind:str
    ticket:object
    stop:threading.Event=field(default_factory=threading.Event)
    voice_final_text:str|None=field(default=None,repr=False)
    status:str="running"
    stage:str="starting"
    detail:str=""
    released:bool=False
    revoked:bool=False
    retire_known:bool=False
    detached_read:bool=False
    physical_fence:tuple|None=None
    terminal_dialogue_epoch:int|None=None
    original_stop_requested:bool=False
    original_say_preview:str=""
    original_say_received:bool=False
    original_say_ids:set=field(default_factory=set,repr=False)


class IndependentRootOwner:
    def __init__(self,host,model,*,authorized,authorize_dsh,share_recent=False,share_task=False,web=None,visual=None,portal_authorized=None):
        if (not all(callable(x) for x in (getattr(model,"available",None),getattr(model,"run",None),
                authorized,authorize_dsh)) or type(share_recent) is not bool or type(share_task) is not bool
                or not isinstance(host.assistant,Assistant)):
            raise ValueError("Exact local owner and selected model required")
        self.host,self.model=host,model
        self.profile,self.path,self.project=host.assistant,host.assistant.path,host.dsh_project
        self.authorized,self.authorize_dsh=authorized,authorize_dsh
        if portal_authorized is not None and not callable(portal_authorized):raise ValueError("trusted Portal owner required")
        self.portal_authorized=authorized if portal_authorized is None else portal_authorized
        self.share_recent,self.share_task=share_recent,share_task
        if web is not None and (not callable(getattr(web,"web_available",None)) or not callable(getattr(web,"web_lookup",None))):
            raise ValueError("no trusted web capability")
        if visual is not None and (not callable(getattr(visual,"available",None)) or not callable(getattr(visual,"run",None))):
            raise ValueError("no trusted visual capability")
        self.web,self.visual=web,visual
        self.work=None;self.readonly_work=None
        self._historical_unknown=task_history.unresolved_previous(self.profile,self.project)
        self._root_diagnostic="ready"
        self.active=self._dispatch=None
        self._last_reply=None
        self._clarification_tts=None;self._clarification_reading=None
        self._original_say_queue=[]
        self._tts_diagnostic={"stage":"idle","status":"none","release":"not_started"}
        self._last_root_input_id=None
        self._spoken_work_facts=set()
        self._last_spoken_failure=None
        self._dispatch_used=False
        self._last_voice=None
        self._closed=False
        self.schedule=None
        from .root_memory import RootMemory
        self.memory=RootMemory(self)
        from .root_parallel import RootParallel
        self.parallel=RootParallel(self)

    def _owner_current(self):
        h=self.host
        try:
            return (not self._closed and not h._closing and h.assistant is self.profile
                and h.dsh_project==self.project and self.profile._profile_file_current(self.path)
                and self.authorized() is True)
        except Exception:return False

    def _portal_owner_current(self):
        h=self.host
        try:return (not self._closed and not h._closing and h._independent_root is self
                    and h.assistant is self.profile and self.portal_authorized() is True)
        except Exception:return False

    def _portal_turn_current_locked(self,job):
        h=self.host
        return (self.active is job and h._local_reply is job.turn and not job.turn.revoked
                and self._portal_owner_current() and (job.voice is None or job.voice.current()))

    def available(self):
        try:return self._owner_current() and self.model.available() is True
        except Exception:return False

    def _active_ordinary(self):
        from .official_ordinary_link import OfficialOrdinaryLink
        h=self.host;turn=h._local_reply;task=h._dsh_task
        try:return (turn is not None and turn.dsh and not turn.revoked and h._task_matches(task)
            and not h._dsh_paused and h._dsh_unknown_stop is None and type(h.dsh) is OfficialOrdinaryLink
            and callable(getattr(h,"_ordinary_amend",None)) and h.dsh.amendable(task,turn.id))
        except Exception:return False

    def can_accept(self):
        return self.active is None and (self.host._local_reply is None or self._active_ordinary()) and self.available()

    def bind_schedule(self,ordinary,present,**options):
        from .root_schedule import RootSchedule
        if self.schedule is not None or self.active is not None or not self._owner_current():return False
        candidate=RootSchedule(self,ordinary,present,**options)
        if not candidate.start():return False
        self.schedule=candidate
        return True

    def bind_clarification_read_aloud(self,link,controller):
        # Only the original native launcher can bind the actual same official
        # root model and original microphone controller. This setting does
        # not open a device, ask a model or read a reply.
        from .official_clarification_tts import OfficialClarificationTtsLink
        from .root_speech_output import RootSpeechOutputLink
        from .official_ordinary_voice import OrdinaryVoiceController
        if (self._clarification_tts is not None or not self._owner_current()
                or type(link) not in (OfficialClarificationTtsLink,RootSpeechOutputLink) or link.model is not self.model
                or type(controller) is not OrdinaryVoiceController or controller is not self.host._ordinary_voice):
            return False
        self._clarification_tts=(link,controller)
        return True

    def _stop_clarification_locked(self,id=None):
        previous=len(self._original_say_queue)
        self._original_say_queue=[row for row in self._original_say_queue if id is not None and row[0].job.turn.id!=id]
        reading=self._clarification_reading
        if reading is None or id is not None and reading["replyId"]!=id:return len(self._original_say_queue)!=previous
        reading["stop"].set()
        return True

    def stop_clarification_locked(self,id):
        # Closing a current question bubble can revoke only this reading,
        # not the microphone, physical desktop lease or any DSH task.
        return (self._owner_current() and type(id) is str and
                self._stop_clarification_locked(id))

    def _present_next_original_say_locked(self):
        # Present the original completed say lines, in order, to the
        # existing user-selected system speech output. No new model request.
        if self._clarification_reading is not None:return
        while self._original_say_queue:
            w,text=self._original_say_queue.pop(0)
            def fact():
                return (self.work is w and not w.revoked and not w.stop.is_set()
                        and not w.original_stop_requested and self._last_root_input_id==w.job.turn.id
                        and (self._portal_owner_current() if delegation.is_original_portal_task(w.task) else self._owner_current()))
            if not fact() or self._clarification_tts is None:continue
            link,_=self._clarification_tts
            try:
                # Cloud synthesis requires its own authenticated original say
                # proof. Never borrow a Root candidate or switch cloud on.
                prefs=link.preferences()
                if prefs is None or prefs.mode!="system":continue
            except Exception:continue
            self._read_aloud_locked(w.job,text,secrets.token_hex(12),fact,original_portal=delegation.is_original_portal_task(w.task))
            if self._clarification_reading is not None:return

    def original_freefall_event(self,app,task,event,current):
        # Actual, validated current original client presentation only.
        if type(event) is not dict or type(event.get("data")) is not dict:return False
        kind,p=event.get("type"),event["data"]
        if kind not in ("say.partial","say"):return False
        text=p.get("text")
        if type(text) is not str:return False
        with self.host.lock:
            w=self.work
            if (app is not self.profile or w is None or w.task is not task or not self._original_freefall()
                    or w.kind!="visual" or w.original_stop_requested or not self._work_current_locked(w)
                    or not callable(current) or current() is not True):return False
            ident=event.get("id")
            if type(ident) is not str or ident in w.original_say_ids:return False
            w.original_say_ids.add(ident)
            if kind=="say.partial" and p.get("withdrawn") is True:
                w.original_say_preview=""
                if w.stage in ("waiting_model","waiting_after_observation"):self._progress(w,w.stage)
                return True
            w.original_say_preview=text
            if text:
                w.detail=text;self.host.detail=text
            if kind=="say" and text.strip():
                w.original_say_received=True
                self._original_say_queue.append((w,text))
                self._present_next_original_say_locked()
            return True

    def _read_clarification_locked(self,job,proposal):
        last=self._last_reply
        if (type(proposal) is not RootProposal or proposal.origin is not job.intent
                or proposal.kind not in ("clarify","reply") or type(proposal.message) is not str or not proposal.message.strip()
                or last is None or last[:3]!=(job.turn.id,proposal.kind,proposal.message)
                or not self._owner_current()):return
        speech=proposal.spoken if proposal.spoken is not None else proposal.message
        detailed=(proposal.spoken_detailed is True and proposal.kind=="reply" and proposal.spoken is not None and job.voice is not None and job.intent.voice_reply)
        # No automatic full/long clarification, reply, or diagnostic audio.
        # The complete written message is already committed, never sliced.
        if (proposal.kind=="reply" and (job.voice is None or not job.intent.voice_reply)
                or type(speech) is not str or not speech.strip() or not detailed and len(speech)>120):
            self._tts_diagnostic={"stage":"not_requested","status":"text_only","release":"not_started"};return
        def fact():
            if self._last_reply is not last:return False
            # Exact accepted direct reply committed original recent + epoch.
            try:
                with delegation._db(self.profile) as (db,_,__):
                    return db.execute("SELECT epoch FROM chat_epoch WHERE k=1").fetchone()==(job.epoch+1,)
            except (ValueError,OSError,sqlite3.Error):return False
        self._read_aloud_locked(job,speech,job.intent.request_id,fact)

    def _read_work_receipt_locked(self,job,task,code,current_fact):
        from .official_clarification_tts import WORK_SPEECH_TEXT
        if (type(job) is not _RootTurn or job.voice is None or not job.intent.voice_reply
                or type(task) is not delegation.Delegation or code not in WORK_SPEECH_TEXT or not callable(current_fact)
                or self._last_root_input_id!=job.turn.id or not self._owner_current()):return
        if job.intent.voice_partial and (self.work is None or self.work.job is not job or self.work.voice_final_text is None):return
        try:
            if current_fact() is not True:return
        except Exception:return
        speech_key=(job.intent.request_id,task.task_id,task.revision,code)
        if speech_key in self._spoken_work_facts:return
        if code in ("visual_no_input","visual_unknown","dsh_unconfirmed","web_empty") and self._last_spoken_failure==code:
            # A repeated identical failure should not trigger another paid
            # speech synthesis. Its actual written result remains visible.
            self._tts_diagnostic={"stage":"not_requested","status":"duplicate_failure","release":"not_started"};return
        self._spoken_work_facts.add(speech_key)
        receipt=dict(rootRequestId=job.intent.request_id,taskId=task.task_id,revision=task.revision,status=code)
        self._read_aloud_locked(job,WORK_SPEECH_TEXT[code],secrets.token_hex(12),current_fact,receipt=receipt)

    def _read_aloud_locked(self,job,message,request_id,fact,*,receipt=None,original_portal=False):
        bound=self._clarification_tts
        if bound is None:
            self._tts_diagnostic={"stage":"not_configured","status":"not_admitted","release":"not_started"};return
        try:
            if bound[0].available() is not True:
                self._tts_diagnostic={"stage":"provider_unavailable","status":"not_admitted","release":"not_started"};return
        except Exception:return
        old=self._clarification_reading
        if old is not None:
            old["stop"].set()
            # Never overlap or automatically retry an output with unknown
            # release. The new accepted full text/status remains visible.
            if old["thread"].is_alive():return
        self._tts_diagnostic={"stage":"preparing","status":"pending","release":"not_started"}
        reading={"replyId":job.turn.id,"requestId":request_id,"message":message,
                 "stop":threading.Event(),"stage":"preparing"}
        link,controller=bound;h=self.host
        def current():
            with h.lock:
                if (self._clarification_reading is not reading or reading["stop"].is_set()
                        or not (self._portal_owner_current() if original_portal else self._owner_current()) or self._last_root_input_id!=job.turn.id or self._clarification_tts is not bound
                        or not original_portal and not dsh_project.matches(self.path,self.project,job.stamp)):return False
                try:return fact() is True
                except Exception:return False
        def progress(stage):
            if stage not in ("pcm_submitted","system_started"):return
            with h.lock:
                if self._clarification_reading is reading and not reading["stop"].is_set():
                    reading["stage"]=stage
                    code=receipt.get("status") if receipt is not None else None
                    self._last_spoken_failure=code if code in ("visual_no_input","visual_unknown","dsh_unconfirmed","web_empty") else None
        def diagnostic(stage):
            with h.lock:
                if self._clarification_reading is not reading:return
                if stage in ("not_admitted","withdrawn","unknown","stream_ended"):self._tts_diagnostic["status"]=stage
                elif stage=="output_release_unknown":self._tts_diagnostic["release"]="unknown"
                elif stage in ("local_admitted","peer_verified","preparing","sink_starting","sink_started","pcm_submitted","system_started","speaker_drained"):
                    self._tts_diagnostic["stage"]=stage
                    if stage in ("sink_started","system_started"):self._tts_diagnostic["release"]="pending"
                    if stage=="speaker_drained":self._tts_diagnostic["release"]="known"
        def worker():
            try:
                options={"progress":progress,"diagnostic":diagnostic}
                if receipt is not None:options["receipt"]=receipt
                result=link.run(reading["requestId"],reading["message"],current,reading["stop"],controller,**options)
                if type(result) is dict and result.get("status") in ("not_admitted","withdrawn","unknown","stream_ended"):diagnostic(result["status"])
            except Exception:diagnostic("unknown")
            finally:
                with h.lock:
                    if self._clarification_reading is reading:
                        metrics=getattr(link,"last_pcm_metrics",None)
                        fields={"pcmBytes","expectedMs","writeMs","underflows"}
                        if (self._tts_diagnostic.get("stage") in ("sink_started","pcm_submitted","speaker_drained")
                                and type(metrics) is dict and set(metrics)==fields
                                and all(type(v) is int and v>=0 for v in metrics.values())):
                            self._tts_diagnostic["pcm"]=dict(metrics)
                        self._clarification_reading=None
                        self._present_next_original_say_locked()
        reading["thread"]=threading.Thread(target=worker,name="kw-original-accepted-read-aloud",daemon=True)
        self._clarification_reading=reading
        try:reading["thread"].start()
        except Exception:
            self._clarification_reading=None
            self._tts_diagnostic={"stage":"local_start_failed","status":"unknown","release":"not_started"}

    def clarification_view(self):
        reading=self._clarification_reading
        if reading is None or not self._owner_current():return None
        # Actual local stream state, not proof a person heard the speech.
        return {"id":reading["replyId"],"stage":"stopping" if reading["stop"].is_set() else reading["stage"]}

    def join_clarification(self,timeout=4):
        with self.host.lock:reading=self._clarification_reading
        if reading is None:return True
        reading["thread"].join(timeout)
        return not reading["thread"].is_alive()

    def close(self):
        self._stop_clarification_locked()
        if self._clarification_tts is not None:self._clarification_tts[0].close()
        self.parallel.close()
        self._closed=True
        if self.work is not None and not self.work.revoked and self.work.status!="unknown":
            self._stop_work_locked(self.work)
        if self.readonly_work is not None and self.readonly_work.status=="running":self._stop_work_locked(self.readonly_work)
        if self.schedule is not None:self.schedule.close()

    def _physical_fence(self):
        return task_history.visual_fence(self.profile,self.project)

    def _visual_recovery_current(self,candidate):
        # The production wrapper verifies the exact retained/released native
        # binding; the older selected-window candidate can only check a fresh
        # seat and can never admit a retained binding.
        from desktop.dsh_visual.official_desktop_vision import OfficialNativeDesktopCapability
        release=getattr(self.visual,"recovery_available",None)
        if not callable(release):return False
        if type(self.visual) is OfficialNativeDesktopCapability:
            return release(candidate) is True
        if candidate.lease is not None or candidate.legacy_review is not None:return False
        return release() is True

    def _visual_selection(self,fence):
        # A configured computer capability and an old unknown result are
        # different facts. Only an exact released old receipt plus a fresh
        # local native seat can be a recovery proposal candidate.
        if self.visual is None:return False,None,None
        try:
            if self._original_native():
                # The original actual physical grant/worker release guard is
                # the authority. A historical business slot is not a task
                # queue or admission gate for a fresh original Session input.
                ready=self.visual.available() is True
                return ready,None if ready else "blocked",None
            if fence is None:return self.visual.available() is True,None,None
            if type(fence) is tuple:
                candidate=task_history.visual_recovery_candidate(self.profile,self.project)
                if candidate is not None and (candidate.task.task_id,candidate.task.revision,
                        candidate.task.project,candidate.task.project_stamp)==fence and self._visual_recovery_current(candidate):
                    return True,("recoverable_no_submit" if candidate.no_submit else "recoverable"),candidate
        except Exception:pass
        return False,"blocked",None

    def _available_capability(self,kind):
        try:return ((self.web is not None and self.web.web_available() is True) if kind=="web" else
                    self._visual_selection(None if self._original_native() else self._physical_fence())[0])
        except Exception:return False

    def desktop_permission_state(self):
        empty=dict(permission_active=False,operation_active=False,stop_pending=False)
        if self.visual is None:return empty
        try:
            state=self.visual.permission_state()
            if type(state) is not dict or set(state)!=set(empty) or any(type(v) is not bool for v in state.values()):return empty
            out=dict(state)
            # A positively cached original native product consent is
            # independently revocable even if real OS sharing is closed.
            # It is not permission_active and never opens a device.
            product=getattr(self.visual,"product_consent_active",None)
            if callable(product):
                cached=product()
                if type(cached) is bool:out["product_consent_active"]=cached
            return out
        except Exception:return empty

    def stop_desktop_permission_locked(self):
        if not (self._portal_owner_current() if self._original_portal_only() else self._owner_current()) or self.visual is None:return False
        state=self.desktop_permission_state()
        if not any(state.values()):return False
        if self.work is not None and self.work.kind=="visual" and not self.work.revoked and self.work.status=="running":
            self._stop_work_locked(self.work)
        # User explicitly withdraws desktop permission. Ordinary original
        # queue Stop and normal process shutdown do not erase the OS choice.
        revoke=getattr(self.visual,'revoke_desktop_permission',None)
        if callable(revoke):revoke()
        else:self.visual.close()
        return True

    def _observation_only_supported(self):
        # Only the actual official full-desktop capability that implements
        # the restricted observe-only wire; never trust arbitrary fixture or
        # legacy visual adapter to bypass an unresolved effect fence.
        from desktop.dsh_visual.official_desktop_vision import OfficialNativeDesktopCapability
        from desktop.dsh_visual.original_rust_portal import OriginalRustPortalCapability
        try:return (type(self.visual) in (OfficialNativeDesktopCapability,OriginalRustPortalCapability) and
                    self.visual.supports_observation_only() is True)
        except Exception:return False

    def _existing_focus_only_supported(self):
        from desktop.dsh_visual.official_desktop_vision import OfficialNativeDesktopCapability
        try:return (type(self.visual) is OfficialNativeDesktopCapability and
                    self.visual.supports_existing_focus_only() is True)
        except Exception:return False

    def authorize_native_app_launch(self,app,task,intent,proposal):
        # The explicitly selected Root proposal is only a candidate. Only
        # the original current Task and locally authorized owner can expose
        # the restricted registered catalogue. No launch from generic visual.
        with self.host.lock:
            w=self.work
            return (app is self.profile and w is not None and w.task is task and w.kind=="visual"
                and w.job.intent is intent and w.proposal is proposal and type(intent) is RootIntent
                and type(proposal) is RootProposal and proposal.origin is intent and proposal.kind=="visual"
                and (intent.app_launch_available is True and proposal.app_launch is True or
                    self._original_freefall() and intent.visual and self.visual.app_launch_available() is True)
                and proposal.observe_only is False
                and (proposal.existing_focus_only is False or self._existing_focus_only_supported())
                and (intent.text==task.goal if getattr(task,"native_only",False) else proposal.goal==task.goal)
                and (self._portal_work_lifetime_locked(w) if self._original_portal_only() else self._work_current_locked(w)))

    def _original_freefall(self):
        try:return self.visual is not None and self.visual.uses_original_freefall() is True
        except Exception:return False

    def _original_native(self):
        # Production original Linux capability only. Legacy selected-window
        # and fictional adapters keep their original separate contracts.
        from desktop.dsh_visual.official_desktop_vision import OfficialNativeDesktopCapability
        from desktop.dsh_visual.original_rust_portal import OriginalRustPortalCapability
        try:return type(self.visual) in (OfficialNativeDesktopCapability,OriginalRustPortalCapability) and self._original_freefall()
        except Exception:return False

    def _original_portal_only(self):
        try:return self._original_native() and self.visual.uses_original_portal_only() is True
        except Exception:return False

    def _portal_work_lifetime_locked(self,w):
        # Actual original local/native owner: no business archive read to
        # decide original Stop or duplicate the original action review.
        return (w is not None and delegation.is_original_portal_owner(self.profile,w.task)
            and self.work is w and self.active is w.job and self.host._local_reply is w.job.turn
            and not w.job.turn.revoked and not w.revoked and not w.stop.is_set()
            and delegation.native_lifetime_current(self.profile,w.task))

    def stop_original_freefall_task_locked(self,reply_id):
        w=self.work
        if (not self._original_freefall() or w is None or w.kind!="visual" or w.status!="running"
                or self.host._local_reply is not w.job.turn or reply_id!=w.job.turn.id
                or not (self._portal_work_lifetime_locked(w) if self._original_portal_only() else self._work_current_locked(w))):return False
        if w.original_stop_requested:return True
        try:
            if self.visual.interrupt_task(self.profile,w.task) is not True:return False
            w.original_stop_requested=True
            self._stop_clarification_locked(w.job.turn.id)
            return True
        except Exception:return False

    def review_native_action(self,app,task,command,policy,current):
        # The actual locally accepted original Task under one native
        # desktop permission, not a grant supplied by renderer/model.
        # Native policy separately fences protected pixels and focus.
        # Risky or uncertain operations must ask the user before input.
        from desktop.dsh_visual.desktop_policy import DesktopPolicySample,canonical_pointer_command
        import re
        if self._original_portal_only():
            from desktop.dsh_visual.original_portal_policy import PortalObservation
            # Actual original native adapter has already validated the source
            # and action grammar. Do not impose the optional GNOME focus/mask,
            # app catalogue, or a second model/user approval in this route.
            native_action=(type(command) is str and (canonical_pointer_command(command) is not None
                or command.partition(" ")[0] in ("press","type")))
            with self.host.lock:
                w=self.work
                app_open=(type(command) is str and re.fullmatch(r'open "[A-Za-z0-9][A-Za-z0-9._-]*\.desktop"',command) is not None
                    and w is not None and self.authorize_native_app_launch(app,task,w.job.intent,w.proposal))
                return (app is self.profile and type(policy) is PortalObservation and policy.current() is True and (native_action or app_open)
                    and self._portal_work_lifetime_locked(w) and w.task is task and w.kind=="visual"
                    and w.proposal.origin is w.job.intent and w.proposal.kind=="visual"
                    and not w.proposal.observe_only and not w.proposal.existing_focus_only
                    and self.desktop_permission_state()["operation_active"] is True and current() is True)
        # This trusted callback is invoked only AFTER the actual native
        # policy.admit checked the current source, epoch, exact target and
        # mask/path pixels. A coordinate-only pointer can act on an unmasked
        # target while the keyboard is still in our masked input window.
        # Never expand this exception to a key, clipboard or typed input.
        parts=command.split() if type(command) is str else []
        number_count=({"move":2,"click":2,"rightclick":2,"right_click":2,"double":2,"scroll":4,"drag":4}
                      .get(parts[0],0) if parts else 0)
        pointer_only=(number_count>0 and len(parts)==number_count+1 and
                      all(re.fullmatch(r"-?[0-9]+",p) for p in parts[1:]))
        if self._original_freefall():
            from desktop.dsh_visual.desktop_policy import canonical_pointer_command
            pointer_only=canonical_pointer_command(command) is not None
        with self.host.lock:
            w=self.work
            if w is not None and w.proposal.observe_only:return False
            app_open=(type(command) is str and re.fullmatch(r'open "[A-Za-z0-9][A-Za-z0-9._-]*\.desktop"',command) is not None
                and w is not None and self.authorize_native_app_launch(app,task,w.job.intent,w.proposal))
            if w is not None and w.proposal.existing_focus_only and not app_open:return False
            if type(command) is str and command.split()[:1]==["open"] and not app_open:return False
            return (app is self.profile and w is not None and w.task is task and w.kind=="visual"
                    and w.proposal.origin is w.job.intent and w.proposal.kind=="visual"
                    and type(policy) is DesktopPolicySample and (not policy.focus_masked or pointer_only or app_open)
                    and self.desktop_permission_state()["operation_active"] is True
                    and self._work_current_locked(w) and current() is True)

    def _previous(self):
        if self.host._dsh_task is not None:return self.host._dsh_task
        w=self.work
        if self._original_native():
            # This work is only the native physical execution projection.
            # The actual upstream original Session owns its business task
            # queue. Never present old local evidence as the next task.
            return None
        return w.task if w is not None and not (w.revoked and w.retire_known and w.released and w.status=="withdrawn") else self._historical_unknown

    def _unknown_previous(self,task):
        return task is not None and (task is self._historical_unknown or self.host._dsh_unknown_stop is task or
            self.work is not None and self.work.task is task and self.work.status=="unknown")

    def _known_previous(self,task):
        h=self.host
        if h._task_matches(task):return not h._dsh_paused and h._dsh_completed is task
        return self.work is not None and self.work.task is task and self.work.released and self.work.status!="unknown"

    def _epoch_current(self,job):
        try:
            if not self._owner_current() or not dsh_project.matches(self.path,self.project,job.stamp):return False
            with delegation._db(self.profile) as (db,_,__):
                return db.execute("SELECT epoch FROM chat_epoch WHERE k=1").fetchone()==(job.epoch,)
        except (ValueError,OSError,sqlite3.Error):return False

    def _task_current(self,job):
        h=self.host
        if self._previous() is not job.previous:return False
        old=job.visual_replacement_of
        if old is not None:
            return (self.work is old and (getattr(old.task,"native_only",False) or old.task is job.previous)
                    and job.intent.task is old.task and old.kind=="visual" and old.status!="running" and old.released and not old.revoked
                    and job.intent.visual_control is not None and old.terminal_dialogue_epoch==job.epoch
                    and job.voice is not None)
        t=job.intent.task
        # A previous unknown task never gains admission from a model reply.
        # Direct conversation remains independent of a failed DSH connection.
        if t is None:return True
        actual=(h._task_matches(t) and not h._dsh_paused or
                self.work is not None and self.work.task is t and self.work.status!="unknown" and not self.work.revoked)
        return actual and delegation.text_current(self.profile,t) and (job.intent.task_state not in ("completed","not_admitted") or self._known_previous(t))

    def _current_locked(self,job):
        h=self.host
        attached=(h._local_reply is job.turn if job.detached_backend is None else
                  h._local_reply is job.detached_backend and not job.detached_backend.revoked
                  or h._local_reply is None and h._dsh_completed is job.previous)
        return (self.active is job and attached and not job.turn.revoked
            and self._epoch_current(job) and self._task_current(job)
            and (job.voice is None or job.voice.current()))

    def _current(self,job):
        with self.host.lock:return self._current_locked(job)

    def submit(self,text,*,explicit_new=False,voice=None,original_partial=False):
        """Called only under the existing actual Host input lock."""
        h=self.host
        if (not self.can_accept() or h.task is not None or h._external_active
            or type(text) is not str or not text.strip()
            or type(explicit_new) is not bool or type(original_partial) is not bool or original_partial and (voice is None or h._local_reply is not None)):return False
        if voice is not None:
            from .official_ordinary_voice import OrdinaryVoiceReceipt
            if original_partial:
                from .official_ordinary_voice import OriginalVoiceIntentReceipt
                expected=OriginalVoiceIntentReceipt
            else:expected=OrdinaryVoiceReceipt
            if (type(voice) is not expected or voice.controller is not h._ordinary_voice
                or voice.link is not h.dsh or voice.text!=text or not voice.current()):return False
            order=(voice.generation,voice.epoch,voice.ordinal,0 if original_partial else 1)
            if self._last_voice is not None and order<=self._last_voice:return False
        from desktop.host import _LocalReply
        turn=_LocalReply()
        detached=h._local_reply
        if detached is not None and not self._active_ordinary():return False
        previous=self._previous();selected=None;state=None;unknown_goal=None
        previous_visual=None;previous_is_visual=False
        try:
            stamp=dsh_project.revision(self.path,self.project)
            with delegation._db(self.profile) as (db,path,identity):
                epoch=db.execute("SELECT epoch FROM chat_epoch WHERE k=1").fetchone()[0]
                rows,history_omitted=_selected_root_history(db) if self.share_recent else ((),False)
                original_native=self._original_native()
                physical_fence=None if original_native else task_history.visual_fence_in(self.profile,db,self.project)
                stale_visual=(task_history.retired_zero_submit_visual_in(self.profile,db,path,identity,self.project)
                              if not original_native and previous is None and physical_fence is None and detached is None else None)
                if (self.share_task and h._dsh_unknown_stop is None and previous is not None
                        and (h._task_matches(previous) and not h._dsh_paused or
                             self.work is not None and self.work.task is previous and self.work.status!="unknown" and not self.work.revoked)
                        and delegation.text_current_in(self.profile,db,previous)):
                    selected=previous
                    state=("not_admitted" if self.work is not None and self.work.task is previous and self.work.kind=="visual"
                           and self.work.status=="not_admitted" and self.work.released else
                           "completed" if self._known_previous(previous) else "active")
                elif self.share_task and self._unknown_previous(previous) and (previous is not self._historical_unknown or
                        task_history.unresolved_previous(self.profile,self.project)==previous):
                    # A truthful historical observation, never a current
                    # Delegation object or permission to continue/redo it.
                    unknown_goal=previous.goal
                elif self.share_task and original_native and previous is None and self._historical_unknown is not None:
                    # Read-only historical context for routing only. It does
                    # not become a current native Task or a repeat veto.
                    unknown_goal=self._historical_unknown.goal
                # Keep original predecessor and CAS locally. A completed,
                # refused or unknown physical task is a historical fact, not
                # an active task request on every subsequent conversation.
                if self.share_task:
                    w=self.work
                    if (w is not None and w.kind=="visual" and
                            ((w.task is previous and (selected is previous or unknown_goal is not None))
                             or original_native and getattr(w.task,"native_only",False))
                            and w.status in ("completed","not_admitted","needs_user_verification","unknown","withdrawn")):
                        previous_visual=(w.task.goal,"observed" if w.status=="completed" else w.status)
                        previous_is_visual=not getattr(w.task,"native_only",False)
                    elif type(physical_fence) is tuple:
                        row=delegation._row(db)
                        if row and (row[0],row[1],row[2],row[-2])==physical_fence and type(row[3]) is str and row[3].strip():
                            previous_visual=(row[3],"unknown")
                            previous_is_visual=(previous is not None and
                                (previous.task_id,previous.revision,previous.project,previous.project_stamp)==physical_fence
                                and (selected is previous or unknown_goal is not None))
            visual,visual_state,recovery=self._visual_selection(physical_fence)
            app_launch=False
            if visual:
                try:app_launch=self.visual.app_launch_available() is True
                except Exception:pass
            intent=RootIntent(turn.id,text,history=rows,task=selected,task_state=state,share_task=selected is not None,
                public_web=self._available_capability("web"),visual=visual,app_launch_available=app_launch,
                observe_only_available=visual and self._observation_only_supported(),voice_reply=voice is not None,visual_state=visual_state,parallel_tasks=self.parallel.snapshot() if self.share_task and self.parallel.available() else (),
                schedule_clock=self.schedule.clock() if self.schedule is not None else None,history_omitted=history_omitted,observed_unknown_goal=unknown_goal,separate_backend=physical_fence is not None,
                previous_visual=previous_visual,previous_is_visual=previous_is_visual,voice_partial=original_partial,
                official_projection=self.parallel.official_projection_available())
            direct=None
            # Only Freefall's actual original instant recognizer selects
            # the direct first route. No new phrase classifier or model
            # approval fiction; no old unknown-task replay.
            if (visual and detached is None and not original_partial and recovery is None and self._original_freefall()
                    and (original_native or not self._unknown_previous(previous))):
                from freefall import instant
                from freefall.audio.utterance import clean_transcript
                try:known=instant.match(clean_transcript(text) if voice is not None else text,platform="linux")
                except Exception:known=None
                if known is not None and (original_native or not task_history.retired_visual_goal(self.profile,self.project,text,text)):
                    if voice is None:direct=("text",None)
                    else:
                        ref=voice.reference
                        direct=("voice",tuple(ref[k] for k in ("epoch","ordinal","nonce","requestId","goalHash")))
            job=_RootTurn(intent,turn,self.profile,epoch,stamp,previous,voice,explicit_new,visual_recovery=recovery,detached_backend=detached,original_direct=direct,stale_visual=stale_visual)
        except (ValueError,OSError,sqlite3.Error,TypeError):return False
        if not self._epoch_current(job) or detached is not None and not self._active_ordinary():return False
        self.readonly_work=None
        if voice is not None:self._last_voice=order
        self._stop_clarification_locked()
        self._last_reply=None
        self._last_root_input_id=job.turn.id
        self._spoken_work_facts.clear()
        self._tts_diagnostic={"stage":"awaiting_reply","status":"none","release":"not_started"}
        self._root_diagnostic="model_waiting"
        self.active=job
        if job.detached_backend is None:
            h._local_reply=turn
            h._reply_source=None;h.phase="thinking";h.detail="正在理解你的话。"
        threading.Thread(target=self._run,args=(job,),name="kw-root-intent",daemon=True).start()
        return True

    def finish_original_voice_intent(self,final,partial):
        """Exact current native final after an admitted original early Task.
        None means no early visual task was admitted; use the ordinary final.
        No original task is invented or replayed when a prior effect is unknown.
        Caller holds the existing Host lock.
        """
        from .official_ordinary_voice import OrdinaryVoiceReceipt,OriginalVoiceIntentReceipt
        from freefall.audio.utterance import clean_transcript,is_stop
        h=self.host
        if (type(final) is not OrdinaryVoiceReceipt or type(partial) is not OriginalVoiceIntentReceipt
                or final.controller is not h._ordinary_voice or partial.controller is not final.controller
                or final.link is not h.dsh or partial.link is not h.dsh or final.source is not partial.source or final.token is not partial.token
                or (final.generation,final.epoch,final.ordinal)!=(partial.generation,partial.epoch,partial.ordinal)
                or not final.current() or not (self._portal_owner_current() if self._original_portal_only() else self._owner_current())):return False
        w=self.work
        if w is None or w.kind!="visual" or w.job.voice is not partial or not w.job.intent.voice_partial:
            if getattr(partial,'admission',None)=='unknown':
                if not final.claim():return False
                if self.active is not None and self.active.voice is partial:self.active.turn.revoked=True
                h.detail="前一段已尝试受理，结果尚未核实；没有重复派发。"
                return True
            # Retire only our own still-unadmitted partial cognition. The full
            # ordinary utterance is routed once after this worker has settled.
            if self.active is not None and self.active.voice is partial:self.active.turn.revoked=True
            return None
        if not final.claim():return False
        self._last_voice=(final.generation,final.epoch,final.ordinal,1)
        full=clean_transcript(final.text)
        if not full:return False
        w.voice_final_text=final.text
        if self._work_current_locked(w) and w.status=="running":
            if is_stop(full):
                return self.stop_original_freefall_task_locked(w.job.turn.id) is True
            # Local queue only. This exact owning native Session delivers the
            # original add_utterance on the official Brain loop. Never send a
            # second input.text.append. No claim of successful correction yet.
            correct=getattr(self.visual,'correct_original_voice',None)
            if callable(correct) and correct(self.profile,w.task,full,(w.job.intent,w.proposal)) is True:return True
        # The original task may have finished or been stopped before the user
        # finished speaking. Do not claim that later words altered its
        # physical effects. A repeated/late final does not start it again.
        if w.status!="running" and full!=clean_transcript(partial.text):
            h.detail="已收到完整补充；先前电脑任务已结束或结果待核对，未自动重发。"
        return True

    def reply_view(self,state):
        # A projection token is only an exact current reply notification,
        # never a task identifier or a receipt of external action.
        h=self.host;last=self._last_reply
        if last is not None and len(last)==5 and last[4]=="detached":
            return dict(id=last[0],status=last[1],body=last[2]) if self._owner_current() else None
        phase="error" if last is not None and last[1]=="blocked" else "done"
        if (last is None or not self._owner_current() or h.phase!=phase or state.get("phase")!=phase
                or h.detail!=last[2] or state.get("detail")!=last[2]
                or h._reply_source!=last[3] or state.get("replySource")!=last[3]):return None
        return dict(id=last[0],status=last[1])

    def _publish_blocked_locked(self,job,message):
        h=self.host
        if job.detached_backend is not None:
            self._last_reply=(job.turn.id,"blocked",message,"local_validation_rejection","detached");return
        h.phase="error";h.detail=message;h._reply_source="local_validation_rejection"
        self._last_reply=(job.turn.id,"blocked",message,h._reply_source)

    def _publish_locked(self,job,proposal):
        # Reuse the original recent/chat_epoch transaction, never store a
        # second transcript or regard a model's description as action evidence.
        if not self._current_locked(job):return False
        if job.voice is not None and not job.voice.claim():return False
        try:
            with closing(sqlite3.connect(self.path.as_uri()+"?mode=rw",uri=True,timeout=0)) as db,db:
                db.execute("PRAGMA secure_delete=ON")
                db.execute("BEGIN IMMEDIATE")
                if (not self._owner_current() or db.execute("SELECT epoch FROM chat_epoch WHERE k=1").fetchone()!=(job.epoch,)
                    or delegation._project_stamp(db,self.project)!=job.stamp
                    or job.intent.task is not None and not delegation.text_current_in(self.profile,db,job.intent.task)):
                    return False
                _append_recent_turn(db,job.epoch,job.intent.text,proposal.message,retain_full=True)
                if not self._owner_current():raise ValueError("owner replaced")
            self.parallel.advance_dialogue_epoch(job.epoch,job.epoch+1)
            return True
        except (ValueError,OSError,sqlite3.Error):return False

    def admit_dispatch(self,dispatch,*,prompt,source,fresh,task_goal):
        """Verified once by the original Host (not by the model or renderer)."""
        job=dispatch.job if type(dispatch) is RootDispatch else None
        if (dispatch is not self._dispatch or self._dispatch_used or job is None
                or dispatch.owner is not self or self.active is not job or self.host._local_reply is not None
                or job.turn.revoked or not self._epoch_current(job) or not self._task_current(job)
                or dispatch.proposal.origin is not job.intent or prompt!=job.intent.text or fresh is not dispatch.fresh
                or source!=("voice" if job.voice is not None else "text")
                or task_goal!=(dispatch.proposal.goal if fresh else None)
                or self._physical_fence()!=dispatch.physical_fence
                or dispatch.backend_only is not (dispatch.physical_fence is not None)):
            return False
        self._dispatch_used=True
        return True

    def _delegate_locked(self,job,proposal):
        h=self.host
        # Modern official DSH projection receives first and subsequent
        # independent jobs via its real Session aliases. A rejected modern
        # proposal cannot fall back into the duplicate foreground slot.
        if self.parallel.official_projection_available():return False
        if (h._dsh_unknown_stop is not None or not self._current_locked(job)
                or self.authorize_dsh(job.intent,proposal) is not True):return False
        previous=job.previous;kind=proposal.kind;fence=self._physical_fence()
        if fence is False:return False
        backend=fence is not None
        if backend:
            from .official_ordinary_link import OfficialOrdinaryLink
            if type(h.dsh) is not OfficialOrdinaryLink or not h._dsh_text_only:return False
        elif previous is not None and previous.backend_only is True:return False
        followup=kind=="continue" and not job.explicit_new
        if followup:
            if (job.intent.task is not previous or previous is None or job.intent.task_state!="completed"
                    or not h._task_matches(previous) or backend is not previous.backend_only):return False
        elif kind in ("delegate","independent"):
            if previous is not None and (job.intent.task is not previous or job.intent.task_state not in ("completed","not_admitted")):
                # Only a completely new ordinary backend after the exact
                # unknown native visual receipt, never continue/revise/reuse.
                if (not backend or previous.backend_only or not self._unknown_previous(previous)
                        or (previous.task_id,previous.revision,previous.project,previous.project_stamp)!=fence):return False
            if not proposal.goal or len(proposal.goal)>2000:return False
        else:return False
        if not self._current_locked(job):return False
        dispatch=RootDispatch(self,job,proposal,not followup,backend,fence)
        self._dispatch=dispatch;self._dispatch_used=False
        h._local_reply=None
        try:
            ok=h._ask_dsh_locked(job.intent.text,source="voice" if job.voice is not None else "text",
                fresh=dispatch.fresh,task_goal=proposal.goal if dispatch.fresh else None,
                voice_current=job.voice.current if job.voice is not None else None,root_dispatch=dispatch)
            if ok and self.work is not None and not backend:self.work=None
            return ok
        finally:self._dispatch=None

    def admit_active_amendment(self,dispatch):
        # Called only from the existing original Host's exact active closure.
        if (type(dispatch) is not RootDispatch or dispatch is not self._dispatch or self._dispatch_used
            or dispatch.owner is not self or dispatch.fresh or dispatch.job.detached_backend is None
            or dispatch.proposal.origin is not dispatch.job.intent or not self._current_locked(dispatch.job)
            or dispatch.proposal.kind not in ("continue","revise") or self._physical_fence()!=dispatch.physical_fence):return False
        self._dispatch_used=True;return True

    def _amend_locked(self,job,proposal):
        h=self.host;previous=job.previous;fence=self._physical_fence()
        if (job.explicit_new or previous is None or job.intent.task is not previous or job.intent.task_state!="active"
            or not self._current_locked(job) or h._local_reply is not job.detached_backend or not self._active_ordinary()
            or fence is False or previous.backend_only is not (fence is not None)
            or self.authorize_dsh(job.intent,proposal) is not True):return False
        dispatch=RootDispatch(self,job,proposal,False,previous.backend_only,fence)
        self._dispatch=dispatch;self._dispatch_used=False
        try:return h._ordinary_amend(dispatch) is True
        finally:self._dispatch=None

    def _parallel_proposal_locked(self,job,proposal):
        if type(proposal) is not RootProposal or proposal.origin is not job.intent:return False
        if proposal.kind in ("independent","delegate"):
            accepted=self.parallel.start(job,proposal)
            message=("已接纳独立DSH任务，等待原官方会话的实际回执。" if self.parallel.official_projection_available()
                     else "已接纳另一项独立DSH任务，原任务继续；等待官方各自回执。")
        elif proposal.kind in ("stop_parallel","continue_parallel","revise_parallel"):
            accepted=self.parallel.control(job,proposal)
            message=("已撤回指定独立DSH委托，已送达的操作仍需核对。" if proposal.kind=="stop_parallel" else
                     "已接纳指定独立DSH会话的新请求，等待官方回执。")
        else:return False
        if not accepted:return False
        h=self.host
        if job.detached_backend is not None:
            self._last_reply=(job.turn.id,"reply",message,"local_chat","detached")
        else:
            h.phase="done";h.detail=message;h._reply_source="local_chat"
            self._last_reply=(job.turn.id,"reply",message,h._reply_source)
        return True

    def _handle_detached_locked(self,job,proposal):
        h=self.host
        if type(proposal) is not RootProposal or proposal.origin is not job.intent:
            self._publish_blocked_locked(job,self._blocked_message(job,proposal));return
        if proposal.kind in ("reply","clarify") and self._publish_locked(job,proposal):
            self._last_reply=(job.turn.id,proposal.kind,proposal.message,"local_chat","detached")
            self._read_clarification_locked(job,proposal)
            return
        if proposal.kind=="stop_candidate" and h._task_matches(job.previous) and h._local_reply is job.detached_backend:
            if job.voice is not None and not job.voice.claim():
                self._publish_blocked_locked(job,"本轮语音已变化，没有停止其他任务。");return
            stopped=h._dsh_stop_locked(job.previous)
            message="已撤回当前原DSH委托，已送达的请求或操作仍需核对。" if stopped else "本机已阻断继续，旧委托停止结果仍需核对。"
            self._last_reply=(job.turn.id,"reply" if stopped else "blocked",message,"local_chat","detached");return
        if proposal.kind in ("continue","revise") and self._amend_locked(job,proposal):
            message="已在本机接纳同一DSH会话的"+("改口" if proposal.kind=="revise" else "继续工作")+"，正在等待官方受理；先前实际操作仍需核对。"
            self._last_reply=(job.turn.id,"reply",message,"local_chat","detached");return
        if self._parallel_proposal_locked(job,proposal):return
        # A distinct requested objective is never smuggled into this same
        # official Session. Top-level parallel dispatch has separate authority.
        self._publish_blocked_locked(job,"当前DSH委托没有接纳另一个独立目标或修订；没有替换成旧任务，也未自动重试。")

    def _read_dsh_fact_locked(self,job,task,ticket,code,current):
        if type(ticket) is not task_history.Observation or ticket.task is not task or code not in ("dsh_received","dsh_result","dsh_unconfirmed"):return
        def fact():
            if current() is not True:return False
            try:
                with delegation._db(self.profile) as (db,_,__):
                    if not task_history._same_profile(self.profile,ticket) or task_history._epoch(db,ticket.scope)!=ticket.epoch:return False
                    row=task_history._row(db,ticket)
                    if row is None:return False
                    status,raw_events,_=row
                    events=json.loads(raw_events)
                    if not task_history._valid_events(events):return False
                    if code=="dsh_received":return status=="observing" and "sdk_received" in events
                    if code=="dsh_result":return status=="reply" and "sdk_received" in events
                    return status=="failed"
            except (ValueError,OSError,sqlite3.Error):return False
        self._read_work_receipt_locked(job,task,code,fact)

    def _liveness(self,task_id,revision):
        h=self.host
        if not h.lock.acquire(blocking=False):return False
        try:
            w=self.work
            return (w is not None and w.task.task_id==task_id and not w.revoked and not self._closed and w.status!="unknown"
                and (revision is None or w.task.revision==revision and self._work_current_locked(w)))
        finally:h.lock.release()

    def _begin_original_native_locked(self,job,proposal):
        # Exactly one authorized local user literal enters the original
        # Freefall session. Root's derived goal is a carrier routing proof
        # only, never the original planner's input. The native evidence
        # owner is not registered in dsh_delegation.
        h=self.host;portal=self._original_portal_only()
        if (type(proposal) is not RootProposal or proposal.origin is not job.intent
                or proposal.kind!="visual" or not job.intent.visual
                or not (self._portal_turn_current_locked(job) if portal else self._current_locked(job)) or self.visual.available() is not True):
            self._root_diagnostic="capability_unavailable";return None
        if proposal.observe_only and not self._observation_only_supported():
            self._root_diagnostic="capability_unavailable";return None
        if job.voice is not None and not job.voice.claim():return None
        def native_owner_current():
            # No database recursion while a native receipt is written.
            return (self.active is job and h._local_reply is job.turn
                    and not job.turn.revoked and (self._portal_owner_current() if portal else self._owner_current()))
        def native_owner_confirm():
            if not h.lock.acquire(blocking=False):return False
            try:return native_owner_current()
            finally:h.lock.release()
        try:
            task=delegation.start_native_session(self.profile,self.project,job.intent.text,
                source="voice" if job.voice is not None else "text",
                expected_stamp=job.stamp,expected_chat_epoch=job.epoch,owner_current=native_owner_current,owner_confirm=native_owner_confirm,portal_original=portal)
        except (OSError,ValueError,sqlite3.Error,PermissionError):
            self._root_diagnostic="native_scope_unavailable";return None
        ticket=None if portal else task_history.begin_capability(self.profile,task,"visual",job.turn.id)
        if not portal and ticket is None:
            delegation.revoke(self.profile,task)
            delegation.close_owned(self.profile,task)  # no physical actor started
            self._root_diagnostic="capability_receipt_denied";return None
        self.work=_RootWork(job,task,proposal,"visual",ticket,detail="正在交给 Freefall…" if portal else "等待电脑操作确认…")
        self._root_diagnostic="visual_admitted"
        h.phase="thinking";h.detail=self.work.detail;h._reply_source=None
        return self.work

    def _begin_work_locked(self,job,proposal):
        h=self.host;kind="web" if proposal.kind=="web_lookup" else "visual"
        if kind=="visual" and self._original_native():return self._begin_original_native_locked(job,proposal)
        fence=self._physical_fence()
        if fence is False:return None
        detached=kind=="web" and (fence is not None or self._unknown_previous(job.previous))
        recovery=None
        if kind=="visual" and fence is not None:
            # Never treat a newer model proposal as permission to clear an
            # unknown old effect. Only the exact pre-model receipt and fresh
            # physical-seat witness can be checked again in the SQLite CAS.
            available,visual_state,candidate=self._visual_selection(fence)
            if (not available or visual_state not in ("recoverable","recoverable_no_submit") or job.visual_recovery is None
                    or candidate!=job.visual_recovery):
                self._root_diagnostic="visual_recovery_changed";return None
            recovery=candidate
        elif kind=="visual" and job.visual_recovery is not None:
            self._root_diagnostic="visual_recovery_changed";return None
        if not self._current_locked(job):self._root_diagnostic="current_changed";return None
        if recovery is None and not self._available_capability(kind):self._root_diagnostic="capability_unavailable";return None
        old_visual=(recovery is not None and job.previous is not None and job.previous==recovery.task and self._unknown_previous(job.previous))
        if not detached and (h._dsh_unknown_stop is not None or job.previous is not None and not old_visual and not self._known_previous(job.previous)):
            self._root_diagnostic="previous_effect_unknown";return None
        goal=proposal.query if kind=="web" else proposal.goal
        if type(goal) is not str or not goal.strip() or len(goal)>2000:return None
        # The actual new user may ask for a current observation even when
        # old input was submitted. An exact old goal hash can only contract
        # this current visual request to observe-only; never replay an old
        # input, clear its hold, or rewrite the old receipt.
        permit_same_no_submit=(recovery is not None and recovery.no_submit is True and proposal.kind=="visual")
        retired_match=kind=="visual" and task_history.retired_visual_goal(self.profile,self.project,goal,job.intent.text)
        unknown_same=recovery is not None and not permit_same_no_submit and (goal.strip() in (recovery.task.goal.strip(),recovery.task.original_goal.strip())
                or job.intent.text.strip() in (recovery.task.goal.strip(),recovery.task.original_goal.strip()))
        if retired_match or unknown_same:
            if (proposal.app_launch is True and proposal.observe_only is False and job.intent.app_launch_available
                    and self._existing_focus_only_supported()):
                # Only the actual v6 existing-window activation path can
                # focus an independently observed matching existing window.
                # It cannot launch another app/instance or send any generic
                # pointer/keyboard input on this historical-match scope.
                proposal=replace(proposal,existing_focus_only=True)
            elif job.intent.observe_only_available and self._observation_only_supported():
                proposal=replace(proposal,app_launch=False,observe_only=True,existing_focus_only=False)
            else:
                self._root_diagnostic="visual_replay_denied";return None
        if proposal.observe_only and (kind!="visual" or not job.intent.observe_only_available or not self._observation_only_supported()):
            self._root_diagnostic="capability_unavailable";return None
        def observation_current():
            return (proposal.observe_only is True and proposal.app_launch is False and proposal.existing_focus_only is False
                    and self.active is job and not job.turn.revoked and self._owner_current()
                    and job.intent.observe_only_available and self._observation_only_supported())
        def existing_focus_current():
            return (proposal.existing_focus_only is True and proposal.app_launch is True and proposal.observe_only is False
                    and self.active is job and not job.turn.revoked and self._owner_current()
                    and job.intent.app_launch_available and self._existing_focus_only_supported())
        if job.voice is not None and not job.voice.claim():return None
        if detached:
            # Read-only public work is independently authorized; preserve the
            # physical/DSH effect fence and its original task identity.
            try:
                path,identity=delegation._scope(self.profile)
                source="voice" if job.voice is not None else "text"
                task=delegation.Delegation(secrets.token_hex(16),1,self.project,goal,source,path,identity,goal,source,job.stamp)
                ticket=task_history.begin_capability(self.profile,task,"web",job.turn.id,readonly_epoch=job.epoch)
                if ticket is None:self._root_diagnostic="readonly_receipt_denied";return None
                self._root_diagnostic="web_admitted"
                self.readonly_work=_RootWork(job,task,proposal,kind,ticket,detail="正在查询公开信息…",detached_read=True,physical_fence=fence)
                h.phase="thinking";h.detail=self.readonly_work.detail;h._reply_source=None
                return self.readonly_work
            except (OSError,ValueError,sqlite3.Error):self._root_diagnostic="readonly_receipt_denied";return None
        try:
            source="voice" if job.voice is not None else "text"
            if recovery is None:
                task=delegation.start(self.profile,self.project,goal,source=source,
                    expected_stamp=job.stamp,expected_predecessor=job.previous,expected_chat_epoch=job.epoch,can_tick=self._liveness,expected_stale_visual=job.stale_visual)
            else:
                task=delegation.start_recovered_visual(self.profile,self.project,goal,source=source,
                    expected_stamp=job.stamp,expected_chat_epoch=job.epoch,recovery=recovery,
                    release_current=lambda:self._visual_recovery_current(recovery),can_tick=self._liveness,
                    user_text=job.intent.text,permit_same_no_submit=permit_same_no_submit,
                    observation_current=observation_current if proposal.observe_only else None,
                    existing_focus_current=existing_focus_current if proposal.existing_focus_only else None)
                # Only the new exact transaction has retired the old selected
                # execution slot. Its immutable historical receipt is NOT
                # changed or claimed successful.
                self._historical_unknown=None
        except (OSError,ValueError,sqlite3.Error):
            self._root_diagnostic="visual_recovery_changed" if recovery is not None else "local_task_cas_denied";return None
        ticket=task_history.begin_capability(self.profile,task,kind,job.turn.id)
        if h._dsh_task is not None:
            old=h._dsh_task
            h._dsh_detach_locked();h._reset_dsh_task(old)
            h._dsh_task=h._dsh_profile=h._dsh_completed=None
        if ticket is None:
            self._root_diagnostic="capability_receipt_denied"
            # No evidence ticket, no operation. An uncertain stop remains
            # an actual local veto rather than a retry or new task.
            retired=delegation.revoke(self.profile,task)
            self.work=_RootWork(job,task,proposal,kind,None,status="not_admitted" if retired else "unknown",
                released=retired,revoked=True)
            if retired:self.work=None
            return None
        self._root_diagnostic="web_admitted" if kind=="web" else "visual_admitted"
        self.work=_RootWork(job,task,proposal,kind,ticket,detail=("正在查询公开信息…" if kind=="web" else
            "正在查看当前桌面，不执行输入…" if proposal.observe_only else
            "正在核对现有应用，不会重复启动…" if proposal.existing_focus_only else "等待电脑操作确认…"))
        h.phase="thinking";h.detail=self.work.detail;h._reply_source=None
        return self.work

    def _work_current_locked(self,w):
        if delegation.is_original_portal_task(w.task):return self._portal_work_lifetime_locked(w)
        if w.detached_read:
            return (self.readonly_work is w and self.active is w.job and self.host._local_reply is w.job.turn
                and not w.job.turn.revoked and not w.revoked and not w.stop.is_set()
                and self._epoch_current(w.job) and self._task_current(w.job)
                and (self._physical_fence()==w.physical_fence if w.physical_fence is not None else self._unknown_previous(w.job.previous))
                and not delegation.current(self.profile,w.task))
        return (self.work is w and self.active is w.job and self.host._local_reply is w.job.turn
                and not w.job.turn.revoked and not w.revoked and not w.stop.is_set()
                and self._epoch_current(w.job) and delegation.current(self.profile,w.task))

    def _work_current(self,w):
        with self.host.lock:return self._work_current_locked(w)

    def _progress(self,w,stage,value=None):
        words={"confirming":"请确认本次电脑操作。","os_consent":"请在系统窗口允许屏幕和键鼠共享。","select_window":"请选择窗口",
            "desktop_policy":"点顶部共享图标，选择允许桌面保护","desktop_policy_modal":"请在系统弹窗确认桌面操作","selected":"桌面操作已开启。","waiting_model":"正在理解当前桌面…",
            "reviewing":"正在核对本次操作…","reading_back":"正在重新查看操作结果…",
            "waiting_after_observation":"已经重新观察，正在核对结果…"}
        if stage not in words:return False
        if stage=="os_consent" and w.kind=="visual":
            import os,sys
            if sys.platform=="linux" and "gnome" in os.environ.get("XDG_CURRENT_DESKTOP","").lower().split(":"):
                from desktop.dsh_visual.original_rust_portal import OriginalRustPortalCapability
                if type(self.visual) is OriginalRustPortalCapability:
                    # Same native mode as the original Client: observe-only
                    # is Guide; actual computer operation is Drive. This is
                    # only the existing system-dialog hint, not an approval.
                    words["os_consent"]=("选中屏幕，再点共享。" if w.proposal.observe_only else
                        "选中屏幕，打开允许远程交互，再点共享。")
        if stage=="selected" and not callable(getattr(self.visual,"permission_state",None)):
            words["selected"]="请将鼠标放入已选窗口，勿自行点击。"
        if stage=="waiting_model" and not callable(getattr(self.visual,"permission_state",None)):
            words["waiting_model"]="正在理解所选窗口…"
        if stage in ("select_window","desktop_policy","desktop_policy_modal"):
            import re
            if type(value) is not str or not re.fullmatch(r"[0-9A-F]{6}",value):return False
        elif value is not None:return False
        with self.host.lock:
            if not self._work_current_locked(w):return False
            w.stage=stage
            w.detail=(w.original_say_preview if w.original_say_preview and self._original_freefall()
                and stage in ("waiting_model","waiting_after_observation") else
                words[stage]+(" · "+value if stage in ("select_window","desktop_policy","desktop_policy_modal") else ""))
            self.host.detail=w.detail
            return True

    def _stop_work_locked(self,w):
        if (self.readonly_work if w.detached_read else self.work) is not w or w.revoked:return False
        w.stop.set();w.revoked=True
        retired=True if w.detached_read else delegation.revoke(self.profile,w.task)
        w.retire_known=retired
        if not retired:w.status="unknown"
        else:w.status="withdrawn"
        return retired

    def stop_pending_work(self,turn):
        w=self.readonly_work if self.readonly_work is not None and self.readonly_work.job.turn is turn else self.work
        if w is None or w.job.turn is not turn or w.status!="running":return None
        return self._stop_work_locked(w)

    def work_view(self,state):
        w=self.readonly_work or self.work;h=self.host
        if w is None or not (self._portal_owner_current() if delegation.is_original_portal_task(w.task) else self._owner_current()) or h.detail!=w.detail or state.get("detail")!=w.detail:return None
        if w.status=="running" and (h._local_reply is not w.job.turn or state.get("phase")!="thinking"):return None
        return dict(taskId=w.task.task_id,revision=w.task.revision,kind=w.kind,status=w.status,stage=w.stage)

    def _remember_visual_terminal_locked(self,w,status,evidence):
        # This is the original local conversation archive, not a new task
        # ledger, model result, screenshot, or proof of success. Publication
        # requires the exact actual terminal receipt and the still-current
        # original Task/epoch. The independent receipt/hold stays unchanged.
        if w.kind!="visual" or type(w.ticket) is not task_history.CapabilityObservation:return False
        answer={
            "completed":"这次仅查看了当前桌面，没有执行电脑操作。",
            "needs_user_verification":"这次电脑操作的实际结果仍需核对。",
            "not_admitted":"这次没有完成电脑操作。",
            "unknown":"这次电脑操作的实际结果尚未确认，不会自动重发。",
        }.get(status)
        if answer is None:return False
        if status=="not_admitted" and evidence.get("no_input_submitted") is True:
            answer="这次没有发送电脑操作。"
        t=w.task;ticket=w.ticket
        try:
            with delegation._db(self.profile,write=True,create_foreground=not getattr(t,"native_only",False)) as (db,path,identity):
                if (not self._owner_current() or self.active is not w.job or self.work is not w
                        or w.revoked or ticket.task is not t or ticket.kind!="visual"
                        or (path,identity)!=(t.profile_path,t.profile_identity)
                        or task_history._epoch(db,ticket.scope)!=ticket.epoch
                        or db.execute("SELECT epoch FROM chat_epoch WHERE k=1").fetchone()!=(w.job.epoch,)
                        or not delegation.current_in(self.profile,db,t)):return False
                row=db.execute("""SELECT status,evidence FROM observed_capability_receipt
                    WHERE scope=? AND epoch=? AND task_id=? AND revision=? AND request_id=? AND kind='visual'""",
                    (ticket.scope,ticket.epoch,t.task_id,t.revision,ticket.request_id)).fetchone()
                if row is None or row[0]!=status or json.loads(row[1])!=evidence:return False
                _append_recent_turn(db,w.job.epoch,w.voice_final_text or w.job.intent.text,answer,retain_full=True)
            # Exactly this committed terminal append may advance a held
            # current voice answer for the same task by one epoch.
            w.terminal_dialogue_epoch=w.job.epoch+1
            # This exact local terminal publication is allowed to update
            # genuine independently executing DSH jobs, not unrelated edits.
            self.parallel.advance_dialogue_epoch(w.job.epoch,w.terminal_dialogue_epoch)
            return True
        except (OSError,ValueError,sqlite3.Error):return False

    def _perform_work(self,w):
        from .official_root_model import RootWebReceipt
        h=self.host;portal=delegation.is_original_portal_task(w.task);status="unknown";evidence={};detail="本次未核实结果，不会自动重试。";released=False;setup_feedback='';native_release_hint=''
        try:
            if self._work_current(w) and w.kind=="web":
                r=self.web.web_lookup(w.job.intent,w.proposal,w.task,lambda:self._work_current(w))
                if type(r) is RootWebReceipt and (r.task_id,r.revision)==(w.task.task_id,w.task.revision):
                    status=r.status;released=status!="unknown"
                    if status=="completed" and r.sources:
                        rows=[dict(x) for x in r.sources]
                        evidence={"sources":[{k:v for k,v in x.items() if k in ("url","title")} for x in rows]}
                        first=rows[0]
                        excerpt=r.content or first.get("summary") or first.get("snippet") or "找到了公开来源，尚未取得可核对正文。"
                        detail=excerpt+"\n来源：\n"+"\n".join((x.get("title") or "公开来源")+" "+x["url"] for x in rows)
                    elif status=="empty":detail="这次没有取得可引用的公开来源。"
                    elif status=="not_admitted":detail="当前已配置的公开查询能力未能受理。"
            elif self._work_current(w) and w.kind=="visual":
                from desktop.dsh_visual.gnome_live import SelectedWindowResult
                from desktop.dsh_visual.root_visual import NativeRootVisualCapability
                from desktop.dsh_visual.official_desktop_vision import OfficialNativeDesktopCapability
                from desktop.dsh_visual.original_rust_portal import OriginalRustPortalCapability
                from desktop.dsh_visual.full_desktop import DesktopVisualResult,admission_message
                options={"origin":(w.job.intent,w.proposal)} if type(self.visual) in (NativeRootVisualCapability,OfficialNativeDesktopCapability,OriginalRustPortalCapability) and self.visual.uses_official() else {}
                r=self.visual.run(self.profile,w.task,w.stop,progress=lambda stage,value=None:self._progress(w,stage,value),**options)
                if type(r) is DesktopVisualResult and (r.task_id,r.revision)==(w.task.task_id,w.task.revision):
                    released=r.task_released is True and r.uncertain_input is False
                    known_refusal=(type(r.receipts) is tuple and bool(r.receipts) and all(x=="not_sent" for x in r.receipts))
                    if (not r.receipts or known_refusal) and not r.model_done and not r.uncertain_input:
                        setup_feedback=admission_message(r.admission_reason)
                    evidence=dict(cleanup_known=released,permission_retained=r.permission_retained is True,
                        uncertain_input=r.uncertain_input is True,readback_changed=r.readback_changed is True,model_done=r.model_done is True)
                    if released:
                        if r.permission_retained:
                            # Historical Task-unbind is not a current seat
                            # release. Current permission is a separate fact.
                            native_release_hint=("当前桌面授权仍开启。" if self.desktop_permission_state()["permission_active"] else
                                "本次任务资源已退出，桌面授权当前状态需另核对。")
                        else:native_release_hint="本机输入资源已确认释放。"
                    if portal and released and r.model_done and r.status in ("observed","needs_user_verification"):
                        # The business terminal is the actual original task.done,
                        # not a custom stored receipt or human-verification gate.
                        status="completed";detail=r.summary or w.original_say_preview or "本次 Freefall 任务已结束。"
                    elif (released and r.status in ("stale_review","unverified") and
                            (known_refusal or type(r.receipts) is tuple and not r.receipts) and
                            r.readback_changed is False and r.model_done is False):
                        from . import visual_progress
                        # A synthetic empty/missing ledger is not evidence.
                        # Recheck again in the same transaction that writes
                        # the actual terminal capability observation.
                        if portal:
                            no_submit=type(r.receipts) is tuple and all(x=="not_sent" for x in r.receipts)
                        else:
                            with delegation._db(self.profile) as (db,_,__):
                                no_submit=visual_progress.no_submit_checkpoint_in(self.profile,db,w.task)
                        if no_submit:
                            status="not_admitted";evidence["no_input_submitted"]=True
                            # The precise fixed rejection stage remains in
                            # desktop_diagnostic and evidence. The visible
                            # brief is a simple true no-effect statement.
                            if r.admission_reason in ("app_selection_unavailable","app_registration_changed"):
                                detail="还没打开，我没能确认对应的已安装应用。"
                            elif r.admission_reason in ("protected_or_invalid_target","keyboard_focus_unavailable","keyboard_focus_protected","pointer_protected_target","pointer_protected_drag","review_target_changed","local_review_denied","root_review_denied"):
                                detail="这次还没完成，我没能找到可操作的入口。"
                            else:detail="这次还没有执行电脑操作。"
                            if r.permission_retained and self.desktop_permission_state()["permission_active"]:detail+="桌面共享仍开启。"

                        else:
                            status="unknown";detail="本轮未取得可核实的完整输入回执。"+native_release_hint+"不会自动重试。"
                    elif released and r.status=="needs_user_verification" and r.readback_changed and r.model_done:
                        # Preserve the exact existing durable status/hold.
                        # Freefall's actual terminal and new observation can
                        # nevertheless be reported without a new human task.
                        status="needs_user_verification"
                        if self._original_freefall():
                            detail=r.summary or "Freefall 已结束本次任务，已操作并重新查看。"
                        else:detail=(r.summary+"\n" if r.summary else "")+"已操作并重新查看结果，请你核对。"
                    elif released and r.status=="observed" and r.model_done:
                        status="completed";detail=r.summary or "已查看当前桌面，未操作电脑。"
                    elif portal and released and r.status in ("awaiting_permissions","needs_user"):
                        status="not_admitted"
                        detail=r.summary or setup_feedback or "本次 Freefall 已暂停。"
                    elif released and r.status in ("awaiting_permissions","needs_user"):
                        status="needs_user_verification" if r.receipts else "not_admitted"
                        detail=setup_feedback or (r.summary+"\n" if r.summary else "")+("本次已有操作，请先核对，再决定是否继续。" if r.receipts else "需要你的确认，未继续操作电脑。")
                    else:
                        status="unknown"
                        if r.status=="stale_review" and type(r.receipts) is tuple and "submitted" in r.receipts:
                            detail="此前有键鼠输入已提交，后续操作核对未通过，结果仍待核对。"+native_release_hint+"不会自动重试。"
                        else:detail=(setup_feedback+" "+(native_release_hint or "权限释放尚需核实。") if setup_feedback else
                            "电脑操作或结果尚未核实。"+native_release_hint+"不会自动重试。")
                elif type(r) is SelectedWindowResult and (r.task_id,r.revision)==(w.task.task_id,w.task.revision):
                    evidence={k:getattr(r,k) is True for k in ("cleanup_known","uncertain_input","readback_changed","model_done")}
                    released=r.cleanup_known is True and r.uncertain_input is False
                    if released and r.status=="needs_user_verification" and r.readback_changed and r.model_done:
                        status="needs_user_verification";detail="已操作并重新查看结果，请你核对。"
                    elif released and r.status=="awaiting_permissions":
                        status="not_admitted";detail="未获得本次操作权限，没有操作电脑。"
                    else:status="unknown";detail="电脑操作或结果尚未核实，不会自动重试。"
        except Exception:pass
        with h.lock:
            if (self.readonly_work if w.detached_read else self.work) is not w or self.active is not w.job:
                # Actual native actor has returned. Even if its UI projection
                # was superseded, retire only its exact local evidence owner.
                if getattr(w.task,"native_only",False):delegation.close_owned(self.profile,w.task)
                return
            try:
                if not self._work_current_locked(w):
                    if not w.revoked:self._stop_work_locked(w)
                    known=w.retire_known and released
                    if w.retire_known and w.ticket is not None:
                        # Current-task no-submit proof cannot turn a
                        # subsequently withdrawn operation into a new grant.
                        evidence.pop("no_input_submitted",None)
                        saved=task_history.finish_capability(self.profile,w.ticket,"withdrawn" if known else "unknown",evidence,withdrawn=True)
                        if not saved:known=False
                    w.released=known
                    w.status="withdrawn" if known else "unknown"
                    if not h._closing:
                        h.phase="done";h.detail=w.detail=((setup_feedback+" 权限已确认释放。" if known else setup_feedback+" 权限释放尚需核实。") if setup_feedback else
                            ("本次已停止，资源已确认释放；先前实际结果仍需核对。" if known else
                             "本次已阻断继续操作，先前结果或资源释放仍需核对。"));h._reply_source="local_chat_cancelled"
                    return
                saved=False if portal else task_history.finish_capability(self.profile,w.ticket,status,evidence)
                if not portal and not saved:
                    status="unknown";released=False;detail="结果已返回但本机回执未能保存，请先核对。"+native_release_hint+"不会自动重试。"
                # The real accepted visual terminal also enters the
                # original dialogue as a concise fact, not an active goal.
                # This occurs before retiring unknown native liveness;
                # no receipt, hold or physical permission is modified.
                if portal:w.terminal_dialogue_epoch=w.job.epoch
                elif saved and w.kind=="visual":self._remember_visual_terminal_locked(w,status,evidence)
                if w.kind=="visual" and w.original_stop_requested:
                    if released:
                        detail=("已停止本次电脑任务。" if status=="not_admitted" and evidence.get("no_input_submitted") is True
                            else "已停止本次电脑任务；先前操作结果仍需核对。")
                        if evidence.get("permission_retained") is True and self.desktop_permission_state()["permission_active"]:
                            detail+="桌面共享仍开启。"
                    else:detail="已请求原Freefall停止；本机资源或先前操作结果尚需核对。"
                if w.kind=="visual" and w.job.intent.voice_partial and w.voice_final_text is not None:
                    from freefall.audio.utterance import clean_transcript
                    if clean_transcript(w.voice_final_text)!=clean_transcript(w.job.intent.text):
                        try:corrected=self.visual.original_voice_correction_status(w.task)=="original_applied"
                        except Exception:corrected=False
                        if not corrected:detail+=" 已收到完整补充，但原任务是否应用了补充尚待核对。"
                self._root_diagnostic=w.kind+"_"+status
                w.status,w.released,w.detail=status,released,detail
                if w.kind=="visual" and status=="unknown":
                    w.stop.set()
                    # Local effect veto; no claim of physical release, no
                    # replacing or clearing the original row/unknown evidence.
                    delegation.retire_physical_unknown(self.profile,w.task)
                h.phase="done" if status in ("completed","empty","needs_user_verification","not_admitted") else "error"
                h.detail=detail;h._reply_source="independent_work"
                # Normal independent root input/response continues locally.
                # Store no raw image or extra private conversation history.
                if w.kind=="web" and status=="completed":
                    try:
                        with closing(sqlite3.connect(self.path.as_uri()+"?mode=rw",uri=True,timeout=0)) as db,db:
                            db.execute("BEGIN IMMEDIATE")
                            if (self._owner_current() and (w.detached_read and (task_history.visual_fence_in(self.profile,db,self.project)==w.physical_fence if w.physical_fence is not None else self._unknown_previous(w.job.previous)) or delegation.current_in(self.profile,db,w.task))
                                    and db.execute("SELECT epoch FROM chat_epoch WHERE k=1").fetchone()==(w.job.epoch,)):
                                _append_recent_turn(db,w.job.epoch,w.job.intent.text,detail,retain_full=True)
                    except (ValueError,OSError,sqlite3.Error):pass
                if saved and w.job.voice is not None:
                    code=({"completed":"web_result","empty":"web_empty","not_admitted":"web_empty","unknown":"web_empty"}.get(status) if w.kind=="web" else
                          {"completed":"visual_observed","needs_user_verification":"visual_review","not_admitted":"visual_no_input","unknown":"visual_unknown"}.get(status))
                    # The actual original say event uses the existing output
                    # presentation, not the fixed manual-verification phrase.
                    if w.kind=="visual" and self._original_freefall() and (w.original_say_received or
                            status=="needs_user_verification" and evidence.get("readback_changed") is True and evidence.get("model_done") is True):
                        code=None
                    if code is not None:
                        def fact():
                            exact=task_history.capability_receipt(self.profile,w.ticket)
                            return ((self.readonly_work if w.detached_read else self.work) is w and w.status==status and not w.revoked and
                              type(exact) is dict and exact.get("status")==status and exact.get("evidence")==evidence)
                        self._read_work_receipt_locked(w.job,w.task,code,fact)
            finally:
                if getattr(w.task,"native_only",False):
                    delegation.close_owned(self.profile,w.task)
                if h._local_reply is w.job.turn:h._local_reply=None
                self.active=None

    def _blocked_message(self,job,proposal):
        kind=proposal.kind if type(proposal) is RootProposal else None
        unknown=job.intent.observed_unknown_goal is not None
        if kind is None and self._root_diagnostic=="model_proposal_visual_unavailable" and job.intent.visual_state=="blocked":
            return "电脑操作能力已配置，但先前操作结果或输入释放尚待核对。本轮没有读取屏幕或执行新操作。普通交流仍可继续。"
        if kind=="visual":
            if self._root_diagnostic=="native_scope_unavailable":return "当前电脑操作的真实本机授权或输入资源尚未核实，没有继续操作。"
            if self._root_diagnostic=="visual_replay_denied":return "这与先前结果未知的电脑操作相同。请先核对旧结果，我不会自动重放。"
            if self._root_diagnostic=="visual_recovery_changed":return "旧操作结果仍未知；本次物理释放或新权限核对未通过，没有执行新的电脑操作。"
            if unknown and not self._original_native() and job.intent.visual_state not in ("recoverable","recoverable_no_submit"):return "前一项操作的结果尚待核对；电脑操作能力已配置，但没有执行新的电脑操作。普通交流仍可继续。"
            if not self._available_capability("visual"):return "当前电脑操作能力尚不可用，没有读取屏幕或操作电脑。"
        elif kind in ("delegate","continue","independent") and unknown:
            return "前一项工作结果仍待核对，没有重新派发；你可以继续普通交流或查询状态。"
        elif kind=="web_lookup" and not self._available_capability("web"):
            return "当前公开查询能力不可用，没有联网发送本次查询。"
        return {
            "model_not_admitted":"本轮独立模型请求未获受理，没有提交工作。可查看当前官方模型连接。",
            "model_unknown":"本轮独立模型没有返回可核实的完整结果，没有派发工作。",
            "model_invalid_receipt":"没有收到可核实的独立模型回执，没有派发工作。",
            "model_invalid_proposal":"模型返回的答复或任务格式未通过核对，没有派发工作。",
            "model_proposal_json":"这次我没能形成可靠的答复或执行目标，还没有开始新操作。",
            "model_proposal_duplicate_fields":"这次对任务的理解出现了冲突，还没有开始新操作。",
            "model_proposal_shape":"这次我没能确定一个完整的回复或任务，还没有开始新操作。",
            "model_proposal_kind":"这次我没能找到可执行的方式，还没有开始新操作。",
            "model_proposal_fields":"这次我没有形成完整的执行目标，还没有开始。",
            "model_proposal_value":"这次我没能确定任务细节，还没有开始新操作。",
            "model_proposal_visual_unavailable":"目前还不能开始操作电脑，本轮没有查看屏幕或输入。",
            "model_proposal_web_unavailable":"这次没能开始联网查询。",
            "model_proposal_web_query":"这次没能确定要查的内容，还没有联网查询。",
            "model_proposal_schedule_unavailable":"目前还不能创建这个计划。",
            "model_proposal_schedule_value":"这次还没能确定计划的时间或目标，没有创建计划。",
            "model_proposal_task_context":"目前不能继续那项任务，我没有重发旧操作。",
            "model_proposal_target":"这次我没能确认要继续的哪项任务，尚未执行。",
            "model_proposal_repair_context_window":"这次内容超出了当前模型能处理的范围，还没有执行新任务。",
            "model_proposal_memory_literal":"这次没能确认你要记住或查询的内容，没有读写记忆。",
            "model_provider_auth":"原官方模型服务未能通过认证，没有派发任务。",
            "model_provider_quota":"原官方模型服务返回实际配额不足，没有派发任务。",
            "model_provider_rate_limit":"原官方模型服务返回请求过多，没有派发任务。",
            "model_provider_transport":"原官方模型连接未能完整返回，没有派发任务。",
            "model_provider_refusal":"原官方模型拒绝了本次请求，没有派发任务。",
            "model_provider_configuration":"当前官方模型配置无法受理本次调用。",
            "model_provider_empty":"原官方模型没有返回正文，没有派发任务。",
            "model_provider_prepare_failed":"原官方模型未能准备好本次调用，没有发出任务。",
            "model_provider_stream_failed":"原官方模型未能完整返回本次结果，没有派发任务。",
            "local_task_cas_denied":"任务档案的当前归属未能核实，本次工作没有派出。",
            "readonly_receipt_denied":"本次公开查询的本机回执未能建立，未联网查询。",
            "capability_receipt_denied":"任务回执未能建立，没有执行。",
            "current_changed":"本轮任务或上下文已变化，没有继续派发。",
        }.get(self._root_diagnostic,"本轮未取得可核实答复或执行授权，没有继续派发。")

    def _run(self,job):
        proposal=None;work=None;schedule_approval=None;capacity_issue=None;model_status="model_invalid_receipt"
        try:
            with self.host.lock:
                if not self._current_locked(job):return
                job.turn.send_admitted=True
            if job.original_direct is not None:
                proposal=RootProposal(job.intent,"visual",goal=job.intent.text,original_direct=job.original_direct)
                model_status="original_instant_direct"
            else:
                result=self.model.run(job.intent,lambda:self._current(job))
                if type(result) is dict and result.get("kind")=="root-model-text" and result.get("status") in (
                    "completed","unknown","not_admitted","context_window","provider_context_window","provider_output_cap","provider_auth","provider_quota","provider_rate_limit","provider_transport","provider_refusal","provider_configuration","provider_empty","provider_prepare_failed","provider_stream_failed",*ROOT_PROPOSAL_FAILURES):
                    model_status="model_"+result["status"]
                if type(result) is dict and set(result)=={"kind","status"} and result["kind"]=="root-model-text" and result["status"] in ("context_window","provider_context_window","provider_output_cap"):
                    capacity_issue=result["status"]
                if (type(result) is dict and set(result)=={"kind","status","text"}
                        and result["kind"]=="root-model-text" and result["status"]=="completed"):
                    proposal,reason=job.intent.parse_diagnosed(result["text"])
                    if proposal is None:model_status="model_"+reason if reason in ROOT_PROPOSAL_FAILURES else "model_invalid_proposal"
            if not job.intent.voice_partial and job.detached_backend is None and type(proposal) is RootProposal and proposal.kind=="schedule" and self.schedule is not None:
                schedule_approval=self.schedule.review(job,proposal)
        except Exception:
            proposal=None
        finally:
            h=self.host
            with h.lock:
                if self.active is not job:return
                try:
                    original_portal=(type(proposal) is RootProposal and proposal.origin is job.intent
                        and proposal.kind=="visual" and self._original_portal_only() and job.detached_backend is None)
                    if not (self._portal_turn_current_locked(job) if original_portal else self._current_locked(job)):
                        if h._local_reply is job.turn and not h._closing:
                            if job.intent.voice_partial:h.phase="idle";h.detail="";h._reply_source=None
                            else:h.phase="done";h.detail="本轮已撤回或上下文已变更。";h._reply_source="local_chat_cancelled"
                        return
                    self._root_diagnostic=model_status
                    if job.intent.voice_partial:
                        # Only the original computer-assistance route acts
                        # early. An ordinary reply, DSH, web, memory, schedule
                        # or invalid candidate waits for the same hard seal.
                        if not (type(proposal) is RootProposal and proposal.origin is job.intent and proposal.kind=="visual"
                                and job.detached_backend is None and callable(getattr(self.visual,"uses_original_freefall",None))
                                and self.visual.uses_original_freefall()):
                            h.phase="idle";h.detail="";h._reply_source=None
                            return
                    if job.detached_backend is not None:
                        self._handle_detached_locked(job,proposal);return
                    if type(proposal) is RootProposal and proposal.origin is job.intent:
                        self._root_diagnostic="proposal_"+proposal.kind
                        if proposal.kind in ("reply","clarify") and self._publish_locked(job,proposal):
                            h.phase="done";h.detail=proposal.message
                            h._reply_source="local_chat" if proposal.kind=="reply" else "local_clarification"
                            self._last_reply=(job.turn.id,proposal.kind,proposal.message,h._reply_source)
                            self._read_clarification_locked(job,proposal)
                            self._root_diagnostic="reply_published"
                            return
                        from .root_memory import KINDS as MEMORY_KINDS
                        if proposal.kind in MEMORY_KINDS:
                            result=self.memory.finish_locked(job,proposal)
                            h.phase="error" if result.status=="error" else "done"
                            h.detail=result.message
                            h._reply_source=("local_validation_rejection" if result.status=="error" else
                                             "local_clarification" if result.status=="clarify" else "local_chat")
                            self._last_reply=(job.turn.id,"blocked" if result.status=="error" else result.status,result.message,h._reply_source)
                            self.memory.publish_locked(job,result)
                            return
                        if proposal.kind in ("schedule","stop_schedule") and self.schedule is not None:
                            message=self.schedule.finish_locked(job,proposal,schedule_approval)
                            if message is None and proposal.kind=="schedule" and schedule_approval is None:
                                message="长期任务未获得本次确认，没有创建。"
                                if not self._publish_locked(job,RootProposal(job.intent,"reply",message=message)):message=None
                            if message is not None:
                                h.phase="done";h.detail=message;h._reply_source="local_chat"
                                self._last_reply=(job.turn.id,"reply",message,h._reply_source)
                                return
                        if self._parallel_proposal_locked(job,proposal):return
                        if proposal.kind in ("delegate","continue","independent") and self._delegate_locked(job,proposal):
                            return
                        if proposal.kind in ("web_lookup","visual"):
                            work=self._begin_work_locked(job,proposal)
                    if work is None:
                        if job.intent.voice_partial:
                            h.phase="idle";h.detail="";h._reply_source=None
                            return
                        self._publish_blocked_locked(job,{"context_window":"当前所选模型的上下文不足以容纳本轮完整输入；原历史仍在本机，没有发送模型请求。",
                             "provider_context_window":"当前官方模型返回上下文容量不足；原历史仍在本机，不自动重复请求。",
                             "provider_output_cap":"当前官方模型达到其实际输出上限，未取得完整答复或任务提议。",
                             }.get(capacity_issue,self._blocked_message(job,proposal)))
                except Exception:
                    if job.intent.voice_partial:h.phase="idle";h.detail="";h._reply_source=None
                    else:self._publish_blocked_locked(job,"本轮未取得核实回执，没有自动重试。")
                finally:
                    if work is None:
                        if h._local_reply is job.turn:h._local_reply=None
                        self.active=None
            if work is not None:self._perform_work(work)
