"""Bounded, in-memory, fixed-vocabulary host timings. No I/O or task ownership."""
from collections import Counter, deque
from math import ceil
from threading import Lock
from time import monotonic_ns


class FirstTurnMetrics:
    """Measure original Host IPC boundaries, NOT HTTP, physical input or D completion.

    One instance per opted-in first ingress. A trace is a pair (source, marks)
    stored on its existing _Turn only. Sample rings contain integer durations,
    never payloads, identifiers, absolute timestamps or mutable task objects.
    """
    CAP=128
    EVENTS=frozenset(("admitted","drive","reserved","requestWriteStart","requestWritten","submitted","routeHint",
        "intentGeneration","turnSuperseded","retainedReobserve","textOnlyAttempt","textOnlyA","textOnlyC",
        "decisionPause","decisionEnd","decisionContinue","decisionRevise","decisionNew",
        "terminalA","terminalC","terminalD","claimPending","claimReceipt","claimedA","claimedC","claimedD","scheduledC",
        "deferredC","publishedA","submittedD","unknownD","deniedD","unavailable","nonterminal",
        "cancelled","queuedRetired","unknown","rejected","replyDeltaCoalesced","replyQueueFull",
        "replyWaitRetired","replyWaitDeadline","replyWaitAuthorityLost","replyStreamMismatch",
        "replyWireRejected","replyBeforeTerminalRetired"))
    SPANS=(("textOnlyAttempt","textOnlyA","textOnlyToA"),("textOnlyAttempt","textOnlyC","textOnlyToC"),
        ("admitted","drive","queue"),("drive","reserved","reserveIPC"),
        ("requestWriteStart","routeHint","requestToRoute"),("requestWriteStart","terminalA","requestToA"),
        ("requestWriteStart","terminalC","requestToC"),("requestWriteStart","terminalD","requestToD"),
        ("terminalC","claimPending","terminalCToAcceptWritten"),("claimPending","claimReceipt","nativeClaimWait"),
        ("admitted","publishedA","admitToAPublished"),("admitted","scheduledC","admitToCScheduled"),
        ("admitted","submittedD","admitToDSubmitted"),("claimedD","submittedD","dSubmit"),
        ("voiceSealed","routeHint","voiceSealToRoute"),("voiceObserved","publishedA","voiceObservedToAPublished"),
        ("voiceObserved","scheduledC","voiceObservedToCScheduled"),("voiceObserved","submittedD","voiceObservedToDSubmitted"))
    def __init__(self,clock=monotonic_ns):
        self._clock=clock;self._lock=Lock();self._counts=Counter();self._samples={}
    def begin(self,source,voice_marks=None):
        if source not in ("voice","text"):return None
        trace=(source,{})
        self.mark(trace,"admitted")
        if (source=="voice" and type(voice_marks) is tuple and len(voice_marks)==2
                and all(type(x) is int for x in voice_marks)
                and 0<=voice_marks[0]<=voice_marks[1]<=trace[1]["admitted"]):
            trace[1].update(voiceObserved=voice_marks[0],voiceSealed=voice_marks[1])
        return trace
    def begin_visual_plan(self,source):
        # A native readiness probe can stop before any model request.
        # Keep its entire trace outside the user admission counters.
        if source not in ("voice","text"):return None
        trace=(source+"Visual",{})
        self.mark(trace,"admitted")
        return trace
    def mark(self,trace,event):
        if trace is None or event not in self.EVENTS:return
        source,marks=trace
        with self._lock:
            if event in marks:return  # at most once per original request
            now=self._clock();marks[event]=now;self._counts[source,event]+=1
            for start,end,span in self.SPANS:
                if end==event and start in marks and now>=marks[start]:
                    k=(source,span)
                    if k not in self._samples:self._samples[k]=deque(maxlen=self.CAP)
                    self._samples[k].append(now-marks[start])
    def snapshot(self):
        # Sorting / percentile calculation never takes place on the serving lock.
        with self._lock:
            counts=dict(self._counts); samples={k:tuple(v) for k,v in self._samples.items()}
        result={}
        for source in ("voice","text","voiceVisual","textVisual"):
            if source.endswith("Visual") and (source,"admitted") not in counts:continue
            spans={}
            for _,_,name in self.SPANS:
                values=sorted(samples.get((source,name),()))
                if not values:continue
                def q(frac):return round(values[ceil(len(values)*frac)-1]/1e6,3)
                spans[name]={"n":len(values),"p50Ms":q(.5),"p95Ms":q(.95)}
            result[source]={"counts":{e:counts.get((source,e),0) for e in sorted(self.EVENTS)},"durations":spans}
        visual={source:result.pop(source+"Visual") for source in ("voice","text") if source+"Visual" in result}
        return {"schema":1,"clock":"host.monotonic","evidence":"local-host-observation",
                "sampleWindowPerSpan":self.CAP,"sources":result,**({"visualPlans":visual} if visual else {})}


