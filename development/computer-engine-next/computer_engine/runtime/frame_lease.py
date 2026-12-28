"""One existing owner ring, one image handoff, retained-frame revalidation."""
from threading import Event, Lock
from .unified_route import Authority, Binding
from .verified_readback import VerifiedReadback, matches_frame, retained

class FrameLease:
    """Owner supplies live authority, actual ring, and target witness.

    take() is one-shot and may use the latest frame, or an independently
    verified readback frame still retained and current. A C proposal uses
    original_for_owner() to revalidate that exact observed Frame; a later
    heartbeat alone does not revoke it. No remapping/relabeling. Stop cancels
    without waiting on a target witness. The original native input lease and
    last-post boundary remain authoritative.
    """
    def __init__(self, binding: Binding, *, ring, mailbox, authority, now_ns,
                 clock_ref, max_age_ns, target_current, readback=None):
        if type(binding) is not Binding or binding.frame_identity is None:
            raise ValueError("bound frame required")
        if readback is not None and type(readback) is not VerifiedReadback:
            raise ValueError("trusted owner evidence required")
        if type(max_age_ns) is not int or max_age_ns <= 0:
            raise ValueError("valid owner age required")
        self.binding = binding
        self._ring, self._mailbox = ring, mailbox
        self._authority, self._now = authority, now_ns
        self._clock, self._age, self._target = clock_ref, max_age_ns, target_current
        self._readback = readback
        self._attempt, self._cancelled = Lock(), Event()
        self._original = None

    def cancel(self):
        self._cancelled.set()

    def _allowed(self, *, input=False):
        a = self._authority()
        return (type(a) is Authority and a.binding == self.binding
                and a.image_allowed and a.model_allowed
                and (not input or (a.computer_allowed and a.input_allowed))
                and not self._cancelled.is_set())

    def _current(self, frame, *, input=False, initial=False):
        try:
            ident = self.binding.frame_identity
            latest = self._mailbox.latest
            newest = self._ring.newest()
            if (not self._allowed(input=input) or not matches_frame(frame, ident)
                    or not retained(self._ring, frame)
                    or not matches_frame(newest, latest)):
                return False
            if initial and self._readback is None and (latest != ident or newest is not frame):
                return False
            if self._readback is not None and not self._readback.admits_frame(
                    self.binding, frame, self._ring):
                return False
            now = self._now()
            if type(now) is not int or now < 0 or now >= self.binding.deadline_ns:
                return False
            check = self._mailbox.validate_for_proposal(
                ident, now_ns=now, now_clock_ref=self._clock,
                max_age_ns=self._age, target_current=self._target)
            if not check.ok or not self._allowed(input=input):
                return False
            end = self._now()
            return (type(end) is int and now <= end < self.binding.deadline_ns
                    and 0 <= end - ident.captured_ns <= self._age
                    and 0 <= end - latest.captured_ns <= self._age
                    and self._mailbox.latest is latest
                    and self._ring.newest() is newest
                    and matches_frame(frame, ident) and matches_frame(newest, latest)
                    and retained(self._ring, frame) and not self._cancelled.is_set())
        except Exception:
            return False

    def take(self):
        if not self._attempt.acquire(blocking=False):
            return None
        # This lock intentionally stays held for the entire one-use lifetime.
        if self._cancelled.is_set():
            return None
        ident = self.binding.frame_identity
        frames = self._ring.latest(16)
        found = [f for f in frames if f.seq == ident.frame_seq]
        if len(found) != 1 or not self._current(found[0], initial=True):
            return None
        self._original = found[0]
        return self._original.jpeg

    def original_for_model(self):
        """Current exact image for authorized model recipient, not input grant."""
        frame = self._original
        return frame if frame is not None and self._current(frame) else None

    def original_for_owner(self):
        """Recheck after model latency and again at final input boundary."""
        frame = self._original
        return frame if frame is not None and self._current(frame, input=True) else None
