"""Multi-top-level ordinary DSH identity in the original private profile.

No scheduler, model, second memory/authority, input or provider. The trusted
independent Root passes its existing current, authorized fresh work proposal
and request identity; official transport/Agent/Session binding remains separate.
The existing physical foreground slot and its exact native gates never change.
"""
import hashlib
import re
import secrets
import sqlite3
from . import delegation,host_life,task_history

_DELEGATION_COLUMNS=("slot","task_id","revision","project","goal","source","original_goal","original_source","project_stamp","active")
_LIFE_COLUMNS=("slot","task_id","nonce","profile_id","lock_id","pulse_id")
_TASK_TABLE="dsh_backend_delegation"
_LIFE_TABLE="dsh_backend_host_life"
_TASK_SQL="""CREATE TABLE dsh_backend_delegation(
    slot INTEGER PRIMARY KEY,task_id TEXT NOT NULL UNIQUE,revision INTEGER NOT NULL,
    project TEXT,goal TEXT NOT NULL,source TEXT NOT NULL,original_goal TEXT NOT NULL,
    original_source TEXT NOT NULL,project_stamp TEXT,active INTEGER NOT NULL CHECK(active IN (0,1,2)),
    root_request_id TEXT UNIQUE)"""
_LIFE_SQL="""CREATE TABLE dsh_backend_host_life(
    slot INTEGER PRIMARY KEY,task_id TEXT NOT NULL UNIQUE,nonce TEXT NOT NULL,
    profile_id TEXT NOT NULL,lock_id TEXT NOT NULL,pulse_id TEXT NOT NULL)"""


def _columns(db,table):return tuple(r[1] for r in db.execute(f"PRAGMA table_info({table})"))


def _schema(db,table):
    row=db.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?",(table,)).fetchone()
    return "".join(row[0].lower().split()) if row is not None and isinstance(row[0],str) else None


def _unique(db,table,column):
    # Only fixed internal tables/index names read from the private schema.
    # Avoid string interpolation of an arbitrary identifier from the database.
    return any(unique and [r[2] for r in db.execute("SELECT * FROM pragma_index_info(?)",(name,))]==[column]
               for _,name,unique,*_ in db.execute(f"PRAGMA index_list({table})"))


def is_many(db):
    return _columns(db,_TASK_TABLE)==_DELEGATION_COLUMNS+("root_request_id",) and _unique(db,_TASK_TABLE,"task_id") and _unique(db,_TASK_TABLE,"root_request_id")


def _migrate_table(db,table,old_columns,new_columns,sql,unique_columns):
    before=_columns(db,table)
    if not before:db.execute(sql)
    elif before==old_columns and "check(slot=1)" in (_schema(db,table) or ""):
        # Exact supported original single-slot schema; move its row(s) in the
        # SAME transaction, never silently drop/recreate data or liveness.
        if db.execute(f"SELECT count(*) FROM {table} WHERE slot<>1").fetchone()!=(0,):raise ValueError("invalid old backend slot")
        old=table+"_migration_old"
        if _columns(db,old):raise ValueError("unfinished backend migration")
        db.execute(f"ALTER TABLE {table} RENAME TO {old}")
        db.execute(sql)
        names=",".join(old_columns)
        db.execute(f"INSERT INTO {table}({names}) SELECT {names} FROM {old}")
        db.execute(f"DROP TABLE {old}")
    elif before!=new_columns:raise ValueError("unknown backend schema")
    if _columns(db,table)!=new_columns or any(not _unique(db,table,column) for column in unique_columns):
        raise ValueError("backend uniqueness not proven")


def _prepare(db):
    _migrate_table(db,_TASK_TABLE,_DELEGATION_COLUMNS,_DELEGATION_COLUMNS+("root_request_id",),_TASK_SQL,("task_id","root_request_id"))
    _migrate_table(db,_LIFE_TABLE,_LIFE_COLUMNS,_LIFE_COLUMNS,_LIFE_SQL,("task_id",))


def _same_unsettled_goal(db,project,text):
    """Independent user request does not authorize an exact duplicate in-flight
    or unknown task. A genuine last observed reply is evidence, not an effect
    permission; new work still requires its new user grant and epoch.
    """
    scope=task_history._scope(project);epoch=task_history._epoch(db,scope)
    rows=db.execute("SELECT task_id,revision,goal,original_goal FROM dsh_backend_delegation WHERE project IS ? AND active<>0",(project,)).fetchall()
    primary=delegation._row(db)
    if primary is not None and primary[2]==project and primary[-1]!=0:rows.append((primary[0],primary[1],primary[3],primary[6]))
    for task_id,revision,goal,original in rows:
        if text.strip() not in (goal.strip(),original.strip()):continue
        if epoch is None or not task_history._exists(db,"observed_dsh_turn"):return True
        last=db.execute("SELECT status FROM observed_dsh_turn WHERE scope=? AND epoch=? AND task_id=? AND revision=? ORDER BY local_no DESC LIMIT 1",(scope,epoch,task_id,revision)).fetchone()
        if last!=("reply",):return True
    return False


