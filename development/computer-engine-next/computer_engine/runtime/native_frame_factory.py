"""Real Linux native original-FrameRing identity factory.

No capture, model, authority grant, replacement Frame or renderer image.
Only the same verified local native WebSocket's geometry sidecar can publish
a FrameIdentity. A missing/mismatched source clock is unavailable, not a
timestamp inferred from message arrival.
"""
from __future__ import annotations
from collections import deque
from dataclasses import dataclass,field
from pathlib import Path
import hashlib,json,math,os,re,sys,time
from functools import lru_cache
from .frame_contract import FrameEpoch,FrameMapping,FrameIdentity,FrameMailbox
from .unified_route import Binding
from .verified_readback import finite_time,matches_frame,retained

CAPABILITY="kouwen.frame.v1"
DISPLAY_WITNESS_CAPABILITY="kouwen.display-witness.v1"
UINT=(1<<63)-1
HEX=re.compile(r"[0-9a-f]{64}\Z")
CLOCK=re.compile(r"linux-monotonic:[0-9a-f]{64}\Z")
FIELDS=frozenset(("v","native_session","seq","display","scope_kind","scope_ref","source_ref",
                  "source_kind","clock_ref","capture_epoch","layout_revision","source_size",
                  "frame_size","region","width_cap","captured_mono_ns","buffer_observed_ns",
                  "buffer_seq","native_captured"))

@lru_cache(maxsize=1)
def local_clock_ref():
    """Same concrete Linux monotonic clock/time namespace as native owner.
    The boot/namespace hash stays in the local trusted owner lane, never model.
    """
    try:
        if sys.platform!="linux" or "CLOCK_MONOTONIC" not in time.get_clock_info("monotonic").implementation:
            return None
        boot=Path("/proc/sys/kernel/random/boot_id").read_text(encoding="utf-8").strip()
        ns=os.readlink("/proc/self/ns/time")
        if not boot or not ns.startswith("time:["):return None
        return "linux-monotonic:"+hashlib.sha256((boot+"\n"+ns).encode("utf-8")).hexdigest()
    except (OSError,UnicodeError,AttributeError):return None

def uint(v,min_=0,max_=UINT):return type(v) is int and min_<=v<=max_
def hex64(v):return type(v) is str and HEX.fullmatch(v) is not None
def exact(d,k):return type(d) is dict and set(d)==set(k)
def pair(v):return type(v) is list and len(v)==2 and all(uint(x,1,(1<<32)-1) for x in v)
def _pairs(pairs):
    result={}
    for k,v in pairs:
        if k in result:raise ValueError("duplicate native frame metadata")
        result[k]=v
    return result
def capability(owner):return CAPABILITY in getattr(owner,"capabilities",())

@dataclass(frozen=True,slots=True)
class PortalProducerDiagnostic:
    node_id:int
    node_serial:int|None
    client_id:int|None
    secure_same_uid:bool
    family:str
    time_namespace_match:bool|None
    artifact_sha256:str|None=None

@dataclass(frozen=True,slots=True)
class PortalHeaderDiagnostic:
    pts_ns:int
    producer_seq:int
    flags:int
    offset:int
    dts_offset:int

@dataclass(frozen=True,slots=True)
class PortalBufferDiagnostic:
    header:PortalHeaderDiagnostic|None
    memory_kind:str
    format_has_modifier:bool
    producer:PortalProducerDiagnostic|None

def parse_portal_diagnostic(d):
    def signed(v):return type(v) is int and -(1<<63)<=v<(1<<63)
    def u32(v):return uint(v,0,(1<<32)-1)
    def u64(v):return uint(v,0,(1<<64)-1)
    if (not exact(d,("header","memory_kind","format_has_modifier","producer"))
            or d["memory_kind"] not in ("memfd","memptr","dmabuf","other")
            or type(d["format_has_modifier"]) is not bool):
        raise ValueError("invalid Portal diagnostic shape")
    h=d["header"];p=d["producer"]
    if h is not None:
        if (not exact(h,("pts_ns","producer_seq","flags","offset","dts_offset"))
                or not signed(h["pts_ns"]) or not u64(h["producer_seq"])
                or not u32(h["flags"]) or not u32(h["offset"]) or not signed(h["dts_offset"])):
            raise ValueError("invalid raw Portal Header")
        h=PortalHeaderDiagnostic(**h)
    if p is not None:
        prior={"node_id","node_serial","client_id","secure_same_uid","family","time_namespace_match"}
        if (not (exact(p,prior) or exact(p,prior|{"artifact_sha256"}))
                or not u32(p["node_id"])
                or p["node_serial"] is not None and not u64(p["node_serial"])
                or p["client_id"] is not None and not u32(p["client_id"])
                or type(p["secure_same_uid"]) is not bool
                or p["family"] not in ("gnome-shell","kwin-wayland","other","unknown")
                or p["time_namespace_match"] is not None and type(p["time_namespace_match"]) is not bool
                or p["secure_same_uid"] and p["client_id"] is None
                or not p["secure_same_uid"] and (p["family"]!="unknown" or p["time_namespace_match"] is not None)
                or p.get("artifact_sha256") is not None and (not hex64(p["artifact_sha256"])
                    or not p["secure_same_uid"] or p["family"] not in ("gnome-shell","kwin-wayland"))):
            raise ValueError("invalid Portal producer diagnostic")
        p=PortalProducerDiagnostic(**p)
    return PortalBufferDiagnostic(h,d["memory_kind"],d["format_has_modifier"],p)

@dataclass(frozen=True,slots=True,repr=False)
class NativeFocusReceipt:
    frame_seq:int
    capture_epoch:int
    layout_revision:int
    target_signature:str
    clock_ref:str
    observed_mono_ns:int
    token:str
    navigation:bool
    rect:tuple[int,int,int,int]
    def wire(self):
        return {"v":1,"frame_seq":self.frame_seq,"capture_epoch":self.capture_epoch,
            "layout_revision":self.layout_revision,"target_signature":self.target_signature,
            "clock_ref":self.clock_ref,"observed_mono_ns":self.observed_mono_ns,
            "token":self.token,"editable":True,"navigation":self.navigation,"rect":list(self.rect)}
    def same_field(self,other):
        return (type(other) is NativeFocusReceipt and self.token==other.token and self.rect==other.rect
                and self.target_signature==other.target_signature and self.clock_ref==other.clock_ref
                and self.capture_epoch==other.capture_epoch and self.layout_revision==other.layout_revision
                and self.navigation==other.navigation)

