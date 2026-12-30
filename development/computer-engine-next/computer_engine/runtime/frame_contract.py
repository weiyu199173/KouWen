"""Pure first-turn frame contract; the existing native owner remains authoritative.

This module opens no capture source, provider, socket, device or input gate.
FrameIdentity values come from the authenticated owner's actual retained frame
and verified local monotonic capture clock, not from model output or UI claims.
A successful check is a frame witness only, not permission to post an action.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from math import ceil, isfinite
from re import fullmatch
from typing import Callable, Literal


def _int(value: object, *, minimum: int = 0) -> int:
    if type(value) is not int or value < minimum:
        raise ValueError("invalid integer")
    return value


def _ref(value: object) -> str:
    if type(value) is not str or not value or len(value) > 256 or not value.isprintable():
        raise ValueError("invalid owner reference")
    return value


def _finite_number(value: object) -> bool:
    try:
        return type(value) in (int, float) and isfinite(value)
    except OverflowError:
        return False


def _positive_number(value: object) -> float:
    if not _finite_number(value) or value <= 0:
        raise ValueError("invalid positive number")
    return float(value)


@dataclass(frozen=True, slots=True)
class FrameEpoch:
    owner_generation: int
    capture_epoch: int
    scope_ref: str
    source_ref: str
    clock_ref: str

    def __post_init__(self) -> None:
        _int(self.owner_generation, minimum=1)
        _int(self.capture_epoch)
        for ref in (self.scope_ref, self.source_ref, self.clock_ref):
            _ref(ref)


@dataclass(frozen=True, slots=True)
class FrameMapping:
    """Actual source region and JPEG dimensions, never requested resolution."""
    display_ref: str
    layout_revision: int
    source_width: int
    source_height: int
    frame_width: int
    frame_height: int
    region: tuple[float, float, float, float]

    def __post_init__(self) -> None:
        _ref(self.display_ref)
        _int(self.layout_revision)
        for size in (self.source_width, self.source_height,
                     self.frame_width, self.frame_height):
            _int(size, minimum=1)
        if self.frame_width > min(self.source_width, 65535) or self.frame_height > min(self.source_height, 65535):
            raise ValueError("invalid JPEG dimensions")
        r = self.region
        if (type(r) is not tuple or len(r) != 4 or
                any(not _finite_number(v) for v in r)
                or r[2] <= 0 or r[3] <= 0):
            raise ValueError("invalid capture region")
        if not _finite_number(r[0] + r[2]) or not _finite_number(r[1] + r[3]):
            raise ValueError("invalid capture bounds")
        # The resized source must preserve aspect, allowing integer rounding.
        if abs(self.frame_width * self.source_height -
               self.frame_height * self.source_width) > self.source_width + self.source_height:
            raise ValueError("unexpected frame aspect distortion")

    def source_geometry(self) -> tuple:
        return (self.display_ref, self.source_width, self.source_height, self.region)

    def to_region(self, px: int, py: int) -> tuple[float, float]:
        """Pure mapping check, matching the native pixel-centre convention."""
        _int(px)
        _int(py)
        if px >= self.frame_width or py >= self.frame_height:
            raise ValueError("point outside actual encoded frame")
        x, y, w, h = self.region
        return (x + (px + 0.5) * (w / self.frame_width),
                y + (py + 0.5) * (h / self.frame_height))


@dataclass(frozen=True, slots=True)
class FrameIdentity:
    owner_generation: int
    capture_epoch: int
    scope_ref: str
    source_ref: str
    clock_ref: str
    frame_seq: int
    captured_ns: int
    mapping: FrameMapping
    content_sha256: str

    def __post_init__(self) -> None:
        self.epoch
        _int(self.frame_seq, minimum=1)
        _int(self.captured_ns)
        if type(self.mapping) is not FrameMapping:
            raise ValueError("valid owner mapping required")
        if type(self.content_sha256) is not str or fullmatch(r"[0-9a-f]{64}", self.content_sha256) is None:
            raise ValueError("invalid owner frame digest")

    @property
    def epoch(self) -> FrameEpoch:
        return FrameEpoch(self.owner_generation, self.capture_epoch, self.scope_ref,
                          self.source_ref, self.clock_ref)


@dataclass(frozen=True, slots=True)
class FrameCheck:
    ok: bool
    reason: str


class FrameMailbox:
    """One latest frame reference, bounded metadata history, no pixel copies.

    Native capture Hold/loss, owner or scope changes retire this mailbox; create
    a new mailbox for the next authenticated generation. Do not resume a
    retired mailbox or infer capture time from receipt time.
    Methods run serially in the owner's existing event lane.
    """
    def __init__(self, epoch: FrameEpoch, *, max_references: int = 16):
        if type(epoch) is not FrameEpoch:
            raise ValueError("valid owner epoch required")
        _int(max_references, minimum=1)
        if max_references > 16:
            raise ValueError("reference history exceeds pinned native mapping retention")
        self.epoch = epoch
        self._history: deque[FrameIdentity] = deque(maxlen=max_references)
        self._received_ns: int | None = None
        self._retired = False

    @property
    def latest(self) -> FrameIdentity | None:
        return self._history[-1] if self._history else None

    def retire(self) -> None:
        self._retired = True
        self._history.clear()
        self._received_ns = None

    def publish(self, identity: FrameIdentity, *, received_ns: int,
                now_clock_ref: str) -> bool:
        """Record only the owner's real, already accepted frame receipt."""
        _int(received_ns)
        if (self._retired or type(identity) is not FrameIdentity
                or identity.epoch != self.epoch or now_clock_ref != self.epoch.clock_ref
                or identity.captured_ns > received_ns):
            return False
        old = self.latest
        if old is not None:
            if identity.frame_seq < old.frame_seq:
                return False
            if identity.frame_seq == old.frame_seq:
                if identity != old:
                    self.retire()  # one sequence cannot identify two different frames
                return False
            if (identity.captured_ns < old.captured_ns or self._received_ns is None
                    or received_ns < self._received_ns
                    or identity.mapping.layout_revision < old.mapping.layout_revision):
                self.retire()
                return False
            # A resize, scope geometry or display change needs a new real layout
            # revision; an encoder resolution change may leave the layout alone.
            if (identity.mapping.source_geometry() != old.mapping.source_geometry()
                    and identity.mapping.layout_revision <= old.mapping.layout_revision):
                self.retire()
                return False
            # Never revive an older proposal if geometry changes and later returns.
            if identity.mapping != old.mapping:
                self._history.clear()
        self._history.append(identity)
        self._received_ns = received_ns
        return True

    def validate_for_proposal(
        self, identity: FrameIdentity, *, now_ns: int, now_clock_ref: str,
        max_age_ns: int, target_current: Callable[[FrameIdentity, FrameIdentity], bool] | None,
        max_proposal_age_ns: int | None = None,
        pinned_source_current=None,
    ) -> FrameCheck:
        """Check provenance and freshness; require original owner target witness.

        The synchronous witness must independently confirm the exact retained
        native mapping and current target/focus/scope/generation; changed pixels
        cannot be accepted on a model assertion. The original gate/Stop and
        last-moment native validation must still run. Ages are explicit limits
        supplied by that owner, in the same verified capture clock domain.
        """
        _int(now_ns)
        _int(max_age_ns, minimum=1)
        limit = max_age_ns if max_proposal_age_ns is None else _int(max_proposal_age_ns, minimum=1)
        if self._retired:
            return FrameCheck(False, "retired")
        if now_clock_ref != self.epoch.clock_ref:
            return FrameCheck(False, "clock_mismatch")
        if type(identity) is not FrameIdentity or identity.epoch != self.epoch:
            return FrameCheck(False, "epoch_mismatch")
        latest = self.latest
        if latest is None:
            return FrameCheck(False, "no_frame")
        if identity.mapping != latest.mapping:
            return FrameCheck(False, "mapping_changed")
        if identity not in self._history:
            try:pinned=callable(pinned_source_current) and pinned_source_current(identity,latest) is True
            except Exception:pinned=False
            if not pinned:return FrameCheck(False,"unretained_frame")
        if (self._received_ns is None or now_ns < self._received_ns
                or latest.captured_ns > now_ns or identity.captured_ns > now_ns):
            return FrameCheck(False, "clock_mismatch")
        if now_ns - latest.captured_ns > max_age_ns:
            return FrameCheck(False, "latest_expired")
        if now_ns - identity.captured_ns > limit:
            return FrameCheck(False, "proposal_expired")
        if not callable(target_current):
            return FrameCheck(False, "owner_witness_missing")
        try:
            current = target_current(identity, latest) is True
        except Exception:
            return FrameCheck(False, "owner_witness_failed")
        if self._retired or self.latest is not latest:
            return FrameCheck(False, "changed_during_witness")
        if not current:
            return FrameCheck(False, "target_unverified")
        return FrameCheck(True, "frame_verified")


