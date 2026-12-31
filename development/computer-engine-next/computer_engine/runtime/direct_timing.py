"""Opt-in aggregate measurements in the original native owner; no media or task store."""
from collections import Counter,deque
from math import ceil,isfinite
from threading import Lock
from time import monotonic_ns
import json
from copy import deepcopy
from .visual_grounding import (GEOMETRY_WINDOW,checked_geometry_record,VISUAL_WINDOW,
    checked_proposal_record,checked_image_post_record,proposal_geometry)

MARKER="KOUWEN_DIRECT_TIMINGS_V1"
PREFIX=b"kouwen-native-timings-v1 "
ROLES=("first","continuation","verify")
WINDOW=128
COUNTS=("postAttempt","responseHeaders","exhausted","strictVerified")
TRANSPORT_FAILURE_COUNTS=("http401","http402","http403","http404","http429","httpOther4xx","http5xx","httpOther",
    "networkTimeout","networkTransport","completeTransport","sseMalformed","sseMissingEnd","sseUnexpectedEnd",
    "sseChoiceRejected","sseProviderError","providerRetired","providerOther","consumerClosed","streamCancelled","streamOther")
PARSER_FAILURE_COUNTS=("firstHeaderFormat","firstHeaderJSON","firstHeaderVersion","firstHeaderFields",
    "firstHeaderTarget","firstHeaderRoute","firstHeaderBounds","firstParserProvider",
    "firstHeaderOrBodyRejected","firstBodyRejected","firstTerminalMissingHeader",
    "firstTerminalStreamRejected","firstTerminalBodyRejected",
    "firstShapeEmpty","firstShapePlainText","firstShapeIncompleteObject","firstShapeInvalidObject",
    "firstShapeAWithoutAnswer","firstShapeTaskHeaderOnly","firstShapeFenceIncomplete","firstShapeTrailingData")
VISUAL_LEASE_COUNTS={
    "authority":"firstVisualLeaseAuthority","original_mismatch":"firstVisualOriginalMismatch",
    "ring_evicted":"firstVisualRingEvicted","latest_mismatch":"firstVisualLatestMismatch",
    "initial_stale":"firstVisualInitialStale","readback":"firstVisualReadback",
    "deadline":"firstVisualDeadline","retired":"firstVisualRetired","clock_mismatch":"firstVisualClock",
    "epoch_mismatch":"firstVisualEpoch","no_frame":"firstVisualNoFrame","mapping_changed":"firstVisualMapping",
    "unretained_frame":"firstVisualHistoryEvicted","latest_expired":"firstVisualLatestExpired",
    "proposal_expired":"firstVisualProposalExpired","owner_witness_missing":"firstVisualWitnessMissing",
    "owner_witness_failed":"firstVisualWitnessFailed","changed_during_witness":"firstVisualRace",
    "target_unverified":"firstVisualTargetUnverified","content_changed":"firstVisualContentChanged",
    "no_original":"firstVisualNoOriginal","other":"firstVisualLeaseOther",
}
VISUAL_FAILURE_COUNTS=(*VISUAL_LEASE_COUNTS.values(),"firstVisualActionInvalid",
    "firstVisualActionVerb","firstVisualActionParse","firstVisualActionTrialMismatch","firstVisualScrollTargetBound","firstVisualScrollOutsideChangedVerified","firstVisualC2TargetBound","firstVisualC2TargetUnavailable","c3FirstMarkProposed","c3FirstPointerProposed","c3FirstKeyProposed","c3FirstKeyLineRejected")
from .answer_overlay import PLAN_SHAPE_COUNTS,INK_FALLBACK_COUNTS
FIRST_FAILURE_COUNTS=("aInkPlan","aInkOmitted","aInkMalformed","aInkNonReady","aInkReadyUndeclared","firstParserRejected","firstTerminalRejected","firstVisualRejected","firstAuthorityCut",
    "firstDeadline","firstStopped","firstCancelled","firstAttemptException","firstCObjectNoLF")+PARSER_FAILURE_COUNTS+VISUAL_FAILURE_COUNTS+PLAN_SHAPE_COUNTS

