"""Host review of a fixed synthetic picture; no network client or action path."""
from base64 import b64encode
from collections.abc import Callable
from dataclasses import dataclass, field
import re
from secrets import token_hex
from struct import pack
import threading
from time import monotonic
from zlib import compress, crc32

from desktop.grounding.vision_decision import DecisionGate, PNG, Stamp, SyntheticFixture

SAMPLES = ("left", "right", "empty")
CANDIDATES = ("left", "right")
PROMPT = (
    '看图：左右两个深色方框中，哪一个里面有金色圆点？如果看不到圆点或无法判断，请等待。'
    '只回答 JSON。找到时：{"kind":"candidate","candidate":"left 或 right（只取一个）","reason":"visible"}。'
    '等待时：{"kind":"wait","candidate":null,"reason":"not_visible、ambiguous 或 unreadable（只取一个）"}。'
)


def _sample_png(sample):
    width, height = 320, 112
    dark, background, gold = (25, 31, 48), (238, 239, 243), (255, 197, 44)
    mark = {"left": 86, "right": 234}.get(sample)
    rows = bytearray()
    for y in range(height):
        rows.append(0)
        for x in range(width):
            color = (dark if (20 <= y < 92 and (24 <= x < 148 or 172 <= x < 296))
                     else background)
            rows.extend(gold if mark is not None and (x-mark)**2+(y-56)**2<=20**2 else color)

    def chunk(kind, data):
        return pack(">I", len(data)) + kind + data + pack(">I", crc32(kind + data))

    return (PNG + chunk(b"IHDR", pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", compress(rows)) + chunk(b"IEND", b""))


@dataclass(frozen=True, slots=True)
class VisionProvider:
    """Trusted configured injection; never built from a browser request.

    complete(take, deadline) calls take() once immediately before submission.
    None from take means nothing may be submitted. It must not retry, use
    tools/history, or return until its one client transport has drained.
    Return only bounded bytes of a complete assistant result (not wire errors,
    deltas, tool calls or partial content); None means no usable result.
    deadline is local monotonic seconds, not evidence of remote cancellation.
    """
    destination: str
    complete: Callable[[Callable[[], bytes | None], float], bytes | None] = field(repr=False)

    def __post_init__(self):
        if (type(self.destination) is not str or not 1 <= len(self.destination) <= 80
                or not self.destination.strip() or not self.destination.isprintable()
                or not callable(self.complete)):
            raise ValueError("invalid trusted vision provider")


@dataclass(slots=True)
class _Review:
    token: str
    stamp: Stamp
    owner: object = field(repr=False)
    expires: float
    allowed: bool = False
    taken: bool = False


class VisionReview:
    def __init__(self, lock, provider, owner, available, *, clock=monotonic):
        self._lock, self._provider, self._owner, self._available = lock, provider, owner, available
        self._clock = clock
        self._png = {sample: _sample_png(sample) for sample in SAMPLES}
        self._turn = 0
        self._review = self._worker = None
        self._status = "idle"
        self._gate = DecisionGate(lock, self._current_stamp, synthetic_lookup=self._lookup,
                                  enabled=True, clock=clock)

    def _current_stamp(self):
        r = self._review
        return r.stamp if r and self._available() and r.owner is self._owner() else None

    def _lookup(self, stamp):
        r = self._review
        if r is None or stamp != r.stamp or not r.allowed:
            return None
        return SyntheticFixture(stamp, self._png[stamp.source], PROMPT, CANDIDATES), lambda: r.allowed

    @property
    def busy(self):
        with self._lock:
            return self._worker is not None

    def _prune_locked(self):
        r = self._review
        if r and (self._clock() >= r.expires or self._current_stamp() is None):
            self.withdraw()

    def withdraw(self, token=None):
        with self._lock:
            r = self._review
            if r is None or (token is not None and token != r.token):
                return False
            r.allowed = False
            self._review = None
            self._gate.view()  # clears a prepared message/result immediately, holds taken transport
            self._status = "withdrawn_unknown" if r.taken else "withdrawn_unsent"
            return True

    def command(self, payload):
        kind = payload.get("kind")
        with self._lock:
            self._prune_locked()
            if kind == "vision_prepare":
                sample = payload.get("sample")
                if (set(payload) != {"kind", "sample"} or type(sample) is not str or sample not in SAMPLES
                        or self._worker is not None or not self._available()):
                    return False
                self.withdraw()
                self._turn += 1
                self._review = _Review(token_hex(12), Stamp(sample, 1, self._turn), self._owner(),
                                       self._clock() + 30)
                self._status = "review"
                return True
            token = payload.get("offerId")
            if (set(payload) != {"kind", "offerId"} or type(token) is not str
                    or re.fullmatch("[0-9a-f]{24}", token) is None):
                return False
            if kind == "vision_withdraw":
                return self.withdraw(token)
            r = self._review
            if (kind != "vision_confirm" or self._status != "review" or self._worker is not None
                    or r is None or token != r.token):
                return False
            r.allowed = True
            grant = self._gate.authorize(r.stamp)
            if grant is None:
                self.withdraw(token)
                return False
            r.expires = grant.deadline
            self._status = "waiting"
            self._worker = threading.Thread(target=self._complete, args=(r, grant), daemon=True,
                                            name="xukong-vision-review")
            try:
                self._worker.start()
            except RuntimeError:
                self.withdraw(token)
                self._worker = None
                return False
            return True

    def _complete(self, r, grant):
        ticket = None
        result = None
        try:
            ticket = self._gate.admit(grant)
            if ticket is None:
                return

            def take():
                with self._lock:
                    self._prune_locked()
                    payload = self._gate.take_message(ticket)
                    if payload is not None:
                        r.taken = True
                    return payload

            result = self._provider.complete(take, grant.deadline)
        except Exception:
            pass  # No provider, wire, or request contents in error/status projection.
        finally:
            with self._lock:
                # An adapter that never called take has an unconsumed ticket.
                if ticket is not None and r.taken:
                    shown = self._gate.settle(ticket, r.stamp, result) is True
                else:
                    self._gate.withdraw(grant)
                    shown = False
                self._worker = None
                self._prune_locked()
                if self._review is r:
                    self._status = "result" if shown else ("unknown" if r.taken else "not_sent")

    def project(self):
        with self._lock:
            self._prune_locked()
            r = self._review
            status = self._status
            state = {"status": status, "ready": self._available() and self._worker is None,
                     "busy": self._worker is not None}
            if r and status in ("review", "waiting", "result", "unknown"):
                state["offerId"] = r.token
            if r and status == "review":
                state.update(destination=self._provider.destination, prompt=PROMPT,
                             png="data:image/png;base64,"+b64encode(self._png[r.stamp.source]).decode("ascii"))
            if status == "result":
                result = self._gate.view()
                if result is None:
                    self.withdraw()
                    return self.project()
                state["decision"] = {"kind": "candidate" if result.candidate is not None else "wait",
                                     "candidate": result.candidate, "reason": result.reason}
            return state
