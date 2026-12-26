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
import threading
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
    backend_only: bool = False  # exact ordinary DSH text lane; never native authority
    # Compatibility shape for the original worker/receipt protocol. This is
    # ONLY an in-memory physical binding, not a foreground business task.
    native_only: bool = False
    _native_owner: object = field(default=None,repr=False,compare=False)


class _NativeSessionOwner:
    """Exact same-process native actor authority; never persisted as a task.

    A fresh accepted original Root/Freefall scope supplies current and fresh
    Host confirmation. The opaque id is solely the actual native Bind and
    existing input receipt epoch, never the original Brain business task id.
    """
    def __init__(self,app,epoch,current,confirm,*,portal_original=False):
        self.app=app;self.epoch=epoch;self.current=current;self.confirm=confirm
        self.portal_original=portal_original
        self.task=None;self.revoked=threading.Event();self.closed=threading.Event()


_native_lock=threading.RLock()


def _own_native(app,task):
    owner=getattr(task,"_native_owner",None)
    return (owner if type(task) is Delegation and task.native_only is True and task.backend_only is False
        and type(owner) is _NativeSessionOwner and owner.app is app and owner.task is task
        and getattr(app,"_native_session_owner",None) is owner and not owner.closed.is_set() else None)


def is_original_portal_task(task):
    # Classification of the exact native adapter object only, not a permit.
    owner=getattr(task,"_native_owner",None)
    return (type(task) is Delegation and task.native_only is True and task.backend_only is False
        and type(owner) is _NativeSessionOwner and owner.task is task and owner.portal_original is True)


def is_original_portal_owner(app,task):
    return is_original_portal_task(task) and _own_native(app,task) is task._native_owner


def native_lifetime_current(app,task):
    """Original transport lifetime only; not a journal or input permit.

    The exact live native actor and real profile identity are independent of
    a concurrent memory database transaction. Actual device/readback gates
    still use current_in/current and the original safety journal.
    """
    try:
        owner=_own_native(app,task)
        if owner is not None and owner.portal_original:
            # Actual same local original session owner, independent of memory
            # files/epoch. The real Portal/native current and Stop are separate.
            return bool(not owner.revoked.is_set() and owner.current() is True
                and _own_native(app,task) is owner and not owner.revoked.is_set())
        return bool(owner is not None and not owner.revoked.is_set() and not _marked(task)
            and _scope(app)==(task.profile_path,task.profile_identity) and owner.current() is True
            and _own_native(app,task) is owner and not owner.revoked.is_set() and not _marked(task))
    except Exception:return False


def _native_profile_in(app,db,task,owner):
    path,identity=_scope(app)
    main=next((row[2] for row in db.execute("PRAGMA database_list") if row[1]=="main"),"")
    return (main and Path(main).resolve()==path.resolve() and (path,identity)==(task.profile_path,task.profile_identity)
        and _project_stamp(db,task.project)==task.project_stamp
        and db.execute("SELECT epoch FROM chat_epoch WHERE k=1").fetchone()==(owner.epoch,))


def _native_current_in(app,db,task):
    try:
        owner=_own_native(app,task)
        if owner is not None and owner.portal_original:return native_lifetime_current(app,task)
        return bool(owner is not None and not owner.revoked.is_set() and not _marked(task)
            and _native_profile_in(app,db,task,owner) and owner.current() is True
            and _own_native(app,task) is owner and not owner.revoked.is_set() and not _marked(task)
            and _scope(app)==(task.profile_path,task.profile_identity))
    except Exception:return False


