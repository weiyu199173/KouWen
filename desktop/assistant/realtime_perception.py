"""Bounded external-perception interface, deliberately memory-fixture only.

No real provider, socket, key, recorder, screen, playback, files, or task
runtime. The original Capture owner supplies exact current source receipts;
only its transport worker calls begin/send/end/poll/take. A future provider
adapter must prove its own genuine *input* item final and ordered mapping;
model turnComplete, assistant text/audio, tools and unknown events cannot
create one. A final transcript is a candidate, never an execution permit.
"""
from collections import deque
from dataclasses import dataclass, field
from threading import Lock
import math
import time
import unicodedata


FRAME_BYTES=960  # mono PCM16LE, 16 kHz, 30 ms; no ADC/physical-time claim
MAX_TEXT=320
MAX_FRAMES=3000  # fixture hard bound only; not a real provider cost promise
MAX_SECONDS=90
_REASONS=frozenset(("withdrawn","muted","stop","source_retired","owner_changed",
    "expired","interrupted","disconnected","backpressure","frame_invalid",
    "endpoint_invalid","protocol_invalid","unknown_io","budget","unconfirmed"))


@dataclass(frozen=True, eq=False, slots=True)
class Activity:
    source:object=field(repr=False)
    epoch:object=field(repr=False)
    ordinal:int
    first_sequence:int


@dataclass(frozen=True, slots=True)
class AudioChunk:
    """Trusted adapter maps an existing ingress ticket into this envelope."""
    activity:Activity=field(repr=False)
    sequence:int
    pcm:bytes=field(repr=False)
    receipt:object=field(repr=False)


@dataclass(frozen=True, slots=True)
class InputEvent:
    """Only a normalized provider *input* event, not raw provider JSON.

    In this fixture, the local activity object stands for a verified provider
    item's binding. A real adapter must never build it from untrusted model
    IDs, turnComplete, or guessed transcription finality. Text is the current
    full snapshot, not a delta whose ordering we would have to guess.
    """
    activity:Activity=field(repr=False)
    serial:int
    kind:str
    text:str=field(default="",repr=False)


@dataclass(frozen=True, slots=True)
class Transcript:
    activity:Activity=field(repr=False)
    text:str=field(repr=False)
    final:bool


@dataclass(frozen=True, slots=True)
class _Outgoing:
    kind:str
    activity:Activity=field(repr=False)
    sequence:int
    pcm:bytes=field(default=b"",repr=False)


def _text(value):
    return (type(value) is str and 0<len(value.strip())<=MAX_TEXT and len(value)<=MAX_TEXT
            and not any(unicodedata.category(c) in ("Cc","Cf","Cs","Zl","Zp") for c in value))


class MemoryRealtimeTransport:
    """Owned fake endpoint; bounded RAM only, no endpoint/sockets or retries."""
    def __init__(self, capacity=8):
        if type(capacity) is not int or not 1<=capacity<=16:raise ValueError("bounded fixture transport")
        self._lock=Lock();self._capacity=capacity
        self._lease=None;self._opened=False;self._closed=False;self._fault=None
        self._out=deque();self._in=deque()

    def reserve(self,lease):
        # Local identity only, no connection or queued bytes before start.
        with self._lock:
            if self._closed or self._lease is not None:return False
            self._lease=lease
            return True

    def open(self,lease):
        with self._lock:
            if self._closed or self._opened or self._lease is not lease:return False
            self._opened=True
            return True

    def send(self,lease,packet):
        with self._lock:
            if self._closed or not self._opened or self._lease is not lease or self._fault is not None:return False
            if (type(packet) is not _Outgoing or type(packet.activity) is not Activity
                    or type(packet.kind) is not str or packet.kind not in ("begin","audio","end")
                    or type(packet.sequence) is not int or not 0<packet.sequence<2**53
                    or type(packet.pcm) is not bytes
                    or len(packet.pcm)!=(FRAME_BYTES if packet.kind=="audio" else 0)):
                self._fault="protocol_invalid";self._out.clear();self._in.clear()
                return False
            if len(self._out)>=self._capacity:
                self._fault="backpressure"
                self._out.clear();self._in.clear()
                return False
            self._out.append(packet)
            return True

    def take_sent(self):
        """Synthetic observer reads one sent packet; never persists media."""
        with self._lock:return self._out.popleft() if self._out else None

    def inject(self,event):
        """Fixture produces an input event; no model/assistant command route."""
        with self._lock:
            if self._closed or not self._opened or self._lease is None or self._fault is not None:return False
            if (type(event) is not InputEvent or type(event.text) is not str
                    or type(event.kind) is not str or not 0<len(event.kind)<=32
                    or type(event.serial) is not int or not 0<event.serial<2**53
                    or len(event.text)>MAX_TEXT or len(self._in)>=self._capacity):
                self._fault="backpressure" if len(self._in)>=self._capacity else "protocol_invalid"
                self._out.clear();self._in.clear()
                return False
            self._in.append(event)
            return True

    def receive(self,lease):
        with self._lock:
            if self._closed or not self._opened or self._lease is not lease:return None
            return self._in.popleft() if self._in else None

    def fault(self,lease):
        with self._lock:
            if self._closed or not self._opened or self._lease is not lease:return "disconnected"
            return self._fault

    def disconnect(self):
        with self._lock:
            self._closed=True;self._fault="disconnected"
            self._out.clear();self._in.clear()

    def abort(self,lease):
        # Pre-open revocation latches too. Unknown other ownership cannot
        # close a different lease; the same one is permanent.
        with self._lock:
            if self._lease is not lease:return False
            self._closed=True;self._out.clear();self._in.clear()
            return True


