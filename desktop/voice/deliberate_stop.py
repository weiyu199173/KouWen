"""Dormant local policy for one deliberately armed, task-scoped voice Stop.

Neither opens a microphone nor stops a task. Only a trusted future local input
adapter may mint a grant. Arbitrary dialogue text and passive wake are not
trusted inputs. Even a valid grant+final is not proof of speaker or liveness.
"""
from dataclasses import dataclass
import re
import threading
import time

WINDOW_S = 5.0
STOP_PHRASES = frozenset(("停止", "现在停止", "立即停止", "暂停", "停下", "停止任务", "马上停下"))
_TASK_ID = re.compile(r"[0-9a-f]{24}", re.ASCII)


def _task_id(value):
    return type(value) is str and len(value) == 24 and _TASK_ID.fullmatch(value) is not None


def _time(value):
    # Also rejects NaN/inf, bool and arbitrary objects; no cross-domain conversion.
    return type(value) in (int, float) and 0 <= value <= 1e12


def _stop_phrase(text):
    if type(text) is not str or not 0 < len(text) <= 8:
        return False
    # At most one sentence-ending mark. A question, quote, extra context,
    # any whitespace/control, or another clause must never become an action.
    if text[-1] in "。！!":
        text = text[:-1]
    return text in STOP_PHRASES


@dataclass(frozen=True, slots=True)
class _Window:
    task_id: str
    capture_key: object
    grant: object
    audio_floor: float
    opened_at: float


class DeliberateVoiceStop:
    """One in-memory grant. Screen/UI, mic permissions and action live elsewhere."""

    def __init__(self, *, enabled=False, clock=time.monotonic):
        self._enabled = enabled is True
        self._clock = clock
        self._lock = threading.Lock()
        self._window = None

    def arm_from_visible_control(self, active_task_id, capture_key, *, audio_floor):
        """Call only after a trusted deliberate local press for an *acting* task.

        `capture_key` is the identity of this live local capture, not JSON or a
        caller-provided ID. `audio_floor` is sampled from that same capture
        clock, after clearing stale frames. Do not export the grant.
        """
        with self._lock:
            now = self._clock() if self._enabled else None
            if not (_task_id(active_task_id) and type(capture_key) is object
                    and _time(audio_floor) and audio_floor > 0 and _time(now)):
                self._window = None
                return None
            value = self._window
            if (value is not None and value.task_id == active_task_id and value.capture_key is capture_key
                    and 0 <= now-value.opened_at < WINDOW_S):
                return None  # Do not renew the still-active window by a retry.
            grant = object()
            self._window = _Window(active_task_id, capture_key, grant, audio_floor, now)
            return grant

    def revoke(self):
        """Called synchronously on a trusted lifecycle change; never waits on ASR."""
        with self._lock:
            self._window = None

    def final_task_id(self, active_task_id, capture_key, grant, text, *,
                      whole_final=False, start_s=None, end_s=None):
        """Return the exact authorized ID once, not a Stop result or action.

        Call from the trusted local capture worker with original sample times
        and the grant bound at utterance onset, never retrospectively. Caller
        must check active task/phase/capture and request stop by this exact ID
        in the same host task lock. No model text may be routed here.
        """
        with self._lock:
            pending = self._window
            if pending is None or pending.grant is not grant:
                return None  # Old/forged event cannot revoke a new lease.
            now = self._clock()
            if (not _time(now) or not 0 <= now-pending.opened_at < WINDOW_S
                    or not _task_id(active_task_id) or active_task_id != pending.task_id
                    or capture_key is not pending.capture_key):
                self._window = None
                return None
            if whole_final is not True:
                return None
            if not (_time(start_s) and _time(end_s) and pending.audio_floor < start_s < end_s
                    and end_s-pending.audio_floor < WINDOW_S):
                return None  # Backlog/missing provenance cannot become a new turn.
            self._window = None  # A fresh final ends the one-utterance grant, even when denied.
            return pending.task_id if _stop_phrase(text) else None
