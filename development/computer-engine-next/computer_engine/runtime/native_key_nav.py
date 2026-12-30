"""Selected C3 v2 UI navigation witness, separate from editable text proof."""
from dataclasses import dataclass

C3_KEY_NAV_CAPABILITY="kouwen.c3.keyboard-nav.v1"
C3_WINDOW_KEYBOARD_CAPABILITY="kouwen.c3.desktop-keyboard.v1"
C3_KEY_NAV_PROFILE="c3-goal-v2-nav"
KEY_NAV_KEYS=frozenset((("escape",),("tab",),("home",),("end",),("pageup",),("pagedown",),
    ("left",),("right",),("up",),("down",),("cmd",),("shift","tab"),("option","tab"),("control","l")))
NAV_PROMPT=("\nReviewed UI navigation keys, one exact canonical press line only: "
    "press escape, press tab, press shift+tab, press home, press end, press pageup, press pagedown, "
    "press left/right/up/down (choose ONE exact arrow name), press cmd (Super overview), "
    "press option+tab (Alt+Tab), press control+l. No other keys, chords, holds, clipboard or shell. "
    "Use these only when the current actual observation has native navigation focus. "
    "For opening another installed application use visible overview/launcher/icon; switching app/window "
    "changes the next observation. Click the actual editable field before any type/Return; "
    "navigation focus is NOT editable/submit permission. Do not scroll an unrelated page to find an app.")

@dataclass(frozen=True,slots=True,repr=False)
class NativeKeyNav:
    frame_seq:int
    capture_epoch:int
    layout_revision:int
    target_signature:str
    clock_ref:str
    observed_mono_ns:int
    token:str
    global_only:bool
    def wire(self):
        return dict(v=1,frame_seq=self.frame_seq,capture_epoch=self.capture_epoch,layout_revision=self.layout_revision,
            target_signature=self.target_signature,clock_ref=self.clock_ref,observed_mono_ns=self.observed_mono_ns,
            token=self.token,global_only=self.global_only)
    def same_focus(self,other):
        return (type(other) is NativeKeyNav and self.token==other.token and self.global_only==other.global_only
                and self.target_signature==other.target_signature and self.clock_ref==other.clock_ref
                and self.capture_epoch==other.capture_epoch and self.layout_revision==other.layout_revision)
    def permits(self,cmd,window_keyboard=False):
        if window_keyboard and window_keyboard_command(cmd):return not self.global_only
        return key_nav_command(cmd) and (not self.global_only or tuple(cmd.args["keys"])==("cmd",))

def _scope_press_keys(cmd):
    """Same complete source line and original parser semantic keys.
    Only spelling aliases of reviewed keys, never a new key/chord or extra
    trailing input. Native independently parses the same complete line.
    """
    from freefall.commands import Command
    from freefall.act.keys import normalize_key
    if (type(cmd) is not Command or cmd.verb!="press" or set(cmd.args)!={"keys"}
            or type(cmd.raw) is not str or cmd.as_written!=cmd.raw
            or cmd.raw.strip()!=cmd.raw or not cmd.raw.startswith("press ")):return None
    source=cmd.raw[len("press "):]
    chunks=source.split("+")
    if not 1<=len(chunks)<=2:return None
    keys=[]
    for part in chunks:
        word=part.strip(" ")
        if not word or any(c.isspace() or c=="," or ord(c)<32 for c in word):return None
        key=normalize_key(word)
        if key is None:return None
        keys.append(key)
    actual=cmd.args["keys"]
    if type(actual) not in (list,tuple) or list(actual)!=keys:return None
    return tuple(keys)

def key_nav_command(cmd,*,scope=False):
    if scope:return _scope_press_keys(cmd) in KEY_NAV_KEYS
    from freefall.commands import Command
    if type(cmd) is not Command or cmd.verb!="press" or set(cmd.args)!={"keys"}:return False
    keys=cmd.args["keys"]
    return (type(keys) in (list,tuple) and all(type(k) is str for k in keys)
            and tuple(keys) in KEY_NAV_KEYS and cmd.as_written==cmd.raw=="press "+"+".join(keys))

def scope_keyboard_command(cmd):
    return key_nav_command(cmd,scope=True) or window_keyboard_command(cmd,scope=True)

def scope_keyboard_prompt():
    return ("\nCurrent authorized selected desktop has checked native keyboard input. Use the actual current screen and user goal to choose one "
            "ordinary keyboard action: exact command type TEXT (short printable, at most 128 Unicode characters and 512 UTF-8 bytes), "
            "press return (Enter), or one listed reviewed navigation key/chord. The equivalent key spellings Super=cmd, Alt=option, "
            "Ctrl=control, Enter=return, Esc=escape and original listed arrow/page aliases are accepted; arbitrary keys or chords are not. "
            "Write only one complete command in the requested JSON action/proposal field, no trailing extra keys/actions or Markdown. "
            "Choose keyboard or mouse by actual need; neither comes first by default. When the visible intended input is already focused, "
            "type directly or use the appropriate listed shortcut. For navigation, a known applicable shortcut can be the first action (for example browser address bar press control+l, overview press cmd); "
            "these are examples, not a fixed task sequence. Do not click a random center, empty background, or arbitrary guessed control. "
            "Click only a specifically visible intended target when selecting or moving focus is actually necessary. "
            "Use exact command strings, e.g. type 示例文本, press return, press control+l. In first-decision JSON these are proposal values; in continuation JSON these are action values. "
            "The operating system delivers keys normally; there is no local focus/interface confirmation. "
            "Use the visual evidence to decide where input will go. Never enter secrets, credentials or shell commands, "
            "or send, purchase, submit sensitive information, or perform another external consequential action without explicit user intent.")

