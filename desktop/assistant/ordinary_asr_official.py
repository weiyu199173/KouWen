"""Fixed official ordinary ASR transport, gated by NEW direct native consent.

No default caller. The one actual official endpoint is selected only by the
new native approval and its exact original fresh-source grant, not a bool,
fixture port, old text-only permission, or externally supplied URL. Actual
service is NOT used by the software tests. No local audio files, proxy,
redirect, retry, SDK credential, raw provider error, or new task authority.
"""
from dataclasses import dataclass,field
from http.client import HTTPSConnection
import ssl
from threading import Lock
import time

from .ordinary_audio_consent import OrdinaryAudioApproval,OrdinaryCaptureGrant,DirectAudioSnapshot
from .ordinary_asr import FRAME_BYTES,MAX_SEGMENT_FRAMES,_request,_decode
from .ordinary_asr_wire import LoopbackAsrHTTP

OFFICIAL_HOST="api.deepseek.com"
OFFICIAL_PORT=443
# PATH/multipart body and response parser are the same already tested
# canonical implementation. Only this exact class replaces the fixture's
# synthetic header after a new native approval + real source receipt.


@dataclass(frozen=True,eq=False,slots=True)
class OrdinaryAudioTranscript:
    snapshot:DirectAudioSnapshot=field(repr=False)
    text:str=field(repr=False)
    final:bool


