"""Receipt-backed copy for the desktop shell; never authorizes or stops a task."""
from typing import NamedTuple


class StopView(NamedTuple):
    code: str
    label: str
    chip: str


def project_stop(state):
    phase = state.get("phase")
    if phase == "stopping":
        return StopView("pending", "停止中，等待回执", "停止中")
    task, r = state.get("taskId"), state.get("receipt")
    rid = r.get("taskId") if isinstance(r, dict) else None
    valid = (state.get("receiptCurrent") is True and isinstance(rid, str)
             and bool(rid) and (task is None or task == rid))
    if phase == "paused":
        if valid and r.get("status") == "not-started":
            return StopView("cancelled", "已取消，未开始", "已取消")
        if valid and r.get("status") == "stopped" and r.get("stopConfirmed") is True:
            return StopView("stopped", "已停止", "已停止")
        return StopView("unconfirmed", "停止状态未确认", "未确认停止")
    if valid and r.get("stopRequested") is True:
        if phase == "done" and r.get("status") == "verified":
            return StopView("late", "已完成，停止未赶上", "已完成，未停")
        if phase == "error":
            return StopView("unconfirmed", "未能确认停止", "未确认停止")
    return None


_ACTIVE_MIC_TOOLTIP = {
    "starting": "麦克风开启待确认",
    "dictation_starting": "麦克风开启待确认",
    "wake": "麦克风已开启",
    "instruction": "麦克风已开启",
    "dictation": "麦克风已开启",
    "decoding": "正在识别语音",
    "dictation_decoding": "正在识别听写",
    "dictation_finishing": "正在结束听写",
    "release_unknown": "麦克风关闭未确认",
    "dictation_release_unknown": "麦克风关闭未确认",
}


def _mic_tooltip(voice):
    # The controller's active bit covers starts and uncertain release as
    # well as live capture; it is not a microphone-open receipt.
    if not isinstance(voice, dict) or not voice:
        return None
    stage, active = voice.get("stage"), voice.get("active")
    if type(stage) is not str or type(active) is not bool:
        return "麦克风状态未确认"
    available = voice.get("available")
    if available is not True:
        return None if available is False and stage == "off" and not active else "麦克风状态未确认"
    if active:
        return _ACTIVE_MIC_TOOLTIP.get(stage, "麦克风状态未确认")
    if stage == "releasing":
        return "麦克风正在关闭"
    if stage == "off":
        # Match the embedded page's explicit closed-state check, rather
        # than assuming that an absent/inactive status proved teardown.
        revision = voice.get("captureRevision")
        if type(revision) is int and 1 <= revision <= 2**53-1 and voice.get("hint") == "麦克风已关闭。":
            return "麦克风已关闭"
        return None
    return None if stage in ("expired", "error") else "麦克风状态未确认"


def windows_labels(state, phase_label, *, floating_ok=True):
    stop = project_stop(state)
    # The shell uses a bare error for a lost/stale state snapshot. A real
    # current Host error carries detail and is not an old stop attempt.
    detail = state.get("detail")
    state_missing = state.get("phase") == "error" and not (isinstance(detail, str) and detail.strip())
    status = stop.label if stop else ("状态未确认" if state_missing else phase_label)
    if stop:
        chip = stop.chip  # A pending reminder must not cover stop status.
    elif state.get("phase") == "acting":
        chip = "停止任务"
    elif state.get("reminder") and state.get("phase") in ("idle", "done"):
        chip = "有到点提醒"
    else:
        chip = status
    accessible = status + ("，点击可请求停止" if state.get("phase") == "acting" else "")
    if state.get("reminder") and chip != "有到点提醒":
        accessible += "，另有到点提醒"
    tooltip = "虚空叩问 · " + status
    if mic := _mic_tooltip(state.get("voice")):
        tooltip += " · " + mic
    if not floating_ok:
        tooltip += " · 透明浮球不可用"
    return status, chip, accessible, tooltip


