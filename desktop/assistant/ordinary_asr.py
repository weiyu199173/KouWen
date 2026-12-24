"""Whole-utterance DeepSeek ASR protocol fixture; never a real provider client.

The original continuous source must supply an immutable selected prefix or its
actual completed, silence-trimmed utterance. No raw-frame approximation, device,
URL, API key, file, socket, auto retry, or task dispatch. Prefixes are whole WAV
uploads, not streaming transport. All counters are *synthetic* attempts/bytes/
seconds; there is no provider billing claim. An original Host independently
accepts any complete current candidate.
"""
import json
import math
import struct
import time
from dataclasses import dataclass,field
from threading import Lock

from desktop.voice.controller import MAX_FRAMES as SOURCE_MAX_FRAMES
from .realtime_perception import Activity,Transcript,FRAME_BYTES,MAX_SECONDS,_text

# Original 30ms VAD segment includes retained silence and pre-roll (7.35s).
MAX_SEGMENT_FRAMES=SOURCE_MAX_FRAMES
MIN_PREFIX_FRAMES=34
MAX_ATTEMPTS=4
MAX_UPLOAD_FRAMES=4*MAX_SEGMENT_FRAMES
MAX_ROUNDED_SECONDS=4*((MAX_SEGMENT_FRAMES*30+999)//1000)
PATH="/v1/tools/asr"
_BOUNDARY="KouWenOwnedAsrFixture7f94d6c18492"
_CONTENT_TYPE="multipart/form-data; boundary="+_BOUNDARY
_PREFIX=(f"--{_BOUNDARY}\r\nContent-Disposition: form-data; name=\"file\"; "
         'filename="speech.wav"\r\nContent-Type: audio/wav\r\n\r\n').encode("ascii")
_SUFFIX=f"\r\n--{_BOUNDARY}--\r\n".encode("ascii")
MAX_BODY=MAX_SEGMENT_FRAMES*FRAME_BYTES+44+len(_PREFIX)+len(_SUFFIX)
MAX_RESPONSE=8192
_REASONS=frozenset(("withdrawn","muted","stop","source_retired","owner_changed",
                   "expired","snapshot_invalid","budget","unknown_io","protocol_invalid",
                   "provider_rejected","unconfirmed"))


@dataclass(frozen=True,eq=False,slots=True)
class BatchSnapshot:
    """Original source receipt, not an event constructed from provider text.

    The owner maps its current actual snapshot to this envelope (start/end
    remain the original source marks on receipt). snapshot_current must check
    the exact receipt, PCM, actual complete flag and original sequence bounds.
    first/last identify source packet sequence (support marks remain on
    receipt, including FIR history), not a duration clock.
    """
    activity:Activity=field(repr=False)
    complete:bool
    first_sequence:int
    last_sequence:int
    pcm:bytes=field(repr=False)
    receipt:object=field(repr=False)


@dataclass(frozen=True,slots=True)
class FixtureRequest:
    method:str
    path:str
    headers:tuple
    body:bytes=field(repr=False)


@dataclass(frozen=True,slots=True)
class FixtureResponse:
    status:int
    content_type:str
    body:bytes=field(repr=False)


def _request(pcm):
    n=len(pcm)
    # Exact mono 16k signed little-endian 16bit PCM RIFF/WAVE, no metadata.
    wav=struct.pack("<4sI4s4sIHHIIHH4sI",b"RIFF",36+n,b"WAVE",b"fmt ",16,
                    1,1,16000,32000,2,16,b"data",n)+pcm
    if ("\r\n--"+_BOUNDARY).encode("ascii") in wav:
        raise ValueError("ambiguous fixture multipart")
    body=_PREFIX+wav+_SUFFIX
    return FixtureRequest("POST",PATH,(("Authorization","Bearer offline-fixture-asr"),
        ("Content-Type",_CONTENT_TYPE),("Content-Length",str(len(body)))),body)


def _pairs(pairs):
    values={}
    for key,v in pairs:
        if key in values:raise ValueError("duplicate field")
        values[key]=v
    return values


def _decode(response,frames):
    # Fixture expects exact uncompressed WAV duration; actual service
    # duration tolerance is not proved. No raw provider errors are surfaced.
    if type(response) is not FixtureResponse:return None,"protocol_invalid"
    if type(response.status) is not int:return None,"protocol_invalid"
    if response.status!=200:return None,"provider_rejected"
    if (response.content_type!="application/json" or type(response.body) is not bytes
            or not 0<len(response.body)<=MAX_RESPONSE):return None,"protocol_invalid"
    try:
        v=json.loads(response.body.decode("utf-8"),object_pairs_hook=_pairs)
    except (UnicodeError,ValueError,RecursionError):return None,"protocol_invalid"
    if (type(v) is not dict or v.keys()!={"request_id","text","duration_ms"}
            or type(v["request_id"]) is not str
            or not 1<=len(v["request_id"])<=128 or not v["request_id"].isascii()
            or not all(c.isalnum() or c in "_-" for c in v["request_id"])
            or type(v["duration_ms"]) is not int or v["duration_ms"]!=frames*30
            or not _text(v["text"])
            or any("offline-fixture-asr" in v[key] for key in ("request_id","text"))):return None,"protocol_invalid"
    return (v["request_id"],v["text"]),None


class MemoryAsrHTTP:
    """Owned, private in-process request/response observer, not a network stack."""
    def __init__(self,receiver):
        if not callable(receiver):raise ValueError("owned fixture receiver")
        self._receiver=receiver;self._lock=Lock()
        self._lease=None;self._opened=False;self._closed=False

    def reserve(self,lease):
        with self._lock:
            if self._lease is not None or self._closed:return False
            self._lease=lease;return True

    def open(self,lease):
        with self._lock:
            if self._lease is not lease or self._opened or self._closed:return False
            self._opened=True;return True

    def post(self,lease,request):
        with self._lock:
            if (self._lease is not lease or not self._opened or self._closed
                    or type(request) is not FixtureRequest or request.method!="POST"
                    or request.path!=PATH or type(request.body) is not bytes
                    or len(request.body)>MAX_BODY):return None
        # A receiver may hold a synthetic call. Abort does not wait for it;
        # the already observed receipt cannot become a new current result.
        return self._receiver(request)

    def disconnect(self):
        with self._lock:self._closed=True

    def current(self,lease):
        with self._lock:return self._lease is lease and self._opened and not self._closed

    def abort(self,lease):
        with self._lock:
            if self._lease is not lease:return False
            self._closed=True;return True


def owned_asr_transport(transport):
    # Deliberately exact classes, not arbitrary injected network adapters.
    # Lazy import avoids a module cycle around the shared canonical builder.
    from .ordinary_asr_wire import LoopbackAsrHTTP
    return type(transport) in (MemoryAsrHTTP,LoopbackAsrHTTP)


class OrdinaryASRFixture:
    """Single bounded ordinary ASR batch. All audio remains in this process.

    submit() queues a trusted immutable source snapshot without doing I/O.
    run_one() belongs to one worker. A sealed final can replace an unstarted
    prefix, or wait behind a held preview. A preview never dispatches a task.
    A new actual source activity supersedes old results; an unknown/rejected
    request retires the batch rather than retrying or silently falling back.
    """
    def __init__(self,transport,*,owner,source,epoch,current,activity_current,
                 snapshot_current,retire_ingress,deadline,max_activities=3,
                 max_attempts=4,max_upload_frames=MAX_UPLOAD_FRAMES,
                 max_rounded_seconds=MAX_ROUNDED_SECONDS,preview=False):
        now=time.monotonic()
        if (not owned_asr_transport(transport) or any(x is None for x in (owner,source,epoch))
                or not all(callable(f) for f in (current,activity_current,snapshot_current,retire_ingress))
                or type(deadline) not in (int,float) or not math.isfinite(deadline)
                or not now<deadline<=now+MAX_SECONDS or type(preview) is not bool
                or type(max_activities) is not int or not 1<=max_activities<=3
                or type(max_attempts) is not int or not 1<=max_attempts<=MAX_ATTEMPTS
                or type(max_upload_frames) is not int or not 1<=max_upload_frames<=MAX_UPLOAD_FRAMES
                or type(max_rounded_seconds) is not int or not 1<=max_rounded_seconds<=MAX_ROUNDED_SECONDS):
            raise ValueError("bounded ordinary fixture only")
        self._transport=transport;self._owner,self._source,self._epoch=owner,source,epoch
        self._current,self._activity_current,self._snapshot_current=current,activity_current,snapshot_current
        self._retire_ingress=retire_ingress;self._deadline=deadline
        self._max_activities,self._max_attempts=max_activities,max_attempts
        self._max_upload_frames,self._max_seconds=max_upload_frames,max_rounded_seconds
        self._preview=preview;self._lease=object();self._lock=Lock();self._worker=Lock()
        self._started=False;self._opened=False;self._retired=False;self._reason=None
        self._close_known=None;self._ingress_known=None
        self._active=None;self._activities=0;self._ordinal=0
        self._pending=self._prefix=self._sealed=self._running=None
        self._caption=self._caption_proof=self._final=self._delivered=None
        self._prefix_used=False;self._ids=set()
        self._counts=dict(attempts=0,validated=0,prefixAttempts=0,finalAttempts=0,
             uploadFrames=0,uploadMs=0,uploadBytes=0,roundedUploadSeconds=0,
             partials=0,completeCandidates=0,discardedReplies=0)
        if transport.reserve(self._lease) is not True:raise ValueError("fixture already owned")

    @staticmethod
    def _yes(fn,*args):
        try:return fn(*args) is True
        except Exception:return False

    def _fail(self,reason):
        self.revoke(self._owner,reason);return False

    def _live(self):
        with self._lock:
            if self._retired or not self._started:return False
        if time.monotonic()>=self._deadline:return self._fail("expired")
        if not self._yes(self._current,self._source,self._epoch):return self._fail("source_retired")
        with self._lock:
            if self._retired:return False
            expired=time.monotonic()>=self._deadline
        return self._fail("expired") if expired else True

    def _ready(self):
        if not self._live():return False
        with self._lock:
            if not self._opened or self._retired:return False
        if not self._yes(self._transport.current,self._lease):return self._fail("unknown_io")
        with self._lock:
            if self._retired:return False
            expired=time.monotonic()>=self._deadline
        return self._fail("expired") if expired else True

    def start(self,owner,*,confirmed,awake):
        if owner is not self._owner or confirmed is not True or awake is not True:return False
        if time.monotonic()>=self._deadline:return self._fail("expired")
        if not self._yes(self._current,self._source,self._epoch):return self._fail("source_retired")
        with self._lock:
            if self._started or self._retired:return False
            self._started=True
        if not self._live():return False
        if not self._yes(self._transport.open,self._lease):return self._fail("unknown_io")
        with self._lock:
            if self._retired:return False
            self._opened=True
        return self._ready()

    def begin(self,owner,ordinal,first_sequence):
        if owner is not self._owner or not self._ready():return None
        if (type(ordinal) is not int or not 0<ordinal<2**53
                or type(first_sequence) is not int or not 0<first_sequence<2**53):return None
        a=Activity(self._source,self._epoch,ordinal,first_sequence)
        if not self._yes(self._activity_current,a):return None
        with self._lock:
            if self._retired or ordinal<=self._ordinal:return None
            if self._activities>=self._max_activities:budget=False
            else:
                budget=True;self._active=a;self._ordinal=ordinal;self._activities+=1
                self._pending=self._prefix=self._sealed=self._caption=self._caption_proof=None
                self._final=self._delivered=None
        if not budget:self._fail("budget");return None
        return a

    def _snapshot_live(self,snapshot):
        if not self._ready():return False
        with self._lock:
            if self._retired or snapshot.activity is not self._active:return False
        if not (self._yes(self._activity_current,snapshot.activity)
                and self._yes(self._snapshot_current,snapshot)):return False
        # A trusted source receipt check may have waited for its reader.
        # Do not let that wait stretch the original fixed deadline, or turn
        # a superseded activity into a current request/candidate.
        if not self._ready():return False
        with self._lock:
            return (not self._retired and snapshot.activity is self._active
                    and time.monotonic()<self._deadline)

    def _fits(self,frames,complete):
        attempts=self._counts["attempts"]+1
        frames_total=self._counts["uploadFrames"]+frames
        seconds=self._counts["roundedUploadSeconds"]+(frames*30+999)//1000
        if not complete:
            # Optional prefix cannot consume the bounded current final's
            # worst case allowance, even if that final is not yet sealed.
            attempts+=1;frames_total+=MAX_SEGMENT_FRAMES
            seconds+=(MAX_SEGMENT_FRAMES*30+999)//1000
        return (attempts<=self._max_attempts and frames_total<=self._max_upload_frames
                and seconds<=self._max_seconds)

    def submit(self,owner,snapshot):
        if owner is not self._owner or not self._ready():return False
        if (type(snapshot) is not BatchSnapshot or type(snapshot.activity) is not Activity
                or type(snapshot.complete) is not bool or snapshot.receipt is None
                or type(snapshot.first_sequence) is not int or type(snapshot.last_sequence) is not int
                or not 0<snapshot.first_sequence<=snapshot.last_sequence<2**53
                or snapshot.first_sequence!=snapshot.activity.first_sequence
                or type(snapshot.pcm) is not bytes or not 0<len(snapshot.pcm)<=MAX_SEGMENT_FRAMES*FRAME_BYTES
                or len(snapshot.pcm)%FRAME_BYTES
                or len(snapshot.pcm)!=(snapshot.last_sequence-snapshot.first_sequence+1)*FRAME_BYTES):
            return self._fail("snapshot_invalid")
        frames=len(snapshot.pcm)//FRAME_BYTES
        if not self._snapshot_live(snapshot):return False
        reason=None
        with self._lock:
            if self._retired or snapshot.activity is not self._active or self._sealed is not None:return False
            if snapshot.complete:
                p=self._prefix
                if p is not None and (snapshot.last_sequence<p.last_sequence
                        or not snapshot.pcm.startswith(p.pcm)):
                    reason="snapshot_invalid"
                else:
                    self._sealed=snapshot;self._pending=snapshot
                    self._caption=self._caption_proof=None
            else:
                if (not self._preview or self._prefix_used or self._prefix is not None
                        or frames<MIN_PREFIX_FRAMES or not self._fits(frames,False)):return False
                self._prefix=snapshot;self._pending=snapshot
        return self._fail(reason) if reason else True

    def run_one(self,owner):
        """Run one admitted synthetic HTTP call; returns only current interim.

        Reservation is irreversible before post. A revoked in-flight receipt
        can never publish, and unknown/malformed/rejected receipt never retries.
        """
        if owner is not self._owner or not self._worker.acquire(blocking=False):return None
        snapshot=None
        try:
            if not self._ready():return None
            with self._lock:snapshot=self._pending
            if snapshot is None:return None
            if not self._snapshot_live(snapshot):
                with self._lock:
                    if self._pending is snapshot:self._pending=None
                return None
            frames=len(snapshot.pcm)//FRAME_BYTES
            try:request=_request(snapshot.pcm)
            except ValueError:self._fail("snapshot_invalid");return None
            with self._lock:
                if (self._retired or self._pending is not snapshot or snapshot.activity is not self._active):
                    return None
                allowed=self._fits(frames,snapshot.complete)
                if allowed:
                    self._pending=None;self._running=snapshot
                    self._counts["attempts"]+=1
                    self._counts["uploadFrames"]+=frames
                    self._counts["uploadMs"]+=frames*30
                    self._counts["uploadBytes"]+=len(request.body)
                    self._counts["roundedUploadSeconds"]+=(frames*30+999)//1000
                    self._counts["finalAttempts" if snapshot.complete else "prefixAttempts"]+=1
                    if not snapshot.complete:self._prefix_used=True
                elif not snapshot.complete:
                    self._pending=None
                    return None
            if not allowed:self._fail("budget");return None
            # Source, epoch and exact immutable receipt checked again after
            # reservation, before the only possible observation at receiver.
            if not self._snapshot_live(snapshot):return None
            try:
                if type(self._transport) is MemoryAsrHTTP:
                    response=self._transport.post(self._lease,request)
                else:
                    response=self._transport.post(self._lease,request,
                        before_send=lambda:self._snapshot_live(snapshot),receipt_current=self._ready,
                        deadline=self._deadline)
            except Exception:self._fail("unknown_io");return None
            if response is None:self._fail("unknown_io");return None
            if not self._ready():return None
            result,reason=_decode(response,frames)
            if reason:self._fail(reason);return None
            request_id,transcript=result
            with self._lock:
                if self._retired:return None
                duplicate=request_id in self._ids
                if not duplicate:
                    self._ids.add(request_id);self._counts["validated"]+=1
            if duplicate:self._fail("protocol_invalid");return None
            # A source-sealed final supersedes a stale prefix snapshot; the
            # known response counts, but no interim may overwrite it.
            fresh=self._snapshot_live(snapshot)
            candidate=Transcript(snapshot.activity,transcript,snapshot.complete)
            with self._lock:
                if self._retired:return None
                if (not fresh or self._active is not snapshot.activity
                        or (not snapshot.complete and self._sealed is not None)):
                    self._counts["discardedReplies"]+=1;return None
                if snapshot.complete:
                    if self._sealed is snapshot:self._final=candidate
                    else:self._counts["discardedReplies"]+=1
                    return None
                self._caption,self._caption_proof=candidate,snapshot
                self._counts["partials"]+=1
                return candidate
        finally:
            with self._lock:
                if self._running is snapshot:self._running=None
            self._worker.release()

    def caption_current(self,owner,caption):
        if owner is not self._owner:return False
        with self._lock:
            s=self._caption_proof
            if caption is None or self._caption is not caption or s is None:return False
        if not self._snapshot_live(s):return False
        with self._lock:return (not self._retired and self._caption is caption and self._sealed is None
                                and time.monotonic()<self._deadline)

    def take_final(self,owner,activity):
        if owner is not self._owner:return None
        with self._lock:
            c,s=self._final,self._sealed
            if c is None or s is None or c.activity is not activity:return None
        if not self._snapshot_live(s):return None
        with self._lock:
            if (self._retired or self._final is not c or self._sealed is not s
                    or time.monotonic()>=self._deadline):return None
            self._final=None;self._delivered=c;self._counts["completeCandidates"]+=1
            return c

    def candidate_current(self,owner,candidate):
        if owner is not self._owner:return False
        with self._lock:
            s=self._sealed
            if candidate is None or self._delivered is not candidate or s is None:return False
        if not self._snapshot_live(s):return False
        with self._lock:return (not self._retired and self._delivered is candidate and self._sealed is s
                                and time.monotonic()<self._deadline)

    def revoke(self,owner,reason="withdrawn"):
        if owner is not self._owner or type(reason) is not str or reason not in _REASONS:return False
        with self._lock:
            if self._retired:return False
            self._retired=True;self._reason=reason;self._active=None
            self._pending=self._prefix=self._sealed=self._running=None
            self._caption=self._caption_proof=self._final=self._delivered=None
            self._ids.clear()
        close=self._yes(self._transport.abort,self._lease)
        ingress=self._yes(self._retire_ingress)
        with self._lock:self._close_known=close;self._ingress_known=ingress
        return True

    def report(self):
        with self._lock:
            return {**self._counts,"fixture":True,"opened":self._opened,"activities":self._activities,
                    "retired":self._retired,"reason":self._reason,"localCloseKnown":self._close_known,
                    "ingressRetireKnown":self._ingress_known}
