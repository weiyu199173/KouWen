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
