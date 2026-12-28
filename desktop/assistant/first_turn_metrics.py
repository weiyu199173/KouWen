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
        "terminalA","terminalC","terminalD","claimedA","claimedC","claimedD","scheduledC",
        "deferredC","publishedA","submittedD","unknownD","deniedD","unavailable","nonterminal",
        "cancelled","queuedRetired","unknown","rejected"))
    SPANS=(("admitted","drive","queue"),("drive","reserved","reserveIPC"),
        ("requestWriteStart","routeHint","requestToRoute"),("requestWriteStart","terminalA","requestToA"),
        ("requestWriteStart","terminalC","requestToC"),("requestWriteStart","terminalD","requestToD"),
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
        for source in ("voice","text"):
            spans={}
            for _,_,name in self.SPANS:
                values=sorted(samples.get((source,name),()))
                if not values:continue
                def q(frac):return round(values[ceil(len(values)*frac)-1]/1e6,3)
                spans[name]={"n":len(values),"p50Ms":q(.5),"p95Ms":q(.95)}
            result[source]={"counts":{e:counts.get((source,e),0) for e in sorted(self.EVENTS)},"durations":spans}
        return {"schema":1,"clock":"host.monotonic","evidence":"local-host-observation",
                "sampleWindowPerSpan":self.CAP,"sources":result}
