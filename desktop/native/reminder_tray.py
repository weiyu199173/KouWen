"""Resident, generic notification requests; no delivery or acknowledgment state."""
from collections import deque


class ReminderTray:
    def __init__(self, tray, available):
        self.tray = tray
        self.available = available
        self._recent = deque(maxlen=512)
        self._show_after = 0.0

    def poll(self, occurrences, *, now=None):
        """Deduplicate by reminder and due time, not by reminder ID alone."""
        import time
        now = time.monotonic() if now is None else now
        if not occurrences or now < self._show_after:
            return
        keys = {
            key for key in occurrences
            if type(key) is tuple and len(key) == 2
            and all(type(value) is int and value > 0 for value in key)
        }
        fresh = tuple(sorted(keys - set(self._recent)))
        if not fresh:
            return
        try:
            if not self.available():
                return
            if not self.tray.isVisible():
                self.tray.show()
            if not self.tray.isVisible() or not self.tray.supportsMessages():
                return
        except RuntimeError:
            return
        # Do not keep reopening a native notification suppressed by OS
        # settings. No reminder body, notification content ID or DB write.
        self._recent.extend(fresh)
        self._show_after = now + 6
        try:
            self.tray.showMessage("虚空叩问", "有到点提醒，点击打开虚空叩问查看。")
        except RuntimeError:
            pass