@dataclass(frozen=True, slots=True)
class CaptureTicket:
    epoch: FrameEpoch
    frame_seq: int
    captured_ns: int

    def __post_init__(self) -> None:
        if type(self.epoch) is not FrameEpoch:
            raise ValueError("valid owner epoch required")
        _int(self.frame_seq, minimum=1)
        _int(self.captured_ns)


class LatestOnlySlot:
    """At most one in-flight capture job and one replaceable latest pending ticket.

    Tickets carry no image bytes. The owner holds its existing frame buffer.
    Never block Stop on this slot; retire rejects all late completions.
    A completed job can publish its still-fresh result even with a newer pending
    ticket, avoiding starvation on a slower encoder. FrameMailbox rejects stale
    or out-of-order publication. The caller independently checks actual age.
    """
    def __init__(self, epoch: FrameEpoch):
        if type(epoch) is not FrameEpoch:
            raise ValueError("valid owner epoch required")
        self.epoch = epoch
        self._pending: CaptureTicket | None = None
        self._active: CaptureTicket | None = None
        self._last_seq = 0
        self._last_captured_ns = -1
        self._retired = False

    @property
    def pending(self) -> bool:
        return self._pending is not None

    @property
    def in_flight(self) -> bool:
        return self._active is not None

    def offer(self, ticket: CaptureTicket) -> bool:
        if (self._retired or type(ticket) is not CaptureTicket or ticket.epoch != self.epoch
                or ticket.frame_seq <= self._last_seq or ticket.captured_ns < self._last_captured_ns):
            return False
        self._last_seq = ticket.frame_seq
        self._last_captured_ns = ticket.captured_ns
        self._pending = ticket  # newest replaces pending; never queues old work
        return True

    def take(self) -> CaptureTicket | None:
        if self._retired or self._active is not None or self._pending is None:
            return None
        self._active, self._pending = self._pending, None
        return self._active

    def complete(self, ticket: CaptureTicket) -> bool:
        if self._retired or self._active is None or ticket is not self._active:
            return False
        self._active = None
        return True

    def retire(self) -> None:
        self._retired = True
        self._pending = self._active = None


