"""Shared policy for a single, visible primary screen. Drivers supply pixels, not controls."""
from contextlib import nullcontext
from dataclasses import dataclass
import io
import time

from desktop.control.loop import Frame, InputOutcomeUnknown, KEYS


@dataclass(frozen=True)
class Surface:
    focus: int
    width: int
    height: int
    display: int
    owner: int


class ForegroundScreen:
    def __init__(self, backend):
        self.backend = backend
        self.frame = self.surface = None

    def capture(self):
        self.frame = self.surface = None
        stamp = time.monotonic()
        target = self.backend.surface()
        if not (1 < target.focus <= 0xffffffff and target.owner > 0
                and target.width > 0 and target.height > 0):
            raise RuntimeError("Unbound target")
        pixels = self.backend.grab(target)
        if (self.backend.surface() != target or pixels.width * pixels.height > 16_000_000
                or pixels.width * target.height != pixels.height * target.width):
            raise RuntimeError("Unstable capture or unsupported scale")
        data = io.BytesIO()
        pixels.convert("RGB").save(data, "PNG")
        self.frame = Frame(data.getvalue(), *pixels.size, target.focus, stamp)
        self.surface = target
        return self.frame

    def review_target_is_current(self, frame):
        return self.frame is frame and self.surface == self.backend.surface()

    def capture_for_review(self, previous, active):
        if not active() or self.backend.surface().focus != previous.focus:
            return None
        current = self.capture()
        self.frame = None
        return current if active() and current.focus == previous.focus else None

    def apply(self, frame, choice, stopped):
        if stopped() or not self.review_target_is_current(frame):
            return False
        target = self.surface
        action = choice["action"]
        point = None
        wheel = {"scroll_up": 1, "scroll_down": -1}.get(action)
        ready = self.backend.ready
        if action == "key":
            if choice["key"] not in KEYS:
                return False
        elif action == "click" or wheel is not None:
            x, y = choice.get("x"), choice.get("y")
            if (type(x) is not int or type(y) is not int
                    or not (0 <= x < frame.width and 0 <= y < frame.height)):
                return False
            point = (x * target.width // frame.width, y * target.height // frame.height)
            if wheel is not None:
                ready = getattr(self.backend, "ready_scroll", None)
                scroll = getattr(self.backend, "scroll", None)
                if not callable(ready) or not callable(scroll):
                    return False  # An unavailable wheel is never replaced by a click or a key.
        else:
            return False
        check = self.capture()
        self.frame = None  # consume the permit even if the final check fails
        if (not frame.matches(check) or self.surface != target or stopped()
                or ready(target, point) is not True or self.backend.surface() != target
                or not 0 <= time.monotonic() - frame.captured < 30 or stopped()):
            return False
        gate = getattr(self, "effect_gate", None)
        with (gate() if gate is not None else nullcontext(True)) as admitted:
            if gate is not None and (not admitted or self.backend.surface() != target
                                     or ready(target, point) is not True or self.backend.surface() != target
                                     or not 0 <= time.monotonic() - frame.captured < 30 or stopped()):
                return False
            try:
                if wheel is not None:
                    scroll(target, point, wheel)
                else:
                    self.backend.send(target, point, choice.get("key"))
            except Exception as exc:
                raise InputOutcomeUnknown("Cannot establish delivery") from exc
        return True

    def close(self):
        self.frame = self.surface = None
