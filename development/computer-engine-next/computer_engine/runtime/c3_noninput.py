"""One strict C3 read-only continuation of the original owner event lane.

No model-generated wait/action line is sent to the native dispatcher.
An observation consumes a separately bounded logical planning turn, not a
physical action credit; Stop and exact scope still fence every await.
"""
from dataclasses import dataclass,field
import asyncio,time
from .c3_goal_progress import C3Continuation
from .frame_contract import FrameIdentity

MAX_NONINPUT_STREAK=8

@dataclass(frozen=True,slots=True,repr=False)
class NonInputProposal:
    seed:object=field(repr=False)
    source:object=field(repr=False)
    identity:FrameIdentity=field(repr=False)
    proof:object=field(repr=False)
    input_count:int
    kind:str
    wait_ms:int|None
    result_text:str|None

    @classmethod
    def capture(cls,seed,frame,identity,proposal):
        try:
            if (type(proposal) is not C3Continuation or proposal.kind not in ("observe","wait","goal_check")
                    or not seed.c3_pointer_profile() or seed._c3_noninput is not None
                                        or seed._c3_noninput_turn_count-seed.action_ledger.display_count>=2*seed._c3_goal.max_actions+8
                    or not (seed.scoped_action_credit() or seed._c3_goal.permits_final_read())
                    or not seed.action_ledger.ready
                    or seed._identity(frame)!=identity or not seed._checked_next(frame,identity)):
                return None
            return cls(seed,frame,identity,seed._proof,seed.action_ledger.input_count,proposal.kind,proposal.wait_ms,proposal.result_text)
        except Exception:return None

    def current(self,seed,*,original=False):
        try:
            return (self.seed is seed and seed.c3_pointer_profile()
                    and seed._c3_goal.state=="running" and time.monotonic_ns()<seed._c3_goal.deadline_ns
                    and seed._c2_plan is None and seed._effect_pin is None
                    and seed._task_current() and seed._proof is self.proof
                    and seed.action_ledger.ready and seed.action_ledger.input_count==self.input_count
                    and (not original or seed._identity(self.source)==self.identity))
        except Exception:return False

async def consume_noninput(seed,brain,turn,n,stopped):
    """True = exact independent goal complete; False = observe/plan again;
    None = pause. Only caller in original Brain.run after strict _turn.
    """
    p=seed._c3_noninput;seed._c3_noninput=None
    try:
        if (type(p) is not NonInputProposal or n!=0 or stopped or brain is not seed._brain
                or not p.current(seed,original=True) or type(turn) is not int
                or turn!=p.input_count+seed._c3_noninput_turn_count+1):
            return None
        goal=seed._c3_goal
        if goal.final_read_only and (not goal.permits_final_read() or not goal.note_final_read_turn()):
            goal.pause("resource_action_budget");return None
        seed._c3_noninput_turn_count+=1;seed._c3_noninput_streak+=1
        brain.cfg.max_turns=goal.authorized_actions+seed._c3_noninput_turn_count+(
            1 if goal.final_read_only and goal.final_reads<3 else 0)
        # Wait uses monotonic time and actual incoming frames, never an
        # unrelated synthetic capture. For observe/goal_check require a
        # strictly newer native observation as well.
        start=time.monotonic_ns()
        earliest=start+(p.wait_ms or 0)*1_000_000
        deadline=goal.deadline_ns # keep observing within reviewed resource scope; not a 2s goal timeout
        event=seed._owner._frame_meta_changed
        selected=None
        while p.current(seed):
            now=time.monotonic_ns()
            if now>=deadline:return None
            event.clear()
            f=seed.continuation_frame(brain)
            i=seed._identity(f) if f is not None else None
            if (i is not None and i.epoch==p.identity.epoch and i.mapping==p.identity.mapping
                    and i.frame_seq>p.identity.frame_seq and i.captured_ns>p.identity.captured_ns
                    and i.captured_ns>=earliest and now>=earliest):
                selected=f;break
            # Wake for original captured-frame metadata or a short stop-aware
            # timer; no busy loop and no user input, no second screen stream.
            try:await asyncio.wait_for(event.wait(),min(.12,max(.001,(deadline-now)/1e9)))
            except TimeoutError:pass
        if selected is None or not p.current(seed):return None
        if p.kind=="goal_check":
            from .c3_goal_completion import check_observed_goal
            verdict=await check_observed_goal(seed,brain,selected,p.result_text)
            if not p.current(seed):return None
            if verdict is True:return True
        if goal.final_read_only and goal.final_reads>=3:
            goal.pause("resource_action_budget");return None
        return False # uncertain goal remains a current observation, not completion
    except asyncio.CancelledError:raise
    except Exception:return None
