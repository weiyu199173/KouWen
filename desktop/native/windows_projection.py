"""Pure state/projection rules for the Windows shell, kept separate for QA."""
from __future__ import annotations

import ctypes as C
import math
import re
import sys
import xml.etree.ElementTree as ET

PHASES = {
    "idle": "虚空叩问", "listening": "在听", "thinking": "思考中",
    "awaiting_approval": "等你授权", "acting": "执行中",
    "stopping": "正在叫停", "paused": "已停", "done": "已完成", "error": "未完成",
}
STOPPABLE = {"awaiting_approval", "acting", "stopping", "thinking", "listening"}
ORIGIN = re.compile(r"http://127\.0\.0\.1:([1-9][0-9]{0,4})\Z")
TOKEN = re.compile(r"[a-zA-Z0-9_-]{43}\Z")
PM_V2 = -4

def exact_origin(origin, token):
    m = ORIGIN.fullmatch(origin) if isinstance(origin, str) else None
    if not m or int(m[1]) > 65535 or not isinstance(token, str) or not TOKEN.fullmatch(token):
        raise RuntimeError("拒绝非预期的本机界面地址或凭证。")
    return int(m[1])

def _is_pmv2(user32):
    get = user32.GetThreadDpiAwarenessContext
    get.argtypes = []
    get.restype = C.c_void_p
    eq = user32.AreDpiAwarenessContextsEqual
    eq.argtypes = [C.c_void_p, C.c_void_p]
    eq.restype = C.c_int
    return bool(eq(get(), C.c_void_p(PM_V2)))

def prepare_dpi():
    """Set before QApplication; a preconfigured host is supported only if PMv2."""
    if sys.platform != "win32": return False
    try:
        user = C.WinDLL("user32", use_last_error=True)
        set_context = user.SetProcessDpiAwarenessContext
        set_context.argtypes = [C.c_void_p]
        set_context.restype = C.c_int
        if not _is_pmv2(user): set_context(C.c_void_p(PM_V2))
        return _is_pmv2(user)
    except (AttributeError, OSError): return False

def windows_point_space():
    """Call from the UI Automation worker thread at rectangle read time."""
    if sys.platform == "win32":
        try:
            if _is_pmv2(C.WinDLL("user32", use_last_error=True)):
                return "windows-uia-physical"
        except (AttributeError, OSError): pass
    return "windows-uia-screen"

def exact_target(state, p):
    if not isinstance(state, dict) or state.get("phase")!="acting" or not isinstance(p, dict):
        return None
    tid = state.get("taskId")
    if not isinstance(tid, str) or not tid or p.get("taskId") != tid:
        return None
    if p.get("space") != "windows-uia-physical" or p.get("stage") not in ("target", "invoked"):
        return None
    x,y = p.get("screen_x"),p.get("screen_y")
    if any(type(n) not in (int,float) or not -2**21 < n < 2**21 or not math.isfinite(n) for n in (x,y)):
        return None
    seq=p.get("seq")
    if type(seq) is not int or seq < 0: return None
    return (tid,seq,round(x),round(y),p["stage"])

class PointerLease:
    """Aged-out, replaced, stopped, or disconnected routines never get a cursor."""
    def __init__(self):
        self.current = None
        self.until = 0.0
    def get(self, state, p, now):
        v = exact_target(state,p)
        if v is None: return None
        if self.current is not None and self.current[0] == v[0]:
            if v[1] < self.current[1]: return None
            if v[1] == self.current[1]: return self.current if v==self.current and now < self.until else None
        self.current = v
        self.until = now + (.40 if v[4]=="invoked" else 1.70)
        return v

def _svg(raw):
    if "<!" in raw or "<?" in raw: raise ValueError("SVG must be bundled self-contained markup")
    return ET.fromstring(raw)

def shared_art(page_text):
    """Read and only use the two vector variants already shipped to the web view."""
    def cut(start,end):
        return page_text.split(start,1)[1].split(end,1)[0]
    definitions=_svg("<defs>"+cut("<defs>","</defs>")+"</defs>")
    pointer=_svg("<svg"+cut('id="agent-pointer" hidden aria-hidden="true"><svg',"</svg>")+"</svg>")
    return definitions,pointer

def sprite(definitions,pointer,phase,blink=False,use_pointer=False):
    def copy(el): return _svg(ET.tostring(el,encoding="unicode"))
    df=copy(definitions)
    obj=df.find(".//*[@id='blackhole']")
    if obj is None: raise ValueError("bundled black hole SVG missing")
    for element in obj.iter():
        cls=element.get("class")
        if cls=="listen-waves": element.set("opacity",".85" if phase=="listening" else "0")
        if cls=="sad": element.set("opacity","1" if phase=="error" else "0")
        if cls=="mouth" and phase=="error": element.set("opacity","0")
        if cls=="brow": element.set("opacity",".85" if phase in {"acting","awaiting_approval","error"} else "0")
        if cls=="orbit" and phase in {"paused","error"}: element.set("opacity",".65")
        if cls=="face" and phase=="listening": element.set("transform","translate(-1 -2)")
        if cls=="face" and phase=="thinking": element.set("transform","translate(2 -1) rotate(-5 64 52)")
        if cls=="face" and phase=="done": element.set("transform","translate(0 -1)")
        if cls=="eyes" and blink: element.set("transform","translate(0 43.77) scale(1 .15)")
    df.remove(obj)
    obj.attrib.pop("id",None)
    root=copy(pointer) if use_pointer else ET.Element("svg",viewBox="0 0 128 112")
    if use_pointer:
        holder=root.find("g")
        if holder is None or holder.find("use") is None: raise ValueError("bundled pointer SVG missing")
        holder.remove(holder.find("use"))
    else: holder=root
    root.set("xmlns","http://www.w3.org/2000/svg")
    root.insert(0,df)
    holder.append(obj)
    return ET.tostring(root,encoding="utf8")

