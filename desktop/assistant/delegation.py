"""Local, single foreground DSH delegation identity, never an execution permit.

The profile is the authority. Request IDs, model replies, screenshots and the
visual checkpoint number cannot create or revise a delegation. Every reader
must compare the exact profile instance, project, task ID and revision.
"""
from contextlib import closing, contextmanager
from dataclasses import dataclass, field
import os
import re
import secrets
import sqlite3
from threading import Lock
from pathlib import Path

from . import dsh_project, host_life

MAX_REVISION = (1 << 53) - 1
_SOURCES = frozenset(("text", "voice"))
_UNSET = object()


@dataclass(frozen=True, slots=True)
class Delegation:
    task_id: str
    revision: int
    project: str | None
    goal: str = field(repr=False)
    source: str
    profile_path: Path = field(repr=False)
    profile_identity: tuple = field(repr=False)
    original_goal: str = field(repr=False)
    original_source: str
    project_stamp: str | None = field(repr=False)


def _scope(app):
    path = app.path
    if not app._profile_file_current(path) or path.is_symlink() or path.parent.is_symlink():
        raise ValueError("delegation profile changed")
    return path, app._file_id(path)


def _check(app, path, identity):
    if _scope(app) != (path, identity):
        raise ValueError("delegation profile changed")


def _marker(task, kind="pause"):
    # A per-revision latch avoids an old stop overwriting a new stop. No
    # contents or raw user text leave the profile. The name is not authority.
    if (not isinstance(task, Delegation) or type(task.task_id) is not str
            or not re.fullmatch(r"[0-9a-f]{32}", task.task_id)
            or type(task.revision) is not int or not 1 <= task.revision <= MAX_REVISION):
        raise ValueError("invalid delegation marker")
    return task.profile_path.parent / f".dsh-veto-{task.task_id}-{task.revision}-{kind}"


def _marked(task, kind=None):
    # Treat symlinks and unknown file state as vetoes, never as authority.
    if kind is None:
        return _marked(task, "stop") or _marked(task, "pause")
    try:
        _marker(task, kind).lstat()
        return True
    except FileNotFoundError:
        return False


def _latch(app, task, kind):
    path, identity = _scope(app)
    if (path, identity) != (task.profile_path, task.profile_identity):
        raise ValueError("delegation profile changed")
    marker = _marker(task, kind)
    try:
        fd = os.open(marker, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0), 0o600)
    except FileExistsError:
        pass
    else:
        os.close(fd)
    _check(app, path, identity)


def _discard_marker(task):
    # Only after atomically retiring this exact revision. Never remove
    # another revision's veto (and never require cleanup to permit progress).
    for kind in ("pause", "stop"):
        try:
            _marker(task, kind).unlink(missing_ok=True)
        except (OSError, ValueError):
            pass


def _validate(project, goal, source):
    if project is not None:
        dsh_project.validate(project)
    if type(goal) is not str or not goal.strip() or len(goal) > 2000 or "\x00" in goal:
        raise ValueError("invalid delegation goal")
    if type(source) is not str or source not in _SOURCES:
        raise ValueError("invalid delegation source")


@contextmanager
def _db(app, *, write=False, projection=False):
    path, identity = _scope(app)
    mode = "rw" if write else "ro"
    # Only the private status poll may wait briefly for a committing writer.
    # Never delay a stop, write, admission, or device/transport witness.
    timeout = .020 if projection and not write else 0
    with closing(sqlite3.connect(path.as_uri()+"?mode="+mode, uri=True, timeout=timeout)) as db:
        if write:
            # Keep the UI/local stop path bounded; failure is not a successful revoke.
            db.execute("PRAGMA secure_delete=ON")
            db.execute("BEGIN IMMEDIATE")
            db.execute("""CREATE TABLE IF NOT EXISTS dsh_delegation(
                slot INTEGER PRIMARY KEY CHECK(slot=1), task_id TEXT NOT NULL,
                revision INTEGER NOT NULL, project TEXT, goal TEXT NOT NULL,
                source TEXT NOT NULL, original_goal TEXT NOT NULL,
                original_source TEXT NOT NULL, project_stamp TEXT, active INTEGER NOT NULL CHECK(active IN (0,1,2)))""")
        else:
            db.execute("PRAGMA query_only=ON")
            db.execute("BEGIN")
        try:
            _check(app, path, identity)
            yield db, path, identity
            _check(app, path, identity)
            if write:
                db.commit()
                _check(app, path, identity)
        except BaseException:
            db.rollback()
            raise


