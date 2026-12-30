"""Ephemeral exact original-WireSink C action outcome ledger.

No model, screen capture, risk score, user text, JPEG, command body or retry.
A sent/acknowledged command is NOT an independently verified visual effect.
Only the same authenticated owner may feed native receipts and exact readbacks.
"""
from __future__ import annotations
from .c3_display_mark import MARK_VERBS
from dataclasses import dataclass,field,replace
import hmac,hashlib,re,secrets,time,weakref
from .frame_contract import FrameIdentity
from .verified_readback import (VerifiedReadback,NativeCommandClock,command_clock,native_clock_required,COMMAND_CLOCK_FIELD,
    finite_time,matches_frame,retained,SettledFrameReadback)

CMD_ID=re.compile(r"c_[0-9]{12,20}\Z")
ACTING=frozenset(("click","double","drag","type","press","hold","scroll","open","copy",
                  "el_press","el_type","el_focus","move","release"))

@dataclass(frozen=True,slots=True)
class SentAction:
    cmd_id:str
    verb:str
    line_digest:str
    source:FrameIdentity=field(repr=False)
    cleanup:bool=False
    native_ok:bool|None=None
    native_at:float|None=None
    native_clock:NativeCommandClock|None=None
    cancelled:bool=False
    conflict:bool=False
    effect:FrameIdentity|None=field(default=None,repr=False)
    observed_state:FrameIdentity|None=field(default=None,repr=False)
    pointer_failure:object|None=field(default=None,repr=False) # typed actual false-ACK evidence
    display_only:bool=False
    mark_receipt:object|None=field(default=None,repr=False)
    # Optional owner-local observation marks; never exported, not native ACK
    # timestamps and not used in permission/readback decisions.
    post_intent_ns:int|None=field(default=None,repr=False,compare=False)
    ack_observed_ns:int|None=field(default=None,repr=False,compare=False)

@dataclass(frozen=True,slots=True,repr=False)
class _GoalCheckpointAck:
    """Minimal already verified native ACK tombstone, no content or frame."""
    cmd_id:str
    native_at:float
    native_clock:NativeCommandClock
    outcome:str="verified"
    native_ok:bool=True
    pointer_failure:object|None=field(default=None,repr=False)
    display_only:bool=False
    mark_receipt:object|None=field(default=None,repr=False)