C2_CONTINUATION_COUNTS=("c2PlanContextRejected","c2SourceRejected","c2LineRejected","c2FocusUnavailable",
    "c2TargetRejected","c2PlanAdmitted","c3PlanRecovery","c3PlainActionAccepted","c3FocusCapabilityAbsent","c3FocusReceiptMissing","c3FocusReceiptMismatch","c3FocusAnchorMissing","c3DesktopKeyboardScopeCurrent","c3DesktopKeyboardScopeUnavailable",
    "c3KeyProposalParsed","c3KeyProposalLineRejected","c3KeyProposalScopeRejected",
    "c3KeyAdmittedType","c3KeyAdmittedReturn","c3KeyAdmittedNav","c3RejectEmptyOrSize","c3RejectWhitespaceOrMultiline",
    "c3RejectActionLine","c3RejectNonEnvelope","c3RejectInvalidJSON","c3RejectEnvelopeVersion","c3RejectEnvelopeKind","c3RejectEnvelopeFields")
C2_NATIVE_COUNTS=INK_FALLBACK_COUNTS+("c2ClickIntent","c2ScrollIntent","c2TypeIntent","c2ReturnIntent","c2ClickVerified","c2ScrollVerified","c2TypeVerified","c2ReturnVerified",
    "c2FocusAfterClick","c2FocusAfterClickAbsent","taskRetiredUnknown","taskGoalPaused","c3PointerReceiptRejected","c3KeyNavIntent","c3KeyNavReceiptRejected","c3DesktopKeyboardReceiptRejected","c3SettledObservation","c3SettledPointerFailure","displayMarkIntent","displayMarkAckTrue","displayMarkAckFalse","c3SettledDisplayMark",
    "c2QuietNoHeldReport","c2QuietReportedHeld","c2QuietStaleHeldReport","c2QuietLocalHeld",
    "c2QuietScopeUnavailable","c2QuietOwnerBusy","c2QuietLedgerIncomplete","c2QuietAckUnsettled",
    "c2QuietAckClock","c2QuietPermitUnavailable","c2QuietPriorUnretired","c2QuietTaskUnavailable",
    "c2QuietClaimUnavailable","c2QuietOutcomeUnavailable","c2QuietTerminalMismatch","c2QuietException",
    "c3UserPauseAccepted","c3UserPauseConfirmed","c3UserPauseUnknown","c3UserPauseObservationMissing",
    "c3ParkedNewRetained","c3ParkedGoalStopped","c3ParkedNewReady",
    "c3CooperativeParkAccepted","c3CooperativeParkConfirmed","c3CooperativeParkUnknown",
    "c3CooperativeCandidateCancelled","c3VoiceGenerationAdvanced","c3VoiceGenerationRejected",
    "c3ReserveMalformed","c3ReserveBusy","c3ReserveCapability","c3ReserveVoiceScope","c3ReserveRetainedMismatch",
    "c3ReservePriorObservationStale","c3ReservePriorObservationTerminal","c3ReserveIntentPhysicalPending","c3ReserveScope","c3ReserveFrame","c3ReserveProvider",
    "c3PendingMetadataWait","c3PendingMetadataReady","c3PendingMetadataMiss","c3SupersededUnsent",
    "c3ReplaceUnknownReleased","c3ReplaceUnknownBlocked","c3ReplaceSuperseded","c3PhysicalPriorMismatch","c3PhysicalNewNeedsReplacement","c3PhysicalStaleContinuation","c3UnknownRevisionReady","c3UnknownRevisionReleaseUnconfirmed",
    "c3RecoveryUnavailable","c3RecoveryFrameMissing","c3RecoveryReleaseAttempt","c3RecoveryReleaseUnconfirmed",
    "c3RecoveryReleaseAcknowledged","c3RecoveryReleaseConfirmed","c3RecoveryObservationUnconfirmed",
    "c3OrphanPriorSettled","c3OrphanReleasePending","c3OrphanReleaseUnconfirmed","c3OrphanRecovered",
    "c3KeyMetadataPending","c3KeyMetadataReady","c3KeyMetadataMiss","c3KeyGateAllowed","c3KeyGateScopeDenied","c3KeyGateUnknownFocus",
    "c3KeyGateUnseenLine","c3KeyGateSystemDenied","c3KeyGateProtectedOrRisk","c3KeyGateRepeated","c3KeyGateOtherDenied",
    "c3KeyDispatchDenied","c3KeyDispatchError","c3KeyDispatchFinished","c3KeyPrePostAdmitted","c3KeyPrePostRejected",
    "c3GateScopeTopologyDenied","c3GateScopeIdentityUnavailable","c3GateScopeLatestUnavailable","c3GateScopeCommandInvalid",
    "c3GateScopeSourceExpired","c3GateScopeTargetUnconfirmed","c3GateScopeTaskUnavailable","c3GateScopeFrameHeld",
    "c3GateScopeFirstUnoffered","c3GateScopeFirstFrameUnavailable","c3GateScopeFirstCommandMismatch",
    "c3GateScopeContinuationUnavailable","c3GateScopeNativeRejected","c3GateScopeException",
    "aInkMapped","aInkFallback","c3FirstMarkOffered","c3FirstMarkUnavailable","c3FirstTextMarkOffered","c3FirstTextMarkUnavailable","c3DocumentAfterClick","c3DocumentAfterClickAbsent")
