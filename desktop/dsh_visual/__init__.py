"""DSH supervised vision. No application tools, UI trees or text-session history."""
import base64
from dataclasses import replace
import io
import json
import os
import secrets
import time

from PIL import Image

from desktop.assistant.dsh import DshGateway
from desktop.control.loop import Frame, proposal
from desktop.control.readback import HOST_MONOTONIC, scope_issue
from desktop.control.model import PROMPT


def preview(frame):
    if scope_issue(frame, frame) is not None:
        raise ValueError("No bound target for preview")
    with Image.open(io.BytesIO(frame.png), formats=("PNG",)) as image:
        if image.size != (frame.width, frame.height) or frame.width * frame.height > 16_000_000:
            raise ValueError("Invalid frame geometry")
        image.thumbnail((1280, 960), Image.Resampling.LANCZOS)
        out = io.BytesIO()
        image.convert("RGB").save(out, format="PNG")
        # Resize only the pixel plane; the local target and its logical size are unchanged.
        return replace(frame, png=out.getvalue(), width=image.width, height=image.height)


def scale(pixel, source, target):
    if not 0 <= pixel < source or target <= 0:
        raise ValueError("Outside capture")
    return ((2 * pixel + 1) * target) // (2 * source)


def task_goals(task):
    if task.original_goal == task.goal:
        return {"goal": task.goal}
    if len(task.original_goal) + len(task.goal) > 2000:
        raise ValueError("Original and current visual goal exceed the existing goal budget")
    return {"originalGoal": task.original_goal, "currentRevisionGoal": task.goal}


class VisualModel(DshGateway):
    """Reuse the runtime, never the previous image-bearing SDK session."""

    def __init__(self, key, stopped, *, fixture_port=None, task=None, owner_check=None):
        super().__init__(key, fixture_port=fixture_port, runtime_root=os.getenv("XUKONG_DSH_NODE_ROOT"))
        self._env["XK_DSH_SURFACE"] = "visual"
        self._stopped = stopped
        self._task = task
        self._owner_check = owner_check

    def __call__(self, goal, frame, history):
        # Direct, unlinked synthetic/diagnostic images have no screen owner.
        return self.decide_observed(goal, frame, history, None)

    def decide_observed(self, goal, frame, history, target):
        def current():
            return (not self._stopped() and (self._task is None or goal == self._task.goal)
                    and isinstance(frame, Frame) and frame.clock_domain == HOST_MONOTONIC
                    and type(frame.captured) in (int, float) and 0 <= time.monotonic() - frame.captured < 30)

        if not current():
            raise ValueError("No current target")
        small = preview(frame)
        context = dict(goal=goal, width=small.width, height=small.height,
                       monotonicSeconds=frame.captured, history=history,
                       historyPixelSize=[frame.width, frame.height])
        instructions = PROMPT
        if self._task is not None and self._task.original_goal != goal:
            del context["goal"]
            context.update(task_goals(self._task))
            instructions += ("\nOnly currentRevisionGoal is active. originalGoal is earlier context, not a command"
                             " or authorization. If the current correction is incomplete or ambiguous, use ask.")
        prompt = instructions + "\n" + json.dumps(context, ensure_ascii=False)
        metadata = {} if self._task is None else dict(task_id=self._task.task_id, revision=self._task.revision)
        owner_until = None
        def before_write():
            return (current() and (target is None or target.current() is True)
                    and (self._task is None or owner_until is not None and time.monotonic() < owner_until))
        def admit():
            nonlocal owner_until
            if not current():
                return False
            if self._task is not None:
                if target is None or self._owner_check is None or self._owner_check() is not True:
                    return False
                # Do not stretch a host acknowledgement over an arbitrarily
                # slow native readiness sample; no automatic re-confirmation.
                owner_until = time.monotonic() + .05
            return (target is None or target.ask() is True) and before_write()
        exchange=self._exchange
        if getattr(self,'_bounded_exchange',None) is not None:
            # A scoped adapter sees only this approved prompt/preview. A new
            # native-thread witness is required for every actual HTTP write.
            def permit_http():
                if not current() or self._owner_check is None or self._owner_check() is not True:
                    return False
                fresh_until=time.monotonic()+.05
                return (target is not None and target.ask_again() is True and current()
                        and target.current() is True and time.monotonic()<fresh_until)
            exchange=lambda *args,**kw:self._bounded_exchange(small,prompt,permit_http,*args,**kw)
        raw = exchange(self, secrets.token_hex(12), {
            "goal": prompt, "png": base64.b64encode(small.png).decode("ascii")
        }, admit, timeout=24, current=current, before_write=before_write, **metadata)
        if not current():
            raise ValueError("Expired frame")
        decision = proposal(raw, small)
        if "x" in decision:
            decision["x"] = scale(decision["x"], small.width, frame.width)
            decision["y"] = scale(decision["y"], small.height, frame.height)
        return json.dumps(decision, ensure_ascii=False)
