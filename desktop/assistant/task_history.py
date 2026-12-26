"""A bounded read-only projection of local actual DSH task observations.

Same Assistant profile and exact committed foreground delegation/turn. This
journal is not a task runner, permission, replay token or provider transcript.
Persist fixed enums, local IDs, sanitized Team tree, and a private opaque
official Session association only for a verified accepted current prompt.
The latter is not projected to the ordinary history DTO or a reopen permit.
"""
from dataclasses import dataclass, field
import hashlib
import json
import re
import secrets
import sqlite3
import time
import unicodedata

from . import delegation, dsh_project
from .team_observation import normalize_team, advances_team

_LIMIT=20
_STAGES=("accepted","handoff","sdk_received","model_step","text_formed","reply","failed")
_TERMINAL={"reply","failed","withdrawn"}
_MODES={"text","team"}
_RECEIVERS={"local_fixture","deepseek"}
_VOICE_TEAM_SOURCE="dsh_voice_team_fixture"


@dataclass(frozen=True,slots=True)
class Observation:
    task: delegation.Delegation = field(repr=False)
    turn: int
    scope: str = field(repr=False)
    epoch: str = field(repr=False)
    kind: str
    receiver: str
    team_source: str | None = None  # only the separately admitted fake voice-Team source
    official_request_stamp: str | None = field(default=None,repr=False)


def _scope(project):
    return "" if project is None else "project:"+dsh_project.validate(project)


def _tables(db):
    db.execute("""CREATE TABLE IF NOT EXISTS observed_dsh_epoch(
        scope TEXT PRIMARY KEY, epoch TEXT NOT NULL)""")
    db.execute("""CREATE TABLE IF NOT EXISTS observed_dsh_turn(
        ordinal INTEGER PRIMARY KEY AUTOINCREMENT, local_no INTEGER NOT NULL, scope TEXT NOT NULL, epoch TEXT NOT NULL,
        task_id TEXT NOT NULL, revision INTEGER NOT NULL, turn INTEGER NOT NULL,
        kind TEXT NOT NULL, receiver TEXT NOT NULL, status TEXT NOT NULL,
        text_events TEXT NOT NULL, team_state TEXT, observed_at INTEGER NOT NULL, team_source TEXT,
        UNIQUE(scope,epoch,task_id,revision,turn))""")
    # Old strict local/real records remain NULL and retain their original
    # independent receiver-to-source contract. Upgrade only in this trusted
    # write transaction; read-only projections also handle pre-column files.
    if not _has_team_source(db):
        db.execute("ALTER TABLE observed_dsh_turn ADD COLUMN team_source TEXT")
    # Existing rows remain NULL/unknown; no lookup by title or time.
    columns=_columns(db)
    for column in ("official_request_stamp","official_session_id"):
        if column not in columns:
            db.execute(f"ALTER TABLE observed_dsh_turn ADD COLUMN {column} TEXT")
    db.execute("""CREATE UNIQUE INDEX IF NOT EXISTS observed_dsh_official_request
        ON observed_dsh_turn(scope,epoch,official_request_stamp) WHERE official_request_stamp IS NOT NULL""")
    db.execute("""CREATE INDEX IF NOT EXISTS observed_dsh_by_scope
        ON observed_dsh_turn(scope,epoch,ordinal DESC)""")


def _columns(db):
    return {row[1] for row in db.execute("PRAGMA table_info(observed_dsh_turn)")}


def _has_team_source(db):
    return "team_source" in _columns(db)


def _request_stamp(request_id):
    if type(request_id) is not str or re.fullmatch(r"[0-9a-f]{24}",request_id) is None:return None
    return hashlib.sha256(("kouwen-official-history-v1:"+request_id).encode("ascii")).hexdigest()


def _exists(db,table):
    return bool(db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(table,)).fetchone())


def _epoch(db,scope,*,create=False):
    if not _exists(db,"observed_dsh_epoch"):
        if not create:return None
        _tables(db)
    row=db.execute("SELECT epoch FROM observed_dsh_epoch WHERE scope=?",(scope,)).fetchone()
    if row:return row[0]
    if not create:return None
    epoch=secrets.token_hex(16)
    db.execute("INSERT INTO observed_dsh_epoch(scope,epoch) VALUES(?,?)",(scope,epoch))
    return epoch


def _valid_events(events):
    if type(events) not in (list,tuple) or not 1<=len(events)<=6 or events[0]!="accepted":
        return False
    rank=-1
    for event in events:
        if type(event) is not str or event not in _STAGES:return False
        index=_STAGES.index(event)
        if index<=rank or rank>=5:return False
        rank=index
    return True


def _event_status(events):
    return events[-1] if events[-1] in {"reply","failed"} else "observing"


def _source(receiver,team_source=None):
    return team_source if team_source is not None else "dsh_local_fixture" if receiver=="local_fixture" else "deepseek_team"


def _source_allowed(kind,receiver,team_source):
    return team_source is None or (type(team_source) is str and team_source==_VOICE_TEAM_SOURCE
                                    and kind=="team" and receiver=="local_fixture")


def _same_profile(app,ticket):
    return (isinstance(ticket,Observation) and
        delegation._scope(app)==(ticket.task.profile_path,ticket.task.profile_identity) and
        _scope(ticket.task.project)==ticket.scope)


def _row(db,ticket):
    return db.execute("""SELECT status,text_events,team_state FROM observed_dsh_turn
        WHERE scope=? AND epoch=? AND task_id=? AND revision=? AND turn=? AND kind=? AND receiver=? AND team_source IS ? AND official_request_stamp IS ?""",
        (ticket.scope,ticket.epoch,ticket.task.task_id,ticket.task.revision,ticket.turn,ticket.kind,ticket.receiver,
         ticket.team_source,ticket.official_request_stamp)).fetchone()


