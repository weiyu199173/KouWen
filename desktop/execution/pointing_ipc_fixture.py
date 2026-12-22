"""Opt-in first-party counter fixture: no browser launch, network or model actions."""
from contextlib import closing, contextmanager
from dataclasses import dataclass, field
from enum import Enum
from multiprocessing import get_context
from pathlib import Path
import re
import secrets
import sqlite3
from tempfile import TemporaryDirectory
from threading import Lock
from time import monotonic

from .pointing_probe import Hit


_BOUND_SECONDS = 2
_GRANT_SECONDS, _TICKET_SECONDS = 30., .4
_TOKEN = re.compile(r"[a-f0-9]{32}", re.ASCII)
_SOURCE = re.compile(r"qa-[A-Za-z0-9_-]{8,80}", re.ASCII)
_STAGES = ("queued", "prechecked", "before_commit", "before_receipt")


class Delivery(Enum):
    REJECTED = "rejected"
    COMMITTED = "committed"
    UNKNOWN = "unknown"


@dataclass(frozen=True, eq=False, slots=True, repr=False)
class Ticket:
    generation: int
    token: str = field(repr=False)
    deadline: float
    snapshot: tuple = field(repr=False)  # Instance + Hit, stays in the owner.


@dataclass(frozen=True, slots=True, repr=False)
class Queued:
    token: str = field(repr=False)  # The only value sent beyond the owner.


def _db(path):
    return sqlite3.connect(path,timeout=_BOUND_SECONDS,isolation_level=None)


@contextmanager
def _write(path):
    with closing(_db(path)) as db:
        db.execute("BEGIN IMMEDIATE")
        try:
            yield db
            db.execute("COMMIT")
        except BaseException:
            db.execute("ROLLBACK")
            raise


def _snapshot(source):
    try:
        instance=source.fixture_instance()
        if type(instance) is not str or not _SOURCE.fullmatch(instance):
            return None
        hit=source.read()
        if (type(hit) is not Hit or type(hit.revision) is not str or not hit.revision
                or type(hit.row) is not str or not hit.row
                or type(hit.sample) is not int or hit.sample<=0
                or source.fixture_instance()!=instance):
            return None
        return instance,hit
    except Exception:
        return None


def _check(db, token, now):
    return db.execute("""
        SELECT 1 FROM lane WHERE queued=1 AND token=? AND grant_until>? AND ticket_until>?
    """,(token,now,now)).fetchone() is not None


def _commit(path, token):
    # The count and final admission occupy the same transaction as revoke.
    with _write(path) as db:
        if not _check(db,token,monotonic()):
            return False
        db.execute("UPDATE lane SET count=count+1, token=NULL, queued=0")
        return True


def _receiver(path, token, control, reports):
    """Control gates are strictly QA synchronization, never delivery receipts."""
    def gate(stage, observation=None):
        control.send((stage,observation))
        return control.poll(_BOUND_SECONDS) and control.recv()=="continue"

    try:
        if not gate("queued"):
            return
        # A preliminary read is intentionally not a permit transferable to commit.
        with closing(_db(path)) as db:
            observed=_check(db,token,monotonic())
        if not gate("prechecked",observed):
            return
        # Unlike the QA checkpoints, "continue" cannot authorize a commit.
        # Challenge the owner while the job is already in this process.
        control.send(("before_commit",None))
        if not control.poll(_BOUND_SECONDS):
            return
        witness=control.recv()
        if witness not in ("source_current", "source_invalid"):
            return
        ok=witness=="source_current" and _commit(path,token)
        if gate("before_receipt"):
            reports.send(Delivery.COMMITTED.value if ok else Delivery.REJECTED.value)
    except (EOFError, OSError, sqlite3.Error):
        pass  # The owner has no definitive receipt; never instruct it to retry.
    finally:
        control.close()
        reports.close()


