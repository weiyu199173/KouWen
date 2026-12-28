"""Private actual X11 display picker preflight against the packaged binary.

Only the native metadata-only CLI is invoked; no owner token, provider
credential, screen capture, input backend, Brain or OS-device session.
"""
from __future__ import annotations
import asyncio,json,math,re
from dataclasses import dataclass
from .native_owner_process import verify_native_executable

LIMIT=65536
SIG=re.compile(r"[0-9a-f]{64}\Z")
_ENV=frozenset(("HOME","USER","LOGNAME","PATH","LANG","LC_ALL","LC_CTYPE","TZ",
    "DISPLAY","WAYLAND_DISPLAY","XDG_RUNTIME_DIR","XDG_SESSION_TYPE","XAUTHORITY"))

@dataclass(frozen=True,slots=True)
class X11DisplayChoice:
    id:int
    width_pt:int
    height_pt:int
    scale:float
    origin:tuple[int,int]
    label:str
    target_signature:str

def _pairs(rows):
    out={}
    for k,v in rows:
        if k in out:raise ValueError("duplicate native display field")
        out[k]=v
    return out
def _int_numeric(v,lo,hi):
    return type(v) in (int,float) and math.isfinite(v) and lo<=v<=hi and int(v)==v
def parse_owner_displays(raw):
    if type(raw) is not bytes or not 0<len(raw)<=LIMIT:raise ValueError("actual native display metadata required")
    e=json.loads(raw,object_pairs_hook=_pairs)
    if (type(e) is not dict or set(e)!={"v","source","displays"}
            or type(e["v"]) is not int or e["v"]!=1 or e["source"]!="x11"
            or type(e["displays"]) is not list or not 1<=len(e["displays"])<=32):
        raise ValueError("invalid actual X11 display metadata")
    out=[];seen=set()
    for j,d in enumerate(e["displays"],1):
        if (type(d) is not dict or set(d)!={"id","width_pt","height_pt","scale","origin","label","target_signature"}
                or type(d["id"]) is not int or d["id"]!=j
                or not _int_numeric(d["width_pt"],1,65535) or not _int_numeric(d["height_pt"],1,65535)
                or type(d["scale"]) not in (int,float) or d["scale"]!=1
                or type(d["origin"]) is not list or len(d["origin"])!=2
                or any(not _int_numeric(x,-32768,32767) for x in d["origin"])
                or type(d["label"]) is not str or not d["label"].strip() or len(d["label"])>80
                or not d["label"].isprintable()
                or type(d["target_signature"]) is not str or SIG.fullmatch(d["target_signature"]) is None
                or d["target_signature"] in seen):
            raise ValueError("invalid or ambiguous actual display choice")
        seen.add(d["target_signature"])
        out.append(X11DisplayChoice(d["id"],int(d["width_pt"]),int(d["height_pt"]),1.,
                   tuple(map(int,d["origin"])),d["label"],d["target_signature"]))
    return tuple(out)

async def preflight_x11_displays(*,executable,expected_sha256,desktop_env,timeout=5.0):
    p=verify_native_executable(executable,expected_sha256)
    if type(desktop_env) is not dict or type(timeout) not in (int,float) or not 0<timeout<=10:
        raise ValueError("actual desktop environment and bounded preflight required")
    env={k:v for k,v in desktop_env.items() if k in _ENV and isinstance(v,str)}
    if not env.get("DISPLAY"):raise ValueError("actual selected X11 session unavailable")
    # Execute the exact verified binary's fixed *metadata only* switch,
    # with no credentials/owner token or fallback to another DISPLAY.
    child=await asyncio.create_subprocess_exec(str(p),"--list-owner-displays",stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.DEVNULL,env=env,cwd=str(p.parent),limit=LIMIT+1)
    try:
        data,_=await asyncio.wait_for(child.communicate(),timeout)
        if child.returncode!=0:raise ValueError("actual X11 display chooser unavailable")
        return parse_owner_displays(data)
    except BaseException:
        if child.returncode is None:
            try:child.kill()
            except ProcessLookupError:pass
            await child.wait()
        raise
