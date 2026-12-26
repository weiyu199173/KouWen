"""Original-profile authority for one explicit official scheduled execution.

This table stores the Dot's authorization/association and consumed receipt,
not a clock, recurrence evaluator, inbox or task dispatcher. There is no
automatic create/retry/resume and no network or official model here.
"""
from dataclasses import dataclass,field
from datetime import datetime,timezone
from hashlib import sha256
import json
import os,re,secrets,sqlite3,time
from . import delegation,dsh_project


def _hash(value):
    return sha256(value.encode("utf-8")).hexdigest()


def _utc(value):
    if type(value) is not str or re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z",value) is None:
        raise ValueError("canonical UTC required")
    t=datetime.fromisoformat(value.replace("Z","+00:00"))
    return int(t.timestamp()*1000)


def _now():return int(time.time()*1000)


def _id(value,pattern):
    return type(value) is str and re.fullmatch(pattern,value) is not None


@dataclass(frozen=True,eq=False,slots=True,repr=False)
class SchedulePermit:
    authority:object
    task_id:str
    revision:int
    scope:str
    session_id:str
    request_json:str=field(repr=False)


@dataclass(frozen=True,eq=False,slots=True,repr=False)
class DeliveryPermit:
    schedule:SchedulePermit
    message_id:str


class OfficialScheduleAuthority:
    """The *trusted* RootOwner calls these under its original owner lock.

    A foreground successor does not delete an explicitly created long task.
    All future authority comes from the private persisted long-task link, not
    from a model, DSH Session id, schedule timer or the latest conversation.
    No cross-restart auto-attach in this first candidate.
    """
    def __init__(self,app,owner,*,approve,current,verify_result):
        if owner is None or not all(map(callable,(approve,current,verify_result))):
            raise ValueError("trusted original Host required")
        self.app,self.owner,self.path=app,owner,app.path
        self.approve,self.current,self.verify_result=approve,current,verify_result
        self._permits={};self._stopped=set();self._deliveries={};self._closed=False
        self._parent_id=self._directory_identity()

    def _directory_identity(self):
        info=self.path.parent.lstat()
        if self.path.parent.is_symlink():raise ValueError("schedule profile parent changed")
        return info.st_dev,info.st_ino

    def _live(self):
        try:return not self._closed and self.current() is True and self.app._profile_file_current(self.path) and self._directory_identity()==self._parent_id
        except Exception:return False

    def _marker(self,p):
        return self.path.parent / (".dot-schedule-stop-"+p.scope)

    def _vetoed(self,p):
        try:self._marker(p).lstat();return True
        except FileNotFoundError:return False
        except OSError:return True

    def _known(self,who,p):
        return (who is self.owner and type(p) is SchedulePermit and p.authority is self
                and self._permits.get(p.scope) is p)

    def _ours(self,who,p):
        return (self._known(who,p) and p.scope not in self._stopped
                and not self._vetoed(p) and self._live())

    def _row(self,db,p):
        return db.execute("""SELECT task_id,revision,session_id,project,project_stamp,
                                    due_ms,expires_ms,phase,official_id,delivery_id,plan_sha,prompt_sha,updated_at,result
                             FROM dot_schedule_owner WHERE scope=?""",(p.scope,)).fetchone()

    def _valid(self,db,p,row,phases):
        return (row is not None and row[:3]==(p.task_id,p.revision,p.session_id)
                and row[7] in phases and row[10]==_hash(p.request_json)
                and row[11]==_hash(json.loads(p.request_json)["prompt"]) and _now()<row[6]
                and delegation._project_stamp(db,row[3])==row[4]
                and self._ours(self.owner,p))

    def prepare(self,who,task,*,session_id,title,prompt,at,expires_ms,allow_restart,approval):
        # First software capability is one exact approved instant, no
        # arbitrary source/manual/repeat delivery. Recurrence belongs to the
        # original Schedule service, and needs its own delivery contract.
        if (who is not self.owner or type(task) is not delegation.Delegation or not self._live()
                or not _id(session_id,r"session-[a-f0-9]{32}")
                or type(title) is not str or not 1<=len(title)<=120 or title!=title.strip()
                or type(prompt) is not str or not 0<len(prompt)<=8000
                or prompt!=prompt.strip() or "\0" in title+prompt
                or type(expires_ms) is not int or not 0<expires_ms<2**53 or allow_restart is not False):
            return None
        try:
            due=_utc(at)
            if len(prompt.encode("utf-8"))>8000 or not _now()<due<expires_ms:return None
            plan=dict(title=title,prompt=prompt,timing=dict(kind="at",at=at),target=dict(kind="session",sessionId=session_id))
            raw=json.dumps(plan,ensure_ascii=False,separators=(",",":"))
            if self.approve(who,task,approval,raw,expires_ms,allow_restart) is not True:return None
            p=SchedulePermit(self,task.task_id,task.revision,secrets.token_hex(16),session_id,raw)
            with delegation._db(self.app,write=True) as (db,_,__):
                if not delegation.current_in(self.app,db,task) or not self._live():return None
                self._insert(db,p,task,raw,prompt,due,expires_ms,allow_restart)
            self._permits[p.scope]=p;return p
        except (ValueError,OSError,sqlite3.Error,UnicodeError):return None

    @staticmethod
    def _insert(db,p,task,raw,prompt,due,expires_ms,allow_restart):
        db.execute("""CREATE TABLE IF NOT EXISTS dot_schedule_owner(
                    scope TEXT PRIMARY KEY, task_id TEXT NOT NULL, revision INTEGER NOT NULL,
                    session_id TEXT UNIQUE NOT NULL, project TEXT, project_stamp TEXT,
                    plan_sha TEXT NOT NULL, prompt_sha TEXT NOT NULL, due_ms INTEGER NOT NULL,
                    expires_ms INTEGER NOT NULL, restart_allowed INTEGER NOT NULL,
                    phase TEXT NOT NULL, official_id TEXT UNIQUE, delivery_id TEXT UNIQUE,
                    updated_at TEXT, result TEXT, UNIQUE(task_id,revision))""")
        db.execute("""INSERT INTO dot_schedule_owner VALUES(?,?,?,?,?,?,?,?,?,?,?,
                   'prepared',NULL,NULL,NULL,NULL)""",
                   (p.scope,p.task_id,p.revision,p.session_id,task.project,task.project_stamp,
                    _hash(raw),_hash(prompt),due,expires_ms,int(allow_restart)))

    def prepare_independent(self,who,*,project,source,stamp,previous,epoch,session_id,
                            title,prompt,at,expires_ms,approval,root_current):
        """One independent long Task in the same original profile.

        The original foreground singleton is only compared, never displaced
        or made a fake completed DSH task. This new ID belongs solely to
        the existing profile's long-task association, not a foreground
        Delegation or an execution permission.
        """
        if (who is not self.owner or not self._live() or not callable(root_current)
                or type(epoch) is not int or source not in ("text","voice")
                or not _id(session_id,r"session-[a-f0-9]{32}")
                or type(title) is not str or not 1<=len(title)<=120 or title!=title.strip()
                or type(prompt) is not str or not 0<len(prompt)<=2000 or prompt!=prompt.strip()
                or "\0" in title+prompt or type(expires_ms) is not int or not 0<expires_ms<2**53):
            return None
        try:
            due=_utc(at)
            if not _now()<due<expires_ms or root_current() is not True:return None
            delegation._validate(project,prompt,source)
            plan=dict(title=title,prompt=prompt,timing=dict(kind="at",at=at),target=dict(kind="session",sessionId=session_id))
            raw=json.dumps(plan,ensure_ascii=False,separators=(",",":"))
            with delegation._db(self.app,write=True) as (db,path,identity):
                predecessor=delegation._from_row(delegation._row(db),path,identity,paused=True)
                if (predecessor!=previous or db.execute("SELECT epoch FROM chat_epoch WHERE k=1").fetchone()!=(epoch,)
                        or delegation._project_stamp(db,project)!=stamp or not self._live() or root_current() is not True):
                    return None
                # Local long-task identity, never given to the foreground owner.
                task=delegation.Delegation(secrets.token_hex(16),1,project,prompt,source,path,identity,prompt,source,stamp)
                if self.approve(who,task,approval,raw,expires_ms,False) is not True:return None
                p=SchedulePermit(self,task.task_id,task.revision,secrets.token_hex(16),session_id,raw)
                self._insert(db,p,task,raw,prompt,due,expires_ms,False)
                if not self._live() or root_current() is not True:raise ValueError("root owner retired")
            self._permits[p.scope]=p;return p
        except (ValueError,OSError,sqlite3.Error,UnicodeError):return None

    def take_create(self,who,p):
        if not self._ours(who,p):return None
        try:
            with delegation._db(self.app,write=True) as (db,_,__):
                row=self._row(db,p)
                if not self._valid(db,p,row,("prepared",)):return None
                if db.execute("UPDATE dot_schedule_owner SET phase='creating' WHERE scope=? AND phase='prepared'",
                              (p.scope,)).rowcount!=1:return None
            return json.loads(p.request_json)
        except (ValueError,OSError,sqlite3.Error):return None

    def bind_created(self,who,p,row):
        if not self._ours(who,p) or type(row) is not dict:return False
        plan=json.loads(p.request_json)
        try:
            if (not _id(row.get("id"),r"schedule-[a-f0-9-]{20,64}")
                    or row.get("status")!="active" or row.get("kind")!="at"
                    or row.get("target")!=plan["target"] or row.get("title")!=plan["title"]
                    or row.get("prompt")!=plan["prompt"] or row.get("scheduledAt")!=plan["timing"]["at"]
                    or _utc(row["updatedAt"])<_utc(row["createdAt"]) or row.get("lastDelivery") is not None
                    or row.get("involvedSessionIds")!=[p.session_id]):return False
            with delegation._db(self.app,write=True) as (db,_,__):
                if not self._valid(db,p,self._row(db,p),("creating",)):return False
                return db.execute("UPDATE dot_schedule_owner SET official_id=?,updated_at=?,phase='active' WHERE scope=? AND phase='creating'",
                                  (row["id"],row["updatedAt"],p.scope)).rowcount==1
        except (KeyError,ValueError,OSError,sqlite3.Error):return False

    def consume_delivery(self,who,p,receipt):
        """Only an original official exact view/history receipt, not a model event."""
        if not self._ours(who,p) or type(receipt) is not dict or set(receipt)!={
            "scheduleId","sessionId","messageId","scheduledAt","deliveredAt","prompt"}:return None
        try:
            if (receipt["sessionId"]!=p.session_id or not _id(receipt["messageId"],r"[A-Za-z0-9_-]{1,160}")
                    or type(receipt["prompt"]) is not str):return None
            due,delivered=(_utc(receipt[k]) for k in ("scheduledAt","deliveredAt"))
            with delegation._db(self.app,write=True) as (db,_,__):
                row=self._row(db,p)
                if (not self._valid(db,p,row,("active",)) or row[8]!=receipt["scheduleId"]
                        or due!=row[5] or not due<=delivered<=_now()<row[6]
                        or _hash(receipt["prompt"])!=row[11]):
                    return None
                if db.execute("UPDATE dot_schedule_owner SET phase='delivered',delivery_id=? WHERE scope=? AND phase='active'",
                              (receipt["messageId"],p.scope)).rowcount!=1:return None
            proof=DeliveryPermit(p,receipt["messageId"]);self._deliveries[p.scope]=proof;return proof
        except (ValueError,OSError,sqlite3.Error):return None

    def delivery_current(self,who,proof):
        if type(proof) is not DeliveryPermit:return False
        p=proof.schedule
        if not self._ours(who,p) or self._deliveries.get(p.scope) is not proof:return False
        try:
            with delegation._db(self.app) as (db,_,__):
                row=self._row(db,p)
                return self._valid(db,p,row,("delivered",)) and row[9]==proof.message_id
        except (ValueError,OSError,sqlite3.Error):return False

    def settle(self,who,proof,evidence,*,verified=False):
        if type(verified) is not bool or not self.delivery_current(who,proof):return False
        p=proof.schedule
        if verified and self.verify_result(who,p,proof,evidence) is not True:return False
        try:
            with delegation._db(self.app,write=True) as (db,_,__):
                if not self._valid(db,p,self._row(db,p),("delivered",)):return False
                return db.execute("UPDATE dot_schedule_owner SET phase='settled',result=? WHERE scope=? AND phase='delivered'",
                                  ("verified" if verified else "unverified",p.scope)).rowcount==1
        except (ValueError,OSError,sqlite3.Error):return False

    def create_unknown(self,who,p):
        if not self._known(who,p):return False
        try:
            with delegation._db(self.app,write=True) as (db,_,__):
                return db.execute("UPDATE dot_schedule_owner SET phase='creation_unknown' WHERE scope=? AND phase IN ('prepared','creating')",
                                  (p.scope,)).rowcount==1
        except (ValueError,OSError,sqlite3.Error):return False

    def local_status(self,who,p):
        # Fixed status only. No official ID, prompt, or execution permission.
        if not self._known(who,p):return None
        if p.scope in self._stopped or self._vetoed(p):return 'revoked'
        if not self._live():return 'unknown'
        try:
            with delegation._db(self.app) as (db,_,__):
                row=self._row(db,p)
                if row is not None and row[:3]==(p.task_id,p.revision,p.session_id) and row[10]==_hash(p.request_json):
                    return row[7]
        except (ValueError,OSError,sqlite3.Error):pass
        return 'unknown'

    def stop(self,who,p):
        # Withdrawal for the exact original owner remains possible even if
        # its previously approved scope or cloud service has become unknown.
        if not self._known(who,p):return False
        self._stopped.add(p.scope)  # local veto before any storage or service work
        # A sticky marker protects restart/failed DB writes. This candidate
        # never automatically re-attaches anyway. Never remove on unknown.
        try:
            if self._directory_identity()!=self._parent_id or not self.app._profile_file_current(self.path):
                raise ValueError("original profile replaced")
            fd=os.open(self._marker(p),os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
            try:os.fsync(fd)
            finally:os.close(fd)
        except (OSError,ValueError):pass
        try:
            with delegation._db(self.app,write=True) as (db,_,__):
                return db.execute("UPDATE dot_schedule_owner SET phase='revoked' WHERE scope=?",
                                  (p.scope,)).rowcount==1
        except (ValueError,OSError,sqlite3.Error):return False

    def close(self,who):
        if who is not self.owner:return False
        self._closed=True
        # Persisted records are evidence only on the next process. No
        # permit restoration, task replay, or claims of official pause.
        return True
