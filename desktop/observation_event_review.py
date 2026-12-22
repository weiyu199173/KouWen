"""Bounded read-only clues for one already validated observation window."""
import json


_LIMIT = 6
_FIELD_NAMES = (
    ("occurred", "发生时间"), ("magnitude", "震级"), ("lat", "纬度"),
    ("lon", "经度"), ("depthKm", "深度"),
)
_BANDS = ("不足 1", "1 至不足 4", "4 至不足 7", "7 及以上")


def _band(magnitude):
    return _BANDS[sum(magnitude >= boundary for boundary in (1, 4, 7))]


def _versions(db, run, event, revision):
    return db.execute("""SELECT payload,reviewed FROM observation_events
                         WHERE run=? AND event=? AND rev=? LIMIT 2""",
                      (run, event, revision)).fetchall()


def _prior_label(was, latest):
    if was.get("retracted"):
        return "旧版已撤回；新版本出现了本段记录"
    fields = [label for name, label in _FIELD_NAMES if was[name] != latest[name]]
    if not fields:
        return "字段未变化"
    message = "待核字段：" + "、".join(fields)
    old_band, new_band = _band(was["magnitude"]), _band(latest["magnitude"])
    if old_band != new_band:
        message += f"；分档 {old_band} → {new_band}"
    return message


def review_lines(db, current):
    """Describe retained evidence, never invent old values or a prior delivery."""
    run, start, end = current["runId"], current["start"], current["end"]
    candidates = db.execute("""WITH inside AS (
          SELECT event,MAX(rev) AS inside_rev FROM observation_events
          WHERE run=:run AND occurred>=:start AND occurred<:end GROUP BY event
        )
        SELECT i.event,i.inside_rev,MAX(e.rev) AS newest,COUNT(*) AS variants
        FROM inside i JOIN observation_events e ON e.run=:run AND e.event=i.event
        GROUP BY i.event,i.inside_rev
        HAVING COUNT(*)>1 OR MAX(e.reviewed)>=:end
        ORDER BY MAX(e.seq) DESC,i.event LIMIT :limit""",
        dict(run=run, start=start, end=end, limit=_LIMIT))
    lines = []
    for event, inside_rev, newest, count in candidates:
        variants = _versions(db, run, event, newest)
        prefix = f"{event}（第 {newest} 版）"
        if len(variants) != 1:
            lines.append(prefix + "：同版记录有冲突，当前值待核。")
            continue
        payload, reviewed = variants[0]
        latest = json.loads(payload)
        if latest.get("retracted"):
            lines.append(prefix + "：新版本已撤回，本段旧记录需复核。")
            continue
        in_window = start <= latest["occurred"] < end
        if count == 1:
            if reviewed >= end:
                lines.append(prefix + "：记录标注的观察或复核时间在本段结束后，请留意迟到记录。")
            continue
        if not in_window:
            prev = inside_rev
            move = "当前发生时间移出本段"
        else:
            prev = db.execute("""SELECT MAX(rev) FROM observation_events
                                  WHERE run=? AND event=? AND rev<?""",
                               (run, event, newest)).fetchone()[0]
            move = "当前版本涉及本段"
        earlier = _versions(db, run, event, prev)
        if len(earlier) != 1:
            lines.append(prefix + f"：{move}；较旧第 {prev} 版证据有歧义，不补旧值。")
            continue
        old = json.loads(earlier[0][0])
        if in_window and not old.get("retracted") and not start <= old["occurred"] < end:
            move = "当前发生时间移入本段"
        comparison = _prior_label(old, latest)
        lines.append(prefix + f"：{move}，对照第 {prev} 版；{comparison}。")
    return lines
