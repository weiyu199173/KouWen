"""Only the repository-owned optical table, observed by actual Chromium.

A scope here is rendered DOM plus a trusted selection event on a synthetic QA
page. It is NOT an OS foreground witness and cannot control another site or the
product's default desktop. Values are always read from the visible DOM.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import queue
import threading
import time

from ..execution.workflow_browser import ObserverUnavailable, OwnedFixtureBrowser

_KEYS = {"镜湖": "atlas-lake", "星桥": "atlas-bridge"}
_LABELS = {ident: key for key, ident in _KEYS.items()}
_SELECT_INSTALL = r"""
() => {
  if (window.top !== window || document.readyState !== 'complete' ||
      Object.hasOwn(window,'__xkAtlasUserSelection')) return false;
  const root = document.querySelector('body > main > table > tbody');
  if (!root) return false;
  let serial = 0, chosen = null;
  document.addEventListener('click', (event) => {
    if (!event.isTrusted || event.button !== 0 || event.ctrlKey || event.metaKey ||
        event.altKey || event.shiftKey) return;
    const r = event.target?.closest?.('tr');
    if (!r || r.parentElement !== root) return;
    const h = r.firstElementChild;
    if (!h || h.tagName !== 'TH' || h.getAttribute('scope') !== 'row' ||
        !h.getClientRects().length || !['镜湖','星桥'].includes(h.innerText)) return;
    chosen = h.innerText;
    serial += 1;
    try {
      const highlight = document.createRange();
      highlight.selectNodeContents(r);
      const s = window.getSelection();
      s.removeAllRanges();
      s.addRange(highlight);
    } catch (_) {
      chosen = null;
    }
  }, true);
  Object.defineProperty(window,'__xkAtlasUserSelection',
      {value:() => ({chosen,serial}), writable:false,configurable:false});
  return true;
}
"""
_SELECTED = "() => window.__xkAtlasUserSelection()"
_FIRST_READY = r"""
({url, nonce}) => {
  if (location.href!==url || window.top!==window ||
      document.querySelector('meta[name="xk-fixture-instance"]')?.content!==nonce ||
      typeof window.__xkAtlasUserSelection!=='function') return 'scope';
  if(document.readyState!=='complete'||document.visibilityState!=='visible') return 'document';
  const state=window.__xkAtlasUserSelection();
  return state?.serial===0&&state.chosen===null?'ready':'selection';
}
"""


@dataclass(frozen=True, slots=True)
class Selected:
    row: str
    generation: int
    revision: str = field(repr=False)
    body: str = field(repr=False)


@dataclass(frozen=True, slots=True)
class Lease:
    source: Selected
    expires: float


class _SelectedBrowser(OwnedFixtureBrowser):
    def __init__(self, chromium, *, headless):
        super().__init__("atlas", chromium=chromium, headless=headless)
        try:
            if self._page.evaluate(_SELECT_INSTALL) is not True:
                raise ObserverUnavailable("selection recorder unavailable")
        except Exception:
            self.close()
            raise

    def snapshot(self):
        self._assert_owner()
        if self._bad or self._closed:
            return None
        a = self._page.evaluate(_SELECTED)
        label, generation = a.get("chosen"), a.get("serial")
        if label not in _KEYS or type(generation) is not int or generation < 1:
            return None
        row = _KEYS[label]
        proof = self.read_dom(self.scope, row)
        if proof is None or self._page.evaluate(_SELECTED) != a or self._bad:
            self._revoke()
            return None
        return Selected(row, generation, proof.revision, proof.body)

    def click_fixture(self, row):
        """Local engineering driver only: point at one of the two rendered rows."""
        self._assert_owner()
        self._page.get_by_role("rowheader", name=_LABELS[row], exact=True).click(timeout=1000)
        return self.snapshot()

    def click_first_fixture(self, row, deadline):
        """QA entry only; wait for actionability without sending a click."""
        self._assert_owner()
        def reject(stage):
            print("ORB_QA_INITIAL_SOURCE_" + stage, flush=True)
            self._revoke()
            return None
        def readiness():
            if not self._current(self.scope,row):
                return "scope"
            return self._page.evaluate(_FIRST_READY, {"url":self.scope.url,"nonce":self._nonce})
        status = readiness()
        if status != "ready":
            return reject({"scope":"SCOPE_UNPROVEN","document":"DOCUMENT_NOT_VISIBLE",
                           "selection":"INITIAL_SEQUENCE_NOT_ZERO"}.get(status,"READINESS_UNKNOWN"))
        loc = self._page.get_by_role("rowheader",name=_LABELS[row],exact=True)
        if loc.count()!=1:
            return reject("TARGET_NOT_UNIQUE")
        try:
            budget = int((deadline-time.monotonic())*1000)-1300
            if budget<100:
                return reject("TRIAL_BUDGET_EXPIRED")
            loc.click(trial=True,timeout=min(1800,budget))
        except Exception:
            return reject("ACTIONABILITY_TRIAL_NO_CLICK")
        if readiness()!="ready" or time.monotonic()+1.05>=deadline:
            return reject("SCOPE_OR_BUDGET_CHANGED_NO_CLICK")
        try:
            loc.click(timeout=1000)
        except Exception:
            # This click may already have been delivered. Never repeat it.
            return reject("SINGLE_CLICK_DELIVERY_UNCONFIRMED")
        result = self.snapshot()
        if type(result) is not Selected or result.row!=row or result.generation!=1:
            return reject("SINGLE_CLICK_LIVE_READBACK_UNPROVEN")
        print("ORB_QA_INITIAL_SOURCE_SINGLE_TRUSTED_SELECTION",flush=True)
        return result

    def change_fixture_version(self):
        """Known destructive QA intervention, never a source reader or product API."""
        self._assert_owner()
        self._page.evaluate("""() => {
          const a=document.querySelector('body > main > table > tbody > tr > td:last-child');
          if(!a || a.innerText!=='12.50 秒') return false;
          a.textContent='12.51 秒';
          return true;
        }""")
        return self.snapshot() is None and self._bad

    def test_untrusted_click(self):
        """Negative QA only: page-dispatched event cannot mint a selection."""
        self._assert_owner()
        self._page.evaluate("() => document.querySelector('tbody th').click()")
        return self.snapshot()


@dataclass(slots=True)
class _Request:
    kind: str
    deadline: float
    done: threading.Event = field(default_factory=threading.Event)
    value: object = None


class AtlasOwner:
    """One Playwright owner; lock serializes selection lease invalidation.

    Any overt scope loss, deadline or missed fresh observation burns this
    lease permanently. Re-selecting the same bytes cannot reopen it. Latching
    is atomic within this owner, not across browser and another OS process.
    """
    def __init__(self, chromium: Path, *, headless=False, ttl=18.0):
        if not (type(headless) is bool and isinstance(chromium, Path) and
                chromium.is_absolute() and chromium.is_file() and 0 < ttl <= 30):
            raise ValueError("trusted Chromium and bounded QA lease required")
        self._chromium, self._headless, self._ttl = chromium, headless, ttl
        self._lock = threading.Lock()
        self._requests = queue.Queue(maxsize=1)
        self._ready = threading.Event()
        self._closing = threading.Event()
        self._loss = threading.Event()
        self._lease = None
        self._booted = False
        self._closed_cleanly = False
        self._thread = threading.Thread(target=self._serve, name="qa-live-optical-source", daemon=True)

    def start(self):
        self._thread.start()
        if not self._ready.wait(24):
            print("ORB_QA_OWNED_SOURCE_BOOT_WAIT_TIMEOUT", flush=True)
            self.lose()
            return False
        if not self._booted:
            self.lose()
            return False
        return True

    def lose(self):
        with self._lock:
            self._loss.set()

    def _match(self, current, lease):
        with self._lock:
            if lease is not self._lease or self._loss.is_set() or self._closing.is_set():
                return False
            if lease.expires <= time.monotonic() or current != lease.source:
                self._loss.set()
                return False
            return True

    def _respond(self, req, browser):
        if req.deadline <= time.monotonic() or self._closing.is_set():
            self.lose()
            return
        if req.kind == "read":
            value = browser.snapshot()
        elif req.kind in _LABELS:
            value = browser.click_fixture(req.kind)
        elif req.kind in ("first-atlas-lake","first-atlas-bridge"):
            with self._lock:
                still_initial = self._lease is None and not self._loss.is_set()
            value = browser.click_first_fixture(req.kind[6:],req.deadline) if still_initial else None
        elif req.kind == "version":
            value = browser.change_fixture_version()
        elif req.kind == "untrusted-click":
            value = browser.test_untrusted_click()
        else:
            self.lose()
            return
        with self._lock:
            held = self._lease
        if held is not None:
            # Any mutation or explicit reselection intervening in a lease is
            # irreversible for that old lease, even if the same row returns.
            self._match(value if type(value) is Selected else None, held)
        if req.deadline <= time.monotonic():
            self.lose()
            return
        req.value = value
        req.done.set()

    def _serve(self):
        browser = None
        try:
            browser = _SelectedBrowser(self._chromium, headless=self._headless)
            self._booted = True
            self._ready.set()
            while not self._closing.is_set():
                try:
                    req = self._requests.get(timeout=.075)
                except queue.Empty:
                    with self._lock:
                        existing = self._lease if not self._loss.is_set() else None
                    if existing is not None:
                        self._match(browser.snapshot(), existing)
                    continue
                try:
                    self._respond(req, browser)
                except Exception:
                    self.lose()
                    req.done.set()
        except ObserverUnavailable:
            print("ORB_QA_OWNED_SOURCE_BOOT_UNAVAILABLE", flush=True)
            self.lose()
        except Exception:
            print("ORB_QA_OWNED_SOURCE_SELECTION_UNAVAILABLE", flush=True)
            self.lose()
        finally:
            self._ready.set()
            if browser is not None:
                try:
                    browser.close()
                except Exception:
                    pass
                else:
                    self._closed_cleanly = True

    def _ask(self, kind, seconds=.6):
        if self._closing.is_set() or not self._booted:
            return None
        req = _Request(kind, time.monotonic()+seconds)
        try:
            self._requests.put_nowait(req)
        except queue.Full:
            self.lose()
            return None
        if not req.done.wait(seconds) or req.deadline <= time.monotonic():
            self.lose()
            return None
        return req.value

    def read(self):
        v = self._ask("read")
        return v if type(v) is Selected else None

    def click(self, row):
        if row not in _LABELS:
            return None
        v = self._ask(row, 1.4)
        return v if type(v) is Selected else None

    def click_first(self, row):
        if row not in _LABELS:
            return None
        selected = self._ask("first-"+row,3.5)
        return selected if type(selected) is Selected else None

    def freeze(self):
        source = self.read()
        if source is None:
            return None
        with self._lock:
            if self._lease is not None or self._loss.is_set() or self._closing.is_set():
                return None
            self._lease = Lease(source, time.monotonic()+self._ttl)
            return self._lease

    def current(self, lease):
        if type(lease) is not Lease:
            return False
        with self._lock:
            if lease is not self._lease or self._loss.is_set():
                return False
        return self._match(self.read(), lease)

    def mutate_for_negative(self):
        return self._ask("version") is True

    def synthetic_click_for_negative(self):
        return self._ask("untrusted-click") is not None

    def close(self):
        self.lose()
        self._closing.set()
        self._thread.join(4)
        return not self._thread.is_alive() and self._closed_cleanly
