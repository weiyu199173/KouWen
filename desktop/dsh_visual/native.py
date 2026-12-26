"""Shared policy for a single, visible primary screen. Drivers supply pixels, not controls."""
from contextlib import nullcontext
from desktop.control.effect_boundary import DispatchReceipt
from dataclasses import dataclass
import io
import time

from desktop.control.loop import Frame, InputOutcomeUnknown, KEYS
from desktop.control.readback import TargetScope, valid_target_scope


@dataclass(frozen=True)
class Surface:
    focus: int
    width: int
    height: int
    display: int
    owner: int
    generation: int | None = None  # Real Windows/macOS drivers reject unavailable process starts.

    def witness(self):
        # These OS-scoped IDs are samples, not a lease. They cannot rule out
        # leave-and-return between samples or window-ID reuse inside one process.
        scope = TargetScope(self.owner, self.display, self.width, self.height, self.generation)
        if type(self.focus) is not int or not 1 < self.focus <= 0xffffffff or not valid_target_scope(scope):
            raise ValueError("Unbound target")
        return scope


class ForegroundScreen:
    requires_target_scope = True

    def __init__(self, backend):
        self.backend = backend
        self.frame = self.surface = self._review_frame = None

    def _observed(self):
        target = self.backend.surface()
        if type(target) is not Surface:
            raise ValueError("Missing surface witness")
        # Validate each sample before equality (True compares equal to 1).
        return target, target.witness()

    @staticmethod
    def _bound(frame, target, scope):
        return (type(frame.focus) is int and frame.focus == target.focus
                and type(frame.width) is int and frame.width > 0
                and type(frame.height) is int and frame.height > 0
                and valid_target_scope(getattr(frame, "target_scope", None))
                and frame.target_scope == scope)

    def _still_on(self, target, frame=None):
        try:
            observed, scope = self._observed()
            return observed == target and (frame is None or self._bound(frame, observed, scope))
        except Exception:
            return False

    def _capture(self, *, previous=None, active=lambda: True, expected=None):
        self.frame = self.surface = self._review_frame = None
        stamp = time.monotonic()
        if not active():
            return None
        target, scope = self._observed()
        if expected is not None and target != expected:
            return None
        if previous is not None and not self._bound(previous, target, scope):
            return None  # Do not grab a replacement just to prove it was replaced.
        if not active():
            return None
        pixels = self.backend.grab(target)
        if not self._still_on(target) or not active():
            raise RuntimeError("Unstable capture")
        if (not 0 < pixels.width * pixels.height <= 16_000_000
                or pixels.width * target.height != pixels.height * target.width):
            raise RuntimeError("Unsupported scale")
        if previous is not None and pixels.size != (previous.width, previous.height):
            return None  # Same logical area but a different pixel map.
        data = io.BytesIO()
        pixels.convert("RGB").save(data, "PNG")
        frame = Frame(data.getvalue(), *pixels.size, target.focus, stamp, target_scope=scope)
        if not self._still_on(target) or not active():
            raise RuntimeError("Target left during capture")
        self.surface = target
        return frame

    def capture(self):
        self.frame = self._capture()
        return self.frame

    def _current(self, frame, held):
        if frame is None or frame is not held:
            return False
        if not self._still_on(self.surface, frame):
            self.close()  # An observed mismatch retires this frame, even if the IDs reappear.
            return False
        return True

    def review_target_is_current(self, frame):
        return self._current(frame, self.frame)

    def review_capture_is_current(self, frame):
        # A local review snapshot can be shown, never spent as an input permit.
        return self._current(frame, self._review_frame)

    def capture_for_review(self, previous, active):
        try:
            if previous is None:
                self.close()
                return None
            self._review_frame = self._capture(previous=previous, active=active)
            return self._review_frame
        except Exception:
            return None

    def apply(self, frame, choice, stopped):
        if getattr(self.backend,"requires_native_release_guard",False) is True:
            # Existing per-desktop lease remains; additionally serialize
            # in-process physical admission through recapture and cleanup.
            with self.backend.input_guard() as allowed:
                if allowed is not True:
                    self.close()
                    return False
                return self._apply(frame,choice,stopped)
        return self._apply(frame,choice,stopped)

    def _apply(self, frame, choice, stopped):
        if stopped() or not self.review_target_is_current(frame):
            return False
        self.frame = None  # consume the permit even when subsequent checks fail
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
        reservation=(self.backend.native_reservation(action)
                     if getattr(self.backend,"requires_native_release_guard",False) is True else nullcontext(True))
        # Write the durable physical-release guard BEFORE the original fresh
        # pixel recapture, short owner acknowledgement and writer transaction.
        # The local fsync must not stale a previously captured fresh frame or
        # extend any original duration.
        with reservation as held:
            if held is not True or stopped():return False
            try:
                check = self._capture(previous=frame, active=lambda: not stopped())
            except Exception:
                return False  # No input attempted; unreadable or unstable target.
            if (check is None or not frame.matches(check) or self.surface != target or stopped()
                    or ready(target, point) is not True or not self._still_on(target)
                    or not 0 <= time.monotonic() - frame.captured < 30 or stopped()):
                return False
            gate = getattr(self, "effect_gate", None)
            dynamic=getattr(self.backend,"requires_pointer_placement",False) is True
            if dynamic:
                # Only an explicit, owned selected-window backend. A relative
                # movement is itself a device write, not an invisible part of
                # a button call or a window-lock assumption.
                if (action!="click" or gate is None
                        or getattr(self.backend,"requires_post_ready_veto",False) is not True):return False
                placement=self._place_pointer(frame,target,point,stopped,gate)
                if placement is not True:return False
            with DispatchReceipt(gate) as ticket:
                if not ticket.reserved or dynamic and not ticket.requires_final_owner:
                    return False
                with (gate() if gate is not None else nullcontext(True)) as admitted:
                    if gate is not None and (not admitted or not self._still_on(target)
                                             or ready(target, point) is not True or not self._still_on(target)
                                             or not 0 <= time.monotonic() - frame.captured < 30 or stopped()
                                             or (not dynamic and not ticket.owner_confirm())
                                             or (ticket.requires_final_owner and not dynamic and ready(target, point) is not True)
                                             or not self._still_on(target) or stopped()
                                             or not 0 <= time.monotonic() - frame.captured < 30
                                             or not ticket.owner_current()):
                        return False
                    try:
                        if getattr(self.backend,"requires_post_ready_veto",False) is True:
                            # Explicit asynchronous-seat candidate: repeat the
                            # original short owner/Stop fence at its actual
                            # write boundary, after any additional native point
                            # observation. No dispatch mark for a proven veto.
                            def mark_started():
                                if (ticket.started or stopped() or not ticket.owner_current()
                                        or not 0 <= time.monotonic()-frame.captured < 30):
                                    return False
                                if dynamic and (not ticket.owner_confirm() or stopped()
                                        or not ticket.owner_current()
                                        or not 0 <= time.monotonic()-frame.captured < 30):
                                    return False
                                ticket.started=True
                                return True
                            if wheel is not None:return False
                            result=self.backend.send_checked(target,point,choice.get("key"),mark_started)
                            if result is not True:
                                if not ticket.started:return False
                                raise RuntimeError("Device result unknown")
                            if not ticket.started:
                                ticket.started=True  # malformed backend claim is uncertain, never not_sent
                                raise RuntimeError("Missing dispatch mark")
                        else:
                            ticket.started = True
                            if wheel is not None:
                                scroll(target, point, wheel)
                            else:
                                self.backend.send(target, point, choice.get("key"))
                        ticket.completed = True
                    except Exception as exc:
                        raise InputOutcomeUnknown("Cannot establish delivery") from exc
        return True

    def _place_pointer(self,frame,target,point,stopped,gate):
        positioned=getattr(self.backend,"positioned",None)
        place=getattr(self.backend,"place_checked",None)
        if not callable(positioned) or not callable(place):return False
        state=positioned(target,point)
        if state is True:return True
        if state is not False or stopped():return False
        # A separate original durable receipt and *fresh* owner challenge.
        # Never extend the original 20ms writer proof over motion/verification.
        with DispatchReceipt(gate) as motion:
            if not motion.reserved or not motion.requires_final_owner:return False
            with gate() as admitted:
                if (not admitted or not self._still_on(target)
                        or self.backend.ready(target,point) is not True
                        or not self._still_on(target) or stopped()
                        or not 0 <= time.monotonic()-frame.captured < 30
                        or stopped() or not motion.owner_current()):
                    return False
                def mark():
                    if (motion.started or stopped() or not motion.owner_current()
                            or not motion.owner_confirm() or stopped() or not motion.owner_current()
                            or not 0 <= time.monotonic()-frame.captured < 30):
                        return False
                    motion.started=True
                    return True
                try:
                    result=place(target,point,mark)
                    if result is not True or not motion.started:
                        if not motion.started and result is not True:return False
                        motion.started=True
                        raise RuntimeError("Unknown relative placement")
                except Exception as exc:
                    raise InputOutcomeUnknown("Cannot establish placement delivery") from exc
            # Independent actual point and target observation outside the
            # writer gate. The ACK alone is no evidence of placement.
            if (stopped() or positioned(target,point) is not True
                    or not self._still_on(target) or stopped()):
                raise InputOutcomeUnknown("Cannot establish relative placement")
            motion.completed=True
        # A pointer hover may have changed the pixels. Never press the
        # formerly reviewed location on a changed or replacement frame.
        # The GNOME synchronous source requires 100ms between grabs; no
        # writer held and no new device effect during this short wait.
        until=time.monotonic()+.12
        while not stopped() and time.monotonic()<until:
            time.sleep(min(.02,max(0.,until-time.monotonic())))
        if stopped():return False
        try:
            check=self._capture(previous=frame,active=lambda:not stopped(),expected=target)
        except Exception:return False
        return bool(check is not None and frame.matches(check) and self.surface==target
                    and not stopped() and positioned(target,point) is True
                    and 0 <= time.monotonic()-frame.captured < 30 and not stopped())

    def close(self):
        self.frame = self.surface = self._review_frame = None
