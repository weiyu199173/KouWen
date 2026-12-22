"""Shared policy for a single, visible primary screen. Drivers supply pixels, not controls."""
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
        if action == "key":
            if choice["key"] not in KEYS:
                return False
        elif action == "click":
            x, y = choice["x"], choice["y"]
            if not (0 <= x < frame.width and 0 <= y < frame.height):
                return False
            point = (x * target.width // frame.width, y * target.height // frame.height)
        else:
            return False
        check = self.capture()
        self.frame = None  # consume the permit even if the final check fails
        if (not frame.matches(check) or self.surface != target or stopped()
                or not self.backend.ready(target, point) or self.backend.surface() != target
                or not 0 <= time.monotonic() - frame.captured < 30 or stopped()):
            return False
        try:
            self.backend.send(target, point, choice.get("key"))
        except Exception as exc:
            raise InputOutcomeUnknown("Cannot establish delivery") from exc
        return True

    def close(self):
        self.frame = self.surface = None