class NativeStartupMetrics:
    """Optional exact local launch/activation timings, not a UI visibility proof.

    Only fixed labels and numeric durations survive a generation. A reused
    original owner is distinct from a freshly launched owner (not an assertion
    about cold OS caches). No authority, media, path, identity, or I/O here.
    """
    # Fixed coarse startup failures only. No traceback, message, key, target,
    # text, process identifier or model/provider payload enters telemetry.
    OWNER_FAILURES=("ownerPreflightRejected","ownerReuseRejected","ownerSelectionFailed",
                    "ownerActivationRetired","ownerKeyUnavailable","ownerLaunchBrainExited",
                    "ownerLaunchTimedOut","ownerLaunchConfigRejected","ownerLaunchOSFailed",
                    "ownerLaunchOtherFailed","ownerLaunchActivationBeforeBrain",
                    "ownerLaunchActivationBeforeNative","ownerLaunchActivationAfterNative",
                    "ownerLaunchBrainSpawnRuntime","ownerLaunchBrainWaitRuntime","ownerLaunchBrainDrainRuntime",
                    "ownerLaunchNativeLaunchRuntime","ownerLaunchNativeSpawnRuntime",
                    "ownerLaunchNativeConstructRuntime","ownerLaunchNativeOpenRuntime","ownerLaunchNativeCloseRuntime",
                    "ownerActivationNoPreparation","ownerActivationClosed","ownerActivationDurableUnknown",
                    "ownerActivationChanged","ownerActivationNotPreparing","ownerActivationVetoed",
                    "ownerActivationStoreBusy","ownerActivationStoreUnavailable","ownerActivationStoreMismatch",
                    "ownerActivationScopeRejected","ownerActivationStatusBusy","ownerActivationStatusUnavailable",
                    "ownerActivationStatusMismatch","ownerActivationLocalMute","ownerActivationShutdown",
                    "ownerGateRejected","ownerAttachRejected",
                    "ownerPrepareFailed","ownerPrepareTimedOut","ownerPollEOF","ownerPollProtocolRejected",
                    "ownerPollFirstWireRejected","ownerMonitorScopeLost","ownerMonitorEvidenceLost",
                    "ownerReleaseClean","ownerReleaseStopped","ownerReleaseUnknown","ownerReleaseNotReaped")
    COUNTS=("configAttempt","configVerified","companionPreflightAttempt","companionPreflightVerified","officialSpawnAttempt","officialSpawned",
            "pairedDMetadataObserved","pairedScopeObserved","scopeAccepted",
            "newOwnerAttempt","reuseOwnerAttempt","generationLaunched","typedGateReady",
            "reusedOwnerReady","captureArmedNew","captureArmedReused","ownerLaunchSafeRetry")+OWNER_FAILURES
    SPANS=("directConfigValidation","companionPreflight","officialSpawnToDMetadata","officialSpawnToFirstScopeObservation",
           "scopeAcceptedToGenerationLaunch","scopeAcceptedToTypedGate","generationLaunchToTypedGate",
           "scopeAcceptedToReusedOwner","scopeAcceptedToCaptureNew","scopeAcceptedToCaptureReused",
           "gateReadyToCaptureNew","reusedOwnerReadyToCapture")
    CAP=128
    def __init__(self,clock=monotonic_ns):
        self._clock=clock;self._guard=Lock();self._counts=Counter();self._samples={}
        self._config=None;self._preflight=None;self._spawn=None;self._once=set()
    def _count(self,name):self._counts[name]+=1
    def _span(self,name,start,end):
        if start is None or end<start:return
        if name not in self._samples:self._samples[name]=deque(maxlen=self.CAP)
        self._samples[name].append(end-start)
    def config_attempt(self):
        with self._guard:self._config=self._clock();self._count("configAttempt")
    def config_verified(self):
        with self._guard:
            if self._config is None or "config" in self._once:return
            self._once.add("config");self._count("configVerified")
            self._span("directConfigValidation",self._config,self._clock())
    def preflight_attempt(self):
        with self._guard:self._preflight=self._clock();self._count("companionPreflightAttempt")
    def preflight_verified(self):
        with self._guard:
            if self._preflight is None or "preflight" in self._once:return
            self._once.add("preflight");self._count("companionPreflightVerified")
            self._span("companionPreflight",self._preflight,self._clock())
    def spawn_attempt(self):
        with self._guard:self._spawn=self._clock();self._count("officialSpawnAttempt")
    def spawned(self):
        with self._guard:
            if self._spawn is None or "spawned" in self._once:return
            self._once.add("spawned");self._count("officialSpawned")
    def paired_observed(self,lane):
        count,span={"d":("pairedDMetadataObserved","officialSpawnToDMetadata"),
           "scope":("pairedScopeObserved","officialSpawnToFirstScopeObservation")}[lane]
        with self._guard:
            if self._spawn is None or "spawned" not in self._once or lane in self._once:return
            self._once.add(lane);self._count(count);self._span(span,self._spawn,self._clock())
    def activation(self):
        with self._guard:
            now=self._clock();self._count("scopeAccepted")
            return _NativeStartupAttempt(self,now)
    def snapshot(self):
        with self._guard:
            counts=dict(self._counts);samples={k:tuple(v) for k,v in self._samples.items()}
        out={}
        for name,rows in samples.items():
            values=sorted(rows)
            def q(frac):return round(values[ceil(len(values)*frac)-1]/1e6,3)
            out[name]={"n":len(values),"p50Ms":q(.5),"p95Ms":q(.95)}
        return {"schema":1,"evidence":"observed-local-boundaries","sampleWindowPerSpan":self.CAP,
                "counts":{n:counts.get(n,0) for n in self.COUNTS},"durations":out}


