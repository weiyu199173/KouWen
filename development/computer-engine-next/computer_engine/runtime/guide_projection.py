"""Display-only Guide target from the existing native owner, never an input.

Native has already projected the authorized point to global desktop units.
The app must supply its exact trusted frame receipt; there is no screenshot,
coordinate guessing, second pointer, task record or mouse movement here.
"""
from dataclasses import dataclass
from math import isfinite


def _sequence(value):
    return type(value) is int and 0 < value < 2**32


@dataclass(frozen=True)
class GuideTarget:
    generation: object
    frame_seq: int
    x: float
    y: float
    label: str | None


class GuideProjection:
    def __init__(self):
        self.generation = None
        self.frame_seq = None
        self.latest = None
        self._highest = 0
        self._ready = False

    def begin(self, generation):
        self.__init__()
        self.generation = generation

    def close(self, generation):
        if generation is None or generation != self.generation: return False
        self.__init__()
        return True

    def clear(self, generation):
        if generation is None or generation != self.generation: return False
        self.latest = None
        self.frame_seq = None
        # A late target from the retired frame cannot reappear after Stop.
        return True

    def event(self, generation, kind, data):
        if generation is None or generation != self.generation or not isinstance(data, dict): return False
        if kind == 'ready':
            if self._ready: return False
            self._ready = True
            return True
        if kind == 'stopped': return self.close(generation)
        if not self._ready: return False
        if kind == 'frame':
            # A failed/held capture revokes visible coordinates. An ordinary
            # newer successful frame permits the next point, but preserves the
            # point already accepted on its exact source frame.
            seq = data.get('frame_seq')
            if seq is not None and (not _sequence(seq) or seq < self._highest): return False
            if data.get('sent') is not True or seq is None:
                if seq is not None:self._highest=max(self._highest,seq)
                return self.clear(generation)
            if not _sequence(seq) or seq < self._highest: return False
            if seq == self._highest and self.frame_seq is None: return False
            if seq != self.frame_seq:
                self.frame_seq = self._highest = seq
            return True
        if kind != 'guide_target': return False
        seq, x, y = (data.get(k) for k in ('frame_seq', 'x', 'y'))
        label = data.get('label')
        if not _sequence(seq) or seq != self.frame_seq: return False
        try:
            if not all(type(v) in (int, float) and isfinite(v) for v in (x, y)): return False
        except (OverflowError,TypeError): return False
        if label is not None and not isinstance(label, str): return False
        self.latest = GuideTarget(generation, seq, x, y, label)
        return True
