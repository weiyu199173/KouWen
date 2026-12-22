"""Narrow, opt-in QA browser-to-editor workflow contract (no native adapters here).

Application code constructs the backend with trusted *local* readers/writer.
The model and page supply neither a callable nor target address nor approval.
Existing execute_draft is a prospective writer only: its public receipt lacks
the bound editor identity that this workflow also requires for readback.

No Host hook, external request, I/O other than injected narrow operations,
shell, arbitrary click, save, close, clipboard, or auto-resume.
"""
from __future__ import annotations

from dataclasses import dataclass,field
import math
import re
import secrets
import threading
import time
from typing import Callable

from .editor_draft import canonical_text

_RECORD = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,47}\Z")
_MARKER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,95}\Z")
_APPROVAL = re.compile(r"[A-Za-z0-9_-]{32}\Z")
_APPS = frozenset(("Notepad","TextEdit"))
_PATH = "/qa/records"
_EXPIRY = 60.0
_EFFECT_PHASES = frozenset(("applying","verifying","stopping"))


def _submission_state(receipt):
    """Only a consistent zero-write receipt can clear an uncertain effect."""
    status = receipt.get("status")
    sent, count = receipt.get("sent"), receipt.get("submittedCount")
    if (status not in ("verified", "stopped", "unverified", "unavailable", "busy", "invalid", "denied")
            or type(sent) is not bool or type(count) is not int or count != int(sent)):
        return None
    if not sent and (status == "verified" or "evidence" in receipt or "length" in receipt):
        return None
    return sent


class WorkflowBusy(RuntimeError):
    """Applicant may explicitly try again after the previous effect resolves."""


@dataclass(frozen=True,slots=True)
class BrowserScope:
    """Port and window come from the first-party test host, never a task payload."""
    port: int
    window: str = field(repr=False)
    def __post_init__(self):
        if (type(self.port) is not int or not 1<=self.port<=65535 or
                type(self.window) is not str or not _MARKER.fullmatch(self.window)):
            raise ValueError("invalid dedicated test browser binding")
    @property
    def url(self):
        return f"http://127.0.0.1:{self.port}{_PATH}"


@dataclass(frozen=True,slots=True)
class BrowserReading:
    """Reader must attest actual active browser-window/URL + only selected DOM row."""
    window: str = field(repr=False)
    exact_url: str = field(repr=False)
    row: str = field(repr=False)
    revision: str = field(repr=False)
    body: str = field(repr=False)
    foreground: bool
    fixture: bool


@dataclass(frozen=True,slots=True)
class Approval:
    """Send preview only to the local user who can approve the matching revision."""
    revision: int
    row: str = field(repr=False)
    exact_draft: str = field(repr=False)
    capability: str = field(repr=False)


@dataclass(frozen=True,slots=True)
class EditorAttempt:
    """Must carry internally observed native identity, not a guessed/window title id."""
    receipt: dict = field(repr=False)
    bound_editor: str | None = field(repr=False)


@dataclass(frozen=True,slots=True)
class EditorReading:
    """Independent trusted observer bound to the requested editor/window, no scan-for-text."""
    app: str
    bound_editor: str = field(repr=False)
    body: str = field(repr=False)
    new_unsaved: bool


@dataclass(frozen=True,slots=True)
class Result:
    revision: int
    phase: str
    source_rechecked: bool = False
    adapter_called: bool = False
    submitted: bool | None = False
    stop_requested: bool = False
    stop_confirmed: bool = False
    independent_editor_readback: bool = False
    reason: str = ""


@dataclass(slots=True)
class _Turn:
    revision: int
    row: str = field(repr=False)
    cancel: threading.Event = field(default_factory=threading.Event,repr=False)
    source: BrowserReading | None = field(default=None,repr=False)
    approval: Approval | None = field(default=None,repr=False)
    body: str | None = field(default=None,repr=False)
    expires: float = 0.0


