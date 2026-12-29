"""One keyless original direct utterance over the existing official pairing.

No Key, external network client, alternate task/runtime, or raw audio file.
The source receipt and actual official paired peer are exact; the private
speech phase has no authority to submit a task. First wave only, no prefix.
"""
from dataclasses import dataclass,field
import hashlib,hmac,os,secrets,socket,time,unicodedata,wave
from io import BytesIO
from threading import Event,Lock
from .ordinary_audio_consent import OrdinaryAudioApproval,OrdinaryCaptureGrant,DirectAudioSnapshot
from .ordinary_asr_official import OrdinaryAudioTranscript
from .official_desktop_link import OfficialDesktopLink,_Lines,_json,_mac,_kept_dir

_SPEECH_FIELDS=("nonce","expiresAtMs","requestId","epoch","ordinal","frames","audioHash")

@dataclass(frozen=True,eq=False,slots=True)
class OfficialVoiceTaskTicket:
    link:object=field(repr=False)
    scope:tuple=field(repr=False)
    goal_hash:str=field(repr=False)


def _wav(snapshot):
    b=BytesIO()
    with wave.open(b,"wb") as out:
        out.setnchannels(1);out.setsampwidth(2);out.setframerate(16000);out.writeframes(snapshot.pcm)
    return b.getvalue()


