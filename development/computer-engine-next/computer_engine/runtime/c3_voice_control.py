"""Private C3 exact user voice control and original job parking.

A short full finalized utterance is recognized by the trusted Host only.
No model, screen text, partial ASR, renderer or task title can invoke this.
"""
from dataclasses import asdict,dataclass,field
import asyncio,json,time

C3_PAUSE_CAPABILITY="kouwen.c3.pause.v2"

def voice_control_phrase(text):
    if type(text) is not str:return None
    line=text.strip().rstrip("。？！?!，,").strip()
    if line in ("停","停止","等一下","暂停","先停一下","停一下","先等一下","先暂停","暂停一下","稍等一下",
                "让它先停一下","请先停一下","停下","停下吧","先停","暂停吧","马上停","马上停下","立即停",
                "立即停止","先别动","别动","等等","等一等","等会","等会儿","你先停一下","帮我停一下",
                "停吧","先停吧","停止操作","停止任务","停一下吧","稍等","等一下吧"):return "pause"
    # Repeated standalone interjections in one final still mean pause.
    # Never match a substring inside a compound task.
    import re
    if re.fullmatch(r"(?:停[，,、。！!\s]*){2,6}",line):return "pause"
    if line in ("继续","继续任务","继续当前任务","继续吧","接着做"):return "continue"
    if line in ("结束任务","结束当前任务"):return "end"
    return None

@dataclass(slots=True,repr=False)
class UserGoalPause:
    runtime:object=field(repr=False)
    permit:object=field(repr=False)
    ref:object=field(repr=False)
    job:object=field(repr=False)
    seed:object=field(repr=False)
    requested_ns:int
    progress:str=field(default="",repr=False)
    state:str="pending"
    terminal:object=field(default=None,repr=False)
    release_identity:object=field(default=None,repr=False)
    cooperative:bool=False
    worker:object=field(default=None,repr=False)
    def current(self):
        o=self.runtime.owner;s=self.seed
        return (self.runtime.live() and self.runtime._c2_last_transfer==(self.permit,self.ref,self.job,s)
                and o.ws is self.runtime.ws and o._kouwen_c_native.get((self.ref.profile_ref,self.ref.task_id))==self.ref
                and s._c3_goal.selection is self.runtime.selection and s._c3_user_pause is self
                and s.binding.authority_epoch==self.runtime.scope_epoch and
                self.runtime.scope_key==self.runtime.key(self.permit.header,self.permit.grant)
                and o.mode=="drive" and o.consent is True and o.frames_held is None)
    def matches(self,owner,task):
        return (self.runtime.owner is owner and self.seed._owner is owner
                and owner.job is self.job and task.id==self.ref.native_task_id
                and self.seed._c3_user_pause is self and self.state in ("pending","ending"))
    def end(self):
        if self.state not in ("pending","paused","unknown","ending") or not self.current():return None
        self.state="ending";self.progress=""
        async def close():
            o=self.runtime.owner
            await asyncio.gather(self.job,return_exceptions=True)
            if not self.current():return
            t=o.tasks.get(self.ref.native_task_id)
            if o.current is not None or o.planning is not None or t is None:return
            closed=o.tasks.done(t.id,reason="user ended parked goal")
            if closed is None or closed.status!="done":return
            self.state="ended";self.seed._c3_goal.state="stopped"
            self.seed._c3_goal.reason="user_ended_goal"
            self.seed._c3_paused_stop=None;o.stopped.add(t.id)
            if callable(self.terminal):self.terminal("stopped")
            await o.publish_tasks(t.id)
        return close()
    def finish(self,status):
        if callable(self.terminal):self.terminal(status)

async def park_task(owner,task,pause):
    # Only original exact cancelled job, or cancellation before it entered.
    if not pause.matches(owner,task) or owner.current!=task.id:return False
    if not owner.tasks.pause_goal(task.id):return False
    owner.current=None;owner.stopped.discard(task.id);owner.asked.discard(task.id)
    try:await owner.publish_tasks()
    except Exception:pass
    return True

