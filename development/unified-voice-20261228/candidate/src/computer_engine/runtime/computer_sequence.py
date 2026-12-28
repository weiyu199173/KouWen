"""One task revision on the serialized host lane. No input or provider I/O."""
from dataclasses import replace
from threading import Event

from .frame_lease import FrameLease
from .prepared_first import PreparedFirst, ScopedFirstGate
from .unified_route import Authority, Binding, DecisionTurn


class ComputerSequence:
    """Connect host-issued requests to isolated C turns with verified readback.

    The owner supplies the same ring, mailbox, clock and authorization callbacks
    throughout. Only Stop may be called off-lane. The owner still cancels active
    transport and native input, and independently checks the last posting point.
    """

    def __init__(self, *, ring, mailbox, authority, now_ns, clock_ref,
                 max_age_ns, target_current, scope_current, verify_receipt):
        self._ring = ring
        self._box = mailbox
        self._authority = authority
        self._now = now_ns
        self._clock = clock_ref
        self._age = max_age_ns
        self._target = target_current
        self._scope = scope_current
        self._verify = verify_receipt
        self._stop = Event()
        self._seen = set()
        self._previous = None
        self._verified_ns = None
        self._pending = None
        self._source = None
        self._busy = False

    def stop(self):
        self._stop.set()
        if self._source is not None:
            self._source.cancel()

    def _current(self):
        if self._stop.is_set():
            return None
        a = self._authority()
        if (type(a) is Authority and a.computer_allowed and a.input_allowed
                and (self._previous is None or a.accepted_relation == "continue"
                     or a.accepted_relation is None and self._pending is None)
                and a.model_allowed and a.image_allowed and not self._stop.is_set()):
            return a
        return None

    def _witness(self, identity):
        return self._box.validate_for_proposal(
            identity, now_ns=self._now(), now_clock_ref=self._clock,
            max_age_ns=self._age, target_current=self._target).ok

    def begin(self, binding):
        """Take one C image for an existing authorized task, including step one."""
        if (self._busy or self._pending is not None or self._stop.is_set()
                or type(binding) is not Binding or binding.frame_identity is None
                or binding.request_id in self._seen):
            return None
        old = self._previous
        frame = binding.frame_identity
        if old is not None:
            expected = replace(old, request_id=binding.request_id,
                               deadline_ns=binding.deadline_ns, frame_identity=frame)
            if (binding != expected or frame.epoch != old.frame_identity.epoch
                    or frame.frame_seq <= old.frame_identity.frame_seq
                    or frame.captured_ns < self._verified_ns
                    or frame.captured_ns <= old.frame_identity.captured_ns):
                return None
        self._busy = True
        self._seen.add(binding.request_id)
        try:
            lease = FrameLease(binding, ring=self._ring, mailbox=self._box,
                               authority=self._current, now_ns=self._now,
                               clock_ref=self._clock, max_age_ns=self._age,
                               target_current=self._target)
            jpeg = lease.take()
            if jpeg is None or self._stop.is_set():
                return None
            self._pending = DecisionTurn(binding)
            return self._pending, jpeg
        finally:
            self._busy = False

    def prepare(self, turn):
        """Install the returned pair on a dedicated single-turn Brain."""
        if (self._busy or turn is None or turn is not self._pending or self._source
                or self._stop.is_set() or turn.route_hint != "C"):
            return None
        self._source = PreparedFirst(turn, ring=self._ring, authority=self._current,
                                     witness=self._witness, now_ns=self._now)
        if self._stop.is_set():
            self._source.cancel()
            return None
        return self._source, ScopedFirstGate(self._source, scope_current=self._scope)

    def readback(self, turn, receipt):
        """Only the trusted owner can attest input AND independently observed effect."""
        if (self._busy or self._stop.is_set() or self._source is None
                or self._pending is not turn or not self._source.admitted):
            return False
        self._busy = True
        try:
            binding = turn.binding
            if self._verify(binding, receipt) is not True or self._stop.is_set():
                return False
            barrier = self._now()
            if (type(barrier) is not int or barrier < binding.frame_identity.captured_ns
                    or self._stop.is_set()):
                return False
            self._verified_ns = barrier
            self._source.cancel()
            self._previous = binding
            self._pending = self._source = None
            return True
        finally:
            self._busy = False
