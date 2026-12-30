"""Private bounded C2 trial: model-first, one independently verified action per turn."""
from .scroll_trial import is_scroll_trial,scroll_trial_source_allowed

C2_TRIAL="voice-keyboard-multiaction-c2"
C3_TRIAL="voice-keyboard-goal-c3"
C3_ACTION_BOUNDS=(4,1024)
C3_SECONDS_BOUNDS=(30,7200)
C2_MAX_ACTIONS=4
C2_TEXT_MAX_CHARS=128
C2_TEXT_MAX_UTF8=512
C2_FOCUS_CAPABILITY="kouwen.c2.focus.v1"

def is_c2_trial(trial):
    return type(trial) is str and trial==C2_TRIAL

def is_c3_trial(trial):
    return type(trial) is str and trial==C3_TRIAL

def is_chain_trial(trial):
    return is_c2_trial(trial) or is_c3_trial(trial)

def valid_c3_budget(actions,seconds):
    return (type(actions) is int and C3_ACTION_BOUNDS[0]<=actions<=C3_ACTION_BOUNDS[1]
            and type(seconds) is int and C3_SECONDS_BOUNDS[0]<=seconds<=C3_SECONDS_BOUNDS[1])

def is_direct_trial(trial):
    return is_scroll_trial(trial) or is_chain_trial(trial)

def direct_trial_source_allowed(trial,source):
    return scroll_trial_source_allowed(trial,source) or (is_chain_trial(trial) and type(source) is str and source in ("voice","text"))

def c2_command_allowed(cmd,*,first=False):
    from freefall.commands import Command
    if type(cmd) is not Command:return False
    a=cmd.args
    if cmd.verb=="click":
        return (set(a)=={"x","y","button","count"} and type(a["x"]) is int and type(a["y"]) is int
                and a["button"]=="left" and type(a["count"]) is int and a["count"]==1)
    if cmd.verb=="scroll":
        return (set(a)=={"x","y","dx","dy"} and all(type(v) is int for v in a.values())
                and a["dx"]==0 and a["dy"] in (-120,120))
    if first:return False
    if cmd.verb=="type":
        return (set(a)=={"text"} and type(a["text"]) is str and 0<len(a["text"])<=C2_TEXT_MAX_CHARS
                and a["text"].strip() and a["text"].isprintable()
                and len(a["text"].encode("utf-8"))<=C2_TEXT_MAX_UTF8)
    if cmd.verb=="press":
        return (set(a)=={"keys"} and list(a["keys"])==["return"] and cmd.as_written=="press return")
    return False

def c2_command_key(cmd):
    import json
    if not c2_command_allowed(cmd):return None
    return (cmd.verb,cmd.as_written,cmd.raw,json.dumps(cmd.args,sort_keys=True,ensure_ascii=False,allow_nan=False))

def parse_c2_line(raw,frame,space,*,first=False):
    from freefall.commands import LineParser,Command
    if type(raw) is not str or not 0<len(raw.encode("utf-8"))<=2048:return None
    line=raw[:-1] if raw.endswith("\n") else raw
    if not line or line.strip()!=line or any(ord(c)<32 or c in "\u2028\u2029" for c in line):return None
    if line.split(" ",1)[0] not in ("click","scroll","type","press"):return None
    p=LineParser(width=frame.width,height=frame.height,space=space,elements=None)
    parsed=p.feed(line+"\n")
    if (len(parsed)!=1 or type(parsed[0]) is not Command or parsed[0].as_written!=line
            or p.prose or p.buffer or not c2_command_allowed(parsed[0],first=first)):return None
    return parsed[0]

C2_CONTINUE_PROMPT=(
    "\nC2: exactly ONE complete action line, no prose or second line. Only a single left click, "
    "one vertical scroll notch (dx=0, dy=120 or -120), type one short printable string (at most 128 Unicode characters and 512 UTF-8 bytes) into an "
    "already positively attested editable focus, or press return when that same native navigation "
    "focus is attested. Do not use other keys, hotkeys, open, clipboard, element IDs, scripts, "
    "multi-action batches, or done. Use only current actual observation and original user goal; "
    "every native effect must be independently verified before the next action. Unknown focus means "
    "no keyboard action, not guessing or switching application."
)

# Distinct actual native C3 reviewed action profile. Never infer support from
# the parser, model, platform name, or the existence of C2 focus.
C3_POINTER_CAPABILITY="kouwen.c3.pointer.v1"
C3_WIRE_CAPABILITY="kouwen.c3.first-wire.v2"
C3_POINTER_PROFILE="c3-goal-v1"
C3_POINTER_VERBS=frozenset(("move","click","double","drag","scroll"))

