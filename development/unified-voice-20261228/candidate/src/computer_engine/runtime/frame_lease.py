"""One host request on the existing ring. No capture, I/O or dispatch."""
from hashlib import sha256
from threading import Event, Lock

from .unified_route import Authority, Binding


class FrameLease:
    """Owner supplies a live snapshot and a synchronous target witness.

    take runs on the owner lane. Stop may call cancel independently.
    Never reuse a lease after a failed attempt. A returned frame still needs
    a final permission check at transport and the native gate at dispatch.
    """

    def __init__(self, binding: Binding, *, ring, mailbox, authority, now_ns,
                 clock_ref, max_age_ns, target_current):
        if type(binding) is not Binding or binding.frame_identity is None:
            raise ValueError("bound frame required")
        self.binding = binding
        self._ring = ring
        self._mailbox = mailbox
        self._authority = authority
        self._now = now_ns
        self._clock = clock_ref
        self._age = max_age_ns
        self._target = target_current
        self._attempt = Lock()
        self._cancelled = Event()

    def cancel(self):
        self._cancelled.set()

    def _allowed(self):
        a = self._authority()
        return (type(a) is Authority and a.binding == self.binding
                and a.image_allowed and a.model_allowed)

    def take(self):
        if not self._attempt.acquire(blocking=False):
            return None
        if self._cancelled.is_set() or not self._allowed():
            return None
        frame = self._ring.newest()
        ident = self.binding.frame_identity
        if (frame is None or self._mailbox.latest != ident
                or frame.seq != ident.frame_seq
                or (frame.width, frame.height) != (ident.mapping.frame_width,
                                                   ident.mapping.frame_height)
                or type(frame.jpeg) is not bytes or not frame.jpeg):
            return None
        jpeg = frame.jpeg
        if sha256(jpeg).hexdigest() != ident.content_sha256:
            return None
        now = self._now()
        if now >= self.binding.deadline_ns:
            return None
        check = self._mailbox.validate_for_proposal(
            ident, now_ns=now, now_clock_ref=self._clock,
            max_age_ns=self._age, target_current=self._target)
        if not check.ok or not self._allowed():
            return None
        end = self._now()
        if (type(end) is not int or end < now or end >= self.binding.deadline_ns
                or end - ident.captured_ns > self._age
                or self._mailbox.latest != ident or self._ring.newest() is not frame
                or frame.jpeg is not jpeg or frame.seq != ident.frame_seq
                or (frame.width, frame.height) != (ident.mapping.frame_width,
                                                   ident.mapping.frame_height)
                or self._cancelled.is_set()):
            return None
        return jpeg
