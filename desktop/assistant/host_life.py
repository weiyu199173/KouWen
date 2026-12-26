"""Private, per-creator liveness witness for an already-authorized foreground task.

A lock is immediate evidence against an exited owner, not evidence of progress.
A short monotonic pulse detects a stopped owner; a missed deadline never renews
this generation. Neither witness, nor a task identifier, grants input permission.
"""
from contextlib import closing
import os
import re
import secrets
import sqlite3
import stat
import struct
import threading
import time
import weakref

# The independent owner connection must not borrow a transaction of the
# profile or a device. Readers take NO writer lock, even when the owner died.
_connect = sqlite3.connect
TTL_NS = 2_000_000_000
PERIOD = .045
RENEW_NS = 400_000_000
CHALLENGE_SECONDS = .65
FINAL_SECONDS = .080  # local only, after native/X readiness; deny a late reply
_REQUEST = struct.Struct('!Q16s')
_sleep = time.sleep  # bounded polling; unaffected by a UI animation callback
_STAMP = struct.Struct("!QQ")


def _identity(st):
    if st.st_ino <= 0 or st.st_dev < 0:
        raise ValueError("file instance identity unavailable")
    return f"{st.st_dev:x}:{st.st_ino:x}"


def _regular(path, expected):
    st = path.lstat()
    return stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and _identity(st) == expected


def _paths(profile, nonce):
    if type(nonce) is not str or re.fullmatch(r"[0-9a-f]{32}", nonce) is None:
        raise ValueError("invalid owner generation")
    return tuple(profile.parent / (".dsh-life-" + nonce + suffix) for suffix in (".lock", ".pulse"))


class Owner:
    """Only the creator can hold/renew this generation. Never adopt an old row."""
    def __init__(self, profile, task_id, can_tick, *, backend=False,many=False):
        if type(backend) is not bool or type(many) is not bool or many and not backend:raise ValueError("exact owner lane")
        self.backend,self.many=backend,many
        self.profile, self.task_id, self.can_tick = profile, task_id, can_tick
        self.profile_id = _identity(profile.lstat())
        self.revision = 1
        self.nonce, self.pid = secrets.token_hex(16), os.getpid()
        self.ended = threading.Event()
        self.guard = threading.Lock()
        self.db = self.fd = None
        self.files = []
        self.finalizer = None
        lock_path, pulse_path = _paths(profile, self.nonce)
        try:
            for path in (lock_path, pulse_path):
                fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
                try:
                    identity = _identity(os.fstat(fd))
                except BaseException:
                    os.close(fd)
                    raise
                self.files.append((path, identity))
                if path == pulse_path:
                    self.fd = fd
                else:
                    os.close(fd)
            self.db = _connect(lock_path.as_uri()+"?mode=rw", uri=True, timeout=0, check_same_thread=False)
            self.db.execute("CREATE TABLE owner (unused INTEGER)")
            # Rollback-journal EXCLUSIVE prevents normal readers; killed
            # processes lose their kernel lock regardless of persisted bytes.
            if self.db.execute("PRAGMA journal_mode").fetchone() != ("delete",):
                raise ValueError("unsupported owner lock")
            self.db.execute("BEGIN EXCLUSIVE")
            self.last = time.monotonic_ns()
            os.ftruncate(self.fd, _STAMP.size + 2*_REQUEST.size)
            self._write(self.last)
        except BaseException:
            self.close()
            raise

    def _write(self, now):
        os.lseek(self.fd, 0, os.SEEK_SET)
        if os.write(self.fd, _STAMP.pack(now, now)) != _STAMP.size:
            raise OSError("incomplete owner pulse")
        self.last = now

    def bind(self, db):
        table="dsh_backend_host_life" if self.backend else "dsh_host_life"
        if self.many:
            # The registry validated/migrated this exact table in the caller's
            # original transaction. Never replace another task's witness.
            db.execute("INSERT INTO dsh_backend_host_life(task_id,nonce,profile_id,lock_id,pulse_id) VALUES(?,?,?,?,?)",
                       (self.task_id,self.nonce,self.profile_id,self.files[0][1],self.files[1][1]))
            return
        db.execute(f"""CREATE TABLE IF NOT EXISTS {table}(
            slot INTEGER PRIMARY KEY CHECK(slot=1), task_id TEXT NOT NULL, nonce TEXT NOT NULL,
            profile_id TEXT NOT NULL, lock_id TEXT NOT NULL, pulse_id TEXT NOT NULL)""")
        db.execute(f"INSERT OR REPLACE INTO {table} VALUES(1,?,?,?,?,?)",
                   (self.task_id, self.nonce, self.profile_id, self.files[0][1], self.files[1][1]))

    def start(self, app):
        self.finalizer = weakref.finalize(app, self.close)
        threading.Thread(target=self._pulse, name="kouwen-task-liveness", daemon=True).start()

    def _pulse(self):
        answered, hot_until = None, 0.0
        try:
            while not self.ended.wait(.005 if time.monotonic() < hot_until else PERIOD):
                with self.guard:
                    now = time.monotonic_ns()
                    if (self.ended.is_set() or os.getpid() != self.pid or
                            not 0 <= now-self.last < TTL_NS):
                        break
                    # Sample first. Only THEN can the original Host attest its
                    # in-memory revision/stop state. The database cannot speak
                    # for a frozen, paused or superseded command lane.
                    os.lseek(self.fd, _STAMP.size, os.SEEK_SET)
                    ask = os.read(self.fd, _REQUEST.size)
                    revision = _REQUEST.unpack(ask)[0] if len(ask) == _REQUEST.size else 0
                    fresh = revision > 0 and ask != answered
                    if not fresh and now-self.last < RENEW_NS:
                        continue
                    if not _regular(self.profile, self.profile_id):
                        break
                    # Idle pulses NEVER read/lock the main profile: even a
                    # short rollback-journal reader can spoil its zero-wait
                    # stop/commit. A paused but responsive Host can heartbeat.
                    if self.can_tick is not None and not self.can_tick(self.task_id, None):
                        continue
                    now = time.monotonic_ns()
                    if not 0 <= now-self.last < TTL_NS:
                        break
                    if now-self.last >= RENEW_NS:
                        self._write(now)
                    if fresh and revision == self.revision and (
                            self.can_tick is None or self.can_tick(self.task_id, revision)):
                        if self.ended.is_set() or not 0 <= time.monotonic_ns()-self.last < TTL_NS:
                            break
                        os.lseek(self.fd, _STAMP.size + _REQUEST.size, os.SEEK_SET)
                        if os.write(self.fd, ask) != _REQUEST.size:
                            break
                        answered = ask
                        hot_until = time.monotonic() + .25
        except (OSError, sqlite3.Error, ValueError):
            pass
        finally:
            self.close()

    def close(self):
        self.ended.set()
        with self.guard:
            if self.db is not None:
                self.db.close()
                self.db = None
            if self.fd is not None:
                os.close(self.fd)
                self.fd = None
            # Never unlink someone else's replacement, or on a forked copy.
            if os.getpid() == self.pid:
                for path, expected in self.files:
                    try:
                        if _regular(path, expected):
                            path.unlink()
                    except (OSError, ValueError):
                        pass
            self.files = []
            if self.finalizer is not None:
                self.finalizer.detach()
                self.finalizer = None


