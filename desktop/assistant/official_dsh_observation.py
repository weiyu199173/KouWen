"""Strict local receipt for the exact original official DSH Session turn.

This module never creates/resumes a Session, calls a model, authorizes Stop,
or stores raw history. A turn's real completion is not external effect proof.
"""
from __future__ import annotations
import hashlib,json,re,sqlite3
SCOPE_FIELDS=("profileRef","projectRef","taskId","revision","authorityEpoch","ownerGeneration",
    "requestId","goalHash","sessionId","createdAt","messageId","insertionSeq","workspaceId","workspacePath",
    "agentPreset","provider","model","reasoningEffort","endpoint","configuration")
IDENTITY_FIELDS=("profileRef","projectRef","taskId","revision","authorityEpoch","ownerGeneration",
    "requestId","goalHash","sessionId","createdAt","messageId","insertionSeq","configuration")
TERMINAL=frozenset(("completed","failed","stopped","superseded","unknown"))
_STAGES={
    "queued":{"pending":{"pending"}},
    "running":{"claimed":{"claimed"},"entered":{"entered"}},
    "completed":{"turn-end":{"completed"}},
    "failed":{"turn-end":{"error","blocked","max-tokens"}},
    "stopped":{"turn-end":{"aborted"},"pending-remove":{"canceled"}},
    "superseded":{"pending-remove":{"superseded"}},
    "unknown":{"turn-end":{"mixed-user-input","model-mismatch","interrupted","incomplete-turn"}},
}
_MAX_INT=(1<<53)-1
_HEX64=re.compile(r"[0-9a-f]{64}\Z")
_REQ=re.compile(r"[0-9a-f]{24,64}\Z")
_SESSION=re.compile(r"session-[0-9a-f]{32}\Z")

def _int(v,n=0):return type(v) is int and n<=v<=_MAX_INT
def _hex(v,p):return type(v) is str and p.fullmatch(v) is not None
def _token(v):return type(v) is str and 0<len(v.encode())<=512 and not any(x.isspace() or ord(x)<32 for x in v)

def checked_scope(scope):
    if (type(scope) is not dict or set(scope)!=set(SCOPE_FIELDS)
            or not all(_token(scope[k]) for k in ("profileRef","taskId","messageId","workspaceId","agentPreset","model"))
            or not (scope["projectRef"] is None or _token(scope["projectRef"]))
            or not (scope["reasoningEffort"] is None or _token(scope["reasoningEffort"]))
            or not _int(scope["revision"],1) or not _int(scope["createdAt"],1)
            or not _int(scope["authorityEpoch"]) or not _int(scope["ownerGeneration"])
            or not (scope["insertionSeq"] is None or _int(scope["insertionSeq"]))
            or not _hex(scope["requestId"],_REQ) or not _hex(scope["goalHash"],_HEX64)
            or not _hex(scope["configuration"],_HEX64) or not _hex(scope["sessionId"],_SESSION)
            or type(scope["workspacePath"]) is not str or not scope["workspacePath"].startswith("/")
            or "\x00" in scope["workspacePath"] or len(scope["workspacePath"].encode())>4096
            or scope["provider"] not in ("deepseek-official","deepseek-account")
            or type(scope["endpoint"]) is not str or not scope["endpoint"].startswith("https://")
            or len(scope["endpoint"].encode())>512 or scope["agentPreset"]=="kouwen-native-text"):
        raise ValueError("invalid exact original D observation scope")
    return scope

def unavailable(status="unavailable"):
    if status not in ("unavailable","unknown","not_admitted"):raise ValueError("status")
    return {"status":status,"proof":None,"answer":None}

