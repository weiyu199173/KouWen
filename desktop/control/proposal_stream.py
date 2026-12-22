"""Offline one-shot proposal admission. No transport, model or desktop IO."""
from dataclasses import dataclass
import time

from .loop import Frame


# The existing parser allows at most 4096 Unicode characters. Restrict bytes
# before decode and also cap event overhead, even if fragments are very small.
MAX_STREAM_BYTES = 4 * 4096
MAX_STREAM_PARTS = 4096


class StreamInvalid(ValueError):
    """No complete proposal can be published from this stream."""


class StreamRetired(RuntimeError):
    """The host retired the exact request or its local deadline elapsed."""


@dataclass(frozen=True, slots=True)
class Fragment:
    # Local transport metadata, never a request identity supplied by a model.
    generation: object
    index: int
    octets: bytes
    final: bool = False


class ProposalStream:
    """Read one synthetic byte stream privately, then hand off the exact text.

    A future caller must use a host-owned generation per request and retire
    it on cancellation, frame replacement or a newer goal. The iterable must
    implement its own interruptible wait; this assembler cannot preempt next().
    The normal proposal parser and human review remain separate gates.
    """

    def __init__(self, frame, deadline):
        if (type(frame) is not Frame or not frame.png or not _time(frame.captured)
                or not _time(deadline) or deadline <= frame.captured):
            raise StreamInvalid("invalid proposal stream window")
        self._earliest = frame.captured
        self._deadline = min(frame.captured + 30, deadline)
        self.generation = object()
        self._ready = True

    def read_final(self, fragments, *, current, clock=time.monotonic):
        """Return one exact body only after a terminal followed by clean EOF."""
        if not self._ready:
            raise StreamInvalid("proposal stream already consumed")
        self._ready = False  # No retry or rewind after a partial failure.
        last = self._earliest

        def require_current():
            nonlocal last
            now = clock()
            if (current() is not self.generation or not _time(now) or
                    not last <= now < self._deadline):
                raise StreamRetired("proposal stream retired")
            last = now

        body = bytearray()
        index = 0
        terminal = False
        try:
            require_current()
            source = iter(fragments)
            while True:
                require_current()
                try:
                    part = next(source)
                except StopIteration:
                    break
                require_current()
                if (terminal or type(part) is not Fragment or part.generation is not self.generation
                        or type(part.index) is not int or part.index != index
                        or index >= MAX_STREAM_PARTS or type(part.octets) is not bytes
                        or type(part.final) is not bool):
                    raise StreamInvalid("invalid proposal fragment sequence")
                index += 1
                if part.final:
                    if part.octets or not body:
                        raise StreamInvalid("invalid proposal stream end")
                    terminal = True
                else:
                    if not part.octets or len(body) + len(part.octets) > MAX_STREAM_BYTES:
                        raise StreamInvalid("proposal stream size limit")
                    body.extend(part.octets)
            require_current()   # Retirement while waiting for EOF also wins.
            if not terminal:
                raise StreamInvalid("incomplete proposal stream")
            raw = body.decode("utf-8", errors="strict")
            require_current()
            return raw
        except (StreamInvalid, StreamRetired):
            raise
        except Exception:
            # Readers can throw with raw reply bytes in their exception. Do
            # not put that data into a UI error or diagnostic.
            raise StreamInvalid("invalid proposal stream") from None
        finally:
            body.clear()


def _time(value):
    return type(value) in (int, float) and 0 <= value <= 1e12
