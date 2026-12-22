"""Dormant one-capture bridge from a trusted native press to exact Host.stop.

No HTTP, normal app wiring, microphone setup or ambient wake entry point.
Only call from a visible local control with an already authorized, dedicated
Capture. The worker reads/decode/closes outside the Host task-state lock.
"""
from __future__ import annotations

import time

from .controller import Utterances
from .deliberate_stop import DeliberateVoiceStop, WINDOW_S
from .mic import Capture, MicError


class ScopedVoiceStop:
    def __init__(self, host, capture: Capture, local_decode, *, clock=time.monotonic):
        if type(capture) is not Capture or not callable(local_decode):
            raise TypeError("需要已授权的本机录音与本机识别。")
        self._host = host
        self._capture = capture
        self._decode = local_decode
        self._clock = clock
        self._gate = DeliberateVoiceStop(enabled=True, clock=clock)
        self._press = None
        self._running = False
        self._revoked = False

    def arm_from_native_control(self, visible_task_id, *, pressed_at=None):
        """Trusted deliberate press; preserve its time across delayed capture setup."""
        host = self._host
        with host.lock:
            if (self._press is not None or self._running or self._revoked or host._closing
                    or host.phase != "acting" or host.task is None or host.cancel.is_set()
                    or type(visible_task_id) is not str or host.task.id != visible_task_id):
                return False
            now = self._clock()
            when = now if pressed_at is None else pressed_at
            if (type(now) not in (int,float) or type(when) not in (int,float)
                    or not 0 <= now-when < WINDOW_S):
                return False
            self._press = (host.task, host.cancel, when)
            return True

    def _valid_locked(self):
        task, cancel, pressed_at = self._press
        host = self._host
        return (not self._revoked and not host._closing and host.phase == "acting"
                and host.task is task and host.cancel is cancel and not cancel.is_set()
                and 0 <= self._clock()-pressed_at < WINDOW_S)

    def revoke(self):
        """First revoke under the task lock, then wake the input worker."""
        with self._host.lock:
            self._revoked = True
            self._gate.revoke()
        self._capture.request_stop()  # never stop/close a device under host.lock

    def run_on_worker(self):
        """After a trusted press; return whether existing Host.stop accepted.

        Always close the dedicated capture on exit; an unconfirmed device close
        still surfaces as an error. No return value here is a stop receipt.
        """
        host = self._host
        capture = self._capture
        with host.lock:
            if self._press is None or self._running:
                return False
            self._running = True
        try:
            with host.lock:
                if not self._valid_locked():
                    return False
            scope = capture.arm_timed()
            with host.lock:
                if not self._valid_locked() or not capture.timed_scope_is_live(scope):
                    return False
                task, _, _ = self._press
                grant = self._gate.arm_from_visible_control(task.id, scope.capture_key, audio_floor=scope.floor_s)
                if grant is None:
                    return False
            recorded_start = None
            utterance = Utterances(followup=True)
            while True:
                with host.lock:
                    if not self._valid_locked() or not capture.timed_scope_is_live(scope):
                        return False
                frame = capture.read_timed(scope, timeout=.05)
                if frame is None:
                    continue
                if not frame.end_s-scope.floor_s < WINDOW_S:
                    return False
                recorded_start = (frame.support_start_s if recorded_start is None
                                  else min(recorded_start, frame.support_start_s))
                final = utterance.feed(frame.pcm)
                if final is None:
                    continue
                try:
                    text = self._decode(final)  # never interpret a partial or external transcript
                except Exception:
                    return False
                with host.lock:
                    if not self._valid_locked() or not capture.timed_scope_is_live(scope):
                        return False
                    tid = self._gate.final_task_id(
                        task.id, scope.capture_key, grant, text, whole_final=True,
                        start_s=recorded_start, end_s=frame.support_end_s,
                    )
                    return tid is not None and host.stop(tid)
        except MicError:
            return False
        finally:
            with host.lock:
                self._revoked = True
                self._gate.revoke()
            capture.close()
