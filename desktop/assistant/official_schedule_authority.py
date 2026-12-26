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
from . import delegation,dsh_project,schedule_plan as rules,schedule_authority_v2 as v2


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
    version:int=1


@dataclass(frozen=True,eq=False,slots=True,repr=False)
class DeliveryPermit:
    schedule:SchedulePermit
    message_id:str
    session_id:str|None=None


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
        self._permits={};self._stopped=set();self._deliveries={};self._restored_floor={};self._closed=False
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
                and self._ours(self.owner,p) and (p.version==1 or v2.current_plan(self,db,p)[0]==json.loads(p.request_json)))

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
        db.execute("""INSERT INTO dot_schedule_owner(scope,task_id,revision,session_id,project,project_stamp,plan_sha,prompt_sha,
                    due_ms,expires_ms,restart_allowed,phase,official_id,delivery_id,updated_at,result)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?,'prepared',NULL,NULL,NULL,NULL)""",
                   (p.scope,p.task_id,p.revision,p.session_id,task.project,task.project_stamp,
                    _hash(raw),_hash(prompt),due,expires_ms,int(allow_restart)))

    def prepare_independent(self,who,*,project,source,stamp,previous,epoch,session_id,
                            title,prompt,at,expires_ms,approval,root_current,timing=None,target=None,allow_restart=False):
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
            modern=timing is not None
            if type(allow_restart) is not bool or (not modern and allow_restart):return None
            if modern:
                timing=rules.parse_timing(timing,_now())
                if not rules.valid_target(target) or expires_ms<=_now():return None
                if timing["kind"]=="at" and _utc(timing["at"])>=expires_ms:return None
                if timing["kind"] in ("after","every") and _now()+timing[timing["kind"]+"_seconds"]*1000>=expires_ms:return None
                due=_utc(timing["at"]) if timing["kind"]=="at" else _now()
                plan=dict(title=title,prompt=prompt,timing=timing,target=target)
            else:
                due=_utc(at)
                if not _now()<due<expires_ms:return None
                plan=dict(title=title,prompt=prompt,timing=dict(kind="at",at=at),target=dict(kind="session",sessionId=session_id))
            if root_current() is not True:return None
            delegation._validate(project,prompt,source)
            raw=json.dumps(plan,ensure_ascii=False,separators=(",",":"))
            with delegation._db(self.app,write=True) as (db,path,identity):
                predecessor=delegation._from_row(delegation._row(db),path,identity,paused=True)
                if (predecessor!=previous or db.execute("SELECT epoch FROM chat_epoch WHERE k=1").fetchone()!=(epoch,)
                        or delegation._project_stamp(db,project)!=stamp or not self._live() or root_current() is not True):
                    return None
                # Local long-task identity, never given to the foreground owner.
                task=delegation.Delegation(secrets.token_hex(16),1,project,prompt,source,path,identity,prompt,source,stamp)
                if self.approve(who,task,approval,raw,expires_ms,allow_restart) is not True:return None
                p=SchedulePermit(self,task.task_id,task.revision,secrets.token_hex(16),session_id,raw,2 if modern else 1)
                self._insert(db,p,task,raw,prompt,due,expires_ms,allow_restart)
                if modern:
                    v2.install(db)
                    db.execute("UPDATE dot_schedule_owner SET plan_json=?,profile_identity=? WHERE scope=?",
                               (raw,v2.profile_id(self.app),p.scope))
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
        if p.version==2:return self._bind_modern(who,p,row)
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
        if self._ours(who,p) and p.version==2:return self._consume_modern(who,p,receipt)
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
        if self._ours(who,p) and p.version==2:return self._modern_current(who,proof)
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
        if p.version==2:return self._settle_modern(who,proof,verified)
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
                    if p.version==2 and row[7]=="active" and db.execute(
                        "SELECT 1 FROM dot_schedule_occurrence WHERE scope=? AND phase='delivered' LIMIT 1",(p.scope,)).fetchone():return "delivered"
                    return row[7]
        except (ValueError,OSError,sqlite3.Error):pass
        return 'unknown'

    def _bind_modern(self,who,p,record):
        try:
            if (not _id(record.get("id"),r"schedule-[a-f0-9-]{20,64}") or record.get("status")!="active"
                    or record.get("lastDelivery") is not None or _utc(record["updatedAt"])<_utc(record["createdAt"])):return False
            with delegation._db(self.app,write=True) as (db,_,__):
                row=self._row(db,p)
                if not self._valid(db,p,row,("creating",)):return False
                plan,stored,_=v2.current_plan(self,db,p)
                if stored is not None:return False
                binding=v2.bind_record(plan,record)
                if not _now()<binding["firstDueMs"]<row[6]:return False
                return db.execute("""UPDATE dot_schedule_owner SET official_id=?,official_json=?,updated_at=?,due_ms=?,phase='active'
                    WHERE scope=? AND phase='creating'""",(record["id"],v2.canonical(binding),record["updatedAt"],binding["firstDueMs"],p.scope)).rowcount==1
        except (ValueError,TypeError,KeyError,OSError,sqlite3.Error):return False

    def _consume_modern(self,who,p,receipt):
        if type(receipt) is not dict or set(receipt)!={"scheduleId","sessionId","messageId","scheduledAt","deliveredAt","prompt","record"}:return None
        try:
            if not _id(receipt["messageId"],r"[A-Za-z0-9_-]{1,160}"):return None
            record=receipt["record"]
            with delegation._db(self.app,write=True) as (db,_,__):
                row=self._row(db,p)
                if not self._valid(db,p,row,("active",)) or row[8]!=receipt["scheduleId"]:return None
                _,previous,_=v2.current_plan(self,db,p)
                plan,binding=v2.future_record(self,db,p,record,now=_now())
                due,delivered=v2.durable_receipt(record,receipt,plan,binding,_now())
                # Original timed recurring delivery advances the stored
                # next occurrence; a manual/source delivery does not.
                if due<previous["nextDueMs"] or due<self._restored_floor.get(p.scope,0):return None
                if binding["rule"]["kind"] in rules.RECURRING:
                    if record["status"]=="active" and not binding["nextDueMs"]>due:return None
                    if record["status"]=="ended" and binding["nextDueMs"]!=due:return None
                if not due<=delivered<row[6] or _utc(record["updatedAt"])<_utc(row[12]):return None
                last=db.execute("SELECT MAX(due_ms) FROM dot_schedule_occurrence WHERE scope=?",(p.scope,)).fetchone()[0]
                if last is not None and due<=last:return None
                db.execute("INSERT INTO dot_schedule_occurrence VALUES(?,?,?,?,?,'delivered',NULL)",
                           (p.scope,receipt["messageId"],receipt["sessionId"],due,delivered))
                db.execute("UPDATE dot_schedule_owner SET official_json=?,updated_at=? WHERE scope=?",
                           (v2.canonical(binding),record["updatedAt"],p.scope))
            proof=DeliveryPermit(p,receipt["messageId"],receipt["sessionId"])
            self._deliveries[(p.scope,proof.message_id,proof.session_id)]=proof
            return proof
        except (ValueError,TypeError,KeyError,OSError,sqlite3.Error):return None

    def _modern_current(self,who,proof):
        p=proof.schedule
        if self._deliveries.get((p.scope,proof.message_id,proof.session_id)) is not proof:return False
        try:
            with delegation._db(self.app) as (db,_,__):
                return self._valid(db,p,self._row(db,p),("active",)) and db.execute(
                    "SELECT phase FROM dot_schedule_occurrence WHERE scope=? AND message_id=? AND session_id=?",
                    (p.scope,proof.message_id,proof.session_id)).fetchone()==("delivered",)
        except (ValueError,OSError,sqlite3.Error):return False

    def _settle_modern(self,who,proof,verified):
        p=proof.schedule
        try:
            with delegation._db(self.app,write=True) as (db,_,__):
                if not self._valid(db,p,self._row(db,p),("active",)):return False
                if db.execute("""UPDATE dot_schedule_occurrence SET phase='settled',result=? 
                      WHERE scope=? AND message_id=? AND session_id=? AND phase='delivered'""",
                    ("verified" if verified else "unverified",p.scope,proof.message_id,proof.session_id)).rowcount!=1:return False
                if json.loads(p.request_json)["timing"]["kind"] not in rules.RECURRING:
                    db.execute("UPDATE dot_schedule_owner SET phase='settled',result=? WHERE scope=?",
                               ("verified" if verified else "unverified",p.scope))
            self._deliveries.pop((p.scope,proof.message_id,proof.session_id),None)
            return True
        except (ValueError,OSError,sqlite3.Error):return False

    def abandon_delivery(self,who,proof):
        # A batch with a foreign/rejected member never starts a model.
        # A previously consumed neighboring receipt becomes unknown, not
        # verified and never replayable. Future official occurrences can run.
        if not self.delivery_current(who,proof) or proof.schedule.version!=2:return False
        p=proof.schedule
        try:
            with delegation._db(self.app,write=True) as (db,_,__):
                if not self._valid(db,p,self._row(db,p),("active",)):return False
                if db.execute("""UPDATE dot_schedule_occurrence SET phase='unknown'
                     WHERE scope=? AND message_id=? AND session_id=? AND phase='delivered'""",
                    (p.scope,proof.message_id,proof.session_id)).rowcount!=1:return False
            self._deliveries.pop((p.scope,proof.message_id,proof.session_id),None)
            return True
        except (ValueError,OSError,sqlite3.Error):return False

    def selected_session(self,who,p):
        # Only a previously approved dedicated official schedule Session.
        # Never accept a model-supplied Session ID or silently change target.
        if not self._known(who,p) or p.version!=2 or self._vetoed(p) or not self._live():return None
        try:
            with delegation._db(self.app) as (db,_,__):
                row=self._row(db,p);_,stored,_=v2.current_plan(self,db,p)
                if (row is None or row[7] not in ("active","settled") or stored is None or
                      delegation._project_stamp(db,row[3])!=row[4]):return None
                t=stored["target"]
                if t["kind"]=="session":return t["sessionId"]
        except (ValueError,TypeError,KeyError,OSError,sqlite3.Error):pass
        return None

    def restoration_candidates(self,who):
        # Explicit restart authorization, same original profile identity.
        # No re-create of unknown or previous pending work. Only a new
        # original official view can promote these candidates to live.
        if who is not self.owner or not self._live():return []
        candidates=[]
        try:
            with delegation._db(self.app,write=True) as (db,_,__):
                names={r[1] for r in db.execute("PRAGMA table_info(dot_schedule_owner)")}
                if "plan_json" not in names:return []
                for scope,task,rev,sid,raw,official,identity,project,stamp,expiry in db.execute("""SELECT scope,task_id,revision,session_id,plan_json,official_json,profile_identity,project,project_stamp,expires_ms
                       FROM dot_schedule_owner WHERE restart_allowed=1 AND phase='active' AND plan_json IS NOT NULL AND official_json IS NOT NULL"""):
                    if (scope in self._permits or not _id(scope,r"[a-f0-9]{32}") or expiry<=_now()
                            or identity!=v2.profile_id(self.app) or delegation._project_stamp(db,project)!=stamp):continue
                    p=SchedulePermit(self,task,rev,scope,sid,raw,2)
                    if self._vetoed(p):continue
                    row=self._row(db,p)
                    if row is None or row[10]!=_hash(raw) or not _id(row[8],r"schedule-[a-f0-9-]{20,64}"):continue
                    # A former in-flight occurrence is unknown, never replayed.
                    db.execute("UPDATE dot_schedule_occurrence SET phase='unknown' WHERE scope=? AND phase='delivered'",(scope,))
                    candidates.append((p,row[8],json.loads(official)))
            for p,id,stored in candidates:self._permits[p.scope]=p
            return candidates
        except (ValueError,TypeError,KeyError,OSError,sqlite3.Error):return []

    def restore_record(self,who,p,record):
        if not self._ours(who,p) or p.version!=2:return False
        try:
            with delegation._db(self.app,write=True) as (db,_,__):
                row=self._row(db,p)
                if not self._valid(db,p,row,("active",)) or row[8]!=record["id"] or record["status"]!="active":return False
                _,stored,restart=v2.current_plan(self,db,p)
                if restart!=1 or stored is None:return False
                _,binding=v2.future_record(self,db,p,record,now=_now())
                if _utc(record["updatedAt"])<_utc(row[12]):return False
                # A delivery while owner was absent is not a fresh live
                # task. Record a durable unknown and reject any replay.
                last=record.get("lastDelivery")
                if last is not None:
                    due=_utc(last["scheduledAt"]);delivered=_utc(last["deliveredAt"])
                    db.execute("INSERT OR IGNORE INTO dot_schedule_occurrence VALUES(?,?,?,?,?,'unknown',NULL)",
                               (p.scope,last["messageId"],last["targetSessionId"],due,delivered))
                db.execute("UPDATE dot_schedule_owner SET official_json=?,updated_at=? WHERE scope=?",
                           (v2.canonical(binding),record["updatedAt"],p.scope))
            # Explicit opt-in permits future official occurrences only.
            # An overdue receipt from the absent period is not replayed.
            self._restored_floor[p.scope]=_now()
            return True
        except (ValueError,TypeError,KeyError,OSError,sqlite3.Error):return False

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
            directory=os.open(self.path.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
            try:
                info=os.fstat(directory)
                if (info.st_dev,info.st_ino)!=self._parent_id:raise ValueError("original profile directory replaced")
                os.fsync(directory)
            finally:os.close(directory)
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
