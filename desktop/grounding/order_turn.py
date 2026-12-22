"""Read-only utterance reconciliation for the fictional order demo.

Callers supply trusted context/turn boundaries and sentence-aligned candidate
evidence (not the cursor at decode return). No text is retained or emitted.
The voice controller shares only the final cue classifier; the full reducer is for replay.
"""

from dataclasses import dataclass, field
import re
import unicodedata


_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,47}")
_ORDER = r"(?:这(?:一)?条|那(?:一)?条|这个|那个|这笔|那笔|这项|那项)"
_SELECT = re.compile(
    r"(?:请(?:帮我)?|帮我|麻烦(?:帮我)?)?\s*(?:选(?:中|一下)?|看看|看一下|指一下|圈一下)?\s*" + _ORDER
)
# Recognize only an explicit pair of alternatives, not any question.
_CLARIFY = re.compile(r"(?:这个还是那个|那个还是这个)[？?]?")
_REJECT = re.compile(r"(?:不是|不要选)" + _ORDER + "|" + _ORDER + r"(?:不对|不是)")
_CANCEL = frozenset(("算了", "不用了", "取消", "先取消", "请先取消", "当我没说", "收回", "别管了", "先不选了", "不用选了"))
_CLAUSE = re.compile(r"[，,、。；;！!]+")
_TRAILING = "，,、。；;！! "
_MAX_NUMBER = 2**53 - 1  # Lossless crossing a JS/Python boundary, if later integrated.


def _positive(n):
    return type(n) is int and 0 < n <= _MAX_NUMBER


def _id(value):
    return type(value) is str and _ID.fullmatch(value) is not None


@dataclass(frozen=True, slots=True)
class Evidence:
    session: str
    epoch: int
    utterance: int
    revision: int
    point_seq: int
    ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Speech:
    session: str
    epoch: int
    utterance: int
    revision: int
    final: bool
    text: str = field(repr=False)


@dataclass(frozen=True, slots=True)
class View:
    outcome: str
    reason: str
    target: str | None = None


@dataclass(frozen=True, slots=True)
class Step:
    accepted: bool
    disposition: str
    view: View


def classify_order_cue(text):
    if type(text) is not str or len(text) > 256 or any(
        unicodedata.category(c) in {"Cc", "Cf", "Cs", "Zl", "Zp"} for c in text
    ):
        return "unknown"
    # Preserve question marks, quote marks, and unrecognised clauses. Do not
    # turn "不要取消", quoted language or unrelated words into cancellation.
    parts = [part.strip() for part in _CLAUSE.split(text.strip().rstrip(_TRAILING))]
    if parts == [""]:
        return "unknown"
    # Stop the read-only preview on an unambiguous closer, including a direct
    # self-retraction such as "这条，算了". The rest of the parse never selects.
    if parts[-1] in _CANCEL and (len(parts) == 1 or (
        len(parts) == 2 and _SELECT.fullmatch(parts[0])
    )):
        return "cancel"
    if len(parts) == 1:
        if _CLARIFY.fullmatch(parts[0]):
            return "clarify"
        if _REJECT.fullmatch(parts[0]):
            return "reject"
        if _SELECT.fullmatch(parts[0]):
            return "select"
    return "unknown"


def _evidence(offer, bundle):
    return (
        type(bundle) is Evidence
        and _positive(bundle.epoch) and _positive(bundle.utterance) and _positive(bundle.revision)
        and type(bundle.session) is str
        and (bundle.session, bundle.epoch, bundle.utterance, bundle.revision)
            == (offer.session, offer.epoch, offer.utterance, offer.revision)
        and _positive(bundle.point_seq)
        and type(bundle.ids) is tuple and len(bundle.ids) <= 8
        and all(_id(item) for item in bundle.ids)
        and len(set(bundle.ids)) == len(bundle.ids)
    )


class OrderTurn:
    """Bounded reducer. One instance per reducer session; serialize calls.

    Context epochs advance when window/layout/observation grant changes. The
    caller must invalidate the old epoch at that transition; a grant is never
    inferred here. Utterance numbers monotonically advance for the instance.
    Begin is from a trusted start-of-speech producer, not an ASR update.
    """

    def __init__(self, session):
        if not _id(session):
            raise ValueError("invalid order session")
        self.session = session
        self.epoch = 0
        self.utterance = 0
        self.revision = 0
        self.active = False
        self.closed = True
        self.view = View("invalid", "no_context")
        self._last = None  # last preview id and point watermark
        self._rejected = None

    def _reply(self, accepted, disposition):
        return Step(accepted, disposition, self.view)

    def _paint(self, outcome, reason, target=None):
        self.view = View(outcome, reason, target)
        return self._reply(True, "applied")

    def context(self, session, epoch, *, available):
        if not self._same_session(session):
            return self._reply(False, "foreign_session")
        if not _positive(epoch) or epoch <= self.epoch or type(available) is not bool:
            return self._reply(False, "stale_context")
        self.epoch, self.active, self.closed = epoch, available, True
        self._last = self._rejected = None
        return self._paint("wait" if available else "invalid", "new_context" if available else "context_invalidated")

    def _same_session(self, session):
        return type(session) is str and session == self.session

    def _same_scope(self, session, epoch):
        return self._same_session(session) and _positive(epoch) and epoch == self.epoch and self.active

    def begin(self, session, epoch, utterance):
        if not self._same_scope(session, epoch):
            return self._reply(False, "wrong_scope")
        if not _positive(utterance) or utterance <= self.utterance:
            return self._reply(False, "old_utterance")
        self.utterance, self.revision, self.closed = utterance, 0, False
        return self._paint("wait", "awaiting_final")

    def offer(self, item, evidence=None):
        if type(item) is not Speech or not self._same_scope(item.session, item.epoch):
            return self._reply(False, "wrong_scope")
        if not _positive(item.utterance) or item.utterance != self.utterance:
            return self._reply(False, "wrong_utterance")
        if self.closed:
            return self._reply(False, "terminal")
        if not _positive(item.revision) or type(item.final) is not bool:
            return self._reply(False, "bad_revision")
        if item.revision < self.revision or (item.revision == self.revision and not item.final):
            return self._reply(False, "stale_revision")
        self.revision = item.revision
        if not item.final:
            return self._paint("wait", "provisional")
        self.closed = True

        intent = classify_order_cue(item.text)
        if intent == "cancel":
            self._last = self._rejected = None
            return self._paint("cancel", "final_retraction")
        bound = _evidence(item, evidence)
        if intent == "reject":
            # A new pointer is not necessarily what the user rejects. Prefer
            # the last shown candidate; otherwise require one bound candidate.
            if self._last is not None:
                key, seq = self._last
                self._rejected = (key, max(seq, evidence.point_seq) if bound else seq)
            elif bound and len(evidence.ids) == 1:
                self._rejected = (evidence.ids[0], evidence.point_seq)
            self._last = None
            return self._paint("reject", "point_again")
        self._last = None
        if intent != "select":
            return self._paint("clarify", "unclear_speech")
        if not bound:
            return self._paint("clarify", "unbound_evidence")
        if len(evidence.ids) != 1:
            return self._paint("clarify", "ambiguous_evidence" if evidence.ids else "no_candidate")
        key = evidence.ids[0]
        if self._rejected is not None and (
            key == self._rejected[0] or evidence.point_seq <= self._rejected[1]
        ):
            return self._paint("clarify", "point_again")
        self._rejected = None
        self._last = key, evidence.point_seq
        return self._paint("preview", "unique_bound_candidate", key)
