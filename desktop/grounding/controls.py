"""Read-only control candidates. No clicks, no storage, no ambiguity collapsed."""
from math import isfinite
from numbers import Real


def candidates(controls, x, y, *, frame=None):
    """Return the ids of visible controls that contain the point (x, y).

    x and y are normalized fractions of the captured frame, as produced by the
    observation page. Every control carries id, role, name, bounds and visible,
    where bounds is [left, top, right, bottom]. With frame=(width, height) the
    bounds are frame pixels; without it the bounds share the normalized space of
    the point. Matches keep input order and both edges count as inside, so equal
    names, overlapping controls and shared borders return every candidate
    instead of a guess. IDs must be integers or nonblank strings. Invalid entries are skipped.
    """
    px, py = _point(x, y, frame)
    hits = []
    for control in controls:
        if not isinstance(control, dict) or control.get("visible") is not True:
            continue
        cid = control.get("id")
        if type(cid) not in (int, str) or (isinstance(cid, str) and not cid.strip()):
            continue
        bounds = _bounds(control)
        if bounds is None:
            continue
        if bounds[0] <= px <= bounds[2] and bounds[1] <= py <= bounds[3]:
            hits.append(cid)
    return hits


def _point(x, y, frame):
    if frame is not None:
        width, height = _size(frame)
    else:
        width = height = 1
    return _fraction(x, "x") * width, _fraction(y, "y") * height


def _size(frame):
    if not isinstance(frame, (list, tuple)) or len(frame) != 2:
        raise ValueError("frame 必须是 (宽, 高)")
    width, height = (_positive(frame[0], "宽"), _positive(frame[1], "高"))
    return width, height


def _fraction(value, name):
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError(name + " 必须是数字")
    if not isfinite(value) or not 0 <= value <= 1:
        raise ValueError(name + " 必须是 [0, 1] 内的有限归一化值")
    return float(value)


def _positive(value, name):
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError(name + " 必须是数字")
    if not isfinite(value) or value <= 0:
        raise ValueError(name + " 必须是正数")
    return float(value)


def _bounds(control):
    try:
        bounds = control["bounds"]
    except (TypeError, KeyError, IndexError):
        return None
    if not isinstance(bounds, (list, tuple)) or len(bounds) != 4:
        return None
    edges = []
    for edge in bounds:
        if isinstance(edge, bool) or not isinstance(edge, Real) or not isfinite(edge):
            return None
        edges.append(float(edge))
    left, top, right, bottom = edges
    if right < left or bottom < top:
        return None
    return edges
