"""Single-row browser owner and bounded source-checkpoint marshal.

Owns only an app-created synthetic QA browser. No request may supply a URL,
target, selector, record ID, callable or command. Linux headless returns
rendered DOM evidence only. A future native host must provide authenticated
foreground ownership/epoch evidence and a separate loss event channel;
document focus and DevTools window IDs do not provide that authority.

Watchdog and external loss callbacks do not call the browser. They can
invalidate an editor guard while either worker is blocked. A timeout cannot
recall Playwright or a native effect; late results are ignored and an
unresponsive browser owner is reported as unclosed, not killed.
"""
from __future__ import annotations

from dataclasses import dataclass,field
from hashlib import sha256
import re
import threading
import time
from pathlib import Path
from typing import Callable

from .workflow import BrowserScope
from .workflow_browser import DomProof,OwnedFixtureBrowser,_DATA
from .workflow_guard import Loss,SourceCheckpoint,SourceHandoffGate

_ENCODED=re.compile(r"[A-Za-z0-9_-]{1,96}\Z")
_START_MAX=18.0
_PROBE_MAX=.45
_POLL=.10
_HEARTBEAT=.80
_JOIN_MAX=.35


@dataclass(frozen=True,slots=True)
class NativeForeground:
    """Local OS broker only. Epoch must change on foreground leave/re-enter."""
    browser_window: str = field(repr=False)
    native_generation: str = field(repr=False)
    foreground_epoch: int
    active: bool

    def __post_init__(self):
        if (type(self.browser_window) is not str or not _ENCODED.fullmatch(self.browser_window)
                or type(self.native_generation) is not str or not _ENCODED.fullmatch(self.native_generation)
                or type(self.foreground_epoch) is not int or self.foreground_epoch<1
                or type(self.active) is not bool):
            raise ValueError("invalid trusted native foreground sample")


@dataclass(slots=True)
class _Probe:
    authority: bool
    deadline: float
    done: threading.Event = field(default_factory=threading.Event)
    claimed: bool = False
    value: DomProof | SourceCheckpoint | None = field(default=None,repr=False)


class _WatchedBrowser(OwnedFixtureBrowser):
    def __init__(self,dataset,chromium,headless,loss):
        self._notice=loss
        # Never use OwnedFixtureBrowser.read()'s boolean foreground callback.
        super().__init__(dataset,chromium=chromium,headless=headless)
    def _revoke(self):
        super()._revoke()
        self._notice(Loss.SOURCE_LOST)