def start_native_session(app,project,text,*,source,expected_stamp,expected_chat_epoch,owner_current,owner_confirm,portal_original=False):
    """Bind one actual native active segment, not an original business task.

    No old foreground row is consulted, created, replaced or revoked. Root
    still supplies the actual accepted original scope, and native worker
    admission, Portal, source/review, effect journal and Stop remain separate.
    """
    if project is not None:dsh_project.validate(project)
    if (type(text) is not str or not text.strip() or "\x00" in text or type(source) is not str or source not in _SOURCES
            or type(portal_original) is not bool or not portal_original and type(expected_chat_epoch) is not int
            or not callable(owner_current) or not callable(owner_confirm)):
        raise ValueError("actual native scope and owner required")
    if portal_original:
        # The legacy shape is only a local native binding identifier. Actual
        # original computer controls have no memory profile/epoch admission.
        if owner_current() is not True:raise ValueError("native owner changed")
        path,identity=app.path,app._opened_file_id
        expected_stamp=expected_chat_epoch=None
    else:
        with _db(app) as (db,path,identity):
            if (_project_stamp(db,project)!=expected_stamp or db.execute("SELECT epoch FROM chat_epoch WHERE k=1").fetchone()!=(expected_chat_epoch,)
                    or owner_current() is not True):raise ValueError("native owner or profile changed")
    owner=_NativeSessionOwner(app,expected_chat_epoch,owner_current,owner_confirm,portal_original=portal_original)
    task=Delegation(secrets.token_hex(16),1,project,text,source,path,identity,text,source,expected_stamp,native_only=True,_native_owner=owner)
    owner.task=task
    with _native_lock:
        if getattr(app,"_native_session_owner",None) is not None:
            raise ValueError("previous native segment not retired")
        app._native_session_owner=owner
    try:
        if not current(app,task):raise ValueError("native owner changed")
        return task
    except BaseException:
        retire_native_session(app,task);raise


def confirm_native_session(app,task,*,final=False):
    # A fresh actual owner response after native readiness, never a cached
    # previous grant/receipt. Caller preserves existing short write aperture.
    if type(final) is not bool:return False
    try:
        owner=_own_native(app,task)
        return bool(owner is not None and not owner.revoked.is_set() and current(app,task)
            and owner.confirm() is True and _own_native(app,task) is owner and current(app,task))
    except Exception:return False


def native_revoked_in(app,db,task):
    """Exact local Stop only: NOT a physical release or task result."""
    try:
        owner=_own_native(app,task)
        return bool(owner is not None and owner.revoked.is_set() and _native_profile_in(app,db,task,owner))
    except (OSError,ValueError,TypeError,sqlite3.Error):return False


def retire_native_session(app,task):
    """Actor's actual terminal path retires its in-memory binding only.

    This does not clear an input hold, claim OS release or authorize any
    subsequent input. The existing physical marker/worker closure still
    governs whether a later real operation may use the native grant.
    """
    with _native_lock:
        owner=_own_native(app,task)
        if owner is None:return False
        owner.revoked.set();owner.closed.set()
        if getattr(app,"_native_session_owner",None) is owner:app._native_session_owner=None
        return True


def _revoke_native(app,task):
    with _native_lock:
        owner=_own_native(app,task)
        if owner is None:return False
        owner.revoked.set()  # immediate even if profile/disk unavailable
        if owner.portal_original:return True  # real local veto, not a memory/archive write
    try:
        _latch(app,task,"stop")
        return True
    except (OSError,ValueError,sqlite3.Error):return False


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
    if kind=="stop" and type(task) is Delegation and task.native_only is True:
        owner=task._native_owner
        if type(owner) is _NativeSessionOwner and owner.task is task and owner.revoked.is_set():return True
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
def _db(app, *, write=False, projection=False,create_foreground=True):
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
            if create_foreground:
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


def _from_row(row, path, identity, *, paused=False,backend=False):
    if row is None or row[-1] not in ((1, 2) if paused else (1,)):
        return None
    task_id, revision, project, goal, source, original, original_source, stamp, _ = row
    if type(task_id) is not str or not re.fullmatch(r"[0-9a-f]{32}", task_id):
        raise ValueError("invalid delegation id")
    if type(revision) is not int or not 1 <= revision <= MAX_REVISION:
        raise ValueError("invalid delegation revision")
    _validate(project, goal, source)
    _validate(project, original, original_source)
    return Delegation(task_id, revision, project, goal, source, path, identity, original, original_source, stamp,backend_only=backend)


def _project_stamp(db, project):
    if project is None or not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='dsh_handoff'").fetchone():
        return None
    row = db.execute("SELECT revision FROM dsh_handoff WHERE project=?", (project,)).fetchone()
    return row[0] if row else None


