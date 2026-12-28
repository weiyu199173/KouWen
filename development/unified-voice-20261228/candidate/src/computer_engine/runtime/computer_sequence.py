"""Isolated continuity candidate; the original Host/Brain remains the executor."""
from threading import Event
from .frame_lease import FrameLease
from .prepared_first import PreparedFirst, ScopedFirstGate
from .unified_route import Authority, Binding, DecisionTurn
from .verified_readback import VerifiedReadback

class ComputerSequence:
    """One task revision on its serialized owner lane, not a Brain factory.

    Current Host, native authorization and actual independent effect readback
    are injected; this code cannot open a provider, grant scope or post input.
    A live caller must use the existing SessionBrain (no one-turn replacement)
    and native input lease/gate/Stop before every actual request.
    """
    def __init__(self, *, ring, mailbox, authority, now_ns, clock_ref,
                 max_age_ns, target_current, scope_current, verify_receipt,
                 readback_current):
        self._ring, self._box = ring, mailbox
        self._authority, self._now, self._clock = authority, now_ns, clock_ref
        self._age, self._target, self._scope = max_age_ns, target_current, scope_current
        self._verify, self._readback_current = verify_receipt, readback_current
        self._stop, self._seen = Event(), set()
        self._previous = self._pending = self._source = self._lease = None
        self._busy = False

    def stop(self):
        self._stop.set()
        if self._lease is not None:
            self._lease.cancel()
        if self._source is not None:
            self._source.cancel()

    def _current(self):
        if self._stop.is_set():
            return None
        try:
            a = self._authority()
            if (type(a) is Authority and a.computer_allowed and a.input_allowed
                    and a.image_allowed and a.model_allowed
                    and a.accepted_relation in ("new","continue","revise")
                    and (self._previous is None or a.accepted_relation == "continue")
                    and not self._stop.is_set()):
                return a
        except Exception:
            pass
        return None

    def _bound_current(self, binding):
        a = self._current()
        now = self._now()
        return (a is not None and a.binding == binding and type(now) is int
                and 0 <= now < binding.deadline_ns and not self._stop.is_set())

    def _witness(self, identity):
        lease = self._lease
        return (lease is not None and identity == lease.binding.frame_identity
                and lease.original_for_owner() is not None)

    def begin(self, binding):
        """Select an already-present authorized frame and one route request."""
        if (self._busy or self._pending is not None or self._stop.is_set()
                or type(binding) is not Binding or binding.frame_identity is None
                or binding.request_id in self._seen or len(self._seen) >= 4096):
            return None
        self._busy = True
        self._seen.add(binding.request_id)  # failed requests cannot be replayed
        try:
            if not self._bound_current(binding):
                return None
            lease = FrameLease(binding, ring=self._ring, mailbox=self._box,
                authority=self._current, now_ns=self._now, clock_ref=self._clock,
                max_age_ns=self._age, target_current=self._target,
                readback=self._previous)
            self._lease = lease
            jpeg = lease.take()
            if jpeg is None or self._stop.is_set():
                lease.cancel()
                self._lease = None
                return None
            self._pending = DecisionTurn(binding)
            return self._pending, jpeg
        finally:
            self._busy = False

    def prepare(self, turn, *, space):
        """Return source/gate for the isolated fixture; never start a Brain."""
        if (self._busy or self._lease is None or turn is None
                or turn is not self._pending or self._source or self._stop.is_set()
                or turn.route_hint != "C" or not self._bound_current(turn.binding)):
            return None
        self._source = PreparedFirst(turn, lease=self._lease, authority=self._current,
                    witness=self._witness, now_ns=self._now, space=space)
        if self._stop.is_set():
            self._source.cancel()
            return None
        return self._source, ScopedFirstGate(self._source, scope_current=self._scope)

    def readback(self, turn, receipt, *, command_id, native_reply,
                 observed_frame, observed_identity):
        """Owner attests exact native ACK and actual verifier-read frame.

        verify_receipt(binding, receipt, command_id, frame, identity) checks
        the independently observed effect on exactly that image, not merely
        the task status. readback_current checks current scope/capture clock
        and authenticated native frame. Unknown outcomes remain pending.
        """
        if (self._busy or self._stop.is_set() or self._source is None
                or self._pending is not turn or not self._source.admitted):
            return False
        self._busy = True
        try:
            binding = turn.binding
            def authority_current(b, f, i):
                return self._bound_current(b) and self._readback_current(b,f,i) is True
            proof = VerifiedReadback.attest(binding, ring=self._ring,
                command_id=command_id, native_reply=native_reply,
                observed_frame=observed_frame, observed_identity=observed_identity,
                effect_current=lambda b,c,f,i:self._verify(b,receipt,c,f,i),
                authority_current=authority_current)
            if proof is None or self._stop.is_set() or not self._bound_current(binding):
                return False
            self._previous = proof   # the actual capture, not verifier completion time
            self._source.cancel()
            self._pending = self._source = self._lease = None
            return True
        finally:
            self._busy = False
