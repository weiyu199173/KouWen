"""Owner-side readback continuity proof; no capture, model, input or scheduler.

Only the authenticated Session/WireSink and original visual verifier populate
this evidence. It is not a receipt decoder, permission grant or a success flag
that the model/UI can construct and submit to a live execution API.
"""
from __future__ import annotations
from dataclasses import dataclass, field, replace
from hashlib import sha256
from math import isfinite
import re,time,weakref
from .frame_contract import FrameIdentity
from .unified_route import Binding

def finite_time(value):
    try:
        return type(value) in (int, float) and isfinite(value) and value >= 0
    except OverflowError:
        return False

COMMAND_CLOCK_CAPABILITY="kouwen.command-clock.v1"
COMMAND_CLOCK_FIELD="kouwen_command_clock"
_CLOCK=re.compile(r"linux-monotonic:[0-9a-f]{64}\Z")

@dataclass(frozen=True,slots=True)
class NativeCommandClock:
    clock_ref:str
    mono_ns:int

def native_clock_required(owner):
    return getattr(owner,"owner",False) is True and COMMAND_CLOCK_CAPABILITY in getattr(owner,"capabilities",())

def command_clock(reply,source,*,required=False):
    """Validate the exact native absolute ACK sidecar, never receipt time.

    None with success is accepted only for genuinely legacy (no field and no
    advertised capability). The original authenticated owner can explicitly
    return null for never executed/cancelled/failed clock reads, but cannot
    turn a missing absolute success stamp into a relative-clock success.
    """
    try:
        if type(required) is not bool or type(reply) is not dict or type(source) is not FrameIdentity:return False,None
        if COMMAND_CLOCK_FIELD not in reply:return not required,None
        raw=reply[COMMAND_CLOCK_FIELD]
        if raw is None:return not required and reply.get("ok") is not True,None
        if (type(raw) is not dict or set(raw)!={"clock_ref","mono_ns"}
                or type(raw["clock_ref"]) is not str or _CLOCK.fullmatch(raw["clock_ref"]) is None
                or raw["clock_ref"]!=source.clock_ref or type(raw["mono_ns"]) is not int
                or not 0<raw["mono_ns"]<(1<<63) or raw["mono_ns"]<source.captured_ns
                or raw["mono_ns"]>time.monotonic_ns()):
            return False,None
        return True,NativeCommandClock(raw["clock_ref"],raw["mono_ns"])
    except Exception:return False,None

def readback_after_ack(source,identity,frame,reply,*,required=False):
    """Actual capture *lower* bound versus native command return *upper*
    bound, both in the same identified CLOCK_MONOTONIC when available.
    Legacy relative capture/ACK ordering remains a consistency veto.
    """
    try:
        ok,stamp=command_clock(reply,source,required=required)
        return (ok and type(identity) is FrameIdentity and identity.epoch==source.epoch
                and identity.frame_seq>source.frame_seq and identity.captured_ns>=source.captured_ns
                and finite_time(frame.meta.get("captured")) and finite_time(reply.get("at"))
                and frame.meta["captured"]>=reply["at"]
                and (stamp is None or identity.clock_ref==stamp.clock_ref and identity.captured_ns>=stamp.mono_ns))
    except Exception:return False

def matches_frame(frame, identity):
    """Same exact native frame receipt: dimensions, seq, complete meta, pixels."""
    try:
        return (frame is not None and type(identity) is FrameIdentity
            and frame.seq == identity.frame_seq
            and (frame.width, frame.height) == (identity.mapping.frame_width,
                                                identity.mapping.frame_height)
            and frame.meta.get("meta_received") is True
            and finite_time(frame.meta.get("captured"))
            and type(frame.jpeg) is bytes and bool(frame.jpeg)
            and sha256(frame.jpeg).hexdigest() == identity.content_sha256)
    except (ValueError, TypeError, AttributeError, OverflowError):
        return False

def retained(ring, frame):
    if any(f is frame for f in ring.latest(16)):return True
    # Exact original C3 model-source pin maintained only by the real owner;
    # not a broad historical Ring, fabricated frame, or additional input grant.
    pinned=getattr(ring,"_kouwen_c3_pin_current",None)
    return callable(pinned) and pinned(frame) is True

def same_task(a, b):
    # Source epoch and utterance identity can differ for a new finalized
    # "continue" request. Current trusted Host authority independently binds
    # them. Task revision/permission/owner/project may NOT drift.
    return all(getattr(a,k) == getattr(b,k) for k in (
        "profile_ref", "task_id", "revision", "authority_epoch",
        "owner_generation", "project_ref"))

