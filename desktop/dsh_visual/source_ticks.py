"""Bounded 32-bit millisecond source clock adapter for an existing BoardSource.

No device or event opener, global pointer, screenshot, permission or clock
offset estimate. The source owner supplies real sampled clock bounds.
"""
from desktop.control.readback import HOST_MONOTONIC
from .point_sources import BoardSource
from .reference_evidence import Bounds

_MASK = (1 << 32) - 1
_HALF = 1 << 31
_MAX_BRACKET_NS = 120_000_000


def _tick(value):
    # X11 reserves zero as CurrentTime in requests. This adapter declines
    # the wrap instant too, rather than accidentally treating it as a probe.
    return type(value) is int and 0 < value <= _MASK


class SourceTick32:
    def __init__(self, board, owner):
        if type(board) is not BoardSource or not board.owns(owner):
            raise ValueError("exact owned board required")
        self.board, self.owner = board, owner
        self.prior = self.last = None

    def mark(self, raw, span):
        if (not _tick(raw) or type(span) is not Bounds or span.domain != HOST_MONOTONIC
                or type(span.lo) is not int or type(span.hi) is not int
                or not 0 <= span.lo <= span.hi or not self.board.owns(self.owner)):
            return False
        if self.last is None:
            ticks=0
        else:
            previous, ticks, old = self.last
            gap=(raw-previous)&_MASK
            # Clock wraps are fine; ambiguous/duplicate or reset epochs are
            # not. Compare only elapsed ranges, never infer an absolute offset.
            # A two-tick tolerance covers integral-millisecond quantization.
            if (not 0 < gap < _HALF or span.lo < old.hi
                    or gap*1_000_000 > span.hi-old.lo+2_000_000
                    or gap*1_000_000+2_000_000 < span.lo-old.hi):
                return False
            ticks+=gap
        if not self.board.clock_sample(self.owner,ticks/1000,span):
            return False
        self.prior,self.last=self.last,(raw,ticks,span)
        return True

    def inside(self, raw):
        """Source seconds only if strictly inside the last two *real* probes."""
        if not _tick(raw) or self.prior is None or self.last is None or not self.board.owns(self.owner):
            return None
        p,a,lo=self.prior
        _,b,hi=self.last
        delta=(raw-p)&_MASK
        # Equal millisecond ticks are ambiguous: an event may happen on
        # either side of a probe in that tick. Never use receipt time instead.
        if not 0 < delta < b-a or not 0 <= hi.hi-lo.lo <= _MAX_BRACKET_NS:
            return None
        return (a+delta)/1000