class ReceiverTrial:
    def __init__(self, path, job, witness):
        self._witness=witness
        self._waiting=None
        ctx=get_context("spawn")
        self._control,child_control=ctx.Pipe()
        self._reports,child_reports=ctx.Pipe(duplex=False)
        self._process=ctx.Process(target=_receiver,args=(path,job.token,child_control,child_reports))
        self._outcome=None
        self.prechecked=None
        try:
            self._process.start()
        except BaseException:
            self._control.close()
            self._reports.close()
            raise
        finally:
            child_control.close()
            child_reports.close()

    @property
    def pid(self):
        return self._process.pid

    def pause(self, stage):
        if stage not in _STAGES or not self._control.poll(_BOUND_SECONDS):
            raise TimeoutError("fixture checkpoint unavailable")
        actual,observation=self._control.recv()
        if actual!=stage:
            raise RuntimeError("unexpected fixture checkpoint")
        self._waiting=stage
        if stage=="prechecked":
            if type(observation) is not bool:
                raise RuntimeError("missing independent precheck observation")
            self.prechecked=observation

    def advance(self):
        stage,self._waiting=self._waiting,None
        if stage=="before_commit":
            self._control.send("source_current" if self._witness() is True else "source_invalid")
        else:
            self._control.send("continue")

    def outcome(self, timeout=_BOUND_SECONDS):
        # A late ACK cannot silently turn client-visible unknown into success.
        if type(timeout) not in (float,int) or not 0<=timeout<=_BOUND_SECONDS:
            raise ValueError("invalid fixture receipt wait")
        if self._outcome is None:
            self._outcome=Delivery.UNKNOWN
            try:
                if self._reports.poll(timeout):
                    self._outcome=Delivery(self._reports.recv())
            except (EOFError,ValueError,OSError):
                pass
        return self._outcome

    def crash(self):
        """QA only: kill our exact child without treating its exit as a receipt."""
        if self._process.is_alive():
            self._process.terminate()
        self._process.join(_BOUND_SECONDS)
        if self._process.is_alive():
            raise RuntimeError("fixture receiver did not stop")

    def close(self):
        self._control.close()
        self._reports.close()
        self._process.join(_BOUND_SECONDS)
        if self._process.is_alive():
            self.crash()
        self._process.close()