class ActionLedger:
    def __init__(self,seed):
        self.seed=seed
        # A keyed in-memory digest avoids retaining or making short typed
        # values searchable by plain unsalted hash. Never export the key.
        self._key=secrets.token_bytes(32)
        self._entries={}
        self._goal_checkpointed={} # only dormant explicit goal prototype compacts
        self.incomplete=False
        self._observed_input=False;self._last_ack_observation=None
    def _metric(self):
        r=getattr(self._owner(),"_direct_owner_runtime",None)
        p=getattr(r,"executing",None)
        if p is None or getattr(p,"binding",None)!=self.seed.binding:return None,None
        return getattr(r,"metrics",None),getattr(p,"reserve_ns",None)
    def _owner(self):return self.seed._owner
    @property
    def actions(self):return tuple(self._entries.values())
    @property
    def input_count(self):
        return (sum(not a.display_only for a in self._goal_checkpointed.values())
                +sum(not a.cleanup and not a.display_only for a in self._entries.values()))
    @property
    def display_count(self):
        return (sum(a.display_only for a in self._goal_checkpointed.values())
                +sum(a.display_only for a in self._entries.values()))
    @property
    def native_step_count(self):return self.input_count+self.display_count
    @property
    def checkpointed_count(self):return len(self._goal_checkpointed)
    @property
    def verified_effect_count(self):
        return sum(a.outcome=="verified" for a in self._goal_checkpointed.values())+sum(not a.cleanup and a.effect is not None for a in self._entries.values())
    def settled_identity(self,a):
        if a.effect is not None:return a.effect
        goal=getattr(self.seed,"_c3_goal",None)
        if goal is not None and getattr(goal,"selection",None) is not None:return a.observed_state
        return None
    def settled_native_result(self,a):
        # Native success and checked failure remain distinct factual outcomes.
        # Only selected C3 may use a positively known released failure ACK.
        if a.display_only:
            from .c3_display_mark import NativeMappedMark
            return a.native_ok is True and type(a.mark_receipt) is NativeMappedMark and not a.conflict and not a.cancelled
        if a.native_ok is True:return True
        from .c3_pointer_failure import NativeSettledPointerFailure
        goal=getattr(self.seed,"_c3_goal",None)
        return (goal is not None and goal.selection is not None and a.native_ok is False
                and type(a.pointer_failure) is NativeSettledPointerFailure and not a.cleanup
                and a.native_clock is not None and not a.conflict and not a.cancelled)

    def pointer_failure_for(self,cmd_id):
        a=self._entries.get(cmd_id)
        return a.pointer_failure if a is not None and a.native_ok is False and self.settled_native_result(a) else None

    def mark_receipt_for(self,cmd_id):
        a=self._entries.get(cmd_id)
        return a.mark_receipt if a is not None and a.display_only and self.settled_native_result(a) else None

    def checkpoint_goal_prefix(self,goal):
        """Only exact fully verified action facts; retain latest full proof.

        Outstanding, contradictory, cancelled, cleanup or unknown rows
        are never erased. Old ACK ids remain reserved in the original
        owner index and bounded tombstones until this goal truly retires.
        """
        try:
            from .c3_goal_slices import GoalSliceLifecycle
            s=self.seed;rows=self.actions
            if (type(goal) is not GoalSliceLifecycle or goal is not s._c3_goal
                    or goal.seed is not s or not s._task_current() or not self.ready
                    or not rows or self.input_count>goal.max_actions):
                return False
            if (any(a.cleanup or self.settled_identity(a) is None or not self.settled_native_result(a) or a.native_clock is None
                    or a.cancelled or a.conflict or not finite_time(a.native_at) for a in rows)
                    or s._proof is None or rows[-1].cmd_id!=s._proof.command_id
                    or self.settled_identity(rows[-1])!=s._proof.identity):return False
            for a in rows[:-1]:
                self._goal_checkpointed[a.cmd_id]=_GoalCheckpointAck(a.cmd_id,a.native_at,a.native_clock,
                    "verified" if a.effect is not None else "settled_failure" if a.native_ok is False else
                    "display_observed" if a.display_only else "observed_state",
                    a.native_ok,a.pointer_failure,a.display_only,a.mark_receipt)
                self._entries.pop(a.cmd_id)
            return True
        except Exception:
            self.incomplete=True
            return False

    @property
    def unresolved(self):
        return tuple(a for a in self._entries.values() if a.conflict or not a.cancelled and self.settled_identity(a) is None)
    @property
    def ready(self):return not self.incomplete and not self.unresolved
    def record(self,cmd_id,verb,line,identity,*,owner,cleanup=False):
        display_only=verb in MARK_VERBS
        if not display_only and verb not in ACTING:return True
        try:
            if display_only and (cleanup or not self.seed.c3_mark_profile() or not self.seed._c3_goal.permits_mark()):
                return False
            if (owner is not self._owner() or type(cmd_id) is not str or CMD_ID.fullmatch(cmd_id) is None
                    or type(line) is not str or not line or type(identity) is not FrameIdentity
                    or identity.epoch!=self.seed.binding.frame_identity.epoch
                    or cmd_id in self._entries or cmd_id in self._goal_checkpointed):
                return False
            index=getattr(owner,"_kouwen_action_ack_index",None)
            if index is None:index=owner._kouwen_action_ack_index=weakref.WeakValueDictionary()
            if cmd_id in index:return False
            digest=hmac.new(self._key,line.encode("utf-8"),hashlib.sha256).hexdigest()
            m,start=self._metric() if not cleanup else (None,None)
            at=None
            if m is not None:
                at=time.monotonic_ns();m.count("native","displayMarkIntent" if display_only else "inputIntent")
                if not display_only and getattr(self.seed,"_c2",False):
                    label={"click":"c2ClickIntent","scroll":"c2ScrollIntent","type":"c2TypeIntent","press":"c2ReturnIntent"}.get(verb)
                    if verb=="press":
                        from .native_key_nav import KEY_NAV_KEYS
                        if line in {"press "+"+".join(k) for k in KEY_NAV_KEYS}:label="c3KeyNavIntent"
                    if label is not None:m.count("native",label)
                if not display_only:
                    if not self._observed_input and start is not None:m.sample("native","reserveToFirstInputIntent",at-start)
                    if self._last_ack_observation is not None:
                        m.sample("native","ackToNextInputIntent",at-self._last_ack_observation)
                        self._last_ack_observation=None
                    self._observed_input=True
            self._entries[cmd_id]=SentAction(cmd_id,verb,digest,identity,cleanup,display_only=display_only,post_intent_ns=at)
            index[cmd_id]=self
            return True
        except Exception:return False
    def native_ack(self,cmd_id,reply):
        """Original correlated request result or authentic native late result.
        Do not copy observed/error text, which may carry private values.
        """
        from .c3_pointer_failure import parse_failure,C3_POINTER_FAILURE_CAPABILITY
        goal=getattr(self.seed,"_c3_goal",None)
        c3=(goal is not None and goal.selection is not None and
            C3_POINTER_FAILURE_CAPABILITY in self._owner().capabilities)
        failure=parse_failure(reply) if c3 else None
        old=self._goal_checkpointed.get(cmd_id)
        if old is not None:
            # A late duplicate cannot bind to another action; a conflict
            # invalidates the goal ledger rather than evading its old id.
            raw=reply.get(COMMAND_CLOCK_FIELD) if type(reply) is dict else None
            from .c3_display_mark import parse_mark_receipt
            mark=(parse_mark_receipt(reply,old.mark_receipt.frame_seq,old.mark_receipt.kind)
                  if old.display_only and old.mark_receipt is not None and self.seed.c3_mark_profile() else None)
            good=(type(reply) is dict and reply.get("cmd_id")==cmd_id and reply.get("ok") is old.native_ok
                  and failure==old.pointer_failure and mark==old.mark_receipt
                  and finite_time(reply.get("at")) and float(reply["at"])==old.native_at
                  and type(raw) is dict and set(raw)=={"clock_ref","mono_ns"}
                  and raw["clock_ref"]==old.native_clock.clock_ref
                  and type(raw["mono_ns"]) is int and raw["mono_ns"]==old.native_clock.mono_ns)
            if not good:self.incomplete=True
            return good
        a=self._entries.get(cmd_id)
        if (a is None or type(reply) is not dict or reply.get("cmd_id")!=cmd_id
                or type(reply.get("ok")) is not bool or not finite_time(reply.get("at"))):
            return False
        ok=reply["ok"];at=float(reply["at"])
        from .c3_display_mark import parse_mark_receipt
        mark=parse_mark_receipt(reply,a.source.frame_seq,a.verb) if a.display_only and self.seed.c3_mark_profile() else None
        if a.display_only:failure=None
        if failure is not None and a.native_ok is None:
            posted=getattr(self.seed,"_action",None);command=getattr(self.seed,"_c2_action_cmd",None)
            if (a.cleanup or posted is None or posted.cmd_id!=cmd_id or posted.identity!=a.source
                    or posted.verb!=a.verb or not failure.matches(command)):
                failure=None
        valid,stamp=command_clock(reply,a.source,required=native_clock_required(self._owner()) and (ok or failure is not None))
        if not valid:
            self._entries[cmd_id]=replace(a,conflict=True,effect=None,observed_state=None);return False
        if (a.native_ok is not None and (a.native_ok is not ok or a.native_at!=at or a.native_clock!=stamp or a.pointer_failure!=failure or a.mark_receipt!=mark)
                or a.cancelled and ok):
            self._entries[cmd_id]=replace(a,conflict=True,effect=None,observed_state=None);return False
        if a.native_ok is None:
            m,_=self._metric() if a.post_intent_ns is not None else (None,None)
            received=None
            if m is not None:
                received=time.monotonic_ns()
                if a.display_only:m.count("native","displayMarkAckTrue" if ok else "displayMarkAckFalse")
                else:
                    m.count("native","ackTrue" if ok else "ackFalse")
                    m.sample("native","inputIntentToAck",received-a.post_intent_ns)
                    self._last_ack_observation=received
            self._entries[cmd_id]=replace(a,native_ok=ok,native_at=at,native_clock=stamp,ack_observed_ns=received,pointer_failure=failure,mark_receipt=mark)
        return True
    def native_cancelled(self,cmd_ids):
        """Only matched exact checked native release receipt/NACK queue IDs.
        An unacknowledged item absent from the drained queue stays unknown.
        """
        for cmd_id in cmd_ids:
            if cmd_id in self._goal_checkpointed:self.incomplete=True
            a=self._entries.get(cmd_id)
            if a is None:continue
            if a.native_ok is True or a.effect is not None or a.observed_state is not None or a.pointer_failure is not None:
                self._entries[cmd_id]=replace(a,conflict=True,effect=None,observed_state=None)
            else:self._entries[cmd_id]=replace(a,cancelled=True)
    def _matches(self,a,proof,frame=None,identity=None,*,allow_historical=False,observed=False):
        o=self._owner()
        historical=False
        if type(proof) is not (SettledFrameReadback if observed else VerifiedReadback):return False
        if allow_historical and proof.historical_pin is not None and proof.historical_pin is not None:
            from .verified_readback import PinnedActionEvidence
            pin=proof.historical_pin
            historical=(type(pin) is PinnedActionEvidence and pin is getattr(self.seed,"_effect_pin",None)
                         and pin.readback_identity(self.seed,proof.original)==proof.identity)
            if not historical:return False
        elif proof.historical_pin is not None:
            return False # historical evidence cannot reconcile or grant a later action
        return (a is not None
                and (self.settled_native_result(a) and proof.native_ok is a.native_ok
                     and proof.pointer_failure==a.pointer_failure and proof.mark_receipt==a.mark_receipt
                     if observed else a.native_ok is True and not a.display_only)
                and a.native_at is not None and not a.conflict and not a.cancelled
                and proof.binding==self.seed.binding and proof.command_id==a.cmd_id
                and (proof.source_identity or proof.binding.frame_identity)==a.source
                and proof.ring is o.ring and (frame is None or proof.original is frame)
                and (identity is None or proof.identity==identity)
                and matches_frame(proof.original,proof.identity) and (retained(o.ring,proof.original) or historical)
                and proof.identity.epoch==a.source.epoch and proof.identity.frame_seq>a.source.frame_seq
                and proof.identity.captured_ns>=a.source.captured_ns
                and proof.ack_clock==a.native_clock
                and (a.native_clock is not None or not native_clock_required(o))
                and (a.native_clock is None or proof.identity.clock_ref==a.native_clock.clock_ref
                     and proof.identity.captured_ns>=a.native_clock.mono_ns)
                and proof.original.meta["captured"]>=a.native_at)
    def verified(self,proof):
        """First action's already-run original independent verifier, or
        another actual exact VerifiedReadback. No extra model call here.
        """
        try:
            a=self._entries.get(proof.command_id)
            if not self._matches(a,proof,allow_historical=True):return False
            m,_=self._metric() if a.ack_observed_ns is not None and a.effect is None else (None,None)
            if m is not None:
                m.count("native","independentEffect")
                m.sample("native","ackToIndependentEffect",time.monotonic_ns()-a.ack_observed_ns)
            self._entries[a.cmd_id]=replace(a,effect=proof.identity)
            return True
        except Exception:return False
    def observed_settled(self,proof):
        # Mechanical settlement + actual new scene only; no semantic effect.
        try:
            goal=getattr(self.seed,"_c3_goal",None)
            a=self._entries.get(proof.command_id)
            if (goal is None or getattr(goal,"selection",None) is None or a is None or a.cleanup
                    or a.effect is not None or a.observed_state is not None or a.native_clock is None
                    or not self._matches(a,proof,allow_historical=True,observed=True)):
                return False
            self._entries[a.cmd_id]=replace(a,observed_state=proof.identity)
            m,_=self._metric()
            if m is not None:
                m.count("native","c3SettledDisplayMark" if a.display_only else "c3SettledObservation")
                if a.native_ok is False:m.count("native","c3SettledPointerFailure")
            return True
        except Exception:return False

    def reconcile(self,frame,identity,proofs):
        """Only unresolved entries need independently produced readbacks.
        A whole-task probability, successful ACK, screenshot change, naked
        bool or a new model proposal is not a per-action proof.
        """
        try:
            old=self.unresolved
            if self.incomplete:return False
            if not old:return True
            if type(proofs) not in (list,tuple) or len(proofs)!=len(old):return False
            by_id={}
            for p in proofs:
                if type(p) is not VerifiedReadback or p.command_id in by_id:return False
                by_id[p.command_id]=p
            if not all(self._matches(a,by_id.get(a.cmd_id),frame,identity) for a in old):
                return False
            for a in old:self._entries[a.cmd_id]=replace(a,effect=identity)
            return self.ready
        except Exception:return False

