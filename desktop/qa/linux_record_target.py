"""Fail-closed X routing evidence for the owned, private records fixture only."""


class RecordRouteLost(RuntimeError):
    """Raised before the fixture receives a save click."""


def _block():
    return RecordRouteLost("record routing not verified; no SAVE input sent")


def _id(window):
    return getattr(window, "id", None)


def record_top_levels(server):
    root = server.screen().root
    return {_id(window) for window in root.query_tree().children}


def _owner_at(root, box):
    x, y, right, bottom = box
    hit = root.translate_coords(root, (x + right) // 2, (y + bottom) // 2)
    return _id(hit.child) if hit.same_screen else None


def bind_launched_record(server, before_launch, boxes):
    """Bind a newly mapped root child at each expected fixture anchor."""
    root = server.screen().root
    try:
        owners = {_owner_at(root, box) for box in boxes}
    except Exception:
        raise _block() from None
    if len(owners) != 1:
        raise _block()
    owner, = owners
    if owner is None or owner in before_launch:
        raise _block()
    return owner


def record_input_focus(server, owner):
    """Evidence that the focused input window descends from the bound root child."""
    root_id = _id(server.screen().root)
    try:
        window = server.get_input_focus().focus
        focus = _id(window)
        visited = set()
        # The private fixture has a small, bounded Tk window hierarchy.
        for _ in range(8):
            xid = _id(window)
            if xid is None or xid == root_id or xid in visited:
                break
            if xid == owner:
                return focus
            visited.add(xid)
            window = window.query_tree().parent
    except Exception:
        raise _block() from None
    raise _block()


def guarded_record_save(server, owner, input_focus, boxes, *, still_running, click):
    """Check button routing plus original focus after the slow OCR preconditions."""
    root = server.screen().root
    try:
        same_window = all(_owner_at(root, box) == owner for box in boxes)
        same_focus = record_input_focus(server, owner) == input_focus
        alive = still_running()
    except Exception:
        raise _block() from None
    if not same_window or not same_focus or not alive:
        raise _block()
    # Only private fixture use; X11 does not give us an atomic check-and-click here.
    return click()
