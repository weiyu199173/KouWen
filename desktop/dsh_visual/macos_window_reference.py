"""Pure metadata contract for a future *separately authorised* Mac window look.

No ScreenCaptureKit/Quartz/AppKit call, capture requester, input geometry,
media, or permission. The existing whole-display Scope/ReferenceWindow
cannot authorise desktop-independent (potentially obscured) window pixels.
The caller would have to obtain a separate, real scoped native observation.
This module only checks supplied metadata for consistency, never its authority.
"""
from dataclasses import dataclass, field
from fractions import Fraction
import math

from .native import Surface
from .reference_evidence import Bounds, Origin, ReferenceWindow


@dataclass(frozen=True, slots=True)
class WindowRecord:
    """Already sampled, normalised native metadata; not live OS identity proof."""
    window: int
    owner: int
    layer: int
    on_screen: bool
    rect: tuple  # x, y, width, height in native logical points


@dataclass(frozen=True, slots=True, eq=False, repr=False)
class WindowMetadata:
    origin: Origin
    span: Bounds
    surface: Surface
    display_rect: tuple
    quartz: WindowRecord
    # Every SCK candidate with the target number from ONE actual enumeration.
    # An empty or ambiguous selection is never replaced by a display or PID.
    shareable: tuple
    filter_kind: str
    content_rect: tuple
    point_pixel_scale: int | float


@dataclass(frozen=True, slots=True, eq=False, repr=False)
class WindowLocalGeometry:
    """A window-local size relation only: no pixels, desktop origin, or Frame."""
    origin: Origin = field(repr=False)
    logical_size: tuple[Fraction, Fraction]
    pixel_size: tuple[int, int]
    point_pixel_scale: Fraction
    support: Bounds = field(repr=False)


def _number(value):
    # Inputs must have been normalised at the native boundary. No strings,
    # Boolean aliases, NaN, guessed rounding or system API calls here.
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("unknown native point geometry")
    return Fraction(value)


def _rect(value):
    if type(value) is not tuple or len(value) != 4:
        raise ValueError("unknown native rectangle")
    x, y, w, h = map(_number, value)
    if w <= 0 or h <= 0:
        raise ValueError("empty native rectangle")
    return x, y, w, h


def _surface(value):
    if type(value) is not Surface:
        raise ValueError("missing original display witness")
    value.witness()
    if not value.generation or not value.display:
        raise ValueError("missing original generation")


def _window(record, target):
    if (type(record) is not WindowRecord
            or type(record.window) is not int or record.window != target.focus
            or type(record.owner) is not int or record.owner != target.owner
            or type(record.layer) is not int or record.layer != 0
            or record.on_screen is not True):
        raise ValueError("window metadata disagrees with original foreground")
    return _rect(record.rect)


def _sample(sample, origin):
    if type(sample) is not WindowMetadata or sample.origin is not origin:
        raise ValueError("window observation belongs to another incarnation")
    target = origin.surface
    _surface(sample.surface)
    if sample.surface != target:
        raise ValueError("original display or process generation changed")
    # This initial slice knows only the existing single MAIN display.
    display = _rect(sample.display_rect)
    if display != (0, 0, target.width, target.height):
        raise ValueError("unknown display origin or extent")
    window = _window(sample.quartz, target)
    if type(sample.shareable) is not tuple or len(sample.shareable) != 1:
        raise ValueError("no unique ScreenCaptureKit window")
    if _window(sample.shareable[0], target) != window:
        raise ValueError("native window rectangles disagree")
    x, y, w, h = window
    if x < 0 or y < 0 or x+w > target.width or y+h > target.height:
        raise ValueError("window extends beyond original known display")
    if type(sample.filter_kind) is not str or sample.filter_kind != "desktopIndependentWindow":
        raise ValueError("not single-window filter metadata")
    content = _rect(sample.content_rect)
    if content[2:] != (w, h) or content[:2] not in ((x, y), (0, 0)):
        raise ValueError("unknown filter content extent or origin")
    # Content rect location is checked for consistency, NEVER interpreted as
    # a desktop origin. The acquisition/ABI must later establish that meaning.
    scale = _number(sample.point_pixel_scale)
    if scale <= 0:
        raise ValueError("unknown point-to-pixel scale")
    return window, content, scale


def check_window_geometry(reference, before, support, after, raster_size):
    """Return local geometry of mutually consistent metadata, or None.

    The three time intervals are already supplied by the source: before,
    one-shot acquisition support, after. Missing/unknown completion cannot
    become evidence. No call into the ReferenceWindow's Host live callback,
    no frame/pointer insertion, no reuse as current acquisition authority.
    A caller would still need a current exact single-window grant and
    unambiguous *actual* native source and raster evidence.
    """
    if type(reference) is not ReferenceWindow:
        return None
    try:
        with reference.lock:
            if reference.closed or type(reference.origin) is not Origin:
                return None
            origin = reference.origin
            _surface(origin.surface)
            if type(before) is not WindowMetadata or type(after) is not WindowMetadata:
                return None
            # Reuse the original local source bounds validation; this is not
            # the separate private-page/Host permission check.
            if not all(reference._valid(x) for x in (before.span, support, after.span)):
                return None
            if not before.span.hi < support.lo <= support.hi < after.span.lo:
                return None
            left, right = _sample(before, origin), _sample(after, origin)
            if left != right:
                return None  # movement, extent, filter origin, or scale drift
            if (type(raster_size) is not tuple or len(raster_size) != 2
                    or any(type(n) is not int or n <= 0 for n in raster_size)
                    or raster_size[0]*raster_size[1] > 16_000_000):
                return None
            _, content, scale = left
            logical = content[2:]
            if tuple(n*scale for n in logical) != raster_size:
                return None  # no guessed aspect ratio/rounding/letterboxing
            return WindowLocalGeometry(origin, logical, raster_size, scale, support)
    except (AttributeError, ValueError, TypeError, OverflowError):
        return None
