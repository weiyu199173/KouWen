"""One-turn source-to-editor stage gate; owns no browser, OS handles or effects.

Construct on the workflow effect-owner thread from an approved observer proof.
Honour the checkpoint on the same thread immediately before its named native
operation, not in a queue. Supply a fresh proof from the trusted observer (not
an approval body, model, DOM-provided counter or a saved proof). Wire trusted
source-loss events to latch_loss even while that owner is blocked in an OS
call. Until reveal returns, the expected source foreground is the same owned
browser; reveal here must be an exact, non-activating editor operation.

The lock orders this gate against *observed* loss, not an event in another
process. If loss races permission and the OS call, the granted stage might
already have happened. The gate never retries, undoes, or certifies that it
happened. Native binding/independent readback and effect receipts remain the
caller's responsibility. Each instance is single-use; no clearing loss or
auto-rearming after a source returns.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import math
import re
import threading
import time


_BINDING = re.compile(r"[A-Za-z0-9_-]{1,96}\Z")


class Stage(Enum):
    LAUNCH = "launch"
    SUBMIT = "submission"
    READBACK = "independent-read"
    REVEAL = "reveal"


class Loss(Enum):
    SOURCE_LOST = "source-lost"
    OBSERVATION_UNAVAILABLE = "observation-unavailable"
    STOP_REQUESTED = "stop-requested"
    BAD_CHECKPOINT = "bad-checkpoint"
    BAD_SEQUENCE = "bad-sequence"
    READBACK_REJECTED = "readback-rejected"


@dataclass(frozen=True, slots=True)
class SourceCheckpoint:
    # A process/bound-window generation comes from the trusted owner, not a title,
    # hostname, body hash, or potentially recycled native handle on its own.
    binding: str = field(repr=False)
    document: int
    foreground: int
    serial: int
    foreground_confirmed: bool
    expires_at: float | None = None

    def __post_init__(self):
        if (type(self.binding) is not str or not _BINDING.fullmatch(self.binding)
                or any(type(n) is not int or n < 1 for n in
                       (self.document, self.foreground, self.serial))
                or type(self.foreground_confirmed) is not bool
                or (self.expires_at is not None and not _deadline(self.expires_at))):
            raise ValueError("invalid trusted source checkpoint")


@dataclass(frozen=True, slots=True)
class GateState:
    allowed: tuple[Stage, ...]
    loss: Loss | None
    independent_readback_confirmed: bool

    @property
    def launch_may_have_started(self):
        return Stage.LAUNCH in self.allowed

    @property
    def submission_may_have_started(self):
        return Stage.SUBMIT in self.allowed

    @property
    def reveal_may_have_started(self):
        return Stage.REVEAL in self.allowed


def _deadline(value):
    return type(value) in (int, float) and math.isfinite(value) and value > 0


class SourceHandoffGate:
    """Permit four single, ordered stages; do not call an effect in this class."""

    _STAGES = (Stage.LAUNCH, Stage.SUBMIT, Stage.READBACK, Stage.REVEAL)

    def __init__(self, approved: SourceCheckpoint, *, approval_expires=None, clock=time.monotonic):
        if type(approved) is not SourceCheckpoint or approved.foreground_confirmed is not True:
            raise ValueError("approval requires exact trusted foreground evidence")
        if approval_expires is not None and (not _deadline(approval_expires) or not callable(clock)
                                                or approved.expires_at is None):
            raise ValueError("timed approval requires an expiring source witness")
        self._source = approved
        self._approval_expires = approval_expires
        self._clock = clock
        self._serial = approved.serial
        self._owner = threading.current_thread()
        self._lock = threading.Lock()
        self._allowed: list[Stage] = []
        self._loss: Loss | None = None
        self._readback = False

    def _fail(self, loss):
        if self._loss is None:
            self._loss = loss
        return False

    def latch_loss(self, loss: Loss) -> None:
        """Event-side, thread-safe. First known loss wins; never waits on OS I/O."""
        if type(loss) is not Loss:
            raise TypeError("fixed loss reason required")
        with self._lock:
            self._fail(loss)

    def state(self) -> GateState:
        with self._lock:
            return GateState(tuple(self._allowed), self._loss, self._readback)

    def _fresh(self, proof=None):
        if self._approval_expires is None:
            # Existing untimed prototypes retain their contract.
            return proof is None or proof.expires_at is None
        try:
            now = self._clock()
        except Exception:
            return False
        return (_deadline(now) and now < self._approval_expires
                and (proof is None or (proof.expires_at is not None and now < proof.expires_at)))

    def _check(self, proof: SourceCheckpoint | None, *, consume=True):
        if self._loss is not None:
            return False
        if threading.current_thread() is not self._owner:
            return self._fail(Loss.BAD_CHECKPOINT)
        if proof is None:
            return self._fail(Loss.OBSERVATION_UNAVAILABLE)
        if type(proof) is not SourceCheckpoint or proof.serial <= self._serial:
            return self._fail(Loss.BAD_CHECKPOINT)
        # The lifecycle calls checkpoint after its potentially blocking target
        # check. This exact check is under the final permission lock.
        if not self._fresh(proof):
            return self._fail(Loss.OBSERVATION_UNAVAILABLE)
        src = self._source
        if (proof.foreground_confirmed is not True or
                (proof.binding, proof.document, proof.foreground) !=
                (src.binding, src.document, src.foreground)):
            return self._fail(Loss.SOURCE_LOST)
        if consume:
            self._serial = proof.serial
        return True

    def can_inspect_submission_target(self, proof: SourceCheckpoint | None) -> bool:
        """Allow exact owned hidden-editor observation only, not submission.

        Recheck while the read-only operation is in flight. A later SUBMIT
        checkpoint still consumes this proof and rejects loss or expiry.
        """
        with self._lock:
            if not self._check(proof,consume=False):
                return False
            if self._allowed!=[Stage.LAUNCH]:
                return self._fail(Loss.BAD_SEQUENCE)
            return True

    def checkpoint(self, stage: Stage, proof: SourceCheckpoint | None) -> bool:
        """Grant only the next named operation, if no loss was already observed."""
        with self._lock:
            if not self._check(proof):
                return False
            n = len(self._allowed)
            if (type(stage) is not Stage or n >= len(self._STAGES) or
                    stage is not self._STAGES[n] or
                    (stage is Stage.REVEAL and not self._readback)):
                return self._fail(Loss.BAD_SEQUENCE)
            self._allowed.append(stage)
            return True

    def confirm_readback(self, *, owned_exact: bool) -> bool:
        """Accept historical evidence from the independent, exact native reader.

        True means the adapter verified the original owned control and exact
        bytes via a read of that control (not its own intended write buffer).
        This does not itself permit reveal; a fresh source checkpoint must
        still pass. Wrong, unknown or incomplete evidence latches refusal.
        """
        with self._lock:
            if self._loss is not None:
                return False
            if threading.current_thread() is not self._owner:
                return self._fail(Loss.BAD_CHECKPOINT)
            if not self._allowed or self._allowed[-1] is not Stage.READBACK or self._readback:
                return self._fail(Loss.BAD_SEQUENCE)
            if not self._fresh():
                return self._fail(Loss.OBSERVATION_UNAVAILABLE)
            if owned_exact is not True:
                return self._fail(Loss.READBACK_REJECTED)
            self._readback = True
            return True