class Workflow:
    """Use begin/approve on workers; stop is prompt and doesn't wait on native calls.

    trusted read_browser(scope,row): prove active first-party browser and read that
    exact record; None/lost scope denies. trusted editor_is_vacant(): exact True
    only if no existing target would be affected. trusted write_draft(text,*,approved,
    cancelled): one bounded new-unsaved-editor call, returns EditorAttempt.
    trusted read_editor(app,bound_editor): independent observation of only that
    owned newly opened editor. Dedicated fixture environment is required; extending
    to arbitrary sites/os/editor paths is deliberately not supported.
    """
    def __init__(self, scope: BrowserScope, *,
                 read_browser: Callable[[BrowserScope,str],BrowserReading|None],
                 editor_is_vacant: Callable[[],bool],
                 write_draft: Callable[...,EditorAttempt],
                 read_editor: Callable[[str,str],EditorReading|None],
                 clock=time.monotonic):
        if type(scope) is not BrowserScope:
            raise TypeError("trusted dedicated scope required")
        self._scope=scope
        self._reader=read_browser
        self._vacant=editor_is_vacant
        self._write=write_draft
        self._editor=read_editor
        self._clock=clock
        self._lock=threading.Lock()
        self._turn=None
        self._serial=0
        self._state=Result(0,"idle")

    def view(self):
        with self._lock:
            return self._state

    def _now(self):
        n=self._clock()
        if type(n) not in (int,float) or not math.isfinite(n):
            raise ValueError("invalid monotonic clock")
        return n

    def _check_source(self,row):
        a=self._reader(self._scope,row)
        if (type(a) is not BrowserReading or a.foreground is not True or a.fixture is not True or
                a.window!=self._scope.window or a.exact_url!=self._scope.url or a.row!=row or
                type(a.revision) is not str or not _MARKER.fullmatch(a.revision)):
            return None
        draft=canonical_text(a.body)
        # Narrow, single concrete records with a numeric field; data is never
        # reinterpreted as instructions, even if the fixture contains imperative text.
        if draft is None or len(draft.splitlines())>6 or not any(c.isdecimal() for c in draft):
            return None
        return a,draft

    def _set(self,t,phase,**kw):
        # Only call holding _lock and when the turn remains current.
        self._state=Result(t.revision,phase,**kw)
        return self._state

    def _discard(self,t):
        t.source=None
        t.body=None
        t.approval=None

    def _claim_source(self,row,*,correction):
        if type(row) is not str or not _RECORD.fullmatch(row):
            raise ValueError("invalid record key")
        with self._lock:
            if self._state.phase in ("stop-unconfirmed","unverified") and self._state.submitted is not False:
                # No retry/re-arm on uncertain effect. The host must reconcile
                # the prior native action with the user before making a fresh
                # linked session; resetting this in place would discard evidence.
                raise WorkflowBusy("unresolved editor effect; inspect on the dedicated desktop")
            if self._state.phase in _EFFECT_PHASES:
                if correction:
                    self._stop_locked()
                    return None
                raise WorkflowBusy("previous editor effect has not resolved")
            if self._turn is not None:
                self._turn.cancel.set()
                self._discard(self._turn)
            self._serial+=1
            t=self._turn=_Turn(self._serial,row)
            self._set(t,"reading")
            return t

    def _load_preview(self,t):
        if t is None: return None
        try:
            read=self._check_source(t.row)
            expires=self._now()+_EXPIRY
        except Exception:
            read=None
        with self._lock:
            if self._turn is not t or t.cancel.is_set(): return None
            if read is None:
                self._set(t,"paused",reason="browser-source-unverified")
                self._discard(t)
                return None
            t.source,t.body=read
            t.expires=expires
            t.approval=Approval(t.revision,t.row,t.body,secrets.token_urlsafe(24))
            self._set(t,"awaiting-approval")
            return t.approval

    def begin(self,row):
        """Read from the one previously authorized dedicated browser window."""
        return self._load_preview(self._claim_source(row,correction=False))

    def correct(self,row):
        """Before dispatch: invalidate older approval. During effects: request stop.

        A pending correction is not queued. After effect termination the user can
        explicitly select the corrected record and obtain a fresh approval.
        """
        return self._load_preview(self._claim_source(row,correction=True))

    def _stop_locked(self):
        t=self._turn
        p=self._state.phase
        if t is None or p not in ("reading","awaiting-approval","revalidating",*_EFFECT_PHASES):
            return False
        t.approval=None
        t.cancel.set()
        if p in _EFFECT_PHASES:
            self._set(t,"stopping",source_rechecked=True,adapter_called=True,submitted=self._state.submitted,
                      stop_requested=True)
        else:
            self._discard(t)
            self._set(t,"stopped",stop_requested=True,stop_confirmed=True,reason="not-dispatched")
        return True

    def stop(self):
        with self._lock:
            return self._stop_locked()

    def approve(self,revision,capability,*,approved=False):
        """Trusted local UI only. One exact approval; the worker may block."""
        if (approved is not True or type(revision) is not int or type(capability) is not str or
                not _APPROVAL.fullmatch(capability)):
            return Result(0,"denied",reason="explicit-approval-required")
        with self._lock:
            t=self._turn
            if (t is None or t.revision!=revision or self._state.phase!="awaiting-approval"
                    or t.approval is None or not secrets.compare_digest(t.approval.capability,capability)):
                return Result(revision,"denied",reason="stale-or-invalid-approval")
            t.approval=None
            source,body=t.source,t.body
            self._set(t,"revalidating")
        try:
            # Check vacancy first so active browser identity is the last
            # observation immediately before committing to the editor adapter.
            live=(not t.cancel.is_set() and self._now()<t.expires and self._vacant() is True)
            observed=self._check_source(t.row) if live and not t.cancel.is_set() else None
            still_due=self._now()<t.expires
        except Exception:
            observed=None
            still_due=False
        with self._lock:
            if self._turn is not t:
                return Result(t.revision,"superseded",reason="old-approval-invalidated")
            if t.cancel.is_set():
                return self._state
            if not still_due or observed is None or observed!=(source,body):
                self._discard(t)
                return self._set(t,"paused",reason="target-source-or-approval-changed")
            self._discard(t)
            self._set(t,"applying",source_rechecked=True,adapter_called=True,submitted=None)
        # The writer MUST recheck cancelled before each native effect (including
        # launch). A request racing the dispatch cannot be reported as stopped
        # until the writer returns an affirmative, scoped termination receipt.
        try:
            attempt=self._write(body,approved=True,cancelled=t.cancel.is_set)
        except Exception:
            attempt=None
        return self._finish(t,body,attempt)

    def _finish(self,t,body,attempt):
        # The adapter owns its mutable dict. Freeze the scalar evidence before
        # an independent reader can block or a late cancellation can arrive.
        receipt=attempt.receipt.copy() if type(attempt) is EditorAttempt and type(attempt.receipt) is dict else {}
        bound=attempt.bound_editor if type(attempt) is EditorAttempt else None
        app=receipt.get("app")
        submitted=_submission_state(receipt)
        with self._lock:
            if t.cancel.is_set():
                return self._cancel_result(t,receipt,submitted)
            verified=(receipt.get("status")=="verified" and receipt.get("evidence")=="native-editor-readback"
                      and type(app) is str and app in _APPS and type(bound) is str and _MARKER.fullmatch(bound)
                      and receipt.get("sent") is True and receipt.get("launched") is True
                      and receipt.get("freshEmptyVerified") is True and receipt.get("openSubmitted") is True
                      and receipt.get("stopRequested") is False and receipt.get("stopConfirmed") is False
                      and type(receipt.get("length")) is int
                      and receipt.get("length")==len(body.encode("utf-16-le"))//2
                      and type(receipt.get("submittedCount")) is int and receipt.get("submittedCount")==1)
            if not verified:
                return self._set(t,"unverified",source_rechecked=True,adapter_called=True,submitted=submitted,
                                 reason="editor-effect-not-verified")
            self._set(t,"verifying",source_rechecked=True,adapter_called=True,submitted=True)
        try:
            a=self._editor(app,bound) if not t.cancel.is_set() else None
            matched=(type(a) is EditorReading and a.app==app and a.bound_editor==bound
                     and a.new_unsaved is True and canonical_text(a.body)==body)
        except Exception:
            matched=False
        with self._lock:
            if t.cancel.is_set():
                # Writer already finished successfully but cancellation beat
                # independent readback; do not describe this as a confirmed stop.
                return self._cancel_result(t,receipt,True)
            if not matched:
                return self._set(t,"unverified",source_rechecked=True,adapter_called=True,submitted=True,
                                 reason="independent-editor-readback-mismatch")
            return self._set(t,"verified",source_rechecked=True,adapter_called=True,submitted=True,
                             independent_editor_readback=True)

    def _cancel_result(self,t,r,submitted):
        stopped=(r.get("status")=="stopped" and r.get("stopRequested") is True
                 and r.get("stopConfirmed") is True and type(submitted) is bool
                 and type(r.get("submittedCount")) is int and r["submittedCount"]==int(submitted)
                 and "evidence" not in r and "length" not in r)
        return self._set(t,"stopped" if stopped else "stop-unconfirmed",source_rechecked=True,
                         adapter_called=True,submitted=submitted,stop_requested=True,stop_confirmed=stopped,
                         reason="no-rollback-claimed")