def begin_pause(runtime,value,*,suspending=None,revision_handoff=None):
    from .chained_trial import is_c3_trial
    o=runtime.owner;p=runtime.executing;old=runtime._c2_last_transfer
    try:
        if (not is_c3_trial(runtime.selection.c_trial) or C3_PAUSE_CAPABILITY not in o.capabilities
                or p is None or old is None or old[0] is not p or p.phase!="transferred"
                or (p.binding.source!="voice" and suspending is None and revision_handoff is None)
                or p._transfer_stop is None or not runtime.live()):return None
        expected,ref,job,s=p._transfer_stop
        if (dict(value,op="cancel")!=expected or value.get("v")!=2 or
                p.native_ref!=ref or old!=(p,ref,job,s) or s.binding is not p.binding
                or not ref.matches(s.execution,s._native_id) or o.current!=ref.native_task_id
                or o.job is not job or job.done() or getattr(o,"_kouwen_active_c_seed",None) is not s
                or s._c3_goal is None or s._c3_goal.state!="running"
                or getattr(s,"_c3_user_pause",None) is not None
                or (runtime._c3_new_goal is not None if suspending is None else
                    (runtime._c3_new_goal is not suspending or suspending.transition not in ("suspend","replace")
                     or not suspending.live() or (suspending.old_permit,suspending.prior,suspending.job,suspending.seed)!=old))
                or (bool(getattr(o,"_kouwen_c_handoffs",{})) if revision_handoff is None else
                    (not revision_handoff.cooperative or revision_handoff.seed is not s or revision_handoff.prior!=ref
                     or revision_handoff.job is not job or getattr(o,"_kouwen_c_handoffs",{}).get((ref.profile_ref,ref.task_id)) is not revision_handoff))):return None
        text=""
        memory=s._c3_progress_memory
        checkpoint=getattr(memory,"_checkpoint",None)
        if checkpoint is not None:
            # Store only the existing bounded model-authored cursor context,
            # never raw frames/actions or additional protected contents.
            text=json.dumps(asdict(checkpoint.progress),ensure_ascii=False,separators=(",",":"))
        pause=UserGoalPause(runtime,p,ref,job,s,time.monotonic_ns(),text,terminal=getattr(s,"_kouwen_c_state_emit",None),
                            cooperative=suspending is not None or revision_handoff is not None)
        if not callable(pause.terminal):return None
        s._c3_user_pause=pause;s._c3_paused_stop=pause.end;s._c3_goal.state="pause_pending";s._c3_goal.reason="explicit_user_pause"
        if runtime.metrics is not None:runtime.metrics.count("native","c3CooperativeParkAccepted" if pause.cooperative else "c3UserPauseAccepted")
        s.cancel();p.retire("exact user voice pause")
        job.cancel()
        # The one release worker belongs to the old exact job, not to a
        # particular request that awaited it. A later cloud replacement can
        # join this worker even if the explicit semantic pause is settling.
        pause.worker=asyncio.create_task(finish_pause(pause))
        async def await_original_park():
            await asyncio.shield(pause.worker)
        return await_original_park()
    except Exception:return None

def begin_suspend(runtime,slot):
    """Existing original pause machinery authorized only by retained exact
    independent suspend claim; never a raw model command."""
    try:
        if runtime._c3_new_goal is not slot or slot.transition not in ("suspend","replace") or not slot.live():return None
        original=slot.old_permit._transfer_stop
        if original is None:return None
        return begin_pause(runtime,dict(original[0],op="pause"),suspending=slot)
    except Exception:return None

def begin_revision_park(runtime,h):
    """A Host-retained exact correction, with the original parked-job
    mechanism. No native input lane is frozen, and no input is injected."""
    try:
        old=runtime._c2_last_transfer
        if old is None or not h.cooperative or old[1:]!=(h.prior,h.job,h.seed):return None
        original=old[0]._transfer_stop
        if original is None:return None
        return begin_pause(runtime,dict(original[0],op="pause"),revision_handoff=h)
    except Exception:return None

