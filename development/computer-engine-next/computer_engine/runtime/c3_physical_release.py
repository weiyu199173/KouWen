"""Independent physical recovery for a retired selected C3 replacement.

Use the original native owner's fixed, backend-checked release-all cleanup
only. An acknowledged release is NOT an old action ACK, readback or success.
No model text/coordinates, arbitrary input, frame upload or extra owner.
"""
from __future__ import annotations
import asyncio,time,weakref
from .action_ledger import CMD_ID
from .verified_readback import command_clock,finite_time,native_clock_required
from .native_frame_factory import native_factory
from .c2_quiescence import idle_issue,held_issue
from .active_c_handoff import handoffs
from .chained_trial import is_c3_trial

RELEASE_ACK_SECONDS=2.
RELEASE_OBSERVATION_SECONDS=3.

class PhysicalRelease:
    def __init__(self,slot):
        self.rt=slot.runtime
        self.old=(slot.old_permit,slot.prior,slot.job,slot.seed)
        self.epoch=slot.header["authority_epoch"]
        self.scope_key=self.rt.key(slot.header,slot.header["direct_grant"])
        self.generation=slot.header["direct_grant"].get("c3_voice_generation")
        self.signature=slot.header["direct_grant"]["target_signature"]
        self.worker=None;self.command_id=None;self.source=None
        self.reply_fact=None;self.conflict=False;self.stamp=None;self.confirmed=False
        self.observation=None

    def _owner(self):return self.rt.owner

    def exact_slot(self,slot):
        return (slot.runtime is self.rt and slot.transition=="replace"
                and (slot.old_permit,slot.prior,slot.job,slot.seed)==self.old
                and slot.header["authority_epoch"]==self.epoch
                and self.rt.key(slot.header,slot.header["direct_grant"])==self.scope_key
                and slot.header["direct_grant"].get("c3_voice_generation")==self.generation)

    def idle_current(self,*,own_pending=False):
        try:
            rt=self.rt;o=rt.owner;p,ref,job,s=self.old
            ledger=s.action_ledger;base=s.binding.frame_identity
            if (not is_c3_trial(rt.selection.c_trial) or not rt.live()
                    or rt.scope_epoch!=self.epoch or rt.scope_key!=self.scope_key
                    or self.generation is not None and rt._c3_voice_generation!=self.generation
                    or rt._c2_last_transfer!=self.old or p.phase!="retired"
                    or rt.executing is not None or o.job is not job or not job.done()
                    or not job.cancelled() and job.exception() is not None
                    or getattr(o,"_kouwen_active_c_seed",None) is not None
                    or getattr(o,"_kouwen_active_c_job",None) is not None
                    or p.native_ref!=ref or p.binding is not s.binding
                    or s._owner is not o or not s._cancelled.is_set()
                    or not ref.matches(s.execution,s._native_id)
                    or o._kouwen_c_native.get((ref.profile_ref,ref.task_id))!=ref
                    or s.binding.authority_epoch!=self.epoch or base is None
                    or o.tasks.get(ref.native_task_id) is None
                    or o.tasks.get(ref.native_task_id).status not in ("queued","done")
                    or ledger.incomplete or any(a.conflict or a.source.epoch!=base.epoch
                          or a.source.mapping!=base.mapping for a in ledger.actions if not a.display_only)
                    or not native_clock_required(o) or handoffs(o) or idle_issue(o) is not None
                    or any(type(k) is str and CMD_ID.fullmatch(k)
                        and (not own_pending or k!=self.command_id) for k in o.pending)):
                return False
            return True
        except Exception:return False

    def frame_current(self,frame,identity):
        try:
            o=self._owner();f=native_factory(o);base=self.old[3].binding.frame_identity
            receipt=f.receipt_for(frame) if f is not None else None
            return (identity is not None and receipt is not None and receipt.source_kind=="x11_sync"
                    and receipt.target_signature==self.signature and f.identity_for(frame,o)==identity
                    and identity.epoch==base.epoch and identity.mapping==base.mapping
                    and 0<=f.now_ns()-identity.captured_ns<=3_000_000_000
                    and o.frame_hold(frame) is None)
        except Exception:return False

    def native_ack(self,cmd_id,reply):
        # Registered with the original strict owner result index BEFORE the
        # cleanup command; that path rejects wrong session and duplicate JSON.
        if cmd_id!=self.command_id or self.source is None or type(reply) is not dict:return False
        valid,stamp=command_clock(reply,self.source,required=True)
        obs=reply.get("observed")
        released=obs.get("released") if type(obs) is dict else None
        ok=(reply.get("cmd_id")==cmd_id and reply.get("ok") is True
            and finite_time(reply.get("at")) and valid and stamp is not None
            and type(obs) is dict and set(obs)=={"via","released"} and obs["via"]=="hid-events"
            and type(released) is list and len(released)<=1024
            and all(type(x) is str and 0<len(x)<=512 for x in released))
        # Keep only the verified clock/result shape, never held-key names.
        fact=(ok,stamp,reply.get("at") if finite_time(reply.get("at")) else None)
        if self.reply_fact is not None and fact!=self.reply_fact:self.conflict=True;return False
        self.reply_fact=fact
        if ok and not self.conflict:self.stamp=stamp;return True
        return False

    async def run(self):
        rt=self.rt;o=rt.owner
        def count(name):
            if rt.metrics is not None:rt.metrics.count("native",name)
        try:
            if not self.idle_current():count("c3RecoveryUnavailable");return False
            f=native_factory(o);i=f.latest_fresh(3_000_000_000) if f is not None else None
            frame=f.latest_frame if i is not None else None
            if not self.frame_current(frame,i):count("c3RecoveryFrameMissing");return False
            self.source=i
            # This is the existing native owned-input cleanup path, constant
            # line, same original monotonically allocated command identity.
            # No other physical command may be posted by the retired seed.
            if type(o.serial) is not int or not 0<=o.serial<10**20-1:return False
            o.serial+=1;cid=f"c_{o.serial:012d}"
            if CMD_ID.fullmatch(cid) is None:return False
            index=getattr(o,"_kouwen_action_ack_index",None)
            if index is None:index=o._kouwen_action_ack_index=weakref.WeakValueDictionary()
            if cid in index or cid in o.pending:return False
            self.command_id=cid;index[cid]=self
            if not self.idle_current():count("c3RecoveryUnavailable");return False
            o.cmd_id=cid;o.sent_cmd_id=cid
            count("c3RecoveryReleaseAttempt")
            async with asyncio.timeout(RELEASE_ACK_SECONDS+.25):
                reply=await o.request(cid,"computer.commands",RELEASE_ACK_SECONDS,
                                      cmds=[dict(cmd_id=cid,line="release all",seq=frame.seq,frame_seq=frame.seq,mode="drive")])
            if (reply is None or self.reply_fact is None or not self.native_ack(cid,reply) or self.stamp is None
                    or self.conflict or not self.idle_current()):
                count("c3RecoveryReleaseUnconfirmed");return False
            # The backend itself vetoes sticky release uncertainty. A positive
            # checked receipt still needs a later positive held-empty report
            # and genuine fresh current frame; absence/local clear is not proof.
            count("c3RecoveryReleaseAcknowledged")
            end=time.monotonic_ns()+int(RELEASE_OBSERVATION_SECONDS*1e9)
            while self.idle_current() and not self.conflict and time.monotonic_ns()<end:
                f=native_factory(o);i=f.latest_fresh(3_000_000_000) if f is not None else None
                frame=f.latest_frame if i is not None else None
                if (not o.held and not self.old[3]._brain.gate.held
                        and held_issue(o,after_ns=self.stamp.mono_ns) is None
                        and self.frame_current(frame,i) and i.frame_seq>self.source.frame_seq
                        and i.captured_ns>=self.stamp.mono_ns):
                    self.observation=i;self.confirmed=True;count("c3RecoveryReleaseConfirmed");return True
                await asyncio.sleep(.05)
            count("c3RecoveryObservationUnconfirmed");return False
        except asyncio.CancelledError:raise
        except Exception:count("c3RecoveryReleaseUnconfirmed");return False

    def current(self,slot,frame=None,identity=None):
        try:
            if (not self.exact_slot(slot) or not slot.live() or not self.confirmed or self.conflict
                    or self.stamp is None or self.observation is None or not self.idle_current()
                    or held_issue(self._owner(),after_ns=self.stamp.mono_ns) is not None):return False
            f=native_factory(self._owner())
            if frame is None and identity is None:
                identity=f.latest_fresh(3_000_000_000);frame=f.latest_frame
            return (self.frame_current(frame,identity) and identity.frame_seq>=self.observation.frame_seq
                    and identity.captured_ns>=self.observation.captured_ns
                    and identity.captured_ns>=self.stamp.mono_ns)
        except Exception:return False

async def recover_for(slot):
    """At most one bounded cleanup attempt per explicit replacement.

    A newer exact replacement may await an already running cleanup, but can
    never cancel the shared native release or accept late old input effects.
    An unconfirmed attempt is not reused by a later user request.
    """
    if slot.transition!="replace" or not slot.live():return False
    rt=slot.runtime;old=getattr(rt,"_c3_physical_recovery",None)
    if old is not None and old.worker is not None and not old.worker.done():
        if not old.exact_slot(slot):return False
        p=old
    elif old is not None and old.current(slot):
        p=old
    else:
        p=PhysicalRelease(slot);rt._c3_physical_recovery=p
        p.worker=asyncio.create_task(p.run())
    if await asyncio.shield(p.worker) and p.current(slot):
        slot.physical_release=p
        return True
    return False
