"""Memory-only policy for a future external-text sender. No credentials or I/O.

Only the trusted host owns this object and serializes its transitions. Preview and
receipt identifiers bind a UI decision; they aren't authentication credentials.
Project a preview only to an authenticated view; do not serialize private
consent internals or treat accepted text as executable content.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import re
import unicodedata


class PublicTextProvider(Enum):
    """Known, immutable endpoint identities. No user-provided URL or model."""

    # https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create
    OPENAI_TEXT = ("openai_text","https://api.openai.com","/v1/chat/completions")

    @property
    def provider_id(self) -> str:
        return self.value[0]

    @property
    def origin(self) -> str:
        return self.value[1]

    @property
    def path(self) -> str:
        return self.value[2]


class TextMode(Enum):
    OFF = "off"
    LOCAL = "local"
    MOCK = "mock"
    EXTERNAL_TEXT = "external_text"


@dataclass(frozen=True, slots=True)
class TurnRef:
    session: str
    generation: int
    serial: int


@dataclass(frozen=True, slots=True)
class TextPreview:
    ref: TurnRef
    provider: PublicTextProvider
    text: str = field(repr=False)


@dataclass(frozen=True, slots=True)
class AcceptedText:
    """One accepted snapshot, still just data; never a tool, URL or command."""

    ref: TurnRef
    provider: PublicTextProvider
    text: str = field(repr=False)


@dataclass(frozen=True, slots=True)
class MockTextPreview:
    ref: TurnRef
    request_id: str
    text: str = field(repr=False)


@dataclass(frozen=True, slots=True)
class AcceptedMockText:
    """A consumed fixture-only turn. No live provider identity or authorization."""

    ref: TurnRef
    request_id: str
    text: str = field(repr=False)


MAX_TEXT_CHARS = 1000
MAX_TEXT_BYTES = 3200
_SESSION = re.compile(r"[0-9a-f]{32}", re.ASCII)
_MOCK_ID = re.compile(r"[0-9a-f]{24}", re.ASCII)


def _bounded_text(value: object) -> bool:
    return (
        type(value) is str and 0 < len(value) <= MAX_TEXT_CHARS and bool(value.strip())
        and not any(c not in "\n\t" and unicodedata.category(c) in {"Cc","Cf","Cs","Zl","Zp"}
                    for c in value)
        and len(value.encode("utf-8")) <= MAX_TEXT_BYTES
    )


def _valid_ref(value: object) -> bool:
    return (
        type(value) is TurnRef and type(value.session) is str
        and type(value.generation) is int and type(value.serial) is int
    )


class SessionTextConsent:
    """Inert state for one app session. Host must issue a fresh opaque session id.

    Configuration and preparation are not consent. Only a matching displayed
    preview can be consumed with accept(). A configuration change or a new
    preview also invalidates a former acceptance for late-result publication.
    Only a trusted caller holding the same host lock may claim dispatch and then
    claim a terminal completion (success, failure, or invalid reply). A claimed
    dispatch is not a receipt; this policy owns no worker and cannot unsend.
    Never automatically retry a claimed dispatch.
    """

    __slots__ = ("_session","_generation","_serial","_mode","_provider","_pending",
                 "_last_accepted","_live_dispatched")

    def __init__(self, session: str):
        if type(session) is not str or _SESSION.fullmatch(session) is None:
            raise ValueError("会话标识无效。")
        self._session = session
        self._generation = self._serial = 0
        self._mode = TextMode.OFF
        self._provider = self._pending = self._last_accepted = None
        self._live_dispatched = False

    @property
    def mode(self) -> TextMode:
        return self._mode

    @property
    def generation(self) -> int:
        return self._generation

    @property
    def pending(self) -> TextPreview | MockTextPreview | None:
        return self._pending

    def configure(self, mode: TextMode, provider_id: str | None = None) -> None:
        """Always invalidate first, including invalid/same-provider configurations."""
        self._generation += 1
        self._pending = None
        self._forget_active()
        self._mode, self._provider = TextMode.OFF,None
        if type(mode) is not TextMode:
            raise ValueError("会话的文字服务模式无效。")
        if mode is TextMode.EXTERNAL_TEXT:
            if type(provider_id) is str:
                self._provider = next((p for p in PublicTextProvider if p.provider_id == provider_id),None)
            if self._provider is None:
                raise ValueError("请选择已列出的外部文字服务。")
        elif provider_id is not None:
            raise ValueError("本机或模拟模式不接受真实外部服务值。")
        self._mode = mode

    def _stage(self, mode: TextMode, text: str, request_id: str | None = None):
        if self._mode is not mode or self._pending is not None or not _bounded_text(text):
            return None
        self._serial += 1
        self._forget_active()
        ref = TurnRef(self._session,self._generation,self._serial)
        if mode is TextMode.MOCK:
            self._pending = MockTextPreview(ref,request_id,text)
        else:
            self._pending = TextPreview(ref,self._provider,text)
        return self._pending

    def prepare(self, text: str) -> TextPreview | None:
        """Stage exactly the displayed live text, without silently replacing a preview."""
        if self._provider is None:
            return None
        return self._stage(TextMode.EXTERNAL_TEXT,text)

    def prepare_mock(self, text: str, request_id: str) -> MockTextPreview | None:
        """Stage only a locally injected fixture turn, never a real external turn."""
        if type(request_id) is not str or _MOCK_ID.fullmatch(request_id) is None:
            return None
        return self._stage(TextMode.MOCK,text,request_id)

    def decline(self, ref: TurnRef) -> bool:
        if not _valid_ref(ref) or self._pending is None or self._pending.ref != ref:
            return False
        self._pending = None
        return True

    def _consume(self, mode: TextMode, expected_preview, ref: TurnRef):
        proposal = self._pending
        if (self._mode is not mode or type(proposal) is not expected_preview
                or not _valid_ref(ref) or proposal.ref != ref):
            return None
        self._pending = None
        return proposal

    def accept(self, ref: TurnRef) -> AcceptedText | None:
        proposal = self._consume(TextMode.EXTERNAL_TEXT,TextPreview,ref)
        if proposal is None:
            return None
        accepted = AcceptedText(proposal.ref,proposal.provider,proposal.text)
        self._last_accepted = accepted
        return accepted

    def accept_mock(self, ref: TurnRef) -> AcceptedMockText | None:
        proposal = self._consume(TextMode.MOCK,MockTextPreview,ref)
        if proposal is None:
            return None
        self._last_accepted = proposal.ref
        return AcceptedMockText(proposal.ref,proposal.request_id,proposal.text)

    def _forget_active(self) -> None:
        self._last_accepted = None
        self._live_dispatched = False

    def _matches_live(self, accepted: object) -> bool:
        # Even an equal copy is not the text object issued to the approved caller.
        return (self._mode is TextMode.EXTERNAL_TEXT and type(accepted) is AcceptedText
                and accepted is self._last_accepted)

    def claim_live_dispatch(self, accepted: AcceptedText) -> bool:
        """One local dispatch handoff, not proof of send/receipt. No implicit retry."""
        if not self._matches_live(accepted) or self._live_dispatched:
            return False
        self._live_dispatched = True
        return True

    def claim_live_completion(self, accepted: AcceptedText) -> bool:
        """Consume the first terminal result after dispatch, even if not displayable.

        A trusted host may normalize the reply first, but must claim and apply
        the terminal state under its existing lock. current() is not a commit test.
        This function does not authorize new actions or any additional sends.
        """
        if not self._matches_live(accepted) or not self._live_dispatched:
            return False
        self._forget_active()
        return True

    def cancel(self, ref: TurnRef) -> bool:
        """Revoke future dispatch/publication; never implies bytes were unsent."""
        if not self.current(ref):
            return False
        self._forget_active()
        return True

    def cancel_mock(self, ref: TurnRef) -> bool:
        """Only invalidate a previously consumed mock turn; no worker is owned here."""
        if not self.current_mock(ref):
            return False
        self._forget_active()
        return True

    def current(self, ref: TurnRef) -> bool:
        """Read-only freshness; not permission to dispatch or publish a live result."""
        return self._current(TextMode.EXTERNAL_TEXT,ref)

    def current_mock(self, ref: TurnRef) -> bool:
        return self._current(TextMode.MOCK,ref)

    def _current(self, mode: TextMode, ref: TurnRef) -> bool:
        if not _valid_ref(ref) or self._mode is not mode:
            return False
        active = self._last_accepted
        return (active.ref if type(active) is AcceptedText else active) == ref
