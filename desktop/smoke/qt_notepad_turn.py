"""One fixed, manually approved Qt fixture-to-Notepad QA turn. Not a Host.

This private controller has no desktop, browser, URL, command, process-name or
write API. The engineering UI supplies its own trusted GUI-thread probe and a
separately qualified fixed classic Notepad factory (never a user parameter).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from hashlib import sha256
import math
import re
import threading
import time

from ..execution.editor_draft import canonical_text
from ..execution.workflow_guard import Loss, SourceCheckpoint, SourceHandoffGate

_NONCE = re.compile(r"qt-[0-9a-f]{36}\Z")
_GEN = re.compile(r"[A-Za-z0-9_-]{1,96}\Z")
_PREVIEW_S = 15.0
_APPROVAL_S = 40.0
_QUERY_S = .8
_PROOF_S = .45


def _now(clock):
    try:
        n = clock()
    except Exception:
        return None
    return n if type(n) in (int, float) and math.isfinite(n) and n > 0 else None


@dataclass(frozen=True, slots=True)
class FixtureSample:
    body: str = field(repr=False)
    nonce: str = field(repr=False)
    generation: str = field(repr=False)
    epoch: int
    sampled: float

    def __post_init__(self):
        if (type(self.body) is not str or canonical_text(self.body) != self.body or not self.body
                or type(self.nonce) is not str or not _NONCE.fullmatch(self.nonce)
                or type(self.generation) is not str or not _GEN.fullmatch(self.generation)
                or type(self.epoch) is not int or self.epoch < 1
                or _now(lambda:self.sampled) is None):
            raise ValueError("trusted exact fixture sample required")

    @property
    def seal(self):
        key = (self.nonce + "\0" + self.generation).encode()
        return ("qt-"+sha256(key).hexdigest(), int.from_bytes(sha256(self.nonce.encode()).digest()[:8],"big") or 1,
                self.epoch, sha256(self.body.encode()).hexdigest())

    def proof(self, serial, expiry):
        binding, document, epoch, _digest = self.seal
        return SourceCheckpoint(binding,document,epoch,serial,True,expiry)


@dataclass(slots=True)
class _Request:
    deadline: float
    done: threading.Event = field(default_factory=threading.Event)
    taken: bool = False
    reply: FixtureSample | None = field(default=None,repr=False)


@dataclass(frozen=True, slots=True)
class RunnerView:
    phase: str
    loss: Loss | None
    busy: bool
    native: object | None = field(repr=False)


class EngineeringTurn:
    def __init__(self, *, sample_requested, changed, editor_factory=None, clock=time.monotonic):
        self._sample_requested, self._changed, self._factory, self._clock = sample_requested,changed,editor_factory,clock
        self._lock = threading.Lock()
        self._pulse = threading.Event()
        self._pending = self._preview = self._preview_id = self._approved = self._gate = self._worker = self._native_state = None
        self._user_step = self._loss = None
        self._phase = "read-only" if editor_factory is None else "awaiting-preview"
        self._used = self._busy = False
        self._deadline = self._serial = 0

    def _change(self):
        try:
            self._changed()
        except RuntimeError:
            pass  # Qt owner has gone; Source/Stop still latch independently

    def view(self):
        with self._lock:
            return RunnerView(self._phase,self._loss,self._busy,self._native_state)

    def preview(self, sample):
        """Return a private identity for just this preview, or no approval slot."""
        with self._lock:
            if self._used or self._loss is not None or self._factory is None:
                return None
            self._preview = sample if type(sample) is FixtureSample else None
            self._preview_id = object() if self._preview is not None else None
            self._phase = "preview" if self._preview is not None else "awaiting-preview"
            receipt = self._preview_id
        self._change()
        return receipt

    def withdraw_preview(self):
        """Invalidate an unsent preview, or stop the already approved old task.

        No new record is scheduled. Once a native attempt was approved this
        QA window never issues a second approval, even after stop resolves.
        """
        with self._lock:
            self._preview = self._preview_id = None
            if self._busy:
                self._lose_locked(Loss.STOP_REQUESTED)
            elif not self._used and self._loss is None and self._factory is not None:
                self._phase = "awaiting-preview"
        self._change()

    def approve(self, displayed, *, preview_id):
        """Consume the unchanged text and exact local preview identity once."""
        with self._lock:
            p = self._preview
            now = _now(self._clock)
            if (self._loss is not None or self._used or self._factory is None or p is None
                    or preview_id is not self._preview_id):
                return False
            self._used = True
            self._preview = self._preview_id = None
            if (type(displayed) is not str or displayed != p.body or now is None
                    or not 0 <= now-p.sampled < _PREVIEW_S):
                self._phase = "approval-refused"
                denied = True
            else:
                self._approved = p
                self._deadline = now + _APPROVAL_S
                self._phase = "approved"
                self._busy = True
                self._worker = threading.Thread(target=self._run,name="xukong-guarded-qa-turn",daemon=True)
                self._worker.start()
                denied = False
        self._change()
        return not denied

    def _lose_locked(self, reason):
        if self._loss is not None:
            return
        if self._gate is not None:
            self._gate.latch_loss(reason)
            reason = self._gate.state().loss or reason
        self._loss = reason
        if self._pending is not None:
            self._pending.reply = None
            self._pending.done.set()
        self._pulse.set()

    def latch(self, reason):
        """Called by a native watcher under its lock; no Qt or callbacks."""
        if type(reason) is not Loss:
            raise TypeError("trusted fixed loss reason required")
        with self._lock:
            self._lose_locked(reason)

    def lose(self, reason):
        self.latch(reason)
        self._change()

    def stop(self):
        self.lose(Loss.STOP_REQUESTED)

    def action(self, step):
        if step not in ("readiness","show"):
            return False
        with self._lock:
            if (self._loss is not None or not self._busy or self._user_step is not None
                    or self._phase != ("awaiting-readiness" if step == "readiness" else "verified-hidden")):
                return False
            self._user_step = step
            self._pulse.set()
            return True

    def _wait(self, phase, step):
        with self._lock:
            if self._loss is not None:
                return False
            now = _now(self._clock)
            if now is None or now >= self._deadline:
                self._lose_locked(Loss.OBSERVATION_UNAVAILABLE)
                return False
            self._phase = phase
            self._pulse.clear()
            remaining = self._deadline-now
        self._change()
        self._pulse.wait(remaining)
        with self._lock:
            now = _now(self._clock)
            if now is None or now >= self._deadline:
                self._lose_locked(Loss.OBSERVATION_UNAVAILABLE)
            if self._loss is not None or self._user_step != step:
                return False
            self._user_step = None
            return True

    def pending_probe(self):
        """GUI thread only: take the one request; there is no queue of actions."""
        with self._lock:
            p = self._pending
            now = _now(self._clock)
            if p is None or p.taken or self._loss is not None or now is None or now >= p.deadline:
                return None
            p.taken = True
            return p

    def deliver(self, request, sample):
        """Only the Qt source's bounded callback can finish this request."""
        with self._lock:
            p = self._pending
            now = _now(self._clock)
            if p is not request or p is None or p.done.is_set() or self._loss is not None:
                return False
            if now is None or not p.taken or now >= p.deadline or type(sample) is not FixtureSample:
                self._lose_locked(Loss.OBSERVATION_UNAVAILABLE)
                return False
            if sample.seal != self._approved.seal or sample.body != self._approved.body:
                self._lose_locked(Loss.SOURCE_LOST)
                return False
            p.reply = sample
            p.done.set()
            return True

    def _fresh(self):
        with self._lock:
            now = _now(self._clock)
            if (self._pending is not None or self._loss is not None or now is None
                    or now >= self._deadline or self._worker is not threading.current_thread()):
                return None
            p = self._pending = _Request(min(now+_QUERY_S,self._deadline))
        try:
            self._sample_requested()
        except RuntimeError:
            self.lose(Loss.OBSERVATION_UNAVAILABLE)
        p.done.wait(_QUERY_S)
        with self._lock:
            self._pending = None
            now = _now(self._clock)
            if self._loss is not None:
                return None
            if (now is None or now >= p.deadline or p.reply is None
                    or not 0 <= now-p.reply.sampled < _PROOF_S):
                self._lose_locked(Loss.OBSERVATION_UNAVAILABLE)
                return None
            self._serial += 1
            return p.reply.proof(self._serial,min(self._deadline,p.reply.sampled+_PROOF_S))

    def _stage(self, phase, native):
        with self._lock:
            self._phase = phase
            self._native_state = native.state()
        self._change()

    def _run(self):
        native = None
        terminal = "not-started"
        try:
            with self._lock:
                if self._loss is not None:
                    return
                p = self._approved
                self._serial = 1
                seed = p.proof(self._serial,min(self._deadline,p.sampled+_PROOF_S))
                self._gate = SourceHandoffGate(seed,approval_expires=self._deadline,clock=self._clock)
            native = self._factory(self._gate,self._fresh,p.body)
            if not native.launch():
                terminal = "launch-refused-or-unresolved"
                return
            terminal = "hidden-unknown"
            self._stage("launch-reported",native)
            if not self._wait("awaiting-readiness","readiness") or not native.bind_ready():
                return
            if not native.submit():
                terminal = "submission-refused-or-unresolved"
                return
            self._stage("submitted-hidden",native)
            if not native.independent_readback():
                terminal = "readback-unverified"
                return
            terminal = "verified-hidden-no-show"
            self._stage("readback-verified",native)
            if not self._wait("verified-hidden","show"):
                return
            terminal = "show-requested-not-confirmed" if native.reveal(requested=True) else "show-refused-or-unknown"
        except Exception:
            self.lose(Loss.OBSERVATION_UNAVAILABLE)
        finally:
            final = None
            if native is not None:
                try:
                    native.cleanup()
                    final = native.state()
                except Exception:
                    pass
            with self._lock:
                self._native_state = final
                if self._loss is None and self._gate is not None:
                    self._loss = self._gate.state().loss
                self._phase,self._busy = terminal,False
                self._approved = None
            self._change()


def backend_for_qualified_observer(observer):
    """Only private callers with an independently qualified QA host may wire this."""
    from ..execution.workflow_notepad import HiddenNotepadObserver
    from ..execution.workflow_notepad_lifecycle import GuardedHiddenNotepad
    if type(observer) is not HiddenNotepadObserver:
        raise TypeError("preloaded exact native observer required")
    return lambda gate, fresh, body:GuardedHiddenNotepad(
        approved=True,gate=gate,fresh_source=fresh,observer=observer,draft=body)
