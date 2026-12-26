"""Durable approval/receipt extension of the existing Dot Schedule authority.

No local timer, polling a calendar, recurrence computation, or model. Only
accepted original official service records and original user confirmations.
The old one-shot schema is retained and old rows never acquire permission.
"""
from dataclasses import dataclass,field
import json,secrets,sqlite3
from . import delegation,schedule_plan as rules

def canonical(value):
    return json.dumps(value,ensure_ascii=False,separators=(",",":"),sort_keys=True)

def install(db):
    # Existing v1 table and receipts remain readable; additive only. All
    # authority still belongs to the same original private SQLite profile.
    names={r[1] for r in db.execute("PRAGMA table_info(dot_schedule_owner)")}
    for n in ("plan_json","official_json","profile_identity"):
        if n not in names:db.execute(f"ALTER TABLE dot_schedule_owner ADD COLUMN {n} TEXT")
    db.execute("""CREATE TABLE IF NOT EXISTS dot_schedule_occurrence(
       scope TEXT NOT NULL, message_id TEXT NOT NULL, session_id TEXT NOT NULL,
       due_ms INTEGER NOT NULL, delivered_ms INTEGER NOT NULL, phase TEXT NOT NULL,
       result TEXT, PRIMARY KEY(scope,message_id,session_id), UNIQUE(scope,due_ms))""")

def data(db,p):
    return db.execute("SELECT plan_json,official_json,profile_identity,restart_allowed FROM dot_schedule_owner WHERE scope=?",(p.scope,)).fetchone()

def profile_id(app):
    path,identity=delegation._scope(app)
    return canonical(identity)

def bind_record(plan,row,previous=None):
    if not rules.session_id(row.get("target",{}).get("sessionId")) and row.get("target",{}).get("kind")!="new":raise ValueError("missing target")
    normalized=rules.normalized_row(plan,row)
    target=rules.target_binding(plan["target"],row["target"],previous["target"] if previous is not None else None)
    if previous is not None and normalized!=previous["rule"]:raise ValueError("official rule edited")
    result={"rule":normalized,"target":target}
    # For absolute/relative one-shot the originally accepted due is an immutable
    # occurrence. For recurring the service owns the next committed instant.
    due=rules.utc_ms(row["scheduledAt"])
    if previous is None:result["firstDueMs"]=due
    else:result["firstDueMs"]=previous["firstDueMs"]
    result["nextDueMs"]=due
    if normalized["kind"] not in rules.RECURRING and due!=result["firstDueMs"]:raise ValueError("one-shot edited")
    return result

def current_plan(authority,db,p):
    d=data(db,p)
    if d is None or d[0]!=p.request_json or d[2]!=profile_id(authority.app):raise ValueError("wrong persisted profile/plan")
    return json.loads(d[0]),json.loads(d[1]) if d[1] is not None else None,d[3]

def future_record(authority,db,p,row,*,now):
    plan,stored,_=current_plan(authority,db,p)
    if stored is None or row.get("status") not in ("active","ended") or type(row.get("updatedAt")) is not str:
        raise ValueError("no current official row")
    if rules.utc_ms(row["updatedAt"])>now:raise ValueError("unknown future receipt")
    return plan,bind_record(plan,row,stored)

def durable_receipt(row,receipt,plan,binding,now):
    if (row.get("lastDelivery") is None or row["id"]!=receipt["scheduleId"] or
            row["lastDelivery"]!={k:receipt[v] for k,v in (
            ("messageId","messageId"),("targetSessionId","sessionId"),("scheduledAt","scheduledAt"),("deliveredAt","deliveredAt"))}):
        raise ValueError("not actual last delivery")
    due,delivered=rules.utc_ms(receipt["scheduledAt"]),rules.utc_ms(receipt["deliveredAt"])
    if not binding["firstDueMs"]<=due<=delivered<=now or receipt["prompt"]!=plan["prompt"]:raise ValueError("wrong occasion")
    if binding["rule"]["kind"] not in rules.RECURRING and due!=binding["firstDueMs"]:raise ValueError("wrong one-shot")
    if binding["target"]["kind"]=="session":
        if receipt["sessionId"]!=binding["target"]["sessionId"]:raise ValueError("wrong session")
    elif binding["target"]["kind"]!="new":raise ValueError("not delivered reserved session")
    if not rules.session_id(receipt["sessionId"]):raise ValueError("wrong session")
    return due,delivered
