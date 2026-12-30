"""Scoped C3 display-only marks; no OS pointer, key or application writes."""
from dataclasses import dataclass

C3_MARK_CAPABILITY="kouwen.c3.mark.v1"
C3_ANNOTATION_CAPABILITY="kouwen.c3.annotation.v1"
C3_TEXT_CAPABILITY="kouwen.c3.annotation-text.v1"
ANNOTATION_VERBS=frozenset(("line","arrow","stroke","highlight","erase","clear"))
MARK_VERBS=frozenset({"circle","text"})|ANNOTATION_VERBS
MAX_GOAL_MARKS=32
C3_MARK_TTL_MS=10000
C3_ANNOTATION_TTL_MS=60000
ANNOTATION_GRAMMAR={
    "line":"line X1 Y1 X2 Y2",
    "arrow":"arrow X1 Y1 X2 Y2",
    "stroke":"stroke X1 Y1 X2 Y2 ... (2-48 absolute points)",
    "highlight":"highlight X Y W H (transparent outline)",
    "erase":"erase X Y W H (remove intersecting annotations) or erase @last (undo last mark)",
    "clear":"clear (remove all our annotations)",
    "text":'text X Y "plain Unicode text or formula" (one line, 120 chars max)',
}
def available_verbs(capabilities):
    return (({"circle"} if C3_MARK_CAPABILITY in capabilities else set())
            | (ANNOTATION_VERBS if C3_ANNOTATION_CAPABILITY in capabilities else set())
            | ({"text"} if {C3_ANNOTATION_CAPABILITY,C3_TEXT_CAPABILITY}<=set(capabilities) else set()))

def mark_bounds(cmd,frame=None):
    """Exact reviewed args only, no element, label, implicit options or arbitrary command.
    Native recertifies final raster extent, mapping, privacy and input mask.
    """
    from freefall.commands import Command
    if type(cmd) is not Command or cmd.verb not in MARK_VERBS:return None
    v=cmd.verb;a=cmd.args
    def integers(keys):
        return set(a)==set(keys) and all(type(a[k]) is int for k in keys)
    if v=="circle":
        if not integers(("x","y","r")) or not 4<=a["r"]<=256:return None
        x,y,r=a["x"],a["y"],a["r"];b=(x-r,y-r,x+r,y+r)
    elif v in ("line","arrow"):
        if not integers(("x1","y1","x2","y2")):return None
        x,y,X,Y=a["x1"],a["y1"],a["x2"],a["y2"]
        if (x,y)==(X,Y):return None
        b=(min(x,X),min(y,Y),max(x,X),max(y,Y))
    elif v=="stroke":
        pts=a.get("pts")
        if (set(a)!={"pts"} or type(pts) is not list or not 2<=len(pts)<=48
                or any(type(p) is not list or len(p)!=2 or any(type(n) is not int for n in p) for p in pts)
                or all(p==pts[0] for p in pts)):return None
        xs,ys=zip(*pts);b=(min(xs),min(ys),max(xs),max(ys))
    elif v=="erase" and a=={"id":"last"}:
        b=(0,0,frame.width-1,frame.height-1) if frame is not None else (0,0,1,1)
    elif v in ("highlight","erase"):
        if not integers(("x","y","w","h")) or not 2<=a["w"] or not 2<=a["h"]:return None
        b=(a["x"],a["y"],a["x"]+a["w"]-1,a["y"]+a["h"]-1)
    elif v=="clear":
        if a:return None
        b=(0,0,frame.width-1,frame.height-1) if frame is not None else (0,0,1,1)
    else:
        from freefall.draw import asks_for_secret
        if (set(a)!={"x","y","text"} or type(a["x"]) is not int or type(a["y"]) is not int
                or type(a["text"]) is not str or not 0<len(a["text"])<=120
                or not a["text"].isprintable() or not a["text"].strip()
                or len(a["text"].encode("utf-8"))>480 or asks_for_secret(a["text"])):return None
        # Point anchor only; font-dependent extent must be checked by actual native renderer.
        x,y=a["x"],a["y"];b=(x,y,x,y)
    if min(b)<0:return None
    if frame is not None and not(0<=b[0]<=b[2]<frame.width and 0<=b[1]<=b[3]<frame.height):return None
    return b

def mark_command(cmd,frame=None):
    return mark_bounds(cmd,frame) is not None

@dataclass(frozen=True,slots=True,repr=False)
class NativeMappedMark:
    frame_seq:int
    ttl_ms:int
    kind:str="circle"
    v:int=1
    def wire(self):
        return dict(v=self.v,kind=self.kind,mapped=True,input_passthrough=True,
                    frame_seq=self.frame_seq,ttl_ms=self.ttl_ms)

def parse_mark_receipt(reply,frame_seq,kind="circle"):
    try:
        if kind not in MARK_VERBS or type(reply) is not dict or reply.get("ok") is not True:return None
        observed=reply["observed"]
        if type(observed) is not dict or {"kouwen_c3_pointer","kouwen_c3_pointer_failure"}&set(observed):return None
        r=observed["kouwen_c3_mark"]
        ttl=C3_MARK_TTL_MS if kind=="circle" else 0 if kind in ("erase","clear") else C3_ANNOTATION_TTL_MS
        v=1 if kind=="circle" else 2
        if (type(r) is not dict or set(r)!={"v","kind","mapped","input_passthrough","frame_seq","ttl_ms"}
                or type(r["v"]) is not int or r["v"]!=v or r["kind"]!=kind
                or r["mapped"] is not True or r["input_passthrough"] is not True
                or type(r["frame_seq"]) is not int or r["frame_seq"]!=frame_seq
                or type(r["ttl_ms"]) is not int or r["ttl_ms"]!=ttl):return None
        return NativeMappedMark(r["frame_seq"],r["ttl_ms"],kind,v)
    except (TypeError,KeyError,ValueError):return None
