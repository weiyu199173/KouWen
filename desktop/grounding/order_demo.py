"""Stateless hit testing for the built-in order demo. No command capability."""
from desktop.grounding.controls import candidates


def _fraction(value):
    if type(value) not in (int, float) or not 0 <= value <= 1:
        raise ValueError("invalid fraction")
    return value


def match_demo(data):
    if type(data) is not dict or set(data) != {"layout", "x", "y", "rows"}:
        raise ValueError("invalid demo payload")
    if type(data["layout"]) is not int or not 0 < data["layout"] < 2**53:
        raise ValueError("invalid layout")
    rows = data["rows"]
    if type(rows) is not list or not 1 <= len(rows) <= 8:
        raise ValueError("invalid rows")
    controls, seen = [], set()
    for row in rows:
        if type(row) is not list or len(row) != 5:
            raise ValueError("invalid rectangle")
        key = row[0]
        if type(key) is not int or not 1 <= key <= 8 or key in seen:
            raise ValueError("invalid row id")
        seen.add(key)
        left, top, right, bottom = map(_fraction, row[1:])
        if left >= right or top >= bottom:
            raise ValueError("empty rectangle")
        controls.append(dict(id=key, visible=True, bounds=[left, top, right, bottom]))
    ids = candidates(controls, _fraction(data["x"]), _fraction(data["y"]))
    return {"layout": data["layout"], "ids": ids}
