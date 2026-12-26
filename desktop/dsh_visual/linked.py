"""Bound supervised run. A local start is not a capture, transfer or input grant."""
from desktop.assistant import delegation
from desktop.assistant import visual_progress
from . import task_goals


def run_linked(app, task, stop, provide, *, steps, allow_input=False, startup=None, reviewer=None, private_review=None, on_progress=None):
    """Both entry points use the exact object already approved. Never select latest().
    provide=None is the actual pet policy before phase 2.2: inspect the local
    task and owner, stop at the capability boundary, do not wait for future grants.
    An equipped provider is a process-local context manager factory. It supplies
    a screen and model factory only after preflight, not a replacement runner.
    """
    from .__main__ import cancellable, supervised
    task_goals(task)
    if stop.is_set() or not delegation.responsive(app, task):
        return 'interrupted'
    # The fresh Host challenge may itself have blocked. Do not open the source
    # if this exact run was withdrawn while the challenge was being answered.
    if stop.is_set() or not delegation.current(app,task):
        return 'interrupted'
    if provide is None:
        return 'awaiting_permissions'
    record=None
    model=None
    status='interrupted'
    old_check=stop.revoked
    try:
        with provide() as (screen, make_model):
            if stop.is_set(): return status
            record, withdrawn, screen.effect_gate=visual_progress.begin_linked(app,task)
            stop.revoked=lambda: (old_check is not None and old_check()) or withdrawn()
            if startup: startup()
            if not stop.is_set():
                model=make_model(stop,task,lambda:delegation.responsive(app,task))
                decide=cancellable(model,stop,screen.review_target_is_current)
                def progress(stage):
                    if not record(stage,live=True):stop.set()
                    elif on_progress is not None:
                        if on_progress(stage) is not True:stop.set()
                status=supervised(task.goal,screen,decide,stop.is_set,steps=steps,wait_polls=6,
                    allow_input=allow_input,target='DeepSeek（含 Files）' if reviewer is None else '隔离本机替身',
                    fixed_goal=True,progress=progress,**({'local_review':private_review} if private_review else {}),**({'preview_review':reviewer} if reviewer else {}))
            if not record(status):status='interrupted'
            record=None
            return status
    finally:
        stop.set()
        if model is not None:model.reset()
        if record is not None:record('interrupted')