# One original source and one original post-ACK frame for the active C1/C2
# action adjudication, not another capture ring. The original readback wait (<=2s)
# and independent decider deadline (8s) fit this bounded hold. It is NOT a
# change to the 3s input freshness or any subsequent-input requirement.
_PIN_TOKEN=object()
PIN_LIFETIME_NS=12_000_000_000


def _frame_meta(frame):
    region=frame.meta.get("region")
    return (frame.t,frame.meta.get("captured"),frame.meta.get("client_ts"),
            frame.meta.get("display"),frame.meta.get("scale"),
            tuple(region) if isinstance(region,(list,tuple)) else region,
            frame.meta.get("hold_generation"))


@dataclass(frozen=True,slots=True,repr=False)
class _PinnedFrame:
    frame:object
    identity:FrameIdentity
    jpeg:bytes
    meta:tuple

    @classmethod
    def actual(cls,seed,frame,identity):
        if (not retained(seed._owner.ring,frame) or not matches_frame(frame,identity)
                or seed._identity(frame)!=identity or not 0<len(frame.jpeg)<=3*1024*1024):
            return None
        return cls(frame,identity,frame.jpeg,_frame_meta(frame))

    def intact(self,owner):
        return (self.frame.jpeg is self.jpeg and _frame_meta(self.frame)==self.meta
                and matches_frame(self.frame,self.identity) and owner.frame_hold(self.frame) is None)


