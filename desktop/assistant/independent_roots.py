"""Prepared single-lane FIFO identity transaction, not a new scheduler.

No production entry point. Only the exact in-process, owned TLS natural
voice fixture may construct this object. Registration is not model, worker,
input or device admission. The original Host must retain its RLock across
activation and publication of the returned Delegation. Never recover this
queue from SQLite, another Host, browser, or model-chosen identifiers.
"""
from dataclasses import dataclass, field
import secrets
import sqlite3
import time

from . import delegation as d, host_life
from .continuous_voice import ContinuousFixtureSession
from .dsh import DshGateway
from .natural_dsh import NaturalDshAccess, _valid_goal
from .public_search_wire import LocalSearchTLS


@dataclass(frozen=True, eq=False, slots=True)
class PendingRoot:
    task: d.Delegation = field(repr=False)
    ordinal: int


def _life_row(db):
    return db.execute("""SELECT task_id,nonce,profile_id,lock_id,pulse_id
        FROM dsh_host_life WHERE slot=1""").fetchone()


def _stopped_row(row):
    # Exact original delegation.revoke() erases goals but retains identity.
    return (*row[:3], "", row[4], "", *row[6:8], 0)


class IndependentRootFIFO:
    """One live A plus at most two accepted independent pending roots.

    Accepted order is independent of execution admission/binding order.
    Cancel, failed activation, or unknown write never returns accepted
    positions. SQL stores identity/state only; the opaque ticket and goal
    remain in this exact owner's memory. An abandoned table cannot resume.
    Methods require the original Host RLock; no contained worker or timer.
    """
    def __init__(self, host, session, active):
        from desktop.host import Host
        if (type(host) is not Host or not host.lock._is_owned()
                or type(session) is not ContinuousFixtureSession or session.host is not host
                or host._continuous_voice is not session or getattr(session, "_independent_fifo", None) is not None
                or not session.natural_dsh or session.natural_new_roots is not True
                or session._real_multi or not host._dsh_text_only or host._pet_preview._platform is not None
                or type(host.dsh) is not DshGateway):
            raise ValueError("exact isolated FIFO owner required")
        access = host.dsh._natural_access
        if (type(access) is not NaturalDshAccess or access.real is not False
                or type(access._relay._fixture) is not LocalSearchTLS
                or access.allow_new_roots is not True or access.confirmed_new_roots
                or type(active) is not d.Delegation or active.source != "voice" or active.revision != 1
                or host._dsh_task is not active or session._task is not active
                or session._natural_accepted != 1 or access.report()["bound_turns"] != 1):
            raise ValueError("exact first accepted fixture root required")
        self._host, self._session, self._gateway, self._access = host, session, host.dsh, access
        self._app, self._selection = host.assistant, host._visual_selection
        self._fixture,self._max_turns=access._relay._fixture,access.max_turns
        self._path, self._identity = d._scope(self._app)
        self._project, self._stamp = active.project, active.project_stamp
        self._source = session._source
        self._deadline = min(session._deadline or 0, access._deadline)
        self._batch = secrets.token_hex(16)
        self._active, self._stopped, self._closed = active, False, False
        self._published=False
        self._creator = getattr(self._app, "_dsh_live_creator", None)
        self._tickets = [PendingRoot(active, 1)]
        self._states = ["active"]
        # Only this successful registration can create this generation.
        if not self._live() or not self._inflight():
            raise ValueError("first root no longer in flight")
        with d._db(self._app, write=True) as (db, path, identity):
            if not self._inflight() or not d.current_in(self._app, db, active):
                raise ValueError("first root changed")
            self._active_row, self._active_life = d._row(db), _life_row(db)
            if (type(self._creator) is not host_life.Owner or self._creator.ended.is_set()
                    or self._active_life is None or self._active_life[:2] != (active.task_id,self._creator.nonce)):
                raise ValueError("original foreground owner missing")
            db.execute("""CREATE TABLE IF NOT EXISTS dsh_independent_fifo(
                batch TEXT NOT NULL, ordinal INTEGER NOT NULL CHECK(ordinal BETWEEN 1 AND 3),
                task_id TEXT NOT NULL UNIQUE, state TEXT NOT NULL CHECK(state IN
                ('active','pending','cancelled','ended','stopped','retired')),
                PRIMARY KEY(batch,ordinal))""")
            db.execute("INSERT INTO dsh_independent_fifo VALUES(?,?,?,?)",
                       (self._batch,1,active.task_id,"active"))
            if not self._live():raise ValueError("FIFO source lost")
        session._independent_fifo = self
        self._published=True

    @property
    def accepted(self):
        return len(self._tickets)

    @property
    def closed(self):
        return self._closed

    def _locked(self):
        return self._host.lock._is_owned()

    def _live(self):
        h,s = self._host,self._session
        try:
            if (self._closed or not self._locked() or time.monotonic() >= self._deadline
                    or h._closing or h.assistant is not self._app or h._visual_selection is not self._selection
                    or h.dsh_project != self._project or h.dsh is not self._gateway
                    or not h._dsh_text_only or h._pet_preview._platform is not None
                    or self._gateway._natural_access is not self._access or self._access.real is not False
                    or self._access._relay._fixture is not self._fixture
                    or self._access.max_turns!=self._max_turns or self._access.allow_new_roots is not True
                    or self._access.confirmed_new_roots
                    or h._continuous_voice is not s
                    or self._published and getattr(s,"_independent_fifo",None) is not self
                    or d._scope(self._app) != (self._path,self._identity)):
                return False
            with self._access._lock:
                if self._access._closed or time.monotonic()>=self._access._deadline:return False
            with s._lock:
                if not s._valid_locked(self._source):return False
            if s._source_current(self._source,None) is not True:return False
            with s._lock:return s._valid_locked(self._source)
        except Exception:
            return False

    def _inflight(self):
        h,s,t = self._host,self._session,self._active
        turn = h._local_reply
        return (not self._stopped and h._task_matches(t) and s._task is t and s._awake is True
                and h.phase == "thinking" and turn is not None and turn.dsh
                and not turn.revoked and turn.send_admitted is True and not h._dsh_paused
                and self._access.observation_current((t.task_id,t.revision),turn.id))

    def _expected_rows(self):
        return [(t.ordinal,t.task.task_id,state) for t,state in zip(self._tickets,self._states)]

    def _rows_match(self, db):
        return db.execute("""SELECT ordinal,task_id,state FROM dsh_independent_fifo
            WHERE batch=? ORDER BY ordinal""",(self._batch,)).fetchall() == self._expected_rows()

    def _predecessor_in(self, db):
        if (not self._live() or not self._rows_match(db)
                or d._project_stamp(db,self._project) != self._stamp
                or _life_row(db) != self._active_life
                or getattr(self._app,"_dsh_live_creator",None) is not self._creator):
            return False
        if self._stopped:
            return (self._host._dsh_task is None and self._session._task is None
                    and d._row(db)==_stopped_row(self._active_row) and self._creator.ended.is_set()
                    and d._marked(self._active,"stop"))
        return (self._host._task_matches(self._active) and self._session._task is self._active
                and d._row(db)==self._active_row and not self._creator.ended.is_set()
                and d.current_in(self._app,db,self._active))

    def _known(self):
        if not self._live():
            self._closed=True
            return False
        try:
            with d._db(self._app) as (db,_,_):
                ok=self._predecessor_in(db)
        except (OSError,ValueError,sqlite3.Error):
            ok=False
        if not ok:self._closed=True
        return ok

    def pending(self):
        # None is unknown/retired, not the genuinely empty active queue.
        if not self._locked() or not self._known():return None
        return tuple(t for t,state in zip(self._tickets,self._states) if state=="pending")

    def register(self, goal):
        # Trusted in-process complete independent intent only; never accepts
        # a supplied root ID, renderer/model decision, or revised target.
        if not self._locked() or not _valid_goal(goal,False) or not self._session._text_ok(goal):
            return None
        if not self._known() or self.accepted>=self._max_turns or not self._inflight():
            return None
        task=d.Delegation(secrets.token_hex(16),1,self._project,goal.strip(),"voice",
                          self._path,self._identity,goal.strip(),"voice",self._stamp)
        ticket=PendingRoot(task,self.accepted+1)
        inserted=False
        try:
            with d._db(self._app,write=True) as (db,_,_):
                if not self._predecessor_in(db) or not self._inflight():raise ValueError("predecessor changed")
                db.execute("INSERT INTO dsh_independent_fifo VALUES(?,?,?,?)",
                           (self._batch,ticket.ordinal,task.task_id,"pending"))
                inserted=True
                if not self._live() or not self._inflight():raise ValueError("source changed")
        except (OSError,ValueError,sqlite3.Error):
            # COMMIT followed by a failed profile recheck might have written
            # the row. Never allow this owner another admission after doubt.
            if inserted:
                # A possibly committed registration is never refunded.
                self._tickets.append(ticket);self._states.append("unknown")
            self._closed=True
            return None
        self._tickets.append(ticket);self._states.append("pending")
        return ticket

    def cancel(self, ticket):
        if not self._locked():return False
        pending=self.pending()
        if pending is None or not any(t is ticket for t in pending):return False
        try:
            with d._db(self._app,write=True) as (db,_,_):
                if not self._predecessor_in(db):raise ValueError("predecessor changed")
                n=db.execute("""UPDATE dsh_independent_fifo SET state='cancelled'
                    WHERE batch=? AND ordinal=? AND task_id=? AND state='pending'""",
                    (self._batch,ticket.ordinal,ticket.task.task_id)).rowcount
                if n!=1 or not self._live():raise ValueError("pending identity changed")
        except (OSError,ValueError,sqlite3.Error):
            self._closed=True
            return False
        self._states[ticket.ordinal-1]="cancelled"
        return True

    def confirm_stop(self, predecessor, confirmed):
        """Exact Host Stop receipt only; an inactive or missing row alone is not a receipt."""
        h=self._host
        if not self._locked() or predecessor is not self._active or type(confirmed) is not bool:return False
        if not confirmed or not self._live():
            self._closed=True
            return False
        if (self._stopped or h._dsh_task is not None or h._dsh_profile is not None
                or h._local_reply is not None or h._dsh_unknown_stop is not None
                or h.phase!="done" or self._session._task is not None):
            self._closed=True
            return False
        self._stopped=True
        return self._known()

    def _terminal(self):
        h,t=self._host,self._active
        if h._local_reply is not None:return False
        if self._stopped:
            return (h._dsh_task is None and h._dsh_profile is None and h._dsh_unknown_stop is None
                    and h.phase=="done" and self._session._task is None)
        brief=h._native_text_brief
        # A worker ack, unknown Stop or failed terminal is not a predecessor
        # permission. This first slice admits accepted successful text/actual
        # local Stop only. Unknown/failed predecessor awaits a later policy.
        return (h._task_matches(t) and h._dsh_completed is t and not h._dsh_paused
                and h.phase=="done" and h._reply_source=="dsh_text_reply"
                and brief is not None and brief[0] is t and brief[3][-1]=="reply")

    def _released(self):
        g,a,t=self._gateway,self._access,self._active
        if g.natural_shutdown_confirmed(0) is not True:return False
        with g._guard:
            if any(x is not None for x in (g._process,g._waiting,g._active,g._ticket,g._scope,g._owner)) or g._draining:return False
        with a._lock:
            grant=a._active
            return (not a._closed and a._last==(t.task_id,t.revision) and grant is not None
                    and grant.scope[:2]==a._last and grant.retired is True
                    and 1<=a._bindings<self.accepted<=self._max_turns)

    def activate(self, ticket, predecessor):
        """One exact FIFO-to-original-slot CAS, no SDK/model admission.

        The original Host must keep its lock and publish the returned task;
        this preparation does not itself start or publish a DSH task.
        """
        if not self._locked() or predecessor is not self._active:return None
        # No terminal yet is not permission, but a mere premature read need
        # not abort an otherwise valid A. An unknown attempted activation is
        # permanently closed; never retry a CAS/exit or restore old authority.
        if not self._terminal():
            # Observe identity loss even on a premature activation.
            if not self._known() or self._host._local_reply is None:self._closed=True
            return None
        queue=self.pending()
        if queue is None or not queue or queue[0] is not ticket:return None
        if not self._released():
            self._closed=True
            return None
        if not self._access.has_turn_budget():
            self._closed=True
            return None
        task=ticket.task
        owner=None
        try:
            owner=host_life.Owner(self._path,task.task_id,self._host._dsh_liveness_probe())
            with d._db(self._app,write=True) as (db,_,_):
                if (not self._predecessor_in(db) or not self._terminal()
                        or not self._released()):
                    raise ValueError("predecessor release changed")
                old_pos=next(t.ordinal for t in self._tickets if t.task is predecessor)
                if self._states[old_pos-1]!="active":raise ValueError("active ticket changed")
                state="stopped" if self._stopped else "ended"
                if db.execute("""UPDATE dsh_independent_fifo SET state=?
                    WHERE batch=? AND ordinal=? AND task_id=? AND state='active'""",
                    (state,self._batch,old_pos,predecessor.task_id)).rowcount!=1:
                    raise ValueError("predecessor ticket changed")
                if db.execute("""UPDATE dsh_independent_fifo SET state='active'
                    WHERE batch=? AND ordinal=? AND task_id=? AND state='pending'""",
                    (self._batch,ticket.ordinal,task.task_id)).rowcount!=1:
                    raise ValueError("head ticket changed")
                db.execute("""UPDATE dsh_delegation SET task_id=?,revision=?,project=?,goal=?,source=?,
                    original_goal=?,original_source=?,project_stamp=?,active=1 WHERE slot=1""",
                    (task.task_id,1,task.project,task.goal,task.source,task.original_goal,task.original_source,task.project_stamp))
                owner.bind(db)
                new_row,new_life=d._row(db),_life_row(db)
                if (d._from_row(new_row,self._path,self._identity)!=task or not self._live()
                        or not self._terminal() or not self._released()):
                    raise ValueError("new owner commit not current")
            # If the profile/source was withdrawn during COMMIT, the new
            # durable row is not publishable. Its unannounced owner closes
            # below; no old row is restored or reattempted.
            if not self._live() or not self._terminal() or not self._released():
                raise ValueError("new owner publication unknown")
            owner.start(self._app)
            if not self._live() or not self._terminal() or not self._released():
                raise ValueError("new owner publication unknown")
            previous=self._creator
            self._app._dsh_live_creator=owner
            previous.close()
        except (OSError,ValueError,RuntimeError,sqlite3.Error,AssertionError):
            self._closed=True
            if owner is not None:owner.close()
            return None
        self._states[old_pos-1]=state;self._states[ticket.ordinal-1]="active"
        self._active,self._creator,self._active_row,self._active_life=task,owner,new_row,new_life
        self._stopped=False
        d._discard_marker(predecessor)
        return task

    def close(self):
        """Synchronous in-process veto; never adopt/execute a persisted row."""
        if not self._locked():return False
        self._closed=True
        # A previous unknown/identity replacement may prevent durable cleanup.
        # No result here is an execution, Stop or reactivation receipt.
        try:
            with d._db(self._app,write=True) as (db,path,identity):
                if (path,identity)!=(self._path,self._identity):return False
                db.execute("UPDATE dsh_independent_fifo SET state='retired' WHERE batch=? AND state='pending'",
                           (self._batch,))
        except (OSError,ValueError,sqlite3.Error):return False
        return True
