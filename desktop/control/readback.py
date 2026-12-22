"""Local result descriptions; neither a new target nor permission to continue."""
# Only the closed code goes into an opted-in profile. No window ID, pixels,
# expected text or model explanation is saved or shown here.
_SUBMITTED = "已向本机输入系统提交操作，应用结果未核实。"
_CHECK = "本次已停止，不会重发。请先核实原窗口中的实际结果，未核实前不要重复操作。"
READBACK_NOTICES = {
    "readback_focus_changed": _SUBMITTED + "前后两次观察的焦点指向不同窗口。这不能证明是操作打开的对话框，也不能证明是人为切窗。" + _CHECK,
    "readback_geometry_changed": _SUBMITTED + "前后两次观察的桌面尺寸不同，无法归属结果。" + _CHECK,
    "readback_focus_unbound": _SUBMITTED + "至少一次未能确定焦点窗口，不能断言发生了切窗。" + _CHECK,
    "readback_unavailable": _SUBMITTED + "没有可用的新画面，结果未知。" + _CHECK,
}


# Timing rule adapted from walidboulanouar/freefall@67d3757,
# src/freefall/capture/ring.py:shows_after (MIT, Copyright (c) 2026 Freefall contributors).
# Unlike its network compatibility path, host arrival order is NEVER capture evidence.
HOST_MONOTONIC = "host-monotonic"


def shows_after_dispatch(frame, dispatched_by, observed_at):
    captured = getattr(frame, "captured", None)
    return (getattr(frame, "clock_domain", None) == HOST_MONOTONIC
            and type(captured) in (int, float) and type(dispatched_by) in (int, float)
            and type(observed_at) in (int, float)
            and float("-inf") < dispatched_by < captured <= observed_at < float("inf"))


def scope_issue(before, after):
    # None and PointerRoot (0 and 1) are not window identities. Bound focus
    # IDs are hints from two samples, not proof of causation or a foreground lease.
    if any(type(xid) is not int or not 1 < xid <= 0xffffffff
           for xid in (before.focus, after.focus)):
        return "readback_focus_unbound"
    if before.focus != after.focus:
        return "readback_focus_changed"
    if (before.width, before.height) != (after.width, after.height):
        return "readback_geometry_changed"
    return None
