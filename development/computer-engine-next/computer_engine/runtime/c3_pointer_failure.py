"""Authenticated C3 native checked gesture failure metadata.

Never represents successful input or semantic effect. Only the original
native exact partial counts plus known idle/release, same-clock ACK and
later actual screen may retire a failed input for further observation.
"""
from dataclasses import dataclass
from .chained_trial import c3_command_allowed,C3_POINTER_VERBS

C3_POINTER_FAILURE_CAPABILITY="kouwen.c3.pointer-failure.v1"
SETTLED_POINTER_FAILURE="c3_known_settled_pointer_failure"

@dataclass(frozen=True,slots=True,repr=False)
class NativeSettledPointerFailure:
    kind:str
    motion_count:int
    button_down_count:int
    button_pairs:int
    wheel_pairs:int
    rollback_released:bool

    def wire(self):
        return dict(v=1,kind=self.kind,motion_count=self.motion_count,button_down_count=self.button_down_count,
                    button_pairs=self.button_pairs,wheel_pairs=self.wheel_pairs,rollback_released=self.rollback_released,
                    release_known=True,settled=True)

    def matches(self,cmd):
        if not c3_command_allowed(cmd) or cmd.verb not in C3_POINTER_VERBS:return False
        a=cmd.args;kind=cmd.verb
        motion=2 if kind=="drag" else 1
        buttons=2 if kind=="double" else a["count"] if kind=="click" else 1 if kind=="drag" else 0
        wheels=(abs(a["dx"])+abs(a["dy"]))//120 if kind=="scroll" else 0
        if kind=="click" and buttons==2:kind="double"
        return (kind==self.kind and self.motion_count<=motion and self.button_down_count<=buttons
                and self.wheel_pairs<=wheels and (kind!="drag" or self.button_pairs==0 or self.motion_count==2)
                and (kind in ("click","double","drag") or not self.rollback_released))

def parse_failure(reply):
    """Bounded numeric/enum metadata only. Callers authenticate actual peer."""
    try:
        if type(reply) is not dict or reply.get("ok") is not False:return None
        observed=reply["observed"]
        if type(observed) is not dict or "kouwen_c3_pointer" in observed:return None
        p=observed["kouwen_c3_pointer_failure"]
        if (type(p) is not dict or set(p)!={"v","kind","motion_count","button_down_count","button_pairs",
                 "wheel_pairs","rollback_released","release_known","settled"}
                or type(p["v"]) is not int or p["v"]!=1
                or type(p["kind"]) is not str or p["kind"] not in ("move","click","double","drag","scroll")
                or p["release_known"] is not True or p["settled"] is not True
                or type(p["rollback_released"]) is not bool
                or any(type(p[k]) is not int or not 0<=p[k]<=limit for k,limit in
                      (("motion_count",2),("button_down_count",2),("button_pairs",2),("wheel_pairs",4)))
                or p["button_down_count"]-p["button_pairs"]!=int(p["rollback_released"])
                or p["motion_count"]==0 and (p["button_down_count"]!=0 or p["wheel_pairs"]!=0)
                or p["rollback_released"] and p["kind"] not in ("click","double","drag")):
            return None
        return NativeSettledPointerFailure(p["kind"],p["motion_count"],p["button_down_count"],
                                          p["button_pairs"],p["wheel_pairs"],p["rollback_released"])
    except (TypeError,KeyError,ValueError):return None
