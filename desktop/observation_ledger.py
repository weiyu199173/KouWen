"""Local observations with explicit source provenance; does not monitor or control devices.

A ledger is bound to one project inside one existing private assistant profile.
Source revisions, uncovered time, and delivery receipts are unrelated concepts.
Only normalized scalar fields are stored, never images, audio or raw messages.
"""

import argparse
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import json
import math
import os
from pathlib import Path
import re
import sqlite3


_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,47}")
_PERIOD = 7200
_UTC_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
_SOURCE_KINDS = ("synthetic", "manual-review", "screen-ocr")
_MAX_REVISION = (1 << 31) - 1
_SCHEMA = (
    """CREATE TABLE IF NOT EXISTS observation_project(
       singleton INTEGER PRIMARY KEY CHECK(singleton=1), project TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS observation_runs(
       run TEXT PRIMARY KEY, source TEXT NOT NULL, kind TEXT NOT NULL,
       start INTEGER NOT NULL, end INTEGER NOT NULL, lat REAL NOT NULL,
       lon REAL NOT NULL, radius REAL NOT NULL, generation INTEGER NOT NULL DEFAULT 0)""",
    "CREATE TABLE IF NOT EXISTS observation_retired_runs(run TEXT PRIMARY KEY)",
    """CREATE TABLE IF NOT EXISTS observation_summary_checkpoint(
       run TEXT NOT NULL, segment INTEGER NOT NULL, revision INTEGER NOT NULL, prepared INTEGER NOT NULL,
       PRIMARY KEY(run,segment))""",
    """CREATE TABLE IF NOT EXISTS observation_events(
       seq INTEGER PRIMARY KEY, run TEXT NOT NULL, event TEXT NOT NULL, rev INTEGER NOT NULL,
       occurred INTEGER, payload TEXT NOT NULL, reviewed INTEGER NOT NULL,
       UNIQUE(run,event,rev,payload))""",
    """CREATE TABLE IF NOT EXISTS observation_coverage(
       seq INTEGER PRIMARY KEY, run TEXT NOT NULL, witness TEXT NOT NULL,
       start INTEGER NOT NULL, end INTEGER NOT NULL, state TEXT NOT NULL,
       gap TEXT NOT NULL, reviewed INTEGER NOT NULL,
       UNIQUE(run,witness,start,end,state,gap))""",
)


def _id(value):
    if not isinstance(value, str) or not _ID.fullmatch(value):
        raise ValueError("编号需为 1–48 个 ASCII 字母、数字、下划线或短横线。")
    return value


def _number(value, lo, hi):
    if type(value) not in (float, int) or not lo <= value <= hi:
        raise ValueError("观测字段不在可接受范围。")
    # Canonical JSON identity across int, float, and signed zero.
    return float(value) if value else 0.0


def _at(value):
    if type(value) is not int or not 0 <= value <= 253402300799:
        raise ValueError("时间需为有效 UTC 秒。")
    return value


def _time(value):
    moment = datetime.fromisoformat(value)
    if moment.utcoffset() is None or moment.microsecond:
        raise ValueError("时间需明确时区且精确到秒。")
    return _at(int((moment - _UTC_EPOCH).total_seconds()))


def _stamp(value):
    return (_UTC_EPOCH + timedelta(seconds=value)).isoformat(timespec="seconds")


@dataclass(frozen=True)
class Scope:
    """Exact, already chosen local observation scope. Carries no permissions."""

    project_id: str
    run_id: str
    source_id: str
    source_kind: str

    def __post_init__(self):
        for value in (self.project_id, self.run_id, self.source_id):
            _id(value)
        if self.source_kind not in _SOURCE_KINDS:
            raise ValueError("不接受未声明或未接入的来源种类。")


def _write_transaction(db):
    if not db.in_transaction:
        raise RuntimeError("The caller must hold one SQLite write transaction.")


def _project(db, project):
    _id(project)
    if db.execute("""SELECT 1 FROM sqlite_master WHERE type='table'
                      AND name='observation_project'""").fetchone():
        row = db.execute("SELECT project FROM observation_project WHERE singleton=1").fetchone()
        if row and row[0] == project:
            return
    # Wrong project and no ledger are intentionally indistinguishable.
    raise ValueError("当前档案没有该项目的观察账本。")