@dataclass(frozen=True,slots=True,repr=False)
class PinnedActionEvidence:
    """Ephemeral bounded C1/C2 historical *evidence*, never input permission.

    Only the actual installed native seed can pin its already admitted exact
    action source before post, and its independently captured exact readback
    while still in the authenticated ring. A later rolling eviction does not
    alter those historical immutable observations. Every use still requires
    this exact live seed, same source/mapping/clock/authorization and strict
    ACK/ledger correlation. No pin can mint a replacement frame or next input.
    """
    _token:object
    _seed_ref:object
    _factory:object
    _mailbox:object
    _ring:object
    _signature:str
    _source:_PinnedFrame
    _cmd_id:str
    _created_ns:int
    _readback:_PinnedFrame|None=None
    _ack_clock:NativeCommandClock|None=None
    _ack_at:float|None=None

    @staticmethod
    def _trial(seed):
        from .session_seed import SessionSeed
        from .first_decision import trial_scroll_command
        from .scroll_trial import scroll_trial_source_allowed
        from .chained_trial import is_chain_trial,direct_trial_source_allowed,c2_command_key,C2_MAX_ACTIONS
        o=seed._owner
        trial=getattr(getattr(getattr(o,"_direct_owner_runtime",None),"selection",None),"c_trial",None)
        actual=(type(seed) is SessionSeed and o is not None
                and getattr(o,"_kouwen_active_c_seed",None) is seed
                and getattr(o,"_kouwen_active_c_job",None) is o.job and o.job is not None and not o.job.done()
                and seed._sent and native_clock_required(o) and seed._task_current())
        if not actual:return False
        if is_chain_trial(trial):
            return (direct_trial_source_allowed(trial,seed.binding.source) and seed._c2
                    and (seed._c3_goal.permits_pin() if seed._c3_goal is not None else seed._brain.cfg.max_turns==C2_MAX_ACTIONS) and seed.lease.c2_target_bound
                    and seed._c2_action_key is not None and seed.scoped_action_key(seed._c2_action_cmd)==seed._c2_action_key)
        return (scroll_trial_source_allowed(trial,seed.binding.source)
                and seed._brain.cfg.max_turns==1 and seed.lease.scroll_target_bound
                and trial_scroll_command(seed.command) and seed.lease.scroll_target_matches(seed.frame,seed.command))

    @staticmethod
    def _action(seed):
        from .chained_trial import c2_command_key,C2_MAX_ACTIONS
        a=seed._action;acted=[r for r in seed.action_ledger.actions if not r.cleanup]
        if a is None or seed.action_ledger.incomplete or not acted:return None,None
        if seed._c2:
            cmd=seed._c2_action_cmd
            if (cmd is None or seed.scoped_action_key(cmd)!=seed._c2_action_key or a.verb!=cmd.verb
                    or a.line!=cmd.as_written or a.identity.epoch!=seed.binding.frame_identity.epoch
                    or a.identity.mapping!=seed.binding.frame_identity.mapping
                    or len(acted)>C2_MAX_ACTIONS+(1 if seed._c3_goal is not None else 0)
                    or any(seed.action_ledger.settled_identity(r) is None or not seed.action_ledger.settled_native_result(r) or r.cancelled or r.conflict
                           for r in acted[:-1])):
                return None,None
        elif (a.verb!="scroll" or a.frame is not seed.frame or a.identity!=seed.binding.frame_identity
                or a.line!=seed.command.as_written or len(acted)!=1):
            return None,None
        current=acted[-1]
        if (current.cmd_id!=a.cmd_id or current.source!=a.identity or current.verb!=a.verb
                or current.cancelled or current.conflict):return None,None
        return a,current

    @classmethod
    def capture_source(cls,seed):
        # Called only from the actual final original WireSink gate after the
        # immutable ledger record and _remember_action, never from the model.
        try:
            from .native_frame_factory import native_factory,hex64
            if (not cls._trial(seed) or not (seed._first_active or seed._c2) or seed._ack is not None
                    or getattr(seed,"_effect_pin",None) is not None):return None
            a,record=cls._action(seed)
            if a is None or record.native_ok is not None or record.effect is not None:return None
            f=native_factory(seed._owner)
            r=f.receipt_for(a.frame) if f is not None else None
            if (r is None or r.source_kind!="x11_sync" or r.scope_kind!="screen"
                    or not hex64(r.target_signature) or r.mapping()!=a.identity.mapping
                    or f.mailbox is None or f.identity_for(a.frame)!=a.identity):return None
            source=_PinnedFrame.actual(seed,a.frame,a.identity)
            if source is None:return None
            return cls(_PIN_TOKEN,weakref.ref(seed),f,f.mailbox,seed._owner.ring,r.target_signature,
                       source,a.cmd_id,time.monotonic_ns())
        except Exception:return None

    def _signed(self,frame,identity):
        f=self._factory;r=f.receipt_for(frame)
        return (r is not None and r.source_kind=="x11_sync" and r.scope_kind=="screen"
                and r.target_signature==self._signature and r.epoch(f.generation)==identity.epoch
                and r.mapping()==identity.mapping and f.identity_for(frame)==identity)

    def _ack(self,seed,record):
        try:
            reply=seed._ack
            ok,stamp=command_clock(reply,self._source.identity,required=True)
            if (not ok or stamp is None or reply["cmd_id"]!=self._cmd_id or reply["ok"] is not True
                    or record.native_ok is not True or record.native_clock!=stamp
                    or not finite_time(reply["at"]) or reply["at"]!=record.native_at):return None
            return stamp,reply["at"]
        except Exception:return None

    def current(self,seed):
        try:
            from .native_frame_factory import native_factory
            if (self._token is not _PIN_TOKEN or self._seed_ref() is not seed
                    or getattr(seed,"_effect_pin",None) is not self
                    or not 0<=time.monotonic_ns()-self._created_ns<=PIN_LIFETIME_NS
                    or not self._trial(seed)):return False
            o=seed._owner;f=self._factory;a,record=self._action(seed)
            if (a is None or a.cmd_id!=self._cmd_id or a.frame is not self._source.frame
                    or a.identity!=self._source.identity or o.ring is not self._ring
                    or native_factory(o) is not f or not f.live() or f.mailbox is not self._mailbox
                    or not self._source.intact(o)):return False
            # Revalidate the current actual independently attested stream
            # scope. Half-meta grace is only its existing *scope* check;
            # historical pins cannot serve as its current observation.
            observed=f.scope_observation(seed.lease._age,allow_pending=True)
            if observed is None:return False
            actual,i=observed;source=self._source.identity
            if (i.epoch!=source.epoch or i.mapping!=source.mapping
                    or not self._signed(actual,i) or seed._identity(actual)!=i):return False
            if self._readback is not None:
                if (self._ack(seed,record)!=(self._ack_clock,self._ack_at)
                        or not self._readback.intact(o) or seed._verify_frame is not self._readback.frame
                        or not readback_after_ack(source,self._readback.identity,self._readback.frame,
                                                  seed._ack,required=True)):return False
            return self._trial(seed)
        except Exception:return False

    def source_valid(self,seed,frame,identity):
        return (frame is self._source.frame and identity==self._source.identity and self.current(seed))

    def with_readback(self,seed,frame,identity):
        """One immutable full pin; the after image MUST be retained now."""
        try:
            if (self._readback is not None or seed._verify_frame is not frame
                    or not self.current(seed) or type(identity) is not FrameIdentity
                    or identity.mapping!=self._source.identity.mapping
                    or not 0<=seed.lease._now()-identity.captured_ns<=seed.lease._age
                    or not self._signed(frame,identity)
                    or not readback_after_ack(self._source.identity,identity,frame,seed._ack,required=True)):
                return None
            _,record=self._action(seed)
            ack=self._ack(seed,record)
            if ack is None:return None
            captured=_PinnedFrame.actual(seed,frame,identity)
            if captured is None or not self.current(seed):return None
            return replace(self,_readback=captured,_ack_clock=ack[0],_ack_at=ack[1])
        except Exception:return None

    def with_reobserved_readback(self,seed,frame,identity):
        """One later C2 observation of the SAME action, never a new input pin.

        The owner helper spends the single re-observation budget before
        calling this. Keep original source, creation time, signature, clock
        and ACK; replace only the independently retained newer after-frame.
        """
        try:
            if (not seed._c2 or self._readback is None or not self.current(seed)
                    or type(identity) is not FrameIdentity
                    or identity.mapping!=self._source.identity.mapping
                    or identity.frame_seq<=self._readback.identity.frame_seq
                    or identity.captured_ns<=self._readback.identity.captured_ns
                    or not 0<=seed.lease._now()-identity.captured_ns<=seed.lease._age
                    or not self._signed(frame,identity)
                    or not readback_after_ack(self._source.identity,identity,frame,seed._ack,required=True)):
                return None
            _,record=self._action(seed)
            if record is None or record.effect is not None or self._ack(seed,record)!=(self._ack_clock,self._ack_at):
                return None
            captured=_PinnedFrame.actual(seed,frame,identity)
            if captured is None or not self.current(seed):return None
            return replace(self,_readback=captured)
        except Exception:return None

    def readback_identity(self,seed,frame):
        return (self._readback.identity if self._readback is not None
                and self._readback.frame is frame and self.current(seed) else None)

    def attests(self,binding,ring,command_id,native_reply,source_frame,source_identity,observed_frame,observed_identity):
        try:
            seed=self._seed_ref()
            return (seed is not None and binding is seed.binding and ring is self._ring
                    and command_id==self._cmd_id and native_reply==seed._ack
                    and self.source_valid(seed,source_frame,source_identity)
                    and self.readback_identity(seed,observed_frame)==observed_identity)
        except Exception:return False