class RealtimePerception:
    """One explicitly approved source/epoch; no automatic open or reconnect.

    current(source,epoch), activity_current(activity), frame_current(chunk) and endpoint_current(...)
    are trusted in-process witnesses supplied by the original owner. The
    ordinary ordered fixture is not proof of physical post-wake audio. No
    real transport can enter this class. Keep Capture reader work separate:
    send_audio/poll run on the transport worker, not a device callback.
    """
    def __init__(self,transport,*,owner,source,epoch,current,activity_current,frame_current,endpoint_current,retire_ingress,
                 deadline,max_frames,max_activities=3):
        now=time.monotonic()
        if (type(transport) is not MemoryRealtimeTransport or owner is None or source is None or epoch is None
                or not all(callable(f) for f in (current,activity_current,frame_current,endpoint_current,retire_ingress))
                or type(deadline) not in (float,int) or not now<deadline<=now+MAX_SECONDS
                or not math.isfinite(deadline) or type(max_frames) is not int or not 1<=max_frames<=MAX_FRAMES
                or type(max_activities) is not int or not 1<=max_activities<=3):
            raise ValueError("explicit bounded memory fixture required")
        self._transport=transport;self._owner,self._source,self._epoch=owner,source,epoch
        self._current,self._activity_current=current,activity_current
        self._frame_current,self._endpoint_current=frame_current,endpoint_current
        self._retire_ingress=retire_ingress;self._ingress_retired=None
        self._deadline,self._max_frames,self._max_activities=deadline,max_frames,max_activities
        self._lock=Lock();self._worker=Lock();self._lease=object()
        self._started=False;self._opened=False;self._retired=False;self._reason=None;self._close_known=None
        self._activity=None;self._activities=[];self._ordinal=0;self._next=0;self._serial=0
        self._sealed=False;self._endpoint=None;self._final=None;self._partial=None
        self._delivered=None;self._delivered_endpoint=None
        self._counts=dict(controlAttempts=0,audioAttempts=0,audioAccepted=0,
                          partials=0,completeCandidates=0,oldEvents=0)
        if transport.reserve(self._lease) is not True:raise ValueError("fixture owner already assigned")

    def _owner_is(self,owner):return owner is self._owner

    @staticmethod
    def _yes(fn,*args):
        try:return fn(*args) is True
        except Exception:return False

    def _live(self):
        with self._lock:
            if self._retired or not self._started:return False
            expired=time.monotonic()>=self._deadline
        if expired:
            self.revoke(self._owner,"expired");return False
        if not self._yes(self._current,self._source,self._epoch):
            self.revoke(self._owner,"source_retired");return False
        with self._lock:
            if self._retired:return False
            expired=time.monotonic()>=self._deadline
        if expired:return self._fail("expired")
        return True

    def start(self,owner,*,confirmed,awake):
        # Owner chooses external-audio permission independently of local
        # wake. Actual provider and physical device proof remain unavailable.
        if not self._owner_is(owner) or confirmed is not True or awake is not True:return False
        if time.monotonic()>=self._deadline:return self._fail("expired")
        if not self._yes(self._current,self._source,self._epoch):return self._fail("source_retired")
        with self._lock:
            if self._started or self._retired:return False
            self._started=True
        if not self._live():return False
        if not self._yes(self._transport.open,self._lease):
            self.revoke(owner,"unknown_io");return False
        with self._lock:self._opened=True
        if not self._live():
            self.revoke(owner,"source_retired");return False
        return True

    def _fail(self,reason):
        self.revoke(self._owner,reason)
        return False

    def _ready(self):
        if not self._live():return False
        with self._lock:
            if not self._opened or self._retired:return False
            active=self._activity
        if active is not None and not self._yes(self._activity_current,active):
            return self._fail("interrupted")
        try:fault=self._transport.fault(self._lease)
        except Exception:return self._fail("unknown_io")
        if fault is not None:return self._fail(fault if type(fault) is str and fault in _REASONS else "protocol_invalid")
        return True

    def _send(self,packet,*,check=None):
        if not self._ready():return False
        if check is not None and not self._yes(check):return self._fail("frame_invalid")
        with self._lock:
            if self._retired:return False
            name="audioAttempts" if packet.kind=="audio" else "controlAttempts"
            self._counts[name]+=1  # spent before uncertain send, no retry
        if not self._ready():return False
        if check is not None and not self._yes(check):return self._fail("frame_invalid")
        if not self._yes(self._transport.send,self._lease,packet):
            try:fault=self._transport.fault(self._lease)
            except Exception:fault=None
            return self._fail(fault if type(fault) is str and fault in _REASONS else "unknown_io")
        if not self._ready():return False
        if check is not None and not self._yes(check):return self._fail("frame_invalid")
        if packet.kind=="audio":
            with self._lock:
                if self._retired:return False
                self._counts["audioAccepted"]+=1
        return True

    def begin(self,owner,ordinal,first_sequence):
        if not self._owner_is(owner):return None
        # A slow/overlapping worker is not allowed to build another turn.
        # revoke() itself does NOT acquire this worker lock.
        if not self._worker.acquire(blocking=False):
            self._fail("interrupted");return None
        try:
            if not self._ready():return None
            reason=None
            with self._lock:
                if self._retired:return None
                if self._activity is not None:reason="interrupted"
                elif (type(ordinal) is not int or not self._ordinal<ordinal<2**53
                        or type(first_sequence) is not int or not 0<first_sequence<2**53):
                    reason="frame_invalid"
                elif len(self._activities)>=self._max_activities or self._counts["audioAttempts"]>=self._max_frames:
                    reason="budget"
                else:
                    active=Activity(self._source,self._epoch,ordinal,first_sequence)
                    self._activity=active;self._activities.append(active)
                    self._ordinal,self._next,self._serial=ordinal,first_sequence,0
                    self._sealed=False;self._endpoint=None;self._final=self._partial=None
                    self._delivered=self._delivered_endpoint=None
            if reason is not None:self._fail(reason);return None
            return active if self._send(_Outgoing("begin",active,first_sequence)) else None
        finally:self._worker.release()

    def send_audio(self,owner,chunk):
        if not self._owner_is(owner):return False
        if not self._worker.acquire(blocking=False):return self._fail("backpressure")
        try:
            if not self._ready():return False
            with self._lock:
                valid=(not self._retired and type(chunk) is AudioChunk and self._activity is not None
                       and chunk.activity is self._activity and not self._sealed
                       and type(chunk.sequence) is int and chunk.sequence==self._next
                       and type(chunk.pcm) is bytes and len(chunk.pcm)==FRAME_BYTES
                       and chunk.receipt is not None)
                budget=self._counts["audioAttempts"]<self._max_frames
            if not valid:return self._fail("frame_invalid")
            if not budget:return self._fail("budget")
            if not self._send(_Outgoing("audio",chunk.activity,chunk.sequence,chunk.pcm),
                              check=lambda:self._yes(self._frame_current,chunk)):return False
            with self._lock:
                if self._retired or self._activity is not chunk.activity:return False
                self._next+=1
                return True
        finally:self._worker.release()

    def seal(self,owner,activity,last_sequence,endpoint):
        """Real local complete-end witness as well as remote final required."""
        if not self._owner_is(owner):return False
        if not self._worker.acquire(blocking=False):return self._fail("backpressure")
        try:
            if not self._ready():return False
            with self._lock:
                valid=(not self._retired and self._activity is not None and activity is self._activity
                       and not self._sealed and endpoint is not None
                       and type(last_sequence) is int and last_sequence==self._next-1
                       and last_sequence>=activity.first_sequence)
            check=lambda:self._yes(self._endpoint_current,activity,last_sequence,endpoint)
            if not valid or not check():return self._fail("endpoint_invalid")
            if not self._send(_Outgoing("end",activity,last_sequence),check=check):return False
            with self._lock:
                if self._retired or self._activity is not activity:return False
                self._endpoint=(last_sequence,endpoint);self._sealed=True
                return True
        finally:self._worker.release()

    def poll(self,owner):
        """Only interim text may leave here; a final stays pending until take_final()."""
        if not self._owner_is(owner):return None
        if not self._worker.acquire(blocking=False):self._fail("backpressure");return None
        try:
            if not self._ready():return None
            try:event=self._transport.receive(self._lease)
            except Exception:self._fail("unknown_io");return None
            if event is None:
                self._ready()  # distinguish a quiet transport from fault/close
                return None
            if not self._ready():return None
            reason=None
            with self._lock:
                if self._retired:return None
                if type(event) is not InputEvent:
                    reason="protocol_invalid"
                elif event.kind=="disconnected":
                    reason="disconnected"
                elif event.activity is not self._activity:
                    if any(event.activity is old for old in self._activities):
                        self._counts["oldEvents"]+=1;return None
                    reason="protocol_invalid"
                elif event.kind=="interrupted":
                    reason="interrupted"
                elif (self._activity is None or type(event.serial) is not int
                      or event.serial!=self._serial+1 or not _text(event.text)
                      or self._final is not None):
                    reason="protocol_invalid"
                elif event.kind=="input_partial":
                    self._serial=event.serial
                    self._partial=Transcript(event.activity,event.text,False)
                    self._counts["partials"]+=1
                    return self._partial
                elif event.kind=="input_final" and self._sealed:
                    self._serial=event.serial;self._partial=None
                    self._final=Transcript(event.activity,event.text,True)
                    return None
                else:
                    # Includes model output, audio, image, tool and a mere
                    # model turnComplete or user final before local endpoint.
                    reason="protocol_invalid"
            self._fail(reason);return None
        finally:self._worker.release()

    def take_final(self,owner,activity):
        """One complete current local + normalized input receipt. Not intent/authority."""
        if not self._owner_is(owner):return None
        if not self._worker.acquire(blocking=False):self._fail("backpressure");return None
        try:
            if not self._ready():return None
            with self._lock:
                if self._retired or self._activity is not activity or self._final is None or not self._sealed:return None
                final, proof=self._final,self._endpoint
            if proof is None or not self._yes(self._endpoint_current,activity,*proof):
                self._fail("endpoint_invalid");return None
            if not self._ready():return None
            with self._lock:
                if self._retired or self._activity is not activity or self._final is not final:return None
                # Keep one exact ephemeral delivery witness so the actual
                # owner can recheck just before its own existing Host gate.
                # No duplicate take, replay, or history.
                self._delivered,self._delivered_endpoint=final,proof
                self._final=self._partial=self._endpoint=self._activity=None;self._sealed=False
                self._counts["completeCandidates"]+=1
                return final
        finally:self._worker.release()

    def caption_current(self,owner,observation):
        """A returned interim may have raced a local veto before display."""
        if not self._owner_is(owner) or not self._ready():return False
        with self._lock:
            return not self._retired and self._partial is not None and self._partial is observation

    def candidate_current(self,owner,candidate):
        """Read-only witness before the original owner uses a delivered final.

        It is not authorization to transmit/operate. The original Host must
        itself recheck the same trusted local sources and actual task scope
        at acceptance and admission. A later activity/withdrawal/drop vetoes
        this witness; no re-delivery or restoration from a prior epoch.
        """
        if not self._owner_is(owner) or not self._ready():return False
        with self._lock:
            if self._retired or self._delivered is None or self._delivered is not candidate:return False
            proof=self._delivered_endpoint
        if not self._yes(self._activity_current,candidate.activity):
            return self._fail("interrupted")
        if proof is None or not self._yes(self._endpoint_current,candidate.activity,*proof):
            return self._fail("endpoint_invalid")
        if not self._ready():return False
        with self._lock:
            return not self._retired and self._delivered is candidate and self._delivered_endpoint is proof

    def revoke(self,owner,reason="withdrawn"):
        if not self._owner_is(owner) or type(reason) is not str or reason not in _REASONS:return False
        with self._lock:
            if self._retired:return False
            self._retired=True;self._reason=reason
            self._activity=self._final=self._partial=self._endpoint=None
            self._delivered=self._delivered_endpoint=None
            self._sealed=False
        # Own local veto precedes both closures. The Capture ingress owner
        # must supply its non-waiting local lane retire, never device/I/O or
        # a remote cancellation guarantee. Keep these two results distinct.
        result=self._yes(self._transport.abort,self._lease)
        ingress=self._yes(self._retire_ingress)
        with self._lock:self._close_known=result;self._ingress_retired=ingress
        return True

    def report(self):
        # Only local synthetic counts and fixed enums. Never expose a body,
        # provider identifier, audio, exception, user text, key or timestamp.
        with self._lock:
            return {**self._counts,"fixture":True,"opened":self._opened,"activities":len(self._activities),
                    "retired":self._retired,"reason":self._reason,"localCloseKnown":self._close_known,
                    "ingressRetireKnown":self._ingress_retired}
