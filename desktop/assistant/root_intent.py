"""One KouWen-owned model turn. Proposals are data, never execution authority.

The original Host captures/authorizes the input and any disclosed context,
selects the actual current local Delegation, and checks its CAS again on
publication/dispatch. No profile read, model call, storage, task mutation or
execution backend is performed here. The original model makes the semantic
decision instead of a hidden classifier or a fixed task grammar.
"""
from dataclasses import dataclass, field
import json
import re
from .delegation import Delegation

_INPUT_ID = re.compile(r"[0-9a-f]{24,64}")
_TASK_STATES = frozenset(("active", "completed", "paused"))
_MESSAGES = frozenset(("reply", "clarify", "stop_candidate"))
_GOALS = frozenset(("delegate", "continue", "revise", "independent"))
_FIELDS = {
    **{k: {"kind", "message"} for k in _MESSAGES},
    **{k: {"kind", "goal"} for k in _GOALS},
    "remember": {"kind", "fact"},
    "recall": {"kind", "query"},
    "forget": {"kind", "query"},
    "correct_memory": {"kind", "query", "fact"},
}


def _text(value, *, limit=8000):
    if type(value) is not str or not value.strip() or "\0" in value:
        return False
    try:
        return len(value.encode("utf-8")) <= limit
    except UnicodeError:
        return False


def _reject_constant(_value):
    raise ValueError('non-JSON constant')


def _pairs(pairs):
    exact = {}
    for key, value in pairs:
        if key in exact:
            raise ValueError("duplicate field")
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

    def __post_init__(self):
        if (type(self.request_id) is not str or not _INPUT_ID.fullmatch(self.request_id)
                or not _text(self.text) or type(self.history) is not tuple
                or type(self.share_task) is not bool):
            raise ValueError("invalid root input")
        if any(type(row) is not tuple or len(row) != 2
               or type(row[0]) is not str or row[0] not in ("user", "assistant") or not _text(row[1])
               for row in self.history):
            raise ValueError("invalid explicitly selected dialogue context")
        if self.task is None:
            if self.task_state is not None or self.share_task:
                raise ValueError("missing selected local task")
        elif (type(self.task) is not Delegation or type(self.task_state) is not str or self.task_state not in _TASK_STATES
              or not _text(self.task.goal)):
            raise ValueError("invalid selected local task")
        # A local transport bound, not a provider output cap or hidden budget.
        if len(json.dumps(self.wire(), ensure_ascii=False).encode("utf-8")) > 262144:
            raise ValueError("root input transport too large")

    def wire(self):
        # The Host supplies only explicitly authorized context. No default
        # read of notes, old conversations, private paths, IDs or credentials.
        task = ({"goal": self.task.goal, "state": self.task_state}
                if self.share_task and self.task is not None else None)
        return {
            "requestId": self.request_id,
            "payload": {"text": self.text,
                        "history": [{"role": role, "text": body} for role, body in self.history],
                        "task": task},
        }

    def parse(self, answer):
        """Decode the single original model's response, without acting on it."""
        if not _text(answer, limit=262144):
            return None
        try:
            data = json.loads(answer, object_pairs_hook=_pairs,
                              parse_constant=_reject_constant)
        except (ValueError, TypeError, RecursionError):
            return None
        if type(data) is not dict or type(data.get("kind")) is not str:
            return None
        kind = data["kind"]
        if kind not in _FIELDS or set(data) != _FIELDS[kind]:
            return None
        if any(not _text(v, limit=262144 if k == "message" else 8000)
               for k, v in data.items() if k != "kind"):
            return None
        if kind in ("continue", "revise", "independent") and not self.share_task:
            # The model cannot bind a task it was not authorized to see.
            return None
        if kind in ("continue", "revise") and self.task_state == "paused":
            # Original task stop/recovery owner must explicitly resolve this
            # before another proposal can continue its previous authority.
            return None
        # Memory values are literal parts of this actual input, never model
        # hallucinated facts or retrieved old/private text. Host still checks
        # explicit memory intent and original CAS/one-match authority before
        # any local read/write/delete, using the existing memory implementation.
        if any(data[k] not in self.text for k in ("query", "fact") if k in data):
            return None
        return RootProposal(
            origin=self, kind=kind, message=data.get("message"),
            goal=data.get("goal"), query=data.get("query"), fact=data.get("fact"),
        )


@dataclass(frozen=True, slots=True)
class RootProposal:
    """Exact original local candidate. Never serialize this as a capability."""
    origin: RootIntent = field(repr=False)
    kind: str
    message: str | None = field(default=None, repr=False)
    goal: str | None = field(default=None, repr=False)
    query: str | None = field(default=None, repr=False)
    fact: str | None = field(default=None, repr=False)
