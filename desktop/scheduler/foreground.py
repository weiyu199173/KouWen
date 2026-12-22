"""Volatile review queue. An entry is a proposal, never execution permission."""
from collections import deque


class CalculatorReviewQueue:
    """Owned by Host.lock. Only validated, bounded calculator input may enter it."""

    def __init__(self):
        self._regular = deque()
        self._urgent = deque()
        self._urgent_streak = 0

    def add(self, expression, *, urgent):
        if (len(self._regular) + len(self._urgent) >= 8 or
                expression in self._regular or expression in self._urgent):
            return False
        (self._urgent if urgent else self._regular).append(expression)
        return True

    def _lane(self):
        if self._urgent and (not self._regular or self._urgent_streak < 2):
            return self._urgent
        return self._regular

    def next(self):
        lane = self._lane()
        return lane[0] if lane else None

    def take(self):
        lane = self._lane()
        if not lane:
            return None
        if lane is self._urgent:
            self._urgent_streak = min(2, self._urgent_streak + 1)
        else:
            self._urgent_streak = 0
        return lane.popleft()

    def counts(self):
        return len(self._regular), len(self._urgent)

    def clear(self):
        changed = bool(self._regular or self._urgent)
        self._regular.clear()
        self._urgent.clear()
        self._urgent_streak = 0
        return changed
