"""One original claimed Scope's private, caller-vetoed operation.

No public endpoint, provider, screen factory, consent path, tool registration
or task creation. The independent fixture carrier below uses the already
granted exact original source; no normal text-only pair receives this path.
"""
import time
from desktop.control.effect_boundary import PendingPreviousInput
from desktop.control.loop import Frame, InputOutcomeUnknown, offer_unknown_review, proposal
from desktop.control.readback import HOST_MONOTONIC, scope_issue
from .pet_scope import BoundScreen, Scope, _LinkedSourceLifetime, live


def one_linked_click(lane,h,a,s,screen,frame,decision,*,caller_current,local_readback=None):
    """Use an already captured original Frame and the actual private step review.

    caller_current is a trusted, bounded, in-process extra veto (not a grant).
    This function never opens a source, sends raw media, makes model requests
    or declares an application result verified. The original runner owns
    final checkpoint/cleanup and a later independent verification, if any.
    """
    if (type(s) is not Scope or type(screen) is not BoundScreen
            or not callable(caller_current) or (local_readback is not None and not callable(local_readback))):
        return "stale_review"
    life=s._linked_source
    if type(life) is not _LinkedSourceLifetime:return "stale_review"
    def caller():
        try:return caller_current() is True
        except Exception:return False
    def active():
        return (caller() and live(lane,h,a,s)
                and s.linked_source_view(a.app,a.task,screen=screen) is not None
                and caller())
    def fresh():
        return (active() and type(frame) is Frame and frame is screen.frame
                and frame.png and frame.clock_domain==HOST_MONOTONIC
                and 0<=time.monotonic()-frame.captured<25
                and scope_issue(frame,frame,required=True) is None
                and screen.review_target_is_current(frame) and active())
    if s.mode!="input" or s.used is not True or screen.input_enabled is not True or not fresh():
        return "stale_review"
    # The same original source thread alone owns the one-use handoff. Never
    # create a new linked claim or obtain a step proof on a replacement frame.
    review=life.take_single_step(s,a.app,a.task,screen)
    if not callable(review):return "stale_review"
    try: choice=proposal(decision,frame)
    except (TypeError,ValueError):return "stale_review"
    if choice["action"]!="click":return "stale_review"
    if not review(frame,dict(choice),True,step_current=caller) or not fresh():
        return "stopped" if not active() else "stale_review"
    def stopped():return not active()
    try:
        submitted=screen.apply(frame,choice,stopped)
    except PendingPreviousInput:return "pending_previous_input"
    except InputOutcomeUnknown:
        offer_unknown_review(screen,frame,stopped,time.monotonic,local_readback,dispatched_by=time.monotonic())
        return "input_outcome_unknown"
    if not submitted:return "stopped" if stopped() else "stale_review"
    # Original independent local capture/clock/target witness only. Even
    # changed pixels and a successful driver return do NOT prove goal success.
    offer_unknown_review(screen,frame,stopped,time.monotonic,local_readback,dispatched_by=time.monotonic())
    return "unverified"


def run_pair_step(lane,h,a,s,stop,provide,startup):
    """Explicit paired fixture only: original source / journal, no visual model.

    A result is not a verified task terminal. Its transport is the original
    current authenticated pair; no frame, action proof or owner secret sent.
    """
    from desktop.assistant import delegation,visual_progress
    from . import task_goals
    task_goals(a.task)
    pair=a.pair
    if (not h._dsh_paired_visual_fixture or pair is None or not pair.for_host(h,a.task)
            or pair.scope is not s or not delegation.responsive(a.app,a.task)):
        return "interrupted"
    status="interrupted"
    record=request=None
    readback=False;closed=False
    old_check=stop.revoked
    try:
        with provide() as (screen,_never_model):
            if stop.is_set():return status
            record,withdrawn,screen.effect_gate=visual_progress.begin_linked(a.app,a.task)
            stop.revoked=lambda: (old_check is not None and old_check()) or withdrawn() or not pair.current()
            startup()
            frame=screen.capture()
            if not stop.is_set() and pair.publish_ready(a,s,screen,frame):
                request=pair.wait_request(lambda:not stop.is_set())
                if request is not None:
                    def read(_frame):
                        nonlocal readback
                        readback=True  # only if original fresh-frame gate called us
                    status=one_linked_click(lane,h,a,s,screen,frame,request.decision,
                        caller_current=lambda:pair.request_current(request) and not stop.is_set(),
                        local_readback=read)
            if not record(status):status="interrupted"
            record=None
        view=s.linked_source_view(a.app,a.task)
        closed=view is not None and view.context_closed is True
        return status
    finally:
        stop.set()
        if record is not None:record("interrupted")
        if request is not None:
            pair.finish(request,status,readback,closed)