def _row(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='dsh_delegation'").fetchone():
        return None
    return db.execute("""SELECT task_id, revision, project, goal, source, original_goal,
        original_source, project_stamp, active FROM dsh_delegation WHERE slot=1""").fetchone()


def _from_row(row, path, identity, *, paused=False):
    if row is None or row[-1] not in ((1, 2) if paused else (1,)):
        return None
    task_id, revision, project, goal, source, original, original_source, stamp, _ = row
    if type(task_id) is not str or not re.fullmatch(r"[0-9a-f]{32}", task_id):
        raise ValueError("invalid delegation id")
    if type(revision) is not int or not 1 <= revision <= MAX_REVISION:
        raise ValueError("invalid delegation revision")
    _validate(project, goal, source)
    _validate(project, original, original_source)
    return Delegation(task_id, revision, project, goal, source, path, identity, original, original_source, stamp)


def _project_stamp(db, project):
    if project is None or not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='dsh_handoff'").fetchone():
        return None
    row = db.execute("SELECT revision FROM dsh_handoff WHERE project=?", (project,)).fetchone()
    return row[0] if row else None


class _RevisionVoiceRoot:
    """Internal one-use random identifier, NOT an accepted task or grant.

    Only the explicit original paired revision Host reserves before ASR so
    its source envelopes share the eventual SQLite identity. No DB write,
    host owner, or task exists before the complete final is locally accepted.
    """
    def __init__(self,app,project):
        self.app,self.project=app,project
        self.path,self.identity=_scope(app)
        self.task_id=secrets.token_hex(16)
        self._lock=Lock();self._spent=False
    def take(self,app,project):
        with self._lock:
            if self._spent or app is not self.app or project!=self.project or _scope(app)!=(self.path,self.identity):
                raise ValueError("reserved revision root retired")
            self._spent=True
            return self.task_id


def reserve_revision_voice_root(app,project):
    # Trusted in-process only; no caller-specified task ID.
    if project is not None:dsh_project.validate(project)
    return _RevisionVoiceRoot(app,project)


def start(app, project, text, *, source="text", expected_stamp=_UNSET, can_tick=None,expected_predecessor=_UNSET,_revision_root=None):
    """Explicit new goal retires the prior foreground delegation atomically."""
    _validate(project, text, source)
    path, _ = _scope(app)
    if _revision_root is not None:
        if type(_revision_root) is not _RevisionVoiceRoot or source!="voice" or expected_predecessor is not None:
            raise ValueError("exact reserved new voice root required")
        task_id=_revision_root.take(app,project)
    else:task_id=secrets.token_hex(16)
    owner = host_life.Owner(path, task_id, can_tick)
    try:
        with _db(app, write=True) as (db, path, identity):
            old = _from_row(_row(db), path, identity, paused=True)
            # Explicit natural successor may only retire its exact completed
            # predecessor (or a genuinely empty stopped slot). Catch a
            # different Host's replacement in this SAME write transaction.
            if expected_predecessor is not _UNSET and (old!=expected_predecessor or (
                    old is not None and (_marked(old) or not host_life.valid(db,path,old.task_id)))):
                raise ValueError("delegation predecessor changed")
            stamp = _project_stamp(db, project)
            if expected_stamp is not _UNSET and stamp != expected_stamp:
                raise ValueError("project checkpoint changed")
            task = Delegation(owner.task_id, 1, project, text, source, path, identity, text, source, stamp)
            db.execute("""INSERT OR REPLACE INTO dsh_delegation VALUES(1,?,?,?,?,?,?,?,?,1)""",
                       (task.task_id, task.revision, project, text, source, text, source, task.project_stamp))
            owner.bind(db)
        owner.start(app)
    except BaseException:
        owner.close()
        raise
    previous_owner = getattr(app, "_dsh_live_creator", None)
    app._dsh_live_creator = owner
    if previous_owner is not None:
        previous_owner.close()
    if old is not None:
        _discard_marker(old)
    return task


def projection_ready(app, task):
    """Wait outside the Host lock. The caller must revalidate under that lock."""
    try:
        with _db(app, projection=True) as (db, _, __):
            return current_in(app, db, task)
    except (OSError, ValueError, sqlite3.Error):
        return False


def latest(app, project):
    """Explicitly select the current goal; not permission to send or act."""
    if project is not None:
        dsh_project.validate(project)
    with _db(app) as (db, path, identity):
        task = _from_row(_row(db), path, identity)
        if task is not None and (task.project_stamp != _project_stamp(db, task.project)
                                 or not host_life.valid(db, path, task.task_id)):
            return None
    return task if task is not None and task.project == project and not _marked(task) else None


def current_in(app, db, task):
    """Exact authority check in a caller-owned local read/write transaction."""
    if not isinstance(task, Delegation):
        return False
    try:
        path, identity = _scope(app)
        main = next((row[2] for row in db.execute("PRAGMA database_list") if row[1] == "main"), "")
        if not main or Path(main).resolve() != path.resolve():
            return False
        good = (not _marked(task) and _from_row(_row(db), path, identity) == task
                and task.project_stamp == _project_stamp(db, task.project)
                and host_life.valid(db, path, task.task_id))
        _check(app, path, identity)
        return good and not _marked(task)
    except (OSError, ValueError, sqlite3.Error):
        return False


def state(app, task):
    """Projection only. Paused by latch even if the SQLite writer is busy."""
    if not isinstance(task, Delegation):
        return None
    try:
        with _db(app) as (db, path, identity):
            row = _row(db)
            if (_from_row(row, path, identity, paused=True) != task
                    or not host_life.valid(db, path, task.task_id) or task.project_stamp != _project_stamp(db, task.project)):
                return None
            return None if _marked(task, "stop") else ("paused" if row[-1] == 2 or _marked(task) else "active")
    except (OSError, ValueError, sqlite3.Error):
        return None


def stop_pending(app, task):
    """Local veto exists but the exact durable row has not yet been retired."""
    if not isinstance(task, Delegation):
        return False
    try:
        with _db(app) as (db, path, identity):
            return _from_row(_row(db), path, identity, paused=True) == task and _marked(task, "stop")
    except (OSError, ValueError, sqlite3.Error):
        return False


def current(app, task):
    if not isinstance(task, Delegation):
        return False
    try:
        return latest(app, task.project) == task
    except (OSError, ValueError, sqlite3.Error):
        return False


def responsive(app, task):
    """Fresh response by the owner of this exact still-selected task version."""
    return current(app, task) and host_life.challenge(app, task) and current(app, task)


def allow_followup(app, task):
    """An ordinary text-only chat turn may share its current SDK revision.

    Read the visual claim and task atomically. Repeat at admission and reply;
    an attached renderer invalidates this chat-only lane. This is not a permit
    to change the stored visual goal or to operate the desktop.
    """
    from . import visual_progress
    try:
        with _db(app) as (db, _, __):
            return current_in(app, db, task) and not visual_progress.claimed_in(db, task) and not _marked(task)
    except (OSError, ValueError, sqlite3.Error):
        return False


def revise(app, task, text, *, source="text"):
    """Compare-and-set; a stale correction can never revive a retired task."""
    if not isinstance(task, Delegation):
        raise ValueError("missing delegation")
    _validate(task.project, text, source)
    # A valid correction is a veto even if a driver holds the write lock.
    # Failed CAS cannot reactivate this revision, and a stale marker cannot
    # affect its successor. The caller must report a failed durable revision.
    _latch(app, task, "pause")
    with _db(app, write=True) as (db, path, identity):
        if (_from_row(_row(db), path, identity, paused=True) != task
                or not host_life.valid(db, path, task.task_id)
                or task.revision >= MAX_REVISION or _marked(task, "stop")
                or task.project_stamp != _project_stamp(db, task.project)):
            raise ValueError("delegation revision retired")
        revision = task.revision + 1
        db.execute("UPDATE dsh_delegation SET revision=?,goal=?,source=?,active=1 WHERE slot=1",
                   (revision, text, source))
        revised = _from_row(_row(db), path, identity)
        if _marked(task, "stop"):
            raise ValueError("delegation stopped")
    creator = getattr(app, "_dsh_live_creator", None)
    if creator is not None and creator.task_id == task.task_id:
        creator.revision = revision
    _discard_marker(task)
    return revised


def revision_pause_confirmed(app,task):
    # A marker or a failed local write alone does not certify the old
    # original SQLite task is durably paused for the new same-root revision.
    if not isinstance(task,Delegation):return False
    try:
        with _db(app) as (db,path,identity):
            row=_row(db)
            return (bool(row) and row[-1]==2 and _from_row(row,path,identity,paused=True)==task
                    and _marked(task,"pause") and not _marked(task,"stop")
                    and task.project_stamp==_project_stamp(db,task.project) and host_life.valid(db,path,task.task_id))
    except (OSError,ValueError,sqlite3.Error):return False


def pause(app, task):
    """Speech onset retires execution immediately; only a confirmed correction can resume."""
    if not isinstance(task, Delegation):
        return False
    try:
        _latch(app, task, "pause")  # independent of the SQLite writer / in-flight driver
        with _db(app, write=True) as (db, path, identity):
            if _from_row(_row(db), path, identity, paused=True) != task:
                return False
            db.execute("UPDATE dsh_delegation SET active=2 WHERE slot=1")
        return True
    except (OSError, ValueError, sqlite3.Error):
        return False


def close_owned(app, task):
    """Revoke only the witness created here, never a replacement Host's generation."""
    local = getattr(app, "_dsh_live_creator", None)
    if (isinstance(task, Delegation) and local is not None and local.task_id == task.task_id
            and local.revision == task.revision and local.profile == task.profile_path
            and app._opened_file_id == task.profile_identity):
        local.close()


def revoke(app, task):
    """Retire the exact delegation. No success report for a busy or replaced profile."""
    if not isinstance(task, Delegation):
        return False
    # A project switch, current text-reply withdrawal, explicit new goal,
    # passive voice stop and visible stop must all revoke the same instance
    # even if the shared stop record cannot be written.
    close_owned(app, task)
    try:
        _latch(app, task, "stop")
        with _db(app, write=True) as (db, path, identity):
            if _from_row(_row(db), path, identity, paused=True) != task:
                return False
            # Stop retains only the identity, not raw user text. No replay.
            db.execute("UPDATE dsh_delegation SET active=0,goal='',original_goal='' WHERE slot=1")
        return True
    except (OSError, ValueError, sqlite3.Error):
        return False