ACTION_COUNTS=("inputIntent","ackTrue","ackFalse","independentEffect","taskRunning","taskVerified","taskStopped","taskUnknown","taskHandoff")
SPANS=("sendToHeaders","sendToToken","sendToDone","jpegBytes")
EFFECT_COUNTS=("effectPreRejected","effectPostRejected","effectActionMissing","effectScopeLost",
    "effectSourceEvicted","effectReadbackEvicted","effectReadbackMismatch","effectAckMismatch","effectSourceMismatch",
    "effectLedgerMismatch","effectReadbackExpired","effectDuplicateQuery","effectQuestionShape",
    "effectReplyMalformed","effectTransportUnverified","effectModelUnknown","effectModelVerified",
    "effectAttestationRejected","effectException","effectProofRejected","effectLedgerRejected",
    "effectHistoricalSourcePinned","effectHistoricalReadbackPinned","effectHistoricalSourceUsed","effectHistoricalReadbackUsed")
FRAME_COUNTS=("prePostFrameMiss","prePostFrameRenewed","firstTerminalQueued","firstNonterminalQueued",
              "firstAuthorityLost","firstReceiptError","firstReplyQueueFull","firstReplySent","firstReplySendError","firstDeltaCoalesced")
ACTION_SPANS=("reserveFrameAge","reserveToFirstInputIntent","inputIntentToAck","ackToNextInputIntent","ackToIndependentEffect","reserveToVerifiedTask")