def valid(db, profile, task_id, *, backend=False):
    """Local non-waiting veto. No PID signalling, promotion or stale-lock takeover."""
    try:
        if type(backend) is not bool:return False
        table="dsh_backend_host_life" if backend else "dsh_host_life"
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(table,)).fetchone():
            return False  # Legacy active rows are evidence, not live authority.
        rows = db.execute(f"""SELECT nonce,profile_id,lock_id,pulse_id FROM {table}
            WHERE {'task_id=?' if backend else 'slot=1 AND task_id=?'}""",(task_id,)).fetchall()
        if len(rows)!=1:return False
        row=rows[0]
        if not _regular(profile, row[1]):
            return False
        lock, pulse = _paths(profile, row[0])
        if not _regular(lock, row[2]) or not _regular(pulse, row[3]):
            return False
        with pulse.open("rb", buffering=0) as fp:
            if _identity(os.fstat(fp.fileno())) != row[3]:
                return False
            raw = fp.read(_STAMP.size)
        if len(raw) != _STAMP.size:
            return False
        start, repeat = _STAMP.unpack(raw)
        if start != repeat or not 0 <= time.monotonic_ns()-start < TTL_NS:
            return False
        with closing(_connect(lock.as_uri()+"?mode=ro", uri=True, timeout=0)) as probe:
            try:
                probe.execute("SELECT name FROM sqlite_master LIMIT 1").fetchone()
            except sqlite3.OperationalError as busy:
                if getattr(busy, "sqlite_errorcode", None) != sqlite3.SQLITE_BUSY:
                    return False
            else:
                return False  # EXCLUSIVE hold vanished; recent pulse cannot replace it
        return (_regular(profile,row[1]) and _regular(lock,row[2]) and _regular(pulse,row[3])
                and 0 <= time.monotonic_ns()-start < TTL_NS)
    except (OSError, ValueError, sqlite3.Error, struct.error):
        return False