def checked_observation(scope,data):
    checked_scope(scope)
    if type(data) is not dict or set(data)!={"status","proof","answer"}:raise ValueError("invalid D observation")
    status,proof,answer=data["status"],data["proof"],data["answer"]
    if proof is None:
        if status not in ("unavailable","unknown","not_admitted") or answer is not None:
            raise ValueError("unproved D observation")
        return data
    fields=set(IDENTITY_FIELDS)|{"cutSeq","eventSeq","turn","stage","reason","answerHash","answerTruncated","toolFailures"}
    if (type(proof) is not dict or set(proof)!=fields or status not in _STAGES
            or any(type(proof[k]) is not type(scope[k]) or proof[k]!=scope[k] for k in IDENTITY_FIELDS)
            or not _int(proof["cutSeq"],1) or not _int(proof["eventSeq"]) or proof["eventSeq"]>=proof["cutSeq"]
            or scope["insertionSeq"] is not None and proof["eventSeq"]<scope["insertionSeq"]
            or type(proof["stage"]) is not str or type(proof["reason"]) is not str
            or proof["reason"] not in _STAGES[status].get(proof["stage"],set())
            or type(proof["answerTruncated"]) is not bool or type(proof["toolFailures"]) is not bool):
        raise ValueError("wrong original D proof")
    if proof["stage"] in ("pending","pending-remove"):
        if proof["turn"] is not None:raise ValueError("pending has no actual turn")
    elif not _int(proof["turn"],1):raise ValueError("missing actual turn")
    if status=="completed":
        if (type(answer) is not str or len(answer.encode())>8192 or "\x00" in answer
                or not _hex(proof["answerHash"],_HEX64)
                or hashlib.sha256(answer.encode()).hexdigest()!=proof["answerHash"]):
            raise ValueError("actual visible answer mismatch")
    elif answer is not None or proof["answerHash"] is not None or proof["answerTruncated"]:
        raise ValueError("unproved answer")
    return data

def advances(previous,receipt):
    """Monotone exact observation; immutable terminal even when cut grows."""
    if receipt["proof"] is None:return False
    if previous is None:return True
    p=previous["proof"];n=receipt["proof"]
    if (p is None or any(p[k]!=n[k] for k in IDENTITY_FIELDS)
            or n["cutSeq"]<p["cutSeq"] or n["eventSeq"]<p["eventSeq"]):return False
    if previous["status"] in TERMINAL:
        return (previous["status"]==receipt["status"] and
                all(p[k]==n[k] for k in p if k!="cutSeq"))
    if n["eventSeq"]==p["eventSeq"] and (previous["status"]!=receipt["status"] or
                    any(p[k]!=n[k] for k in p if k!="cutSeq")):return False
    # A pre-step interruption can actually requeue the same exact message;
    # a later observed splice proves that, not a UI phase guess.
    return True


# Receipt/observation metadata, same private Assistant/delegation transaction.
# Not another task registry. Existing base submission columns stay unchanged
# for safe old-code fallback; old rows without this exact scope witness are
# historical only and never automatically observed/adopted.
def _canonical(v):return json.dumps(v,ensure_ascii=True,sort_keys=True,separators=(",",":"),allow_nan=False)
def _digest(v):return hashlib.sha256(_canonical(v).encode()).hexdigest()
def _descriptor(config):
    return dict(workspaceId=config.workspace_id,workspacePath=config.workspace_path,
        agentPreset=config.agent_preset,provider=config.provider,model=config.model,
        reasoningEffort=config.reasoning_effort,endpoint=config.endpoint,configuration=config.configuration)
def _table(db):
    db.execute("""CREATE TABLE IF NOT EXISTS dsh_official_submission_lifecycle(
        task_id TEXT NOT NULL,revision INTEGER NOT NULL,request_id TEXT NOT NULL UNIQUE,
        scope_meta TEXT NOT NULL,observation TEXT,stop_id TEXT UNIQUE,stop_state TEXT,
        PRIMARY KEY(task_id,revision))""")
def _row(db,task_id,revision):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='dsh_official_submission_lifecycle'").fetchone():
        return None
    return db.execute("""SELECT request_id,scope_meta,observation,stop_id,stop_state
        FROM dsh_official_submission_lifecycle WHERE task_id=? AND revision=?""",(task_id,revision)).fetchone()

def reserve_metadata(db,task,scope,config):
    if not db.in_transaction or (task.task_id,task.revision)!=(scope["taskId"],scope["revision"]):return False
    _table(db)
    meta={k:scope[k] for k in ("profileRef","projectRef","authorityEpoch","ownerGeneration")}
    meta["descriptorHash"]=_digest(_descriptor(config));meta["submissionHash"]=_digest(scope)
    db.execute("""INSERT INTO dsh_official_submission_lifecycle
        (task_id,revision,request_id,scope_meta,observation,stop_id,stop_state) VALUES(?,?,?,?,NULL,NULL,NULL)""",
        (task.task_id,task.revision,scope["requestId"],_canonical(meta)))
    return True

