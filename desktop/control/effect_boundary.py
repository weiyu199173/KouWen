"""A local non-replayable receipt is not an input permit or proof of success."""
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass


class PendingPreviousInput(RuntimeError):
    """A previous attempt in the same task lacks independent resolution."""


@dataclass
class Dispatch:
    allowed: bool
    started: bool = False
    completed: bool = False


@contextmanager
def boundary(gate):
    # Reserve durably BEFORE holding the existing writer fence. Committing the
    # intent inside that fence would lose it if the driver killed the process.
    reserve = getattr(gate, "reserve", None)
    finish = reserve() if reserve is not None else None
    ticket = Dispatch(False)
    try:
        if reserve is None or finish is not None:
            with (gate() if gate is not None else nullcontext(True)) as admitted:
                ticket.allowed = admitted is True
                yield ticket
        else:
            yield ticket  # reservation was refused, never call the device
    finally:
        if finish is not None:
            # Only an explicit normal return/sync proves local submission.
            # Neither a returned device call nor changed pixels proves its effect.
            finish("submitted" if ticket.completed else "unknown" if ticket.started else "not_sent")
