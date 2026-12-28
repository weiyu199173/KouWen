"""Owner-side readback continuity proof; no capture, model, input or scheduler.

Only the authenticated Session/WireSink and original visual verifier populate
this evidence. It is not a receipt decoder, permission grant or a success flag
that the model/UI can construct and submit to a live execution API.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from hashlib import sha256
from math import isfinite
import re,time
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
    return any(f is frame for f in ring.latest(16))

def same_task(a, b):
    # Source epoch and utterance identity can differ for a new finalized
    # "continue" request. Current trusted Host authority independently binds
    # them. Task revision/permission/owner/project may NOT drift.
    return all(getattr(a,k) == getattr(b,k) for k in (
        "profile_ref", "task_id", "revision", "authority_epoch",
        "owner_generation", "project_ref"))

@dataclass(frozen=True, slots=True)
class VerifiedReadback:
    binding: Binding = field(repr=False)
    command_id: str
    identity: FrameIdentity = field(repr=False)
    original: object = field(repr=False, compare=False)
    ring: object = field(repr=False, compare=False)
    ack_clock: NativeCommandClock|None = field(default=None,repr=False)
    source_identity: FrameIdentity|None = field(default=None,repr=False)

    @classmethod
    def attest(cls, binding, *, ring, command_id, native_reply,
               observed_frame, observed_identity, effect_current, authority_current,require_native_clock=False,
               source_identity=None,source_frame=None):
        """Actual matching native ACK and independently verified post-input frame.

        effect_current(binding,command_id,frame,identity) must be the *existing*
        owner's attestation of exactly the frame the original verifier read,
        not the model's proposed status or a synthetic success.
        authority_current(binding,frame,identity) attests current task,
        authorized capture scope, native clock mapping and owner generation.
        Both are synchronous on the owner lane and must return exactly True.
        """
        try:
            if (type(binding) is not Binding or binding.frame_identity is None
                    or type(command_id) is not str or not command_id
                    or type(native_reply) is not dict
                    or native_reply.get("cmd_id") != command_id
                    or native_reply.get("ok") is not True
                    or not finite_time(native_reply.get("at"))
                    or not matches_frame(observed_frame, observed_identity)
                    or not retained(ring, observed_frame)):
                return None
            base = binding.frame_identity
            if source_identity is not None or source_frame is not None:
                if (type(source_identity) is not FrameIdentity or source_identity.epoch!=base.epoch
                        or source_identity.frame_seq<base.frame_seq or source_identity.captured_ns<base.captured_ns
                        or not matches_frame(source_frame,source_identity) or not retained(ring,source_frame)):
                    return None
                base=source_identity
            ok,stamp=command_clock(native_reply,base,required=require_native_clock)
            if (not ok or not readback_after_ack(base,observed_identity,observed_frame,native_reply,required=require_native_clock)
                    or authority_current(binding, observed_frame, observed_identity) is not True
                    or effect_current(binding, command_id, observed_frame, observed_identity) is not True
                    or not matches_frame(observed_frame, observed_identity)
                    or not retained(ring, observed_frame)
                    or authority_current(binding, observed_frame, observed_identity) is not True):
                return None
            return cls(binding, command_id, observed_identity, observed_frame, ring,stamp,base)
        except Exception:
            return None

    def admits_frame(self, binding, frame, ring):
        """Only a frame at least as new as the attested readback may be reused.

        The verifier completion time is intentionally NOT a capture barrier.
        Frame age and target-current checks are the separate FrameLease duty.
        No change to user task relation/revision is inferred from this method.
        """
        if (type(binding) is not Binding or binding.frame_identity is None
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