@dataclass(frozen=True, slots=True)
class ResizeAdvice:
    requested_cap: int
    expected_dimensions: tuple[int, int] | None


def resize_advice(source_width: int, source_height: int, width_cap: int,
                  *, backend: Literal["integer_box", "unknown"]) -> ResizeAdvice:
    """Expected dimensions for the pinned Linux integer box encoder only.

    Other backends must report actual dimensions, not inherit a Linux guess.
    An actual FrameMapping always comes from the owner's real encoder receipt.
    """
    _int(source_width, minimum=1)
    _int(source_height, minimum=1)
    _int(width_cap, minimum=1)
    cap = min(width_cap, source_width)
    if backend == "unknown":
        return ResizeAdvice(cap, None)
    if backend != "integer_box":
        raise ValueError("unknown resize backend")
    factor = (source_width + cap - 1) // cap
    dims = (source_width // factor, source_height // factor)
    if min(dims) < 1:
        raise ValueError("cap would erase a frame dimension")
    return ResizeAdvice(cap, dims)


@dataclass(frozen=True, slots=True)
class CaptureAdvice:
    enabled: bool
    fps: float
    interval_ns: int | None
    resize: ResizeAdvice | None
    detail_requested: bool
    overloaded: bool


@dataclass(frozen=True, slots=True)
class CapturePacing:
    """Advisory limits only, never an input authorization or OS capture switch.

    Defaults preserve the pinned 1 fps idle / 4 fps active native cadence.
    Faster burst rates are explicit experimental config, not product claims.
    """
    idle_fps: float = 1.0
    quiet_fps: float = 2.0
    active_fps: float = 4.0
    burst_fps: float = 4.0
    light_cap: int = 1280
    detail_cap: int = 1920
    encode_fraction: float = 0.65

    def __post_init__(self) -> None:
        for f in (self.idle_fps, self.quiet_fps, self.active_fps, self.burst_fps, self.encode_fraction):
            _positive_number(f)
        if not self.idle_fps <= self.quiet_fps <= self.active_fps <= self.burst_fps:
            raise ValueError("bad frame rate order")
        if self.encode_fraction > 1.0 or not isfinite(1_000_000_000 / self.idle_fps):
            raise ValueError("bad encoding budget")
        _int(self.light_cap, minimum=1)
        _int(self.detail_cap, minimum=self.light_cap)

    def advise(self, *, demand: Literal["idle", "preparing", "acting", "settling"],
               capture_allowed: bool, screen_changed: bool, needs_fresh_frame: bool,
               requires_detail: bool, encode_ns: int, pending: bool,
               source_width: int, source_height: int,
               backend: Literal["integer_box", "unknown"]) -> CaptureAdvice:
        if demand not in ("idle", "preparing", "acting", "settling"):
            raise ValueError("bad capture demand")
        if any(type(b) is not bool for b in (capture_allowed, screen_changed,
                   needs_fresh_frame, requires_detail, pending)):
            raise ValueError("bad capture state")
        _int(encode_ns)
        if not capture_allowed:
            return CaptureAdvice(False, 0.0, None, None, requires_detail, False)
        if screen_changed and demand != "idle":
            fps = self.burst_fps
        elif needs_fresh_frame or demand in ("preparing", "settling"):
            fps = self.active_fps
        elif demand == "acting":
            fps = self.quiet_fps
        else:
            fps = self.idle_fps
        overloaded = pending or bool(encode_ns and encode_ns * fps > self.encode_fraction * 1_000_000_000)
        if pending:
            fps = min(fps, self.idle_fps)
        if encode_ns:
            fps = min(fps, self.encode_fraction * 1_000_000_000 / encode_ns)
        # Do not silently downgrade a necessary detail view under load. Reduce
        # cadence and let the owner explicitly request/reverify any new mapping.
        r = resize_advice(source_width, source_height, self.detail_cap if requires_detail else self.light_cap,
                          backend=backend)
        interval = 1_000_000_000 / fps
        if not isfinite(interval):
            raise ValueError("capture interval outside representable range")
        return CaptureAdvice(True, fps, ceil(interval), r, requires_detail, overloaded)