def observation_scope(db,task_id,revision,submission,config):
    """Derive only from the actual previously consumed submitted proof."""
    row=_row(db,task_id,revision)
    if (row is None or submission is None or submission[:2]!=(task_id,revision)
            or submission[7]!="submitted" or row[0]!=submission[3]
            or config.configuration!=submission[5]):return None
    try:
        meta=json.loads(row[1]);p=json.loads(submission[8]);desc=_descriptor(config)
        if (type(meta) is not dict or set(meta)!={"profileRef","projectRef","authorityEpoch","ownerGeneration","descriptorHash","submissionHash"}
                or meta["descriptorHash"]!=_digest(desc) or meta["submissionHash"]!=submission[6]
                or type(p) is not dict or any(p.get(k)!=v for k,v in (
                    ("taskId",task_id),("revision",revision),("requestId",submission[3]),("goalHash",submission[4])))):
            return None
        scope={k:meta[k] for k in ("profileRef","projectRef","authorityEpoch","ownerGeneration")}
        scope.update(taskId=task_id,revision=revision,requestId=submission[3],goalHash=submission[4],
                     sessionId=submission[2],createdAt=p["createdAt"],messageId=p["messageId"],
                     insertionSeq=p.get("insertionSeq"),**desc)
        return checked_scope(scope)
    except (KeyError,TypeError,ValueError,UnicodeError):return None

def _matches_row(row,scope):
    if row is None or row[0]!=scope["requestId"]:return False
    try:
        m=json.loads(row[1]);desc={k:scope[k] for k in ("workspaceId","workspacePath","agentPreset","provider",
                                                       "model","reasoningEffort","endpoint","configuration")}
        return (m["descriptorHash"]==_digest(desc) and all(m[k]==scope[k] for k in
                         ("profileRef","projectRef","authorityEpoch","ownerGeneration")))
    except (KeyError,TypeError,ValueError):return False

def observed_metadata(db,scope):
    checked_scope(scope)
    row=_row(db,scope["taskId"],scope["revision"])
    if not _matches_row(row,scope):return None
    try:
        previous=None if row[2] is None else json.loads(row[2])
        # This is a locally stored proof, not a raw user answer. Validate
        # exact identity before treating any older observation as current.
        if previous is not None:
            p=previous.get("proof")
            if (type(previous) is not dict or set(previous)!={"status","proof"} or type(p) is not dict
                    or any(p.get(k)!=scope[k] for k in IDENTITY_FIELDS)):
                return None
        return {"observation":previous,"stop_id":row[3],"stop_state":row[4]}
    except (ValueError,TypeError,KeyError,AttributeError):return None

def record_observation(db,scope,data):
    if not db.in_transaction:return False
    checked_observation(scope,data)
    if data["proof"] is None:return False
    old=observed_metadata(db,scope)
    if old is None or not advances(old["observation"],data):return False
    # Store only exact observed proof and status, never duplicate the full
    # visible text or raw official model/tool history in this profile.
    receipt={k:data[k] for k in ("status","proof")}
    return db.execute("""UPDATE dsh_official_submission_lifecycle SET observation=?
        WHERE task_id=? AND revision=? AND request_id=?""",
        (_canonical(receipt),scope["taskId"],scope["revision"],scope["requestId"])).rowcount==1

def reserve_stop(db,scope,stop_id):
    if not db.in_transaction or not _hex(stop_id,_REQ):return False
    old=observed_metadata(db,scope)
    if old is None or old["stop_id"] is not None:return False
    if old["observation"] is not None and old["observation"]["status"] in TERMINAL:return False
    return db.execute("""UPDATE dsh_official_submission_lifecycle SET stop_id=?,stop_state='reserved'
        WHERE task_id=? AND revision=? AND request_id=? AND stop_id IS NULL""",
        (stop_id,scope["taskId"],scope["revision"],scope["requestId"])).rowcount==1

def consume_stop(db,scope,stop_id):
    if not db.in_transaction:return False
    old=observed_metadata(db,scope)
    if old is None or old["stop_id"]!=stop_id or old["stop_state"]!="reserved":return False
    return db.execute("""UPDATE dsh_official_submission_lifecycle SET stop_state='consumed'
        WHERE task_id=? AND revision=? AND request_id=? AND stop_id=? AND stop_state='reserved'""",
        (scope["taskId"],scope["revision"],scope["requestId"],stop_id)).rowcount==1

def finish_stop(db,scope,stop_id,data):
    if not db.in_transaction:return False
    checked_observation(scope,data)
    old=observed_metadata(db,scope)
    if old is None or old["stop_id"]!=stop_id or old["stop_state"] not in ("reserved","consumed"):return False
    status="unknown"
    if data["proof"] is not None and data["status"] in TERMINAL and old["stop_state"]=="consumed":
        if record_observation(db,scope,data):status=data["status"]
    return db.execute("""UPDATE dsh_official_submission_lifecycle SET stop_state=?
        WHERE task_id=? AND revision=? AND request_id=? AND stop_id=?""",
        (status,scope["taskId"],scope["revision"],scope["requestId"],stop_id)).rowcount==1
