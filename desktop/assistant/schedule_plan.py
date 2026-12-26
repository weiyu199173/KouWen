"""The official Schedule management input, never a local recurrence evaluator.

The Root model proposes only a rule and a target *choice*. The original local
owner supplies a verified existing target (if selected), the dedicated official
preset, expiration and restart authorization. The official Schedule service alone
normalizes rules, decides occurrence times, coalesces and dispatches.
"""
from dataclasses import dataclass
from datetime import datetime
import json,re
from zoneinfo import ZoneInfo

KINDS=frozenset(("at","after","every","daily","weekly","cron","rrule"))
RECURRING=frozenset(("every","daily","weekly","cron","rrule"))
PRESET="kouwen-dot-scheduled"
_UTC=re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z")
_SID=re.compile(r"session-[a-f0-9-]{20,64}")

def utc_ms(value):
    if type(value) is not str or not _UTC.fullmatch(value):raise ValueError("canonical UTC required")
    return int(datetime.fromisoformat(value.replace("Z","+00:00")).timestamp()*1000)

def exact(value,fields):
    return type(value) is dict and set(value)==set(fields)

def string(value,n):
    return type(value) is str and value==value.strip() and bool(value) and "\0" not in value and len(value.encode("utf-8"))<=n

def zone(value):
    if not string(value,128):raise ValueError("timezone")
    ZoneInfo(value)
    return value

def wall(value):
    if not string(value,16) or not re.fullmatch(r"\d\d:\d\d:\d\d(?:\.\d{1,3})?",value):raise ValueError("wall time")
    h,m,s=map(int,value.split(".")[0].split(":"))
    if h>=24 or m>=60 or s>=60:raise ValueError("wall time")
    return value

def parse_timing(timing,now_ms):
    """Only validate typed official input. No local future recurring times."""
    if type(timing) is not dict:raise ValueError("rule")
    k=timing.get("kind")
    if type(k) is not str or k not in KINDS:raise ValueError("rule kind")
    if k=="at" and exact(timing,("kind","at")):
        # Model supplies an unambiguous absolute UTC instant, the local
        # wall-clock zone is already part of the explicit model input.
        if utc_ms(timing["at"])<=now_ms:raise ValueError("past")
    elif k in ("after","every") and exact(timing,("kind",k+"_seconds")):
        n=timing[k+"_seconds"]
        if type(n) is not int or not (60 if k=="every" else 1)<=n<2**53//1000:raise ValueError("interval")
    elif k in ("daily","weekly","cron") and exact(timing,("kind",k)):
        r=timing[k]
        fields={"daily":("time","time_zone"),"weekly":("time","time_zone","weekdays"),"cron":("expression","time_zone")}[k]
        if not exact(r,fields):raise ValueError("rule fields")
        zone(r["time_zone"])
        if k=="cron":
            # Host performs syntax/semantics and DST normalization. No
            # cron evaluator or independent recurrence parser here.
            if not string(r["expression"],512) or len(r["expression"].split())!=5:raise ValueError("cron")
        else:wall(r["time"])
        if k=="weekly":
            days=r["weekdays"]
            if type(days) is not list or not days or any(type(d) is not int or not 1<=d<=7 for d in days) or len(set(days))!=len(days):raise ValueError("weekdays")
    elif k=="rrule" and exact(timing,("kind","rrule")):
        r=timing["rrule"]
        if not string(r,4096) or len(r.splitlines())!=2 or not r.startswith("DTSTART") or not r.splitlines()[1].startswith("RRULE:"):raise ValueError("rrule")
    else:raise ValueError("rule fields")
    return json.loads(json.dumps(timing,ensure_ascii=False))

def target_choice(value):
    if exact(value,("kind",)) and value["kind"] in ("new_once","new"):
        return {"kind":value["kind"]}
    if exact(value,("kind","title")) and value["kind"]=="session" and string(value["title"],480) and len(value["title"])<=120:
        return {"kind":"session","title":value["title"]}
    raise ValueError("target choice")

def session_id(s):
    return type(s) is str and _SID.fullmatch(s) is not None

def official_target(choice,existing=None):
    if choice["kind"]=="session":
        if not session_id(existing):raise ValueError("no approved existing official session")
        return {"kind":"session","sessionId":existing}
    return {"kind":choice["kind"],"create":{"agentPreset":PRESET}}

def valid_target(target):
    return (exact(target,("kind","sessionId")) and target["kind"]=="session" and session_id(target["sessionId"])) or (
        exact(target,("kind","create")) and target["kind"] in ("new_once","new") and target["create"]=={"agentPreset":PRESET})

def normalized_row(plan,row):
    """Freeze the actual official-normalized durable rule, not guessed times.

    This is only called for the actual authenticated create/view response. The
    same normalized record is required for future deliveries/after restart.
    """
    if type(row) is not dict or row.get("kind")!=plan["timing"]["kind"] or row.get("title")!=plan["title"] or row.get("prompt")!=plan["prompt"]:raise ValueError("official row")
    k=row["kind"]
    fields={"at":(),"after":("afterSeconds",),"every":("everySeconds",),"daily":("time","timeZone"),
            "weekly":("time","timeZone","weekdays"),"cron":("expression","timeZone"),"rrule":("rrule",)}[k]
    values={n:row[n] for n in fields}
    if k in ("after","every") and values[fields[0]]!=plan["timing"][k+"_seconds"]:raise ValueError("interval changed")
    if k=="at" and row.get("scheduledAt")!=plan["timing"]["at"]:raise ValueError("instant changed")
    if k in ("daily","weekly","cron"):
        zone(values["timeZone"])
        if k!="cron":wall(values["time"])
        if k=="weekly" and sorted(plan["timing"][k]["weekdays"])!=values["weekdays"]:raise ValueError("weekdays changed")
        if k=="cron" and not string(values["expression"],512):raise ValueError("cron")
    if k=="rrule" and not string(values["rrule"],4096):raise ValueError("rrule")
    return {"kind":k,**values}

def target_binding(request,row_target,previous=None):
    """Explicit original DSH new_once transition is the only target change."""
    if request["kind"]=="session":
        if row_target!=request:raise ValueError("target changed")
        return request
    def allowed_create(c):
        return (c==request["create"] or (exact(c,("agentPreset","workspaceId")) and
            c["agentPreset"]==PRESET and string(c["workspaceId"],512)))
    if request["kind"]=="new":
        if not exact(row_target,("kind","create")) or row_target["kind"]!="new" or not allowed_create(row_target["create"]):raise ValueError("target changed")
        if previous is not None and row_target!=previous:raise ValueError("target changed")
        return row_target
    if (exact(row_target,("kind","sessionId","create")) and row_target["kind"]=="new_once" and
            session_id(row_target["sessionId"]) and allowed_create(row_target["create"])):
        if previous is not None and previous!=row_target:raise ValueError("reserved target changed")
        return row_target
    if (previous is not None and exact(row_target,("kind","sessionId")) and row_target["kind"]=="session" and
            row_target["sessionId"]==previous.get("sessionId")):
        return row_target
    raise ValueError("target changed")