def _run(db, project, run):
    _project(db, project)
    row = db.execute("""SELECT source,kind,start,end,lat,lon,radius,generation
                        FROM observation_runs WHERE run=?""", (_id(run),)).fetchone()
    if row is None:
        raise ValueError("当前项目没有该观察任务。")
    return row


def _source(db, scope):
    row = _run(db, scope.project_id, scope.run_id)
    if row[:2] != (scope.source_id, scope.source_kind):
        raise ValueError("来源编号或种类与任务不一致。")
    return row


def register(db, scope, start, end, lat, lon, radius):
    """Bind the project once, then register one immutable source/range per run."""
    _write_transaction(db)
    start, end = _at(start), _at(end)
    args = (scope.source_id, scope.source_kind, start, end, _number(lat, -90, 90),
            _number(lon, -180, 180), _number(radius, 0, 20040))
    if not 0 < end - start <= 86400 or args[-1] == 0:
        raise ValueError("观察任务须有明确半径和 24 小时以内的期限。")
    for statement in _SCHEMA:
        db.execute(statement)
    db.execute("INSERT OR IGNORE INTO observation_project VALUES(1,?)", (scope.project_id,))
    _project(db, scope.project_id)
    if db.execute("SELECT 1 FROM observation_retired_runs WHERE run=?", (scope.run_id,)).fetchone():
        raise ValueError("已删除的任务编号不能重用。")
    db.execute("""INSERT OR IGNORE INTO observation_runs(run,source,kind,start,end,lat,lon,radius)
                  VALUES(?,?,?,?,?,?,?,?)""", (scope.run_id, *args))
    if _run(db, scope.project_id, scope.run_id)[:-1] != args:
        raise ValueError("同一任务编号已有不同来源或范围。")


def _version(db, scope, event, revision, reviewed, payload):
    _write_transaction(db)
    _source(db, scope)
    _id(event)
    if type(revision) is not int or not 1 <= revision <= _MAX_REVISION:
        raise ValueError("修订号必须是正整数。")
    row = db.execute("""INSERT INTO observation_events(run,event,rev,occurred,payload,reviewed)
        VALUES(?,?,?,?,?,?) ON CONFLICT(run,event,rev,payload) DO NOTHING""",
        (scope.run_id, event, revision, payload.get("occurred"),
         json.dumps(payload, sort_keys=True, separators=(",", ":")), _at(reviewed)))
    if row.rowcount:
        _advance(db, scope)
    return bool(row.rowcount)


def _advance(db, scope):
    db.execute("UPDATE observation_runs SET generation=generation+1 WHERE run=?", (scope.run_id,))


def observe(db, scope, event, revision, occurred, magnitude, lat, lon, depth, reviewed):
    """Append an exact revision; a replay cannot modify prior review timestamps."""
    if _at(reviewed) < _at(occurred):
        raise ValueError("复核时间不能早于事件发生时刻。")
    payload = dict(occurred=occurred, magnitude=_number(magnitude, -5, 15),
                   lat=_number(lat, -90, 90), lon=_number(lon, -180, 180),
                   depthKm=_number(depth, 0, 1000))
    return _version(db, scope, event, revision, reviewed, payload)


def retract(db, scope, event, revision, reviewed):
    """Record a source retraction, not deletion of history or an external edit."""
    return _version(db, scope, event, revision, reviewed, {"retracted": True})


