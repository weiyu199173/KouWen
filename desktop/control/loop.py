"""The model proposes one effect. The host owns freshness, cancellation and outcome."""
from dataclasses import dataclass, field
import json
import re
import time

from .readback import HOST_MONOTONIC, TargetScope, scope_issue, shows_after_dispatch
from .request_wait import WaitDeadline
from .effect_boundary import PendingPreviousInput


@dataclass(frozen=True)
class Frame:
    png: bytes
    width: int
    height: int
    focus: int
    captured: float
    # Local adapters stamp the start of pixel acquisition, never receipt/decoding.
    clock_domain: str = HOST_MONOTONIC
    target_scope: TargetScope | None = field(default=None, repr=False)  # local only

    def matches(self, other):
        return scope_issue(self, other) is None and self.png == other.png


@dataclass(frozen=True)
class ReadbackTarget:
    """Legacy X11 local-only handoff. Never a native target, receipt, or input permit."""
    focus: int
    width: int
    height: int
    captured: float

    target_scope = None

    def matches(self, frame):
        return scope_issue(self, frame) is None


def note_changed_target(previous, current, handoff_target):
    if (handoff_target is not None and previous.target_scope is None and current.target_scope is None
            and current.captured >= previous.captured
            and scope_issue(previous, current) == "readback_focus_changed"):
        handoff_target(ReadbackTarget(current.focus, current.width, current.height, current.captured))


KEYS = ("Tab", "Left", "Right", "Up", "Down", "space", "Escape", "BackSpace")
ACTIONS = ("click", "scroll_up", "scroll_down", "key", "type_text", "wait", "ask", "done")


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate field")
    return obj


def proposal(raw, frame):
    if type(raw) is not str or len(raw) > 4096:
        raise ValueError("invalid decision")
    value = json.loads(raw, object_pairs_hook=unique)
    if type(value) is not dict or value.get("action") not in ACTIONS:
        raise ValueError("unknown action")
    action = value["action"]
    fields = {"action", "evidence", "expected"}
    if action == "type_text":
        fields.add("text")
        literal = value.get("text")
        # Narrow literal, not key notation. Never trim, normalize or transliterate.
        if (type(literal) is not str or not 1 <= len(literal) <= 32
                or re.fullmatch(r"[A-Za-z0-9一-鿿]+(?: [A-Za-z0-9一-鿿]+)*", literal) is None):
            raise ValueError("unsupported single-line text")
    if action == "key":
        fields.add("key")
        if value.get("key") not in KEYS:
            raise ValueError("unsupported key")
    if action in ("click", "scroll_up", "scroll_down"):
        fields.update(("x", "y"))
        for axis, limit in (("x", frame.width), ("y", frame.height)):
            coord = value.get(axis)
            if type(coord) is not int or not 0 <= coord < limit:
                raise ValueError("invalid coordinate")
    if set(value) != fields:
        raise ValueError("unexpected fields")
    for name in ("evidence", "expected"):
        text = value[name]
        if type(text) is not str or not text.strip() or len(text) > 300 or not text.isprintable():
            raise ValueError("invalid explanation")
    return value


class InputOutcomeUnknown(RuntimeError):
    """Input delivery was attempted, but native completion is uncertain."""


def offer_unknown_review(screen, previous, stopped, clock, review_unknown, *, dispatched_by):
    """One local snapshot after an uncertain attempt; never a new model decision."""
    def active():
        return not stopped() and 0 <= clock() - previous.captured < 30

    required = getattr(screen, "requires_target_scope", False) is True
    if (review_unknown is None or not active()
            or scope_issue(previous, previous, required=required) is not None):
        return
    try:
        not_before = clock()
        current = screen.capture_for_review(previous, active)
        if (current is not previous and isinstance(current, Frame) and current.png and active()
                and shows_after_dispatch(current, dispatched_by, clock())
                and previous.captured <= dispatched_by <= not_before <= current.captured
                and scope_issue(previous, current, required=required) is None
                and (not required or screen.review_capture_is_current(current) is True)
                and active()):
            review_unknown(current)
    except Exception:
        # A capture or a local reviewer failure cannot justify a retry or success.
        return