async def finish_pause(p):
    from .native_frame_factory import native_factory
    from .c2_quiescence import held_issue,idle_issue,ledger_issue
    from .verified_readback import SettledFrameReadback,COMMAND_CLOCK_FIELD
    o=p.runtime.owner;s=p.seed;l=s.action_ledger
    try:
        await asyncio.gather(p.job,return_exceptions=True)
        if not p.current() or p.state!="pending":return
        task=o.tasks.get(p.ref.native_task_id)
        if task is not None and task.status=="active" and o.current==task.id:
            await park_task(o,task,p) # original job cancelled before plan entered
        if not p.current() or p.state!="pending":return
        settled_after=time.monotonic_ns()
        deadline=settled_after+4_000_000_000
        while p.current() and p.state=="pending" and time.monotonic_ns()<deadline:
            f=native_factory(o);i=f.latest_fresh(3_000_000_000) if f is not None else None
            frame=f.latest_frame if i is not None else None
            base=s.binding.frame_identity;task=o.tasks.get(p.ref.native_task_id)
            if (task is not None and task.status=="queued" and idle_issue(o) is None
                    and held_issue(o,after_ns=settled_after) is None and not s._brain.gate.held
                    and not l.incomplete and i is not None and frame is not None
                    and f.identity_for(frame,o)==i and i.epoch==base.epoch and i.mapping==base.mapping
                    and i.frame_seq>base.frame_seq and i.captured_ns>=settled_after):
                # A physically posted command may have received its exact ACK
                # while cancellation retired its previous readback coroutine.
                # Reconcile only actual checked mechanical ACKs on the real
                # post-cleanup scene, never semantic action/goal success.
                for a in l.unresolved:
                    if a.cleanup or not l.settled_native_result(a) or a.native_clock is None:break
                    c=a.native_clock
                    reply=dict(cmd_id=a.cmd_id,ok=a.native_ok,at=a.native_at)
                    reply[COMMAND_CLOCK_FIELD]=dict(clock_ref=c.clock_ref,mono_ns=c.mono_ns)
                    if a.pointer_failure is not None:reply["observed"]={"kouwen_c3_pointer_failure":a.pointer_failure.wire()}
                    if a.mark_receipt is not None:reply["observed"]={"kouwen_c3_mark":a.mark_receipt.wire()}
                    proof=SettledFrameReadback.observe(s.binding,ring=o.ring,command_id=a.cmd_id,
                        native_reply=reply,source_identity=a.source,frame=frame,identity=i,
                        current=lambda b,cmd,f0,i0: b is s.binding and cmd==a.cmd_id and f0 is frame and i0==i and p.current() and p.state=="pending" and held_issue(o,after_ns=settled_after) is None,
                        pointer_failure=a.pointer_failure,mark_receipt=a.mark_receipt)
                    if proof is None or not l.observed_settled(proof):break
                    s._proof=proof
                if l.ready and ledger_issue(s) is None:
                    p.release_identity=i
                    p.state="paused";s._c3_goal.state="paused";s._c3_goal.reason="user_pause_released"
                    s._c3_paused_stop=p.end
                    if p.runtime.metrics is not None:p.runtime.metrics.count("native","c3CooperativeParkConfirmed" if p.cooperative else "c3UserPauseConfirmed")
                    p.finish("goal_paused");return
            # Actual captured frame or positive native idle report, no busy loop.
            await asyncio.sleep(.05)
    except asyncio.CancelledError:raise
    except Exception:pass
    if p.current() and p.state=="pending":
        if p.runtime.metrics is not None:
            p.runtime.metrics.count("native","c3CooperativeParkUnknown" if p.cooperative else "c3UserPauseUnknown")
            issue=idle_issue(o) or ledger_issue(s)
            p.runtime.metrics.count("native",issue or "c3UserPauseObservationMissing")
        p.state="unknown";s._c3_goal.state="pause_unknown";s._c3_goal.reason="pause_release_unconfirmed"
        s._c3_paused_stop=p.end
        p.finish("unknown")
