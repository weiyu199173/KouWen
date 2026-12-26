"""One KouWen-owned model turn. Proposals are data, never execution authority.

The original Host captures/authorizes the input and any disclosed context,
selects the actual current local Delegation, and checks its CAS again on
publication/dispatch. No profile read, model call, storage, task mutation or
execution backend is performed here. The original model makes the semantic
decision instead of a hidden classifier or a fixed task grammar.
"""
from dataclasses import dataclass, field
import json
import hashlib
import re
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from .delegation import Delegation
from . import schedule_plan

# Defensive in-memory IPC envelope only, not a model token/turn/usage
# budget. The actual provider context and configured maxTokens govern.
ROOT_PAYLOAD_BYTES = 16 * 1024 * 1024
ROOT_FRAME_BYTES = 32 * 1024 * 1024
ROOT_HISTORY_BYTES = ROOT_PAYLOAD_BYTES - 128 * 1024

_INPUT_ID = re.compile(r"[0-9a-f]{24,64}")
_TASK_STATES = frozenset(("active", "completed", "paused", "not_admitted"))
_MESSAGES = frozenset(("reply", "clarify", "stop_candidate"))
_GOALS = frozenset(("delegate", "continue", "revise", "independent"))
_FIELDS = {
    **{k: {"kind", "message"} for k in _MESSAGES},
    **{k: {"kind", "goal"} for k in _GOALS},
    "web_lookup": {"kind", "query"},
    "visual": {"kind", "goal"},
    "remember": {"kind", "fact"},
    "recall": {"kind", "query"},
    "forget": {"kind", "query"},
    "correct_memory": {"kind", "query", "fact"},
    "schedule": {"kind", "title", "goal", "at"},
    "stop_schedule": {"kind", "title"},
    "stop_parallel": {"kind", "target"},
    "continue_parallel": {"kind", "target", "goal"},
    "revise_parallel": {"kind", "target", "goal"},
}

# Fixed, content-free categories from the original model envelope validator
# and the authoritative local proposal parser. They are not permission/IDs.
ROOT_PROPOSAL_FAILURES = frozenset((
    "proposal_json","proposal_duplicate_fields","proposal_shape","proposal_kind",
    "proposal_fields","proposal_value","proposal_task_context","proposal_target",
    "proposal_visual_unavailable","proposal_web_unavailable","proposal_web_query",
    "proposal_schedule_unavailable","proposal_schedule_value","proposal_memory_literal","proposal_repair_context_window",
))


class _DuplicateField(ValueError):
    pass


def _text(value, *, limit=8000):
    if type(value) is not str or not value.strip() or "\0" in value:
        return False
    try:
        return len(value.encode("utf-8")) <= limit
    except UnicodeError:
        return False


def _explicit_detailed_speech(text):
    """Conservative verbosity permission, not a semantic task router.

    Default speech never becomes long just from a model flag. The actual
    current utterance must itself contain a direct detail/explanation
    request. Ambiguous or unsupported wording keeps full written text.
    """
    import unicodedata
    if type(text) is not str:return False
    value=unicodedata.normalize("NFKC",text).strip()
    if not value or re.search(r'^(?:不要|别|不用|无需|不必|不需要|do not|don.t|never)',value,re.I):return False
    zh=re.match(r'^(?:你好[，, ]*叩问[，, ]*|叩问[，, ]*)?(?:请|麻烦|能不能|可以|可不可以|能否)?(?:你)?(?:用语音|口头)?(?:给我|跟我|为我)?(?:详细|完整|深入|逐步|一步一步)(?:地)?(?:给我|跟我|为我)?(?:讲解|讲讲|解释|说明|朗读|读出|说说|讲述)',value)
    if zh:return True
    return bool(re.match(r'^(?:please +)?(?:(?:could|can|would|will) you +(?:please +)?)?(?:explain|describe|tell me|read|walk me through)(?: .{0,160})?(?: in detail| fully| in full| step by step| aloud in full)(?:[ ,.?!]|$)',value,re.I))


def _schedule_instant(value):
    if type(value) is not str or re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z",value) is None:
        return None
    try:return datetime.fromisoformat(value.replace("Z","+00:00"))
    except ValueError:return None


def _schedule_clock_valid(clock):
    if type(clock) is not tuple or len(clock)!=2 or _schedule_instant(clock[0]) is None:
        return False
    zone=clock[1]
    if zone is None:return True
    if type(zone) is not str or not zone or len(zone)>128:return False
    try:ZoneInfo(zone);return True
    except (ValueError,ZoneInfoNotFoundError):return False


def _reject_constant(_value):
    raise ValueError('non-JSON constant')


def _pairs(pairs):
    exact = {}
    for key, value in pairs:
        if key in exact:
            raise _DuplicateField("duplicate field")
        exact[key] = value
    return exact


