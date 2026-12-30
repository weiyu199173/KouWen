"""Opt-in bounded geometry of acknowledged current-frame C3 actions only."""
from freefall.commands import Command,LineParser,PIXELS,NORM1000

GEOMETRY_KINDS=frozenset(("circle","move","click","double","drag","scroll"))
GEOMETRY_WINDOW=8
MAX_PX=65535
MAX_GLOBAL2=2**20

def _ints(v,n,lo,hi):
    return type(v) is list and len(v)==n and all(type(x) is int and lo<=x<=hi for x in v)

def checked_geometry_record(d):
    try:
        if (type(d) is not dict or set(d)!={"kind","frame","native_frame","source","region2","points","radius","mark_box"}
                or d["kind"] not in GEOMETRY_KINDS
                or not all(_ints(d[k],2,1,MAX_PX) for k in ("frame","native_frame","source"))
                or not _ints(d["region2"],4,-MAX_GLOBAL2,MAX_GLOBAL2)
                or min(d["region2"][2:])<=0):return False
        circle=d["kind"]=="circle"
        if circle:
            if not _ints(d["radius"],2,1,MAX_PX) or d["radius"][0]>1000 or not _ints(d["mark_box"],2,1,MAX_PX):return False
        elif d["radius"]!=[] or d["mark_box"]!=[]:return False
        points=d["points"]
        if type(points) is not list or len(points)!=(2 if d["kind"]=="drag" else 1):return False
        for row in points:
            if (type(row) is not list or len(row)!=10 or not _ints(row[:2],2,0,1000)
                    or not _ints(row[2:6],4,0,MAX_PX) or not _ints(row[6:],4,-MAX_GLOBAL2,MAX_GLOBAL2)
                    or any(p>=n for p,n in zip(row[2:4],d["frame"]))
                    or any(p>=n for p,n in zip(row[4:6],d["native_frame"]))):return False
        return True
    except (TypeError,ValueError,KeyError):return False

def grounding_geometry(cmd,identity,reply,*,space):
    """Do not infer success, authorization or physical truth from this row.
    Called only after existing authenticated exact native ACK checks."""
    try:
        if (space!=NORM1000 or type(cmd) is not Command or cmd.verb not in GEOMETRY_KINDS
                or reply.get("ok") is not True):return None
        raw=reply["observed"]["kouwen_c3_geometry"]
        if (type(raw) is not dict or set(raw)!={"v","frame_seq","frame","points","mark_box"}
                or type(raw["v"]) is not int or raw["v"]!=1 or type(raw["frame_seq"]) is not int
                or raw["frame_seq"]!=identity.frame_seq or not _ints(raw["frame"],2,1,MAX_PX)):return None
        parser=LineParser(width=1001,height=1001,space=PIXELS)
        parsed=parser.feed(cmd.as_written+"\n")
        if len(parsed)!=1 or type(parsed[0]) is not Command or parsed[0].verb!=cmd.verb or parser.prose:return None
        original=parsed[0]
        axes=(("x1","y1"),("x2","y2")) if cmd.verb=="drag" else (("x","y"),)
        if type(raw["points"]) is not list or len(raw["points"])!=len(axes):return None
        mapping=identity.mapping
        rows=[]
        for (kx,ky),p in zip(axes,raw["points"]):
            if (type(p) is not list or len(p)!=4 or not _ints(p[:2],2,0,MAX_PX)
                    or not _ints(p[2:],2,-MAX_GLOBAL2,MAX_GLOBAL2)):return None
            nx,ny=original.args[kx],original.args[ky]
            px,py=cmd.args[kx],cmd.args[ky]
            gx,gy=mapping.to_region(px,py)
            rows.append([nx,ny,px,py,*p[:2],round(2*gx),round(2*gy),*p[2:]])
        out={"kind":cmd.verb,"frame":[mapping.frame_width,mapping.frame_height],"native_frame":raw["frame"],
             "source":[mapping.source_width,mapping.source_height],"region2":[round(2*x) for x in mapping.region],
             "points":rows,"radius":[original.args["r"],cmd.args["r"]] if cmd.verb=="circle" else [],
             "mark_box":raw["mark_box"]}
        return out if checked_geometry_record(out) else None
    except (TypeError,ValueError,KeyError,AttributeError,OverflowError):return None