def cover(db, scope, witness, start, end, state, reviewed, *, gap=None):
    """Append a coverage assertion. Only named, independently reviewed backfills repair gaps."""
    _write_transaction(db)
    _, _, run_start, run_end, *_ = _source(db, scope)
    if scope.source_kind == "screen-ocr" and state != "gap":
        raise ValueError("离散屏幕采样不能证明连续覆盖。")
    _id(witness)
    if not run_start <= _at(start) < _at(end) <= run_end or _at(reviewed) < end:
        raise ValueError("覆盖或缺口必须处于任务时段内，并且复核不早于该区间结束。")
    if state == "backfill":
        if _id(gap) == witness:
            raise ValueError("补查不能引用自身。")
        if db.execute("""SELECT 1 FROM observation_coverage WHERE run=? AND witness=?
                         AND start=? AND end=? AND state='backfill' AND gap=?""",
                      (scope.run_id, witness, start, end, gap)).fetchone():
            return False
        eligible = db.execute("""SELECT start,end,state,reviewed FROM observation_coverage
                                  WHERE run=? AND witness=?""", (scope.run_id, gap)).fetchall()
        if len(eligible) != 1:
            raise ValueError("补查须引用该任务中唯一且仍无冲突的缺口。")
        lo, hi, flag, checked = eligible[0]
        if flag != "gap" or not lo <= start < end <= hi or reviewed < checked:
            raise ValueError("补查必须覆盖已记录缺口内的区间，且不早于原始复核。")
    elif state not in ("observed", "gap") or gap is not None:
        raise ValueError("此种证据不能携带补查编号或来源状态不受支持。")
    row = db.execute("""INSERT INTO observation_coverage(run,witness,start,end,state,gap,reviewed)
        VALUES(?,?,?,?,?,?,?) ON CONFLICT(run,witness,start,end,state,gap) DO NOTHING""",
        (scope.run_id, witness, start, end, state, gap or "", reviewed))
    if row.rowcount:
        _advance(db, scope)
    return bool(row.rowcount)


def _unavailable_sample_table_exists(db):
    return db.execute("""SELECT 1 FROM sqlite_master WHERE type='table'
                         AND name='observation_unavailable_samples'""").fetchone() is not None


def note_unavailable_sample(db, scope, at):
    """Retain only observed failures, not a gap interval or evidence of coverage."""
    _write_transaction(db)
    _, kind, start, end, *_ = _source(db, scope)
    if kind != "screen-ocr" or not start <= _at(at) < end:
        raise ValueError("不可用采样须属于已登记范围内的屏幕监看。")
    segment = (at-start)//_PERIOD + 1
    db.execute("""CREATE TABLE IF NOT EXISTS observation_unavailable_samples(
                run TEXT NOT NULL, segment INTEGER NOT NULL,
                failures INTEGER NOT NULL, first_at INTEGER NOT NULL, last_at INTEGER NOT NULL,
                PRIMARY KEY(run,segment))""")
    # The scheduler accepts fresh sample stamps only. Keep this summary
    # independently idempotent if the latest admitted result is presented again.
    db.execute("""INSERT INTO observation_unavailable_samples VALUES(?,?,1,?,?)
                  ON CONFLICT(run,segment) DO UPDATE SET failures=failures+1,last_at=excluded.last_at
                  WHERE excluded.last_at>last_at""", (scope.run_id, segment, at, at))
    # Sampler failures do not alter candidate generation or source versions.


def _unavailable_sample_note(db, run, segment, start, end):
    if not _unavailable_sample_table_exists(db):
        return None
    row = db.execute("""SELECT failures,first_at,last_at FROM observation_unavailable_samples
                        WHERE run=? AND segment=?""", (run,segment)).fetchone()
    if row is None:
        return None
    count, first, last = row
    if (all(type(n) is int for n in row) and start <= first <= last < end and
            1 <= count <= last-first+1):
        return dict(count=count, firstAt=first, lastAt=last)
    return None


def purge(db, scope, confirm_run):
    """Delete only the exact run and retire its ID, preventing delayed re-creation."""
    _write_transaction(db)
    _source(db, scope)
    if confirm_run != scope.run_id:
        raise ValueError("删除确认必须与任务编号完全一致。")
    db.execute("PRAGMA secure_delete=ON")
    if _unavailable_sample_table_exists(db):
        db.execute("DELETE FROM observation_unavailable_samples WHERE run=?", (scope.run_id,))
    for table in ("observation_events", "observation_coverage", "observation_runs"):
        db.execute(f"DELETE FROM {table} WHERE run=?", (scope.run_id,))
    if _summary_table_exists(db):
        db.execute("DELETE FROM observation_summary_checkpoint WHERE run=?", (scope.run_id,))
    if _late_counts_table_exists(db):
        db.execute("DELETE FROM observation_late_counts WHERE run=?", (scope.run_id,))
    db.execute("INSERT INTO observation_retired_runs VALUES(?)", (scope.run_id,))


