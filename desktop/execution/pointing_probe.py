"""Opt-in owned-browser experiment. No native foreground proof, network or actions."""
from dataclasses import dataclass
from threading import Lock
from time import monotonic

from .workflow_browser import OwnedFixtureBrowser


# Install only when the test explicitly arms this document. Bind the pointer
# to the very node hit, not the name of a row found at decode time.
_ARM = r"""
() => {
  if (window.__xkPoint) return window.__xkPoint('arm');
  let active=false, point=null, serial=0;
  const reset=()=>{point=null;};
  for(const event of ['blur','scroll','resize','pagehide','visibilitychange'])
    window.addEventListener(event,reset,true);
  document.addEventListener('pointerleave',reset);
  document.addEventListener('pointermove',e=>{
    reset();
    if (!active || !e.isTrusted || e.pointerType!=='mouse' || !document.hasFocus() ||
        document.visibilityState!=='visible') return;
    const row=e.target.closest('main > table > tbody > tr, main > div > article');
    if (row) point={row,x:e.clientX,y:e.clientY,time:performance.now(),id:++serial};
  },true);
  Object.defineProperty(window,'__xkPoint',{value:op=>{
    if(op==='arm'||op==='off'){reset();active=op==='arm';return true;}
    if (!active || !point || !document.hasFocus() || document.visibilityState!=='visible' ||
        window.__xkOwnRecordGuard()!=='clean') return null;
    const {row,x,y,time,id}=point;
    if (!row.contains(document.elementFromPoint(x,y))) return null;
    const b=row.getBoundingClientRect();
    const bounds=[Math.max(0,b.left),Math.max(0,b.top),
                  Math.min(innerWidth,b.right),Math.min(innerHeight,b.bottom)];
    if(x<bounds[0]||y<bounds[1]||x>=bounds[2]||y>=bounds[3]) return null;
    return {key:row.firstElementChild.textContent,id,bounds,age:performance.now()-time};
  }});
  return window.__xkPoint('arm');
}"""


@dataclass(frozen=True, slots=True)
class Hit:
    row: str
    revision: str
    sample: int
    visible_css: tuple


class OwnedPointer:
    """On the Playwright owner thread only. Never promote DOM focus to OS focus."""

    def __init__(self, browser: OwnedFixtureBrowser):
        self._browser = browser
        self._scope = browser.scope

    def watch_owner_loss(self, listener):
        return self._browser._watch_loss(listener)

    def fixture_instance(self):
        """Only the current owned document's opaque identity, not OS foreground proof."""
        b = self._browser
        b._assert_owner()
        if b._current(self._scope, next(iter(b._keys))):
            return self._scope.window
        return None

    def arm(self):
        b = self._browser
        b._assert_owner()
        if not b._current(self._scope, next(iter(b._keys))):
            return False
        return b._page.evaluate(_ARM) is True

    def stop_observing(self):
        """Owner-thread stop, separate from thread-safe delivery revocation."""
        b = self._browser
        b._assert_owner()
        if b._current(self._scope, next(iter(b._keys))):
            b._page.evaluate("() => window.__xkPoint?.('off')")

    def read(self):
        b = self._browser
        b._assert_owner()
        if not b._current(self._scope, next(iter(b._keys))):
            return None
        def sample():
            return b._page.evaluate("() => window.__xkPoint?.('read')")
        first = sample()
        if not first:
            return None
        row = next((k for k,v in b._keys.items() if v == first["key"]), None)
        if not row:
            return None
        proof = b.read_dom(self._scope, row)
        if not proof or not proof.document_focus:
            return None
        last = sample()
        if (not last or not 0 <= last["age"] < 1500 or not b._current(self._scope,row)
                or any(first[k] != last[k] for k in ("id","key","bounds"))):
            return None
        return Hit(row, proof.revision, last["id"], tuple(last["bounds"]))


class LocalDeliveryProbe:
    """One outstanding ticket. Only the counter is a delivery, never a model call.

    Browser work stays outside the lock so revocation can win during a slow
    read. The counter increment is the commit point shared with revoke().
    """
    def __init__(self, clock=monotonic):
        self._clock = clock
        self._lock = Lock()
        self._generation = 0
        self._reader = self._pending = None
        self._count = 0
        self._granted_at = None
        self._attempt = 0

    @property
    def count(self):
        with self._lock:
            return self._count

    def revoke(self):
        """Revoke local delivery immediately, including queued work."""
        with self._lock:
            self._generation += 1
            self._reader = self._pending = self._granted_at = None

    def grant(self, reader, *, observe, share):
        with self._lock:
            self._generation += 1
            generation = self._generation
            self._reader = self._pending = self._granted_at = None
        if observe is not True or share is not True:
            return False
        try:
            armed = reader.arm()
        except Exception:
            return False
        if armed is not True:
            return False
        with self._lock:
            if generation != self._generation:
                return False
            self._granted_at = self._clock()
            self._reader = reader
            return True

    def _valid(self, generation, attempt, now):
        return (generation == self._generation and attempt == self._attempt
                and self._granted_at is not None and 0 <= now - self._granted_at < 30)

    def prepare(self):
        with self._lock:
            reader, generation = self._reader, self._generation
            self._pending = None
            self._attempt += 1
            attempt = self._attempt
            start = self._clock()
            if reader is None or not self._valid(generation, attempt, start):
                return None
        try:
            hit = reader.read()
        except Exception:
            return None
        with self._lock:
            now = self._clock()
            if (not self._valid(generation, attempt, now) or not isinstance(hit, Hit)
                    or not 0 <= now - start < 0.4):
                return None
            ticket = object()
            self._pending = ticket, generation, attempt, start, hit
            return ticket

    def deliver(self, ticket):
        with self._lock:
            if self._pending is None or self._pending[0] is not ticket:
                return False
            _, generation, attempt, start, hit = self._pending
            self._pending = None
            reader = self._reader
            now = self._clock()
            if not self._valid(generation, attempt, now) or not 0 <= now - start < 0.4:
                return False
        try:
            current = reader.read()
        except Exception:
            return False
        with self._lock:
            now = self._clock()
            if (not self._valid(generation, attempt, now) or current != hit
                    or not 0 <= now - start < 0.4):
                return False
            self._count += 1
            return True
