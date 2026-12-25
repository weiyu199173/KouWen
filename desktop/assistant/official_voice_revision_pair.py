"""Separate TWO-final original-source/official private pairing candidate.

Software-only consent; no production launcher, microphone open, service
credential or external HTTP here. All audio is exact original retained PCM.
Existing single-final P7 pairing and grants are unchanged.
"""
from dataclasses import dataclass,field
import hashlib,hmac,os,secrets,socket,time,unicodedata
from pathlib import Path
from threading import Event,Lock
from .ordinary_audio_consent import OrdinaryAudioApproval,OrdinaryCaptureGrant,DirectAudioSnapshot
from .official_desktop_link import OfficialDesktopLink,_Lines,_json,_mac,_kept_dir,_TASK,_REQUEST,_HEX64,_FIELDS
from .official_desktop_speech import _wav,_SPEECH_FIELDS

_OFFER_FIELDS=("batchId","taskId","revision","speech")

def _sha(data):return hashlib.sha256(data).hexdigest()
def _equal(a,b):return type(a) is str and type(b) is str and hmac.compare_digest(a,b)

@dataclass(frozen=True,eq=False,slots=True)
class RevisionSpeechRequest:
    pair:object=field(repr=False)
    grant:OrdinaryCaptureGrant=field(repr=False)
    snapshot:DirectAudioSnapshot=field(repr=False)
    revision:int
    deadline:float
    wav:bytes=field(repr=False)
    speech_fields:tuple=field(repr=False)
    def speech(self):return dict(self.speech_fields)
    def offer(self):
        g=self.speech();p=self.pair
        offer={"batchId":p.batch_id,"taskId":p.task_id,"revision":self.revision,"speech":g}
        offer["mac"]=_mac(p.secret,["kouwen-revision-speech-v1",p.batch_id,p.task_id,self.revision,g["mac"]])
        return offer

@dataclass(frozen=True,eq=False,slots=True)
class RevisionSpeechReceipt:
    request:RevisionSpeechRequest=field(repr=False)
    text:str=field(repr=False)
    goal_hash:str=field(repr=False)
    final_fields:tuple=field(repr=False)
    def final(self):return dict(self.final_fields)

@dataclass(frozen=True,eq=False,slots=True)
class RevisionVoiceTicket:
    pair:object=field(repr=False)
    receipt:RevisionSpeechReceipt=field(repr=False)
    revision:int
    request_id:str
    expires_ms:int
    deadline:float
    nonce:str=field(repr=False)
    veto:Event=field(default_factory=Event,repr=False)
    def grant(self):
        return {"nonce":self.nonce,"expiresAtMs":self.expires_ms,"taskId":self.pair.task_id,"revision":self.revision,
                "requestId":self.request_id,"goalHash":self.receipt.goal_hash,"provider":"deepseek-official",
                "model":"deepseek-flash","maxTokens":1024,"reasoningEffort":"off"}
    def offer(self):
        p=self.pair;s=self.receipt.request.speech();g=self.grant()
        return {"batchId":p.batch_id,"speechNonce":s["nonce"],"epoch":s["epoch"],"ordinal":s["ordinal"],
                "audioHash":s["audioHash"],"grant":g,"mac":_mac(p.secret,["kouwen-revision-task-v1",p.batch_id,
                    s["nonce"],s["epoch"],s["ordinal"],s["audioHash"],*(g[k] for k in _FIELDS)])}


