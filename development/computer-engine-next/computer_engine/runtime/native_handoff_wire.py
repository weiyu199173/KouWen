"""Private original ComputerSession<->Linux native handoff control.

Only the already authenticated original Brain/client WebSocket is used.
The checked native release receipt is distinct from provider/effect/target
verification, and resume merely unpauses the original native input lane.
"""
from __future__ import annotations
import asyncio,hashlib,json,re,secrets
from dataclasses import asdict,dataclass,field
from .verified_readback import finite_time,matches_frame,retained

KIND="kouwen.handoff.v1"
MAX_WIRE=65536
TIMEOUT=5
UINT=(1<<63)-1
HEX=re.compile(r"[0-9a-f]{64}\Z")

def exact(d,keys):return type(d) is dict and set(d)==set(keys)
def uint(v,minimum=0,maximum=UINT):return type(v) is int and minimum<=v<=maximum
def hex64(s):return type(s) is str and HEX.fullmatch(s) is not None
def digest(value):return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode("utf-8")).hexdigest()
def request_hash(b):return digest(b.request_id)
def task_hash(b):return digest((b.profile_ref,b.task_id,b.project_ref))
def scope_hash(identity):return digest(asdict(identity.epoch))
def _pairs(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError("duplicate native handoff field")
        d[k]=v
    return d
def _str_list(v):
    return type(v) is list and len(v)<=1024 and all(type(x) is str and 0<len(x)<=512 for x in v)
BINDING_FIELDS=("owner_generation","native_task_id","old_revision","authority_epoch",
                "handoff_seq","handoff_id","task_ref_hash","old_request_hash","scope_hash")
@dataclass(frozen=True,slots=True)
class NativeHandoffBinding:
    owner_generation:int
    native_task_id:int
    old_revision:int
    authority_epoch:int
    handoff_seq:int
    handoff_id:str
    task_ref_hash:str
    old_request_hash:str
    scope_hash:str
    def valid(self):
        return (all(uint(x,1) for x in (self.owner_generation,self.native_task_id,self.old_revision,self.handoff_seq))
                and uint(self.authority_epoch)
                and all(hex64(x) for x in (self.handoff_id,self.task_ref_hash,self.old_request_hash,self.scope_hash)))
    def wire(self):return asdict(self)

@dataclass(frozen=True,slots=True)
class NativeReleaseEvidence:
    binding:NativeHandoffBinding
    session:str
    status:str
    at:float
    frame_floor:int
    cancelled_cmd_ids:tuple[str,...]
    released:tuple[str,...]
    @classmethod
    def parse(cls,ticket,session,reply,nack):
        if not exact(reply,("session","handoff_seq","handoff_id","status","at","frame_floor","cancelled_cmd_ids","released")):
            return None
        if (reply["session"]!=session or type(reply["handoff_seq"]) is not int or reply["handoff_seq"]!=ticket.handoff_seq
                or reply["handoff_id"]!=ticket.handoff_id or reply["status"] not in ("released","unknown","not_required")
                or not finite_time(reply["at"]) or not uint(reply["frame_floor"],0,(1<<32)-1)
                or not _str_list(reply["cancelled_cmd_ids"]) or not _str_list(reply["released"])
                or nack is None or nack!=(tuple(reply["cancelled_cmd_ids"]),tuple(reply["released"]))):
            return None
        return cls(ticket,session,reply["status"],float(reply["at"]),reply["frame_floor"],
                   tuple(reply["cancelled_cmd_ids"]),tuple(reply["released"]))

@dataclass(slots=True)
class Pending:
    stage:str
    ticket:NativeHandoffBinding
    future:asyncio.Future=field(repr=False)
    payload:dict=field(repr=False)
    nack:tuple|None=None

def native_required(owner):
    return KIND in getattr(owner,"capabilities",())

def strict_ticket(value,ticket):
    return (exact(value,BINDING_FIELDS) and type(ticket) is NativeHandoffBinding
            and all(type(value[name]) is type(getattr(ticket,name)) and value[name]==getattr(ticket,name)
                    for name in BINDING_FIELDS))

class NativeHandoffChannel:
    """One private handoff per original owner, not a task scheduler.
    All method callbacks and callers are on the original ComputerSession lane.
    """
    def __init__(self,owner):
        self.owner=owner;self.ws=owner.ws
        self._closed=False;self._seq=0;self._pending=None
        self.handoff=None;self.ticket=None;self.evidence=None
        self._resume_attempted=False;self._resume_proved=False
    def live(self):
        o=self.owner
        return (not self._closed and self.ws is not None and o.ws is self.ws
                and o.owner is True and not o.local and not o.closing and not o.stopping
                and o.platform=="linux" and native_required(o)
                and o.mode=="drive" and o.consent is True and o.capture_mode=="screen" and not o.guard_tripped())
    def close(self):
        # Do not claim release or unlock the native lane on cancellation.
        self._closed=True
        p=self._pending
        if p is not None and not p.future.done():p.future.cancel()
    def nack(self,d):
        """Only a tagged NACK from the exact pending checked release is consumed.
        Never suppress the next untagged real OS/GUI Stop.
        """
        p=self._pending
        if (not self.live() or p is None or p.stage!="release" or p.future.done() or p.nack is not None
                or not exact(d,("scope","cmd_ids","released","kouwen_handoff")) or d["scope"]!="user-input"
                or not strict_ticket(d["kouwen_handoff"],p.ticket)
                or not _str_list(d["cmd_ids"]) or not _str_list(d["released"])):
            return False
        p.nack=(tuple(d["cmd_ids"]),tuple(d["released"]))
        return True
    def receive(self,raw):
        # Raw typed outer envelope, not JSON fields forwarded from renderer/model.
        if type(raw) is not str or len(raw.encode("utf-8"))>MAX_WIRE:raise ValueError("invalid native handoff size")
        m=json.loads(raw,object_pairs_hook=_pairs)
        p=self._pending
        if (not self.live() or not exact(m,("type","id","session","ts","data")) or m["type"]!=KIND
                or m["session"]!=self.owner.id or type(m["id"]) is not str or not (0<len(m["id"])<=128)
                or not finite_time(m["ts"])):
            raise ValueError("native handoff envelope not current")
        if p is None or p.future.done():return False
        d=m["data"]
        if (type(d) is not dict or type(d.get("v")) is not int or d["v"]!=1
                or not strict_ticket(d.get("binding"),p.ticket)):return False
        if d.get("op")=="rejected" and exact(d,("v","op","binding","stage")) and (d["stage"]==p.stage or
                    p.stage in ("resume_new_prepared","resume_new_activated") and d["stage"] in ("resume_new","resume_new_activate")):
            p.future.set_result(None);return True
        if p.stage=="release" and exact(d,("v","op","binding","receipt")) and d["op"]=="release_receipt":
            evidence=NativeReleaseEvidence.parse(p.ticket,self.owner.id,d["receipt"],p.nack)
            if evidence is None:return False
            p.future.set_result(evidence);return True
        if p.stage in ("resume_new_prepared","resume_new_activated") and d.get("op")==p.stage:
            expected={**p.payload,"op":p.stage}
            if exact(d,expected) and all(type(d[x]) is type(expected[x]) and d[x]==expected[x] for x in expected):
                p.future.set_result(True);return True
            return False
        if p.stage=="resume" and d.get("op")=="resume_receipt":
            # Resume acknowledgment repeats *every* exact current proposal
            # binding field (including actual retained frame, not a UI seq).
            expected={**p.payload,"op":"resume_receipt"}
            if exact(d,expected) and all(type(d[x]) is type(expected[x]) and d[x]==expected[x] for x in expected):
                p.future.set_result(True);return True
        return False
    async def _exchange(self,stage,ticket,payload):
        if not self.live() or self._pending is not None:return None
        p=Pending(stage,ticket,asyncio.get_running_loop().create_future(),dict(payload))
        self._pending=p
        try:
            await self.owner.emit(KIND,**payload)
            async with asyncio.timeout(TIMEOUT):
                result=await p.future
            if not self.live():return None
            return result
        except asyncio.CancelledError:
            self.close()
            raise
        except Exception:
            self.close()
            return None
        finally:
            if self._pending is p:self._pending=None
    def _old_frozen(self,h):
        o=self.owner
        from .active_c_handoff import handoffs
        return (self.live() and handoffs(o).get((h.prior.profile_ref,h.prior.task_id)) is h
                and h.seed._owner is o and h.prior.matches(h.seed.execution,h.seed._native_id)
                and h.seed._cancelled.is_set() and h.job.done()
                and o.job is h.job and o.current is None and o.planning is None and not o.turn_busy()
                and o.tasks.get(h.prior.native_task_id) is not None
                and o.tasks.get(h.prior.native_task_id).status=="done")
    async def release(self,h):
        if self.ticket is not None or not self._old_frozen(h):return False
        b=h.seed.binding;x=h.seed.execution;f=b.frame_identity
        if f is None:return False
        self._seq+=1
        ticket=NativeHandoffBinding(b.owner_generation,h.prior.native_task_id,x.revision,b.authority_epoch,
            self._seq,secrets.token_hex(32),task_hash(x),request_hash(b),scope_hash(f))
        if not ticket.valid():return False
        self.ticket=ticket;self.handoff=h
        receipt=await self._exchange("release",ticket,{"v":1,"op":"release","binding":ticket.wire()})
        if (type(receipt) is not NativeReleaseEvidence or not self._old_frozen(h)
                or receipt.frame_floor<f.frame_seq):
            self.close();return False
        self.evidence=receipt
        # Drive's strict native backend must have actually acknowledged release;
        # an AX-only/not-required receipt cannot certify this acting scope.
        if receipt.status!="released":
            self.close();return False
        h.seed.action_ledger.native_cancelled(receipt.cancelled_cmd_ids)
        return True
    def release_current(self,h,frame,identity):
        p=self.evidence;o=self.owner
        return (self.live() and self.handoff is h and p is not None and p.binding is self.ticket
                and p.status=="released" and p.session==o.id
                and matches_frame(frame,identity) and retained(o.ring,frame)
                and identity.owner_generation==p.binding.owner_generation
                and scope_hash(identity)==p.binding.scope_hash
                and identity.frame_seq>p.frame_floor and frame.meta["captured"]>=p.at
                and o.frame_hold(frame) is None)
    async def resume(self,h,result,claim,native_id,current):
        if (self._resume_attempted or self.handoff is not h or not self.live()
                or self.ticket is None or self.evidence is None or h.phase!="ready"
                or not callable(current)):return False
        from .c_execution import exact_c_coordinates
        coords=exact_c_coordinates(result,claim)
        if coords is None:return False
        _,b,x=coords;f=b.frame_identity;p=self.ticket
        frame=result.lease.original_for_owner()
        if (current(frame) is not True or f is None or native_id!=p.native_task_id
                or b.owner_generation!=p.owner_generation or b.authority_epoch!=p.authority_epoch
                or x.revision not in (p.old_revision,p.old_revision+1)
                or task_hash(x)!=p.task_ref_hash or request_hash(b)==p.old_request_hash
                or scope_hash(f)!=p.scope_hash or not self.release_current(h,frame,f)):
            return False
        self._resume_attempted=True
        payload={"v":1,"op":"resume","binding":p.wire(),"next_revision":x.revision,
                 "authority_epoch":b.authority_epoch,"request_hash":request_hash(b),
                 "scope_hash":scope_hash(f),"frame_seq":f.frame_seq,"frame_hash":f.content_sha256}
        try:
            ack=await self._exchange("resume",p,payload)
            self._resume_proved=(ack is True and self.live() and current(frame) is True
                and result.lease.original_for_owner() is frame and self.release_current(h,frame,f))
            if not self._resume_proved:self.close()
            return self._resume_proved
        except asyncio.CancelledError:
            self.close();raise
        except Exception:
            self.close();return False
    async def resume_new(self,h,result,claim,native_id,current):
        """C3 only: prepare distinct new native task, then require actual
        TaskUpdated activation echo BEFORE the original physical plan starts.
        The old task never resumes and old same-task Resume is unchanged.
        """
        from .c3_new_goal import C3_NEW_HANDOFF_CAPABILITY
        from .chained_trial import is_c3_trial
        from .c_execution import exact_c_coordinates
        rt=getattr(self.owner,"_direct_owner_runtime",None)
        slot=getattr(rt,"_c3_new_goal",None)
        try:
            if (self._resume_attempted or self.handoff is not h or not self.live()
                    or h.phase!="ready" or self.ticket is None or self.evidence is None
                    or C3_NEW_HANDOFF_CAPABILITY not in self.owner.capabilities
                    or not is_c3_trial(rt.selection.c_trial) or slot is None or slot.handoff is not h
                    or slot.state!="ready" or not callable(current)):return False
            d,b,x=exact_c_coordinates(result,claim);f=b.frame_identity;p=self.ticket
            frame=result.lease.original_for_owner()
            if (d.relation!="new" or x.revision!=1 or x.native_task_id is not None
                    or not uint(native_id,1) or native_id<=p.native_task_id or current(frame) is not True
                    or b.owner_generation!=p.owner_generation or b.authority_epoch!=p.authority_epoch
                    or task_hash(x)==p.task_ref_hash or request_hash(b)==p.old_request_hash
                    or scope_hash(f)!=p.scope_hash or not self.release_current(h,frame,f)):
                return False
            self._resume_attempted=True
            payload={"v":1,"op":"resume_new","binding":p.wire(),"new_native_task_id":native_id,
                     "new_task_ref_hash":task_hash(x),"new_revision":1,"authority_epoch":b.authority_epoch,
                     "request_hash":request_hash(b),"scope_hash":scope_hash(f),
                     "frame_seq":f.frame_seq,"frame_hash":f.content_sha256}
            prepared=await self._exchange("resume_new_prepared",p,payload)
            if prepared is not True or not self.live() or current(frame) is not True or self._pending is not None:
                self.close();return False
            # The native client keeps its old pause active; register the exact
            # activation waiter BEFORE publishing the actual new original
            # active task row. No plan or input can run in this interval.
            pending=Pending("resume_new_activated",p,asyncio.get_running_loop().create_future(),payload)
            self._pending=pending
            try:
                await self.owner.publish_tasks(native_id)
                async with asyncio.timeout(TIMEOUT):activated=await pending.future
            finally:
                if self._pending is pending:self._pending=None
            self._resume_proved=(activated is True and self.live() and current(frame) is True
                and result.lease.original_for_owner() is frame and self.release_current(h,frame,f))
            if not self._resume_proved:self.close()
            return self._resume_proved
        except asyncio.CancelledError:self.close();raise
        except Exception:self.close();return False

    def consumed(self,h):
        if self.handoff is not h or not self._resume_proved or not self.live():return False
        self.handoff=self.ticket=self.evidence=None
        self._resume_attempted=self._resume_proved=False
        return True

def native_channel(owner,create=False):
    lane=getattr(owner,"_kouwen_native_handoff",None)
    if lane is None and create and native_required(owner):
        lane=owner._kouwen_native_handoff=NativeHandoffChannel(owner)
    return lane

def stop_exact_handoff(owner,h):
    """Retire only this same current retained prior, never another revision."""
    from .active_c_handoff import ActiveCHandoff,handoffs
    if type(h) is not ActiveCHandoff or h.phase=="cancelled":return False
    if handoffs(owner).get((h.prior.profile_ref,h.prior.task_id)) is not h:return False
    h.phase="cancelled";h.seed.cancel()
    worker=h.freeze_worker
    if (h.job.done() and worker is not None and not worker.done()
            and worker is not asyncio.current_task()):worker.cancel()
    lane=native_channel(owner)
    if lane is not None and lane.handoff is h:lane.close()
    return True

def stop_handoffs(owner,tid=None):
    from .active_c_handoff import handoffs
    changed=False
    for h in tuple(handoffs(owner).values()):
        if tid is None or h.prior.native_task_id==tid:
            h.phase="cancelled";h.seed.cancel();changed=True
            worker=getattr(h,"freeze_worker",None)
            # Original old plan must still run its normal cancellation
            # cleanup; only retire the receipt wait, never schedule new C.
            if (h.job.done() and worker is not None and not worker.done()
                    and worker is not asyncio.current_task()):
                worker.cancel()
    lane=native_channel(owner)
    if changed and lane is not None:lane.close()
    return changed
