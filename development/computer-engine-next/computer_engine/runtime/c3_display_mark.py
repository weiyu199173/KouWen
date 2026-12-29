"""Selected C3 bounded display-only native circle. Not a pointer action."""
from dataclasses import dataclass

C3_MARK_CAPABILITY="kouwen.c3.mark.v1"
MAX_GOAL_MARKS=32
C3_MARK_TTL_MS=10000

def mark_command(cmd,frame=None):
    from freefall.commands import Command
    if type(cmd) is not Command or cmd.verb!="circle":return False
    a=cmd.args
    if (set(a)!={"x","y","r"} or any(type(v) is not int for v in a.values())
            or not 4<=a["r"]<=256):return False
    if frame is None:return True
    x,y,r=a["x"],a["y"],a["r"]
    return 0<=x-r<=x+r<frame.width and 0<=y-r<=y+r<frame.height

@dataclass(frozen=True,slots=True,repr=False)
class NativeMappedMark:
    frame_seq:int
    ttl_ms:int
    def wire(self):
        return dict(v=1,kind="circle",mapped=True,input_passthrough=True,
                    frame_seq=self.frame_seq,ttl_ms=self.ttl_ms)

def parse_mark_receipt(reply,frame_seq):
    try:
        if type(reply) is not dict or reply.get("ok") is not True:return None
        observed=reply["observed"]
        if type(observed) is not dict or {"kouwen_c3_pointer","kouwen_c3_pointer_failure"}&set(observed):return None
        r=observed["kouwen_c3_mark"]
        if (type(r) is not dict or set(r)!={"v","kind","mapped","input_passthrough","frame_seq","ttl_ms"}
                or type(r["v"]) is not int or r["v"]!=1 or r["kind"]!="circle"
                or r["mapped"] is not True or r["input_passthrough"] is not True
                or type(r["frame_seq"]) is not int or r["frame_seq"]!=frame_seq
                or type(r["ttl_ms"]) is not int or r["ttl_ms"]!=C3_MARK_TTL_MS):return None
        return NativeMappedMark(r["frame_seq"],r["ttl_ms"])
    except (TypeError,KeyError,ValueError):return None