def _km(lat, lon, center_lat, center_lon):
    a, b = map(math.radians, (lat, center_lat))
    v = math.sin((a-b)/2)**2 + math.cos(a)*math.cos(b)*math.sin(math.radians(lon-center_lon)/2)**2
    return 6371.0088 * 2 * math.asin(math.sqrt(min(1, max(0, v))))


def _union(intervals):
    out = []
    for lo, hi in sorted(tuple(interval) for interval in intervals):
        if out and lo <= out[-1][1]:
            out[-1][1] = max(out[-1][1], hi)
        else:
            out.append([lo, hi])
    return out


def _difference(start, end, covered):
    out = []
    for lo, hi in covered:
        if hi <= start or end <= lo:
            continue
        if start < lo:
            out.append([start, lo])
        start = max(start, hi)
    if start < end:
        out.append([start, end])
    return out


def _coverage(db, run, start, end):
    # Include every variant of a witness before deciding whether it is trustworthy.
    by_id = {}
    for witness, lo, hi, flag, gap, reviewed in db.execute("""SELECT witness,start,end,state,gap,reviewed
            FROM observation_coverage WHERE run=? ORDER BY witness""", (run,)):
        by_id.setdefault(witness, []).append((lo, hi, flag, gap, reviewed))
    accepted = {key: rows[0] for key, rows in by_id.items() if len(rows) == 1}
    fills, observed, blocked, conflicts, witnesses = {}, [], [], [], []
    for key, variants in by_id.items():
        if len(variants) > 1:
            blocks = [(max(lo, start), min(hi, end)) for lo, hi, _, _, _ in variants
                      if lo < end and start < hi]
            if blocks:
                conflicts.append(key)
                blocked.extend(blocks)
    for key, (lo, hi, flag, gap, reviewed) in accepted.items():
        if lo >= end or start >= hi:
            continue
        if flag == "backfill" and (gap not in accepted or accepted[gap][2] != "gap"):
            continue
        witnesses.append(dict(witnessId=key, start=lo, end=hi, state=flag,
                              reviewed=reviewed, gapId=gap or None))
        if flag == "observed":
            observed.append((lo, hi))
        if flag == "backfill":
            fills.setdefault(gap, []).append((lo, hi))
            observed.append((lo, hi))
    for key, (lo, hi, flag, _, _) in accepted.items():
        if flag == "gap" and lo < end and start < hi:
            blocked.extend(_difference(max(lo, start), min(hi, end), _union(fills.get(key, []))))
    return _union(_difference(start, end, _union(observed)) + blocked), conflicts, witnesses


def _report(db, project, run, segment):
    """Read the current facts, not a previously submitted or finalized report."""
    source, kind, lo, hi, lat, lon, radius, generation = _run(db, project, run)
    if type(segment) is not int or not 1 <= segment <= (hi - lo + _PERIOD - 1) // _PERIOD:
        raise ValueError("该任务没有这个时段。")
    start = lo + (segment - 1) * _PERIOD
    end = min(hi, start + _PERIOD)
    gaps, disputed_witnesses, witnesses = _coverage(db, run, start, end)
    # Project the newest source revision first, then filter by occurrence. Any
    # past position of an unresolved event makes that time window uncertain.
    rows = db.execute("""WITH latest AS (
          SELECT event,MAX(rev) AS rev FROM observation_events WHERE run=:run GROUP BY event
        ), active AS (
          SELECT l.event,l.rev,COUNT(*) AS variants FROM latest l JOIN observation_events e
          ON e.run=:run AND e.event=l.event AND e.rev=l.rev GROUP BY l.event,l.rev
        )
        SELECT a.event,a.rev,e.payload,e.reviewed,a.variants,
               (SELECT first.reviewed FROM observation_events first
                WHERE first.run=:run AND first.event=a.event ORDER BY first.seq LIMIT 1)
        FROM active a JOIN observation_events e ON e.run=:run AND e.event=a.event AND e.rev=a.rev
        WHERE (a.variants=1 AND e.occurred>=:start AND e.occurred<:end)
           OR (a.variants>1 AND EXISTS (
              SELECT 1 FROM observation_events hist WHERE hist.run=:run AND hist.event=a.event
                 AND hist.occurred>=:start AND hist.occurred<:end))
        ORDER BY e.occurred,a.event""", dict(run=run, start=start, end=end))
    bins = [0, 0, 0, 0]
    nearby, conflicts = [], set()
    for event, revision, payload, reviewed, variants, first_seen in rows:
        if variants != 1:
            conflicts.add(event)
            continue
        payload = json.loads(payload)
        mag = payload["magnitude"]
        bins[0 if mag < 1 else 1 if mag < 4 else 2 if mag < 7 else 3] += 1
        if _km(payload["lat"], payload["lon"], lat, lon) <= radius:
            nearby.append(dict(payload, eventId=event, revision=revision,
                               firstRecordedReview=first_seen, versionReviewed=reviewed))
    coverage = "complete" if not gaps else "unknown" if gaps == [[start, end]] else "partial"
    report = dict(projectId=project, runId=run, sourceId=source, sourceKind=kind,
                  ledgerRevision=generation, segment=segment, start=start, end=end,
                  coverage=coverage, gaps=gaps, disputedWitnesses=disputed_witnesses,
                  coverageWitnesses=witnesses, known=sum(bins),
                  total=sum(bins) if coverage == "complete" and not conflicts else None,
                  bands=bins, nearby=nearby, conflicts=sorted(conflicts))
    if kind == "screen-ocr":
        report["unavailableSamples"] = _unavailable_sample_note(db, run, segment, start, end)
    return report


