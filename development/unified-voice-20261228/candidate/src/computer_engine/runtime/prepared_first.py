"""Software candidate for a dedicated, single-turn Freefall Brain only."""
from hashlib import sha256
from threading import Event

from freefall.commands import Command, parse_line
from freefall.safety.gate import SafetyGate, Verdict
from .unified_route import DecisionTurn


class PreparedFirst:
    """Supply one claimed proposal to Brain._turn's normal stream reader.

    Host owns the session, task, clock, current authority and frame witness.
    Never install on a shared provider. This stream has no planning fallback
    and cannot authorize execution. Native pre-post validation still required.
    """

    def __init__(self, turn: DecisionTurn, *, ring, authority, witness, now_ns):
        self.name = turn.binding.provider_name
        self._turn = turn
        self._ring = ring
        self._authority = authority
        self._witness = witness
        self._now = now_ns
        self._cancelled = Event()
        self._prepared = None
        self._admitted = False

    @property
    def admitted(self):
        """Ordered scope check only. No input or effect is implied."""
        return self._admitted

    def cancel(self):
        self._cancelled.set()

    async def stream(self, messages, *, images, max_tokens):
        if self._cancelled.is_set() or self._turn is None:
            return
        turn, self._turn = self._turn, None
        if turn.route_hint != "C" or not images:
            return
        frame = images[-1]
        binding = turn.binding
        identity = binding.frame_identity

        def matches():
            latest = self._ring.latest(1)
            return (latest and latest[-1] is frame and frame.seq == identity.frame_seq
                    and frame.width == identity.mapping.frame_width
                    and frame.height == identity.mapping.frame_height
                    and sha256(frame.jpeg).hexdigest() == identity.content_sha256)

        if identity is None or not matches():
            return
        authority = self._authority()
        claim = turn.claim(authority, now_ns=self._now(), frame_current=self._witness)
        if claim is None or claim.decision.route != "C":
            return
        line = claim.decision.proposal
        cmd = parse_line(line, width=frame.width, height=frame.height)
        if not isinstance(cmd, Command) or cmd.verb in {"done", "say"}:
            return
        if (self._authority() != authority or not matches()
                or self._now() >= binding.deadline_ns or self._cancelled.is_set()):
            return
        self._prepared = (cmd, frame, authority, matches)
        yield line + "\n"


def _before_deadline(now, deadline):
    return type(now) is int and 0 <= now < deadline


class ScopedFirstGate(SafetyGate):
    """Dedicated C turn only. No scoring or prompts. Never assert user confirmation.

    scope_current is the owner's check of the actual command against the
    original grant and active task, not a model decision. Native dispatch
    must independently enforce Stop, scope and current screen at input time.
    """

    def __init__(self, source: PreparedFirst, *, scope_current, platform=None):
        super().__init__(live=True, platform=platform)
        self._source = source
        self._scope = scope_current
        self._active = None
        self._spent = False

    def needs_risk_check(self, *args, **kwargs):
        return False

    def prefetch_risk(self, *args, **kwargs):
        return None

    def _current(self, cmd, frame):
        source = self._source
        if source._prepared is None or source._cancelled.is_set():
            return False
        expected, original, authority, matches = source._prepared
        binding = authority.binding
        try:
            return (frame is original and cmd == expected and matches()
                    and self._scope(binding, cmd) is True
                    and source._witness(binding.frame_identity) is True
                    and source._authority() == authority and matches()
                    and cmd == expected and _before_deadline(source._now(), binding.deadline_ns)
                    and not source._cancelled.is_set())
        except Exception:
            return False

    async def assess(self, cmd, frame=None, context="", **kwargs):
        if self._spent or not self._current(cmd, frame):
            return Verdict("deny", "C scope or frame unavailable")
        if self._active is not None and self._active[0] is not cmd:
            return Verdict("deny", "unexpected command")
        self._active = (cmd, frame)
        return Verdict("allow", "current C scope")

    def in_order_verdict(self, cmd, v):
        active = self._active
        self._spent = True
        self._active = None
        if v.action == "deny":
            return v
        if (active is None or active[0] is not cmd
                or not self._current(cmd, active[1])):
            return Verdict("deny", "C admission expired")
        self._source._admitted = True
        return Verdict("allow", "current C scope")
