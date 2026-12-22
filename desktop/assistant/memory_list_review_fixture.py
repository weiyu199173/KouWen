"""Controlled G11 confirmation adapter for one trusted local window/profile.

No default Host/UI or model calls this. Only use on a disposable profile for
engineering verification. Tickets, commands and list versions are RAM-only.
"""
from dataclasses import dataclass, field
from threading import RLock
from time import monotonic

from .session import Assistant, _is_numbered_memory_mutation


_TTL = 120


@dataclass(frozen=True)
class Listed:
    text: str
    ticket: object = field(repr=False, compare=False)


@dataclass(frozen=True)
class Proposed:
    command: str = field(repr=False)


class MemoryListReview:
    def __init__(self, profile: Assistant, *, clock=monotonic):
        self._profile, self._clock = profile, clock
        self._lock = RLock()
        self._view = self._proposal = None

    def open(self) -> Listed:
        """The trusted caller displays this exact, existing memory-list text."""
        with self._lock:
            response, stamp = self._profile._preview_memory_list()
            ticket = object()
            self._view = (ticket, stamp, self._clock() + _TTL)
            self._proposal = None
            return Listed(response["text"], ticket)

    def propose(self, ticket, command) -> Proposed | None:
        if type(command) is not str or not command.strip() or len(command) > 2000:
            return None
        if not _is_numbered_memory_mutation(command.strip().rstrip("。！？!?").strip()):
            return None
        with self._lock:
            if not self._view or ticket is not self._view[0] or self._view[2] <= self._clock():
                return None
            # Present the exact string. Session retains the existing grammar
            # and refuses general text even if a trusted caller misroutes it.
            self._proposal = Proposed(command)
            return self._proposal

    def clear(self):
        """On close or profile/window switch, drop all pending confirmation."""
        with self._lock:
            self._view = self._proposal = None

    def confirm(self, proposal, *, confirmed=False):
        if confirmed is not True:
            return {"kind": "clarify", "text": "未确认；未更改记忆。"}
        with self._lock:
            if (proposal is None or proposal is not self._proposal or not self._view
                    or self._view[2] <= self._clock()):
                return {"kind": "stale", "text": "请重新查看记忆列表；未更改记忆。"}
            stamp = self._view[1]
            self._view = self._proposal = None
            return self._profile.handle(proposal.command, _confirmed_memory_list=stamp)
