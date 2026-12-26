"""Explicit two-slot official Desktop companion preparation.

One original Host/ball and one already paired official process; separate
one-use text and voice links. The first known terminal receipt, not a UI
flag, permits a second slot. This module does not start the official App,
install a bridge, issue a real request, or mint microphone approval.
"""
from dataclasses import dataclass
import os,re,threading,time
from desktop.assistant import delegation
from desktop.assistant.official_desktop_link import OfficialDesktopLink,_mac,_json,_kept_dir
from desktop.assistant.ordinary_audio_consent import OrdinaryAudioApproval
from desktop.qa.native_official_companion_text import CompanionHost
from desktop.qa.native_ordinary_direct_audio import prepare_direct_audio_session

_PAIR=re.compile(r"kouwen-dsh-[a-f0-9]{32}\Z")
_EPOCH=re.compile(r"[a-f0-9]{32}\Z")

@dataclass(frozen=True,slots=True,eq=False,repr=False)
class _TextCompletion:
    host:object
    task:object
    receipt:object
    epoch:str


class JointCompanionHost(CompanionHost):
    """Narrow ordered text then voice preparation, not P8 same-root revise."""
    def __init__(self,profile,*,text_link,voice_link,epoch,batch_deadline=None,memory_selected=None,**kwargs):
        if (type(text_link) is not OfficialDesktopLink or type(voice_link) is not OfficialDesktopLink
                or text_link is voice_link or text_link.process is not voice_link.process
                or text_link.root.parent!=voice_link.root.parent or text_link.root==voice_link.root
                or not _PAIR.fullmatch(text_link.root.name) or not _PAIR.fullmatch(voice_link.root.name)
                or text_link.secret==voice_link.secret or text_link.voice_preview or not voice_link.voice_preview
                or text_link.is_loopback_fixture is not voice_link.is_loopback_fixture
                or not text_link.can_accept() or voice_link.used or voice_link._cancel.is_set()
                or not isinstance(epoch,str) or not _EPOCH.fullmatch(epoch)):
            raise ValueError("two exact independent original one-use links required")
        super().__init__(profile,dsh=text_link,dsh_text_only=True,plain_keyboard=True,**kwargs)
        self._joint_text=text_link
        self._joint_voice=voice_link
        if batch_deadline is None:
            if not text_link.is_loopback_fixture:raise ValueError("explicit real joint deadline required")
            batch_deadline=time.monotonic()+240
        if type(batch_deadline) not in (int,float) or not 0<batch_deadline-time.monotonic()<=300:
            raise ValueError("bounded explicit joint deadline required")
        self._joint_epoch=epoch
        self._joint_deadline=batch_deadline
        self._joint_marker=False
        self._joint_phase="text"
        self._joint_completion=None
        self._joint_reason=None
        self._joint_memory=None;self._joint_memory_worker=None
        if memory_selected is not None:
            if memory_selected.assistant is not profile or memory_selected.current() is not True:
                raise ValueError("exact same selected original archive required")
            from desktop.assistant.official_joint_memory import JointMemoryCommand
            self._joint_memory=JointMemoryCommand(text_link,epoch,batch_deadline,memory_selected)

    def _joint_memory_current(self, ticket):
        # Keep the original Host-local owner/veto/current identity while
        # the official local command may be committing to the same SQLite.
        # Do not compete with that writer from the polling socket reader.
        with self.lock:
            p=ticket.proof;memory=self._joint_memory
            return (memory is not None and memory.ticket is ticket and self._joint_marker and
                    self._joint_phase=="text" and not self._closing and not self._dsh_paused and
                    p is self._joint_completion and self._dsh_task is p.task and self._dsh_completed is p.task and
                    self.phase=="done" and self._task_matches(p.task) and
                    self._joint_text.owns_accepted_session(p.receipt) and time.monotonic()<self._joint_deadline)

    def _run_joint_memory(self,ticket):
        memory=self._joint_memory
        result=memory.exchange(ticket,lambda:self._joint_memory_current(ticket))
        with self.lock:
            if memory.ticket is not ticket:return
            # Revalidate original durable ownership after the real command
            # terminal before opening the next memory/voice slot.
            if not self._joint_memory_current(ticket) or self._known_text_locked() is not ticket.proof:result="unknown"
            memory.settle(ticket,result)
            if result!="completed" and not self._closing:self.close_remaining("memory_unconfirmed")

    def _known_text_locked(self):
        link=self._joint_text
        task=self._dsh_task
        receipt=link._accepted_session
        if (self._joint_phase!="text" or self._closing or time.monotonic()>=self._joint_deadline or self.dsh is not link
                or self._continuous_voice is not None or self._local_reply is not None
                or task is None or self._dsh_completed is not task or self._dsh_paused
                or self.phase!="done" or self._reply_source!="dsh_text_reply"
                or not self._task_matches(task) or not delegation.current(self.assistant,task)
                or not link.used or link.model_posts!=1 or not link._cancel.is_set()
                or not link.owns_accepted_session(receipt) or receipt.session_id!=link.session_id
                or (receipt.task_id,receipt.revision)!=(task.task_id,task.revision)
                or receipt.observation is None or receipt.observation is not self._task_history_ticket):
            return None
        if self._joint_completion is None:
            self._joint_completion=_TextCompletion(self,task,receipt,self._joint_epoch)
        proof=self._joint_completion
        return proof if proof.task is task and proof.receipt is receipt else None

    def text_completion(self):
        # Private trusted supervisor only; the renderer cannot get IDs or proof.
        with self.lock:return self._known_text_locked()

    def second_slot_handoff(self,proof):
        """Signed activation description, not a grant to record or submit.

        A real official joint carrier must verify this against its own exact
        first task + idle state before loading the second P7 lane. No secret
        leaves the private local pair. This method does not call a provider.
        """
        with self.lock:
            if type(proof) is not _TextCompletion or self._known_text_locked() is not proof:return None
            r=proof.receipt
            body={"kind":"kouwen-joint-text-complete-v1","epoch":proof.epoch,
                  "textPair":self._joint_text.root.name,"voicePair":self._joint_voice.root.name,
                  "taskId":r.task_id,"revision":r.revision,"requestId":r.request_id,"sessionId":r.session_id}
            body["proof"]=_mac(self._joint_text.secret,list(body.values()))
            return body

    def publish_second_slot_handoff(self,proof):
        """One private, official-carrier-readable marker after exact reply.

        Same original private root/secret. No renderer command, no global
        state or actual request; a missing/malformed marker cannot open voice.
        """
        with self.lock:
            marker=self.second_slot_handoff(proof)
            root=self._joint_text.root
            if marker is None or self._joint_marker or not _kept_dir(root):return False
            path=root/"joint-handoff.json";temporary=root/"joint-handoff.tmp"
            try:
                if path.exists() or path.is_symlink():raise ValueError("already consumed")
                fd=os.open(temporary,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
                with os.fdopen(fd,"wb") as stream:
                    stream.write(_json(marker));stream.flush();os.fsync(stream.fileno())
                os.replace(temporary,path)
                self._joint_marker=True
                return True
            except (OSError,ValueError):
                self._joint_phase="closed";self._joint_reason="handoff_unknown"
                self._joint_voice.reset();return False

    def activate_voice(self,proof,approval,owner):
        """Require actual signed official provider ready and separately minted
        original native voice consent, then bind the very same Host/source.
        No microphone opens here; the original user mic command still owns it.
        """
        second=self._joint_voice
        if self._joint_memory is not None and self._joint_memory.state!="complete":return None
        if (type(proof) is not _TextCompletion or type(owner) is not object
                or type(approval) is not OrdinaryAudioApproval
                or approval.real is second.is_loopback_fixture
                or approval.desktop_current(owner,second) is not True):
            return None
        with self.lock:
            if self._known_text_locked() is not proof or not self._joint_marker:return None
        if second.wait_voice_provider(timeout=1.) is not True:return None
        with self.lock:
            if self._known_text_locked() is not proof or not self._joint_marker or approval.desktop_current(owner,second) is not True:
                return None
            # The existing continuous source only accepts a fresh original
            # task slot. Retire *known completed* local delegation exactly
            # once before selecting the next link; the actual completed reply
            # remains in original task history and the official Session.
            task=proof.task
            if delegation.revoke(self.assistant,task) is not True:
                self._dsh_paused=True;self._dsh_unknown_stop=task
                self._joint_phase="closed";self._joint_reason="handoff_unknown"
                approval.revoke(owner);self._joint_text.reset();second.reset()
                return None
            self._dsh_detach_locked()
            self._reset_dsh_task(task)
            self._dsh_task=self._dsh_profile=self._dsh_completed=None
            self._dsh_speech=self._dsh_taken=None
            self._dsh_paused=False;self._dsh_unknown_stop=None
            self.dsh=second
            self._plain_keyboard=False
            self._joint_phase="voice"
            # Same already paired canonical App/profile; never a new user
            # profile or second workbench. Source is bound before UI mic opens.
            if self._official_nav_profile is not None:
                self._official_nav_launch=(second,second.process,self._official_nav_profile)
            try:
                bound=prepare_direct_audio_session(self,approval,owner)
                # The known first result remains in the real history/brief;
                # the fresh authorised voice source is now actually idle.
                # Never project the retired first task as a second completion.
                self.phase,self.detail="idle","待命"
                return bound
            except Exception:
                self._joint_phase="closed";self._joint_reason="voice_binding_failed"
                approval.revoke(owner);self._joint_text.reset();second.reset()
                return None

    def snapshot(self,*,native=False):
        result=super().snapshot(native=native)
        with self.lock:
            phase=self._joint_phase
            expired=time.monotonic()>=self._joint_deadline
            text_available=(phase=="text" and self._joint_text.can_accept()
                            and not self._closing and not expired)
            voice=result.get("voice")
            # Revalidate, but never splice a new source into a snapshot
            # taken before the slot transition. Both observations must
            # agree on the current unopened source before showing open.
            current_voice=(self._continuous_voice.capture_view()
                           if phase=="voice" and self._continuous_voice is not None else None)
            allowed=(phase=="voice" and not self._closing and not expired
                     and isinstance(voice,dict) and isinstance(current_voice,dict)
                     and voice.get("captureOpenAllowed") is True
                     and current_voice.get("captureOpenAllowed") is True
                     and voice.get("captureRevision")==current_voice.get("captureRevision"))
            if expired or self._closing:voice_state="closed"
            elif phase=="closed":voice_state="closed"
            elif phase=="text":voice_state="waiting_voice" if self._joint_marker else "waiting_text"
            elif allowed:voice_state="ready"
            elif isinstance(voice,dict) and isinstance(current_voice,dict) and voice.get("active") is True and current_voice.get("active") is True:voice_state="active"
            else:voice_state="closed"
            result["officialJointPreview"]={"phase":phase,"reason":self._joint_reason or ("expired" if expired else None),
                "textAvailable":text_available,"voiceAvailable":allowed,"voiceState":voice_state}
            result["officialTextPreview"]={"available":text_available}
            if self._joint_memory is not None:
                proof=(self._known_text_locked() if self._joint_marker and self._joint_memory.state in
                       ("waiting_owner","ready_remember","ready_find") else None)
                result["officialJointMemory"]=self._joint_memory.observe(proof)
        return result

    def command(self,payload):
        if not isinstance(payload,dict):return False
        with self.lock:
            kind=payload.get("kind")
            if kind in ("text","voice_capture","joint_memory") and time.monotonic()>=self._joint_deadline:
                self._joint_phase="closed";self._joint_reason="expired"
                if self._joint_memory is not None:self._joint_memory.cancel()
                self._joint_text.reset();self._joint_voice.reset()
                return False
            if kind=="joint_memory":
                memory=self._joint_memory
                if memory is None or set(payload)!={"kind","text"} or not self._joint_marker:return False
                proof=self._known_text_locked()
                if not memory.observe(proof)["available"]:return False
                try:ticket=memory.reserve(proof,payload.get("text"))
                except (ValueError,TypeError):return False
                if ticket is None:return False
                worker=threading.Thread(target=self._run_joint_memory,args=(ticket,),daemon=True,name="kw-joint-memory")
                self._joint_memory_worker=worker;worker.start()
                return True
            if kind=="voice_capture" and self._joint_phase!="voice":return False
            if kind=="text" and self._joint_phase!="text":return False
            if kind=="dsh_stop":
                task=self._dsh_task
                if (task is not None and set(payload)=={"kind","taskId","revision"}
                        and payload.get("taskId")==task.task_id and type(payload.get("revision")) is int
                        and payload["revision"]==task.revision):
                    # A real local Stop must close both remaining slots, even
                    # if the former official effect is unknown. Do not retry.
                    self._joint_phase="closed";self._joint_reason="stopped"
                    if self._joint_memory is not None:self._joint_memory.cancel()
                    self._joint_text.reset();self._joint_voice.reset()
                    stopped=super().command(payload)
                    if stopped is not True and self._dsh_task is task and self._dsh_paused:
                        self._dsh_unknown_stop=task
                    return stopped
            if kind=="text":return super().command(payload)
        # Existing voice command explicitly does not keep Host.lock over
        # asynchronous device startup. A concurrent close/Stop has already
        # reset the link / withdrawn the exact voice approval.
        return super().command(payload)

    def close_remaining(self,reason):
        """Permanent local batch veto, keeping existing replies/workbench."""
        if reason not in ("expired","first_unconfirmed","voice_declined","voice_unavailable","memory_unconfirmed","closed"):
            raise ValueError("fixed joint retirement reason required")
        with self.lock:
            self._joint_phase="closed";self._joint_reason=reason
            if self._joint_memory is not None:self._joint_memory.cancel()
            self._joint_text.reset();self._joint_voice.reset()
            session=self._continuous_voice
        if session is not None:session.withdraw()

    def begin_shutdown(self,*,wait_for_voice=False):
        with self.lock:
            self._joint_phase="closed"
            if self._joint_reason is None:self._joint_reason="closed"
            if self._joint_memory is not None:self._joint_memory.cancel()
        try:return super().begin_shutdown(wait_for_voice=wait_for_voice)
        finally:
            self._joint_text.reset();self._joint_voice.reset()
            worker=self._joint_memory_worker
            if worker is not None and worker is not threading.current_thread():worker.join(2.)