class DirectTiming:
    def __init__(self):
        self._lock=Lock();self._counts=Counter();self._samples={};self._emitted=False;self._geometry=deque(maxlen=GEOMETRY_WINDOW)
        self._proposals=deque(maxlen=VISUAL_WINDOW);self._visual_posts=deque(maxlen=VISUAL_WINDOW)
        self._last_proposal=None;self._last_post_digest=None
    def count(self,lane,name):
        with self._lock:self._counts[lane,name]+=1
    def sample(self,lane,name,value):
        if type(value) is not int or value<0:return
        with self._lock:
            k=(lane,name)
            if k not in self._samples:self._samples[k]=deque(maxlen=WINDOW)
            self._samples[k].append(value)
    def geometry(self,record):
        if checked_geometry_record(record):
            with self._lock:self._geometry.append(deepcopy(record))
    def visual_proposal(self,cmd,identity,*,space,role):
        record=proposal_geometry(cmd,identity,space=space)
        if record is None:return
        try:
            current=(identity.epoch,identity.frame_seq,identity.content_sha256)
            age=(monotonic_ns()-identity.captured_ns)//1_000_000
            with self._lock:
                last=self._last_proposal
                same_epoch=last is not None and last[0]==current[0]
                record.update(role=role,frame_advanced=current[1]>last[1] if same_epoch else None,
                              same_jpeg=current[2]==last[2] if same_epoch else None,age_ms=age if 0<=age<=180000 else None)
                if checked_proposal_record(record):
                    self._proposals.append(record);self._last_proposal=current
        except Exception:pass
    def visual_post(self,role,metadata):
        if metadata is None:return
        try:
            sizes,digest=metadata
            with self._lock:
                record={"role":role,"sizes":sizes,"same_jpeg":None if self._last_post_digest is None else digest==self._last_post_digest}
                if checked_image_post_record(record):
                    self._visual_posts.append(record);self._last_post_digest=digest
        except Exception:pass
    def snapshot(self):
        with self._lock:
            counts=dict(self._counts); samples={k:tuple(x) for k,x in self._samples.items()}; geometry=deepcopy(list(self._geometry))
            proposals=deepcopy(list(self._proposals));visual_posts=deepcopy(list(self._visual_posts))
        out={}
        for lane in (*ROLES,"native"):
            cn=ACTION_COUNTS if lane=="native" else COUNTS
            sn=ACTION_SPANS if lane=="native" else SPANS
            durations={}
            for name in sn:
                nums=sorted(samples.get((lane,name),()))
                if not nums:continue
                scale=1 if name=="jpegBytes" else 1e6
                def q(f):return round(nums[ceil(len(nums)*f)-1]/scale,3)
                durations[name]={"n":len(nums),"p50":q(.5),"p95":q(.95)}
            optional=FRAME_COUNTS+C2_NATIVE_COUNTS if lane=="native" else TRANSPORT_FAILURE_COUNTS+(FIRST_FAILURE_COUNTS if lane=="first" else EFFECT_COUNTS if lane=="verify" else C2_CONTINUATION_COUNTS)
            cn=(*cn,*(n for n in optional if (lane,n) in counts))
            out[lane]={"counts":{n:counts.get((lane,n),0) for n in cn},"samples":durations}
        return {"schema":1,"evidence":"original-owner-boundaries","window":WINDOW,"lanes":out,**({"geometry":geometry} if geometry else {}),
                **({"visual_proposals":proposals} if proposals else {}),**({"visual_posts":visual_posts} if visual_posts else {})}
    def emit_once(self):
        if self._emitted:return
        self._emitted=True
        # Called after original Session close and child cleanup. If the true
        # process cannot flush before exit, parent reports no observation.
        try:print(PREFIX.decode()+json.dumps(self.snapshot(),allow_nan=False,separators=(",",":")),flush=True)
        except (OSError,ValueError):pass

def checked_summary(raw):
    # Parent's selected process, bounded public numeric vocabulary only.
    # Never forward free-form child stdout, nested keys/strings or IDs.
    try:
        if not isinstance(raw,bytes) or len(raw)>16384 or not raw.startswith(PREFIX):return None
        def pairs(items):
            d=dict(items)
            if len(d)!=len(items):raise ValueError("duplicate timing field")
            return d
        out=json.loads(raw[len(PREFIX):],object_pairs_hook=pairs)
        if (set(out)-{"geometry","visual_proposals","visual_posts"}!={"schema","evidence","window","lanes"} or type(out["schema"]) is not int or out["schema"]!=1
                or out["evidence"]!="original-owner-boundaries" or type(out["window"]) is not int or out["window"]!=WINDOW
                or set(out["lanes"])!=set((*ROLES,"native"))):return None
        for lane,node in out["lanes"].items():
            cn=ACTION_COUNTS if lane=="native" else COUNTS
            sn=ACTION_SPANS if lane=="native" else SPANS
            optional=FRAME_COUNTS+C2_NATIVE_COUNTS if lane=="native" else TRANSPORT_FAILURE_COUNTS+(FIRST_FAILURE_COUNTS if lane=="first" else EFFECT_COUNTS if lane=="verify" else C2_CONTINUATION_COUNTS)
            if (set(node)!={"counts","samples"} or not set(cn)<=set(node["counts"])<=set(cn+optional) or not set(node["samples"])<=set(sn)
                    or any(type(v) is not int or not 0<=v<2**53 for v in node["counts"].values())):return None
            for v in node["samples"].values():
                if (set(v)!={"n","p50","p95"} or type(v["n"]) is not int or not 1<=v["n"]<=WINDOW
                        or any(type(v[k]) not in (float,int) or not isfinite(v[k]) for k in ("p50","p95"))
                        or not 0<=v["p50"]<=v["p95"]<2**53):return None
        if "geometry" in out and (type(out["geometry"]) is not list or not 1<=len(out["geometry"])<=GEOMETRY_WINDOW
                or not all(checked_geometry_record(r) for r in out["geometry"])):return None
        for key,check in (("visual_proposals",checked_proposal_record),("visual_posts",checked_image_post_record)):
            if key in out and (type(out[key]) is not list or not 1<=len(out[key])<=VISUAL_WINDOW or not all(check(r) for r in out[key])):return None
        return out
    except (ValueError,TypeError,KeyError,AttributeError,OverflowError):return None