def parse_native_focus(owner,d,g,signature,received_ns):
    from .chained_trial import C2_FOCUS_CAPABILITY
    if "kouwen_focus" not in d:return None
    w=d["kouwen_focus"]
    keys={"v","frame_seq","capture_epoch","layout_revision","target_signature","clock_ref",
          "observed_mono_ns","token","editable","navigation","rect"}
    if (C2_FOCUS_CAPABILITY not in owner.capabilities or not exact(w,keys)
            or type(w["v"]) is not int or w["v"]!=1 or w["editable"] is not True
            or type(w["navigation"]) is not bool or not hex64(w["token"])
            or w["target_signature"]!=signature or not hex64(signature)
            or g["source_kind"]!="x11_sync" or g["scope_kind"]!="screen"
            or w["clock_ref"]!=g["clock_ref"] or type(w["frame_seq"]) is not int
            or w["frame_seq"]!=g["seq"] or type(w["capture_epoch"]) is not int
            or w["capture_epoch"]!=g["capture_epoch"] or type(w["layout_revision"]) is not int
            or w["layout_revision"]!=g["layout_revision"] or type(w["observed_mono_ns"]) is not int
            or not g["captured_mono_ns"]<=w["observed_mono_ns"]<=received_ns
            or w["observed_mono_ns"]-g["captured_mono_ns"]>350_000_000
            or type(w["rect"]) is not list or len(w["rect"])!=4
            or any(type(v) is not int or not -(1<<31)<=v<(1<<31) for v in w["rect"])):
        raise ValueError("invalid native C2 focus receipt")
    x,y,width,height=w["rect"];l,t,W,H=g["region"]
    if not (width>0 and height>0 and l<=x and t<=y and x+width<=l+W and y+height<=t+H):
        raise ValueError("native C2 focus outside selected display")
    return NativeFocusReceipt(w["frame_seq"],w["capture_epoch"],w["layout_revision"],signature,
        w["clock_ref"],w["observed_mono_ns"],w["token"],w["navigation"],tuple(w["rect"]))

@dataclass(frozen=True,slots=True)
class NativeFrameReceipt:
    native_session:str
    frame_seq:int
    display:int
    scope_kind:str
    scope_ref:str
    source_ref:str
    source_kind:str
    clock_ref:str|None
    capture_epoch:int
    layout_revision:int
    source_size:tuple[int,int]
    frame_size:tuple[int,int]
    region:tuple[float,float,float,float]
    width_cap:int
    captured_mono_ns:int|None
    buffer_observed_ns:int|None
    buffer_seq:int|None
    native_captured:float
    received_ns:int=field(compare=False)
    portal_diagnostic:PortalBufferDiagnostic|None=None
    target_signature:str|None=None
    focus:NativeFocusReceipt|None=None
    document_focus:object|None=None # exact NativeDocumentFocus typed sidecar parsed below
    key_nav:object|None=None # separate actual selected C3 navigation focus, not editable
    def mapping(self):
        return FrameMapping(str(self.display),self.layout_revision,*self.source_size,*self.frame_size,self.region)
    def epoch(self,generation):
        return FrameEpoch(generation,self.capture_epoch,self.scope_ref,self.source_ref,self.clock_ref)