class RevisionSpeechPair:
    """Explicit fixture-only authority + real Unix channel interface.

    A real paired OS peer must match the original _same_peer rule. The cloud
    may deny AF_UNIX; tests may call the exact protocol boundary explicitly,
    not use a production transport fallback. Native real two-final consent is still separate; the original Host
    transaction binding is the independent explicit fixture caller.
    """
    def __init__(self,root,secret,process,approval,owner,task_id,*,fixture_only):
        self.root=Path(root);self.secret=secret;self.process=process
        if (fixture_only is not True or not _kept_dir(self.root) or type(secret) is not str or not _HEX64.fullmatch(secret)
                or type(task_id) is not str or not _TASK.fullmatch(task_id) or type(owner) is not object
                or type(approval) is not OrdinaryAudioApproval or not approval.revision_fixture or approval.real
                or not approval.is_current(owner)):
            raise ValueError("explicit independent revision fixture required")
        self.batch_id=secrets.token_hex(16);self.task_id=task_id
        self._approval,self._owner=approval,owner
        self._lock=Lock();self._cancel=Event();self._pending=self._receipt=self._latest_task=None
        self._first_task=None;self._onset=None;self._listener=self._peer=None
        self._attempts=0;self._frames=0;self._rounded=0;self._ready=False;self._admitting=False

    def _alive(self):return not self._cancel.is_set() and self._approval.is_current(self._owner)
    def _source_current(self,r):
        return (type(r) is RevisionSpeechRequest and r.pair is self and self._alive() and time.monotonic()<r.deadline
                and self._approval.snapshot_current(self._owner,r.grant,r.snapshot))
    def _source_arming_current(self,ticket):
        # Source reader holds its condition. No pair lock, I/O, or callback.
        return (not self._cancel.is_set() and self._latest_task is ticket and (ticket.revision==2 or self._first_task is ticket)
                and ticket.pair is self and ticket.revision in (1,2) and not ticket.veto.is_set())
    def task_current(self,ticket):
        if type(ticket) is not RevisionVoiceTicket or ticket.pair is not self or ticket.veto.is_set() or not self._alive():return False
        with self._lock:exact=self._latest_task is ticket
        return exact and not ticket.veto.is_set() and time.time()*1000<ticket.expires_ms and time.monotonic()<ticket.deadline and self._alive()

    def begin_speech(self,owner,grant,snapshot):
        if (owner is not self._owner or type(grant) is not OrdinaryCaptureGrant or type(snapshot) is not DirectAudioSnapshot
                or snapshot.complete is not True or not self._alive() or not self._approval.snapshot_current(owner,grant,snapshot)):
            return None
        frames=snapshot.last_sequence-snapshot.first_sequence+1
        if not 0<frames<=self._approval.max_segment_frames or len(snapshot.pcm)!=frames*960:return None
        wav=_wav(snapshot);deadline=min(grant.deadline,self._approval.deadline,time.monotonic()+40)
        if deadline<=time.monotonic():return None
        speech={"nonce":secrets.token_hex(32),"expiresAtMs":int(time.time()*1000+1000*(deadline-time.monotonic())),
                "requestId":secrets.token_hex(12),"epoch":snapshot.proof.epoch,"ordinal":snapshot.ordinal,
                "frames":frames,"audioHash":_sha(wav)}
        speech["mac"]=_mac(self.secret,["kouwen-speech-grant-v1",*(speech[k] for k in _SPEECH_FIELDS)])
        with self._lock:
            rev=self._attempts+1;first=self._first_task
            if (self._cancel.is_set() or self._pending is not None or self._admitting or rev>2
                    or self._frames+frames>self._approval.max_upload_frames
                    or self._rounded+(frames*30+999)//1000>self._approval.max_rounded_seconds
                    or rev==2 and (first is None or not first.veto.is_set() or self._onset is None
                        or self._onset["ordinal"]!=snapshot.ordinal or self._onset["epoch"]!=snapshot.proof.epoch
                        or first.receipt.request.snapshot.proof is not snapshot.proof
                        or snapshot.ordinal<=first.receipt.request.snapshot.ordinal)):
                return None
            r=RevisionSpeechRequest(self,grant,snapshot,rev,deadline,wav,tuple(speech.items()))
            self._attempts=rev;self._frames+=frames;self._rounded+=(frames*30+999)//1000
            self._pending=r;self._ready=False;self._receipt=None
        if not self._source_current(r):self.reset();return None
        return r

    def accept_ready(self,r,ready):
        if type(r) is not RevisionSpeechRequest:return False
        g=r.speech()
        expected={"kind":"speech-ready","nonce":g["nonce"],"requestId":g["requestId"],"protocol":"kouwen-speech-v1",
                  "proof":_mac(self.secret,["kouwen-speech-ready-v1",g["nonce"],g["requestId"],g["epoch"],g["ordinal"],g["audioHash"]])}
        if (type(ready) is not dict or set(ready)!=set(expected) or any(ready[k]!=expected[k] for k in expected if k!="proof")
                or not _equal(ready.get("proof"),expected["proof"]) or not self._source_current(r)):
            self.reset();return False
        with self._lock:
            if self._pending is not r or self._ready or self._cancel.is_set():return False
            self._ready=True
        if not self._source_current(r):self.reset();return False
        return True

    def accept_final(self,r,result):
        if type(r) is not RevisionSpeechRequest or type(result) is not dict:return None
        g=r.speech();text=result.get("text")
        if (set(result)!={"kind","nonce","requestId","frames","audioHash","goalHash","text","proof"}
                or result.get("kind")!="speech-final" or result.get("nonce")!=g["nonce"] or result.get("requestId")!=g["requestId"]
                or type(result.get("frames")) is not int or result["frames"]!=g["frames"] or result.get("audioHash")!=g["audioHash"]
                or type(text) is not str or not 0<len(text)<=2000 or text.strip()!=text
                or any(unicodedata.category(c) in ("Cc","Cf","Cs","Zl","Zp") for c in text) or not self._source_current(r)):
            self.reset();return None
        goal_hash=_sha(text.encode("utf-8"))
        if not _equal(result.get("goalHash"),goal_hash) or not _equal(result.get("proof"),_mac(self.secret,["kouwen-speech-final-v1",
                g["nonce"],g["requestId"],g["audioHash"],goal_hash])):
            self.reset();return None
        with self._lock:
            if self._pending is not r or not self._ready or self._receipt is not None or self._cancel.is_set():return None
            receipt=RevisionSpeechReceipt(r,text,goal_hash,tuple(result.items()));self._receipt=receipt;self._pending=None
        if not self._source_current(r):self.reset();return None
        return receipt

    def accept_task(self,owner,receipt,request_id,admit):
        """Trusted original Host must supply actual local admission. This
        fixture method cannot create/run a task or certify that callback;
        see independent proof and future real Host connection in the record.
        """
        if (owner is not self._owner or type(receipt) is not RevisionSpeechReceipt
                or type(request_id) is not str or not _REQUEST.fullmatch(request_id) or not callable(admit)
                or not self._source_current(receipt.request)):return None
        rev=receipt.request.revision
        with self._lock:
            if (self._cancel.is_set() or self._admitting or self._receipt is not receipt or self._attempts!=rev
                    or rev==1 and self._latest_task is not None or rev==2 and (self._latest_task is not self._first_task
                        or self._first_task is None or not self._first_task.veto.is_set() or request_id==self._first_task.request_id)):
                return None
            self._admitting=True
        try:ok=admit(receipt) is True
        except Exception:ok=False
        if not ok or not self._source_current(receipt.request):self.reset();return None
        task_deadline=min(self._approval.deadline,time.monotonic()+90.)
        expiry=int(time.time()*1000+1000*(task_deadline-time.monotonic()))
        ticket=RevisionVoiceTicket(self,receipt,rev,request_id,expiry,task_deadline,secrets.token_hex(32))
        with self._lock:
            if self._cancel.is_set() or self._receipt is not receipt or not self._admitting:return None
            self._admitting=False;self._latest_task=ticket;self._receipt=None
            if rev==1:self._first_task=ticket
        p=receipt.request.snapshot.proof
        if not p.source.bind_revision_task(owner,p,ticket):self.reset();return None
        if not self.task_current(ticket):self.reset();return None
        return ticket

    def onset_current(self,owner,ticket):
        if (owner is not self._owner or type(ticket) is not RevisionVoiceTicket or ticket is not self._first_task
                or not ticket.veto.is_set() or not self._alive()):return False
        p=ticket.receipt.request.snapshot.proof
        return p.source.revision_onset_current(owner,p,ticket) is True

    def take_onset(self,owner,ticket):
        # The actual reader set old ticket.veto before calling its onset
        # callback. Only the actual fresh ordinal can produce this envelope;
        # an unverified caller-provided ordinal is not accepted.
        if owner is not self._owner or type(ticket) is not RevisionVoiceTicket or ticket is not self._first_task or not ticket.veto.is_set():return None
        p=ticket.receipt.request.snapshot.proof
        ordinal=p.source.take_revision_onset(owner,p,ticket)
        if type(ordinal) is not int or ordinal<=ticket.receipt.request.snapshot.ordinal or not self._alive():return None
        offer={"batchId":self.batch_id,"taskId":self.task_id,"revision":1,"requestId":ticket.request_id,"epoch":p.epoch,"ordinal":ordinal}
        offer["mac"]=_mac(self.secret,["kouwen-revision-onset-v1",*(offer[k] for k in ("batchId","taskId","revision","requestId","epoch","ordinal"))])
        with self._lock:
            if self._cancel.is_set() or self._onset is not None or self._latest_task is not ticket:return None
            self._onset=dict(offer)
        return offer

    def _publish_once(self,name,offer):
        if not self._alive() or not _kept_dir(self.root):return False
        try:
            fd=os.open(self.root/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
            with os.fdopen(fd,"wb") as out:out.write(_json(offer))
            return self._alive()
        except OSError:return False

    def publish_task_offer(self,ticket):
        # No textual goal/audio in the file. Exact peer already received the
        # verified speech final; this is local task admission only.
        if not self.task_current(ticket):return False
        if not self._publish_once(f"task-{ticket.revision}.offer",ticket.offer()) or not self.task_current(ticket):
            self.reset();return False
        return True

    def publish_onset_offer(self,offer):
        with self._lock:
            if self._cancel.is_set() or self._onset is None or offer!=self._onset:return False
        return self._publish_once("onset-2.offer",offer)

    def exchange_speech(self,r):
        """Actual private owned Unix receiver, once per exact signed grant.
        No fallback on denied Unix or unknown writes; there is no direct API
        client. The paired official peer must connect to speech-{revision}.
        """
        if not self._source_current(r):self.reset();return None
        with self._lock:
            if self._pending is not r or self._listener is not None or self._ready:return None
        listener=peer=None
        try:
            listener=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
            with self._lock:
                if self._pending is not r or self._cancel.is_set() or self._listener is not None:raise RuntimeError("Retired")
                self._listener=listener
            path=self.root/f"speech-{r.revision}.sock"
            listener.bind(str(path));path.chmod(0o600);listener.listen(1);listener.settimeout(.2)
            fd=os.open(self.root/f"speech-{r.revision}.offer",os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
            with os.fdopen(fd,"wb") as out:out.write(_json(r.offer()))
            valid=lambda:self._source_current(r)
            while valid() and time.monotonic()<r.deadline:
                try:peer,_=listener.accept();break
                except socket.timeout:continue
            if peer is None:raise RuntimeError("Official peer unavailable")
            with self._lock:
                if self._cancel.is_set():raise RuntimeError("Retired")
                self._peer=peer
            listener.close();peer.settimeout(.2)
            if not OfficialDesktopLink._same_peer(self,peer):raise RuntimeError("Foreign peer")
            lines=_Lines(peer,valid)
            if not self.accept_ready(r,lines.take(r.deadline)) or not OfficialDesktopLink._same_peer(self,peer) or not valid():raise RuntimeError("Denied")
            peer.sendall(r.wav)  # no retry on partial/unknown write
            receipt=self.accept_final(r,lines.take(r.deadline))
            if receipt is None:raise RuntimeError("Denied")
            return receipt
        except Exception:
            self.reset();return None
        finally:
            for sock in (listener,peer):
                if sock is not None:
                    try:sock.shutdown(socket.SHUT_RDWR)
                    except OSError:pass
                    sock.close()
            with self._lock:
                if self._listener is listener:self._listener=None
                if self._peer is peer:self._peer=None

    def reset(self):
        with self._lock:
            self._cancel.set();targets=(self._listener,self._peer);self._listener=self._peer=None
            for t in (self._first_task,self._latest_task):
                if t is not None:t.veto.set()
            self._pending=self._receipt=self._latest_task=self._first_task=None;self._onset=None;self._admitting=False
        self._approval.revoke(self._owner)
        for sock in targets:
            if sock is not None:
                try:sock.shutdown(socket.SHUT_RDWR)
                except OSError:pass
                sock.close()

    def report(self):
        with self._lock:return dict(attempts=self._attempts,uploadFrames=self._frames,roundedUploadSeconds=self._rounded,retired=self._cancel.is_set())