def transport_failure(exc):
    """Bounded original exception categories, never persist raw body/message.

    HTTP statuses come only from the typed original provider/HTTP response.
    Static local strict-SSE exception messages are matched by equality, not
    parsed for arbitrary status text or forwarded to the owner/renderer.
    """
    import asyncio
    import httpx
    from freefall.providers.base import ProviderError
    if isinstance(exc,asyncio.CancelledError):return "streamCancelled"
    if isinstance(exc,GeneratorExit):return "consumerClosed"
    status=(exc.status if isinstance(exc,ProviderError) else
            exc.response.status_code if isinstance(exc,httpx.HTTPStatusError) else None)
    if type(status) is int:
        if status in (401,402,403,404,429):return "http"+str(status)
        if 400<=status<500:return "httpOther4xx"
        if 500<=status<600:return "http5xx"
        return "httpOther"
    if isinstance(exc,httpx.TimeoutException):return "networkTimeout"
    if isinstance(exc,(httpx.TransportError,httpx.StreamError)):return "networkTransport"
    if isinstance(exc,ProviderError):
        # The fixed local Freefall error labels are known at the pinned
        # prepared version. Other text remains opaque, never emitted.
        label=str(exc)
        if label=="unexpected complete response transport":return "completeTransport"
        if label in ("malformed complete SSE event","invalid complete SSE event"):return "sseMalformed"
        if label=="complete SSE end missing" or label.startswith("api.deepseek.com sent no stream events (reply type "):
            return "sseMissingEnd"
        if label in ("incomplete SSE data","unexpected data after SSE end"):return "sseUnexpectedEnd"
        if label in ("invalid complete response event type","changed complete response identity",
                     "unsupported complete response event","invalid complete response choices",
                     "unexpected complete response usage event","multiple or late complete response choices",
                     "invalid complete response choice index","invalid complete response delta",
                     "invalid complete response content","unsupported complete response content",
                     "unexpected complete response finish","complete response unverified"):
            return "sseChoiceRejected"
        if label.startswith("deepseek error:"):return "sseProviderError"
        if label=="retired direct first receiver":return "providerRetired"
        return "providerOther"
    return "streamOther"


class DirectTransportProbe:
    """One original provider stream; only the send boundary for its actual POST."""
    def __init__(self,metrics,role,byte_count,image_metadata=None):
        self.metrics=metrics;self.role=role;self.byte_count=byte_count;self.started=None;self.closed=False
        self.image_metadata=image_metadata
    def before_send(self):
        # Original _http builds the request first, then reaches this point
        # immediately before httpx.send. This counts attempted submissions,
        # including network failure; it is not proof of a server-side inference.
        if self.started is not None or self.closed:return
        self.started=monotonic_ns()
        self.metrics.count(self.role,"postAttempt");self.metrics.sample(self.role,"jpegBytes",self.byte_count)
        if self.image_metadata is not None:
            try:self.metrics.visual_post(self.role,self.image_metadata)
            except Exception:pass
        self.image_metadata=None
    def close(self,timing,exhausted,failure=None):
        if self.closed:return
        self.closed=True
        if self.started is None:return
        if failure is not None:self.metrics.count(self.role,transport_failure(failure))
        if timing.headers_at is not None:self.metrics.count(self.role,"responseHeaders")
        if exhausted:self.metrics.count(self.role,"exhausted")
        if exhausted and timing.full_completion_verified is True:self.metrics.count(self.role,"strictVerified")
        for k,v in (("sendToHeaders",timing.headers_at),("sendToToken",timing.first_token_at),("sendToDone",timing.done_at)):
            if isinstance(v,float) and isfinite(v):
                self.metrics.sample(self.role,k,round(v*1e9)-self.started)
