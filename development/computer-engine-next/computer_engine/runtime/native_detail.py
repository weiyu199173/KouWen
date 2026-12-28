"""Single native same-frame high-detail observation for an actual strict C.

No new source, input, model request, or old JPEG crop masquerading as detail.
Only original gated continued inspect may create the typed request; only exact
same native command result and original next main FrameIdentity can publish.
"""
from __future__ import annotations
import base64,json,math
from dataclasses import dataclass,field
from io import BytesIO
from PIL import Image
from freefall.types import Frame
from freefall.commands import Command
from .native_frame_factory import native_factory,hex64
from .frame_contract import FrameIdentity
from .verified_readback import retained,matches_frame,finite_time
CAPABILITY="kouwen.native-detail.v1"
MAX_BYTES=2*1024*1024
MAX_RAW_AREA=1920*1080
def _rect(cmd):
    a=cmd.args;v=tuple(a[k] for k in ("x","y","w","h"))
    if any(type(i) is not int for i in v) or v[0]<0 or v[1]<0 or v[2]<1 or v[3]<1:return None
    return v
def raw_rect(rect,frame,source):
    x,y,w,h=rect;fw,fh=frame;sw,sh=source
    if (not all(type(i) is int for i in (*rect,*frame,*source)) or not 0<fw<=sw or not 0<fh<=sh
        or x<0 or y<0 or w<=0 or h<=0 or x+w>fw or y+h>fh):return None
    x0=x*sw//fw;y0=y*sh//fh
    x1=((x+w)*sw+fw-1)//fw;y1=((y+h)*sh+fh-1)//fh
    area=(x1-x0)*(y1-y0)
    if area<1 or area>MAX_RAW_AREA or area>sw*sh//2:return None
    return [x0,y0,x1-x0,y1-y0]
@dataclass(frozen=True,slots=True)
class _Request:
    command_id:str
    original:Frame=field(repr=False,compare=False)
    source:FrameIdentity=field(repr=False)
    wire:dict=field(repr=False,compare=False)
@dataclass(frozen=True,slots=True)
class _Detail:
    main:Frame=field(repr=False,compare=False)
    identity:FrameIdentity=field(repr=False)
    crop:Frame=field(repr=False,compare=False)