def start(app,project,text,*,source,root_request_id,expected_stamp,expected_chat_epoch,physical_fence,current,can_tick,official_projection=False):
    """A distinct already-authorized top-level text task on the original profile.

    `current` is the existing trusted Root input/proposal owner; `can_tick` is
    original Host task liveness for this exact registry entry. This does not
    select a model, grant tools or create an official Session. No automatic
    restoration or replay of an earlier task/request is offered. Modern
    official_projection is only the authenticated DSH lane correlation: no
    foreground visual state or previously worded business objective is its
    admission authority. The official engine owns those Sessions and tools.
    """
    delegation._validate(project,text,source)
    if (type(root_request_id) is not str or not re.fullmatch(r"[0-9a-f]{24,64}",root_request_id)
            or type(expected_chat_epoch) is not int or not callable(current) or not callable(can_tick)
            or type(official_projection) is not bool or official_projection and physical_fence is not None
            or physical_fence is not None and (type(physical_fence) is not tuple or len(physical_fence)!=4)
            or current() is not True):raise ValueError("exact authorized new backend objective required")
    physical=None
    if not official_projection:
        with delegation._db(app) as (db,path,identity):
            if task_history.visual_fence_in(app,db,project)!=physical_fence:raise ValueError("visual scope changed")
            physical_row=delegation._row(db) if physical_fence is not None else None
            if physical_row is not None and text.strip() in (physical_row[3].strip(),physical_row[6].strip()):raise ValueError("unknown physical goal cannot be replayed")
            physical=delegation._from_row(physical_row,path,identity,paused=True)
        if physical is not None and not delegation.retire_physical_unknown(app,physical):raise ValueError("old visual veto unknown")
    else:
        # Observe the selected profile identity only. No visual state is read
        # as a business gate, and no historical input/effect marker is retired.
        with delegation._db(app) as (db,path,identity):pass
    owner=host_life.Owner(path,secrets.token_hex(16),can_tick,backend=True,many=True)
    task=None
    try:
        with delegation._db(app,write=True) as (db,path,identity):
            if (current() is not True or delegation._project_stamp(db,project)!=expected_stamp
                    or db.execute("SELECT epoch FROM chat_epoch WHERE k=1").fetchone()!=(expected_chat_epoch,)
                    or not official_projection and task_history.visual_fence_in(app,db,project)!=physical_fence
                    or physical is not None and not delegation._marked(physical,"stop")):
                raise ValueError("new backend authority changed")
            if physical_fence is not None:
                row=delegation._row(db)
                if not row or text.strip() in (row[3].strip(),row[6].strip()):raise ValueError("unknown physical goal cannot be replayed")
            _prepare(db)
            if not official_projection and (_same_unsettled_goal(db,project,text) or task_history._retired_visual_goal_in(db,project,text,text)):
                raise ValueError("existing same or unknown retired goal not settled")
            if db.execute("SELECT 1 FROM dsh_backend_delegation WHERE root_request_id=?",(root_request_id,)).fetchone():
                raise ValueError("root request already consumed")
            task=delegation.Delegation(owner.task_id,1,project,text,source,path,identity,text,source,expected_stamp,backend_only=True)
            db.execute("INSERT INTO dsh_backend_delegation(task_id,revision,project,goal,source,original_goal,original_source,project_stamp,active,root_request_id) VALUES(?,?,?,?,?,?,?,?,1,?)",
                       (task.task_id,task.revision,project,text,source,text,source,expected_stamp,root_request_id))
            owner.bind(db)
            if current() is not True:raise ValueError("root owner retired")
        creators=getattr(app,"_dsh_backend_creators",None)
        if creators is None:creators={};app._dsh_backend_creators=creators
        creators[task.task_id]=owner
        owner.start(app)
        if current() is not True:
            # No external admission happened. Withdraw only this local task;
            # on a busy writer its task-specific veto still prevents use.
            delegation.revoke(app,task);raise ValueError("root owner retired after local commit")
        return task
    except BaseException:
        owner.close()
        if task is not None:
            creators=getattr(app,"_dsh_backend_creators",{})
            if creators.get(task.task_id) is owner:creators.pop(task.task_id,None)
        raise


def lane_names(task_id,request_id,nonce):
    """Short private AF_UNIX path names, never the grant/owner identity.

    The caller still verifies exact full signed grant and socket ownership,
    creating each file exclusively. A path collision denies rather than reuse.
    """
    if not all(type(v) is str and re.fullmatch(r"[a-f0-9]{"+str(n)+r"}",v) for v,n in ((task_id,32),(request_id,24),(nonce,64))):return None
    stem="o-"+hashlib.sha256((task_id+":"+request_id+":"+nonce).encode("ascii")).hexdigest()[:16]
    return {"socket":stem+".sock","grant":stem+".json"}