def parse_geometry(owner,raw,event):
    """Validate exact native envelope + existing JPEG before accepting metadata."""
    if not capability(owner):return None
    if owner.owner is not True or owner.local or owner.ws is None:return None
    d=event.get("data")
    if type(d) is not dict or "kouwen_geometry" not in d:return None
    if type(raw) is not str or len(raw.encode("utf-8"))>65536:raise ValueError("native geometry envelope size")
    e=json.loads(raw,object_pairs_hook=_pairs)
    if (not exact(e,("type","id","session","ts","data")) or e["type"]!="media.frame.meta"
            or e["session"]!=owner.id or type(e["id"]) is not str or not finite_time(e["ts"])):
        raise ValueError("native frame geometry owner session mismatch")
    d=e["data"];g=d.get("kouwen_geometry")
    frame=owner.ring.newest()
    if (not (exact(g,FIELDS) or exact(g,FIELDS|{"portal_diagnostic"}) or exact(g,FIELDS|{"target_signature"})) or type(g["v"]) is not int or g["v"]!=1 or g["native_session"]!=owner.id
            or frame is None or not uint(g["seq"],1,(1<<32)-1) or g["seq"]!=frame.seq
            or type(d.get("seq")) is not int or d["seq"]!=g["seq"]
            or not pair(g["source_size"]) or not pair(g["frame_size"])
            or tuple(g["frame_size"])!=(frame.width,frame.height)
            or type(d.get("width")) is not int or type(d.get("height")) is not int
            or (d["width"],d["height"])!=(frame.width,frame.height)
            or not uint(g["display"],1,(1<<32)-1) or type(d.get("display")) is not int or d["display"]!=g["display"]
            or owner.capture_mode not in ("screen","app")
            or owner.capture_mode=="screen" and g["display"]!=owner.display
            or g["scope_kind"]!=("screen" if owner.capture_mode=="screen" else "private")
            or not hex64(g["scope_ref"]) or not hex64(g["source_ref"])
            or not uint(g["capture_epoch"],1) or not uint(g["layout_revision"],1)
            or not type(g["width_cap"]) is int or g["width_cap"] not in (1280,1920)
            or type(g["region"]) is not list or len(g["region"])!=4
            or any(type(x) not in (int,float) or not math.isfinite(x) for x in g["region"])
            or g["region"][2]<=0 or g["region"][3]<=0
            or not finite_time(g["native_captured"]) or g["native_captured"]!=d.get("captured")
            or not finite_time(d.get("captured"))
            or not finite_time(frame.meta.get("client_ts")) or g["native_captured"]>frame.meta["client_ts"]):
        raise ValueError("native frame geometry does not match accepted source JPEG")
    # Existing private FrameMeta has region; full-screen region is explicit
    # only in the trusted new sidecar, not guessed from encoded scale.
    if d.get("region") is not None and d["region"]!=g["region"]:raise ValueError("native frame region mismatch")
    expected_scale=g["frame_size"][0]/g["region"][2]
    if not finite_time(d.get("scale")) or not math.isclose(d["scale"],expected_scale,rel_tol=1e-12,abs_tol=1e-12):
        raise ValueError("native frame scale mismatch")
    sw,sh=g["source_size"];cap=g["width_cap"]
    factor=(sw+cap-1)//cap
    dw=min(sw,cap);dh=max(1,(sh*dw+sw//2)//sw)
    # Precise owner encoder or previous pinned integer-factor encoder;
    # neither accepts arbitrary dimensions or a guessed scale.
    if tuple(g["frame_size"]) not in ((sw//factor,sh//factor),(dw,dh)):
        raise ValueError("native encoder receipt dimensions mismatch")
    now=time.monotonic_ns()
    portal_diagnostic=None
    target_signature=None
    has_witness=DISPLAY_WITNESS_CAPABILITY in getattr(owner,"capabilities",())
    if g["source_kind"]=="x11_sync":
        if ("portal_diagnostic" in g or type(g["clock_ref"]) is not str or CLOCK.fullmatch(g["clock_ref"]) is None
                or not uint(g["captured_mono_ns"],1) or g["buffer_observed_ns"] is not None or g["buffer_seq"] is not None):
            raise ValueError("invalid X11 native capture clock")
        if "target_signature" in g:
            target_signature=g["target_signature"]
            if (not has_witness or g["scope_kind"]!="screen" or not hex64(target_signature)
                    or g["source_ref"]!=hashlib.sha256(
                        f'{owner.id}:{g["display"]}:x11_sync:{target_signature}'.encode("utf-8")).hexdigest()):
                raise ValueError("actual selected X11 display witness mismatch")
        elif has_witness and g["scope_kind"]=="screen":
            raise ValueError("advertised X11 display witness missing")
        # An independently identified same-clock frame can never have been
        # captured in the future. A different namespace is unavailable, not
        # normalized using local receipt time.
        if g["clock_ref"]==local_clock_ref() and g["captured_mono_ns"]>now:
            raise ValueError("native capture in future")
    elif g["source_kind"]=="portal_cached":
        if ("target_signature" in g or has_witness or g["captured_mono_ns"] is not None
                or g["clock_ref"] is not None and (type(g["clock_ref"]) is not str or CLOCK.fullmatch(g["clock_ref"]) is None)
                or g["buffer_observed_ns"] is not None and not uint(g["buffer_observed_ns"],1)
                or g["buffer_seq"] is not None and not uint(g["buffer_seq"],1)):
            raise ValueError("invalid Portal diagnostic observation")
        if "portal_diagnostic" in g:
            if g["buffer_seq"] is None:raise ValueError("Portal diagnostic lacks its buffer sequence")
            portal_diagnostic=parse_portal_diagnostic(g["portal_diagnostic"])
    else:raise ValueError("unknown native frame source")
    focus=parse_native_focus(owner,d,g,target_signature,now)
    from .native_document_focus import parse_native_document_focus
    document_focus=parse_native_document_focus(owner,d,g,target_signature,now)
    from .native_key_nav import parse_key_nav
    key_nav=parse_key_nav(owner,d,g,target_signature,now)
    receipt=NativeFrameReceipt(g["native_session"],g["seq"],g["display"],g["scope_kind"],g["scope_ref"],g["source_ref"],
        g["source_kind"],g["clock_ref"],g["capture_epoch"],g["layout_revision"],tuple(g["source_size"]),tuple(g["frame_size"]),
        tuple(g["region"]),g["width_cap"],g["captured_mono_ns"],g["buffer_observed_ns"],g["buffer_seq"],float(g["native_captured"]),now,portal_diagnostic,target_signature,focus,document_focus,key_nav)
    receipt.mapping() # actual dimensions/aspect/region, independently checked
    return frame,receipt

def _inbox(owner):
    box=getattr(owner,"_kouwen_native_receipts",None)
    if box is None:box=owner._kouwen_native_receipts=deque(maxlen=16)
    return box

def native_factory(owner):return getattr(owner,"_kouwen_native_frame_factory",None)

def latest_portal_diagnostic(owner):
    """Private local diagnostic; never a frame identity or grant."""
    box=_inbox(owner)
    if owner.owner is not True or owner.local or owner.closing or not capability(owner) or not box:return None
    f,r=box[-1]
    return (r.portal_diagnostic if r.source_kind=="portal_cached" and owner.ring.newest() is f
            and r.native_session==owner.id and f.meta.get("meta_received") is True
            and owner.frame_hold(f) is None else None)

def retire_frame_identity(owner):
    _inbox(owner).clear()
    f=native_factory(owner)
    if f is not None:f.suspend()

def record_geometry(owner,parsed):
    """Run only after the original FrameMeta has completed for the exact JPEG."""
    if parsed is None:
        if capability(owner):retire_frame_identity(owner)
        return False
    frame,r=parsed
    if (owner.ring.newest() is not frame or not frame.meta.get("meta_received")
            or frame.meta.get("captured")!=r.native_captured or frame.meta.get("display")!=r.display
            or owner.guard_tripped() or owner.frame_hold(frame) is not None):
        retire_frame_identity(owner);return False
    box=_inbox(owner)
    if box:
        old,prior=box[-1]
        if r.frame_seq<=prior.frame_seq:
            if old is frame and r==prior:return True
            retire_frame_identity(owner);return False
        if (r.capture_epoch<prior.capture_epoch or r.layout_revision<prior.layout_revision
                or r.captured_mono_ns is not None and prior.captured_mono_ns is not None
                   and r.captured_mono_ns<prior.captured_mono_ns):
            retire_frame_identity(owner);return False
    if box and r.frame_seq>box[-1][1].frame_seq+1:
        retire_frame_identity(owner) # missing/invalid old meta: never revive older lease
        box=_inbox(owner)
    box.append((frame,r))
    f=native_factory(owner)
    if f is not None:f.publish(frame,r)
    return True

class NativeFrameFactory:
    """One trusted original Console/ComputerSession, generation and clock.
    FrameMailbox stores references only; JPEG bytes are the original Ring.
    """
    def __init__(self,owner,owner_generation,clock_ref):
        from .session import ComputerSession
        if (not isinstance(owner,ComputerSession) or owner.owner is not True or owner.local or owner.ws is None or not capability(owner)
                or not uint(owner_generation,1) or clock_ref is None or clock_ref!=local_clock_ref()):
            raise ValueError("verified native frame owner and same local clock required")
        self.owner=owner;self.ws=owner.ws;self.generation=owner_generation;self.clock_ref=clock_ref
        self.mailbox=None;self._identities=deque(maxlen=16)
        self._scope_source=None;self._last_epoch=-1;self._last_layout=-1;self._last_source_geometry=None
        self._last_seq=0;self._last_capture=-1;self._digest_bytes=None;self._digest=None
        self._retired=False
        self._presentation_pin=None
        self._c3_source_pin=None
        owner.ring._kouwen_c3_pin_current=self._c3_pinned_frame
    def now_ns(self):return time.monotonic_ns()
    def live(self):
        o=self.owner
        return (not self._retired and o.ws is self.ws and o.owner is True and not o.local
                and not o.closing and not o.stopping and not o.guard_tripped() and capability(o))
    def suspend(self):
        self._c3_source_pin=None
        if self.mailbox is not None:self.mailbox.retire()
        self._presentation_pin=None
        self.mailbox=None;self._identities.clear();self._digest_bytes=None;self._digest=None
    def retire(self):
        self._retired=True;self.suspend()
    def publish(self,frame,r):
        try:
            if (not self.live() or type(r) is not NativeFrameReceipt or r.native_session!=self.owner.id
                    or self.owner.ring.newest() is not frame or not retained(self.owner.ring,frame)
                    or frame.meta.get("captured")!=r.native_captured or frame.meta.get("meta_received") is not True
                    or (frame.width,frame.height)!=r.frame_size or self.owner.frame_hold(frame) is not None):
                self.suspend();return False
            if r.source_kind!="x11_sync" or r.clock_ref!=self.clock_ref or r.captured_mono_ns is None:
                self.suspend();return False
            if not 0<r.captured_mono_ns<=r.received_ns<=self.now_ns():
                self.suspend();return False
            source=r.scope_ref,r.source_ref
            if self._scope_source is not None and source!=self._scope_source:
                self.retire();return False # scope/actual source change needs a new trusted owner binding
            if (r.capture_epoch<self._last_epoch or r.layout_revision<self._last_layout
                    or r.frame_seq<=self._last_seq or r.captured_mono_ns<self._last_capture):
                self.retire();return False
            mapping=r.mapping()
            if (self._last_source_geometry is not None and mapping.source_geometry()!=self._last_source_geometry
                    and r.layout_revision<=self._last_layout):
                self.retire();return False
            epoch=r.epoch(self.generation)
            if self.mailbox is None or self.mailbox.epoch!=epoch:
                self.suspend();self.mailbox=FrameMailbox(epoch)
            # Identical upstream heartbeat may reuse the bytes object; avoid
            # recomputing SHA256 if truly same immutable bytes.
            if self._digest_bytes is not frame.jpeg:
                self._digest=hashlib.sha256(frame.jpeg).hexdigest()
                self._digest_bytes=frame.jpeg
            identity=FrameIdentity(self.generation,r.capture_epoch,r.scope_ref,r.source_ref,self.clock_ref,
                r.frame_seq,r.captured_mono_ns,mapping,self._digest)
            if not self.mailbox.publish(identity,received_ns=r.received_ns,now_clock_ref=self.clock_ref):
                self.retire();return False
            # One source identity and the last contiguous authenticated receipt;
            # no extra image buffer or retained intermediate JPEGs.
            pin=self._presentation_pin
            if pin is not None:
                token,pinned_source,previous,signature=pin
                if (identity.frame_seq!=previous.frame_seq+1 or identity.epoch!=pinned_source.epoch
                        or identity.mapping!=pinned_source.mapping or r.target_signature!=signature
                        or r.scope_kind!="screen" or not 0<=self.now_ns()-pinned_source.captured_ns<=8_000_000_000):
                    self._presentation_pin=None
                else:self._presentation_pin=(token,pinned_source,identity,signature)
            self._identities.append((frame,identity,frame.jpeg,r.native_captured))
            pin=self._c3_source_pin
            if pin is not None:
                token,bound,pinned_frame,ident,receipt,jpeg,prior=pin
                if (identity.frame_seq!=prior.frame_seq+1 or identity.epoch!=ident.epoch or identity.mapping!=ident.mapping
                        or r.target_signature!=receipt.target_signature or not 0<=self.now_ns()-ident.captured_ns<=3_000_000_000):
                    self._c3_source_pin=None
                else:self._c3_source_pin=(token,bound,pinned_frame,ident,receipt,jpeg,identity)
            self._scope_source=source;self._last_epoch=r.capture_epoch;self._last_layout=r.layout_revision
            self._last_source_geometry=mapping.source_geometry();self._last_seq=r.frame_seq;self._last_capture=r.captured_mono_ns
            return True
        except Exception:self.suspend();return False
    def identity_for(self,frame,owner=None):
        if not self.live() or owner is not None and owner is not self.owner or self.mailbox is None:return None
        if not retained(self.owner.ring,frame) or self.owner.frame_hold(frame) is not None:return None
        for f,i,original_jpeg,native_captured in self._identities:
            if (f is frame and frame.jpeg is original_jpeg and frame.seq==i.frame_seq
                    and (frame.width,frame.height)==(i.mapping.frame_width,i.mapping.frame_height)
                    and frame.meta.get("meta_received") is True and frame.meta.get("captured")==native_captured):
                return i
        pin=self._c3_source_pin
        return pin[3] if pin is not None and pin[2] is frame and self._c3_pinned_frame(frame) else None
    @property
    def latest(self):
        f=self.owner.ring.newest()
        i=self.identity_for(f)
        return i if i is not None and self.mailbox is not None and self.mailbox.latest==i else None
    def latest_fresh(self,max_age_ns):
        i=self.latest
        now=self.now_ns()
        return i if i is not None and uint(max_age_ns,1) and 0<=now-i.captured_ns<=max_age_ns else None
    def scope_observation(self,max_age_ns,*,allow_pending=False):
        """Previously validated scope witness, not a new frame or input grant.

        Already authorized model streams may finish reading a response while
        the next *one* ordinary JPEG's metadata arrives on the same original
        socket. The bounded local receipt age is only an incomplete-message
        grace, never inferred capture time. New image leases, proposal claims
        and final native input continue to require latest_fresh and the
        actual completed mapping. Missing/bad meta, sequence gaps, Hold,
        scope/epoch changes or Stop do not get grace.
        """
        try:
            if type(allow_pending) is not bool or not uint(max_age_ns,1) or not self.live():return None
            i=self.latest_fresh(max_age_ns)
            if i is not None:return self.latest_frame,i
            if not allow_pending or self.mailbox is None or not self._identities:return None
            old,ident,_,_=self._identities[-1]
            current=self.owner.ring.newest()
            now=self.now_ns()
            arrival=self.owner.clock.now()
            if (current is None or current is old or self.mailbox.latest!=ident
                    or self.identity_for(old)!=ident or current.seq!=ident.frame_seq+1
                    or current.meta.get("meta_received") is not None
                    or not finite_time(current.meta.get("client_ts"))
                    or current.meta.get("display")!=self.owner.display
                    or self.owner.frames_held is not None or self.owner.frame_hold(current) is not None
                    or not finite_time(current.t) or not finite_time(arrival)
                    or not 0<=arrival-current.t<=.05
                    or not 0<=now-ident.captured_ns<=max_age_ns):
                return None
            return old,ident
        except Exception:return None

    def pending_scope_observation(self,max_age_ns):
        """Only the exact next JPEG within the existing same-scope grace.
        No wait/retry for wrong source, missing scope, revocation or old frame.
        """
        if self.latest_fresh(max_age_ns) is not None:return None
        return self.scope_observation(max_age_ns,allow_pending=True)

    async def await_pending_metadata(self,max_age_ns):
        """Bounded current-owner pairing grace; not an image or input grant.
        The actual completed mapping remains mandatory for every caller.
        """
        import asyncio
        prior=self.pending_scope_observation(max_age_ns)
        if prior is None:return self.latest_fresh(max_age_ns) is not None
        frame,identity=prior;receipt=self.receipt_for(frame)
        if receipt is None:return False
        current=self.owner.ring.newest()
        if current is None or current.seq!=identity.frame_seq+1:return False
        # Same existing <=50ms half-frame window. No additional waiting on
        # permission/owner failures, app focus, or visual content equality.
        age=self.owner.clock.now()-current.t
        end=time.monotonic()+max(0.,.05-age)
        event=self.owner._frame_meta_changed
        while self.live():
            live=self.latest_fresh(max_age_ns)
            if live is not None:
                fresh=self.receipt_for(self.latest_frame)
                return (live.epoch==identity.epoch and live.mapping==identity.mapping
                        and live.frame_seq>=current.seq and fresh is not None
                        and fresh.target_signature==receipt.target_signature)
            left=end-time.monotonic()
            if left<=0:return False
            event.clear()
            try:await asyncio.wait_for(event.wait(),min(.005,left))
            except asyncio.TimeoutError:pass
        return False

    def receipt_for(self,frame):
        i=self.identity_for(frame)
        if i is None:return None
        actual=next((r for f,r in _inbox(self.owner) if f is frame and r.frame_seq==i.frame_seq),None)
        if actual is not None:return actual
        pin=self._c3_source_pin
        return pin[4] if pin is not None and pin[2] is frame and pin[3]==i and self._c3_pinned_frame(frame) else None
    @property
    def latest_frame(self):
        f=self.owner.ring.newest()
        return f if self.latest is not None else None
    def exact_target_current(self,identity,latest):
        """Conservative actual visual witness for unchanged content, not
        permission. A changed image needs real independent target review;
        never assume that a newer heartbeat or receipt means same target.
        """
        if (not self.live() or type(identity) is not FrameIdentity or type(latest) is not FrameIdentity
                or self.latest!=latest or identity.epoch!=latest.epoch or identity.mapping!=latest.mapping):
            return False
        return (identity.content_sha256==latest.content_sha256
                and any(i==identity and self.identity_for(f)==identity for f,i,_,_ in self._identities)
                and all(i.epoch==identity.epoch and i.mapping==identity.mapping and i.content_sha256==identity.content_sha256
                    for _,i,_,_ in self._identities if identity.frame_seq<=i.frame_seq<=latest.frame_seq))
    def bound_frame_current(self,binding,frame=None):
        i=binding.frame_identity;latest=self.latest
        return (latest is not None and type(i) is FrameIdentity and binding.owner_generation==self.generation
                and (frame is None or self.identity_for(frame)==i) and self.exact_target_current(i,latest))
    def _scroll_source_allowed(self,binding):
        # Preserve the original keyboard-only lower-level fixture seam. A
        # voice observation can acquire this special witness ONLY inside the
        # actual separate reviewed voice+keyboard trial owner generation.
        from .scroll_trial import scroll_trial_source_allowed
        trial=getattr(getattr(getattr(self.owner,"_direct_owner_runtime",None),"selection",None),"c_trial",None)
        return (type(binding) is Binding and
                (binding.source=="text" if trial is None else scroll_trial_source_allowed(trial,binding.source)))

    def focus_for(self,frame):
        from .chained_trial import C2_FOCUS_CAPABILITY
        r=self.receipt_for(frame)
        return r.focus if r is not None and C2_FOCUS_CAPABILITY in self.owner.capabilities else None

    def document_focus_for(self,frame):
        from .native_document_focus import C3_DOCUMENT_CAPABILITY,NativeDocumentFocus
        r=self.receipt_for(frame)
        return r.document_focus if r is not None and C3_DOCUMENT_CAPABILITY in self.owner.capabilities and type(r.document_focus) is NativeDocumentFocus else None

    def key_nav_for(self,frame):
        from .native_key_nav import C3_KEY_NAV_CAPABILITY,NativeKeyNav
        r=self.receipt_for(frame)
        return (r.key_nav if r is not None and C3_KEY_NAV_CAPABILITY in self.owner.capabilities
                and set(self.owner.displays)=={self.owner.display} and type(r.key_nav) is NativeKeyNav else None)

    def create_c3_key_nav_witness(self,binding,frame,cmd,*,identity=None,max_age_ns=3_000_000_000):
        """Exact actual original keyboard focus and signed same-display frames.
        No synthetic point/window role, arbitrary text permission or OS action.
        """
        from .native_key_nav import key_nav_command,NativeKeyNav,window_keyboard_command,C3_WINDOW_KEYBOARD_CAPABILITY
        from .verified_readback import native_clock_required
        try:
            base=binding.frame_identity;original=base if identity is None else identity
            o=self.owner;mailbox=self.mailbox
            window_keyboard=C3_WINDOW_KEYBOARD_CAPABILITY in o.capabilities
            if (not (key_nav_command(cmd) or window_keyboard and window_keyboard_command(cmd)) or not self._c3_source_allowed(binding)
                    or binding.dsh_session_ref is not None or binding.owner_generation!=self.generation
                    or type(original) is not FrameIdentity or original.epoch!=base.epoch
                    or original.mapping!=base.mapping or original.frame_seq<base.frame_seq
                    or mailbox is None or original.epoch!=mailbox.epoch or self.identity_for(frame)!=original
                    or not uint(max_age_ns,1,3_000_000_000)):return None
            focus=self.key_nav_for(frame)
            if type(focus) is not NativeKeyNav or not focus.permits(cmd,window_keyboard):return None
            def live():
                return (self._c3_source_allowed(binding) and self.live() and self.mailbox is mailbox
                    and o.platform=="linux" and o.mode=="drive" and o.consent is True and "drive" in o.modes
                    and o.capture_mode=="screen" and not o.private_capture and o.frames_held is None
                    and set(o.displays)=={o.display} and str(o.display)==original.mapping.display_ref
                    and DISPLAY_WITNESS_CAPABILITY in o.capabilities and native_clock_required(o)
                    and 0<=self.now_ns()-original.captured_ns<=max_age_ns
                    and (identity is not None or self.now_ns()<binding.deadline_ns))
            def signed(f,i):
                r=self.receipt_for(f);p=self.key_nav_for(f)
                return (r is not None and r.source_kind=="x11_sync" and r.scope_kind=="screen"
                        and r.target_signature==focus.target_signature and r.native_session==o.id
                        and r.display==o.display and r.epoch(self.generation)==i.epoch and r.mapping()==i.mapping
                        and self.identity_for(f)==i and focus.same_focus(p))
            def witness(i,latest):
                try:
                    if (i!=original or type(latest) is not FrameIdentity or latest!=self.latest
                            or latest.epoch!=i.epoch or latest.mapping!=i.mapping or not live()
                            or not 0<=latest.frame_seq-i.frame_seq<16):return False
                    rows=[(f,k) for f,k,_,_ in self._identities if i.frame_seq<=k.frame_seq<=latest.frame_seq]
                    if (len(rows)!=latest.frame_seq-i.frame_seq+1 or rows[0][0] is not frame or rows[0][1]!=i
                            or rows[-1][0] is not self.latest_frame or rows[-1][1]!=latest):return False
                    return (all(k.frame_seq==n and k.epoch==i.epoch and k.mapping==i.mapping and signed(f,k)
                                for n,(f,k) in enumerate(rows,i.frame_seq))
                            and self.latest==latest and live())
                except Exception:return False
            return witness if live() and signed(frame,original) else None
        except Exception:return None

    def _c2_source_allowed(self,binding):
        from .chained_trial import is_chain_trial,direct_trial_source_allowed
        trial=getattr(getattr(getattr(self.owner,"_direct_owner_runtime",None),"selection",None),"c_trial",None)
        return type(binding) is Binding and is_chain_trial(trial) and direct_trial_source_allowed(trial,binding.source)

    def create_scroll_target_witness(self,binding,frame,point):
        return self._create_point_witness(binding,frame,point)

    def create_c2_target_witness(self,binding,frame,point,*,identity=None,max_age_ns=3_000_000_000):
        return self._create_point_witness(binding,frame,point,c2=True,source_identity=identity,max_age_ns=max_age_ns)

    def _c3_source_allowed(self,binding):
        from .chained_trial import C3_POINTER_CAPABILITY,C3_WIRE_CAPABILITY,is_c3_trial
        selection=getattr(getattr(self.owner,"_direct_owner_runtime",None),"selection",None)
        return (is_c3_trial(getattr(selection,"c_trial",None)) and self._c2_source_allowed(binding)
                and {C3_POINTER_CAPABILITY,C3_WIRE_CAPABILITY}<=self.owner.capabilities)

    def _c3_pin_current(self,identity,latest):
        try:
            p=self._c3_source_pin
            if p is None:return False
            _,bound,frame,source,receipt,jpeg,observed=p
            last=self._identities[-1]
            o=self.owner
            if not 0<=self.now_ns()-source.captured_ns<=3_000_000_000:
                self._c3_source_pin=None;return False
            return (identity==source and latest==observed and self.mailbox is not None and self.mailbox.latest==latest
                    and last[1]==latest and o.ring.newest() is last[0] and last[0].jpeg is last[2]
                    and latest.epoch==source.epoch and latest.mapping==source.mapping
                    and self.live() and self._c3_source_allowed(bound) and o.frames_held is None
                    and frame.jpeg is jpeg and frame.seq==source.frame_seq and frame.meta.get("captured")==receipt.native_captured
                    and frame.meta.get("meta_received") is True and o.frame_hold(frame) is None
                    and (frame.width,frame.height)==(source.mapping.frame_width,source.mapping.frame_height))
        except Exception:return False

    def _c3_pinned_frame(self,frame):
        p=self._c3_source_pin
        return p is not None and p[2] is frame and self._c3_pin_current(p[3],p[6])

    def pin_c3_source(self,binding,frame):
        # Only exact ring-resident real source may create the sole new pin.
        # Subsequent authenticated publishes track continuous same selected
        # geometry; old pixel bytes are not copied or remapped.
        try:
            from dataclasses import replace
            if not any(x is frame for x in self.owner.ring.latest(16)):return None
            i=self.identity_for(frame);latest=self.latest;r=self.receipt_for(frame)
            if i is None or r is None or latest is None or not hex64(r.target_signature):return None
            bound=replace(binding,frame_identity=i)
            if not self._c3_display_observation_current(bound,i,latest):return None
            token=object();self._c3_source_pin=(token,bound,frame,i,r,frame.jpeg,latest)
            def clear():
                if self._c3_source_pin is not None and self._c3_source_pin[0] is token:self._c3_source_pin=None
            return clear
        except Exception:return None

    def _c3_display_observation_current(self,binding,identity,latest):
        """Dynamic C3 model observation, not an input or action witness.
        The exact action is bound separately after strict model parsing.
        """
        try:
            from .verified_readback import native_clock_required
            o=self.owner
            if (not self._c3_source_allowed(binding) or not self.live()
                    or type(identity) is not FrameIdentity or type(latest) is not FrameIdentity
                    or binding.owner_generation!=self.generation or binding.frame_identity!=identity
                    or latest!=self.latest or identity.epoch!=latest.epoch or identity.mapping!=latest.mapping
                    or o.platform!="linux" or o.mode!="drive" or o.consent is not True or "drive" not in o.modes
                    or o.capture_mode!="screen" or o.private_capture or o.frames_held is not None
                    or str(o.display)!=identity.mapping.display_ref or DISPLAY_WITNESS_CAPABILITY not in o.capabilities
                    or not native_clock_required(o)):return False
            if self._c3_pin_current(identity,latest):return True
            if not 0<=latest.frame_seq-identity.frame_seq<16:return False
            rows=[(f,i) for f,i,_,_ in self._identities if identity.frame_seq<=i.frame_seq<=latest.frame_seq]
            if (len(rows)!=latest.frame_seq-identity.frame_seq+1 or rows[0][1]!=identity
                    or rows[-1][1]!=latest or rows[-1][0] is not self.latest_frame):return False
            source=self.receipt_for(rows[0][0])
            if source is None or not hex64(source.target_signature):return False
            for n,(f,i) in enumerate(rows,identity.frame_seq):
                r=self.receipt_for(f)
                if (i.frame_seq!=n or i.epoch!=identity.epoch or i.mapping!=identity.mapping
                        or r is None or r.source_kind!="x11_sync" or r.scope_kind!="screen"
                        or r.target_signature!=source.target_signature or r.native_session!=o.id
                        or r.display!=o.display or r.epoch(self.generation)!=identity.epoch or r.mapping()!=identity.mapping
                        or self.identity_for(f)!=i):return False
            return self.latest==latest and self.live() and self._c3_source_allowed(binding)
        except Exception:return False

    def _pin_presentation(self,binding,frame):
        i=self.identity_for(frame)
        if i is None or i!=binding.frame_identity or self.latest!=i or not self._c3_display_observation_current(binding,i,i):return None
        r=self.receipt_for(frame)
        token=object()
        self._presentation_pin=(token,i,i,r.target_signature)
        def release():
            if self._presentation_pin is not None and self._presentation_pin[0] is token:self._presentation_pin=None
        return release

    def _presentation_current(self,binding,identity,latest):
        try:
            from .answer_overlay import offered
            pin=self._presentation_pin
            if (pin is None or pin[1]!=identity or pin[2]!=latest or self.latest!=latest
                    or binding.frame_identity!=identity or binding.owner_generation!=self.generation
                    or not self._c3_source_allowed(binding) or not offered(self.owner)
                    or not self.live() or self.owner.frames_held is not None
                    or str(self.owner.display)!=identity.mapping.display_ref
                    or DISPLAY_WITNESS_CAPABILITY not in self.owner.capabilities
                    or not 0<=self.now_ns()-identity.captured_ns<=8_000_000_000):
                return False
            r=self.receipt_for(self.latest_frame)
            return (r is not None and r.target_signature==pin[3] and r.native_session==self.owner.id
                    and r.epoch(self.generation)==identity.epoch and r.mapping()==identity.mapping)
        except Exception:return False

    def create_c3_scope_keyboard_witness(self,binding,frame,cmd,*,identity=None,max_age_ns=3_000_000_000):
        """Actual selected-display observation and owner authority, no focus proof.

        The native backend independently consumes the exact retained scope
        frame before checked OS key events; no application metadata or local
        semantic confirmation is required. Current scope is single display.
        """
        from .native_key_nav import C3_WINDOW_KEYBOARD_CAPABILITY,scope_keyboard_command
        try:
            o=self.owner;base=binding.frame_identity;i=base if identity is None else identity
            # The whole-root reserved desktop ID is an actual independently
            # selected signed root capture; a physical-monitor grant is not
            # expanded. Native cap additionally verifies selected canvas
            # covers the actual complete X root before allowing global keys.
            def desktop_scope():
                return o.display==2147483647 or set(o.displays)-{2147483647}=={o.display}
            if (C3_WINDOW_KEYBOARD_CAPABILITY not in o.capabilities or not scope_keyboard_command(cmd)
                    or not self._c3_source_allowed(binding) or binding.dsh_session_ref is not None
                    or type(i) is not FrameIdentity or i.epoch!=base.epoch or i.mapping!=base.mapping or i.frame_seq<base.frame_seq
                    or self.identity_for(frame)!=i or not desktop_scope() or not uint(max_age_ns,1,3_000_000_000)):return None
            # Same immutable scope/profile/owner binding, only the already
            # verified subsequent native observation identity changes here.
            from dataclasses import replace
            current=replace(binding,frame_identity=i)
            def witness(source,latest):
                return (source==i and (identity is not None or self.now_ns()<binding.deadline_ns)
                        and 0<=self.now_ns()-i.captured_ns<=max_age_ns and desktop_scope()
                        and self._c3_display_observation_current(current,i,latest))
            return witness if witness(i,self.latest) else None
        except Exception:return None

    def create_c3_target_witness(self,binding,frame,cmd,*,identity=None,max_age_ns=3_000_000_000):
        from .chained_trial import c3_command_allowed,C3_POINTER_VERBS
        try:
            from .native_key_nav import C3_WINDOW_KEYBOARD_CAPABILITY
            if not self._c3_source_allowed(binding) or not c3_command_allowed(cmd,first=identity is None,window_keyboard=C3_WINDOW_KEYBOARD_CAPABILITY in self.owner.capabilities):return None
            from .c3_display_mark import MARK_VERBS,available_verbs,mark_bounds
            if cmd.verb in MARK_VERBS:
                b=mark_bounds(cmd,frame)
                if cmd.verb not in available_verbs(self.owner.capabilities) or b is None:return None
                a,z=b[:2],b[2:]
                return self._create_point_witness(binding,frame,a,c2=True,
                    source_identity=identity,max_age_ns=max_age_ns,extra_point=z if z!=a else None,clip_c3=True)
            from .native_key_nav import key_nav_command,scope_keyboard_command,C3_WINDOW_KEYBOARD_CAPABILITY
            if C3_WINDOW_KEYBOARD_CAPABILITY in self.owner.capabilities and scope_keyboard_command(cmd):
                return self.create_c3_scope_keyboard_witness(binding,frame,cmd,identity=identity,max_age_ns=max_age_ns)
            if key_nav_command(cmd):
                return self.create_c3_key_nav_witness(binding,frame,cmd,identity=identity,max_age_ns=max_age_ns)
            if cmd.verb not in C3_POINTER_VERBS:return None
            if cmd.verb!="drag":
                return self._create_point_witness(binding,frame,(cmd.args["x"],cmd.args["y"]),
                    c2=True,source_identity=identity,max_age_ns=max_age_ns,clip_c3=True)
            # Both endpoints and the entire bounded straight corridor are
            # inside the real selected display. C3 is a dynamic scene: every
            # actual signed frame must keep its mapping/epoch/scope, but
            # scene pixels are observations, not a frozen input permission.
            a=cmd.args
            return self._create_point_witness(binding,frame,(a["x1"],a["y1"]),
                c2=True,source_identity=identity,max_age_ns=max_age_ns,
                extra_point=(a["x2"],a["y2"]),clip_c3=True)
        except Exception:return None

    def _create_point_witness(self,binding,frame,point,*,c2=False,source_identity=None,max_age_ns=3_000_000_000,
                              extra_point=None,clip_c3=False):
        """One local authorized point on the original signed frame.

        Historical C1/C2 use exact decoded RGB pixels of a bounded ROI.
        Selected C3 is instead a continuously observed, dynamic display
        mapping: require real, fresh, contiguous signed observations of the
        SAME selected display, source, epoch and physical coordinates. Do
        not make changing content a semantic veto. The model reobserves the
        actual effect and decides the next whole-goal step; the original
        native gate, exact command, leases and physical settlement remain.
        No pixel, frame, input grant or window identity is invented.
        """
        try:
            from .verified_readback import native_clock_required
            if (type(clip_c3) is not bool or clip_c3 and not c2
                    or extra_point is not None and (not clip_c3 or type(extra_point) is not tuple or len(extra_point)!=2
                        or any(type(v) is not int for v in extra_point) or extra_point==point)):return None
            source_allowed=(self._c3_source_allowed if clip_c3 else
                            self._c2_source_allowed if c2 else self._scroll_source_allowed)
            if (not source_allowed(binding) or binding.dsh_session_ref is not None
                    or binding.owner_generation!=self.generation or binding.frame_identity is None
                    or type(point) is not tuple or len(point)!=2 or any(type(v) is not int for v in point)):
                return None
            base=binding.frame_identity
            original=source_identity if c2 and source_identity is not None else base
            mailbox=self.mailbox;o=self.owner
            def current_age():
                now=self.now_ns()
                if not c2 or source_identity is None:return 0<=now<binding.deadline_ns
                return (type(max_age_ns) is int and 0<max_age_ns<=3_000_000_000
                        and 0<=now-original.captured_ns<=max_age_ns)
            if (type(original) is not FrameIdentity or original.epoch!=base.epoch
                    or original.mapping!=base.mapping or original.frame_seq<base.frame_seq
                    or mailbox is None or original.epoch!=mailbox.epoch or self.identity_for(frame)!=original
                    or original.clock_ref!=self.clock_ref or not current_age()):
                return None
            x,y=point;mapping=original.mapping
            mapping.to_region(x,y) # same physical pixel mapping; never rewrite the model's point
            w,h=mapping.frame_width,mapping.frame_height
            rx=max(48,min(96,w//10));ry=max(36,min(96,h//6))
            if extra_point is None:box=(x-rx,y-ry,x+rx+1,y+ry+1)
            else:
                x2,y2=extra_point
                mapping.to_region(x2,y2) # independently validate actual destination
                box=(min(x,x2)-rx,min(y,y2)-ry,max(x,x2)+rx+1,max(y,y2)+ry+1)
            if clip_c3:
                # Every relevant visible pixel at a real display edge is
                # retained, with no invented off-screen margin or padding.
                # Native mapping already proved both points in-display.
                box=(max(0,box[0]),max(0,box[1]),min(w,box[2]),min(h,box[3]))
            bounded_box=0<=box[0]<box[2]<=w and 0<=box[1]<box[3]<=h
            # Legacy C1/C2 decode a JPEG ROI, so preserve the original
            # decode-work budget. Dynamic C3 never crops or decodes pixels;
            # a large/tall valid native display mapping is not an input
            # permission failure. Its actual mapped bounds remain strict.
            full_roi=bounded_box and w*h<=4*1024*1024
            source=self.receipt_for(frame)
            if source is None or not hex64(source.target_signature):return None
            signature=source.target_signature

            def screen_live():
                return (source_allowed(binding) and self.live() and self.mailbox is mailbox and o.platform=="linux"
                        and o.mode=="drive" and o.consent is True and "drive" in o.modes
                        and o.capture_mode=="screen" and not o.private_capture and o.frames_held is None
                        and str(o.display)==mapping.display_ref
                        and DISPLAY_WITNESS_CAPABILITY in o.capabilities and native_clock_required(o)
                        and current_age())

            def signed(f,i):
                r=self.receipt_for(f)
                return (r is not None and r.source_kind=="x11_sync" and r.scope_kind=="screen"
                        and r.target_signature==signature and r.native_session==o.id
                        and r.display==o.display and r.epoch(self.generation)==original.epoch
                        and r.mapping()==mapping and self.identity_for(f)==i)

            if clip_c3 and not bounded_box or not screen_live() or not signed(frame,original):return None
            cache={}

            def crop_digest(f,i):
                if i.content_sha256 in cache:return cache[i.content_sha256]
                if len(cache)>=16 or not full_roi or not 0<len(f.jpeg)<=3*1024*1024:return None
                from io import BytesIO
                from PIL import Image
                with Image.open(BytesIO(f.jpeg)) as im:
                    if im.format!="JPEG" or im.size!=(w,h):return None
                    # Exact pixels, not lossy threshold/perceptual match,
                    # and no padded area if the proposed point is at an edge.
                    rgb=im.crop(box).convert("RGB")
                    value=hashlib.sha256(rgb.tobytes()).digest()
                cache[i.content_sha256]=value
                return value

            def witness(identity,latest):
                try:
                    if (identity!=original or type(latest) is not FrameIdentity or latest!=self.latest
                            or latest.epoch!=original.epoch or latest.mapping!=mapping or not screen_live()):
                        return False
                    if clip_c3 and self._c3_pin_current(original,latest):
                        return self.identity_for(frame)==original and signed(frame,original) and signed(self.latest_frame,latest)
                    if not 0<=latest.frame_seq-original.frame_seq<16:return False
                    rows=[(f,i) for f,i,_,_ in self._identities
                          if original.frame_seq<=i.frame_seq<=latest.frame_seq]
                    if (len(rows)!=latest.frame_seq-original.frame_seq+1
                            or rows[0][0] is not frame or rows[0][1]!=original or rows[-1][0] is not self.latest_frame
                            or rows[-1][1]!=latest):
                        return False
                    # Missing middle receipts/frames, different mapping or
                    # any scope/target change cannot be hidden by the crop.
                    for n,(f,i) in enumerate(rows,original.frame_seq):
                        if (i.frame_seq!=n or i.epoch!=original.epoch or i.mapping!=mapping
                                or not signed(f,i)):
                            return False
                    # C3 reviewer explicitly approved the selected display
                    # for continuous control even while its content changes.
                    # Signed exact frame/mapping and live scope above are the
                    # physical target witness; no static-pixel equality gate.
                    # Older C1/C2 retain their historical exact ROI contract.
                    if not clip_c3 and not self.exact_target_current(original,latest):
                        expected=crop_digest(frame,original)
                        if expected is None or any(crop_digest(f,i)!=expected for f,i in rows):return False
                    return (screen_live() and self.latest==latest and self.latest_frame is rows[-1][0]
                            and self.identity_for(frame)==original and signed(rows[-1][0],latest))
                except Exception:return False
            return witness
        except Exception:return None

    def lease(self,binding,authority,*,max_age_ns,target_current=None,readback=None,allow_scroll_target=False,allow_c2_target=False,allow_c3_target=False,allow_c3_presentation=False):
        """Use only the actual existing FrameLease and trusted Host authority.
        Default witness is exact unchanged current pixels; an actual original
        owner-specific target verifier can supply a stronger proof separately.
        """
        from .frame_lease import FrameLease
        from .answer_overlay import offered
        if (type(allow_c3_presentation) is not bool
                or allow_c3_presentation and (readback is not None or not offered(self.owner)
                                               or not self._c3_source_allowed(binding))
                or type(allow_c3_target) is not bool or allow_c3_target and
                (allow_c2_target or allow_scroll_target or target_current is not None or readback is not None
                 or not self._c3_source_allowed(binding))
                or type(allow_c2_target) is not bool or allow_c2_target and
                (allow_scroll_target or target_current is not None or readback is not None or not self._c2_source_allowed(binding))
                or type(allow_scroll_target) is not bool or allow_scroll_target and
                (target_current is not None or readback is not None or not self._scroll_source_allowed(binding))
                or self.latest is None or self.mailbox is None or binding.frame_identity is None
                or binding.owner_generation!=self.generation
                or binding.frame_identity.epoch!=self.mailbox.epoch
                or not any(self.identity_for(f)==binding.frame_identity for f,_,_,_ in self._identities)):
            return None
        # Reading the selected changing display is not permission to act:
        # C3 still requires binding the actual strict proposed command later.
        witness=((lambda i,latest:self._c3_display_observation_current(binding,i,latest))
                 if allow_c3_target else self.exact_target_current if target_current is None else target_current)
        options={"scroll_witness_factory":self.create_scroll_target_witness} if allow_scroll_target else (
            {"c2_witness_factory":self.create_c2_target_witness} if allow_c2_target else
            {"c3_witness_factory":self.create_c3_target_witness,"c3_source_pin":self.pin_c3_source,
             "c3_source_current":self._c3_pin_current} if allow_c3_target else {})
        # A screen writing may be independent of C's candidate/physical
        # readiness. Use the same signed dynamic selected-display continuity
        # solely for display presentation, not the ordinary model/input lease.
        presentation=(lambda i,latest:self._presentation_current(binding,i,latest)) if allow_c3_presentation else None
        try:return FrameLease(binding,ring=self.owner.ring,mailbox=self.mailbox,authority=authority,
            now_ns=self.now_ns,clock_ref=self.clock_ref,max_age_ns=max_age_ns,target_current=witness,readback=readback,
            presentation_target=presentation,presentation_pin=(lambda frame:self._pin_presentation(binding,frame)) if allow_c3_presentation else None,**options)
        except (TypeError,ValueError):return None

def bind_factory(owner,generation,clock_ref):
    current=native_factory(owner)
    if current is not None:
        return current if current.generation==generation and current.clock_ref==clock_ref and current.live() else None
    try:f=NativeFrameFactory(owner,generation,clock_ref)
    except (ValueError,TypeError):return None
    owner._kouwen_native_frame_factory=f
    # Latest ACTUAL frame may already be present from native prewarming.
    # Bind its original receipt, not a guessed screenshot time/geometry.
    box=_inbox(owner)
    if box:
        frame,r=box[-1]
        if owner.ring.newest() is frame:f.publish(frame,r)
    return f