class _NativeStartupAttempt:
    """Only attached to the exact post-review activation; no task stored."""
    def __init__(self,metrics,accepted):
        self.metrics=metrics;self.accepted=accepted;self.kind=None
        self.launched=None;self.gate=None;self.capture=False;self._activation_failures=set()
    def owner_attempt(self,reused):
        m=self.metrics
        with m._guard:
            if self.kind is not None:return
            self.kind="reuse" if reused else "new"
            m._count("reuseOwnerAttempt" if reused else "newOwnerAttempt")
    def owner_failure(self,kind):
        m=self.metrics
        if kind not in m.OWNER_FAILURES:return
        with m._guard:m._count(kind)
    def activation_failure(self,kind):
        m=self.metrics
        if kind not in m.OWNER_FAILURES:return
        with m._guard:
            # One fixed observation per activation; repeated failing polls
            # must not exaggerate how many activation failures occurred.
            if kind not in self._activation_failures:
                self._activation_failures.add(kind);m._count(kind)
    def owner_launch_retry(self):
        with self.metrics._guard:self.metrics._count("ownerLaunchSafeRetry")
    def generation_launched(self):
        m=self.metrics
        with m._guard:
            if self.kind!="new" or self.launched is not None:return
            self.launched=m._clock();m._count("generationLaunched")
            m._span("scopeAcceptedToGenerationLaunch",self.accepted,self.launched)
    def owner_ready(self):
        m=self.metrics
        with m._guard:
            if self.kind is None or self.gate is not None or self.kind=="new" and self.launched is None:return
            self.gate=m._clock()
            if self.kind=="new":
                m._count("typedGateReady")
                m._span("scopeAcceptedToTypedGate",self.accepted,self.gate)
                m._span("generationLaunchToTypedGate",self.launched,self.gate)
            else:
                m._count("reusedOwnerReady")
                m._span("scopeAcceptedToReusedOwner",self.accepted,self.gate)
    def capture_armed(self):
        m=self.metrics
        with m._guard:
            if self.gate is None or self.capture:return
            self.capture=True;end=m._clock()
            if self.kind=="new":
                m._count("captureArmedNew");m._span("scopeAcceptedToCaptureNew",self.accepted,end)
                m._span("gateReadyToCaptureNew",self.gate,end)
            else:
                m._count("captureArmedReused");m._span("scopeAcceptedToCaptureReused",self.accepted,end)
                m._span("reusedOwnerReadyToCapture",self.gate,end)
