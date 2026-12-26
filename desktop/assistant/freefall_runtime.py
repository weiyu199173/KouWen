"""Explicit original a85 source/dependency installation, never download/install.

The existing built-in root launcher may import the original Freefall package
only from an explicitly prepared, hash-locked Linux runtime. The official
full package is preserved; the first ordinary profile retains official pins
and does not assume unavailable optional native/audio devices.
"""
from dataclasses import dataclass
from pathlib import Path
import base64,hashlib,importlib.metadata,json,os,re,stat,sys
from desktop.qa.prepare_freefall_runtime_lock import verify,ordinary_linux

_CRITICAL=("freefall","PIL","httpx","httpcore","websockets","anyio","h11","mcp","pydantic","uvicorn","starlette","cryptography")
def _name(x):return re.sub(r"[-_.]+","-",x).lower()
def _versions(raw):
    return {_name(n):v for n,v in re.findall(r"^([A-Za-z0-9_.-]+)==([^\s]+)",raw.decode("utf-8"),re.M)}

def _directory(path):
    p=Path(path).resolve(strict=True);s=p.stat()
    if not stat.S_ISDIR(s.st_mode) or s.st_uid!=os.getuid() or s.st_mode&0o022:raise ValueError("private original Freefall runtime directory required")
    return p

@dataclass(frozen=True,slots=True)
class OriginalFreefallRuntime:
    source:Path
    deps:Path

def inspect_original_freefall_runtime(source,deps):
    source,deps=_directory(source),_directory(deps)
    lpath=Path(__file__).resolve().parents[1]/"qa"/"freefall_original_source_lock.json"
    lock=json.loads(lpath.read_text());verify(source,lock)
    ordinary=ordinary_linux(source)
    if hashlib.sha256(ordinary).hexdigest()!=lock["ordinary_linux_lock_sha256"]:raise ValueError("original runtime dependency lock mismatch")
    required=_versions(ordinary);allowed=_versions((source/"scripts/brain-lock.txt").read_bytes())
    installed={}
    for dist in importlib.metadata.distributions(path=[str(deps)]):
        name=_name(dist.metadata["Name"]);version=dist.version
        if name in installed or allowed.get(name)!=version:raise ValueError("unexpected original Freefall runtime dependency")
        installed[name]=version
        for record in dist.files or ():
            h=record.hash
            if h is None:continue # wheel-generated RECORD/non-code metadata itself
            item=Path(dist.locate_file(record)).resolve(strict=True)
            if not item.is_relative_to(deps) or not item.is_file() or h.mode!="sha256":raise ValueError("original runtime file identity changed")
            digest=base64.urlsafe_b64encode(hashlib.sha256(item.read_bytes()).digest()).decode("ascii").rstrip("=")
            if digest!=h.value:raise ValueError("original runtime installed wheel file mismatch")
    if any(installed.get(n)!=v for n,v in required.items()):raise ValueError("original ordinary Linux dependencies missing")
    # New optional official packages are not forbidden: use the original
    # full hash lock for the selected feature/platform. Never silently use
    # unrelated preinstalled provider/runtime modules.
    return OriginalFreefallRuntime(source,deps)

def enable_original_freefall_runtime(runtime):
    if type(runtime) is not OriginalFreefallRuntime:raise ValueError("verified original runtime required")
    for name in _CRITICAL:
        m=sys.modules.get(name)
        if m is not None:
            f=getattr(m,"__file__",None)
            if not f:raise ValueError("unverified original runtime import already loaded")
            p=Path(f).resolve()
            if not p.is_relative_to(runtime.source/"src") and not p.is_relative_to(runtime.deps):
                raise ValueError("restart with the exact original runtime before importing "+name)
    # No site.addsitedir/.pth execution, no inherited alternate Source.
    for p in (runtime.deps,runtime.source/"src"):
        text=str(p)
        if text in sys.path:sys.path.remove(text)
        sys.path.insert(0,text)
    sys.dont_write_bytecode=True
    return True