class OfficialAsrAccess(LoopbackAsrHTTP):
    """Separately scoped real ASR cap; one native-approved original utterance.

    Uses the already tested fixed request/socket lifecycle, not the old fake
    transport authority. The fixture's public post/reserve/open are not
    permits. Only send_snapshot can reserve a new attempt under the actual
    source proof. A final remains a candidate for the original Host, not
    an automatic DSH action or general audio access.
    """
    def __init__(self,approval,owner,grant):
        if (type(approval) is not OrdinaryAudioApproval or approval.real is not True
                or type(owner) is not object or type(grant) is not OrdinaryCaptureGrant
                or not approval.native_current(owner) or not approval.current(owner,grant)
                or not approval.dsh_current(owner,approval._dsh_access)):
            raise ValueError("new real native audio scope and actual fresh capture required")
        key=approval.take_key(owner,"asr")
        if key is None:raise ValueError("audio credential unavailable")
        self._approval,self._audio_owner,self._grant=approval,owner,grant
        self._dsh_access=approval._dsh_access
        self._key=key;self._lease=object()
        self._init_wire()
        self._state=Lock();self._worker=Lock()
        self._retired=False;self._ordinal=None;self._prefix=None;self._sealed=None
        self._partial=self._final=self._delivered=None;self._ids=set()
        self._attempts=self._frames=self._rounded=self._validated=0
        self._failure=None;self._last_status=None;self._skipped_prefix=0
        if (not super().reserve(self._lease) or not super().open(self._lease)
                or not approval.register_asr_retire(owner,self._retire_transport)):
            self.revoke(owner);raise ValueError("audio scope unavailable")

    def _listener_current(self):
        # Local latch only, safe while shared wire mutex is held. Actual
        # source proof checked outside that mutex by before/receipt_current.
        return self._approval.is_current(self._audio_owner)

    def _request_frame_limit(self):
        # This is the exact independently consented source cap, not a
        # requester-selected packet field or a general wire expansion.
        return self._approval.max_segment_frames

    def _connection_for(self,deadline):
        # No supplied host, port, path, proxy or context. Standard CA/host
        # verification. Connection is only made inside the inherited guarded
        # post after the exact source snapshot check.
        return HTTPSConnection(OFFICIAL_HOST,OFFICIAL_PORT,timeout=self._timeout(deadline),
                               context=ssl.create_default_context())

    def _request_headers(self,request):
        headers=super()._request_headers(request)
        key=self._key
        if key is None:raise ValueError("audio scope retired")
        headers["Authorization"]="Bearer "+key
        return headers

    def _response_safe(self,data):
        key=self._key
        return key is not None and key.encode("ascii") not in data and super()._response_safe(data)

    # These inherited private wire lease operations are not exposed as an
    # alternate actual audio caller. No arbitrary raw bytes/proposed request.
    def reserve(self,*args,**kwargs):return False
    def open(self,*args,**kwargs):return False
    def post(self,*args,**kwargs):return None

    def _current(self):
        with self._state:
            if self._retired:return False
        return (self._approval.dsh_current(self._audio_owner,self._dsh_access)
                and self._approval.current(self._audio_owner,self._grant))

    def _snapshot_current(self,s):
        return self._current() and self._approval.snapshot_current(self._audio_owner,self._grant,s)

    def _fits(self,n,complete):
        # Optional prefix is allowed only if this one final's worst case
        # remains covered. Independent ASR and DSH budgets never exchanged.
        reserve=0 if complete else self._approval.max_segment_frames
        seconds=(n*30+999)//1000+(0 if complete else (reserve*30+999)//1000)
        return (self._attempts+(1 if complete else 2)<=self._approval.max_attempts
                and self._frames+n+reserve<=self._approval.max_upload_frames
                and self._rounded+seconds<=self._approval.max_rounded_seconds)

    def _fail_closed(self,owner,reason):
        # Fixed, content-free QA receipt. Never emit remote errors, header
        # values, speech, identifiers or provider response contents.
        with self._state:
            if self._failure is None:self._failure=reason
        self.revoke(owner)

    def _skip_prefix(self):
        with self._state:self._skipped_prefix+=1

    def send_snapshot(self,owner,snapshot):
        """Worker only. One real send when and only when new grant is current.

        Returns only a normalized current interim. Complete result is held
        for one explicit take_final and the existing original Host gate.
        """
        if owner is not self._audio_owner or not self._worker.acquire(blocking=False):return None
        try:
            if not self._current():self._fail_closed(owner,"audio_scope_retired");return None
            if type(snapshot) is not DirectAudioSnapshot or not self._snapshot_current(snapshot):return None
            n=len(snapshot.pcm)//FRAME_BYTES
            try:request=_request(snapshot.pcm)
            except ValueError:self._fail_closed(owner,"snapshot_invalid");return None
            with self._state:
                if self._retired or self._sealed is not None:return None
                invalid=(self._ordinal is not None and self._ordinal!=snapshot.ordinal
                         or snapshot.complete and self._prefix is not None and
                           (snapshot.first_sequence!=self._prefix.first_sequence
                            or snapshot.last_sequence<self._prefix.last_sequence
                            or not snapshot.pcm.startswith(self._prefix.pcm)))
                if not snapshot.complete and self._prefix is not None:return None
                if not invalid and self._fits(n,snapshot.complete):
                    self._ordinal=snapshot.ordinal
                    if snapshot.complete:self._sealed=snapshot;self._partial=None
                    else:self._prefix=snapshot
                    self._attempts+=1;self._frames+=n;self._rounded+=(n*30+999)//1000
                    reserved=True
                else:reserved=False
            if invalid or not reserved and snapshot.complete:
                self._fail_closed(owner,"snapshot_invalid" if invalid else "budget");return None
            if not reserved:return None
            if not self._snapshot_current(snapshot):
                # Optional prefix may be replaced by the actual final before
                # send. Its reservation remains spent; no prefix retry.
                if not snapshot.complete and self._current():self._skip_prefix();return None
                self._fail_closed(owner,"snapshot_retired");return None
            denied=self._no_post_denials();posts=super().report()["postAttempts"]
            response=super().post(self._lease,request,before_send=lambda:self._snapshot_current(snapshot),
                                  receipt_current=self._current,deadline=self._grant.deadline)
            if response is None:
                after=super().report()
                if (not snapshot.complete and self._no_post_denials()==denied+1
                        and after["postAttempts"]==posts and after["drained"] is True
                        and super().current(self._lease) and self._current()
                        and not self._snapshot_current(snapshot)):
                    # Exact source superseded its provisional snapshot after
                    # local reservation/possibly verified TLS, but before
                    # the actual POST. Known local exit and no send only;
                    # the same original final may still spend its reserved
                    # allowance. Network/unknown outcomes still close.
                    self._skip_prefix();return None
                self._fail_closed(owner,"wire_unconfirmed");return None
            with self._state:
                if type(response.status) is int and 100<=response.status<=599:self._last_status=response.status
            if not self._current():self._fail_closed(owner,"audio_scope_retired");return None
            result,reason=_decode(response,n)
            if reason:self._fail_closed(owner,reason);return None
            rid,text=result
            key=self._key
            with self._state:
                duplicate=self._retired or rid in self._ids or key is None or key in rid or key in text
                if not duplicate:self._ids.add(rid);self._validated+=1
            if duplicate:self._fail_closed(owner,"protocol_invalid");return None
            # A final selected while a prefix is in flight supersedes that
            # interim; its known receipt counts, but words are not published.
            if not self._snapshot_current(snapshot):return None
            receipt=OrdinaryAudioTranscript(snapshot,text,snapshot.complete)
            with self._state:
                if self._retired:return None
                if snapshot.complete:self._final=receipt;return None
                self._partial=receipt;return receipt
        finally:self._worker.release()

    def caption_current(self,owner,receipt):
        with self._state:
            if (owner is not self._audio_owner or receipt is None or self._partial is not receipt
                    or self._retired or self._sealed is not None):return False
        return self._snapshot_current(receipt.snapshot)

    def take_final(self,owner):
        with self._state:
            c=self._final
            if owner is not self._audio_owner or self._retired or c is None:return None
        if not self._snapshot_current(c.snapshot):return None
        with self._state:
            if self._retired or self._final is not c:return None
            self._final=None;self._delivered=c;return c

    def candidate_current(self,owner,receipt):
        with self._state:
            if owner is not self._audio_owner or self._retired or receipt is None or self._delivered is not receipt:return False
        return self._snapshot_current(receipt.snapshot)

    def _retire_transport(self):
        with self._state:
            if self._retired:return False
            self._retired=True;self._key=None
            self._prefix=self._sealed=self._partial=self._final=self._delivered=None;self._ids.clear()
        super().abort(self._lease);return True

    def revoke(self,owner):
        if owner is not self._audio_owner:return False
        # This first-test ASR failure/withdrawal retires the shared audio
        # scope; original independent DSH task admission still has its own
        # gate. No remote cancel/deletion guarantee.
        changed=self._approval.revoke(owner)
        return self._retire_transport() or changed

    def report(self):
        wire=super().report()
        with self._state:
            return dict(attempts=self._attempts,validated=self._validated,uploadFrames=self._frames,
                        roundedUploadSeconds=self._rounded,retired=self._retired,
                        failureReason=self._failure,lastHttpStatus=self._last_status,
                        skippedPrefixBeforePost=self._skipped_prefix,
                        connectionAttempts=wire["connectionAttempts"],postAttempts=wire["postAttempts"],
                        drained=wire["drained"],officialEndpoint=True)
