"""Opt-in Linux resource counts for the exact Host and its known direct children.

No process enumeration, cmdline, environ or mapped paths. The measured roots
do NOT represent an Electron/DSH full tree, entire desktop or machine.
"""
import asyncio,os,subprocess,threading,time
from collections import Counter,deque
from math import ceil
from .native_orb_perf_measure import _stat

ROLES=("host","officialRoot","brainRoot","nativeRoot")
PHASES=("hostFirstBusy","captureOpenNoFirst","noOpenCaptureOrFirst","hostStateUnknown")
PERIOD=2.0
N=256

class RootResources:
    def __init__(self,core,official):
        if not (official is None and core.dsh is None and getattr(core,"_native_direct_only",False) is True or type(official) is subprocess.Popen and getattr(core.dsh,"process",None) is official):
            raise ValueError("actual owned official launcher required")
        self.core,self.official=core,official
        self.pages=os.sysconf("SC_PAGE_SIZE");self.hz=os.sysconf("SC_CLK_TCK")
        self.stop=threading.Event();self._guard=threading.Lock();self._fixed={}
        self._prev={};self._samples={};self._counts=Counter()
        self.thread=threading.Thread(target=self._run,name="kouwen-local-resource-observer",daemon=True)
    def start(self):
        self.thread.start();return self
    def _run(self):
        while not self.stop.is_set():
            try:self.sample()
            except (OSError,RuntimeError,ValueError,AttributeError):pass
            if self.stop.wait(PERIOD):return
    def _state(self):
        handles={"host":None,"officialRoot":self.official}
        # Never queue behind Stop, task admission or user consent just to
        # report an optional sample. No external call under the Host lock.
        if not self.core.lock.acquire(blocking=False):return "hostStateUnknown",handles
        try:
            app=self.core._native_first_application
            roots=getattr(getattr(app,"pipe",None),"_kouwen_timing_children",None)
            if (type(roots) is tuple and len(roots)==2 and
                    all(type(p) is asyncio.subprocess.Process for p in roots)):
                handles.update(brainRoot=roots[0],nativeRoot=roots[1])
            if app is not None and app.ingress._active_turn is not None:return "hostFirstBusy",handles
            c=self.core._listening_fixture;s=getattr(c,"_source",None)
            if s is not None and s._capture is not None and not s._cancel.is_set():
                return "captureOpenNoFirst",handles
            return "noOpenCaptureOrFirst",handles
        finally:self.core.lock.release()
    def sample(self):
        phase,handles=self._state();now=time.monotonic_ns()
        observed=[]
        for role in ROLES:
            handle=handles.get(role)
            if role!="host" and handle is None:continue
            pid=os.getpid() if handle is None else handle.pid
            try:
                if handle is not None and handle.returncode is not None:continue
                if type(handle) in (subprocess.Popen,asyncio.subprocess.Process):
                    # Read exit state without reaping. Reaping the official
                    # group leader would invalidate its existing cleanup proof.
                    if os.waitid(os.P_PID,pid,os.WEXITED|os.WNOHANG|os.WNOWAIT) is not None:continue
                row=_stat(pid)
                if handle is not None and row.parent!=os.getpid():continue
                identity=(pid,row.start)
                # A real new owned generation gets a fresh CPU baseline.
                prev=self._fixed.get(role)
                if prev is not None and prev[0] is handle and prev[1]!=identity:continue
                if handle is not None and handle.returncode is not None:continue
                self._fixed[role]=(handle,identity)
                observed.append((role,identity,row.ticks,row.rss_pages))
            except (OSError,ValueError):continue
        with self._guard:
            current={}
            for role,identity,ticks,rss in observed:
                old=self._prev.get(role);cpu=None
                if old is not None and old[0]==identity and old[1]==phase and now>old[2] and ticks>=old[3]:
                    cpu=100*(ticks-old[3])*1e9/(self.hz*(now-old[2]))
                k=(phase,role);self._counts[k]+=1
                if k not in self._samples:self._samples[k]=deque(maxlen=N)
                self._samples[k].append((rss*self.pages/1048576,cpu))
                current[role]=(identity,phase,now,ticks)
            # Missing roots and unobservable / replaced handles cannot
            # bridge an interval or silently supply a zero.
            self._prev=current
    def finish(self):
        # Never wait behind the owner or its shutdown path on procfs I/O.
        self.stop.set()
        with self._guard:
            counts=dict(self._counts);rows={k:tuple(v) for k,v in self._samples.items()}
        def stats(vals):
            vals=sorted(v for v in vals if v is not None)
            if not vals:return None
            return {"n":len(vals),"p50":round(vals[ceil(.50*len(vals))-1],3),
                    "p95":round(vals[ceil(.95*len(vals))-1],3),"max":round(vals[-1],3)}
        result={}
        for phase in PHASES:
            result[phase]={}
            for role in ROLES:
                key=(phase,role);v=rows.get(key,())
                result[phase][role]={"observed":counts.get(key,0),"rssMiB":stats(x[0] for x in v),
                                      "cpuOneCorePct":stats(x[1] for x in v)}
        return {"schema":1,"coverage":"owned-roots-only-not-total","periodSeconds":PERIOD,
                "windowPerPhaseAndRoot":N,"sampledState":result}