class BrowserSourceOwner:
    """Fresh exact-row observations on its dedicated browser-owner thread.

    headless=True unconditionally prohibits SourceCheckpoint. For future
    headful operation the trusted host must bind the same freshly created
    browser to a real process/root-window generation, monitor OS foreground
    changes independently, and call latch_loss on loss. No provider ships in
    this module; experiments without it cannot obtain native authority.
    """
    def __init__(self,dataset: str,row: str,*,chromium:Path,headless:bool=True,
                 foreground: Callable[[BrowserScope],NativeForeground|None] | None=None):
        if not isinstance(chromium,Path) or not chromium.is_absolute() or not chromium.is_file():
            raise ValueError("known trusted absolute Chromium executable required")
        self._setup(dataset,row,headless,foreground,
                    lambda loss:_WatchedBrowser(dataset,chromium,headless,loss))

    def _setup(self,dataset,row,headless,foreground,create,*,poll=_POLL,heartbeat=_HEARTBEAT,
               startup=_START_MAX,probe=_PROBE_MAX):
        if (type(dataset) is not str or dataset not in _DATA or type(row) is not str
                or row not in _DATA[dataset][2] or type(headless) is not bool
                or (not headless and not callable(foreground))):
            raise ValueError("one known fixture record and an appropriate observer are required")
        self._row=row
        self._headless=headless
        self._foreground=None if headless else foreground
        self._create=create
        self._poll,self._heartbeat,self._startup,self._probe=poll,heartbeat,startup,probe
        self._lock=threading.Lock()
        self._ready=threading.Event()
        self._change=threading.Event()
        self._dead=threading.Event()
        self._begin=None
        self._worker=self._watcher=None
        self._scope=self._initial=self._native=self._binding=None
        self._document=0
        self._serial=0
        self._last_good=None
        self._booted=False
        self._teardown_confirmed=False
        self._loss=None
        self._req=None
        self._gate=None

    @property
    def loss(self):
        with self._lock:return self._loss

    def latch_loss(self,reason:Loss):
        """Data-free signal for trusted event sources; never waits for browser I/O."""
        if type(reason) is not Loss:
            raise TypeError("fixed source-loss reason required")
        with self._lock:
            if self._loss is not None:return
            # Gate latching has no callbacks. Source-lock -> gate-lock is the
            # only nested order; the monitor releases source-lock before
            # reading gate state. Gate denies first, then publish owner loss.
            if self._gate is not None:self._gate.latch_loss(reason)
            self._loss=reason
            req=self._req
            if req is not None:
                req.value=None
                req.done.set()
            self._ready.set()
            self._dead.set()
            self._change.set()

    def start(self):
        with self._lock:
            if self._loss is not None:return False
            if self._begin is None:
                self._begin=time.monotonic()
                self._worker=threading.Thread(target=self._run,name="xukong-qa-browser-owner",daemon=True)
                self._watcher=threading.Thread(target=self._monitor,name="xukong-qa-browser-watch",daemon=True)
                self._worker.start()
                self._watcher.start()
            limit=self._begin+self._startup-time.monotonic()
        if not self._ready.wait(max(0,limit)):
            self.latch_loss(Loss.OBSERVATION_UNAVAILABLE)
        with self._lock:
            return self._booted and self._loss is None

    def _monitor(self):
        while not self._dead.wait(min(.05,self._poll)):
            now=time.monotonic()
            with self._lock:
                origin=self._last_good
                gate=self._gate
                stale=(now-origin>=self._heartbeat if origin is not None else now-self._begin>=self._startup)
            if gate is not None:
                reason=gate.state().loss
                if reason is not None:
                    self.latch_loss(reason)
                    break
            if stale:
                self.latch_loss(Loss.OBSERVATION_UNAVAILABLE)
                break

    def _native_sample(self):
        a=self._foreground(self._scope)
        if type(a) is not NativeForeground or not a.active or a.browser_window!=self._scope.window:
            self.latch_loss(Loss.SOURCE_LOST)
            return None
        return a

    def _take(self,browser):
        before=self._native_sample() if not self._headless else None
        if self._dead.is_set():return None
        p=browser.read_dom(self._scope,self._row)
        if (type(p) is not DomProof or p.row!=self._row or type(p.revision) is not str or not p.revision
                or type(p.body) is not str or not p.body):
            self.latch_loss(Loss.SOURCE_LOST)
            return None
        if not self._headless:
            after=self._native_sample()
            if (before is None or before!=after or p.document_focus is not True
                    or (self._native is not None and after!=self._native)):
                self.latch_loss(Loss.SOURCE_LOST)
                return None
            self._native=after
        if self._initial is not None and (p.revision,p.body)!=(self._initial.revision,self._initial.body):
            self.latch_loss(Loss.SOURCE_LOST)
            return None
        return p

    def _run(self):
        browser=None
        try:
            browser=self._create(self.latch_loss)
            if type(browser.scope) is not BrowserScope:
                self.latch_loss(Loss.OBSERVATION_UNAVAILABLE);return
            self._scope=browser.scope
            p=self._take(browser)
            if p is None:return
            self._initial=p
            # Document epoch binds the independently issued owned-window nonce
            # and the observer revision. It is not a title/body-derived identity.
            doc=sha256((self._scope.window+"\0"+p.revision).encode()).digest()
            self._document=int.from_bytes(doc[:8],"big") or 1
            if self._native is not None:
                self._binding="qa-"+sha256((self._scope.window+"\0"+self._native.native_generation).encode()).hexdigest()
            with self._lock:
                if self._loss is not None:return
                now=time.monotonic()
                expired=now-self._begin>=self._startup
                if not expired:
                    self._last_good=now
                    self._booted=True
                    self._ready.set()
            if expired:
                self.latch_loss(Loss.OBSERVATION_UNAVAILABLE)
                return
            while not self._dead.is_set():
                self._change.wait(self._poll)
                self._change.clear()
                with self._lock:
                    if self._loss is not None:break
                    q=self._req
                    if q is not None:
                        if q.claimed:q=None
                        else:q.claimed=True
                p=self._take(browser)
                if p is None:break
                now=time.monotonic()
                timed_out=False
                with self._lock:
                    if self._loss is not None:break
                    stale=now-self._last_good>=self._heartbeat
                    if stale:
                        timed_out=True
                    else:
                        self._last_good=now
                    if not stale and q is not None and q is self._req:
                        if now>=q.deadline:
                            timed_out=True
                        elif q.authority:
                            if self._native is not None and self._binding is not None:
                                self._serial+=1
                                q.value=SourceCheckpoint(self._binding,self._document,
                                                         self._native.foreground_epoch,self._serial,True)
                        else:q.value=p
                        q.done.set()
                if timed_out:
                    self.latch_loss(Loss.OBSERVATION_UNAVAILABLE)
                    break
        except Exception:
            self.latch_loss(Loss.OBSERVATION_UNAVAILABLE)
        finally:
            if not self._dead.is_set():self.latch_loss(Loss.OBSERVATION_UNAVAILABLE)
            confirmed=False
            if browser is not None:
                try:
                    ack=browser.close()
                    confirmed=ack is None or ack is True
                except Exception:pass
            with self._lock:
                self._teardown_confirmed=confirmed
                self._ready.set()

    def _request(self,authority):
        if authority and self._headless:return None
        with self._lock:
            if (not self._booted or self._loss is not None or self._req is not None
                    or self._worker is threading.current_thread()):
                return None
            q=self._req=_Probe(authority,time.monotonic()+self._probe)
            self._change.set()
        signalled=q.done.wait(max(0,q.deadline-time.monotonic()))
        with self._lock:
            value=q.value if signalled and self._loss is None and time.monotonic()<q.deadline else None
            expired=not signalled or time.monotonic()>=q.deadline
            if self._req is q:self._req=None
        if expired:
            self.latch_loss(Loss.OBSERVATION_UNAVAILABLE)
            return None
        return value

    def read_dom(self):
        return self._request(False)

    def checkpoint(self):
        """Fresh sample only; never a cached proof or headless authority."""
        return self._request(True)

    def begin_gate(self):
        """Create one effect-owner-thread gate, never armed after known loss."""
        fresh=self.checkpoint()
        if fresh is None:return None
        gate=SourceHandoffGate(fresh)
        with self._lock:
            if self._loss is not None or self._gate is not None:return None
            self._gate=gate
        return gate

    def close(self):
        """Invalidate and ask owner to close. False means owner cleanup unknown."""
        self.latch_loss(Loss.STOP_REQUESTED)
        worker=self._worker
        if worker is None:return True
        if worker is threading.current_thread():return False
        worker.join(_JOIN_MAX)
        with self._lock:
            return not worker.is_alive() and self._teardown_confirmed

    def __enter__(self):
        if not self.start():
            self.close()
            raise RuntimeError("owned fixture browser unavailable")
        return self

    def __exit__(self,*exc):
        self.close()