def begin(app,task,turn,*,kind,receiver,team_source=None,official_request_id=None):
    """Only a real current Host delegation has an observation ticket."""
    if (not isinstance(task,delegation.Delegation) or type(turn) is not int or not 0<turn<2**53
            or type(kind) is not str or kind not in _MODES or type(receiver) is not str or receiver not in _RECEIVERS
            or not _source_allowed(kind,receiver,team_source)
            or team_source is not None and task.source!="voice"):
        return None
    stamp=_request_stamp(official_request_id)
    if official_request_id is not None and (stamp is None or kind!="text" or team_source is not None):return None
    try:
        with delegation._db(app,write=True) as (db,_,__):
            if not (delegation.text_current_in(app,db,task) if kind=="text" else delegation.current_in(app,db,task)):return None
            _tables(db);scope=_scope(task.project);epoch=_epoch(db,scope,create=True)
            ticket=Observation(task,turn,scope,epoch,kind,receiver,team_source,stamp)
            # Repeating the same begin never creates another task/turn.
            if _row(db,ticket) is not None:return None
            local_no=db.execute("SELECT COALESCE(MAX(local_no),0)+1 FROM observed_dsh_turn WHERE scope=? AND epoch=?",
                                (scope,epoch)).fetchone()[0]
            db.execute("""INSERT INTO observed_dsh_turn(local_no,scope,epoch,task_id,revision,turn,kind,receiver,status,
                text_events,team_state,observed_at,team_source,official_request_stamp) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (local_no,scope,epoch,task.task_id,task.revision,turn,kind,receiver,"observing",'["accepted"]',None,int(time.time()),team_source,stamp))
        return ticket
    except (OSError,ValueError,sqlite3.Error):return None


def _session_id(app,ticket,events,receipt):
    from .official_desktop_link import OfficialDesktopLink,_AcceptedOfficialSession
    from .official_ordinary_link import OfficialOrdinaryLink
    if (type(receipt) is not _AcceptedOfficialSession or type(receipt.link) not in (OfficialDesktopLink,OfficialOrdinaryLink)
            or not receipt.link.owns_accepted_session(receipt) or receipt.observation is not ticket or ticket.kind!="text"
            or ticket.official_request_stamp is None or _request_stamp(receipt.request_id)!=ticket.official_request_stamp
            or "sdk_received" not in events
            or receipt.task_id!=ticket.task.task_id or receipt.revision!=ticket.task.revision
            or receipt.owner[0] is not app or receipt.owner[1:]!=(ticket.task.profile_path,ticket.task.project,ticket.task.project_stamp)
            or ticket.receiver!=("local_fixture" if receipt.fixture else "deepseek")
            or type(receipt.session_id) is not str or re.fullmatch(r"session-[0-9a-f]{32}",receipt.session_id) is None):
        return None
    return receipt.session_id


def append(app,ticket,events,team=None,*,official_session=None):
    """Write only immediately observed verified local state. Never advertise
    persisted state if the profile changed, SQLite is busy, or evidence stale.
    The caller's ordinary task, stop, and model authority do not depend on it.
    """
    if (not isinstance(ticket,Observation) or not _valid_events(events)
            or not _source_allowed(ticket.kind,ticket.receiver,ticket.team_source)
            or ticket.team_source is not None and ticket.task.source!="voice"):return False
    if ticket.kind=="team" and any(e in ("sdk_received","model_step","text_formed") for e in events):return False
    status=_event_status(events)
    if team is not None:
        if ticket.kind!="team":return False
        team=normalize_team(team,ticket.task.task_id,ticket.task.revision,ticket.turn,source=_source(ticket.receiver,ticket.team_source))
        if team is None:return False
        completed="fixture-complete" if ticket.receiver=="local_fixture" else "team-complete"
        if team["status"]==completed and status!="reply" or team["status"]=="incomplete" and status!="failed":
            return False
        if status=="reply" and team["status"]!=completed:return False
    elif ticket.kind=="team" and status=="reply":return False
    try:
        with delegation._db(app,write=True) as (db,_,__):
            if not _same_profile(app,ticket) or not (delegation.text_current_in(app,db,ticket.task) if ticket.kind=="text" else delegation.current_in(app,db,ticket.task)):return False
            if _epoch(db,ticket.scope)!=ticket.epoch:return False
            old=_row(db,ticket)
            if old is None:return False
            oldstatus,oldevents,oldteam=old
            prior=json.loads(oldevents)
            previous=json.loads(oldteam) if oldteam else None
            if not _valid_events(prior) or list(events[:len(prior)])!=prior:return False
            if oldstatus in _TERMINAL:
                return oldstatus==status and prior==list(events) and previous==team
            if previous is not None and (team is None or not advances_team(previous,team)):return False
            # No terminal backfill, no overwrite, no new external attempt.
            # A failed/missing association doesn't lose legitimate progress.
            sid=_session_id(app,ticket,events,official_session) if official_session is not None else None
            if sid is not None:
                db.execute("""UPDATE observed_dsh_turn SET official_session_id=?
                    WHERE scope=? AND epoch=? AND task_id=? AND revision=? AND turn=?
                        AND official_request_stamp=? AND official_session_id IS NULL AND status='observing'""",
                    (sid,ticket.scope,ticket.epoch,ticket.task.task_id,ticket.task.revision,
                     ticket.turn,ticket.official_request_stamp))
            if previous==team and prior==list(events):return True
            db.execute("""UPDATE observed_dsh_turn SET status=?,text_events=?,team_state=?,observed_at=?
                WHERE scope=? AND epoch=? AND task_id=? AND revision=? AND turn=?""",
                (status,json.dumps(list(events),separators=(",",":")),json.dumps(team,separators=(",",":")) if team else None,
                 int(time.time()),ticket.scope,ticket.epoch,ticket.task.task_id,ticket.task.revision,ticket.turn))
        return True
    except (OSError,ValueError,TypeError,sqlite3.Error):return False


def stopped(app,ticket):
    """Record a confirmed local revocation only. It is not an external stop
    receipt. A previous actual reply/terminal must remain historical evidence.
    """
    if (not isinstance(ticket,Observation) or not _source_allowed(ticket.kind,ticket.receiver,ticket.team_source)
            or ticket.team_source is not None and ticket.task.source!="voice"):return False
    try:
        with delegation._db(app,write=True) as (db,_,__):
            if not _same_profile(app,ticket) or _epoch(db,ticket.scope)!=ticket.epoch:return False
            t=ticket.task
            row=delegation._backend_row(db,t.task_id) if t.backend_only is True and ticket.kind=="text" else delegation._row(db)
            if not row or row[-1]!=0 or (row[0],row[1],row[2],row[-2])!=(t.task_id,t.revision,t.project,t.project_stamp):return False
            prior=_row(db,ticket)
            if not prior:return False
            if prior[0]!="observing":return prior[0] in _TERMINAL
            db.execute("""UPDATE observed_dsh_turn SET status='withdrawn',observed_at=?
                WHERE scope=? AND epoch=? AND task_id=? AND revision=? AND turn=? AND status='observing'""",
                (int(time.time()),ticket.scope,ticket.epoch,t.task_id,t.revision,ticket.turn))
        return True
    except (OSError,ValueError,sqlite3.Error):return False


def forget_in(db,project):
    """Caller must own the existing private profile write transaction.
    Delete exact project rows and rotate epoch; old tickets cannot reinsert.
    """
    scope=_scope(project);_tables(db)
    db.execute("INSERT OR REPLACE INTO observed_dsh_epoch(scope,epoch) VALUES(?,?)",(scope,secrets.token_hex(16)))
    db.execute("DELETE FROM observed_dsh_turn WHERE scope=?",(scope,))
    if _exists(db,"observed_capability_receipt"):
        db.execute("DELETE FROM observed_capability_receipt WHERE scope=?",(scope,))
    if _exists(db,"observed_visual_retirement"):
        db.execute("DELETE FROM observed_visual_retirement WHERE scope=?",(scope,))
    if _exists(db,"observed_visual_lease"):
        db.execute("DELETE FROM observed_visual_lease WHERE scope=?",(scope,))
    if _exists(db,"observed_visual_legacy_release_review"):
        db.execute("DELETE FROM observed_visual_legacy_release_review WHERE scope=?",(scope,))


def forget(app,project):
    try:
        with delegation._db(app,write=True) as (db,_,__):forget_in(db,project)
        return True
    except (OSError,ValueError,sqlite3.Error):return False


def _list_page(app,project,*,limit,epoch_expected=None,before=None):
    """A truthful finite read; old observing records do not imply live work.
    A read failure must clear the projection rather than show stale cached rows.
    """
    if type(limit) is not int or not 1<=limit<=_LIMIT:return None
    if before is not None and (type(before) is not int or not 0<before<2**63
            or type(epoch_expected) is not str or len(epoch_expected)!=32
            or any(c not in "0123456789abcdef" for c in epoch_expected)):return None
    try:
        scope=_scope(project)
        with delegation._db(app,projection=True) as (db,_,__):
            epoch=_epoch(db,scope)
            if epoch is not None and (type(epoch) is not str or len(epoch)!=32
                    or any(c not in "0123456789abcdef" for c in epoch)):return None
            # The expected source is a separate persisted field, never
            # inferred from the untrusted tree JSON. Before migration, the
            # old strict receiver contract needs no schema write to read.
            column="team_source" if _has_team_source(db) else "NULL"
            if before is not None:
                if epoch!=epoch_expected:return None
                anchor=db.execute("""SELECT local_no FROM observed_dsh_turn
                    WHERE scope=? AND epoch=? AND ordinal=?""",(scope,epoch,before)).fetchone()
                if anchor is None or type(anchor[0]) is not int or not 0<anchor[0]<2**53:return None
                last_local=anchor[0]
                rows=db.execute(f"""SELECT ordinal,local_no,task_id,revision,turn,kind,receiver,status,text_events,team_state,observed_at,{column}
                    FROM observed_dsh_turn WHERE scope=? AND epoch=? AND ordinal<? ORDER BY ordinal DESC LIMIT ?""",
                    (scope,epoch,before,limit+1)).fetchall()
                if not rows:return None
            else:
                last_local=2**53
                rows=db.execute(f"""SELECT ordinal,local_no,task_id,revision,turn,kind,receiver,status,text_events,team_state,observed_at,{column}
                    FROM observed_dsh_turn WHERE scope=? AND epoch=? ORDER BY ordinal DESC LIMIT ?""",
                    (scope,epoch,limit+1)).fetchall() if epoch is not None else []
            records=[];last_pk=before if before is not None else 2**63
            for pk,ordinal,task_id,revision,turn,kind,receiver,status,events,tree,observed_at,team_source in rows[:limit]:
                parsed=json.loads(events)
                if (type(pk) is not int or not 0<pk<last_pk
                        or type(ordinal) is not int or not 0<ordinal<last_local or not isinstance(task_id,str) or len(task_id)!=32
                        or any(c not in "0123456789abcdef" for c in task_id)
                        or type(revision) is not int or not 0<revision<2**53 or type(turn) is not int or not 0<turn<2**53
                        or kind not in _MODES or receiver not in _RECEIVERS or not _valid_events(parsed)
                        or not _source_allowed(kind,receiver,team_source)
                        or status not in ("observing",*_TERMINAL) or type(observed_at) is not int or observed_at<0
                        or status!="withdrawn" and status!=_event_status(parsed)
                        or status=="withdrawn" and _event_status(parsed)!="observing"):
                    return None
                normalized=normalize_team(json.loads(tree),task_id,revision,turn,source=_source(receiver,team_source)) if tree and kind=="team" else None
                if tree and normalized is None:return None
                complete="fixture-complete" if receiver=="local_fixture" else "team-complete"
                if kind=="team" and (status=="reply" and (not normalized or normalized["status"]!=complete)
                    or normalized and normalized["status"]==complete and status!="reply"
                    or normalized and normalized["status"]=="incomplete" and status!="failed"
                    or normalized and status in ("observing","withdrawn") and normalized["status"]!="observing"):return None
                record=dict(ordinal=ordinal,taskId=task_id,revision=revision,turn=turn,kind=kind,receiver=receiver,
                    status=status,events=parsed,team=normalized,observedAt=observed_at)
                if team_source is not None:record["teamSource"]=team_source
                records.append(record);last_pk=pk;last_local=ordinal
        has_more=len(rows)>limit
        # Raw SQLite ordinal is internal only; Host creates a scoped opaque
        # one-use continuation. Never send the PK or use OFFSET.
        return {"schema":1,"records":records,"hasMore":has_more,"_epoch":epoch,
                "_before":last_pk if has_more else None}
    except (OSError,ValueError,TypeError,sqlite3.Error):return None


def list_recent(app,project,*,limit=_LIMIT):
    """Most recent observed turns; does not restore any task or permission."""
    return _list_page(app,project,limit=limit)


def list_before(app,project,*,epoch,before,limit=_LIMIT):
    """Older exact-epoch page. before is a trusted internal SQLite PK,
    never a browser-supplied number or a task/delegation identifier."""
    if before is None:return None
    return _list_page(app,project,limit=limit,epoch_expected=epoch,before=before)


def view_current(app,project,epoch):
    """Late display fence: after forget or profile replacement, no old rows."""
    try:
        with delegation._db(app) as (db,_,__):
            return _epoch(db,_scope(project))==epoch
    except (OSError,ValueError,sqlite3.Error):return False


@dataclass(frozen=True,slots=True,repr=False)
class OfficialSessionAssociation:
    session_id: str
    receiver: str
    status: str


def official_session_association(app,project,*,epoch,task_id,revision,turn):
    """Private exact-epoch historical lookup, not a current official profile,
    Session, navigation or resume authorization. Future user-requested
    navigation must independently authenticate/observe the current official
    runtime's existing Session; a local_fixture is not a real user's Session.
    """
    if (type(epoch) is not str or re.fullmatch(r"[0-9a-f]{32}",epoch) is None
            or type(task_id) is not str or re.fullmatch(r"[0-9a-f]{32}",task_id) is None
            or type(revision) is not int or not 0<revision<2**53 or type(turn) is not int or not 0<turn<2**53):
        return None
    try:
        scope=_scope(project)
        with delegation._db(app,projection=True) as (db,_,__):
            if _epoch(db,scope)!=epoch or not {"official_request_stamp","official_session_id"}<=_columns(db):
                return None
            row=db.execute("""SELECT official_session_id,official_request_stamp,kind,receiver,status,text_events
                FROM observed_dsh_turn WHERE scope=? AND epoch=? AND task_id=? AND revision=? AND turn=?""",
                (scope,epoch,task_id,revision,turn)).fetchone()
            if row is None:return None
            sid,stamp,kind,receiver,status,events=row
            parsed=json.loads(events)
            if (type(sid) is not str or re.fullmatch(r"session-[0-9a-f]{32}",sid) is None
                    or type(stamp) is not str or re.fullmatch(r"[0-9a-f]{64}",stamp) is None
                    or kind!="text" or receiver not in _RECEIVERS or not _valid_events(parsed)
                    or "sdk_received" not in parsed or status not in ("observing",*_TERMINAL)
                    or (status=="withdrawn" and _event_status(parsed)!="observing")
                    or (status!="withdrawn" and _event_status(parsed)!=status)):
                return None
            return OfficialSessionAssociation(sid,receiver,status)
    except (OSError,ValueError,TypeError,sqlite3.Error):return None

def visual_fence_in(app,db,project):
    """Exact selected native visual row + actual unresolved receipt; no text
    copied, refreshed scope, or permission to begin/replay computer work.
    A running visual of another live owner is not an unknown receipt.
    """
    row=delegation._row(db)
    if not row or row[2]!=project or row[-2]!=delegation._project_stamp(db,project):return None
    if not _exists(db,"observed_capability_receipt"):return None
    scope=_scope(project);epoch=_epoch(db,scope)
    if epoch is None:return None
    states=db.execute("SELECT status FROM observed_capability_receipt WHERE scope=? AND epoch=? AND task_id=? AND revision=? AND kind='visual'",(scope,epoch,row[0],row[1])).fetchall()
    if (any(r[0]=="unknown" for r in states) or any(r[0]=="observing" for r in states) and not delegation.host_life.valid(db,app.path,row[0])):
        return (row[0],row[1],row[2],row[-2])
    return None


def visual_fence(app,project):
    try:
        with delegation._db(app) as (db,_,__):return visual_fence_in(app,db,project)
    except (OSError,ValueError,sqlite3.Error):return False  # unknown read is not an empty slot




@dataclass(frozen=True,slots=True,repr=False)
class VisualLeaseBinding:
    """Private exact original task receipt and one actual native permission.
    The random lease id is correlation only; never an OS grant or credential.
    """
    task:delegation.Delegation
    scope:str
    epoch:str
    request_id:str
    lease_id:str
    state:str


def _visual_lease_in(db,task,scope,epoch,request_id):
    if not _exists(db,"observed_visual_lease"):return None
    row=db.execute("""SELECT lease_id,state FROM observed_visual_lease
        WHERE scope=? AND epoch=? AND task_id=? AND revision=? AND request_id=?""",
        (scope,epoch,task.task_id,task.revision,request_id)).fetchone()
    if row is None or type(row[0]) is not str or re.fullmatch(r"[0-9a-f]{32}",row[0]) is None or row[1] not in ("retained","released"):return None
    return VisualLeaseBinding(task,scope,epoch,request_id,row[0],row[1])


def bind_visual_retained(app,task,lease_id):
    """Called only by original native task after exact successful unbind.
    Existing original root capability ticket is required; an arbitrary task,
    old process, unknown input, or a copied lease id does not grant anything.
    """
    if type(task) is not delegation.Delegation or type(lease_id) is not str or re.fullmatch(r"[0-9a-f]{32}",lease_id) is None:return None
    try:
        with delegation._db(app,write=True,create_foreground=not task.native_only) as (db,path,identity):
            if not delegation.current_in(app,db,task) or not _exists(db,"observed_capability_receipt"):return None
            scope=_scope(task.project);epoch=_epoch(db,scope)
            rows=db.execute("""SELECT request_id,status FROM observed_capability_receipt
                WHERE scope=? AND epoch=? AND task_id=? AND revision=? AND kind='visual'""",
                (scope,epoch,task.task_id,task.revision)).fetchall()
            if len(rows)!=1 or rows[0][1]!="observing" or type(rows[0][0]) is not str or re.fullmatch(r"[0-9a-f]{24}",rows[0][0]) is None:return None
            request_id=rows[0][0]
            db.execute("""CREATE TABLE IF NOT EXISTS observed_visual_lease(
                scope TEXT NOT NULL,epoch TEXT NOT NULL,task_id TEXT NOT NULL,revision INTEGER NOT NULL,
                request_id TEXT NOT NULL,lease_id TEXT NOT NULL,state TEXT NOT NULL CHECK(state IN ('retained','released')),
                PRIMARY KEY(scope,epoch,task_id,revision,request_id))""")
            db.execute("INSERT INTO observed_visual_lease VALUES(?,?,?,?,?,?,?)",
                (scope,epoch,task.task_id,task.revision,request_id,lease_id,"retained"))
            return VisualLeaseBinding(task,scope,epoch,request_id,lease_id,"retained")
    except (OSError,ValueError,TypeError,sqlite3.Error):return None


def record_visual_lease_release(app,bindings,lease_id):
    """Original native close calls this ONLY after actual worker/policy
    release confirmation and original marker ownership. Append release state
    to surviving exact lease bindings. Never alter effect status/evidence.
    """
    if (type(bindings) is not tuple or not bindings or type(lease_id) is not str
        or re.fullmatch(r"[0-9a-f]{32}",lease_id) is None
        or any(type(b) is not VisualLeaseBinding or b.lease_id!=lease_id or b.state!="retained" for b in bindings)):return False
    try:
        with delegation._db(app,write=True,create_foreground=any(not b.task.native_only for b in bindings)) as (db,path,identity):
            for b in bindings:
                if (path,identity)!=(b.task.profile_path,b.task.profile_identity):return False
                # Explicit forget rotates epoch and deletes both rows: never
                # recreate deleted history merely because a lease later ends.
                if _epoch(db,b.scope)!=b.epoch:continue
                if _visual_lease_in(db,b.task,b.scope,b.epoch,b.request_id)!=b:return False
                if not db.execute("""SELECT 1 FROM observed_capability_receipt WHERE scope=? AND epoch=?
                    AND task_id=? AND revision=? AND request_id=? AND kind='visual'""",
                    (b.scope,b.epoch,b.task.task_id,b.task.revision,b.request_id)).fetchone():return False
            for b in bindings:
                if _epoch(db,b.scope)!=b.epoch:continue
                changed=db.execute("""UPDATE observed_visual_lease SET state='released' WHERE scope=? AND epoch=? AND task_id=?
                    AND revision=? AND request_id=? AND lease_id=? AND state='retained'""",
                    (b.scope,b.epoch,b.task.task_id,b.task.revision,b.request_id,lease_id))
                if changed.rowcount!=1:raise ValueError("lease changed")
        return True
    except (OSError,ValueError,TypeError,sqlite3.Error):return False


@dataclass(frozen=True,slots=True,repr=False)
class LegacyVisualReleaseReview:
    """One explicit local user's independent system-release review of an old
    pre-lease-journal task. NOT an original native worker-close receipt.
    """
    scope:str
    epoch:str
    task_id:str
    revision:int
    request_id:str
    evidence_hash:str


def _legacy_visual_review_in(db,task,scope,epoch,request_id,encoded):
    digest=hashlib.sha256(encoded.encode("utf-8")).hexdigest()
    review=LegacyVisualReleaseReview(scope,epoch,task.task_id,task.revision,request_id,digest)
    if not _exists(db,"observed_visual_legacy_release_review"):return None
    row=db.execute("""SELECT evidence_hash,method FROM observed_visual_legacy_release_review
        WHERE scope=? AND epoch=? AND task_id=? AND revision=? AND request_id=?""",
        (scope,epoch,task.task_id,task.revision,request_id)).fetchone()
    return review if row==(digest,"explicit_local_system_release_review") else None

@dataclass(frozen=True,slots=True,repr=False)
class VisualRecovery:
    """Exact retired native Task and immutable known-release evidence.
    Candidate only: never a physical grant, a successful outcome, or a
    permit to repeat the old task. Original receipt remains unknown.
    """
    task:delegation.Delegation
    scope:str
    epoch:str
    receipts:tuple
    lease:VisualLeaseBinding|None=None
    legacy_review:LegacyVisualReleaseReview|None=None
    no_submit:bool=False


def _visual_goal_hash(value):
    if type(value) is not str or not value.strip():return None
    text=" ".join(unicodedata.normalize("NFKC",value).casefold().split()).strip(" 。！？!?.,，；;")
    return hashlib.sha256(("kouwen-retired-visual-goal-v1:"+text).encode("utf-8")).hexdigest() if text else None


def visual_recovery_candidate_in(app,db,path,identity,project,*,_explicit_review=None):
    fence=visual_fence_in(app,db,project)
    if not fence:return None
    row=delegation._row(db)
    if not row or row[-1] not in (0,1,2):return None
    task=delegation._from_row((*row[:-1],1),path,identity)
    if (task is None or task.backend_only or (task.task_id,task.revision,task.project,task.project_stamp)!=fence
            or delegation.host_life.valid(db,path,task.task_id)
            or not _visual_goal_hash(task.goal) or not _visual_goal_hash(task.original_goal)):return None
    scope=_scope(project);epoch=_epoch(db,scope)
    if type(epoch) is not str or re.fullmatch(r"[0-9a-f]{32}",epoch) is None:return None
    rows=tuple(db.execute("""SELECT request_id,status,evidence FROM observed_capability_receipt
        WHERE scope=? AND epoch=? AND task_id=? AND revision=? AND kind='visual' ORDER BY request_id""",
        (scope,epoch,task.task_id,task.revision)).fetchall())
    if len(rows)!=1:return None  # original visual task has one evidence ticket
    from . import visual_progress
    no_submit=visual_progress.no_submit_checkpoint_in(app,db,task) is True
    found=False;lease=None;legacy_review=None
    for request_id,status,encoded in rows:
        if type(request_id) is not str or re.fullmatch(r"[0-9a-f]{24}",request_id) is None:return None
        if status=="observing":return None
        if status=="unknown":
            found=True
            evidence=json.loads(encoded)
            if (type(evidence) is not dict or set(evidence)-{"cleanup_known","uncertain_input","permission_retained","readback_changed","model_done"}
                    or any(type(v) is not bool for v in evidence.values())
                    or evidence.get("cleanup_known") is not True
                    or evidence.get("uncertain_input") is not False):return None
            if evidence.get("permission_retained",False) is True:
                lease=_visual_lease_in(db,task,scope,epoch,request_id)
                if lease is None and not no_submit:return None
                if lease is not None and lease.state=="retained" and not no_submit:
                    # The live original native owner must later positively
                    # prove this exact retained lease/unbind. A completely
                    # tracked known submission may keep that physical grant
                    # for a DIFFERENT fresh goal, never verify/reissue the
                    # old effect. Its durable hold stays in place.
                    if not visual_progress.known_submitted_checkpoint_in(app,db,task):return None
                if lease is None:
                    # A legacy user/owner-reviewed system close is separate
                    # from the actual native lease close record. Never
                    # manufacture the missing original worker evidence.
                    legacy_review=_legacy_visual_review_in(db,task,scope,epoch,request_id,encoded)
                    if legacy_review is None and _explicit_review==(task.task_id,task.revision,epoch):
                        # Private single transaction use by the trusted
                        # native launcher after explicit external review.
                        legacy_review=LegacyVisualReleaseReview(scope,epoch,task.task_id,task.revision,request_id,
                            hashlib.sha256(encoded.encode("utf-8")).hexdigest())
                    if legacy_review is None:return None
            elif evidence.get("permission_retained",False) is not False:return None
        elif status not in ("completed","needs_user_verification","not_admitted","withdrawn","empty"):return None
    return VisualRecovery(task,scope,epoch,rows,lease,legacy_review,no_submit) if found else None


def visual_recovery_candidate(app,project):
    try:
        with delegation._db(app) as (db,path,identity):
            return visual_recovery_candidate_in(app,db,path,identity,project)
    except (OSError,ValueError,TypeError,sqlite3.Error):return None



def record_legacy_visual_release_review(app,project,token,release_current):
    """One trusted launch-owner action after the user explicitly verified
    the old program/system sharing ended. Not automatic, not a renderer or
    model endpoint, not a substitute for the new actual Shell/Portal consent.

    Exact task/revision/epoch are chosen from the old actual local receipt.
    Fresh local seat witness is mandatory in addition to that user review.
    Reject prior submissions/hold, missing or changed receipt, live old
    owner, a current durable lease binding, and a stale selected profile.
    """
    if type(token) is not str or not callable(release_current):return False
    m=re.fullmatch(r"([0-9a-f]{32}):([1-9][0-9]{0,15}):([0-9a-f]{32})",token)
    if m is None:return False
    explicit=(m[1],int(m[2]),m[3])
    try:
        if release_current() is not True:return False
        with delegation._db(app,write=True) as (db,path,identity):
            r=visual_recovery_candidate_in(app,db,path,identity,project,_explicit_review=explicit)
            if (r is None or r.lease is not None or r.legacy_review is None
                    or (r.task.task_id,r.task.revision,r.epoch)!=explicit or release_current() is not True):return False
            v=r.legacy_review
            db.execute("""CREATE TABLE IF NOT EXISTS observed_visual_legacy_release_review(
                scope TEXT NOT NULL,epoch TEXT NOT NULL,task_id TEXT NOT NULL,revision INTEGER NOT NULL,
                request_id TEXT NOT NULL,evidence_hash TEXT NOT NULL,method TEXT NOT NULL,
                PRIMARY KEY(scope,epoch,task_id,revision,request_id))""")
            existing=_legacy_visual_review_in(db,r.task,r.scope,r.epoch,v.request_id,r.receipts[0][2])
            if existing is not None:return existing==v
            db.execute("INSERT INTO observed_visual_legacy_release_review VALUES(?,?,?,?,?,?,?)",
                (v.scope,v.epoch,v.task_id,v.revision,v.request_id,v.evidence_hash,"explicit_local_system_release_review"))
        return True
    except (OSError,ValueError,TypeError,sqlite3.Error):return False



def _legacy_retirement_no_submit_in(db,scope,epoch,task_id,revision,project):
    """Old *actual durable* legacy system-release review was only recorded
    after exact original no-input checkpoint/hold verification. This is
    a read-only join to that fact, never an inference from today's empty
    writer/marker, nor an invented original native closure.
    """
    if not all(_exists(db,t) for t in ("observed_visual_legacy_release_review","observed_capability_receipt",
            "visual_input_receipt","visual_input_hold")):return False
    reviews=db.execute("""SELECT request_id,evidence_hash,method FROM observed_visual_legacy_release_review
        WHERE scope=? AND epoch=? AND task_id=? AND revision=?""",(scope,epoch,task_id,revision)).fetchall()
    if len(reviews)!=1:return False
    request_id,digest,method=reviews[0]
    if (type(request_id) is not str or re.fullmatch(r"[0-9a-f]{24}",request_id) is None or
        type(digest) is not str or re.fullmatch(r"[0-9a-f]{64}",digest) is None or
        method!="explicit_local_system_release_review"):return False
    receipts=db.execute("""SELECT request_id,status,evidence FROM observed_capability_receipt
        WHERE scope=? AND epoch=? AND task_id=? AND revision=? AND kind='visual'""",
        (scope,epoch,task_id,revision)).fetchall()
    if len(receipts)!=1 or receipts[0][:2]!=(request_id,"unknown"):return False
    encoded=receipts[0][2]
    if type(encoded) is not str or hashlib.sha256(encoded.encode("utf-8")).hexdigest()!=digest:return False
    d=json.loads(encoded)
    if (type(d) is not dict or set(d)-{"cleanup_known","uncertain_input","permission_retained","readback_changed","model_done"}
        or any(type(v) is not bool for v in d.values()) or d.get("cleanup_known") is not True
        or d.get("uncertain_input") is not False or d.get("permission_retained") is not True):return False
    if _exists(db,"observed_visual_lease") and db.execute("""SELECT 1 FROM observed_visual_lease
        WHERE scope=? AND epoch=? AND task_id=? AND revision=?""",(scope,epoch,task_id,revision)).fetchone():return False
    # The positive historical review is the proof. Surviving journal entries
    # can only veto contradictory data, never establish a new proof today.
    entries=db.execute("SELECT state,goal_verified,revision,project FROM visual_input_receipt WHERE task_id=?",
        (task_id,)).fetchall()
    if any(row!=("not_sent",0,revision,project) for row in entries):return False
    if db.execute("SELECT 1 FROM visual_input_hold WHERE task_id=?",(task_id,)).fetchone():return False
    return True


def _retired_visual_goal_in(db,project,goal,user_text):
    goal_hashes={_visual_goal_hash(goal),_visual_goal_hash(user_text)}
    if None in goal_hashes:return True
    if not _exists(db,"observed_visual_retirement"):return False
    scope=_scope(project)
    # An older archive never acquired this evidence just because a new
    # schema exists. Unknown / malformed / absent witnesses block as before.
    witnessed=any(row[1]=="no_submit_confirmed" for row in db.execute("PRAGMA table_info(observed_visual_retirement)"))
    column="no_submit_confirmed" if witnessed else "0"
    for epoch,task_id,revision,a,b,z in db.execute(
            f"SELECT epoch,task_id,revision,goal_hash,original_hash,{column} FROM observed_visual_retirement WHERE scope=?",(scope,)):
        if a not in goal_hashes and b not in goal_hashes:continue
        if type(z) is int and z==1:continue
        if not _legacy_retirement_no_submit_in(db,scope,epoch,task_id,revision,project):return True
    return False


def retired_visual_goal(app,project,goal,user_text):
    """Block unresolved exact old hashes unless zero-submit was positively witnessed at retirement."""
    try:
        with delegation._db(app) as (db,_,__):return _retired_visual_goal_in(db,project,goal,user_text)
    except (OSError,ValueError,TypeError,sqlite3.Error):return True


def _record_visual_retirement(db,recovery,new_task):
    # A minimal derived safety record in the same task archive; NOT raw
    # goal text, a new authority or a new result. The old receipt is untouched.
    db.execute("""CREATE TABLE IF NOT EXISTS observed_visual_retirement(
        scope TEXT NOT NULL,epoch TEXT NOT NULL,task_id TEXT NOT NULL,revision INTEGER NOT NULL,
        goal_hash TEXT NOT NULL,original_hash TEXT NOT NULL,successor_id TEXT NOT NULL,
        no_submit_confirmed INTEGER NOT NULL DEFAULT 0 CHECK(no_submit_confirmed IN (0,1)),
        PRIMARY KEY(scope,epoch,task_id,revision))""")
    if not any(row[1]=="no_submit_confirmed" for row in db.execute("PRAGMA table_info(observed_visual_retirement)")):
        db.execute("ALTER TABLE observed_visual_retirement ADD COLUMN no_submit_confirmed INTEGER NOT NULL DEFAULT 0 CHECK(no_submit_confirmed IN (0,1))")
    t=recovery.task
    db.execute("""INSERT INTO observed_visual_retirement(scope,epoch,task_id,revision,goal_hash,original_hash,successor_id,no_submit_confirmed)
        VALUES(?,?,?,?,?,?,?,?)""",(recovery.scope,recovery.epoch,t.task_id,t.revision,_visual_goal_hash(t.goal),
            _visual_goal_hash(t.original_goal),new_task.task_id,int(recovery.no_submit is True)))


def recovered_visual_successor(app,task):
    """Projection for the one real native successor authorization, not authority."""
    if type(task) is not delegation.Delegation:return False
    try:
        with delegation._db(app) as (db,_,__):
            if not delegation.current_in(app,db,task) or not _exists(db,"observed_visual_retirement"):return False
            scope=_scope(task.project);epoch=_epoch(db,scope)
            return db.execute("""SELECT 1 FROM observed_visual_retirement AS r
                JOIN observed_capability_receipt AS c ON c.scope=r.scope AND c.epoch=r.epoch
                    AND c.task_id=r.task_id AND c.revision=r.revision
                WHERE r.scope=? AND r.epoch=? AND r.successor_id=? AND c.kind='visual' AND c.status='unknown'""",
                (scope,epoch,task.task_id)).fetchone()==(1,)
    except (OSError,ValueError,TypeError,sqlite3.Error):return False


@dataclass(frozen=True,slots=True,repr=False)
class RetiredVisualPredecessor:
    """Exact settled stale foreground, not a grant or old effect replay."""
    task:delegation.Delegation
    scope:str
    epoch:str
    receipt:tuple
    lease:VisualLeaseBinding
    owner_witness:tuple


def retired_zero_submit_visual_in(app,db,path,identity,project):
    """Read the one known-refused, already released original foreground.

    Retain all old receipts/holds. Neither a dead owner nor an empty UI is
    sufficient on its own. The caller must repeat this exact witness in
    the same write CAS which creates the new explicit user's foreground.
    """
    try:
        row=delegation._row(db)
        if not row or row[-1]!=1:return None
        old=delegation._from_row(row,path,identity)
        if (old is None or old.project!=project or old.backend_only
                or old.project_stamp!=delegation._project_stamp(db,project)
                or delegation._marked(old)):return None
        owner_witness=delegation.host_life.retired_foreground_witness(db,path,old.task_id)
        if owner_witness is None:return None
        scope=_scope(project);epoch=_epoch(db,scope)
        if type(epoch) is not str or re.fullmatch(r"[0-9a-f]{32}",epoch) is None:return None
        if not all(_exists(db,n) for n in ("observed_capability_receipt","observed_dsh_turn","observed_visual_lease")):return None
        receipts=tuple(db.execute("""SELECT scope,epoch,revision,request_id,kind,status,evidence
            FROM observed_capability_receipt WHERE task_id=?""",(old.task_id,)).fetchall())
        if len(receipts)!=1:return None
        receipt=receipts[0];rs,receipt_epoch,rrev,request_id,kind,status,encoded=receipt
        if ((rs,receipt_epoch,rrev,kind,status)!=(scope,epoch,old.revision,"visual","not_admitted")
                or type(request_id) is not str or re.fullmatch(r"[0-9a-f]{24}",request_id) is None):return None
        evidence=json.loads(encoded)
        expected=dict(cleanup_known=True,uncertain_input=False,permission_retained=True,
                      readback_changed=False,model_done=False,no_input_submitted=True)
        if type(evidence) is not dict or evidence!=expected or any(type(v) is not bool for v in evidence.values()):return None
        if db.execute("SELECT 1 FROM observed_dsh_turn WHERE task_id=?",(old.task_id,)).fetchone():return None
        if _exists(db,"observed_visual_retirement") and db.execute(
                "SELECT 1 FROM observed_visual_retirement WHERE task_id=?",(old.task_id,)).fetchone():return None
        lease=_visual_lease_in(db,old,scope,epoch,request_id)
        if (lease is None or lease.state!="released" or db.execute(
                "SELECT COUNT(*) FROM observed_visual_lease WHERE task_id=?",(old.task_id,)).fetchone()!=(1,)):return None
        from . import visual_progress
        if not visual_progress.no_submit_checkpoint_in(app,db,old):return None
        return RetiredVisualPredecessor(old,scope,epoch,receipt,lease,owner_witness)
    except (OSError,ValueError,TypeError,sqlite3.Error):return None


def unresolved_previous(app,project):
    """A stale selected original row can be a historical unknown, not authority.
    Never adopt a previous Host's liveness, task ownership, or execution grant.
    Only the selected project's exact still-present receipt and task are read.
    """
    try:
        with delegation._db(app) as (db,path,identity):
            row=delegation._row(db)
            if not row or row[-1] not in (0,1,2):return None
            task=delegation._from_row((*row[:-1],1),path,identity)
            if (task is None or task.project!=project or task.project_stamp!=delegation._project_stamp(db,project)
                or delegation.current_in(app,db,task)):return None
            scope=_scope(project);epoch=_epoch(db,scope)
            if epoch is None:return None
            if _exists(db,"observed_capability_receipt"):
                states=db.execute("""SELECT status FROM observed_capability_receipt
                    WHERE scope=? AND epoch=? AND task_id=? AND revision=?""",(scope,epoch,task.task_id,task.revision)).fetchall()
                if any(r[0] in ("unknown","observing") for r in states):return task
            if _exists(db,"observed_dsh_turn"):
                states=db.execute("""SELECT status FROM observed_dsh_turn
                    WHERE scope=? AND epoch=? AND task_id=? AND revision=?""",(scope,epoch,task.task_id,task.revision)).fetchall()
                if any(r[0] in ("unknown","observing","failed") for r in states):return task
    except (ValueError,OSError,sqlite3.Error):pass
    return None


@dataclass(frozen=True,slots=True,repr=False)
class CapabilityObservation:
    """Same original task/profile/epoch; a receipt is not execution authority."""
    task:delegation.Delegation
    scope:str
    epoch:str
    kind:str
    request_id:str
    readonly_epoch:int|None=None


def begin_capability(app,task,kind,request_id,*,readonly_epoch=None):
    if (type(task) is not delegation.Delegation or kind not in ("web","visual") or
        type(request_id) is not str or re.fullmatch(r"[0-9a-f]{24}",request_id) is None):return None
    if task.native_only is True and (kind!="visual" or readonly_epoch is not None):return None
    if readonly_epoch is not None and (kind!="web" or type(readonly_epoch) is not int):return None
    try:
        with delegation._db(app,write=True,create_foreground=not task.native_only) as (db,path,identity):
            if readonly_epoch is not None:
                # A public read-only query gets an independent evidence row.
                # It never acquires the foreground delegation, device or
                # input authority; the preceding unknown effect remains.
                if ((path,identity)!=(task.profile_path,task.profile_identity)
                    or delegation._project_stamp(db,task.project)!=task.project_stamp
                    or db.execute("SELECT epoch FROM chat_epoch WHERE k=1").fetchone()!=(readonly_epoch,)
                    or delegation.current_in(app,db,task)):return None
            elif not delegation.current_in(app,db,task):return None
            _tables(db);scope=_scope(task.project);epoch=_epoch(db,scope,create=True)
            # An operation-specific evidence extension in the same original
            # observed-task archive. No second task, memory or execution DB.
            db.execute("""CREATE TABLE IF NOT EXISTS observed_capability_receipt(
                scope TEXT NOT NULL, epoch TEXT NOT NULL, task_id TEXT NOT NULL, revision INTEGER NOT NULL,
                request_id TEXT NOT NULL, kind TEXT NOT NULL, status TEXT NOT NULL, evidence TEXT NOT NULL,
                PRIMARY KEY(scope,epoch,task_id,revision,request_id))""")
            db.execute("INSERT INTO observed_capability_receipt VALUES(?,?,?,?,?,?,?,?)",
                (scope,epoch,task.task_id,task.revision,request_id,kind,"observing","{}"))
        return CapabilityObservation(task,scope,epoch,kind,request_id,readonly_epoch)
    except (OSError,ValueError,sqlite3.Error):return None


def finish_capability(app,ticket,status,evidence,*,withdrawn=False):
    if (type(ticket) is not CapabilityObservation or status not in
            ("completed","empty","not_admitted","unknown","needs_user_verification","withdrawn")
            or type(evidence) is not dict or set(evidence)-({"sources"} if ticket.kind=="web" else {"readback_changed","model_done","cleanup_known","uncertain_input","permission_retained","no_input_submitted"})):
        return False
    if ticket.kind=="web":
        from .official_root_model import _public_url
        if "sources" in evidence and (type(evidence["sources"]) is not list or len(evidence["sources"])>10 or
            any(type(row) is not dict or set(row)-{"url","title"} or not _public_url(row.get("url"))
                or ("title" in row and (type(row["title"]) is not str or len(row["title"])>240)) for row in evidence["sources"])):
            return False
    elif any(type(v) is not bool for v in evidence.values()):return False
    try:
        t=ticket.task
        with delegation._db(app,write=True,create_foreground=not t.native_only) as (db,path,identity):
            if (_scope(t.project)!=ticket.scope or (path,identity)!=(t.profile_path,t.profile_identity)
                    or _epoch(db,ticket.scope)!=ticket.epoch):return False
            if ticket.readonly_epoch is not None:
                if (ticket.kind!="web" or delegation._project_stamp(db,t.project)!=t.project_stamp
                    or delegation.current_in(app,db,t)
                    or not withdrawn and db.execute("SELECT epoch FROM chat_epoch WHERE k=1").fetchone()!=(ticket.readonly_epoch,)
                    or withdrawn and status not in ("withdrawn","unknown")):return False
            elif withdrawn:
                if t.native_only is True:
                    # The actual native actor's veto is exact local evidence,
                    # not physical release or success. It never retires or
                    # rewrites a former DSH foreground business row.
                    if (ticket.kind!="visual" or status not in ("withdrawn","unknown")
                            or not delegation.native_revoked_in(app,db,t)):return False
                else:
                    row=delegation._row(db)
                    if status not in ("withdrawn","unknown") or not row or row[-1]!=0 or row[:2]!=(t.task_id,t.revision):return False
            elif not delegation.current_in(app,db,t):return False
            if "no_input_submitted" in evidence:
                from . import visual_progress
                if (ticket.kind!="visual" or withdrawn or status!="not_admitted"
                        or evidence["no_input_submitted"] is not True or evidence.get("cleanup_known") is not True
                        or evidence.get("uncertain_input") is not False or evidence.get("model_done") is not False
                        or evidence.get("readback_changed") is not False
                        or not visual_progress.no_submit_checkpoint_in(app,db,t)):return False
            changed=db.execute("""UPDATE observed_capability_receipt SET status=?,evidence=? WHERE
                scope=? AND epoch=? AND task_id=? AND revision=? AND request_id=? AND kind=? AND status='observing'""",
                (status,json.dumps(evidence,ensure_ascii=False,separators=(",",":")),ticket.scope,ticket.epoch,
                 t.task_id,t.revision,ticket.request_id,ticket.kind))
            return changed.rowcount==1
    except (OSError,ValueError,sqlite3.Error):return False


def capability_receipt(app,ticket):
    """Private exact-epoch source/operation evidence, never renderer authority."""
    if type(ticket) is not CapabilityObservation:return None
    try:
        t=ticket.task
        with delegation._db(app,projection=True) as (db,path,identity):
            if (_scope(t.project)!=ticket.scope or (path,identity)!=(t.profile_path,t.profile_identity)
                    or _epoch(db,ticket.scope)!=ticket.epoch or not _exists(db,"observed_capability_receipt")):return None
            row=db.execute("""SELECT kind,status,evidence FROM observed_capability_receipt
                WHERE scope=? AND epoch=? AND task_id=? AND revision=? AND request_id=?""",
                (ticket.scope,ticket.epoch,t.task_id,t.revision,ticket.request_id)).fetchone()
            return {"kind":row[0],"status":row[1],"evidence":json.loads(row[2])} if row else None
    except (OSError,ValueError,sqlite3.Error):return None


def superseded_text(app,ticket,current_task):
    """Retire the old local observation when an active input supersedes it.
    The original external effect and accepted Session history remain evidence;
    withdrawal here is not an official stop receipt.
    """
    if (type(ticket) is not Observation or ticket.kind!="text" or ticket.team_source is not None
            or not isinstance(current_task,delegation.Delegation)):return False
    old=ticket.task
    if (old.task_id!=current_task.task_id or old.backend_only is not current_task.backend_only
        or current_task.revision not in (old.revision,old.revision+1)):return False
    try:
        with delegation._db(app,write=True) as (db,_,__):
            if (not _same_profile(app,ticket) or _epoch(db,ticket.scope)!=ticket.epoch
                    or not delegation.text_current_in(app,db,current_task)):return False
            prior=_row(db,ticket)
            if not prior:return False
            if prior[0]!="observing":return prior[0] in _TERMINAL
            db.execute("""UPDATE observed_dsh_turn SET status='withdrawn',observed_at=?
                WHERE scope=? AND epoch=? AND task_id=? AND revision=? AND turn=? AND status='observing'""",
                (int(time.time()),ticket.scope,ticket.epoch,old.task_id,old.revision,ticket.turn))
        return True
    except (OSError,ValueError,sqlite3.Error):return False