class NativeDetailSlot:
    def __init__(self,seed):
        self.seed=seed;self.pending=None;self.ready=None;self.offered=None
    def retire(self):
        self.pending=self.ready=self.offered=None
    def _owner(self):
        return self.seed._owner
    def _factory(self):
        return native_factory(self._owner())
    def _live(self):
        s=self.seed;o=self._owner()
        try:
            return (not s._first_active and s._proof is not None and s.action_ledger.ready is True and s._task_current()
                and CAPABILITY in o.capabilities and s._brain.provider is s.provider)
        except Exception:return False
    def prepare(self,cmd,frame,item):
        """Native request is generated after the original gate + before_post."""
        try:
            s=self.seed;o=self._owner();f=self._factory()
            if (not self._live() or self.pending is not None or self.ready is not None or self.offered is not None
                or type(cmd) is not Command or cmd.verb!="inspect" or f is None
                or not s.gate_scope(cmd,frame) or f.latest_frame is not frame
                or item.get("frame_seq")!=frame.seq or item.get("seq")!=frame.seq
                or item.get("line")!=cmd.raw or type(item.get("cmd_id")) is not str):return None
            i=s._identity(frame);r=_rect(cmd);receipt=f.receipt_for(frame)
            if (type(i) is not FrameIdentity or f.latest_fresh(s.lease._age)!=i or r is None
                or receipt is None or receipt.source_kind!="x11_sync" or not hex64(receipt.target_signature)
                or cmd.raw!="inspect "+" ".join(map(str,r))):return None
            m=i.mapping;size=[m.frame_width,m.frame_height];src=[m.source_width,m.source_height]
            if raw_rect(r,size,src) is None:return None
            q={"v":1,"owner_generation":i.owner_generation,"native_task_id":s._native_id,
                "execution_revision":s.execution.revision,"from_seq":i.frame_seq,"capture_epoch":i.capture_epoch,
                "layout_revision":m.layout_revision,"target_signature":receipt.target_signature,
                "clock_ref":i.clock_ref,"source_size":src,"frame_size":size,"region":[float(x) for x in m.region],"rect":list(r)}
            if not self._live():return None
            self.pending=_Request(item["cmd_id"],frame,i,q)
            return {**q}
        except (AttributeError,KeyError,TypeError,ValueError,OverflowError):return None
    def abort_request(self):
        self.pending=None
    def accept(self,cmd_id,reply):
        p,self.pending=self.pending,None
        try:
            if (p is None or cmd_id!=p.command_id or not self._live() or type(reply) is not dict
                or reply.get("cmd_id")!=cmd_id or reply.get("ok") is not True or not finite_time(reply.get("at"))):
                return False
            v=reply.get("observed")
            if (type(v) is not dict or set(v)!={"via","v","request","main_seq","source_size","raw_rect","size","jpeg"}
                or v["via"]!="native-detail" or type(v["v"]) is not int or v["v"]!=1
                or type(v["request"]) is not dict or json.dumps(v["request"],sort_keys=True,allow_nan=False)!=json.dumps(p.wire,sort_keys=True,allow_nan=False)
                or type(v["main_seq"]) is not int or v["main_seq"]!=p.source.frame_seq+1
                or v["source_size"]!=p.wire["source_size"]):return False
            if not (type(v["raw_rect"]) is list and all(type(i) is int for i in v["raw_rect"])):
                return False
            expected=raw_rect(p.wire["rect"],p.wire["frame_size"],p.wire["source_size"])
            if expected is None or v["raw_rect"]!=expected:return False
            _,_,rw,rh=expected;k=(rw+1920-1)//1920
            size=[rw//k,rh//k]
            if (type(v["size"]) is not list or any(type(i) is not int for i in v["size"])
                or v["size"]!=size or not all(0<n<=65535 for n in size)):return False
            b=v["jpeg"]
            if type(b) is not str or not 0<len(b)<=4*((MAX_BYTES+2)//3):return False
            jpeg=base64.b64decode(b,validate=True)
            if (not 0<len(jpeg)<=MAX_BYTES or not jpeg.startswith(b"\xff\xd8") or not jpeg.endswith(b"\xff\xd9")
                or base64.b64encode(jpeg).decode("ascii")!=b):return False
            with Image.open(BytesIO(jpeg)) as img:
                if img.format!="JPEG" or img.size!=tuple(size):return False
                img.verify()
            s=self.seed;o=self._owner();f=self._factory()
            main=f.latest_frame if f is not None else None
            i=s._identity(main) if main is not None else None
            if (type(i) is not FrameIdentity or not self._live() or not s._checked_next(main,i)
                or main.seq!=v["main_seq"] or i.frame_seq!=v["main_seq"] or i.epoch!=p.source.epoch
                or i.mapping!=p.source.mapping or i.captured_ns<p.source.captured_ns
                or f.latest_fresh(s.lease._age)!=i or not retained(o.ring,p.original)
                or not matches_frame(p.original,p.source)):return False
            rr=f.receipt_for(main)
            if rr is None or rr.target_signature!=p.wire["target_signature"] or rr.source_kind!="x11_sync":return False
            x,y,w,h=p.wire["rect"]
            crop=Frame(jpeg=jpeg,width=size[0],height=size[1],t=main.t,
                label=f"native inspect ({x}, {y}, {x+w}, {y+h}) from frame #{i.frame_seq}")
            self.ready=_Detail(main,i,crop)
            return True
        except (AttributeError,KeyError,TypeError,ValueError,OverflowError,OSError):return False
    def _valid(self,d):
        try:
            if not self._live() or d is None:return False
            s=self.seed;f=self._factory();i=s._identity(d.main)
            latest=f.latest_fresh(s.lease._age) if f is not None else None
            return (i==d.identity and latest is not None and s._checked_next(d.main,i)
                and 0<=f.now_ns()-i.captured_ns<=s.lease._age
                and f.exact_target_current(i,latest) is True and self._live())
        except Exception:return False
    def preferred_main(self):
        if self._valid(self.ready):return self.ready.main
        self.ready=None;return None
    def offer(self,main):
        """Only the exact matching already captured and retained main frame."""
        self.offered=None
        d,self.ready=self.ready,None
        if d is not None and main is d.main and self._valid(d):
            self.offered=d;return d.crop
        return None
    def authorize_images(self,images):
        """One actual provider request; retry must not silently reuse ROI."""
        d,self.offered=self.offered,None
        return (d is not None and len(images)==2 and images[0] is d.main and images[1] is d.crop
            and self._valid(d))
def slot_for(seed,create=False):
    slot=getattr(seed,"_kouwen_native_detail_slot",None)
    if slot is None and create:
        slot=seed._kouwen_native_detail_slot=NativeDetailSlot(seed)
        seed.provider._kouwen_detail_images=slot.authorize_images
    return slot
