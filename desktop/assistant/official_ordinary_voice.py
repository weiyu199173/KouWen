"""The ordinary Host's repeatable native direct speech lane.

Uses the original signed official ASR WAV channel; no Key, HTTP provider,
raw recording, separate DSH, task authority or fabricated acoustic wake.
Native permission and pairing are supplied only by the trusted launcher.
"""
from collections import deque
from dataclasses import dataclass,field
from pathlib import Path
import hashlib,hmac,os,secrets,socket,stat,threading,time,unicodedata

from .official_desktop_link import _Lines,_json,_mac,_kept_dir
from .official_desktop_speech import _wav,_SPEECH_FIELDS
from .official_ordinary_link import OfficialOrdinaryLink
from desktop.voice.continuous import ORDINARY_FINAL_DEFERRED,ContinuousSpeechSource,_Final
from desktop.voice.ordinary_live import OrdinaryMicLease,ORDINARY_CLOUD_MAX_FRAMES

def _identity(path):
    try:
        s=path.lstat()
        return s.st_dev,s.st_ino,s.st_mode
    except OSError:return None

def _remove_owned(path,identity):
    if identity is not None and _identity(path)==identity:
        path.unlink(missing_ok=True)

def _reference(g,goal_hash):
    return {k:g[k] for k in ("epoch","ordinal","nonce","requestId")}|{"goalHash":goal_hash}

@dataclass(frozen=True,eq=False,slots=True,repr=False)
class OrdinaryVoiceReceipt:
    controller:object=field(repr=False)
    source:object=field(repr=False)
    token:object=field(repr=False)
    generation:int
    epoch:int
    ordinal:int
    nonce:str=field(repr=False)
    request_id:str=field(repr=False)
    goal_hash:str=field(repr=False)
    text:str=field(repr=False)
    @property
    def link(self):return self.controller.link
    @property
    def reference(self):
        return dict(epoch=self.generation*2**20+self.epoch,ordinal=self.ordinal,
                    nonce=self.nonce,requestId=self.request_id,goalHash=self.goal_hash)
    def current(self):return self.controller.receipt_current(self)
    def claim(self):return self.controller.claim(self)


@dataclass(frozen=True,eq=False,slots=True,repr=False)
class OriginalVoiceIntentReceipt:
    """Authenticated original complete-intent judgment, not a VAD final."""
    controller:object=field(repr=False)
    source:object=field(repr=False)
    token:object=field(repr=False)
    generation:int
    epoch:int
    ordinal:int
    nonce:str=field(repr=False)
    request_id:str=field(repr=False)
    goal_hash:str=field(repr=False)
    text:str=field(repr=False)
    decision:object=field(repr=False)
    @property
    def link(self):return self.controller.link
    @property
    def reference(self):
        return dict(epoch=self.generation*2**20+self.epoch,ordinal=self.ordinal,
                    nonce=self.nonce,requestId=self.request_id,goalHash=self.goal_hash)
    def current(self):return self.controller.provisional_current(self)
    def claim(self):return self.controller.claim_provisional(self)
    @property
    def admission(self):return self.controller.provisional_admission(self)


@dataclass(frozen=True,eq=False,slots=True,repr=False)
class _OrdinaryPreview:
    source:object
    job:object
    audio_hash:str
    attempted:bool
    grant:dict|None=field(repr=False)
    text:str|None=field(repr=False)