class OwnedCounterFixture:
    """Single source owner and one child at a time. revoke_delivery is thread-safe.

    Grant/prepare/queue are owner-thread operations; browser observation is
    independent. Close the fixture after closing its ReceiverTrial.
    """
    def __init__(self):
        self._tmp=TemporaryDirectory()
        self._path=str(Path(self._tmp.name)/"counter.sqlite3")
        self._lock=Lock()
        self._trial=Lock()
        self._reader=self._ticket=self._queued=None
        with closing(_db(self._path)) as db:
            db.execute("""CREATE TABLE lane(generation INTEGER, grant_until REAL,
                token TEXT, ticket_until REAL, queued INTEGER, count INTEGER)""")
            db.execute("INSERT INTO lane VALUES (0,0,NULL,0,0,0)")

    def __enter__(self):
        return self

    def __exit__(self,*args):
        if self._trial.locked():
            raise RuntimeError("close the fixture receiver before removing its ledger")
        with self._lock:
            self._queued=self._ticket=self._reader=None
        self._tmp.cleanup()

    @property
    def audit_count(self):
        """Independent test oracle; never consulted by outcome or used to retry."""
        with closing(_db(self._path)) as db:
            return db.execute("SELECT count FROM lane").fetchone()[0]

    def revoke_delivery(self):
        with self._lock,_write(self._path) as db:
            self._reader=self._ticket=self._queued=None
            db.execute("UPDATE lane SET generation=generation+1, grant_until=0, token=NULL, queued=0")
            return db.execute("SELECT generation FROM lane").fetchone()[0]

    def grant(self, source, *, observe, share):
        generation=self.revoke_delivery()
        if observe is not True or share is not True:
            return False
        try:
            if source.arm() is not True:
                return False
            instance=source.fixture_instance()
        except Exception:
            return False
        if type(instance) is not str or not _SOURCE.fullmatch(instance):
            return False
        with self._lock,_write(self._path) as db:
            changed=db.execute("UPDATE lane SET grant_until=? WHERE generation=?",
                               (monotonic()+_GRANT_SECONDS,generation)).rowcount
            if changed:
                self._reader=(source,instance,generation)
                return True
        return False

    def prepare(self):
        started=monotonic()
        with self._lock:
            source=self._reader
            self._ticket=self._queued=None
            with _write(self._path) as db:
                db.execute("UPDATE lane SET token=NULL,queued=0")
        if source is None:
            return None
        reader,instance,generation=source
        snapshot=_snapshot(reader)
        if snapshot is None or snapshot[0]!=instance:
            return None
        with self._lock,_write(self._path) as db:
            now=monotonic()
            deadline=started+_TICKET_SECONDS
            if self._reader is not source or not started<=now<deadline:
                return None
            ticket=Ticket(generation,secrets.token_hex(16),deadline,snapshot)
            changed=db.execute("""UPDATE lane SET token=?,ticket_until=?
                WHERE generation=? AND grant_until>?""",
                (ticket.token,deadline,generation,now)).rowcount
            if changed:
                self._ticket=ticket
                return ticket
        return None

    def queue(self, ticket):
        with self._lock:
            source=self._reader
            if source is None or ticket is None or self._ticket is not ticket:
                return None
            self._ticket=None
        def source_lost():
            self._invalidate(source,ticket)
        # Optional for simple offline readers; the real OwnedPointer listens to
        # close/crash/navigation/document revocation on its exact owned browser.
        watch=getattr(source[0],"watch_owner_loss",None)
        if watch is not None:
            try:
                if watch(source_lost) is not True:
                    return None
            except Exception:
                return None
        current=_snapshot(source[0])  # Slow browser work never holds the SQLite writer.
        with self._lock,_write(self._path) as db:
            now=monotonic()
            if self._reader is not source or current!=ticket.snapshot or now>=ticket.deadline:
                return None
            changed=db.execute("""UPDATE lane SET queued=1 WHERE generation=? AND token=?
                AND grant_until>? AND ticket_until>? AND queued=0""",
                (ticket.generation,ticket.token,now,now)).rowcount
            if changed:
                self._queued=(source,ticket,source_lost)
                return Queued(ticket.token)
        return None

    def _invalidate(self, source, ticket):
        with self._lock:
            if self._reader is not source:
                return
            with _write(self._path) as db:
                changed=db.execute("""UPDATE lane SET generation=generation+1, grant_until=0,
                    token=NULL, queued=0 WHERE generation=? AND token=?""",
                    (ticket.generation,ticket.token)).rowcount
                if changed:
                    self._reader=self._ticket=self._queued=None

    def _witness(self, job):
        # On the owner thread. The child never sees the origin, row, revision,
        # geometry or text. For OwnedPointer, read() uses the *existing*
        # scroll/blur/pagehide, ownership, mutation and hit-test guards.
        with self._lock,closing(_db(self._path)) as db:
            pending=self._queued
            if (pending is None or pending[1].token!=job.token
                    or not _check(db,job.token,monotonic())):
                return False
        source,ticket,_listener=pending
        current=_snapshot(source[0])  # Never hold a writer across Playwright.
        if current!=ticket.snapshot:
            self._invalidate(source,ticket)
            return False
        with self._lock,closing(_db(self._path)) as db:
            if self._queued is not pending or self._reader is not source:
                return False
            return _check(db,job.token,monotonic())

    @contextmanager
    def receiver(self, queued):
        if (type(queued) is not Queued or type(queued.token) is not str
                or not _TOKEN.fullmatch(queued.token) or not self._trial.acquire(blocking=False)):
            raise RuntimeError("requires an explicit fixture job and a free receiver slot")
        try:
            trial=ReceiverTrial(self._path,queued,lambda: self._witness(queued))
            try:
                yield trial
            finally:
                trial.close()
        finally:
            self._trial.release()
