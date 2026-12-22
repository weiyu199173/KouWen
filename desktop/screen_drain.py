"""Opt-in synchronous watch-worker evidence. Never a device release proof."""
from hashlib import sha256
import os
import secrets
import sqlite3
from threading import Lock


def _digest(token):
    return sha256(token).hexdigest()


def enroll(db, task_id, worker_digest, at):
    """Called only in the transaction that INSERTs the new monitor task."""
    db.execute("""CREATE TABLE IF NOT EXISTS scheduler_screen_drain(
        task_id TEXT PRIMARY KEY REFERENCES scheduler_task(id),
        worker_digest TEXT NOT NULL, enrolled_at INTEGER NOT NULL,
        stop_id TEXT, stop_revision INTEGER, drained_at INTEGER
    )""")
    db.execute("INSERT INTO scheduler_screen_drain(task_id,worker_digest,enrolled_at) VALUES(?,?,?)",
               (task_id, worker_digest, at))


def _stop(db, task, revision):
    if type(revision) is not int or revision <= 1:
        return None
    rows = db.execute("""SELECT id,recorded_at FROM scheduler_control
        WHERE task_id=? AND revision=? AND expected=? AND action='stop'
        AND state='stopped' AND outcome='applied' LIMIT 2""", (task, revision, revision-1)).fetchall()
    return tuple(rows[0]) if len(rows) == 1 else None


def has_drain(db, task_id, revision, start, end, now):
    """Same read transaction as the scheduler state; optional legacy table."""
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='scheduler_screen_drain'").fetchone():
        return False
    row = db.execute("""SELECT enrolled_at,stop_id,stop_revision,drained_at
                        FROM scheduler_screen_drain WHERE task_id=?""", (task_id,)).fetchone()
    stop = _stop(db, task_id, revision)
    return bool(row and stop and row[0] == start and (row[1],row[2]) == (stop[0],revision)
                and type(row[3]) is int and start <= stop[1] < end and stop[1] <= row[3] <= now)


class WorkerDrain:
    """An in-memory owner, enrolled with a new monitor, never reconstructed from DB."""
    def __init__(self):
        self._owner = secrets.token_bytes(32)
        self._pid = os.getpid()
        self.lock = Lock()
        self.retired = self.recorded = False

    @property
    def digest(self):
        return _digest(self._owner)

    def is_owner(self):
        # An inherited Python object is not a new process's enrollment.
        return os.getpid() == self._pid

    def after_step(self, scheduler, task_id, now):
        """Only after synchronous capture/OCR returns, under this worker's step lock."""
        if not self.is_owner() or self.recorded:
            return
        try:
            # Read before requesting the writer; a healthy active worker has
            # no reason to touch its drain row every half-second.
            with scheduler._bound(timeout=.05) as db:
                task = scheduler._row(db, task_id)
                if task["kind"] != "monitor" or task["state"] != "stopped":
                    return
                revision = task["revision"]
            self.retired = True  # No future capture from this worker, even if the DB is replaced.
            with scheduler._bound(write=True, timeout=.05) as db:
                task = scheduler._row(db, task_id)
                stop = _stop(db, task_id, revision)
                clock = db.execute("SELECT stamp FROM scheduler_clock WHERE id=1").fetchone()
                if (task["kind"] != "monitor" or task["state"] != "stopped" or task["revision"] != revision
                        or not stop or clock is None or type(now) is not int or now < clock[0]
                        or task["fence"] != stop[1] or now < stop[1]):
                    return
                row = db.execute("""SELECT worker_digest,enrolled_at,stop_id,stop_revision,drained_at
                                      FROM scheduler_screen_drain WHERE task_id=?""", (task_id,)).fetchone()
                if not row or row[0] != self.digest or not row[1] <= stop[1] < task["expires"]:
                    return
                if any(v is not None for v in tuple(row)[2:]):
                    self.recorded = ((row[2],row[3]) == (stop[0],revision) and type(row[4]) is int
                                     and stop[1] <= row[4] <= now)
                    return
                db.execute("""UPDATE scheduler_screen_drain SET stop_id=?,stop_revision=?,drained_at=?
                              WHERE task_id=?""", (stop[0], revision, now, task_id))
                db.commit()
                self.recorded = True
        except (OSError, ValueError, TypeError, sqlite3.Error):
            # Lock contention or missing evidence is unknown, never an ack.
            return