class OrdinaryVoiceController:
    def __init__(self,link,*,submit_voice,owner_current,native_consent=None,click_to_authorize=False,original_freefall_asr=False,original_freefall_early="auto",submit_provisional=None,finish_provisional=None):
        # Production native click mode configures availability only. A private
        # native activation (never /api/command) grants the current capture.
        # The older explicit-consent fixture lane remains unchanged.
        if (type(link) is not OfficialOrdinaryLink or not all(map(callable,(submit_voice,owner_current)))
                or type(click_to_authorize) is not bool or type(original_freefall_asr) is not bool
                or any(x is not None for x in (submit_provisional,finish_provisional)) and (original_freefall_early!="on" or not all(map(callable,(submit_provisional,finish_provisional))))
                or original_freefall_early not in ("auto","on","off") or not original_freefall_asr and original_freefall_early!="auto"
                or (native_consent is not None if click_to_authorize else not callable(native_consent))):
            raise ValueError("actual ordinary pairing and trusted permission required")
        self.link=link
        self._original_freefall_asr=original_freefall_asr
        self._original_freefall_early=original_freefall_early
        self._original_worker=None
        self._submit_provisional=submit_provisional;self._finish_provisional=finish_provisional
        self._intent_receipt=None;self._intent_claimed=False;self._intent_final=None;self._intent_status=None
        if original_freefall_asr:
            # This entry is selected only after the launcher's explicit
            # original source/dependency verification. No fallback to the
            # old provider path if that actual runtime is missing.
            from freefall.audio.stt import DeepSeekTranscription
            from .freefall_signed_speech import transcribe_original_signed_speech
        self._submit,self._owner_current,self._consent=submit_voice,owner_current,native_consent
        self._native_activation=object() if click_to_authorize else None
        self._owner=object();self._lock=threading.RLock()
        self._source=self._lease=self._receipt=None
        self._claimed=False;self._closed=False;self._revision=1
        self._generation=0;self._stage="off";self._preview_result=None;self._preview_job=None;self._seal_identity=None;self._speech_progress="listening";self._speech_issue=None;self._wire_stage=None
        self._listener=self._peer=None
        self._self_output=None
        self._diagnostic_history=deque(maxlen=48);self._diagnostic_last=None
        self._diagnostic_at=time.monotonic()

    def _pair_current(self):
        try:return self._owner_current() is True and self.link.available()
        except Exception:return False

    def _provider_ready(self):
        # Existing authentic readiness, never device permission.
        return self._status_ready("speech-provider-status.json","speech-provider-status","kouwen-speech-provider-status-v1")

    def _preview_ready(self):
        # Separate new ordinary installed peer, not a fallback on old P7.
        return self._status_ready("speech-preview-status.json","speech-preview-status","kouwen-speech-preview-status-v1")

    def _status_ready(self,name,kind,domain):
        path=self.link.root/name
        try:
            import json
            from .official_desktop_link import _pairs
            fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
            try:
                st=os.fstat(fd)
                if (not stat.S_ISREG(st.st_mode) or st.st_uid!=os.getuid() or st.st_nlink!=1
                        or stat.S_IMODE(st.st_mode)!=0o600 or not 0<st.st_size<=512):return False
                raw=os.read(fd,513)
                if len(raw)!=st.st_size:return False
                x=json.loads(raw,object_pairs_hook=_pairs)
                return x=={"kind":kind,"ready":True,"proof":_mac(self.link.secret,[domain,True])}
            finally:os.close(fd)
        except (OSError,ValueError,TypeError):return False

    def _source_selected(self,source):
        with self._lock:
            return (not self._closed and self._source is source and self._lease is not None
                    and not self._lease.is_set())

    def _ready_to_capture(self):
        # This is readiness, not an active lease or permission to open audio.
        try:return self._pair_current() and self._provider_ready() and (self._original_freefall_early!="on" or self._preview_ready()) and (
            self._native_activation is not None or self._consent() is True)
        except Exception:return False

    def native_open_action(self):
        # Only the own-window native bridge obtains this non-serialized
        # closure. The HTTP command cannot supply the private activation.
        token=self._native_activation
        return (lambda revision:self.request_capture(True,revision,_native=token)) if token is not None else None

    def capture_view(self):
        with self._lock:
            source,lease,stage,rev=self._source,self._lease,self._stage,self._revision
            progress,issue,wire=self._speech_progress,self._speech_issue,self._wire_stage
            preview,preview_job=self._preview_result,self._preview_job
            output=self._self_output
        preview_current=(source is not None and preview_job is not None and source.ordinary_preview_current(preview_job))
        partial=(preview.text if source is not None and type(preview) is _OrdinaryPreview and preview.source is source
                 and source.ordinary_preview_current(preview.job) and progress not in ("transcribing","waiting_host") else None)
        d=source.diagnostic_view() if source is not None else None
        if source is not None and lease.is_set():
            off=source.release_known is True and source.join(0)
            stage="off" if off else "release_unknown" if source.release_known is False else "releasing"
        elif source is not None and stage=="instruction":
            if d is not None and d.get("gatePending") is True and output is None and d.get("readerStage")!="self_output_tail":stage="starting"
        ready=self._ready_to_capture()
        active=stage in ("starting","instruction","release_unknown")
        local_state={"off":"off","starting":"calibrating","instruction":"listening","releasing":"releasing",
                     "release_unknown":"release_unknown"}[stage]
        hints={"off":"麦克风已关闭。","calibrating":"正在准备麦克风。",
               "listening":"正在聆听。完整语句会发送到已配置的官方语音服务。",
               "speech":"听到声音，等待说完。","waiting_tail":"等待语句结束。",
               "previewing":"正在临时转写，尚未提交任务。",
               "transcribing":"正在转写这句话。","waiting_host":"已转写，等待叩问接收。",
               "waiting_visual":"已听到你的完整语句，当前电脑任务仍在处理。",
               "asr_unconfirmed":"听到声音，但未取得核实的语音转写，请重说。",
               "host_unaccepted":"已转写，本轮未被叩问接收，请重说或用文字。",
               "too_long":"这段连续语音超过官方普通转写的120秒范围，未提交半句。麦克风继续聆听，停顿后可重新完整表达。",
               "short":"这次声音太短，未提交语句。",
               "source_failed":"麦克风采集已停止，未取得完整结果。可重新点开。",
               "releasing":"正在关闭麦克风。","release_unknown":"麦克风释放尚未核实，不能重新打开。",
               "self_output":"正在朗读，暂停语音识别。","self_output_tail":"朗读结束，等候尾音消失后继续聆听。"}
        if output is not None:
            local_state="self_output"
        elif stage=="instruction":
            if d is not None and d.get("readerStage")=="self_output_tail":local_state="self_output_tail"
            elif progress in ("transcribing","waiting_host","waiting_visual"):local_state=progress
            elif preview_current:local_state="previewing"
            elif issue in ("asr_unconfirmed","host_unaccepted","too_long","short"):local_state=issue
            elif d is not None and d.get("readerStage") in ("speech","waiting_tail"):local_state=d["readerStage"]
        elif stage=="off" and d is not None and d.get("retireReason") in ("capture_failed","frame_stall","decoder_backlog","callback_failed","callback_rejected"):
            local_state="source_failed"
        # Fixed local-only aggregate already computed by the original reader.
        # No audio, transcript, file/provider identifiers, goals, or Key.
        observed={}
        if d is not None:
            for k in ("validFrames","voicedFrames","quietFrames","quietGatePasses","onsets","segments","decodeStarted","decodeAccepted","decodeDeferred","incompleteCount","shortCandidatesSuppressed","selfOutputDiscarded"):
                if type(d.get(k)) is int and d[k]>=0:observed[k]=d[k]
            observed.update(gatePending=d.get("gatePending") is True,decodeActive=d.get("decodeActive") is True,
                            readerStage=d.get("readerStage"),retireReason=d.get("retireReason"),captureFailureKind=d.get("captureFailureKind"))
        self._observe_diagnostic(stage,local_state,rev,observed,wire)
        return dict(available=ready or active or stage=="releasing",active=active,stage=stage,captureRevision=rev,
                    captureOpenAllowed=ready and stage=="off" and output is None,captureOpenReason="ready" if ready and output is None else "unavailable",
                    hint=hints[local_state],ordinaryStage=local_state,
                    ordinaryDiagnostic=dict(observed,wireStage=wire),
                    **({"partial":partial} if type(partial) is str and stage=="instruction" and output is None else {}),
                    **({"nativeClickToAuthorize":True,
                        "scopeHint":"点击开启麦克风，持续到关麦或退出。完整语段及停顿时临时转写（如服务可用，仅在说完后才可提交任务）发至已配置的官方语音服务，继续说话可能再次上传不同的完整语段，因而可能增加计费；服务可能留存。设备初始缓冲可能含点击前声音。关麦阻断后续上传，已送达不可保证撤回；不授权读屏、文件或电脑操作。"}
                       if self._native_activation is not None else {}))

    def _observe_diagnostic(self,stage,local_state,revision,observed,wire):
        # Private, bounded, process-memory-only aggregates. No PCM/text,
        # paths, hashes, provider identifiers or credentials; never a bubble.
        sample=dict(stage=stage,ordinaryStage=local_state,captureRevision=revision,
                    elapsedMs=max(0,int((time.monotonic()-self._diagnostic_at)*1000)),
                    ordinaryDiagnostic=dict(observed,wireStage=wire))
        keys=("readerStage","gatePending","onsets","segments","decodeStarted","decodeAccepted",
              "incompleteCount","shortCandidatesSuppressed","retireReason","captureFailureKind","wireStage")
        def signature(x):
            return (x["stage"],x["ordinaryStage"],x["captureRevision"],
                    *(x["ordinaryDiagnostic"].get(k) for k in keys))
        with self._lock:
            previous=self._diagnostic_last
            if previous is not None and revision<previous["captureRevision"]:return
            if previous is None or signature(previous)!=signature(sample):self._diagnostic_history.append(sample)
            self._diagnostic_last=sample

    def diagnostic_history(self):
        """Trusted local launcher: select no user text, inspect last state events.

        This does not grant mic/Host permissions, open devices, or write logs.
        No new HTTP renderer command or persistent history is provided.
        """
        self.capture_view()
        with self._lock:
            copy=lambda x:dict(x,ordinaryDiagnostic=dict(x["ordinaryDiagnostic"]))
            return dict(events=[copy(x) for x in self._diagnostic_history],current=copy(self._diagnostic_last))

    def request_capture(self,enabled,revision,*,_native=None):
        if type(enabled) is not bool or type(revision) is not int:return False
        if enabled and (self._native_activation is not None and _native is not self._native_activation
                        or not self._ready_to_capture()):return False
        with self._lock:
            if self._closed or revision!=self._revision:return False
            old=self._source
        if enabled and old is not None and not (old.release_known is True and old.join(0)):return False
        with self._lock:
            if self._closed or revision!=self._revision or self._source is not old:return False
            if enabled:
                if self._self_output is not None or self._lease is not None and not self._lease.is_set():return False
                self._generation+=1
                lease=OrdinaryMicLease(self._owner,self._generation,self._transcribe,self._ready_to_capture,
                    preview=self._transcribe_preview if not self._original_freefall_asr and self._native_activation is not None and self._preview_ready() else None,
                    original_segment=self._original_freefall_asr,
                    stream=self._stream_original_early if self._original_freefall_early=="on" else None)
                source=ContinuousSpeechSource(decode=None,ordinary_live=(lease,self._owner),
                    read_mode="ordered_pcm",chat_only=True,diagnostics=True,
                    on_open=lambda token,deadline:self._opened(source,token),
                    on_onset=lambda *args:self._onset(source),
                    on_final=lambda token,ordinal,start,end,receipt:self._final(source,receipt),
                    on_incomplete=lambda token,ordinal,reason:self._incomplete(source,reason),
                    on_retire=lambda *args:self._retired(source))
                self._source,self._lease=source,lease
                self._stage="starting";self._revision+=1;self._receipt=None;self._claimed=False;self._deferred_receipt=None
                self._intent_receipt=None;self._intent_claimed=False;self._intent_final=None;self._intent_status=None
                self._speech_progress="listening";self._speech_issue=None;self._wire_stage=None
                self._preview_result=self._preview_job=None
            else:
                if self._lease is None or self._lease.is_set():return False
                self._lease.revoke(self._owner);self._stage="off";self._revision+=1
                source=old;self._receipt=None;self._deferred_receipt=None;self._preview_result=self._preview_job=None
                self._intent_receipt=None;self._intent_claimed=False;self._intent_final=None;self._intent_status=None
        if enabled:
            if source.start(authorized=True,seconds=None) is not None:return True
            source.stop();return False
        self._cancel_original_worker();self._close_transport();self._clear_seal()
        source.stop("temporary_mute")
        return True

    def _opened(self,source,token):
        if not self._source_selected(source) or not source.attend(token):return False
        with self._lock:
            if not self._source_selected(source):return False
            self._stage="instruction";return True

    def _cancel_original_worker(self,source=None):
        with self._lock:
            worker=self._original_worker
            if worker is not None and source is not None and worker.source is not source:return
            self._original_worker=None
        if worker is not None:worker.cancel()

    def _stream_original_early(self,source,ordinal,epoch,chunks,first):
        from .freefall_early_speech import OriginalEarlyActor
        if self._original_freefall_early!="on":return False
        valid=lambda:source.ordinary_original_current(ordinal,epoch) and self._source_selected(source) and self._pair_current() and self._preview_ready()
        with self._lock:lease=self._lease;worker=self._original_worker
        if not valid() or lease is None or not 0<=epoch<2**20:return False
        if first:
            self._cancel_original_worker()
            intent={}
            if self._submit_provisional is not None:
                from .freefall_speech_intent import decide_original_spoken_intent,decide_signed_original_questions
                intent=dict(intent_current=lambda:valid() and source.ordinary_original_unsealed_current(ordinal,epoch),
                    decide_intent=lambda g,raw,clean,current:decide_original_spoken_intent(self.link,g,raw,clean,current),
                    admit_intent=lambda proof:self._admit_original_intent(source,lease,ordinal,epoch,proof),
                    decide_questions=lambda g,raw,clean,questions,current:decide_signed_original_questions(self.link,g,raw,clean,questions,current),
                    noise_db=getattr(source,'_original_voice_noise_db',None))
            worker=OriginalEarlyActor(source,ordinal,epoch,lease.generation*2**20+epoch,
                current=valid,exchange=self._exchange,
                observe=lambda stage:self._set_wire(source,stage) if valid() else None,**intent)
            with self._lock:
                if self._source is not source or self._lease is not lease or lease.is_set():
                    worker.cancel();return False
                self._original_worker=worker
        if worker is None or worker.source is not source or worker.ordinal!=ordinal or worker.epoch!=epoch:return False
        return worker.feed(chunks)

    def _admit_original_intent(self,source,lease,ordinal,epoch,proof):
        from .freefall_voice_intent import OriginalIntentProof
        from .freefall_speech_intent import OriginalSpeechIntentDecision
        if (type(proof) is not OriginalIntentProof or type(proof.decision) is not OriginalSpeechIntentDecision
                or self._submit_provisional is None or not source.ordinary_original_unsealed_current(ordinal,epoch)):
            return None
        g=proof.grant;goal=hashlib.sha256(proof.raw.encode()).hexdigest()
        if (g.get("epoch")!=lease.generation*2**20+epoch or g.get("ordinal")!=ordinal
                or proof.decision.raw_text_hash!=goal or proof.decision.cleaned_text_hash!=hashlib.sha256(proof.cleaned.encode()).hexdigest()
                or proof.decision.audio_hash!=g.get("audioHash") or proof.decision.epoch!=g["epoch"]
                or proof.decision.ordinal!=ordinal):return None
        r=OriginalVoiceIntentReceipt(self,source,source._token,lease.generation,epoch,ordinal,
            g["nonce"],g["requestId"],goal,proof.raw,proof.decision)
        with self._lock:
            if (self._source is not source or self._lease is not lease or lease.is_set() or self._self_output is not None
                    or self._intent_receipt is not None):return None
            self._intent_receipt=r;self._intent_claimed=False;self._intent_status="routing"
        accepted=False
        try:accepted=self._submit_provisional(r) is True
        except Exception:pass
        with self._lock:
            if self._intent_receipt is r:
                if not self._intent_claimed:
                    if accepted:
                        # Root accepted an asynchronous semantic routing job,
                        # not an admitted visual Task. Keep exact proof only
                        # until its atomic pre-seal claim or the native final.
                        self._intent_status="routing";return r
                    # Explicit refusal before one-use claim: the exact full
                    # final may still take its original regular Root route.
                    self._intent_receipt=None;self._intent_status=None
                else:
                    # Claim may have crossed the original Host acceptance
                    # boundary. Unknown is never a new task permission; the
                    # eventual full seal must reconcile this exact identity.
                    self._intent_status="accepted" if accepted else "unknown"
                    return r
        return None

    def provisional_admission(self,r):
        with self._lock:return self._intent_status if self._intent_receipt is r else None

    def provisional_current(self,r):
        with self._lock:
            same=(type(r) is OriginalVoiceIntentReceipt and r is self._intent_receipt and not self._closed
                  and self._self_output is None and self._lease is not None and not self._lease.is_set())
            claimed=self._intent_claimed
        # Unclaimed semantic routing is only current *before* actual native
        # hard seal. A claimed intent has its own original task reconciliation.
        return same and (r.source.ordinary_original_current(r.ordinal,r.epoch) if claimed else
            r.source.ordinary_original_unsealed_current(r.ordinal,r.epoch)) and self._pair_current()

    def claim_provisional(self,r):
        if type(r) is not OriginalVoiceIntentReceipt or not self._pair_current():return False
        # Atomic with the original VAD final's state transition. No exact
        # pre-seal claim can be minted after the reader commits the seal.
        with r.source._cond:
            if not r.source.ordinary_original_unsealed_current(r.ordinal,r.epoch):return False
            with self._lock:
                if (r is not self._intent_receipt or self._intent_claimed or self._self_output is not None
                        or self._closed or self._source is not r.source or self._lease is None
                        or self._lease.generation!=r.generation or self._lease.is_set()):return False
                self._intent_claimed=True;self._intent_status="accepted";return True

    def _onset(self,source):
        if not self._source_selected(source):return False
        self._cancel_original_worker(source)
        if self._original_freefall_early=="on":self._clear_seal()
        with self._lock:
            if not self._source_selected(source):return False
            # Latest actual utterance supersedes an unadmitted older receipt.
            # Already accepted ordinary Host tasks own their separate Stop.
            self._receipt=None;self._claimed=False;self._preview_result=self._preview_job=None
            self._deferred_receipt=None
            self._intent_receipt=None;self._intent_claimed=False;self._intent_final=None;self._intent_status=None
            self._speech_progress="listening";self._speech_issue=None;self._wire_stage=None
            return True

    def _incomplete(self,source,reason):
        if reason in ("too_long","short","decode_failed"):self._cancel_original_worker(source)
        with self._lock:
            if not self._source_selected(source):return False
            self._speech_progress="listening"
            self._speech_issue={"decode_failed":"asr_unconfirmed","host_rejected":"host_unaccepted",
                                "too_long":"too_long","short":"short"}.get(reason)
            return True

    def _set_wire(self,source,stage):
        with self._lock:
            if self._source_selected(source):self._wire_stage=stage

    def _retired(self,source):
        with self._lock:
            if self._source is not source:return
            if self._lease is not None:self._lease.revoke(self._owner)
            self._receipt=None;self._deferred_receipt=None;self._preview_result=self._preview_job=None
            self._intent_receipt=None;self._intent_claimed=False;self._intent_final=None;self._intent_status=None
            if self._stage!="off":self._stage="off";self._revision+=1
        self._cancel_original_worker(source);self._close_transport();self._clear_seal()

    def _close_transport(self):
        with self._lock:socks=self._listener,self._peer
        for sock in socks:
            if sock is not None:
                try:sock.shutdown(socket.SHUT_RDWR)
                except OSError:pass
                sock.close()

    def _clear_seal(self):
        with self._lock:old=self._seal_identity;self._seal_identity=None
        if old is not None:
            try:_remove_owned(self.link.root/"speech-preview-seal.json",old)
            except OSError:pass

    def _write_preview_seal(self,preview,valid,*,original_final=None):
        # A separate exact locally signed fact of hard endpoint completion.
        # The installed ordinary peer cannot promote/claim an early receipt
        # unless this exists and matches its own actual ASR reply.
        g=preview.grant
        if (g is None or preview.text is None or not valid() or not self._preview_ready()
                or g["expiresAtMs"]<=int(time.time()*1000)):return False
        goal=hashlib.sha256(preview.text.encode()).hexdigest()
        body=dict(kind="speech-preview-seal",nonce=g["nonce"],requestId=g["requestId"],
                  epoch=g["epoch"],ordinal=g["ordinal"],frames=g["frames"],audioHash=g["audioHash"],goalHash=goal)
        if original_final is not None:
            from .freefall_early_speech import OriginalEarlyReceipt
            if (type(original_final) is not OriginalEarlyReceipt or not original_final.early
                    or original_final.grant is not g or original_final.text!=preview.text
                    or original_final.sent_hash!=g["audioHash"] or original_final.sent_frames!=g["frames"]):return False
            body["kind"]="speech-preview-seal-v2"
            body["finalFrames"]=original_final.final_frames
            body["finalAudioHash"]=original_final.final_hash
        domain="kouwen-speech-preview-seal-v1" if original_final is None else "kouwen-speech-preview-seal-v2"
        body["mac"]=_mac(self.link.secret,[domain,*body.values()])
        path=self.link.root/"speech-preview-seal.json"
        self._clear_seal()
        fd=None;ident=None
        try:
            if not _kept_dir(self.link.root) or not valid():return False
            fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
            st=os.fstat(fd);ident=(st.st_dev,st.st_ino,st.st_mode)
            with os.fdopen(fd,"wb") as f:fd=None;f.write(_json(body))
            if not valid():
                _remove_owned(path,ident);return False
            with self._lock:self._seal_identity=ident
            return True
        except (OSError,ValueError,TypeError):
            if fd is not None:os.close(fd)
            if ident is not None:_remove_owned(path,ident)
            return False

    def _transcribe_preview(self,source,job,current):
        if (self._original_freefall_asr or not source.ordinary_preview_current(job) or not self._source_selected(source) or
                not self._pair_current() or not self._preview_ready()):return
        with self._lock:lease=self._lease
        if lease is None or not 0<=job.epoch<2**20:return
        valid=lambda:current() and self._source_selected(source) and self._pair_current() and self._preview_ready()
        scope=lease.generation*2**20+job.epoch;wav=_wav(job);frames=len(job.pcm)//960
        if not 1<=frames<=ORDINARY_CLOUD_MAX_FRAMES or len(job.pcm)!=frames*960 or not valid():return
        with self._lock:
            if self._source is not source or self._lease is not lease or lease.is_set():return
            self._preview_job=job
        digest=hashlib.sha256(wav).hexdigest();attempted=False;g=text=None
        def observe(stage):
            nonlocal attempted
            if stage=="audio_attempted":attempted=True
        try:g,text=self._exchange(scope,job.ordinal,wav,frames,valid,observe=observe,early=True)
        except Exception:pass
        finally:
            result=_OrdinaryPreview(source,job,digest,attempted,g,text)
            # A late result cannot become current again or obtain a task
            # receipt. Remember only the current candidate's disposition.
            still=source.ordinary_preview_current(job)
            with self._lock:
                if self._source is source and self._lease is lease and not lease.is_set() and self._self_output is None and still:
                    self._preview_result=result
                if self._preview_job is job:self._preview_job=None

    def _transcribe(self,source,job,current):
        if (type(job) is not _Final or not source._ordinary_job_current(job)
                or not self._source_selected(source) or not self._pair_current()):return None
        with self._lock:lease=self._lease
        if not 0<=job.epoch<2**20:return None
        valid=lambda:current() and self._source_selected(source) and self._pair_current()
        scope=lease.generation*2**20+job.epoch
        frames=len(job.pcm)//960
        if type(job.pcm) is not bytes or not 1<=frames<=ORDINARY_CLOUD_MAX_FRAMES or len(job.pcm)!=frames*960:return None
        with self._lock:
            if not self._source_selected(source):return None
            self._speech_progress="transcribing";self._wire_stage="waiting_peer"
        wav=_wav(job);digest=hashlib.sha256(wav).hexdigest()
        if self._original_freefall_asr:
            # The original cloud auto/off path sends only the exact VAD seal.
            # Explicit original early-on uses its already running stream
            # actor; no legacy speculative path or fallback on uncertainty.
            try:
                if self._original_freefall_early=="on":
                    with self._lock:worker=self._original_worker
                    if worker is None or worker.source is not source or worker.ordinal!=job.ordinal or worker.epoch!=job.epoch:return None
                    result=worker.finish(job,valid)
                    if result is None or result.final_frames!=frames or result.final_hash!=digest:return None
                    g,text=result.grant,result.text
                    if result.provisional is not None:
                        # The actual decoder owns an already sealed native
                        # job. An asynchronous routing candidate that never
                        # claimed before this seal cannot later claim or
                        # block the same complete input's original final.
                        with self._lock:
                            if result.provisional is not self._intent_receipt:return None
                            if self._intent_claimed:self._intent_final=(job,result.provisional)
                            else:
                                self._intent_receipt=None;self._intent_status=None;self._intent_final=None
                    if result.early:
                        preview=_OrdinaryPreview(source,job,result.sent_hash,True,g,text)
                        if not self._write_preview_seal(preview,valid,original_final=result):return None
                    if not valid():return None
                    with self._lock:
                        if self._original_worker is worker:self._original_worker=None
                    self._set_wire(source,"validated")
                else:
                    from .freefall_signed_speech import transcribe_original_signed_speech
                    g,text=transcribe_original_signed_speech(source,job,scope,wav,frames,valid,self._exchange,
                        lambda stage:self._set_wire(source,stage) if valid() else None)
            except Exception:return None
        else:
            with self._lock:preview=self._preview_result
            if (type(preview) is _OrdinaryPreview and preview.source is source and preview.job.epoch==job.epoch and
                    preview.job.ordinal==job.ordinal and preview.audio_hash==digest and source.ordinary_preview_current(preview.job)):
                if preview.attempted:
                    # A lost/unknown result for the same exact waveform must
                    # not automatically spend a second cloud request.
                    if preview.grant is None or preview.text is None or not self._write_preview_seal(preview,valid):return None
                    g,text=preview.grant,preview.text;self._set_wire(source,"validated")
                else:
                    try:g,text=self._exchange(scope,job.ordinal,wav,frames,valid,observe=lambda stage:self._set_wire(source,stage) if valid() else None)
                    except Exception:return None
            else:
                try:g,text=self._exchange(scope,job.ordinal,wav,frames,valid,observe=lambda stage:self._set_wire(source,stage) if valid() else None)
                except Exception:return None  # no retry or re-upload of this utterance
        if not valid():return None
        ref=_reference(g,hashlib.sha256(text.encode()).hexdigest())
        r=OrdinaryVoiceReceipt(self,source,source._token,lease.generation,job.epoch,job.ordinal,
                               ref["nonce"],ref["requestId"],ref["goalHash"],text)
        with self._lock:
            if self._source is not source or self._lease is not lease or lease.is_set() or self._self_output is not None:return None
            self._receipt=r;self._claimed=False;self._speech_progress="waiting_host";self._preview_result=None
        if r.current():return r
        with self._lock:
            if self._receipt is r:self._receipt=None
        return None

    def receipt_current(self,r):
        with self._lock:
            same=type(r) is OrdinaryVoiceReceipt and r is self._receipt and self._self_output is None and not self._closed and self._lease is not None and not self._lease.is_set()
        # No source or Host callbacks while holding the controller lock.
        return (same and r.source.ordinary_receipt_current(r.token,r.ordinal,r.epoch)
                and self._pair_current())

    def claim(self,r):
        if not self.receipt_current(r):return False
        with self._lock:
            if r is not self._receipt or self._claimed or self._self_output is not None or self._closed or self._lease.is_set():return False
            self._claimed=True;return True

    def _final(self,source,r):
        if type(r) is not OrdinaryVoiceReceipt or r.source is not source or not r.current():return False
        # Original Host admission callback, not a renderer/typed command.
        with self._lock:
            self._deferred_receipt=r
            pending=self._intent_final
            intent=(pending[1] if pending is not None and pending[0].ordinal==r.ordinal and pending[0].epoch==r.epoch
                and pending[1] is self._intent_receipt and self._intent_claimed else None)
        if intent is not None:
            # Exact original already-admitted partial Task has precedence:
            # final input reconciles that Task, not an unrelated new submit.
            outcome=self._finish_provisional(r,intent)
            with self._lock:
                if outcome is not ORDINARY_FINAL_DEFERRED and self._intent_receipt is intent:self._intent_receipt=None;self._intent_claimed=False;self._intent_final=None;self._intent_status=None
        else:outcome=self._submit(r)
        with self._lock:
            if self._source is source and self._receipt is r:
                if outcome is ORDINARY_FINAL_DEFERRED:
                    if getattr(self,"_deferred_receipt",None) is r:self._speech_progress="waiting_visual"
                    return outcome
                self._deferred_receipt=None
                self._speech_progress="listening"
                if outcome is not True:self._speech_issue="host_unaccepted"
        return outcome is True

    def deferred_result(self,r,accepted):
        # Called once by the original Host's private queued-voice worker.
        # A new onset, mic-off or old receipt can never publish stale state.
        with self._lock:
            if (getattr(self,"_deferred_receipt",None) is not r or self._receipt is not r
                    or self._source is not r.source or self._lease is None or self._lease.is_set()):return False
            self._deferred_receipt=None
            if self._intent_final is not None and self._intent_final[0].ordinal==r.ordinal and self._intent_final[0].epoch==r.epoch:
                self._intent_receipt=None;self._intent_claimed=False;self._intent_final=None;self._intent_status=None
            self._speech_progress="listening"
            if accepted is not True:self._speech_issue="host_unaccepted"
        if accepted is True:r.source.ordinary_deferred_accepted(r.token,r.ordinal,r.epoch)
        return True

    def _exchange(self,epoch,ordinal,wav,frames,current,observe=lambda stage:None,*,early=False):
        link=self.link;deadline=time.monotonic()+40.
        g=dict(nonce=secrets.token_hex(32),expiresAtMs=int(time.time()*1000+40000),
               requestId=secrets.token_hex(12),epoch=epoch,ordinal=ordinal,frames=frames,
               audioHash=hashlib.sha256(wav).hexdigest())
        g["mac"]=_mac(link.secret,["kouwen-speech-preview-grant-v1" if early else "kouwen-speech-grant-v1",*(g[k] for k in _SPEECH_FIELDS)])
        if not current() or not _kept_dir(link.root):raise ValueError("Retired speech")
        stem="speech-preview" if early else "speech"
        sp,gp=link.root/(stem+".sock"),link.root/(stem+"-grant.json")
        listener=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM);peer=None;si=gi=None
        try:
            with self._lock:self._listener=listener
            if not current():raise ValueError("Retired speech")
            listener.bind(str(sp));sp.chmod(0o600);si=_identity(sp)
            listener.listen(1);listener.settimeout(.2)
            fd=os.open(gp,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
            try:
                st=os.fstat(fd);gi=(st.st_dev,st.st_ino,st.st_mode)
                with os.fdopen(fd,"wb") as stream:fd=None;stream.write(_json(g))
            finally:
                if fd is not None:os.close(fd)
            while current() and time.monotonic()<deadline:
                try:peer,_=listener.accept();break
                except socket.timeout:continue
            if peer is None:raise RuntimeError("Speech peer unavailable")
            with self._lock:self._peer=peer
            listener.close();peer.settimeout(.2)
            if not current() or not link._same_peer(peer):raise ValueError("Foreign speech peer")
            lines=_Lines(peer,current)
            expected=dict(kind="speech-ready",nonce=g["nonce"],requestId=g["requestId"],protocol="kouwen-speech-v1",
                proof=_mac(link.secret,["kouwen-speech-ready-v1",g["nonce"],g["requestId"],epoch,ordinal,g["audioHash"]]))
            if lines.take(deadline)!=expected or not link._same_peer(peer) or not current():raise ValueError("Speech ready denied")
            # Exactly one send. Partial/unknown transport is never retried.
            observe("audio_attempted")
            peer.sendall(wav);observe("waiting_result");r=lines.take(deadline);text=r.get("text")
            if (set(r)!={"kind","nonce","requestId","frames","audioHash","goalHash","text","proof"}
                    or r["kind"]!="speech-final" or r["nonce"]!=g["nonce"] or r["requestId"]!=g["requestId"]
                    or type(r["frames"]) is not int or r["frames"]!=frames or r["audioHash"]!=g["audioHash"]
                    or type(text) is not str or not text or text!=text.strip()
                    or any(unicodedata.category(x).startswith("C") or x in "\u2028\u2029" for x in text)):
                raise ValueError("Invalid speech receipt")
            goal=hashlib.sha256(text.encode()).hexdigest()
            if (r["goalHash"]!=goal or type(r["proof"]) is not str or not hmac.compare_digest(r["proof"],
                    _mac(link.secret,["kouwen-speech-final-v1",g["nonce"],g["requestId"],g["audioHash"],goal]))
                    or not current()):raise ValueError("Unconfirmed speech receipt")
            observe("validated")
            return g,text
        finally:
            for sock in listener,peer:
                if sock is not None:sock.close()
            with self._lock:
                if self._listener is listener:self._listener=None
                if self._peer is peer:self._peer=None
            _remove_owned(gp,gi);_remove_owned(sp,si)

    def begin_self_output(self):
        """Trusted local player only, exact private gate before first speaker write.

        A mic-off owner stays off. An open authorized original capture keeps
        its source/lease, but old ASR/partial/receipt and all speaker PCM are
        fenced before playback. No AEC or voice barge-in is claimed.
        """
        if not self._pair_current():return None
        gate=object()
        with self._lock:
            if self._closed or self._self_output is not None:return None
            source,lease=self._source,self._lease
            live=source is not None and lease is not None and not lease.is_set()
            self._self_output=(gate,source if live else None,lease if live else None)
            self._receipt=None;self._claimed=False;self._deferred_receipt=None
            self._intent_receipt=None;self._intent_claimed=False;self._intent_final=None;self._intent_status=None
            self._preview_result=self._preview_job=None
            self._speech_progress="listening";self._speech_issue=None;self._wire_stage=None
            old_sockets=(self._listener,self._peer)
        if live and not source.ordinary_begin_self_output(source._token,lease,gate):
            with self._lock:
                if self._self_output is not None and self._self_output[0] is gate:self._self_output=None
            return None
        self._cancel_original_worker();self._clear_seal()
        for sock in old_sockets:
            if sock is not None:
                try:sock.shutdown(socket.SHUT_RDWR)
                except OSError:pass
                sock.close()
        if self.self_output_current(gate):return gate
        self.end_self_output(gate,True)  # no first speaker write happened
        return None

    def self_output_current(self,gate):
        with self._lock:
            same=gate is not None and not self._closed and self._self_output is not None and self._self_output[0] is gate
        return same and self._pair_current()

    def end_self_output(self,gate,known_drained):
        # Unknown player release is not a permission to admit possible echo.
        if known_drained is not True:return False
        with self._lock:
            record=self._self_output
            if gate is None or record is None or record[0] is not gate or self._closed:return False
            _,source,lease=record
            selected=source is not None and self._source is source and self._lease is lease and not lease.is_set()
        if selected and not source.ordinary_end_self_output(source._token,lease,gate):
            # A racing source teardown may make the exact old capture no
            # longer live. It is never automatically reopened.
            with self._lock:
                if self._source is source and self._lease is lease and not lease.is_set():return False
        with self._lock:
            if self._self_output is not record or self._closed:return False
            self._self_output=None
            return True

    def task_stopped(self,task=None,confirmed=True,*,preserve_dialogue=False):
        # Original task Stop and explicit mic-off are independent. The
        # trusted independent RootOwner may keep only its already-authorized
        # live capture, never the old task's input, receipt or effect lease.
        with self._lock:
            source,lease=self._source,self._lease
            self._receipt=None;self._claimed=False;self._deferred_receipt=None;self._preview_result=self._preview_job=None
            self._intent_receipt=None;self._intent_claimed=False;self._intent_final=None;self._intent_status=None
            keep=(preserve_dialogue is True and not self._closed and source is not None and
                  lease is not None and not lease.is_set())
            old_sockets=(self._listener,self._peer)
        self._cancel_original_worker();self._clear_seal()
        if keep and self._pair_current():
            token=source._token
            if token is not None and source.attend(token):
                # Attention epoch has advanced: any old queued/decoding or
                # not yet admitted utterance is retired. Close only the
                # captured old transport, not a successor's new channel.
                for sock in old_sockets:
                    if sock is not None:
                        try:sock.shutdown(socket.SHUT_RDWR)
                        except OSError:pass
                        sock.close()
                with self._lock:
                    if self._source is source and self._lease is lease and not lease.is_set():
                        self._speech_progress="listening";self._speech_issue=None;self._wire_stage=None
                        return
        # Older/unknown owner, source teardown or ordinary legacy Stop:
        # revoke the exact lease as before; no silent reopen.
        with self._lock:
            if self._source is not source or self._lease is not lease:return
            if confirmed is not True and preserve_dialogue is not True:self._closed=True
        if lease is not None:lease.revoke(self._owner)
        self._close_transport()
        if source is not None:source.stop()

    def withdraw(self):
        with self._lock:
            self._closed=True;self._self_output=None;source,lease=self._source,self._lease
            if lease is not None:lease.revoke(self._owner)
            self._receipt=None;self._deferred_receipt=None;self._preview_result=self._preview_job=None
            self._intent_receipt=None;self._intent_claimed=False;self._intent_final=None;self._intent_status=None
        self._cancel_original_worker();self._close_transport();self._clear_seal()
        if source is not None:source.stop()
        return True

    def join(self,timeout=1.):
        with self._lock:source=self._source
        return source is None or source.join(timeout)

    def shutdown_confirmed(self,timeout=1.):
        self.withdraw()
        with self._lock:source=self._source
        return source is None or source.join(timeout) and source.release_known is True