@dataclass(frozen=True, slots=True)
class VerifiedReadback:
    binding: Binding = field(repr=False)
    command_id: str
    identity: FrameIdentity = field(repr=False)
    original: object = field(repr=False, compare=False)
    ring: object = field(repr=False, compare=False)
    ack_clock: NativeCommandClock|None = field(default=None,repr=False)
    source_identity: FrameIdentity|None = field(default=None,repr=False)
    historical_pin: PinnedActionEvidence|None = field(default=None,repr=False,compare=False)

    @classmethod
    def attest(cls, binding, *, ring, command_id, native_reply,
               observed_frame, observed_identity, effect_current, authority_current,require_native_clock=False,
               source_identity=None,source_frame=None,historical_pin=None):
        """Actual matching native ACK and independently verified post-input frame.

        effect_current(binding,command_id,frame,identity) must be the *existing*
        owner's attestation of exactly the frame the original verifier read,
        not the model's proposed status or a synthetic success.
        authority_current(binding,frame,identity) attests current task,
        authorized capture scope, native clock mapping and owner generation.
        Both are synchronous on the owner lane and must return exactly True.
        """
        try:
            historical=historical_pin is not None
            def evidence_current():
                if not historical:return retained(ring,observed_frame)
                return (type(historical_pin) is PinnedActionEvidence and require_native_clock is True
                        and historical_pin.attests(binding,ring,command_id,native_reply,source_frame,
                                                   source_identity,observed_frame,observed_identity))
            if (type(binding) is not Binding or binding.frame_identity is None
                    or type(command_id) is not str or not command_id
                    or type(native_reply) is not dict
                    or native_reply.get("cmd_id") != command_id
                    or native_reply.get("ok") is not True
                    or not finite_time(native_reply.get("at"))
                    or not matches_frame(observed_frame, observed_identity)
                    or not evidence_current()):
                return None
            base = binding.frame_identity
            if source_identity is not None or source_frame is not None:
                if (type(source_identity) is not FrameIdentity or source_identity.epoch!=base.epoch
                        or source_identity.frame_seq<base.frame_seq or source_identity.captured_ns<base.captured_ns
                        or not matches_frame(source_frame,source_identity) or not historical and not retained(ring,source_frame)):
                    return None
                base=source_identity
            ok,stamp=command_clock(native_reply,base,required=require_native_clock)
            if (not ok or not readback_after_ack(base,observed_identity,observed_frame,native_reply,required=require_native_clock)
                    or authority_current(binding, observed_frame, observed_identity) is not True
                    or effect_current(binding, command_id, observed_frame, observed_identity) is not True
                    or not matches_frame(observed_frame, observed_identity)
                    or not evidence_current()
                    or authority_current(binding, observed_frame, observed_identity) is not True):
                return None
            return cls(binding, command_id, observed_identity, observed_frame, ring,stamp,base,historical_pin)
        except Exception:
            return None

    def admits_frame(self, binding, frame, ring):
        """Only a frame at least as new as the attested readback may be reused.

        The verifier completion time is intentionally NOT a capture barrier.
        Frame age and target-current checks are the separate FrameLease duty.
        No change to user task relation/revision is inferred from this method.
        """
        if (self.historical_pin is not None or type(binding) is not Binding or binding.frame_identity is None
                or ring is not self.ring or not same_task(binding, self.binding)
                or binding.request_id == self.binding.request_id
                or not matches_frame(frame, binding.frame_identity)
                or not retained(ring, frame)):
            return False
        f, seen = binding.frame_identity, self.identity
        return (f.epoch == seen.epoch and f.frame_seq >= seen.frame_seq
                and f.captured_ns >= seen.captured_ns
                and (f.frame_seq != seen.frame_seq or
                     (f == seen and frame is self.original)))