def start(app, project, text, *, source="text", expected_stamp=_UNSET, can_tick=None,expected_predecessor=_UNSET,expected_chat_epoch=_UNSET,expected_stale_visual=None):
    """Explicit new goal retires the prior foreground delegation atomically."""
    _validate(project, text, source)
    path, _ = _scope(app)
    owner = host_life.Owner(path, secrets.token_hex(16), can_tick)
    try:
        with _db(app, write=True) as (db, path, identity):
            old = _from_row(_row(db), path, identity, paused=True)
            if expected_chat_epoch is not _UNSET and db.execute("SELECT epoch FROM chat_epoch WHERE k=1").fetchone()!=(expected_chat_epoch,):
                raise ValueError("root dialogue context changed")
            # Explicit natural successor may only retire its exact completed
            # predecessor (or a genuinely empty stopped slot). Catch a
            # different Host's replacement in this SAME write transaction.
            if expected_stale_visual is not None:
                # Only an actual new Root goal captured this exact settled
                # predecessor before model/direct routing. Recheck the
                # complete positive retirement witness under this SAME CAS.
                from . import task_history
                if (expected_predecessor is not None or expected_stamp is _UNSET or expected_chat_epoch is _UNSET
                        or type(expected_stale_visual) is not task_history.RetiredVisualPredecessor
                        or old!=expected_stale_visual.task
                        or task_history.retired_zero_submit_visual_in(app,db,path,identity,project)!=expected_stale_visual):
                    raise ValueError("retired visual predecessor changed")
            elif expected_predecessor is not _UNSET and (old!=expected_predecessor or (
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
    if type(task) is Delegation and task.native_only is True:
        return _native_current_in(app,db,task)
    if not isinstance(task, Delegation) or task.backend_only is not False:
        return False  # a backend-only row can never grant native/visual authority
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
    if type(task) is Delegation and task.native_only is True:return "active" if current(app,task) else None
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
    if type(task) is Delegation and task.native_only is True:
        owner=_own_native(app,task)
        return owner is not None and owner.revoked.is_set()
    if not isinstance(task, Delegation):
        return False
    try:
        with _db(app) as (db, path, identity):
            return _from_row(_row(db), path, identity, paused=True) == task and _marked(task, "stop")
    except (OSError, ValueError, sqlite3.Error):
        return False


def current(app, task):
    if not isinstance(task, Delegation) or task.backend_only is not False:
        return False
    try:
        if task.native_only is True:
            if is_original_portal_task(task):return native_lifetime_current(app,task)
            with _db(app) as (db,_,__):return _native_current_in(app,db,task)
        return latest(app, task.project) == task
    except (OSError, ValueError, sqlite3.Error):
        return False


def responsive(app, task):
    """Fresh response by the owner of this exact still-selected task version."""
    if type(task) is Delegation and task.native_only is True:return confirm_native_session(app,task)
    return current(app, task) and host_life.challenge(app, task) and current(app, task)


def allow_followup(app, task, *, expected_chat_epoch=_UNSET):
    """An ordinary text-only chat turn may share its current SDK revision.

    Read the visual claim and task atomically. Repeat at admission and reply;
    an attached renderer invalidates this chat-only lane. This is not a permit
    to change the stored visual goal or to operate the desktop.
    """
    from . import visual_progress
    if type(task) is Delegation and task.native_only is True:return False
    try:
        with _db(app) as (db, _, __):
            return (current_in(app, db, task) and not visual_progress.claimed_in(db, task) and not _marked(task)
                and (expected_chat_epoch is _UNSET or db.execute("SELECT epoch FROM chat_epoch WHERE k=1").fetchone()==(expected_chat_epoch,)))
    except (OSError, ValueError, sqlite3.Error):
        return False


def revise(app, task, text, *, source="text"):
    """Compare-and-set; a stale correction can never revive a retired task."""
    if not isinstance(task, Delegation) or task.backend_only is not False or task.native_only is not False:
        raise ValueError("missing foreground delegation")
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


def pause(app, task):
    """Speech onset retires execution immediately; only a confirmed correction can resume."""
    if not isinstance(task, Delegation) or task.native_only is True:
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
    if type(task) is Delegation and task.native_only is True:
        retire_native_session(app,task);return
    backend=isinstance(task,Delegation) and task.backend_only is True
    creators=getattr(app,"_dsh_backend_creators",{}) if backend else {}
    local=creators.get(task.task_id) if backend else None
    if local is None:local=getattr(app,"_dsh_backend_creator" if backend else "_dsh_live_creator",None)
    if (isinstance(task, Delegation) and local is not None and local.task_id == task.task_id
            and local.revision == task.revision and local.profile == task.profile_path
            and app._opened_file_id == task.profile_identity):
        local.close()
        if backend and creators.get(task.task_id) is local:creators.pop(task.task_id,None)


def revoke(app, task):
    """Retire the exact delegation. No success report for a busy or replaced profile."""
    if type(task) is Delegation and task.native_only is True:return _revoke_native(app,task)
    if not isinstance(task, Delegation):
        return False
    # A project switch, current text-reply withdrawal, explicit new goal,
    # passive voice stop and visible stop must all revoke the same instance
    # even if the shared stop record cannot be written.
    close_owned(app, task)
    try:
        _latch(app, task, "stop")
        with _db(app, write=True) as (db, path, identity):
            backend=task.backend_only is True
            row=_backend_row(db,task.task_id) if backend else _row(db)
            if _from_row(row, path, identity, paused=True,backend=backend) != task:
                return False
            # Stop retains only the identity, not raw user text. No replay.
            if backend:
                db.execute("UPDATE dsh_backend_delegation SET active=0,goal='',original_goal='' WHERE task_id=? AND revision=?",(task.task_id,task.revision))
            else:db.execute("UPDATE dsh_delegation SET active=0,goal='',original_goal='' WHERE slot=1")
        return True
    except (OSError, ValueError, sqlite3.Error):
        return False


def _backend_row(db,task_id=None):
    # Separate ordinary text identity in the same authoritative profile; no
    # native state, pixels, input, credentials or second memory store.
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='dsh_backend_delegation'").fetchone():return None
    query="SELECT task_id,revision,project,goal,source,original_goal,original_source,project_stamp,active FROM dsh_backend_delegation"
    rows=db.execute(query+(" WHERE slot=1" if task_id is None else " WHERE task_id=?"),() if task_id is None else (task_id,)).fetchall()
    return rows[0] if len(rows)==1 else None


def retire_physical_unknown(app,task):
    """Local irreversible veto of the exact old scope, never clearing its row/receipt.

    Does not establish physical release or say the previous operation stopped.
    """
    if not isinstance(task,Delegation) or task.backend_only is not False:return False
    if task.native_only is True:return _revoke_native(app,task)
    try:
        _latch(app,task,"stop")
        close_owned(app,task)
        return True
    except (OSError,ValueError,sqlite3.Error):return False



def start_recovered_visual(app,project,text,*,source,expected_stamp,expected_chat_epoch,recovery,release_current,can_tick,user_text,permit_same_no_submit=False,observation_current=None,existing_focus_current=None):
    """A genuinely fresh visual goal after a known-release UNKNOWN result.

    Original unknown result and the old irreversible veto stay intact. Only
    the exact selected, inactive predecessor may be displaced. Local fresh
    capability + same SQLite epoch/stamp and explicit new user intent do NOT
    replace the original real GTK/OS authorization of the successor.
    """
    from . import task_history
    _validate(project,text,source)
    if (type(recovery) is not task_history.VisualRecovery or not callable(release_current)
            or type(user_text) is not str or not user_text.strip() or type(expected_chat_epoch) is not int
            or type(permit_same_no_submit) is not bool or release_current() is not True):raise ValueError("known native release required")
    old=recovery.task
    path,identity=_scope(app)
    if ((path,identity)!=(old.profile_path,old.profile_identity) or old.project!=project
            or old.project_stamp!=expected_stamp):raise ValueError("old visual owner changed")
    hashes={task_history._visual_goal_hash(text),task_history._visual_goal_hash(user_text)}
    same=(task_history._visual_goal_hash(old.goal) in hashes or task_history._visual_goal_hash(old.original_goal) in hashes)
    # Only the trusted current Root's exact no-input observation or verified
    # existing-window-only activation scope may share a historical goal hash without replaying launch or generic input. It still
    # requires actual lease release, exact original CAS and no native input
    # authority. Existing receipts/holds and retirement hashes stay intact.
    observe_only=callable(observation_current) and observation_current() is True
    focus_existing=callable(existing_focus_current) and existing_focus_current() is True
    if observation_current is not None and not observe_only or existing_focus_current is not None and not focus_existing or observe_only and focus_existing:
        raise ValueError("restricted visual scope changed")
    restricted=observe_only or focus_existing
    if None in hashes or same and not (permit_same_no_submit and recovery.no_submit is True or restricted):
        raise ValueError("old unknown visual goal must not be replayed")
    owner=host_life.Owner(path,secrets.token_hex(16),can_tick)
    try:
        with _db(app,write=True) as (db,path,identity):
            actual=task_history.visual_recovery_candidate_in(app,db,path,identity,project)
            if (actual!=recovery or same and not (permit_same_no_submit and actual is not None and actual.no_submit is True or restricted)
                    or _project_stamp(db,project)!=expected_stamp
                    or db.execute("SELECT epoch FROM chat_epoch WHERE k=1").fetchone()!=(expected_chat_epoch,)
                    or task_history._retired_visual_goal_in(db,project,text,user_text) and not restricted
                    or observe_only and observation_current() is not True
                    or focus_existing and existing_focus_current() is not True
                    or release_current() is not True):raise ValueError("visual recovery owner or release changed")
            # Preserve this old per-revision veto even when old liveness has
            # already expired; never discard it when writing the successor.
            _latch(app,old,"stop")
            task=Delegation(owner.task_id,1,project,text,source,path,identity,text,source,expected_stamp)
            task_history._record_visual_retirement(db,recovery,task)
            db.execute("INSERT OR REPLACE INTO dsh_delegation VALUES(1,?,?,?,?,?,?,?,?,1)",
                (task.task_id,task.revision,project,text,source,text,source,expected_stamp))
            owner.bind(db)
        owner.start(app)
    except BaseException:
        owner.close();raise
    prior=getattr(app,"_dsh_live_creator",None);app._dsh_live_creator=owner
    if prior is not None:prior.close()
    return task


def start_backend(app,project,text,*,source,expected_stamp,physical_fence,expected_predecessor,expected_chat_epoch,can_tick):
    """Only a separately authorized ordinary DSH task after a durable visual
    unknown. Keep the original foreground row, receipt, veto and native gates.
    A new backend task is NOT a way to revise/replay unknown physical work.
    """
    from . import task_history,backend_registry
    _validate(project,text,source)
    if type(physical_fence) is not tuple or len(physical_fence)!=4:raise ValueError("missing visual fence")
    with _db(app) as (db,path,identity):
        if backend_registry.is_many(db):raise ValueError("use independent backend registry")
        if task_history.visual_fence_in(app,db,project)!=physical_fence:raise ValueError("visual fence changed")
        old_row=_row(db)
        if text.strip() in (old_row[3].strip(),old_row[6].strip()):raise ValueError("unknown visual goal cannot be replayed")
        physical=_from_row(old_row,path,identity,paused=True)
    if physical is not None and not retire_physical_unknown(app,physical):raise ValueError("visual veto unknown")
    owner=host_life.Owner(path,secrets.token_hex(16),can_tick,backend=True)
    try:
        with _db(app,write=True) as (db,path,identity):
            physical_row=_row(db)
            if backend_registry.is_many(db):raise ValueError("use independent backend registry")
            if (task_history.visual_fence_in(app,db,project)!=physical_fence
                    or physical_row is None or text.strip() in (physical_row[3].strip(),physical_row[6].strip())
                    or physical is not None and not _marked(physical,"stop")
                    or db.execute("SELECT epoch FROM chat_epoch WHERE k=1").fetchone()!=(expected_chat_epoch,)
                    or _project_stamp(db,project)!=expected_stamp):raise ValueError("owner or visual fence changed")
            old=_from_row(_backend_row(db),path,identity,paused=True,backend=True)
            if old!=expected_predecessor or old is not None and (_marked(old) or not host_life.valid(db,path,old.task_id,backend=True)):
                raise ValueError("backend predecessor changed")
            if old is not None and not old.backend_only:raise ValueError("foreign backend")
            task=Delegation(owner.task_id,1,project,text,source,path,identity,text,source,expected_stamp,backend_only=True)
            db.execute("""CREATE TABLE IF NOT EXISTS dsh_backend_delegation(
                slot INTEGER PRIMARY KEY CHECK(slot=1),task_id TEXT NOT NULL,revision INTEGER NOT NULL,
                project TEXT,goal TEXT NOT NULL,source TEXT NOT NULL,original_goal TEXT NOT NULL,
                original_source TEXT NOT NULL,project_stamp TEXT,active INTEGER NOT NULL CHECK(active IN (0,1,2)))""")
            db.execute("INSERT OR REPLACE INTO dsh_backend_delegation VALUES(1,?,?,?,?,?,?,?,?,1)",
                (task.task_id,task.revision,project,text,source,text,source,expected_stamp))
            owner.bind(db)
        owner.start(app)
    except BaseException:
        owner.close();raise
    prior=getattr(app,"_dsh_backend_creator",None);app._dsh_backend_creator=owner
    if prior is not None:prior.close()
    if old is not None:_discard_marker(old)
    return task


def text_current_in(app,db,task):
    if not isinstance(task,Delegation) or task.native_only is True:return False
    if task.backend_only is False:return current_in(app,db,task)
    if task.backend_only is not True:return False
    try:
        path,identity=_scope(app)
        main=next((row[2] for row in db.execute("PRAGMA database_list") if row[1]=="main"),"")
        if not main or Path(main).resolve()!=path.resolve():return False
        good=(not _marked(task) and _from_row(_backend_row(db,task.task_id),path,identity,backend=True)==task
            and task.project_stamp==_project_stamp(db,task.project) and host_life.valid(db,path,task.task_id,backend=True))
        _check(app,path,identity)
        return good and not _marked(task)
    except (OSError,ValueError,sqlite3.Error):return False


def text_current(app,task):
    if not isinstance(task,Delegation) or task.native_only is True:return False
    if task.backend_only is False:return current(app,task)
    try:
        with _db(app) as (db,_,__):return text_current_in(app,db,task)
    except (OSError,ValueError,sqlite3.Error):return False


def text_state(app,task):
    if not isinstance(task,Delegation) or task.native_only is True:return None
    if task.backend_only is False:return state(app,task)
    return "active" if text_current(app,task) else None


def text_stop_pending(app,task):
    if not isinstance(task,Delegation) or task.native_only is True:return False
    if task.backend_only is False:return stop_pending(app,task)
    try:
        with _db(app) as (db,path,identity):
            return _from_row(_backend_row(db,task.task_id),path,identity,paused=True,backend=True)==task and _marked(task,"stop")
    except (OSError,ValueError,sqlite3.Error):return False


def text_allow_followup(app,task,*,expected_chat_epoch=_UNSET):
    if not isinstance(task,Delegation) or task.native_only is True:return False
    if task.backend_only is False:return allow_followup(app,task,expected_chat_epoch=expected_chat_epoch)
    try:
        with _db(app) as (db,_,__):
            return (text_current_in(app,db,task) and (expected_chat_epoch is _UNSET or db.execute("SELECT epoch FROM chat_epoch WHERE k=1").fetchone()==(expected_chat_epoch,)))
    except (OSError,ValueError,sqlite3.Error):return False


def revise_active_text(app,task,text,*,source,expected_stamp,expected_chat_epoch):
    """Private exact active ordinary Host revision, under its live wire lock.
    Veto the old version before SQLite; no new operation or retry if CAS fails.
    Backend-only text never gains the original physical slot's authority.
    """
    if not isinstance(task,Delegation) or task.native_only is True:raise ValueError("missing ordinary delegation")
    _validate(task.project,text,source)
    if not text_current(app,task):raise ValueError("ordinary delegation retired")
    _latch(app,task,"pause")
    backend=task.backend_only is True
    with _db(app,write=True) as (db,path,identity):
        row=_backend_row(db,task.task_id) if backend else _row(db)
        if (_from_row(row,path,identity,paused=True,backend=backend)!=task or row[-1]!=1
            or not host_life.valid(db,path,task.task_id,**({"backend":True} if backend else {}))
            or task.revision>=MAX_REVISION or _marked(task,"stop")
            or _project_stamp(db,task.project)!=expected_stamp or task.project_stamp!=expected_stamp
            or db.execute("SELECT epoch FROM chat_epoch WHERE k=1").fetchone()!=(expected_chat_epoch,)):
            raise ValueError("ordinary revision changed")
        if not backend:
            from . import visual_progress
            if visual_progress.claimed_in(db,task):raise ValueError("ordinary text amendment has a separate visual owner")
        table="dsh_backend_delegation" if backend else "dsh_delegation"
        revision=task.revision+1
        changed=db.execute(f"UPDATE {table} SET revision=?,goal=?,source=? WHERE task_id=? AND revision=?",
                           (revision,text,source,task.task_id,task.revision)).rowcount
        if changed!=1 or _marked(task,"stop"):raise ValueError("ordinary revision retired")
        actual=_backend_row(db,task.task_id) if backend else _row(db)
        revised=_from_row(actual,path,identity,backend=backend)
        if revised is None or revised.revision!=revision:raise ValueError("revision not current")
    creator=(getattr(app,"_dsh_backend_creators",{}).get(task.task_id) if backend else None) or getattr(app,"_dsh_backend_creator" if backend else "_dsh_live_creator",None)
    if creator is not None and creator.task_id==task.task_id:creator.revision=revision
    # The old revision is already atomically retired, never clear another.
    _discard_marker(task)
    return revised
