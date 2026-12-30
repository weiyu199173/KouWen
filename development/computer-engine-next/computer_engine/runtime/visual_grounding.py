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
        if (type(d) is not dict or set(d)-{"space"}!={"kind","frame","native_frame","source","region2","points","radius","mark_box"}
                or d.get("space",NORM1000) not in (NORM1000,PIXELS)
                or d["kind"] not in GEOMETRY_KINDS
                or not all(_ints(d[k],2,1,MAX_PX) for k in ("frame","native_frame","source"))
                or not _ints(d["region2"],4,-MAX_GLOBAL2,MAX_GLOBAL2)
                or min(d["region2"][2:])<=0):return False
        circle=d["kind"]=="circle"
        if circle:
            if not _ints(d["radius"],2,1,MAX_PX) or d["radius"][0]>(1000 if d.get("space",NORM1000)==NORM1000 else MAX_PX) or not _ints(d["mark_box"],2,1,MAX_PX):return False
        elif d["radius"]!=[] or d["mark_box"]!=[]:return False
        points=d["points"]
        if type(points) is not list or len(points)!=(2 if d["kind"]=="drag" else 1):return False
        for row in points:
            if (type(row) is not list or len(row)!=10 or not _ints(row[:2],2,0,1000 if d.get("space",NORM1000)==NORM1000 else MAX_PX)
                    or d.get("space")==PIXELS and any(p>=n for p,n in zip(row[:2],d["frame"]))
                    or not _ints(row[2:6],4,0,MAX_PX) or not _ints(row[6:],4,-MAX_GLOBAL2,MAX_GLOBAL2)
                    or any(p>=n for p,n in zip(row[2:4],d["frame"]))
                    or any(p>=n for p,n in zip(row[4:6],d["native_frame"]))):return False
        return True
    except (TypeError,ValueError,KeyError):return False

def grounding_geometry(cmd,identity,reply,*,space):
    """Do not infer success, authorization or physical truth from this row.
    Called only after existing authenticated exact native ACK checks."""
    try:
        if (space not in (NORM1000,PIXELS) or type(cmd) is not Command or cmd.verb not in GEOMETRY_KINDS
                or reply.get("ok") is not True):return None
        raw=reply["observed"]["kouwen_c3_geometry"]
        if (type(raw) is not dict or set(raw)!={"v","frame_seq","frame","points","mark_box"}
                or type(raw["v"]) is not int or raw["v"]!=1 or type(raw["frame_seq"]) is not int
                or raw["frame_seq"]!=identity.frame_seq or not _ints(raw["frame"],2,1,MAX_PX)):return None
        parser=LineParser(width=1001 if space==NORM1000 else identity.mapping.frame_width,
                          height=1001 if space==NORM1000 else identity.mapping.frame_height,space=PIXELS)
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
        if space==PIXELS:out["space"]=PIXELS
        return out if checked_geometry_record(out) else None
    except (TypeError,ValueError,KeyError,AttributeError,OverflowError):return None


# These diagnostics are bounded, anonymous numbers/enums/booleans only.
# Image digests and native frame identity stay ephemeral in the timing object.
VISUAL_WINDOW=16
PROPOSAL_ROLES=frozenset(("first","continuation"))

def proposal_geometry(cmd,identity,*,space):
    try:
        if space not in (NORM1000,PIXELS) or type(cmd) is not Command or cmd.verb not in GEOMETRY_KINDS:return None
        parser=LineParser(width=1001 if space==NORM1000 else identity.mapping.frame_width,
                          height=1001 if space==NORM1000 else identity.mapping.frame_height,space=PIXELS)
        parsed=parser.feed(cmd.as_written+"\n")
        if len(parsed)!=1 or type(parsed[0]) is not Command or parsed[0].verb!=cmd.verb or parser.prose:return None
        mapping=identity.mapping
        axes=(("x1","y1"),("x2","y2")) if cmd.verb=="drag" else (("x","y"),)
        pts=[]
        for kx,ky in axes:
            nx,ny=parsed[0].args[kx],parsed[0].args[ky]
            px,py=cmd.args[kx],cmd.args[ky]
            mapping.to_region(px,py)
            pts.append([nx,ny,px,py])
        out={"kind":cmd.verb,"frame":[mapping.frame_width,mapping.frame_height],"points":pts}
        if space==PIXELS:out["space"]=PIXELS
        return out
    except (TypeError,ValueError,KeyError,AttributeError,OverflowError):return None

