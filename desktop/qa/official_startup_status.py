"""Read only a new opt-in official alpha.1 content-free startup journal.

The existing official Desktop writes fixed milestone/update enums. Do not read
its normal logs, crash reports, profile, raw diagnostic stack or user data.
No waiting, retry, or inference that a provider is ready from this observation.
"""
import json,os,re,stat
from pathlib import Path

_NAME=re.compile(r"[0-9]{1,20}-[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\.jsonl\Z")
_TIME=re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{3}Z\Z")
_VERSION=re.compile(r"[0-9A-Za-z.+-]{1,64}\Z")
_BASIC={"schemaVersion","sequence","time","pid","version","event"}
_ACTION={"started","workspace-ready","workspace-failed","check-requested","download-requested","install-confirmed",
         "quit-requested","policy-login-opened","policy-login-returned","policy-login-cancelled","policy-login-failed"}
_UPDATE={"phase","targetVersion","percent","failedOperation","errorCode"}
_PHASE={"idle","checking","available","downloading","verifying","installing","ready","error"}
_CODES={"ETIMEDOUT","ENOSPC","ERR_INTERNET_DISCONNECTED","ERR_CONNECTION_RESET","ERR_CONNECTION_CLOSED",
        "ERR_NAME_NOT_RESOLVED","ERR_UPDATER_INVALID_SIGNATURE","ERR_UPDATER_CHECKSUM_MISMATCH","UNCLASSIFIED"}
_LIMIT=65536

def create_journal(runtime,pair):
    if not isinstance(pair,str) or not re.fullmatch(r"[0-9a-f]{32}",pair):
        raise ValueError("invalid private startup journal identity")
    path=runtime/("kouwen-official-startup-"+pair)
    path.mkdir(mode=0o700)
    return path

def _pairs(pairs):
    result={}
    for key,value in pairs:
        if key in result:raise ValueError("duplicate field")
        result[key]=value
    return result

def _writer_current(pid,launch_pid):
    try:
        return os.getpgid(pid)==os.getsid(pid)==launch_pid
    except (OSError,ValueError):return False

def _kept(root):
    s=root.lstat()
    return root.is_absolute() and root.resolve(strict=True)==root and stat.S_ISDIR(s.st_mode) and s.st_uid==os.getuid() and stat.S_IMODE(s.st_mode)==0o700

def startup_stage(root,launch_pid):
    """Return one fixed observation of this launch, never path/PID/text.

    Unknown is deliberate on a foreign writer, ambiguous journal, unknown
    fields, concurrent incomplete line, or unproved process group. Update
    error is *not* a backend workspace failure.
    """
    if type(launch_pid) is not int or launch_pid<=0:return "unconfirmed"
    try:
        if not _kept(root):return "unconfirmed"
        entries=list(root.iterdir())
        if not entries:return "not_observed"
        if len(entries)!=1 or not _NAME.fullmatch(entries[0].name):return "unconfirmed"
        path=entries[0];before=path.lstat()
        if (not stat.S_ISREG(before.st_mode) or before.st_uid!=os.getuid()
                or before.st_nlink!=1 or stat.S_IMODE(before.st_mode)!=0o600 or before.st_size>_LIMIT):
            return "unconfirmed"
        with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),"rb") as f:
            s=os.fstat(f.fileno())
            if (not stat.S_ISREG(s.st_mode) or (s.st_dev,s.st_ino)!=(before.st_dev,before.st_ino)
                    or s.st_uid!=os.getuid() or s.st_nlink!=1 or stat.S_IMODE(s.st_mode)!=0o600
                    or s.st_size>_LIMIT):return "unconfirmed"
            data=f.read(_LIMIT+1)
        if len(data)>_LIMIT or len(data)!=s.st_size:return "unconfirmed"
        if not data:return "not_observed"
        if not data.endswith(b"\n"):return "unconfirmed"
        lines=data.splitlines()
        if len(lines)>256:return "unconfirmed"
        stage="not_observed";pid=None
        for i,line in enumerate(lines):
            record=json.loads(line.decode("utf-8"),object_pairs_hook=_pairs)
            if (not isinstance(record,dict) or not _BASIC<=set(record)
                    or type(record["schemaVersion"]) is not int or record["schemaVersion"]!=1
                    or type(record["sequence"]) is not int or record["sequence"]!=i
                    or type(record["pid"]) is not int or record["pid"]<=0
                    or record["version"]!="0.4.0-alpha.1" or not isinstance(record["time"],str)
                    or not _TIME.fullmatch(record["time"])):return "unconfirmed"
            if pid is None:pid=record["pid"]
            if record["pid"]!=pid:return "unconfirmed"
            event=record["event"]
            if event=="state":
                if (not set(record)<=_BASIC|_UPDATE or record.get("phase") not in _PHASE
                        or "targetVersion" in record and (not isinstance(record["targetVersion"],str) or not _VERSION.fullmatch(record["targetVersion"]))
                        or "percent" in record and (type(record["percent"]) is not int or not 0<=record["percent"]<=100)
                        or "failedOperation" in record and record["failedOperation"] not in ("check","download","install","configuration")
                        or "errorCode" in record and record["errorCode"] not in _CODES):return "unconfirmed"
                if i==0:return "unconfirmed"
                continue
            if not isinstance(event,str) or event not in _ACTION or set(record)!=_BASIC:return "unconfirmed"
            if i==0 and event!="started" or i!=0 and event=="started":return "unconfirmed"
            if event=="started":stage="starting"
            elif event=="workspace-ready":stage="workspace_ready"
            elif event=="workspace-failed":stage="workspace_failed"
            elif event=="quit-requested":stage="quit_requested"
        return stage if _writer_current(pid,launch_pid) and _kept(root) else "unconfirmed"
    except (OSError,ValueError,UnicodeError,TypeError,KeyError,RuntimeError):
        return "unconfirmed"
