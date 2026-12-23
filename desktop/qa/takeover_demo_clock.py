"""Shared monotonic timeline for the *isolated synthetic* native visual demo.

No Host, voice session, model, system input, or screen permission is represented
by these names. Both QA children sample one launcher-owned clock and stop at the
same deadline. This module is not imported by production Host or overlays.
"""
import math


def _number(value):
    return type(value) in (int,float) and math.isfinite(value) and value >= 0


def _validate(start, seconds, now):
    if not _number(start) or not _number(now) or type(seconds) is not int or not 5 <= seconds <= 45:
        raise ValueError("invalid synthetic demo clock")


def validate_window(start, seconds, now):
    """Accept only a near-future or currently live bounded fixture window."""
    _validate(start, seconds, now)
    if start > now + 8 or now >= start + seconds:
        raise ValueError("synthetic demo outside its bounded start/deadline")
    return start + seconds


def stage_at(start, seconds, now):
    """Return closed demonstration state, or None before start/after deadline.

    For 18 seconds: listening 0–3, acting 3–11, waiting 11–14,
    paused 14–16, acting 16–18. All phase boundaries scale with duration.
    Both children are stopped by the same absolute monotonic deadline.
    """
    _validate(start, seconds, now)
    elapsed = now-start
    if elapsed < 0 or elapsed >= seconds:
        return None
    at = elapsed*18/seconds
    if at < 3:
        return "listening"
    if at < 11:
        return "acting"
    if at < 14:
        return "waiting"
    if at < 16:
        return "paused"
    return "acting"
