"""Independent, bounded read-only work scheduling. Never captures or operates a desktop."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import sqlite3
import uuid

from desktop.screen_drain import enroll, has_drain

_KINDS = ("monitor", "summary")
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_LIMIT = 128
_HISTORY = 64
_CONTROL_LIMIT = 2048
_APPLICATION_ID = 0x584B5343  # XKSC: dedicated scheduler database
_EPOCH_LIMIT = 10**12

_SCHEMA = """
CREATE TABLE IF NOT EXISTS scheduler_identity(
    id INTEGER PRIMARY KEY CHECK(id=1), project TEXT NOT NULL, run TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS scheduler_clock(id INTEGER PRIMARY KEY CHECK(id=1), stamp INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS scheduler_task(
    id TEXT PRIMARY KEY, kind TEXT NOT NULL, state TEXT NOT NULL, revision INTEGER NOT NULL,
    sources TEXT NOT NULL, due INTEGER NOT NULL, period INTEGER NOT NULL, expires INTEGER NOT NULL,
    fence INTEGER NOT NULL, priority INTEGER NOT NULL,
    skipped INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS scheduler_control(
    id TEXT PRIMARY KEY, task_id TEXT NOT NULL, action TEXT NOT NULL, expected INTEGER NOT NULL,
    revision INTEGER NOT NULL, state TEXT NOT NULL, outcome TEXT NOT NULL, recorded_at INTEGER NOT NULL,
    FOREIGN KEY(task_id) REFERENCES scheduler_task(id)
);
CREATE TABLE IF NOT EXISTS scheduler_evidence(
    task_id TEXT NOT NULL, source TEXT NOT NULL, stamp INTEGER NOT NULL,
    PRIMARY KEY(task_id,source), FOREIGN KEY(task_id) REFERENCES scheduler_task(id)
);
CREATE TABLE IF NOT EXISTS scheduler_result(
    task_id TEXT NOT NULL, due INTEGER NOT NULL, body TEXT NOT NULL,
    PRIMARY KEY(task_id,due), FOREIGN KEY(task_id) REFERENCES scheduler_task(id)
);
"""


def _ident(value):
    if type(value) is not str or not _ID.fullmatch(value):
        raise ValueError("invalid identifier")
    return value


def _int(value, minimum, maximum):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError("invalid integer")
    return value


def _time(value):
    return _int(value, 0, _EPOCH_LIMIT)


class ClockMovedBackwards(ValueError):
    """The supplied instant precedes an already committed scheduler operation."""


class Scheduler:
    """SQLite metadata for a single project. Times are integer UTC epoch seconds."""

    def __init__(self, path, *, project_id, run_id=None):
        self._path = os.fspath(path)
        project_id = _ident(project_id)
        if run_id is not None:
            _ident(run_id)
        if not self._path or self._path in (":memory:", b":memory:"):
            raise ValueError("a durable scheduler database path is required")
        self._path = Path(os.fsdecode(self._path)).absolute()
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            marker = db.execute("PRAGMA application_id").fetchone()[0]
            if marker == 0 and db.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone() is None:
                for statement in _SCHEMA.strip().rstrip(";").split(";"):
                    db.execute(statement)
                db.execute(f"PRAGMA application_id={_APPLICATION_ID}")
                db.execute("INSERT INTO scheduler_identity VALUES(1,?,?)",
                           (project_id, run_id or uuid.uuid4().hex))
            elif marker != _APPLICATION_ID:
                raise ValueError("choose a dedicated new scheduler database")
            row = db.execute("SELECT project,run FROM scheduler_identity WHERE id=1").fetchone()
            if row is None or row["project"] != project_id or (run_id is not None and row["run"] != run_id):
                raise ValueError("wrong scheduler project or run")
            self._project_id, self._run_id = row["project"], row["run"]
            db.commit()

    @classmethod
    def _private_reader(cls, path, project_id, run_id):
        """Bind an existing private scheduler file without opening a writer."""
        chosen = cls.__new__(cls)
        chosen._path = Path(path).absolute()
        chosen._project_id = _ident(project_id)
        chosen._run_id = _ident(run_id)
        if chosen._path.is_symlink() or chosen._path.parent.is_symlink():
            raise ValueError("scheduler database is unavailable")
        if os.name == "posix":
            for resource in (chosen._path, chosen._path.parent):
                meta = resource.stat()
                if meta.st_uid != os.getuid() or meta.st_mode & 0o077:
                    raise PermissionError("scheduler database is unavailable")
        return chosen

    @classmethod
    def read_monitor_status(cls, path, *, project_id, run_id, task_id, source_id, start, end, now, with_drain=False):
        """Read the exact registered monitor, not the summary or a live device."""
        chosen = cls._private_reader(path, project_id, run_id)
        _ident(task_id)
        _ident(source_id)
        _time(now)
        with chosen._bound() as db:
            status, revision = chosen._monitor_status(db, task_id, source_id, start, end, now)
            if not with_drain:
                return status, revision
            try:
                drained = status == "stopped" and has_drain(db, task_id, revision, start, end, now)
            except (ValueError, TypeError, sqlite3.Error):
                drained = False
            return status, revision, drained

    def _monitor_status(self, db, task_id, source_id, start, end, now):
        monitors = db.execute("SELECT id FROM scheduler_task WHERE kind='monitor' LIMIT 2").fetchall()
        if len(monitors) != 1 or monitors[0][0] != task_id:
            raise ValueError("not the single registered monitor")
        row = self._row(db, task_id)
        clock = db.execute("SELECT stamp FROM scheduler_clock WHERE id=1").fetchone()
        if (clock is None or not start <= clock[0] <= now
                or row["kind"] != "monitor" or row["expires"] != end
                or json.loads(row["sources"]) != [source_id]
                or not 1 <= row["period"] <= 60
                or row["state"] not in ("active", "paused", "stopped")):
            raise ValueError("monitor does not match registered watch")
        revision = _int(row["revision"], 1, _EPOCH_LIMIT)
        action = {"active":"resume", "paused":"pause", "stopped":"stop"}[row["state"]]
        if revision == 1:
            if row["state"] != "active" or row["fence"] != start:
                raise ValueError("inconsistent initial monitor state")
        else:
            receipts = db.execute("""SELECT recorded_at FROM scheduler_control WHERE task_id=?
                AND revision=? AND expected=? AND state=? AND action=? AND outcome='applied' LIMIT 2""",
                (task_id, revision, revision - 1, row["state"], action)).fetchall()
            if (len(receipts) != 1 or not start <= receipts[0][0] < end
                    or receipts[0][0] > clock[0]
                    or row["fence"] != receipts[0][0] + int(action == "resume")):
                raise ValueError("no matching monitor control receipt")
        return self._view(row, now)["status"], revision

    @classmethod
    def stop_screen_monitor(cls, path, *, project_id, run_id, task_id, source_id,
                            start, end, expected_revision, operation_id, now, guard):
        """Terminal Stop only. The private ledger and Host guards span commit."""
        chosen = cls._private_reader(path, project_id, run_id)
        _ident(task_id)
        _ident(source_id)
        _ident(operation_id)
        _int(expected_revision, 1, _EPOCH_LIMIT)
        with chosen._bound(write=True, timeout=.15) as db:
            with guard() as recheck_files:
                stamp = _time(now())
                prior = db.execute("SELECT stamp FROM scheduler_clock WHERE id=1").fetchone()
                if prior is not None:
                    # Like generic terminal Stop, this scoped Stop may proceed
                    # after UTC steps back, but cannot rewind task expiry.
                    stamp = max(stamp, _time(prior["stamp"]))
                status, revision = chosen._monitor_status(db, task_id, source_id, start, end, stamp)
                if status not in ("active", "paused") or revision != expected_revision:
                    raise ValueError("monitor changed")
                chosen._record_clock(db, stamp)
                receipt = chosen._control_locked(db, task_id, operation_id, "stop", expected_revision, stamp)
                if (receipt["action"] != "stop" or receipt["recordedTaskRevision"] != expected_revision + 1
                        or receipt["recordedStatus"] != "stopped" or not receipt["current"]):
                    raise ValueError("stop request not recorded")
                recheck_files()
                db.commit()
                return receipt

    @classmethod
    def read_summary_cursor(cls, path, *, project_id, run_id, source_id, with_state=False):
        """Existing database only; read a scoped schedule cursor without initializing anything."""
        chosen = cls._private_reader(path, project_id, run_id)
        source_id = _ident(source_id)
        with chosen._bound() as db:
            rows = db.execute("""SELECT id,due,period,expires,sources,state FROM scheduler_task
                               WHERE kind='summary'""").fetchall()
            if len(rows) != 1 or json.loads(rows[0]["sources"]) != [source_id]:
                raise ValueError("wrong summary source")
            row = rows[0]
            last = db.execute("SELECT MAX(due) FROM scheduler_result WHERE task_id=?",
                              (row["id"],)).fetchone()[0]
            cursor = row["due"], row["period"], row["expires"], last
            if with_state:
                clock = db.execute("SELECT stamp FROM scheduler_clock WHERE id=1").fetchone()
                if clock is None or row["state"] not in ("active", "paused", "stopped"):
                    raise ValueError("missing summary state")
                return (*cursor, row["state"], _time(clock["stamp"]))
            return cursor

    def identity(self):
        return {"projectId": self._project_id, "runId": self._run_id, "authority": "none"}

    def _scope(self, run_id):
        if _ident(run_id) != self._run_id:
            raise ValueError("wrong scheduler run")

    @contextmanager
    def _connect(self, *, mode=None, timeout=1):
        path = self._path if mode is None else self._path.as_uri() + "?mode=" + mode
        try:
            db = sqlite3.connect(path, isolation_level=None, timeout=timeout, uri=mode is not None)
        except sqlite3.OperationalError as exc:
            if mode is not None and getattr(exc, "sqlite_errorcode", None) == sqlite3.SQLITE_CANTOPEN:
                raise ValueError("scheduler database is unavailable") from exc
            raise
        try:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            yield db
        finally:
            db.close()

    @contextmanager
    def _bound(self, *, write=False, timeout=1):
        # A file is reopened on every command. Check the identity on that
        # exact connection and inside the same transaction as the operation.
        with self._connect(mode="rw" if write else "ro", timeout=timeout) as db:
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            marker = db.execute("PRAGMA application_id").fetchone()[0]
            if marker != _APPLICATION_ID:
                raise ValueError("wrong scheduler project or run")
            row = db.execute("SELECT project,run FROM scheduler_identity WHERE id=1").fetchone()
            if row is None or tuple(row) != (self._project_id, self._run_id):
                raise ValueError("wrong scheduler project or run")
            yield db

    @contextmanager
    def _write(self, now, *, clamp_for_stop=False):
        _time(now)
        with self._bound(write=True) as db:
            try:
                prior = db.execute("SELECT stamp FROM scheduler_clock").fetchone()
                if prior is not None and now < prior["stamp"]:
                    if not clamp_for_stop:
                        raise ClockMovedBackwards("clock moved backwards; do not reuse observations")
                    # A stepped-back wall clock must not block taking a scoped task out of service.
                    now = prior["stamp"]
                self._record_clock(db, now)
                yield db, now
                db.commit()
            except BaseException:
                db.rollback()
                raise

    @staticmethod
    def _record_clock(db, now):
        db.execute("INSERT INTO scheduler_clock VALUES(1,?) ON CONFLICT(id) DO UPDATE SET stamp=excluded.stamp",
                   (now,))

    def create(self, *, kind, sources, now, period, expires, first_due=None, priority=0):
        return self._create(kind=kind, sources=sources, now=now, period=period, expires=expires,
                            first_due=first_due, priority=priority)

    def _create(self, *, kind, sources, now, period, expires, first_due=None, priority=0, worker_digest=None):
        if kind not in _KINDS:
            raise ValueError("unsupported read-only task type")
        if type(sources) not in (tuple, list) or not 1 <= len(sources) <= 16:
            raise ValueError("expected one to sixteen sources")
        if worker_digest is not None and (kind != "monitor" or type(worker_digest) is not str
                                             or re.fullmatch(r"[a-f0-9]{64}", worker_digest) is None):
            raise ValueError("wrong screen worker enrollment")
        sources = tuple(_ident(s) for s in sources)
        if len(set(sources)) != len(sources) or (kind == "monitor" and len(sources) != 1):
            raise ValueError("duplicate or invalid source selection")
        _time(now)
        _time(expires)
        _int(period, 1, 31_536_000)
        _int(priority, 0, 9)
        first_due = (now if kind == "monitor" else now + period) if first_due is None else _time(first_due)
        if not now <= first_due < expires:
            raise ValueError("first due time must fall within the original task scope")
        task_id = uuid.uuid4().hex
        with self._write(now) as (db, now):
            if db.execute("SELECT count(*) FROM scheduler_task").fetchone()[0] >= _LIMIT:
                raise ValueError("task storage limit reached")
            db.execute("""INSERT INTO scheduler_task
                (id,kind,state,revision,sources,due,period,expires,fence,priority)
                VALUES(?,?,'active',1,?,?,?,?,?,?)""",
                (task_id, kind, json.dumps(sources), first_due, period, expires, now, priority))
            if worker_digest is not None:
                enroll(db, task_id, worker_digest, now)
            return self._view(self._row(db, task_id), now)

    @staticmethod
    def _row(db, task_id):
        row = db.execute("SELECT * FROM scheduler_task WHERE id=?", (task_id,)).fetchone()
        if row is None:
            raise ValueError("unknown task")
        return row

    def _view(self, row, now):
        expired = now >= row["expires"] and row["state"] != "stopped"
        state = "expired" if expired else row["state"]
        return {**self.identity(), "taskId": row["id"], "taskRevision": row["revision"], "kind": row["kind"],
                "status": state, "sourceIds": json.loads(row["sources"]),
                "nextDue": row["due"] if state == "active" and row["due"] < row["expires"] else None,
                "expires": row["expires"], "skippedWindows": row["skipped"]}

    def _control_view(self, task, receipt, op_id, now):
        view = self._view(task, now)
        base = {**self.identity(), "taskId": task["id"], "operationId": op_id,
                "currentTaskRevision": view["taskRevision"], "currentStatus": view["status"]}
        if receipt is None:
            return {**base, "controlOutcome": "unknown", "current": False}
        return {**base, "controlOutcome": receipt["outcome"], "action": receipt["action"],
                "recordedAt": receipt["recorded_at"], "recordedTaskRevision": receipt["revision"],
                "recordedStatus": receipt["state"], "expectedTaskRevision": receipt["expected"],
                "current": (receipt["outcome"] == "applied" and
                            (view["taskRevision"], view["status"]) == (receipt["revision"], receipt["state"]))}

    def control(self, *, run_id, task_id, operation_id, action, expected_revision, now):
        """Apply a single human-selected task transition, atomically paired with its receipt."""
        self._scope(run_id)
        _ident(task_id)
        _ident(operation_id)
        _int(expected_revision, 1, _EPOCH_LIMIT)
        if action not in ("pause", "resume", "stop"):
            raise ValueError("unsupported task control")
        with self._write(now, clamp_for_stop=action in ("pause", "stop")) as (db, now):
            return self._control_locked(db, task_id, operation_id, action, expected_revision, now)

    def _control_locked(self, db, task_id, operation_id, action, expected_revision, now):
        row = self._row(db, task_id)
        receipt = db.execute("SELECT * FROM scheduler_control WHERE id=?", (operation_id,)).fetchone()
        if receipt is not None:
            if (receipt["task_id"], receipt["action"], receipt["expected"]) != (task_id, action, expected_revision):
                raise ValueError("operation identifier belongs to another control")
            return self._control_view(row, receipt, operation_id, now)
        old, due, skipped = row["state"], row["due"], row["skipped"]
        state = {("active", "pause"): "paused", ("paused", "resume"): "active",
                 ("active", "stop"): "stopped", ("paused", "stop"): "stopped"}.get((old, action))
        applied = state is not None and row["revision"] == expected_revision and now < row["expires"]
        if (db.execute("SELECT count(*) FROM scheduler_control").fetchone()[0] >= _CONTROL_LIMIT
                and not (action == "stop" and applied)):
            # Each task can contribute at most one terminal-stop receipt past the cap.
            raise ValueError("control storage full; terminal stop remains available")
        if applied:
            fence = now
            if action == "resume":
                # UTC seconds cannot tell before from after a gesture in the same second.
                fence = now + 1
                if row["kind"] == "monitor":
                    skipped += max(0, (fence - due + row["period"] - 1) // row["period"])
                    due = fence
                elif due <= now:
                    missed = (now - due) // row["period"] + 1
                    skipped += missed
                    due += missed * row["period"]
            db.execute("""UPDATE scheduler_task SET state=?,revision=revision+1,due=?,fence=?,skipped=?
                          WHERE id=?""", (state, due, fence, skipped, task_id))
            row = self._row(db, task_id)
        view = self._view(row, now)
        db.execute("INSERT INTO scheduler_control VALUES(?,?,?,?,?,?,?,?)",
                   (operation_id, task_id, action, expected_revision, row["revision"], view["status"],
                    "applied" if applied else "not_applied", now))
        receipt = db.execute("SELECT * FROM scheduler_control WHERE id=?", (operation_id,)).fetchone()
        return self._control_view(row, receipt, operation_id, now)

    def receipt(self, *, run_id, task_id, operation_id, now):
        """Look up only one scoped operation. Absence does not claim an unreceived request failed."""
        self._scope(run_id)
        _ident(task_id)
        _ident(operation_id)
        _time(now)
        with self._bound() as db:
            clock = db.execute("SELECT stamp FROM scheduler_clock").fetchone()
            if clock is not None:
                now = max(now, clock["stamp"])
            row = self._row(db, task_id)
            receipt = db.execute("SELECT * FROM scheduler_control WHERE id=? AND task_id=?",
                                 (operation_id, task_id)).fetchone()
            return self._control_view(row, receipt, operation_id, now)

    def _observations(self, items, now):
        if type(items) not in (tuple, list) or len(items) > 32:
            raise ValueError("at most 32 observations")
        out = {}
        for item in items:
            if type(item) is not dict or set(item) != {"projectId", "runId", "sourceId", "sourceKind",
                                                        "evidenceId", "observedAt", "state"}:
                raise ValueError("invalid observation metadata")
            self._scope(item["runId"])
            if item["projectId"] != self._project_id or item["sourceKind"] not in ("synthetic", "reviewed_metadata", "screen-ocr"):
                raise ValueError("invalid observation origin")
            source = _ident(item["sourceId"])
            _ident(item["evidenceId"])
            if source in out or _time(item["observedAt"]) > now or item["state"] not in ("visible", "unavailable"):
                raise ValueError("ambiguous or future observation")
            out[source] = dict(item)
        return out

    @staticmethod
    def _evidence(source, sample, task, previous, *, now):
        base = {"sourceId": source, "status": "needs_fresh_evidence"}
        if not sample:
            return base
        observed = sample["observedAt"]
        if observed != now or observed < task["fence"]:
            return base
        if previous is not None and observed <= previous:
            return base
        return {"sourceId": source, "status": sample["state"], "evidenceId": sample["evidenceId"],
                "observedAt": observed, "sourceKind": sample["sourceKind"]}

    def tick(self, *, run_id, now, observations=(), monitors=4, summaries=4, monitor_fence=None):
        """Process one newest window per due task; zero monitors runs only summaries.

        A capture may carry its monitor's (id, revision, scheduled due).
        Only that due monitor can advance from a matching capture tick. The
        unfenced queue still uses due and priority. A mismatch lets only
        summaries run, without any retired capture metadata.
        """
        self._scope(run_id)
        _time(now)
        _int(monitors, 0, 16)
        _int(summaries, 1, 16)
        supplied = self._observations(observations, now)
        if monitor_fence is not None:
            if type(monitor_fence) not in (tuple, list) or len(monitor_fence) != 3:
                raise ValueError("expected monitor identifier, revision and due")
            task_id, revision, due = monitor_fence
            _ident(task_id)
            _int(revision, 1, _EPOCH_LIMIT)
            _time(due)
        results = []
        with self._write(now) as (db, now):
            fenced_monitor = None
            if monitor_fence is not None:
                fenced_monitor = self._row(db, task_id)
                if fenced_monitor["kind"] != "monitor":
                    raise ValueError("capture fence requires a monitor task")
                if not (fenced_monitor["state"] == "active" and fenced_monitor["revision"] == revision
                        and fenced_monitor["due"] == due and due <= now < fenced_monitor["expires"]):
                    monitors, supplied = 0, {}
            for kind, budget in (("monitor", monitors), ("summary", summaries)):
                if not budget:
                    continue
                if kind == "monitor" and fenced_monitor is not None:
                    tasks = (fenced_monitor,)
                else:
                    tasks = db.execute("""SELECT * FROM scheduler_task
                       WHERE state='active' AND kind=? AND due<=? AND expires>?
                       ORDER BY due ASC, priority DESC, id ASC LIMIT ?""", (kind, now, now, budget)).fetchall()
                for task in tasks:
                    missed = (now - task["due"]) // task["period"]
                    due = task["due"] + missed * task["period"]
                    watermarks = {r["source"]: r["stamp"] for r in db.execute(
                        "SELECT source,stamp FROM scheduler_evidence WHERE task_id=?", (task["id"],))}
                    sources = [self._evidence(s, supplied.get(s), task, watermarks.get(s), now=now)
                               for s in json.loads(task["sources"])]
                    visible = sum(s["status"] == "visible" for s in sources)
                    known = sum(s["status"] != "needs_fresh_evidence" for s in sources)
                    status = ("sources_visible" if visible == len(sources) else "sources_unavailable"
                              if known == len(sources) and not visible else "sources_partial" if known else "unknown")
                    result = {**self.identity(), "taskId": task["id"], "taskRevision": task["revision"], "kind": kind,
                              "status": status, "due": due, "evaluatedAt": now, "skippedWindows": missed,
                              "visibleSources": visible, "expectedSources": len(sources), "evidence": sources}
                    for sample in sources:
                        if "observedAt" in sample:
                            db.execute("""INSERT INTO scheduler_evidence VALUES(?,?,?)
                                       ON CONFLICT(task_id,source) DO UPDATE SET stamp=excluded.stamp""",
                                       (task["id"], sample["sourceId"], sample["observedAt"]))
                    db.execute("INSERT INTO scheduler_result VALUES(?,?,?)", (task["id"], due, json.dumps(result)))
                    db.execute("UPDATE scheduler_task SET due=?,skipped=skipped+? WHERE id=?",
                               (due+task["period"], missed, task["id"]))
                    db.execute("""DELETE FROM scheduler_result WHERE task_id=? AND due NOT IN
                        (SELECT due FROM scheduler_result WHERE task_id=? ORDER BY due DESC LIMIT ?)""",
                        (task["id"], task["id"], _HISTORY))
                    results.append(result)
        return results

    @contextmanager
    def current_result(self, result, *, now):
        """Serialize a short local projection with pause/stop and later ticks.

        Never perform capture, recognition or external actions inside this guard.
        """
        _time(now)
        with self._bound(write=True) as db:
            task = self._row(db, _ident(result["taskId"]))
            latest = db.execute("SELECT body FROM scheduler_result WHERE task_id=? ORDER BY due DESC LIMIT 1",
                                (task["id"],)).fetchone()
            yield bool(latest and json.loads(latest["body"]) == result
                       and task["state"] == "active" and task["revision"] == result["taskRevision"]
                       and result["evaluatedAt"] <= now < task["expires"])

    def snapshot(self, *, now, task_id=None):
        """Read persisted plans and last factual outcomes. Never treats them as current evidence."""
        _time(now)
        with self._bound() as db:
            prior = db.execute("SELECT stamp FROM scheduler_clock").fetchone()
            if prior is not None:
                now = max(now, prior["stamp"])
            rows = (db.execute("SELECT * FROM scheduler_task ORDER BY id").fetchall()
                    if task_id is None else [self._row(db, _ident(task_id))])
            out = []
            for row in rows:
                result = db.execute("SELECT body FROM scheduler_result WHERE task_id=? ORDER BY due DESC LIMIT 1",
                                    (row["id"],)).fetchone()
                out.append({**self._view(row, now), "lastResult": json.loads(result["body"]) if result else None})
            return out

    def history(self, task_id):
        with self._bound() as db:
            self._row(db, _ident(task_id))
            return [json.loads(r["body"]) for r in db.execute(
                "SELECT body FROM scheduler_result WHERE task_id=? ORDER BY due", (task_id,))]
