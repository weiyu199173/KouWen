"""Software candidate for a dedicated, single-turn Freefall Brain only."""
from hashlib import sha256
from threading import Event

from freefall.commands import Command, parse_line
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
        yield line + "\n"