def receive_owner_action_results(owner,msg,event):
    """Observe authentic same-owner late ACKs before existing Session.resolve.

    Only record existing tracked command ids. The original Session still
    handles the correlated request. Legacy non-strict ACK compatibility is
    left unchanged; only the verified native capability requires exact
    envelope for tracked actions.
    """
    index=getattr(owner,"_kouwen_action_ack_index",None)
    if not index or owner.owner is not True:return
    try:
        d=event.get("data");rs=d.get("results") if type(d) is dict else None
        if type(rs) is not list:return
        if not any(type(r) is dict and type(r.get("cmd_id")) is str and r["cmd_id"] in index for r in rs):return
        from .native_handoff_wire import native_required,_pairs,exact
        if event.get("session")!=owner.id:
            if native_required(owner) or native_clock_required(owner):raise ValueError("tracked native action receipt wrong owner")
            return
        # Strict duplicate-key rejection only for actual tracked receipt.
        import json
        e=json.loads(msg,object_pairs_hook=_pairs)
        if (not exact(e,("type","id","session","ts","data"))
                or e["type"]!="computer.command.results" or e["session"]!=owner.id
                or type(e["id"]) is not str or not finite_time(e["ts"])
                or not exact(e["data"],("results",)) or type(e["data"]["results"]) is not list):
            raise ValueError("invalid tracked native result")
        for r in e["data"]["results"]:
            if type(r) is not dict or type(r.get("cmd_id")) is not str:continue
            ledger=index.get(r["cmd_id"])
            if ledger is not None and ledger._owner() is owner:
                ledger.native_ack(r["cmd_id"],r)
    except ValueError:raise
    except Exception:raise ValueError("invalid tracked native result")