def run(goal, screen, decide, confirm, stopped, *, steps=5, clock=time.monotonic,
        pause=time.sleep, review_unknown=None, handoff_target=None, progress=None, wait_polls=0):
    """A synchronous task. No background retries, speculative input or reused permits."""
    if not goal.strip() or len(goal) > 2000 or type(steps) is not int or not 1 <= steps <= 12:
        raise ValueError("invalid task")

    required = getattr(screen, "requires_target_scope", False) is True

    def retired(frame):
        if stopped():
            return "stopped"
        if (not isinstance(frame, Frame) or not frame.png or frame.clock_domain != HOST_MONOTONIC
                or type(frame.captured) not in (int, float) or not 0 <= clock() - frame.captured < 30):
            return "stale"
        if required or frame.target_scope is not None:
            issue = scope_issue(frame, frame, required=required)
            if issue:
                return issue if pending or history else "stale_review"
        return None

    if type(wait_polls) is not int or not 0 <= wait_polls <= 12:
        raise ValueError("invalid polling budget")
    history = []
    pending = None
    waiting_on = None
    # The final permitted input gets the same local readback, even when the
    # request budget is empty. The last pass must never reach the model.
    for turn in range(steps + 1):
        if stopped():
            return "stopped"
        if pending is None and turn == steps:
            return "limit"
        try:
            # Only a model wait authorizes this bounded local observation.
            # Do not spend another request on an unchanged frame. A different
            # target must reach the scope checks below before any upload.
            for poll in range(wait_polls + 1):
                frame = screen.capture()
                if reason := retired(frame):
                    return "readback_unavailable" if (pending or history) and reason == "stale" else reason
                if (not wait_polls or waiting_on is None or not waiting_on.matches(frame)
                        or frame.captured < waiting_on.captured):
                    break
                if poll == wait_polls:
                    return "unverified" if history else "no_change"
                pause(.4)
                if stopped():
                    return "stopped"
        except Exception:
            if pending is None and not history:
                raise
            return "stopped" if stopped() else "readback_unavailable"
        # A wait consumes a request, not the scope of its observation. In
        # particular, never attach the old history to a newly focused window.
        if waiting_on is not None:
            issue = scope_issue(waiting_on, frame, required=required)
            if frame.captured < waiting_on.captured:
                return "readback_unavailable" if history else "stale"
            if issue:
                if not history:
                    return "stale_review"
                if issue == "readback_focus_changed":
                    note_changed_target(waiting_on, frame, handoff_target)
                return issue
            waiting_on = None
        if pending is not None:
            previous, action, dispatched_by = pending
            if (not shows_after_dispatch(frame, dispatched_by, clock())
                    or dispatched_by < previous.captured):
                return "readback_unavailable"
            if issue := scope_issue(previous, frame, required=required):
                if issue == "readback_focus_changed":
                    note_changed_target(previous, frame, handoff_target)
                return issue
            if turn == steps or previous.png == frame.png:
                return "unverified"
            history.append({"submitted": action, "pixelsChanged": True, "verified": False})
            pending = None
        if progress is not None:
            progress("waiting_after_observation" if history else "waiting_model")
            # Lock contention is non-waiting, but publishing may still incur
            # disk latency. Do not start a request on a retired frame.
            if reason := retired(frame):
                return reason
        try:
            raw = decide(goal, frame, tuple(history))
            if reason := retired(frame):
                return reason  # Never parse an already retired model decision.
            choice = proposal(raw, frame)
        except WaitDeadline:
            raise
        except Exception:
            if reason := retired(frame):
                return reason  # A late failure belongs only to the retired decision.
            raise  # Preserve current provider and decision errors.
        if reason := retired(frame):
            return reason
        kind = choice["action"]
        if kind == "wait":
            waiting_on = frame
            pause(.4)
            continue
        if kind == "type_text":
            # Capability is a veto, not consent. No capability means no review
            # offering input and no fallback to key sequences or a clipboard.
            if type(frame.focus) is not int or frame.focus <= 1:
                return "stale_review"
            capability = getattr(screen, "supports_visible_text", None)
            supported = callable(capability) and capability(frame, choice["text"]) is True
            if reason := retired(frame):
                return reason
            if not supported:
                return "text_input_unavailable"
        if progress is not None:
            progress("reviewing")
            if reason := retired(frame):
                return reason
        # Review displays the original screen. If the user switched away while
        # inference was pending, do not open a dialog containing that image.
        # This is a veto only: it neither grants input nor replaces apply's
        # immediate focus and pixel comparison.
        current_target = screen.review_target_is_current(frame)
        if reason := retired(frame):
            return reason
        if current_target is not True:
            return "stale_review"
        accepted = confirm(dict(choice))
        if reason := retired(frame):
            return reason  # Confirmation does not extend the original frame lifespan.
        if kind == "ask":
            return "needs_user"
        if accepted is not True:
            return "stopped"
        if kind == "done":
            # Completion requires a separate human check and a still-current view.
            started = clock()
            try:
                current = screen.capture()
            except Exception:
                if stopped():
                    return "stopped"
                raise  # Preserve existing adapter errors outside cancellation.
            if reason := retired(frame):
                return reason
            # Matching contents alone cannot make a cached or unordered image
            # the new witness. Capture and admission share the monotonic clock.
            if (not isinstance(current, Frame) or type(current.captured) not in (int, float)
                    or current.clock_domain != HOST_MONOTONIC or not frame.captured < current.captured
                    or not started <= current.captured <= clock()
                    or scope_issue(frame, current, required=required) or frame.png != current.png
                    or (required and screen.review_target_is_current(current) is not True)):
                return "stale"
            # Native target sampling may block. Its answer does not extend
            # either the reviewed frame or the independently sampled witness.
            if stopped():
                return "stopped"
            observed = clock()
            if not (0 <= observed - frame.captured < 30 and 0 <= observed - current.captured < 30):
                return "stale"
            return "user_verified"
        if history:
            prior = history[-1]["submitted"]
            if all(prior.get(k) == choice.get(k) for k in ("action", "x", "y", "key")):
                return "unverified"
        try:
            submitted = screen.apply(frame, choice, stopped)
        except PendingPreviousInput:
            return "pending_previous_input"
        except InputOutcomeUnknown:
            offer_unknown_review(screen, frame, stopped, clock, review_unknown, dispatched_by=clock())
            return "input_outcome_unknown"
        if not submitted:
            return "stopped" if stopped() else "stale"
        # apply() is synchronous. Its return bounds the latest possible posting
        # time, NOT when the application accepted or acted on the input.
        dispatched_by = clock()
        if kind == "type_text":
            # This bounded seam is terminal. Even an unrelated animation must
            # not send the literal or the new frame to a new decision/replay.
            pause(.35)
            offer_unknown_review(screen, frame, stopped, clock, review_unknown, dispatched_by=dispatched_by)
            return "unverified"
        pending = frame, choice, dispatched_by
        if progress is not None:
            progress("reading_back")
        pause(.35)
