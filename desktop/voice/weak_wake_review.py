"""One transient, explicitly inspected raw local hearing; never a command."""
from dataclasses import dataclass, field
import threading
import time
import unicodedata

from .kws_policy import decide_wake

REVIEW_SECONDS = 6.0
CAPTION = "仅待核对 · 整句听写可能有误或来自回放，未填入输入框、发送或执行。"


@dataclass(frozen=True, slots=True)
class RawReview:
    text: str = field(repr=False)
    caption: str = CAPTION


class WeakWakeReview:
    """No output to snapshots, transcript history, model context or logs."""

    def __init__(self, *, clock=time.monotonic):
        self._clock = clock
        self._lock = threading.Lock()
        self._lease = self._slot = self._timer = None
        self._until = 0.0

    def _clear_locked(self):
        if self._timer is not None:
            self._timer.cancel()
        self._lease = self._slot = self._timer = None
        self._until = 0.0

    def arm(self):
        """Only the separate engineering control may arm before local capture."""
        with self._lock:
            self._clear_locked()
            self._lease = object()
            return self._lease

    def capture_lease(self):
        with self._lock:
            return self._lease

    def revoke(self, lease=None):
        with self._lock:
            if lease is None or lease is self._lease:
                self._clear_locked()

    def offer(self, lease, original, acoustic):
        if (type(original) is not str or len(original)>320
                or any(unicodedata.category(c) in {"Cc","Cf","Cs","Zl","Zp"} for c in original)
                or sum(c.isalnum() for c in original)<5):
            return False
        pick = decide_wake(original,acoustic,require_acoustic=True)
        if pick is None or pick.source!="acoustic_followup":
            return False
        with self._lock:
            if lease is None or lease is not self._lease or self._slot is not None:
                return False
            self._slot = RawReview(original)  # do not normalize or slice the raw local transcript
            self._until = self._clock()+REVIEW_SECONDS
            self._timer = threading.Timer(REVIEW_SECONDS,self.revoke,args=(lease,))
            self._timer.daemon = True
            self._timer.start()
            return True

    def take_for_local_review(self):
        """Explicit inspection only. A pull consumes the capture lease."""
        with self._lock:
            if self._slot is None:
                return None
            result = self._slot if self._clock()<self._until else None
            self._clear_locked()
            return result
