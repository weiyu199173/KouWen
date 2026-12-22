"""Local result descriptions; neither a new target nor permission to continue."""
from dataclasses import dataclass


# Only the closed code goes into an opted-in profile. No window ID, pixels,
# expected text or model explanation is saved or shown here.
_SUBMITTED = "已向本机输入系统提交操作，应用结果未核实。"
_CHECK = "本次已停止，不会重发。请先核实原窗口中的实际结果，未核实前不要重复操作。"
READBACK_NOTICES = {
    "pending_previous_input": "此委托还有未核实的旧动作，未投递新输入；请先核对原应用，勿重发。",
    "readback_focus_changed": _SUBMITTED + "前后两次观察的焦点指向不同窗口。这不能证明是操作打开的对话框，也不能证明是人为切窗。" + _CHECK,
    "readback_geometry_changed": _SUBMITTED + "前后两次观察的桌面尺寸不同，无法归属结果。" + _CHECK,
    "readback_focus_unbound": _SUBMITTED + "至少一次未能确定焦点窗口，不能断言发生了切窗。" + _CHECK,
    "readback_target_changed": _SUBMITTED + "原窗口所属进程或显示目标的本机见证已变，不能把新画面当作原操作的结果。" + _CHECK,
    "readback_scope_unbound": _SUBMITTED + "缺少有效的本机目标归属见证，不能核实结果。" + _CHECK,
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


@dataclass(frozen=True, slots=True)
class TargetScope:
    """Local samples, not a lease or proof against IDs reused between samples."""
    owner: int
    display: int
    width: int  # logical display geometry; Frame dimensions describe the pixels
    height: int
    generation: int | None = None  # process generation, only when supplied by the adapter


def valid_target_scope(scope):
    return (type(scope) is TargetScope
            and all(type(n) is int and n > 0 for n in (scope.owner, scope.width, scope.height))
            and type(scope.display) is int and scope.display >= 0
            and (scope.generation is None
                 or type(scope.generation) is int and scope.generation > 0))


def scope_issue(before, after, *, required=False):
    """Compare local samples, never granting observation or input on a new target."""
    # A missing field is malformed, not the explicit legacy value None.
    missing = object()
    left = getattr(before, "target_scope", missing)
    right = getattr(after, "target_scope", missing)
    # Both absent is only the older X11/fixture focus + pixel geometry check.
    # Neither losing nor gaining a witness can bridge two different scopes.
    if required or left is not None or right is not None:
        if not valid_target_scope(left) or not valid_target_scope(right):
            return "readback_scope_unbound"
        if any(type(n) is not int or n <= 0 for n in
               (before.width, before.height, after.width, after.height)):
            return "readback_scope_unbound"
        if (left.generation is None) != (right.generation is None):
            return "readback_scope_unbound"
        if (left.owner, left.display, left.generation) != (right.owner, right.display, right.generation):
            return "readback_target_changed"
        if (left.width, left.height) != (right.width, right.height):
            return "readback_geometry_changed"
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