def window_keyboard_command(cmd,*,scope=False):
    from .chained_trial import c2_command_allowed
    if scope and _scope_press_keys(cmd)==("return",):return True
    return c2_command_allowed(cmd) and cmd.verb in ("type","press")

def window_keyboard_receipt_matches(cmd,reply):
    if not window_keyboard_command(cmd,scope=True) or type(reply) is not dict or reply.get("ok") is not True:return False
    try:
        if cmd.verb=="press":
            p=reply["observed"]["kouwen_c3_key_nav"]
            return (type(p) is dict and set(p)=={"v","keys","key_pairs","release_known"}
                    and type(p["v"]) is int and p["v"]==1 and p["keys"]==["return"]
                    and type(p["key_pairs"]) is int and p["key_pairs"]==1 and p["release_known"] is True)
        p=reply["observed"]["kouwen_c3_window_type"]
        return (type(p) is dict and set(p)=={"v","char_count","release_known"}
                and type(p["v"]) is int and p["v"]==1 and type(p["char_count"]) is int
                and p["char_count"]==len(cmd.args["text"]) and p["release_known"] is True)
    except (TypeError,KeyError):return False

def parse_key_nav(owner,d,g,signature,received_ns):
    from .native_frame_factory import exact,hex64,uint
    if "kouwen_key_nav" not in d:return None
    w=d["kouwen_key_nav"]
    fields=("v","frame_seq","capture_epoch","layout_revision","target_signature","clock_ref",
            "observed_mono_ns","token","global_only")
    if (C3_KEY_NAV_CAPABILITY not in owner.capabilities or set(owner.displays)!={owner.display}
            or not exact(w,fields) or type(w["v"]) is not int or w["v"]!=1
            or type(w["global_only"]) is not bool or not hex64(w["token"])
            or w["target_signature"]!=signature or not hex64(signature)
            or g["source_kind"]!="x11_sync" or g["scope_kind"]!="screen" or w["clock_ref"]!=g["clock_ref"]
            or not uint(w["frame_seq"],1) or w["frame_seq"]!=g["seq"]
            or not uint(w["capture_epoch"],1) or w["capture_epoch"]!=g["capture_epoch"]
            or not uint(w["layout_revision"],1) or w["layout_revision"]!=g["layout_revision"]
            or not uint(w["observed_mono_ns"],1)
            or not g["captured_mono_ns"]<=w["observed_mono_ns"]<=received_ns
            or w["observed_mono_ns"]-g["captured_mono_ns"]>350_000_000):
        raise ValueError("invalid actual C3 keyboard navigation focus receipt")
    return NativeKeyNav(w["frame_seq"],w["capture_epoch"],w["layout_revision"],signature,
        w["clock_ref"],w["observed_mono_ns"],w["token"],w["global_only"])

def key_nav_receipt_matches(cmd,reply,*,scope=False):
    if not key_nav_command(cmd,scope=scope) or type(reply) is not dict or reply.get("ok") is not True:return False
    try:
        p=reply["observed"]["kouwen_c3_key_nav"]
        return (type(p) is dict and set(p)=={"v","keys","key_pairs","release_known"}
                and type(p["v"]) is int and p["v"]==1 and p["release_known"] is True
                and type(p["key_pairs"]) is int and p["key_pairs"]==len(cmd.args["keys"])
                and type(p["keys"]) is list and p["keys"]==list(cmd.args["keys"]))
    except (TypeError,KeyError):return False

def focus_prompt(focus,window_keyboard=False):
    if type(focus) is not NativeKeyNav:
        return "\nNo positive native navigation focus in THIS observation; keyboard navigation unavailable now. Use actual visible pointer targets or observe."
    if focus.global_only:return "\nActual native root focus: only press cmd (Super overview) keyboard navigation is available on this observation."
    if window_keyboard:
        return (NAV_PROMPT.replace("Click the actual editable field before any type/Return; navigation focus is NOT editable/submit permission.",
            "Use the current screenshot to choose the visible ordinary input location; click or navigate to focus, then type a short printable string or plain press return as the next action. The actual OS window focus is verified, not a claim about a specific field. Never type credentials, secrets, shell commands or submit payments, messages or other external content without the user's explicit intent.")
            + "\nActual native focused window is available for ordinary model-selected keyboard input; no application interface or editable-field metadata is required.")
    return NAV_PROMPT