def c3_first_verbs(capabilities):
    from .c3_display_mark import available_verbs
    from .native_key_nav import C3_KEY_NAV_CAPABILITY,C3_WINDOW_KEYBOARD_CAPABILITY
    return (C3_POINTER_VERBS|available_verbs(capabilities)
            |({"press"} if C3_KEY_NAV_CAPABILITY in capabilities else set())
            |({"type"} if {C3_KEY_NAV_CAPABILITY,C3_WINDOW_KEYBOARD_CAPABILITY}<=set(capabilities) else set()))

def c3_command_allowed(cmd,*,first=False,window_keyboard=False):
    from freefall.commands import Command
    if type(cmd) is not Command:return False
    a=cmd.args
    from .c3_display_mark import MARK_VERBS,mark_command
    if cmd.verb in MARK_VERBS:
        return mark_command(cmd)
    if cmd.verb in ("move","double"):
        return set(a)=={"x","y"} and all(type(v) is int for v in a.values())
    if cmd.verb=="click":
        return (set(a)=={"x","y","button","count"} and type(a["x"]) is int and type(a["y"]) is int
                and type(a["count"]) is int and a["button"] in ("left","right","middle")
                and (a["count"]==1 or a["count"]==2 and a["button"]=="left"))
    if cmd.verb=="drag":
        return (set(a)=={"x1","y1","x2","y2"} and all(type(v) is int for v in a.values())
                and (a["x1"],a["y1"])!=(a["x2"],a["y2"]))
    if cmd.verb=="scroll":
        return (set(a)=={"x","y","dx","dy"} and all(type(v) is int for v in a.values())
                and a["dx"]%120==0 and a["dy"]%120==0 and 120<=abs(a["dx"])+abs(a["dy"])<=480)
    from .native_key_nav import key_nav_command,scope_keyboard_command
    if window_keyboard:return scope_keyboard_command(cmd)
    return key_nav_command(cmd) or (not first and c2_command_allowed(cmd))

def c3_command_key(cmd):
    import json
    # Identity only; each actual admission checks its negotiated profile.
    if not c3_command_allowed(cmd,window_keyboard=True):return None
    return (cmd.verb,cmd.as_written,cmd.raw,json.dumps(cmd.args,sort_keys=True,ensure_ascii=False,allow_nan=False))

def parse_c3_line(raw,frame,space,*,first=False,window_keyboard=False):
    from freefall.commands import LineParser,Command
    if type(raw) is not str or not 0<len(raw.encode("utf-8"))<=2048:return None
    line=raw[:-1] if raw.endswith("\n") else raw
    if not line or line.strip()!=line or any(ord(c)<32 or c in "\u2028\u2029" for c in line):return None
    from .c3_display_mark import MARK_VERBS,mark_command
    if line.split(" ",1)[0] not in C3_POINTER_VERBS|{"type","press"}|MARK_VERBS:return None
    p=LineParser(width=frame.width,height=frame.height,space=space,elements=None)
    parsed=p.feed(line+"\n")
    if (len(parsed)!=1 or type(parsed[0]) is not Command or parsed[0].as_written!=line
            or p.prose or p.buffer or not c3_command_allowed(parsed[0],first=first,window_keyboard=window_keyboard)):return None
    if parsed[0].verb in MARK_VERBS:
        if not mark_command(parsed[0],frame):return None
    return parsed[0]

def c3_pointer_receipt_matches(cmd,reply):
    """Native actual checked pointer input, never proof of the user's effect."""
    if not c3_command_allowed(cmd) or cmd.verb not in C3_POINTER_VERBS:return False
    try:
        p=reply["observed"]["kouwen_c3_pointer"]
        if (type(p) is not dict or set(p)!={"v","kind","motion_count","button_pairs","wheel_pairs",
                   "pointer_reached","release_known"} or p["pointer_reached"] is not True
                or p["release_known"] is not True or type(p["v"]) is not int or p["v"]!=1
                or any(type(p[k]) is not int for k in ("motion_count","button_pairs","wheel_pairs"))):return False
        kind=cmd.verb;motion=2 if kind=="drag" else 1
        buttons=0;wheel=0
        if kind=="double":buttons=2
        elif kind=="click":
            buttons=cmd.args["count"]
            if buttons==2:kind="double"
        elif kind=="drag":buttons=1
        elif kind=="scroll":wheel=(abs(cmd.args["dx"])+abs(cmd.args["dy"]))//120
        return (p["kind"],p["motion_count"],p["button_pairs"],p["wheel_pairs"])==(kind,motion,buttons,wheel)
    except (TypeError,KeyError,ValueError):return False