def retired_foreground_witness(db,profile,task_id):
    """Positive original foreground-owner retirement, never mere TTL failure.

    The original exact owner row must still describe this profile. Clean
    close removes both files; a crashed owner's surviving exact files need
    both an expired intact pulse and proof its kernel EXCLUSIVE is gone.
    No writer lock, adoption, reactivation or deletion of old owner files.
    """
    try:
        if type(task_id) is not str or re.fullmatch(r"[0-9a-f]{32}",task_id) is None:return None
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='dsh_host_life'").fetchone():return None
        rows=db.execute("SELECT nonce,profile_id,lock_id,pulse_id FROM dsh_host_life WHERE slot=1 AND task_id=?",(task_id,)).fetchall()
        if len(rows)!=1:return None
        nonce,profile_id,lock_id,pulse_id=rows[0]
        if any(type(v) is not str or re.fullmatch(r"[0-9a-f]+:[0-9a-f]+",v) is None
               for v in (profile_id,lock_id,pulse_id)):return None
        if not _regular(profile,profile_id):return None
        lock,pulse=_paths(profile,nonce)
        def missing(path):
            try:path.lstat();return None
            except FileNotFoundError:return True
        missing_lock,missing_pulse=missing(lock),missing(pulse)
        if missing_lock or missing_pulse:
            return rows[0] if missing_lock and missing_pulse and _regular(profile,profile_id) and missing(lock) and missing(pulse) else None
        if not _regular(lock,lock_id) or not _regular(pulse,pulse_id):return None
        def pulse_bytes():
            with pulse.open("rb",buffering=0) as fp:
                if _identity(os.fstat(fp.fileno()))!=pulse_id:return None
                return fp.read(_STAMP.size)
        raw=pulse_bytes()
        if raw is None or len(raw)!=_STAMP.size:return None
        start,repeat=_STAMP.unpack(raw)
        if start!=repeat or time.monotonic_ns()-start<TTL_NS:return None
        # The original real Owner holds this exact database EXCLUSIVE.
        # A stalled live owner still refuses the read, even after its TTL.
        with closing(_connect(lock.as_uri()+"?mode=ro",uri=True,timeout=0)) as probe:
            if probe.execute("SELECT name FROM sqlite_master WHERE name='owner'").fetchone()!=("owner",):return None
        return rows[0] if (_regular(profile,profile_id) and _regular(lock,lock_id)
                and _regular(pulse,pulse_id) and pulse_bytes()==raw) else None
    except (OSError,ValueError,TypeError,sqlite3.Error,struct.error):return None


def challenge(app, task, *, final=False):
    """Demand a *new* response after this approval, not a cached pulse.

    Regular confirmation stays outside all device gates. A final short local
    acknowledgement can only read the profile under an existing RESERVED
    writer fence (no remote, user or external-device call). Failure refuses
    instead of retrying; the owner never waits for a Host lock. Overlapping requests may veto;
    a response to another question/generation can never authorize this one.
    """
    path = app.path
    end = time.monotonic() + (FINAL_SECONDS if final else CHALLENGE_SECONDS)
    try:
        if not app._profile_file_current(path) or app._opened_file_id != task.profile_identity:
            return False
        with closing(_connect(path.as_uri()+"?mode=ro", uri=True, timeout=0)) as db:
            if not valid(db, path, task.task_id):
                return False
            row = db.execute("SELECT nonce,pulse_id FROM dsh_host_life WHERE slot=1 AND task_id=?",
                             (task.task_id,)).fetchone()
        if row is None:
            return False
        _, pulse = _paths(path, row[0])
        question = _REQUEST.pack(task.revision, secrets.token_bytes(16))
        if time.monotonic() >= end:
            return False
        fd = os.open(pulse, os.O_RDWR | getattr(os, "O_NOFOLLOW", 0))
        try:
            if not _regular(pulse, row[1]) or _identity(os.fstat(fd)) != row[1]:
                return False
            os.lseek(fd, _STAMP.size, os.SEEK_SET)
            if os.write(fd, question) != len(question):
                return False
            while time.monotonic() < end:
                os.lseek(fd, _STAMP.size + _REQUEST.size, os.SEEK_SET)
                if os.read(fd, _REQUEST.size) == question:
                    with closing(_connect(path.as_uri()+"?mode=ro", uri=True, timeout=0)) as db:
                        return (time.monotonic() < end and app._profile_file_current(path)
                                and valid(db,path,task.task_id) and time.monotonic() < end)
                _sleep(.004 if final else .01)
        finally:
            os.close(fd)
    except (OSError, ValueError, sqlite3.Error):
        pass
    return False
