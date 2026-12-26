"""The ordinary Host's repeatable native direct speech lane.

Uses the original signed official ASR WAV channel; no Key, HTTP provider,
raw recording, separate DSH, task authority or fabricated acoustic wake.
Native permission and pairing are supplied only by the trusted launcher.
"""
from dataclasses import dataclass,field
from pathlib import Path
import hashlib,hmac,os,secrets,socket,stat,threading,time,unicodedata

from .official_desktop_link import _Lines,_json,_mac,_kept_dir
from .official_desktop_speech import _wav,_SPEECH_FIELDS
from .official_ordinary_link import OfficialOrdinaryLink
from desktop.voice.continuous import ContinuousSpeechSource,_Final
from desktop.voice.ordinary_live import OrdinaryMicLease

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


class OrdinaryVoiceController:
    def __init__(self,link,*,submit_voice,owner_current,native_consent=None,click_to_authorize=False):
        # Production native click mode configures availability only. A private
        # native activation (never /api/command) grants the current capture.
        # The older explicit-consent fixture lane remains unchanged.
        if (type(link) is not OfficialOrdinaryLink or not all(map(callable,(submit_voice,owner_current)))
                or type(click_to_authorize) is not bool
                or (native_consent is not None if click_to_authorize else not callable(native_consent))):
            raise ValueError("actual ordinary pairing and trusted permission required")
        self.link=link
        self._submit,self._owner_current,self._consent=submit_voice,owner_current,native_consent
        self._native_activation=object() if click_to_authorize else None
        self._owner=object();self._lock=threading.RLock()
        self._source=self._lease=self._receipt=None
        self._claimed=False;self._closed=False;self._revision=1
        self._generation=0;self._stage="off";self._speech_progress="listening";self._speech_issue=None;self._wire_stage=None
        self._listener=self._peer=None

    def _pair_current(self):
        try:return self._owner_current() is True and self.link.available()
        except Exception:return False

    def _provider_ready(self):
        # Only the existing authentic provider-availability publication.
        # This is config availability, NOT permission to open capture.
        path=self.link.root/"speech-provider-status.json"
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
                return x=={"kind":"speech-provider-status","ready":True,
                    "proof":_mac(self.link.secret,["kouwen-speech-provider-status-v1",True])}
            finally:os.close(fd)
        except (OSError,ValueError,TypeError):return False

    def _source_selected(self,source):
        with self._lock:
            return (not self._closed and self._source is source and self._lease is not None
                    and not self._lease.is_set())

    def _ready_to_capture(self):
        # This is readiness, not an active lease or permission to open audio.
        try:return self._pair_current() and self._provider_ready() and (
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
        d=source.diagnostic_view() if source is not None else None
        if source is not None and lease.is_set():
            off=source.release_known is True and source.join(0)
            stage="off" if off else "release_unknown" if source.release_known is False else "releasing"
        elif source is not None and stage=="instruction":
            if d is not None and d.get("gatePending") is True:stage="starting"
        ready=self._ready_to_capture()
        active=stage in ("starting","instruction","release_unknown")
        local_state={"off":"off","starting":"calibrating","instruction":"listening","releasing":"releasing",
                     "release_unknown":"release_unknown"}[stage]
        hints={"off":"麦克风已关闭。","calibrating":"正在准备麦克风。",
               "listening":"正在聆听。完整语句会发送到已配置的官方语音服务。",
               "speech":"听到声音，等待说完。","waiting_tail":"等待语句结束。",
               "transcribing":"正在转写这句话。","waiting_host":"已转写，等待叩问接收。",
               "asr_unconfirmed":"听到声音，但未取得核实的语音转写，请重说。",
               "host_unaccepted":"已转写，本轮未被叩问接收，请重说或用文字。",
               "too_long":"这段语音超出当前完整段范围，未提交不完整语句。",
               "short":"这次声音太短，未提交语句。",
               "source_failed":"麦克风采集已停止，未取得完整结果。可重新点开。",
               "releasing":"正在关闭麦克风。","release_unknown":"麦克风释放尚未核实，不能重新打开。"}
        if stage=="instruction":
            if progress in ("transcribing","waiting_host"):local_state=progress
            elif issue in ("asr_unconfirmed","host_unaccepted","too_long","short"):local_state=issue
            elif d is not None and d.get("readerStage") in ("speech","waiting_tail"):local_state=d["readerStage"]
        elif stage=="off" and d is not None and d.get("retireReason") in ("capture_failed","frame_stall","decoder_backlog","callback_failed","callback_rejected"):
            local_state="source_failed"
        # Fixed local-only aggregate already computed by the original reader.
        # No audio, transcript, file/provider identifiers, goals, or Key.
        observed={}
        if d is not None:
            for k in ("validFrames","voicedFrames","quietFrames","quietGatePasses","onsets","segments","decodeStarted","decodeAccepted","incompleteCount"):
                if type(d.get(k)) is int and d[k]>=0:observed[k]=d[k]
            observed.update(gatePending=d.get("gatePending") is True,decodeActive=d.get("decodeActive") is True,
                            readerStage=d.get("readerStage"),retireReason=d.get("retireReason"),captureFailureKind=d.get("captureFailureKind"))
        return dict(available=ready or active or stage=="releasing",active=active,stage=stage,captureRevision=rev,
                    captureOpenAllowed=ready and stage=="off",captureOpenReason="ready" if ready else "unavailable",
                    hint=hints[local_state],ordinaryStage=local_state,
                    ordinaryDiagnostic=dict(observed,wireStage=wire),
                    **({"nativeClickToAuthorize":True,
                        "scopeHint":"点击开启麦克风，持续到关闭、停止或退出。完整语段发至已配置的官方语音服务，可能计费及留存；设备初始缓冲可能含点击前声音。关麦阻断后续上传，已送达不可保证撤回；不授权读屏、文件或电脑操作。"}
                       if self._native_activation is not None else {}))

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
                if self._lease is not None and not self._lease.is_set():return False
                self._generation+=1
                lease=OrdinaryMicLease(self._owner,self._generation,self._transcribe,self._ready_to_capture)
                source=ContinuousSpeechSource(decode=None,ordinary_live=(lease,self._owner),
                    read_mode="ordered_pcm",chat_only=True,diagnostics=True,
                    on_open=lambda token,deadline:self._opened(source,token),
                    on_onset=lambda *args:self._onset(source),
                    on_final=lambda token,ordinal,start,end,receipt:self._final(source,receipt),
                    on_incomplete=lambda token,ordinal,reason:self._incomplete(source,reason),
                    on_retire=lambda *args:self._retired(source))
                self._source,self._lease=source,lease
                self._stage="starting";self._revision+=1;self._receipt=None;self._claimed=False
                self._speech_progress="listening";self._speech_issue=None;self._wire_stage=None
            else:
                if self._lease is None or self._lease.is_set():return False
                self._lease.revoke(self._owner);self._stage="off";self._revision+=1
                source=old;self._receipt=None
        if enabled:
            if source.start(authorized=True,seconds=None) is not None:return True
            source.stop();return False
        self._close_transport()
        source.stop("temporary_mute")
        return True

    def _opened(self,source,token):
        if not self._source_selected(source) or not source.attend(token):return False
        with self._lock:
            if not self._source_selected(source):return False
            self._stage="instruction";return True

    def _onset(self,source):
        with self._lock:
            if not self._source_selected(source):return False
            # Latest actual utterance supersedes an unadmitted older receipt.
            # Already accepted ordinary Host tasks own their separate Stop.
            self._receipt=None;self._claimed=False
            self._speech_progress="listening";self._speech_issue=None;self._wire_stage=None
            return True

    def _incomplete(self,source,reason):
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
            self._receipt=None
            if self._stage!="off":self._stage="off";self._revision+=1
        self._close_transport()

    def _close_transport(self):
        with self._lock:socks=self._listener,self._peer
        for sock in socks:
            if sock is not None:
                try:sock.shutdown(socket.SHUT_RDWR)
                except OSError:pass
                sock.close()

    def _transcribe(self,source,job,current):
        if (type(job) is not _Final or not source._ordinary_job_current(job)
                or not self._source_selected(source) or not self._pair_current()):return None
        with self._lock:lease=self._lease
        if not 0<=job.epoch<2**20:return None
        valid=lambda:current() and self._source_selected(source) and self._pair_current()
        scope=lease.generation*2**20+job.epoch
        frames=len(job.pcm)//960
        if type(job.pcm) is not bytes or not 1<=frames<=666 or len(job.pcm)!=frames*960:return None
        with self._lock:
            if not self._source_selected(source):return None
            self._speech_progress="transcribing";self._wire_stage="waiting_peer"
        try:g,text=self._exchange(scope,job.ordinal,_wav(job),frames,valid,
                                  observe=lambda stage:self._set_wire(source,stage) if valid() else None)
        except Exception:return None  # no retry or re-upload of this utterance
        if not valid():return None
        ref=_reference(g,hashlib.sha256(text.encode()).hexdigest())
        r=OrdinaryVoiceReceipt(self,source,source._token,lease.generation,job.epoch,job.ordinal,
                               ref["nonce"],ref["requestId"],ref["goalHash"],text)
        with self._lock:
            if self._source is not source or self._lease is not lease or lease.is_set():return None
            self._receipt=r;self._claimed=False;self._speech_progress="waiting_host"
        if r.current():return r
        with self._lock:
            if self._receipt is r:self._receipt=None
        return None

    def receipt_current(self,r):
        with self._lock:
            same=type(r) is OrdinaryVoiceReceipt and r is self._receipt and not self._closed and self._lease is not None and not self._lease.is_set()
        # No source or Host callbacks while holding the controller lock.
        return (same and r.source.ordinary_receipt_current(r.token,r.ordinal,r.epoch)
                and self._pair_current())

    def claim(self,r):
        if not self.receipt_current(r):return False
        with self._lock:
            if r is not self._receipt or self._claimed or self._closed or self._lease.is_set():return False
            self._claimed=True;return True

    def _final(self,source,r):
        if type(r) is not OrdinaryVoiceReceipt or r.source is not source or not r.current():return False
        # Original Host admission callback, not a renderer/typed command.
        accepted=self._submit(r) is True
        with self._lock:
            if self._source is source and self._receipt is r:
                self._speech_progress="listening"
                if not accepted:self._speech_issue="host_unaccepted"
        return accepted

    def _exchange(self,epoch,ordinal,wav,frames,current,observe=lambda stage:None):
        link=self.link;deadline=time.monotonic()+40.
        g=dict(nonce=secrets.token_hex(32),expiresAtMs=int(time.time()*1000+40000),
               requestId=secrets.token_hex(12),epoch=epoch,ordinal=ordinal,frames=frames,
               audioHash=hashlib.sha256(wav).hexdigest())
        g["mac"]=_mac(link.secret,["kouwen-speech-grant-v1",*(g[k] for k in _SPEECH_FIELDS)])
        if not current() or not _kept_dir(link.root):raise ValueError("Retired speech")
        sp,gp=link.root/"speech.sock",link.root/"speech-grant.json"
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
                    or type(text) is not str or not 0<len(text)<=2000 or text!=text.strip()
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

    def task_stopped(self,task=None,confirmed=True,*,preserve_dialogue=False):
        # Original task Stop and explicit mic-off are independent. The
        # trusted independent RootOwner may keep only its already-authorized
        # live capture, never the old task's input, receipt or effect lease.
        with self._lock:
            source,lease=self._source,self._lease
            self._receipt=None;self._claimed=False
            keep=(preserve_dialogue is True and not self._closed and source is not None and
                  lease is not None and not lease.is_set())
            old_sockets=(self._listener,self._peer)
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
            self._closed=True;source,lease=self._source,self._lease
            if lease is not None:lease.revoke(self._owner)
            self._receipt=None
        self._close_transport()
        if source is not None:source.stop()
        return True

    def join(self,timeout=1.):
        with self._lock:source=self._source
        return source is None or source.join(timeout)

    def shutdown_confirmed(self,timeout=1.):
        self.withdraw()
        with self._lock:source=self._source
        return source is None or source.join(timeout) and source.release_known is True