def _summary_table_exists(db):
    return db.execute("""SELECT 1 FROM sqlite_master WHERE type='table'
                         AND name='observation_summary_checkpoint'""").fetchone() is not None


def prepare_summary(db, scope, segment, prepared, *, keep_late_counts=False):
    """Commit a reproducible local projection marker, not a delivery or coverage receipt."""
    _write_transaction(db)
    _source(db, scope)
    if scope.source_kind != "screen-ocr":
        raise ValueError("仅屏幕观察的计划简报可写入该凭据。")
    report = _report(db, scope.project_id, scope.run_id, segment)
    if _at(prepared) < report["end"]:
        raise ValueError("不能提前标记未到期的简报。")
    if keep_late_counts and prepared < report["end"] + _PERIOD:
        raise ValueError("此段尚未错过一个完整结算周期。")
    row = db.execute("""INSERT INTO observation_summary_checkpoint VALUES(?,?,?,?)
        ON CONFLICT(run,segment) DO NOTHING""",
        (scope.run_id, segment, report["ledgerRevision"], prepared))
    if row.rowcount and keep_late_counts:
        # Companion rather than ALTER: old databases/readers keep the four-column
        # receipt format. No event data, coordinates, text or pixels are copied.
        db.execute("""CREATE TABLE IF NOT EXISTS observation_late_counts(
                    run TEXT NOT NULL, segment INTEGER NOT NULL, revision INTEGER NOT NULL, prepared INTEGER NOT NULL,
                    b0 INTEGER NOT NULL,b1 INTEGER NOT NULL,b2 INTEGER NOT NULL,b3 INTEGER NOT NULL,
                    PRIMARY KEY(run,segment))""")
        db.execute("INSERT INTO observation_late_counts VALUES(?,?,?,?,?,?,?,?)",
                   (scope.run_id, segment, report["ledgerRevision"], prepared, *report["bands"]))
    # A recorded projection is never repeated automatically.
    return report if row.rowcount else None


def _read_resume_facts(db, project, run, include_counts=False):
    source, kind, start, end, _, _, _, revision = _run(db, project, run)
    if kind != "screen-ocr":
        raise ValueError("该任务不是已登记的屏幕观察运行。")
    checkpoints = (tuple(db.execute("""SELECT segment,revision,prepared
                         FROM observation_summary_checkpoint WHERE run=? ORDER BY segment""", (run,)))
                   if _summary_table_exists(db) else ())
    facts = source, start, end, revision, checkpoints
    if not include_counts:
        return facts
    counts = {}
    if checkpoints and _late_counts_table_exists(db):
        for segment, rev, prepared, *bins in db.execute("""SELECT segment,revision,prepared,b0,b1,b2,b3
                FROM observation_late_counts WHERE run=?""", (run,)):
            if all(type(n) is int and n >= 0 for n in bins):
                counts[(segment, rev, prepared)] = bins
    return (*facts, counts)