def checked_proposal_record(d):
    try:
        return (type(d) is dict and set(d)-{"space"}=={"kind","frame","points","role","frame_advanced","same_jpeg","age_ms"}
                and d.get("space",NORM1000) in (NORM1000,PIXELS)
                and d["kind"] in GEOMETRY_KINDS and d["role"] in PROPOSAL_ROLES and _ints(d["frame"],2,1,MAX_PX)
                and type(d["points"]) is list and len(d["points"])==(2 if d["kind"]=="drag" else 1)
                and all(type(p) is list and len(p)==4 and _ints(p[:2],2,0,1000 if d.get("space",NORM1000)==NORM1000 else MAX_PX)
                        and (d.get("space")!=PIXELS or all(x<n for x,n in zip(p[:2],d["frame"])))
                        and _ints(p[2:],2,0,MAX_PX) and all(x<n for x,n in zip(p[2:],d["frame"])) for p in d["points"])
                and all(d[k] is None or type(d[k]) is bool for k in ("frame_advanced","same_jpeg"))
                and (d["age_ms"] is None or type(d["age_ms"]) is int and 0<=d["age_ms"]<=180000))
    except (TypeError,ValueError,KeyError):return False

def image_post_metadata(images):
    # Original provider sends Frame.data_url(), an exact base64 encoding.
    # Read only JPEG header dimensions; never decode pixels or retain JPEG.
    try:
        from PIL import Image
        from io import BytesIO
        from hashlib import sha256
        if not 1<=len(images)<=2:return None
        sizes=[]
        for f in images:
            with Image.open(BytesIO(f.jpeg),formats=["JPEG"]) as im:
                sizes.append([f.width,f.height,im.width,im.height])
        return sizes,sha256(images[0].jpeg).digest()
    except Exception:return None

def checked_image_post_record(d):
    try:
        return (type(d) is dict and set(d)=={"role","sizes","same_jpeg"}
                and d["role"] in PROPOSAL_ROLES and type(d["sizes"]) is list
                and 1<=len(d["sizes"])<=2 and all(_ints(s,4,1,MAX_PX) for s in d["sizes"])
                and (d["same_jpeg"] is None or type(d["same_jpeg"]) is bool))
    except (TypeError,ValueError,KeyError):return False

def settled_pointer_context(seed,frame):
    """Only actual current same-goal settled input facts, never a retry rule."""
    try:
        a=seed._action;cmd=seed._c2_action_cmd or seed.command
        i=seed._identity(frame)
        if (a is None or cmd.as_written!=a.line or cmd.verb not in ("click","double","drag","scroll","move")
                or seed._ack.get("ok") is not True or seed._proof is None
                or seed._proof.command_id!=a.cmd_id or seed._proof.source_identity!=a.identity
                or i is None or not seed._checked_next(frame,i)):return ""
        rows=seed.action_ledger.actions
        if (not rows or rows[-1].cmd_id!=a.cmd_id or rows[-1].native_ok is not True
                or seed.action_ledger.settled_identity(rows[-1])!=seed._proof.identity):return ""
        p=proposal_geometry(cmd,a.identity,space=seed.space)
        if p is None:return ""
        from math import floor
        points=[p[:2] for p in p["points"]]
        physical=[[floor(x) for x in a.identity.mapping.to_region(*row[2:])] for row in p["points"]]
        same=i.content_sha256==a.identity.content_sha256
        label="JPEG pixel points" if seed.space==PIXELS else "normalized points"
        coordinate_note="actual pixels of the current attached JPEG" if seed.space==PIXELS else "normalized image grid"
        return (f"\nActual last settled {cmd.verb}: {label} {points}, mapped native desktop target pixels (mechanical reach checked) {physical}. "
                f"The current fresh screenshot is {'byte-identical to' if same else 'different from'} its pre-action JPEG. "
                "Mechanical input reached the specified point; this does not establish that the intended visual target was reached or the goal succeeded. "
                "Inspect the new observation. If the intended effect is absent, re-ground the visible target or choose a different next step instead of blindly repeating the same mistaken point. "
                "Repeat a point only when the current image and goal actually call for it (for example, deliberate repeated scroll). "
                f"Plan new coordinates in the {coordinate_note}, not desktop pixels.")
    except (TypeError,ValueError,KeyError,AttributeError,OverflowError):return ""

def key_proposal_hint(raw):
    """Diagnostic classification only, never a recovered or executable line."""
    try:
        import json
        if type(raw) is not str or len(raw)>4096:return False
        line=raw.strip()
        if line.startswith("{"):
            d=json.loads(line)
            if type(d) is not dict:return False
            line=d.get("action",d.get("proposal"))
        return type(line) is str and line.split(" ",1)[0] in ("type","press")
    except (TypeError,ValueError,AttributeError):return False
