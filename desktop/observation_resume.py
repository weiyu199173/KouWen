"""Read existing observation summaries and plans. Never re-open capture or issue actions."""
from pathlib import Path
import sqlite3
import time

from desktop.observation_ledger import _PERIOD, _at, read_resume_facts
from desktop.scheduler import Scheduler


def read_resume(path, project, run, *, now=None):
    now = _at(int(time.time()) if now is None else now)
    path = Path(path)
    source, start, end, revision, checkpoints, counts = read_resume_facts(path, project, run, include_counts=True)
    first_due = min(start + _PERIOD, end)
    try:
        due, period, expiry, last, summary_state, stamp = Scheduler.read_summary_cursor(
            path.parent / f"watch-{run}.sqlite3", project_id=project, run_id=run, source_id=source,
            with_state=True)
        # A real local checkpoint is independent of scheduler control. Without
        # one, only an active, still-future slot can be called "not started".
        # Never move a past slot back to the future after a wall clock rollback.
        as_of = max(now, stamp)
        cursor_known = (summary_state == "active" and start <= stamp and period == _PERIOD
                        and expiry == end + 60 and due >= first_due
                        and (due-first_due) % period == 0
                        and (last is None or first_due <= last < due and (last-first_due) % period == 0))
    except (ValueError, TypeError, OSError, sqlite3.Error):
        cursor_known = False
    marks = {segment: (rev, prepared) for segment, rev, prepared in checkpoints}
    segments = []
    for offset in range(0, end-start, _PERIOD):
        segment = offset // _PERIOD + 1
        expected = min(start + offset + _PERIOD, end)
        checkpoint = marks.get(segment)
        if checkpoint and checkpoint[0] <= revision and checkpoint[1] >= expected:
            status = "verified_local"
            evidence = ("durable-local-projection" if checkpoint[0] == revision
                        else "durable-historical-projection")
        elif checkpoint:
            status, evidence = "unknown", "no-matching-durable-checkpoint"
        elif cursor_known and as_of < expected and (last is None or last < expected) and due <= expected:
            status, evidence = "not_started", "schedule-cursor-not-past-segment"
        else:
            status, evidence = "unknown", "no-matching-durable-checkpoint"
        item = dict(segment=segment, due=expected, status=status, evidence=evidence)
        if status == "verified_local":
            item["preparedAt"] = checkpoint[1]
            bins = counts.get((segment, *checkpoint))
            if bins is not None:
                item["lateCandidateBands"] = bins
        segments.append(item)
    return dict(projectId=project, runId=run, sourceId=source, ledgerRevision=revision, segments=segments)


def pet_resume(path, project, run, *, now=None):
    try:
        view = read_resume(path, project, run, now=now)
    except ValueError:
        return {"kind": "clarify", "text": "当前档案没有该项目和任务的屏幕观察续办记录。"}
    except (OSError, sqlite3.Error):
        return {"kind": "unavailable", "text": "本机续办记录无法读取，结果未知。未重新执行。"}
    words = {
        "durable-local-projection": "已核实本地生成（生成凭据已落盘）",
        "durable-historical-projection": "已核实旧简报曾在本地生成（现账本已变化，最新版请先核对）",
        "schedule-cursor-not-past-segment": "未开始（本地计划尚未走到该段）",
        "no-matching-durable-checkpoint": "未知（缺少可匹配的生成凭据，请先核对本机记录）",
    }
    lines = []
    for item in view["segments"]:
        line = f"第 {item['segment']} 段：{words[item['evidence']]}。"
        if "preparedAt" in item and item["preparedAt"] - item["due"] >= _PERIOD:
            line += "事后生成，按生成时的账本；不代表当时已知、按时交付或补齐了画面。"
        if "lateCandidateBands" in item:
            bins = item["lateCandidateBands"]
            line += (f"补生成时识别候选 {sum(bins)} 条，四档（<1 / 1–<4 / 4–<7 / ≥7）："
                     + " / ".join(map(str, bins)) + "；并非全球总数。")
        lines.append(line)
    return {"kind": "observation_resume", "text":
            f"本机观察续办 {project} / {run}：\n" + "\n".join(lines) +
            "\n这里只核对本地简报是否生成，不代表事件已核实、连续覆盖或已发出。"
            "未知请先核对；本次未重做任务、未恢复截图或授权。"}