def _late_counts_table_exists(db):
    return db.execute("""SELECT 1 FROM sqlite_master WHERE type='table'
                         AND name='observation_late_counts'""").fetchone() is not None


def read_resume_facts(path, project, run, *, include_counts=False):
    return _read(path, _read_resume_facts, project, run, include_counts)


def _read(path, fn, *args, timeout=.15):
    path = Path(path).absolute()
    if path.is_symlink() or path.parent.is_symlink():
        raise ValueError("不读取符号链接指向的账本。")
    if os.name == "posix":
        for item in (path, path.parent):
            meta = item.stat()
            if meta.st_uid != os.getuid() or meta.st_mode & 0o077:
                raise PermissionError("账本文件和目录须仅当前用户可访问。")
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=timeout)) as db:
        db.execute("BEGIN")
        return fn(db, *args)


def observation_view_identity(path):
    meta = path.stat()
    return meta.st_dev, meta.st_ino


def with_current_observation_view(path, project, run, identity, project_view):
    """Project a small local result while deletion cannot commit on this ledger."""
    def current(db):
        _run(db, project, run)
        if (db.execute("PRAGMA journal_mode").fetchone() != ("delete",) or
                observation_view_identity(path) != identity):
            raise ValueError("observation view changed")
        return project_view()
    # Neither reporting nor recurring UI polls should delay control for SQLite.
    return _read(path, current, timeout=0)



def read_report(path, project, run, segment):
    return _read(path, _report, project, run, segment)


def _history(db, project, run, event):
    source, kind, *_ = _run(db, project, run)
    rows = db.execute("""SELECT rev,payload,reviewed FROM observation_events
                        WHERE run=? AND event=? ORDER BY rev,seq""", (run, _id(event)))
    return dict(projectId=project, runId=run, sourceId=source, sourceKind=kind, eventId=event,
                versions=[dict(json.loads(payload), revision=rev, versionReviewed=reviewed)
                          for rev, payload, reviewed in rows])


def read_history(path, project, run, event):
    return _read(path, _history, project, run, event)


def _pet_snapshot(db, project, run, segment):
    from desktop.observation_event_review import review_lines
    report = _report(db, project, run, segment)
    return report, review_lines(db, report)


def pet_report(path, project, run, segment):
    try:
        result, clues = _read(path, _pet_snapshot, project, run, segment)
    except ValueError as exc:
        return {"kind": "clarify", "text": str(exc)}
    except (sqlite3.Error, OSError):
        return {"kind": "unavailable", "text": "本机观察账本暂时无法读取，结果未知。"}
    status = (f"记录数 {result['total']}" if result["total"] is not None
              else f"总数未知，已核对 {result['known']}")
    coverage = {"unknown": "整段缺少可靠覆盖证据", "partial": "有观测缺口",
                "complete": "账本记录该时段完整覆盖"}[result["coverage"]]
    ocr = result["sourceKind"] == "screen-ocr"
    qualifier = "待核" if ocr else "已核对"
    if ocr:
        status = f"总数未知，识别候选 {result['known']}"
    label = {"screen-ocr": "屏幕识别待核", "synthetic": "合成验证", "manual-review": "人工复核"}[result["sourceKind"]]
    counts = ", ".join(str(n) for n in result["bands"])
    nearby = result["nearby"]
    ids = "、".join(record["eventId"] for record in nearby[:12]) or f"无{qualifier}记录"
    failures = result.get("unavailableSamples")
    sampling = ""
    if ocr:
        if failures:
            sampling = (f"\n记录到 {failures['count']} 次采样或识别不可用；"
                        f"首、末记录时点为 {_stamp(failures['firstAt'])}、{_stamp(failures['lastAt'])}。"
                        "不能据此确定遮挡原因、连续时长或漏掉几条。")
        else:
            sampling = "\n没有可用的失败凭据，不代表没有漏采。"
    review = ("\n本段复核线索（最多 6 条，最近入账记录优先）：\n" + "\n".join(clues) +
              "\n线索只来自当前账本，不是对已送达简报的比对。" if clues else "")
    return {"kind": "observation_summary", "text":
            f"{label}账本 {project} / {run} / {result['sourceId']}，第 {segment} 段（账本版本 {result['ledgerRevision']}）；{status}。"
            f"\n{_stamp(result['start'])} 至 {_stamp(result['end'])}（不含结束）；{coverage}。"
            f"\n{qualifier}分档（<1 / 1–<4 / 4–<7 / ≥7）：{counts}。"
            f"\n{qualifier}附近 {len(nearby)} 条（编号最多显示 12 个）：{ids}；"
            f"待核事件冲突 {len(result['conflicts'])} 条、覆盖冲突 {len(result['disputedWitnesses'])} 条。"
            f"{sampling}{review}\n这是本机观察记录，不是实时监测、目标程序写入或外发回执。"}