# Legacy normalized mode remains explicit; selected C3 auto now uses the
# attached JPEG pixel coordinates directly, not monitor or padded pixels.
C3_COORDINATE_PROMPT=(
    "\nFor pointer coordinates use integer X,Y on the attached full screenshot's 0–1000 grid, "
    "not JPEG pixels, desktop pixels or a square padded image. X is the fraction across the actual image width; "
    "Y is independently the fraction down the actual image height. (500,500) is the image centre. "
    "Find the visible target bounding box, calculate its midpoint in the current image, then normalize each axis independently. For a circle, enclose the actual requested element, not a nearby duplicate or blank area. Never guess from an old image. "
    "For scroll only X,Y use this grid; DX,DY are scroll amounts, not positions."
)

C3_PIXEL_COORDINATE_PROMPT=(
    "\nAll action X,Y, endpoints, drawing dimensions and circle radius R use INTEGER PIXELS OF THE ATTACHED JPEG, "
    "not normalized 0–1000, not desktop or model-resized pixels. Locate the actual visible target midpoint in the "
    "current attached image, origin top-left, X right and Y down. For scroll only X,Y are image pixels; DX,DY "
    "remain scroll amounts. The receiver maps the attached-image pixels to the authorized desktop once."
)
def c3_coordinate_prompt(space):
    from freefall.commands import PIXELS,NORM1000
    if space==PIXELS:return C3_PIXEL_COORDINATE_PROMPT
    if space==NORM1000:return C3_COORDINATE_PROMPT
    return ""

def c3_frame_coordinate_prompt(width,height,space="norm1000"):
    if type(width) is not int or type(height) is not int or not 0<width<=65535 or not 0<height<=65535:return ""
    if space=="pixels":
        return (f"\nThe current full JPEG is exactly {width} pixels wide and {height} pixels high. "
                f"Write actual X in [0,{width-1}] and actual Y in [0,{height-1}]. "
                f"The image centre is approximately ({width//2},{height//2}). "
                "Write the visible target's actual image pixel midpoint directly, do NOT convert it to a normalized grid. "
                "All point, drag and annotation coordinates use this same image; R is radius in actual JPEG pixels. "
                "Do not use a previous image, desktop size, or padded/resized model-internal image.")
    if space!="norm1000":return ""
    return (f"\nThe current full JPEG is exactly {width} pixels wide and {height} pixels high. "
            f"Convert a visual target midpoint (px,py) to X=round(1000*px/{width}), Y=round(1000*py/{height}). "
            "Origin is top-left; X increases right, Y increases down. "
            "The receiver maps each grid integer to floor(value*dimension/1000), clamped to the last pixel. "
            "Independently normalize both drag endpoints; for radius R use the mean of image width and height. "
            "Never use the physical desktop size, a model-resized square, or an earlier image.")

C3_CONTINUE_COMMON=(
    "\nC3 exact reviewed native pointer profile: for the JSON action field exactly ONE complete action line, no prose or second line. "
    "move X Y, click X Y [left|right|middle] (single), double X Y or click X Y left x2, "
    "drag X1 Y1 X2 Y2 (different endpoints on selected screen; one bounded straight drag), "
    "scroll X Y DX DY (nonzero multiples of 120, combined magnitude at most 480). "
    "Pointer actions use current visible coordinates. No held input, arbitrary hotkeys, open, clipboard, element IDs, scripts, "
    "or batches. A short printable type line or plain press return may be available under the current reviewed native keyboard capability described below. "
    "Use the current visible ordinary input location and user goal; do not type secrets or shell commands. Every action requires actual "
    "native acknowledgement, settled input and a fresh actual observation before the next. "
    "Settlement is not semantic effect success. Only the independent whole-goal check establishes completion; "
    "a planning resource slice or one action never establishes it. If the observed mark misses its intended visible item, re-ground on the new image, correcting the mark using existing annotation operations instead of repeating its previous coordinates."
 )
C3_CONTINUE_PROMPT=C3_CONTINUE_COMMON+C3_COORDINATE_PROMPT
def c3_continue_prompt(space):
    return C3_CONTINUE_COMMON+c3_coordinate_prompt(space)