class OfficialDesktopAsrAccess:
    def __init__(self,approval,owner,grant):
        if (type(approval) is not OrdinaryAudioApproval or not approval.official_desktop
                or type(owner) is not object or type(grant) is not OrdinaryCaptureGrant
                or not approval.current(owner,grant)):raise ValueError("exact keyless audio grant required")
        link=approval._desktop_link
        if (type(link) is not OfficialDesktopLink or not link.voice_preview
                or not approval.desktop_current(owner,link) or link.is_loopback_fixture is approval.real):
            raise ValueError("exact official paired audio owner required")
        self._approval,self._audio_owner,self._grant,self._link=approval,owner,grant,link
        self._lock=Lock();self._attempts=self._frames=self._validated=0
        self._retired=False;self._drained=True;self._final=self._delivered=None
        self._failure=None

    def _snapshot_current(self,snapshot):
        return (self._approval.desktop_current(self._audio_owner,self._link)
                and self._approval.snapshot_current(self._audio_owner,self._grant,snapshot))

    def _exchange(self,snapshot,wav,frames):
        link=self._link;current=lambda:not link._cancel.is_set() and self._snapshot_current(snapshot)
        deadline=min(self._grant.deadline,time.monotonic()+40)
        if not current() or deadline<=time.monotonic():raise ValueError("Retired audio")
        nonce=secrets.token_hex(32);request=secrets.token_hex(12)
        g={"nonce":nonce,"expiresAtMs":int(time.time()*1000+1000*(deadline-time.monotonic())),
           "requestId":request,"epoch":snapshot.proof.epoch,"ordinal":snapshot.ordinal,"frames":frames,
           "audioHash":hashlib.sha256(wav).hexdigest()}
        g["mac"]=_mac(link.secret,["kouwen-speech-grant-v1",*(g[k] for k in _SPEECH_FIELDS)])
        listener=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM);peer=None
        try:
            with link._lock:
                if link._cancel.is_set() or link._speech_used or link.used:raise RuntimeError("Speech already spent")
                link._speech_used=True;link._speech_listener=listener
            listener.bind(str(link.root/"speech.sock"));(link.root/"speech.sock").chmod(0o600)
            listener.listen(1);listener.settimeout(.2)
            fd=os.open(link.root/"speech-grant.tmp",os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
            with os.fdopen(fd,"wb") as stream:stream.write(_json(g))
            os.replace(link.root/"speech-grant.tmp",link.root/"speech-grant.json")
            while current() and time.monotonic()<deadline:
                try:peer,_=listener.accept();break
                except socket.timeout:continue
            if peer is None:raise RuntimeError("Speech peer unavailable")
            with link._lock:
                if link._cancel.is_set():raise RuntimeError("Speech retired")
                link._speech_peer=peer
            listener.close();peer.settimeout(.2)
            if not link._same_peer(peer):raise ValueError("Foreign speech peer")
            lines=_Lines(peer,current)
            expected={"kind":"speech-ready","nonce":nonce,"requestId":request,"protocol":"kouwen-speech-v1",
                      "proof":_mac(link.secret,["kouwen-speech-ready-v1",nonce,request,g["epoch"],g["ordinal"],g["audioHash"]])}
            if lines.take(deadline)!=expected or not link._same_peer(peer) or not current():raise ValueError("Speech ready denied")
            # Only once; timeout/partial write is unknown, never retried.
            peer.sendall(wav)
            r=lines.take(deadline)
            fields={"kind","nonce","requestId","frames","audioHash","goalHash","text","proof"}
            text=r.get("text")
            if (set(r)!=fields or r.get("kind")!="speech-final" or r.get("nonce")!=nonce or r.get("requestId")!=request
                    or r.get("frames")!=frames or r.get("audioHash")!=g["audioHash"]
                    or not isinstance(text,str) or not 0<len(text)<=2000 or text.strip()!=text
                    or any(ord(x)<32 for x in text) or not current()):
                raise ValueError("Speech final denied")
            goal_hash=hashlib.sha256(text.encode()).hexdigest()
            if r["goalHash"]!=goal_hash or r["proof"]!=_mac(link.secret,["kouwen-speech-final-v1",nonce,request,g["audioHash"],goal_hash]):
                raise ValueError("Speech receipt denied")
            if not current():raise RuntimeError("Speech retired")
            return OrdinaryAudioTranscript(snapshot,text,True)
        finally:
            for sock in (listener,peer):
                if sock is not None:
                    try:sock.shutdown(socket.SHUT_RDWR)
                    except OSError:pass
                    sock.close()
            with link._lock:
                if link._speech_listener is listener:link._speech_listener=None
                if link._speech_peer is peer:link._speech_peer=None

    def send_snapshot(self,owner,snapshot):
        # Exact private complete source selection. The old prefill/partial
        # route does not apply to this one official direct task.
        if (owner is not self._audio_owner or type(snapshot) is not DirectAudioSnapshot
                or snapshot.complete is not True or not self._snapshot_current(snapshot)):return None
        frames=snapshot.last_sequence-snapshot.first_sequence+1
        if type(snapshot.pcm) is not bytes or not 0<frames<=self._approval.max_segment_frames or len(snapshot.pcm)!=frames*960:return None
        with self._lock:
            if self._retired or self._attempts:return None
            self._attempts=1;self._frames=frames;self._drained=False
        try:
            receipt=self._exchange(snapshot,_wav(snapshot),frames)
            if not self._snapshot_current(snapshot):raise RuntimeError("Retired source")
            with self._lock:
                if self._retired:raise RuntimeError("Retired audio")
                self._final=receipt;self._validated=1
            with self._link._lock:
                if self._link._cancel.is_set():raise RuntimeError("Retired pairing")
                self._link._voice_receipt=receipt
        except Exception:
            with self._lock:self._failure="unconfirmed";self._retired=True;self._final=None
            self._approval.revoke(owner)
        finally:
            with self._lock:self._drained=True
        return None

    def take_final(self,owner):
        with self._lock:
            if owner is not self._audio_owner or self._retired or self._final is None:return None
            result=self._final
        if not self._snapshot_current(result.snapshot):return None
        with self._lock:
            if self._retired or self._final is not result:return None
            self._final=None;self._delivered=result;return result

    def candidate_current(self,owner,receipt):
        with self._lock:
            if owner is not self._audio_owner or self._retired or receipt is None or self._delivered is not receipt:return False
        return receipt is self._link._voice_receipt and self._snapshot_current(receipt.snapshot)

    def caption_current(self,owner,receipt):return False

    def _retire_transport(self):
        # ASR transport already known locally closed before acceptance;
        # normal source release may leave the exact accepted model task live.
        with self._lock:
            if not self._drained or self._validated!=1:return False
            self._retired=True;self._final=self._delivered=None
        with self._link._lock:
            if self._link._voice_task_ticket is not None:self._link._voice_receipt=None
        return True

    def report(self):
        with self._lock:
            return dict(attempts=self._attempts,validated=self._validated,uploadFrames=self._frames,
                        roundedUploadSeconds=(self._frames*30+999)//1000,retired=self._retired,
                        failureReason=self._failure,drained=self._drained)


# New transcript-only private wire. It is intentionally available only for
# the new explicit ListeningFixtureApproval and the existing loopback
# OfficialDesktopLink fixture; no production launcher enables it.
_LISTENING_FIELDS=("nonce","expiresAtMs","requestId","generation","epoch","ordinal","frames","audioHash")
_LISTENING_BINDING=("nonce","requestId","generation","epoch","ordinal","frames","audioHash")
_NATIVE_LISTENING_FIELDS=(*_LISTENING_FIELDS,"scopeRevision","receiverConfiguration")
_NATIVE_LISTENING_BINDING=(*_LISTENING_BINDING,"scopeRevision","receiverConfiguration")


@dataclass(eq=False,slots=True,repr=False)
class _ListeningAttempt:
    source:object=field(repr=False)
    generation:int
    cancelled:object=field(default_factory=Event,repr=False)
    listener:object=field(default=None,repr=False)
    peer:object=field(default=None,repr=False)


def _listening_identity(path):
    try:
        s=path.lstat()
        return s.st_dev,s.st_ino,s.st_mode
    except OSError:return None


def _remove_listening_owned(path,identity):
    if identity is not None and _listening_identity(path)==identity:
        try:path.unlink()
        except OSError:pass


def _finish_listening_sockets(*sockets):
    for sock in sockets:
        if sock is None:continue
        try:sock.shutdown(socket.SHUT_RDWR)
        except OSError:pass
        try:sock.close()
        except OSError:pass


class OfficialListeningAsrAccess:
    """One signed complete segment at a time on the actual paired ASR service.

    The fixture's audio source owns approval/identity and admission. A
    transcript receipt here never reserves DSH or creates a task; transport
    cancellation only closes that exact attempt's sockets. No reset_task,
    used/spent slot, voice task ticket, provider Key or alternate runtime.
    """
    def __init__(self,approval,owner,link):
        from .ordinary_audio_consent import ListeningFixtureApproval
        if (type(approval) is not ListeningFixtureApproval or not approval.current(owner)
                or type(link) is not OfficialDesktopLink or link.voice_preview or not _kept_dir(link.root)
                or (approval.real and (link.is_loopback_fixture or not link.listening_native
                    or approval.native_link is not link or approval.activation is None))
                or (not approval.real and (link.is_loopback_fixture is not True or link.listening_native))):
            raise ValueError("exact paired listening approval required")
        self._approval,self._owner,self._link=approval,owner,link
        self._lock=Lock();self._active=None;self._last=None;self._closed=False

    def provider_ready(self):
        if self._closed:return False
        if self._approval.real:
            return self._approval.activation.scope.audio_receiver is not None and self.native_recipient(self._link)==self._approval.activation.scope.audio_receiver
        return self.status_ready(self._link)

    @staticmethod
    def native_recipient(link):
        # Signed, current installed official ASR availability and exact
        # public receiver identity, never a Key or permission by itself.
        import stat,json
        from .official_desktop_link import _pairs
        from .persistent_interaction_consent import InteractionReceiver
        if (type(link) is not OfficialDesktopLink or link.is_loopback_fixture
                or not link.listening_native or not _kept_dir(link.root)):return None
        path=link.root/"native-listening-provider-status.json"
        try:
            fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
            try:
                s=os.fstat(fd)
                if (not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid() or s.st_nlink!=1
                        or stat.S_IMODE(s.st_mode)!=0o600 or not 0<s.st_size<=1024):return None
                raw=os.read(fd,1025)
                if len(raw)!=s.st_size:return None
                x=json.loads(raw,object_pairs_hook=_pairs)
            finally:os.close(fd)
            if (type(x) is not dict or set(x)!={"kind","ready","recipient","proof"}
                    or x["kind"]!="native-listening-provider-status" or x["ready"] is not True
                    or type(x["recipient"]) is not dict or set(x["recipient"])!={"provider","endpoint","configuration"}):return None
            r=x["recipient"]
            recipient=InteractionReceiver(r["provider"],r["endpoint"],r["configuration"])
            if (recipient.provider!="deepseek-official" or recipient.endpoint!="https://api.deepseek.com/v1/tools/asr"
                    or type(x["proof"]) is not str or not hmac.compare_digest(x["proof"],_mac(link.secret,
                        ["kouwen-native-listening-provider-status-v2",True,recipient.provider,
                         recipient.endpoint,recipient.configuration]))):return None
            return recipient
        except (OSError,ValueError,TypeError):return None

    @staticmethod
    def status_ready(link):
        # A distinct signed status means availability, not a mic grant.
        import stat,json
        from .official_desktop_link import _pairs
        if type(link) is not OfficialDesktopLink or link.listening_native or not _kept_dir(link.root):return False
        path=link.root/"listening-speech-provider-status.json"
        try:
            fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
            try:
                s=os.fstat(fd)
                if (not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid() or s.st_nlink!=1
                        or stat.S_IMODE(s.st_mode)!=0o600 or not 0<s.st_size<=512):return False
                raw=os.read(fd,513)
                if len(raw)!=s.st_size:return False
                x=json.loads(raw,object_pairs_hook=_pairs)
            finally:os.close(fd)
            return (type(x) is dict and set(x)=={"kind","ready","proof"}
                    and x["kind"]=="listening-speech-provider-status" and x["ready"] is True
                    and type(x["proof"]) is str and hmac.compare_digest(x["proof"],
                    _mac(link.secret,["kouwen-listening-speech-provider-status-v2",True])))
        except (OSError,ValueError,TypeError):return False

    def _cancel_attempt(self,a):
        with self._lock:
            if self._active is not a:return
            a.cancelled.set()
            sockets=a.listener,a.peer
        # Never hold the scope or transport lock while closing sockets.
        # This does not guarantee that a remotely delivered WAV is deleted.
        _finish_listening_sockets(*sockets)

    def retire(self):
        with self._lock:self._closed=True;a=self._active
        if a is not None:self._cancel_attempt(a)

    def __call__(self,segment,source_current):
        from .ordinary_audio_consent import ListeningSegment,_ListeningGeneration
        from desktop.voice.continuous import ContinuousSpeechSource
        if (type(segment) is not ListeningSegment or not callable(source_current)
                or not self._approval.current(self._owner)):return None
        s=segment.source;lease=getattr(s,"_listening",None)
        if type(s) is not ContinuousSpeechSource or type(lease) is not _ListeningGeneration or lease._source is not s:return None
        def source_live():
            try:return (lease is not None and lease.approval is self._approval
                and lease.generation==segment.generation and not self._closed
                and s.listening_segment_current(self._owner,segment) is True and source_current() is True)
            except Exception:return False
        if not source_live() or not self.provider_ready() or not self._approval.authority_current(self._owner):return None
        order=(segment.generation,segment.epoch,segment.ordinal)
        a=_ListeningAttempt(s,segment.generation)
        with self._lock:
            last=self._last
            if (self._active is not None or self._closed or last is not None
                    and (order[0]<last[0] or order[0]==last[0] and
                         (order[1]!=last[1] or order[2]<=last[2]))):return None
            # Spend the exact sealed source record before transport.
            # A failed/unknown attempt cannot be sent again.
            self._last=order;self._active=a
        def current():
            return not a.cancelled.is_set() and source_live()
        try:
            if not lease.register_transport(self._owner,s,a,lambda:self._cancel_attempt(a)):return None
            if not current():return None
            return self._exchange(a,segment,current)
        except Exception:return None
        finally:
            lease.clear_transport(self._owner,s,a)
            _finish_listening_sockets(a.listener,a.peer)
            with self._lock:
                if self._active is a:self._active=None

    def _exchange(self,a,segment,current):
        from .official_desktop_link import _kept_dir
        link=self._link;wav=_wav(segment);frames=len(segment.pcm)//960
        if (not current() or not _kept_dir(link.root) or not 1<=frames<=666
                or len(segment.pcm)!=frames*960):return None
        deadline=min(segment.source._listening.deadline,time.monotonic()+40.)
        if deadline<=time.monotonic():return None
        g=dict(nonce=secrets.token_hex(32),expiresAtMs=int(time.time()*1000+1000*(deadline-time.monotonic())),
               requestId=secrets.token_hex(12),generation=segment.generation,epoch=segment.epoch,
               ordinal=segment.ordinal,frames=frames,audioHash=hashlib.sha256(wav).hexdigest())
        native=self._approval.real
        domain="kouwen-native-listening-speech" if native else "kouwen-listening-speech"
        grant_fields=_NATIVE_LISTENING_FIELDS if native else _LISTENING_FIELDS
        binding_fields=_NATIVE_LISTENING_BINDING if native else _LISTENING_BINDING
        id_fields=("generation","epoch","ordinal")
        if native:
            a0=self._approval.activation
            if not self.provider_ready() or not a0.authority_current():return None
            g.update(scopeRevision=a0.revision,receiverConfiguration=a0.scope.audio_receiver.configuration)
            id_fields=(*id_fields,"scopeRevision","receiverConfiguration")
        g["mac"]=_mac(link.secret,[domain+"-grant-v2",*(g[k] for k in grant_fields)])
        sp=link.root/"listening-speech.sock";gp=link.root/"listening-speech-grant.json"
        tp=link.root/"listening-speech-grant.tmp"
        listener=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM);peer=None
        si=gi=ti=None
        try:
            with self._lock:
                if a.cancelled.is_set() or self._active is not a or self._closed:return None
                a.listener=listener
            # Never remove or replace paths that weren't created by this
            # attempt. bind/O_EXCL/link fail closed on stale/foreign paths.
            listener.bind(str(sp));si=_listening_identity(sp)
            sp.chmod(0o600);si=_listening_identity(sp)
            listener.listen(1);listener.settimeout(.2)
            if not current():return None
            fd=os.open(tp,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
            try:
                st=os.fstat(fd);ti=(st.st_dev,st.st_ino,st.st_mode)
                with os.fdopen(fd,"wb") as stream:fd=None;stream.write(_json(g))
            finally:
                if fd is not None:os.close(fd)
            if not current():return None
            os.link(tp,gp,follow_symlinks=False);gi=_listening_identity(gp)
            _remove_listening_owned(tp,ti)
            while current() and time.monotonic()<deadline:
                try:peer,_=listener.accept();break
                except socket.timeout:continue
            if peer is None:return None
            with self._lock:
                if a.cancelled.is_set() or self._active is not a:return None
                a.peer=peer
            listener.close();peer.settimeout(.2)
            if not current() or not link._same_peer(peer):return None
            binding=[g[k] for k in binding_fields]
            ids={k:g[k] for k in id_fields}
            expected=dict(kind="speech-ready",nonce=g["nonce"],requestId=g["requestId"],
                          protocol=domain+"-v2",proof=_mac(link.secret,
                            [domain+"-ready-v2",*binding]),**ids)
            lines=_Lines(peer,current)
            ready=lines.take(deadline)
            if ready!=expected or any(type(ready.get(k)) is not type(v) for k,v in ids.items()) or not link._same_peer(peer) or not current():return None
            if (not self._approval.authority_current(self._owner) or not current()
                    or native and not self.provider_ready()):return None
            peer.sendall(wav) # at most one, no retry after partial/unknown write
            r=lines.take(deadline)
            fields={"kind","nonce","requestId","frames","audioHash","goalHash","text","proof",*ids}
            text=r.get("text")
            if (set(r)!=fields or r.get("kind")!="speech-final" or r.get("nonce")!=g["nonce"]
                    or r.get("requestId")!=g["requestId"] or any(type(r.get(k)) is not type(v) or r[k]!=v for k,v in ids.items())
                    or type(r.get("frames")) is not int or r["frames"]!=frames or r.get("audioHash")!=g["audioHash"]
                    or type(text) is not str or not 0<len(text)<=2000 or text.strip()!=text
                    or any(unicodedata.category(x).startswith("C") or unicodedata.category(x) in ("Zl","Zp") for x in text)
                    or not current() or not link._same_peer(peer)):return None
            goal_hash=hashlib.sha256(text.encode()).hexdigest()
            if (r["goalHash"]!=goal_hash or type(r["proof"]) is not str or not hmac.compare_digest(r["proof"],
                    _mac(link.secret,[domain+"-final-v2",*binding,goal_hash]))):return None
            return text if current() and self._approval.authority_current(self._owner) and current() else None
        finally:
            _finish_listening_sockets(listener,peer)
            _remove_listening_owned(sp,si)
            _remove_listening_owned(gp,gi)
            _remove_listening_owned(tp,ti)