def main(argv=None):
    parser = argparse.ArgumentParser(description="本机观察账本；不采集、不发送、不操作其他程序。")
    parser.add_argument("--profile", type=Path, required=True, help="桌宠当前私有档案目录")
    parser.add_argument("--project", required=True)
    sub = parser.add_subparsers(dest="command", required=True)
    write_commands = ("register", "event", "retract", "coverage", "purge")
    actions = {name: sub.add_parser(name) for name in (*write_commands, "report", "history")}
    for name, action in actions.items():
        action.add_argument("run")
        if name in write_commands:
            action.add_argument("source")
            action.add_argument("source_kind", choices=_SOURCE_KINDS)
    for field in ("start", "end"):
        actions["register"].add_argument(field)
    for field in ("lat", "lon", "radius_km"):
        actions["register"].add_argument(field, type=float)
    for name in ("event", "retract", "history"):
        actions[name].add_argument("event")
        if name != "history":
            actions[name].add_argument("revision", type=int)
    actions["event"].add_argument("occurred")
    for field in ("magnitude", "lat", "lon", "depth_km"):
        actions["event"].add_argument(field, type=float)
    actions["event"].add_argument("reviewed")
    actions["retract"].add_argument("reviewed")
    actions["coverage"].add_argument("witness")
    actions["coverage"].add_argument("state", choices=("observed", "gap", "backfill"))
    for field in ("start", "end", "reviewed"):
        actions["coverage"].add_argument(field)
    actions["coverage"].add_argument("--gap")
    actions["purge"].add_argument("--confirm-run", required=True)
    actions["report"].add_argument("segment", type=int)
    a = parser.parse_args(argv)
    path = a.profile / "state.sqlite3"
    try:
        if a.command == "report":
            print(json.dumps(read_report(path, a.project, a.run, a.segment), ensure_ascii=False))
            return 0
        if a.command == "history":
            print(json.dumps(read_history(path, a.project, a.run, a.event), ensure_ascii=False))
            return 0
        from desktop.assistant import Assistant
        scope = Scope(a.project, a.run, a.source, a.source_kind)
        if scope.source_kind == "screen-ocr" and a.command != "purge":
            raise ValueError("屏幕候选仅允许由观察进程记录。")
        if a.command != "register" and not path.is_file():
            raise ValueError("请先登记观察任务。")
        profile = Assistant(path)
        with profile._db() as db:
            db.execute("BEGIN IMMEDIATE")
            if a.command == "register":
                register(db, scope, _time(a.start), _time(a.end), a.lat, a.lon, a.radius_km)
            elif a.command == "event":
                observe(db, scope, a.event, a.revision, _time(a.occurred), a.magnitude,
                        a.lat, a.lon, a.depth_km, _time(a.reviewed))
            elif a.command == "retract":
                retract(db, scope, a.event, a.revision, _time(a.reviewed))
            elif a.command == "coverage":
                cover(db, scope, a.witness, _time(a.start), _time(a.end), a.state,
                      _time(a.reviewed), gap=a.gap)
            elif a.command == "purge":
                purge(db, scope, a.confirm_run)
    except (ValueError, OSError, sqlite3.Error):
        # Don't echo paths, untrusted values or raw database failures.
        parser.exit(2, "没有生成观察简报或变更观察事实：请核对档案、来源、时间范围及参数。\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