@dataclass(frozen=True, slots=True)
class RootIntent:
    """Private exact original input identity. The wire has no Delegation id."""
    request_id: str
    text: str = field(repr=False)
    history: tuple = field(default=(), repr=False)
    task: Delegation | None = field(default=None, repr=False)
    task_state: str | None = None
    share_task: bool = False
    public_web: bool = False
    visual: bool = False
    app_launch_available: bool = False
    observe_only_available: bool = False
    voice_reply: bool = False
    schedule_clock: tuple | None = None
    history_omitted: bool = False
    observed_unknown_goal: str | None = field(default=None,repr=False)
    separate_backend: bool = field(default=False,repr=False)  # trusted local parser candidate, never wire authority
    official_projection: bool = field(default=False,repr=False)  # actual official DSH Session readiness only
    visual_state: str | None = None  # historical result vs current physical release, not an input grant
    visual_control: tuple | None = field(default=None,repr=False)  # signed private carrier only; never model payload
    previous_visual: tuple | None = field(default=None,repr=False)  # historical goal/status only, no Task or effect grant
    previous_is_visual: bool = field(default=False,repr=False) # private original selected predecessor, never active DSH context


    parallel_tasks: tuple = field(default=(),repr=False) # exact selected local task objects, never wire IDs
    voice_partial: bool = field(default=False,repr=False)  # trusted original on_intent, never a model/renderer claim

    def __post_init__(self):
        if (type(self.request_id) is not str or not _INPUT_ID.fullmatch(self.request_id)
                or not _text(self.text) or type(self.history) is not tuple
                or type(self.voice_partial) is not bool or type(self.share_task) is not bool or type(self.public_web) is not bool or type(self.visual) is not bool or type(self.app_launch_available) is not bool or type(self.observe_only_available) is not bool or self.observe_only_available and not self.visual or type(self.voice_reply) is not bool or self.app_launch_available and not self.visual or type(self.history_omitted) is not bool or type(self.separate_backend) is not bool or type(self.official_projection) is not bool):
            raise ValueError("invalid root input")
        if (type(self.parallel_tasks) is not tuple or any(type(x) is not tuple or len(x)!=3 or
              type(x[0]) is not str or re.fullmatch(r"p[1-9][0-9]*",x[0]) is None or
              type(x[1]) is not Delegation or not x[1].backend_only or x[2] not in ("active","completed","unknown","stopped")
              for x in self.parallel_tasks) or len({x[0] for x in self.parallel_tasks})!=len(self.parallel_tasks)):
            raise ValueError("invalid selected parallel task context")
        if self.visual_state is not None and (
                type(self.visual_state) is not str or self.visual_state not in ("recoverable","recoverable_no_submit","blocked")
                or self.visual is not (self.visual_state in ("recoverable","recoverable_no_submit"))):
            raise ValueError("invalid historical physical capability state")
        if type(self.previous_is_visual) is not bool:
            raise ValueError("invalid historical visual selection")
        if self.previous_visual is not None:
            pv=self.previous_visual
            if (type(pv) is not tuple or len(pv)!=2 or not _text(pv[0]) or
                    pv[1] not in ("unknown","not_admitted","observed","needs_user_verification","withdrawn")):
                raise ValueError("invalid historical visual observation")
        if self.previous_is_visual and (self.previous_visual is None or self.visual_control is not None):
            raise ValueError("missing historical visual observation")
        if self.previous_is_visual and (
                self.task is not None and (not self.share_task or self.task_state not in ("completed","not_admitted") or self.task.goal!=self.previous_visual[0])
                or self.task is None and self.observed_unknown_goal!=self.previous_visual[0]):
            raise ValueError("historical visual predecessor changed")
        if self.visual_control is not None:
            c=self.visual_control
            if (type(c) is not tuple or len(c)!=5 or type(c[0]) is not str or not _INPUT_ID.fullmatch(c[0])
                    or c[0]==self.request_id or any(type(v) is not str or not re.fullmatch(r"[0-9a-f]{64}",v) for v in c[1:3])
                    or type(self.task) is not Delegation or not self.share_task or self.task_state!="active" or not self.visual
                    or self.task.backend_only or c[3]!=self.task.task_id or type(c[4]) is not int or c[4]!=self.task.revision
                    or c[2]!=hashlib.sha256(self.task.goal.encode()).hexdigest() and not (
                        getattr(self.task,"native_only",False) and c[1]==hashlib.sha256(self.task.goal.encode()).hexdigest())):
                raise ValueError("invalid private current visual control witness")
        if any(type(row) is not tuple or len(row) != 2
               or type(row[0]) is not str or row[0] not in ("user", "assistant") or not _text(row[1],limit=ROOT_PAYLOAD_BYTES)
               for row in self.history):
            raise ValueError("invalid explicitly selected dialogue context")
        if self.task is None:
            if self.task_state is not None or self.share_task:
                raise ValueError("missing selected local task")
        elif (type(self.task) is not Delegation or type(self.task_state) is not str or self.task_state not in _TASK_STATES
              or not _text(self.task.goal)):
            raise ValueError("invalid selected local task")
        if self.observed_unknown_goal is not None:
            if self.task is not None or self.share_task or self.task_state is not None or not _text(self.observed_unknown_goal):
                raise ValueError("only a non-executing original unknown observation may be shared")
        if self.schedule_clock is not None and not _schedule_clock_valid(self.schedule_clock):
            raise ValueError("invalid trusted schedule clock")
        # A local transport bound, not a provider output cap or hidden budget.
        if len(json.dumps(self.wire(), ensure_ascii=False,separators=(",",":")).encode("utf-8")) > ROOT_PAYLOAD_BYTES:
            raise ValueError("root input transport too large")

    def wire(self):
        # The Host supplies only explicitly authorized context. No default
        # read of notes, old conversations, private paths, IDs or credentials.
        task = (None if self.previous_is_visual else
                {"goal": self.task.goal, "state": self.task_state}
                if self.share_task and self.task is not None else
                {"goal":self.observed_unknown_goal,"state":"unknown"} if self.observed_unknown_goal is not None else None)
        return {
            "requestId": self.request_id,
            "payload": {"text": self.text,
                        "history": [{"role": role, "text": body} for role, body in self.history],
                        **({"historyOmitted":True} if self.history_omitted else {}),
                        "task": task,
                        **({"activeVisual":True} if self.visual_control is not None else {}),
                        **({"previousVisual":{"goal":self.previous_visual[0],"state":self.previous_visual[1]}} if self.previous_visual is not None else {}),
                        **({"parallelTasks":[{"target":name,"goal":t.goal,"state":status} for name,t,status in self.parallel_tasks]} if self.parallel_tasks else {}),
                        **({"capabilities":{"publicWeb":self.public_web,"visual":self.visual}} if self.public_web or self.visual or self.visual_state is not None else {}),
                        **({"appLaunch":True} if self.app_launch_available else {}),
                        **({"observeOnlyAvailable":True} if self.observe_only_available else {}),
                        **({"voiceReply":True} if self.voice_reply else {}),
                        **({"detailedSpeech":True} if self.voice_reply and _explicit_detailed_speech(self.text) else {}),
                        **({"visualState":self.visual_state} if self.visual_state is not None else {}),
                        **({"schedule":{"nowUtc":self.schedule_clock[0],"timeZone":self.schedule_clock[1]}} if self.schedule_clock is not None else {})},
        }

    def parse(self, answer):
        """Decode the single original model's response, without acting on it."""
        return self.parse_diagnosed(answer)[0]

    def parse_diagnosed(self, answer):
        """Return candidate and a fixed failure category, with no raw content."""
        if not _text(answer, limit=ROOT_PAYLOAD_BYTES):
            return None,"proposal_value"
        try:
            data = json.loads(answer, object_pairs_hook=_pairs,
                              parse_constant=_reject_constant)
        except _DuplicateField:
            return None,"proposal_duplicate_fields"
        except (ValueError, TypeError, RecursionError):
            return None,"proposal_json"
        if type(data) is not dict or type(data.get("kind")) is not str:
            return None,"proposal_shape"
        kind = data["kind"]
        structured_schedule=kind=="schedule" and set(data)=={"kind","title","goal","timing","target"}
        if kind not in _FIELDS:
            return None,"proposal_kind"
        app_launch=kind=="visual" and set(data)=={"kind","goal","appLaunch"}
        observe_only=kind=="visual" and set(data)=={"kind","goal","observeOnly"}
        spoken_shape=kind in ("reply","clarify") and set(data)=={"kind","message","spoken"}
        spoken_detailed=kind=="reply" and set(data)=={"kind","message","spoken","spokenDetailed"}
        if (spoken_shape or spoken_detailed) and (not self.voice_reply or spoken_detailed and data["spokenDetailed"] is not True):
            return None,"proposal_fields"

        if app_launch and (data["appLaunch"] is not True or not self.app_launch_available):
            return None,"proposal_visual_unavailable"
        if observe_only and (data["observeOnly"] is not True or not self.observe_only_available):
            return None,"proposal_visual_unavailable"
        if set(data) != _FIELDS[kind] and not structured_schedule and not app_launch and not observe_only and not spoken_shape and not spoken_detailed:
            return None,"proposal_fields"
        if any(not _text(v, limit=ROOT_PAYLOAD_BYTES if k in ("message","spoken") else 8000)
               for k, v in data.items() if k != "kind" and not (app_launch and k=="appLaunch") and not (observe_only and k=="observeOnly") and not (spoken_detailed and k=="spokenDetailed") and not (structured_schedule and k in ("timing","target"))):
            return None,"proposal_value"
        target=data.get("target")
        if kind in ("stop_parallel","continue_parallel","revise_parallel"):
            selected=next((x for x in self.parallel_tasks if x[0]==target),None)
            if selected is None or selected[2] not in (("active",) if kind in ("stop_parallel","revise_parallel") else ("active","completed")):return None,"proposal_target"
        if kind in ("continue", "revise", "independent") and not self.share_task:
            # An unknown visual context never supplies old task authority.
            # Only a separate proposed independent objective may proceed to
            # Host authorization and the exact private backend fence check.
            if not (kind=="independent" and (self.official_projection or self.parallel_tasks or self.separate_backend and self.observed_unknown_goal is not None)):return None,"proposal_task_context"
        if kind in ("continue","revise") and self.previous_is_visual:
            # An old native visual result is never a selected DSH continuation.
            # A new visual is independently scoped by the actual Host.
            return None,"proposal_task_context"
        if kind in ("continue", "revise") and self.task_state in ("paused","not_admitted"):
            # Original task stop/recovery owner must explicitly resolve this
            # before another proposal can continue its previous authority.
            return None,"proposal_task_context"
        if kind=="web_lookup":
            if not self.public_web:return None,"proposal_web_unavailable"
            if data["query"]!=data["query"].strip() or any(ord(c)<32 for c in data["query"]):return None,"proposal_web_query"
        if kind=="visual" and not self.visual:return None,"proposal_visual_unavailable"
        schedule_timing=schedule_target=None
        if kind == "schedule":
            if self.schedule_clock is None:return None,"proposal_schedule_unavailable"
            if len(data["title"])>120 or data["title"]!=data["title"].strip():
                return None,"proposal_schedule_value"
            if structured_schedule:
                try:
                    timing=schedule_plan.parse_timing(data["timing"],schedule_plan.utc_ms(self.schedule_clock[0]))
                    target=schedule_plan.target_choice(data["target"])
                    if target["kind"]=="session" and target["title"] not in self.text:return None,"proposal_schedule_value"
                    schedule_timing=json.dumps(timing,ensure_ascii=False,separators=(",",":"))
                    schedule_target=json.dumps(target,ensure_ascii=False,separators=(",",":"))
                except (ValueError,TypeError,KeyError,UnicodeError,OverflowError):return None,"proposal_schedule_value"
            else:
                when=_schedule_instant(data["at"])
                if when is None or when<=_schedule_instant(self.schedule_clock[0]):return None,"proposal_schedule_value"
        if kind == "stop_schedule":
            if self.schedule_clock is None:return None,"proposal_schedule_unavailable"
            if data["title"] not in self.text or len(data["title"])>120:return None,"proposal_schedule_value"
        # Memory values are literal parts of this actual input, never model
        # hallucinated facts or retrieved old/private text. Host still checks
        # explicit memory intent and original CAS/one-match authority before
        # any local read/write/delete, using the existing memory implementation.
        if kind!="web_lookup" and any(data[k] not in self.text for k in ("query", "fact") if k in data):
            return None,"proposal_memory_literal"
        return RootProposal(
            origin=self, kind=kind, message=data.get("message"),
            goal=data.get("goal"), query=data.get("query"), fact=data.get("fact"), title=data.get("title"), at=data.get("at"),schedule_timing=schedule_timing,schedule_target=schedule_target,target=target if kind in ("stop_parallel","continue_parallel","revise_parallel") else None,app_launch=app_launch,observe_only=observe_only,spoken=data.get("spoken"),spoken_detailed=spoken_detailed and self.voice_reply and _explicit_detailed_speech(self.text),
        ),None


@dataclass(frozen=True, slots=True)
class RootProposal:
    """Exact original local candidate. Never serialize this as a capability."""
    origin: RootIntent = field(repr=False)
    kind: str
    message: str | None = field(default=None, repr=False)
    goal: str | None = field(default=None, repr=False)
    query: str | None = field(default=None, repr=False)
    fact: str | None = field(default=None, repr=False)
    title: str | None = field(default=None, repr=False)
    at: str | None = None
    schedule_timing: str | None = field(default=None,repr=False)
    schedule_target: str | None = field(default=None,repr=False)
    target: str | None = field(default=None,repr=False)
    app_launch: bool = False
    observe_only: bool = False
    existing_focus_only: bool = False  # private trusted contraction; never a model-provided field
    spoken: str | None = field(default=None,repr=False)
    spoken_detailed: bool = False
    original_direct: tuple | None = field(default=None,repr=False)  # private native literal original instant, never a model field
