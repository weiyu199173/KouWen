"""One original claimed Scope's private, caller-vetoed operation.

No public endpoint, provider, screen factory, consent path, tool registration
or task creation. Current official pairing still needs its own same-task
grant carrier; this internal seam does not admit a running text-only pair.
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
