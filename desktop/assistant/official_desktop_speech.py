"""One keyless original direct utterance over the existing official pairing.

No Key, external network client, alternate task/runtime, or raw audio file.
The source receipt and actual official paired peer are exact; the private
speech phase has no authority to submit a task. First wave only, no prefix.
"""
from dataclasses import dataclass,field
import hashlib,os,secrets,socket,time,wave
from io import BytesIO
from threading import Lock
from .ordinary_audio_consent import OrdinaryAudioApproval,OrdinaryCaptureGrant,DirectAudioSnapshot
from .ordinary_asr_official import OrdinaryAudioTranscript
from .official_desktop_link import OfficialDesktopLink,_Lines,_json,_mac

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