@dataclass(frozen=True,slots=True)
class SettledFrameReadback(VerifiedReadback):
    """Selected C3 actual returned native input + fresh selected frame.
    No semantic action success assertion. Exact class is distinct from
    VerifiedReadback; never constitutes a whole-goal completion proof.
    """
    native_ok:bool=True
    pointer_failure:object|None=field(default=None,repr=False)
    mark_receipt:object|None=field(default=None,repr=False)

    @classmethod
    def observe(cls,binding,*,ring,command_id,native_reply,source_identity,frame,identity,current,pointer_failure=None,mark_receipt=None):
        # The actual source was validated before post and is retained as an
        # immutable identity in the original action ledger. No two-frame
        # semantic comparison is requested, so old image retention is not a
        # requirement. The NEW frame must always be real, current, retained.
        try:
            if (type(binding) is not Binding or binding.frame_identity is None
                    or type(source_identity) is not FrameIdentity or source_identity.epoch!=binding.frame_identity.epoch
                    or source_identity.mapping!=binding.frame_identity.mapping or source_identity.frame_seq<binding.frame_identity.frame_seq
                    or type(native_reply) is not dict or native_reply.get("cmd_id")!=command_id
                    or type(native_reply.get("ok")) is not bool
                    or not finite_time(native_reply.get("at")) or not retained(ring,frame)
                    or not matches_frame(frame,identity)):return None
            from .c3_pointer_failure import NativeSettledPointerFailure,parse_failure
            native_ok=native_reply["ok"]
            if native_ok:
                if pointer_failure is not None:return None
            elif type(pointer_failure) is not NativeSettledPointerFailure or parse_failure(native_reply)!=pointer_failure:
                return None
            if mark_receipt is not None:
                from .c3_display_mark import NativeMappedMark,parse_mark_receipt
                if not native_ok or type(mark_receipt) is not NativeMappedMark or parse_mark_receipt(native_reply,source_identity.frame_seq,mark_receipt.kind)!=mark_receipt:
                    return None
            ok,stamp=command_clock(native_reply,source_identity,required=True)
            if not ok or stamp is None or not readback_after_ack(source_identity,identity,frame,native_reply,required=True):return None
            if current(binding,command_id,frame,identity) is not True or not retained(ring,frame) or not matches_frame(frame,identity):return None
            return cls(binding,command_id,identity,frame,ring,stamp,source_identity,None,native_ok,pointer_failure,mark_receipt)
        except Exception:return None
