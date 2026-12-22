"""Private loopback browser fixture for one review-only dictation; never a release voice entry."""
from dataclasses import dataclass, field
import hmac
import re
import secrets
import threading
import time
import unicodedata

from .controller import VoiceController

LEASE_SECONDS = 1.2
DRAFT_SECONDS = 20.0
_ID = re.compile(r"[0-9a-f]{32}")
_MAX_GENERATION = 2**31 - 1
def _id(value):
    return type(value) is str and _ID.fullmatch(value) is not None


@dataclass(frozen=True, slots=True)
class DictationPanelFixture:
    # In-process test code supplies a synthetic Capture and local fake decoder.
    # Never constructed from content, a URL, a shell switch or an app setting.
    synthetic_capture: object = field(repr=False)
    synthetic_decode: object = field(repr=False)

    def __post_init__(self):
        if not all(callable(x) for x in (self.synthetic_capture, self.synthetic_decode)):
            raise TypeError("The trusted engineering fixture requires a synthetic capture and decoder.")


class DictationPanel:
    def __init__(self, fixture):
        if type(fixture) is not DictationPanelFixture:
            raise TypeError("No real-device or arbitrary dictation transport.")
        self.__ticket = secrets.token_urlsafe(32)
        self._ops, self._state = threading.RLock(), threading.Lock()
        self._owner, self._generation, self._live = None, 0, False
        self._grant, self._grant_until, self._until = None, 0.0, 0.0
        self._attempt, self._draft, self._taken, self._draft_until = None, None, None, 0.0
        self._timer, self._spent, self._closed = None, False, False
        def no_passive(*_):
            raise AssertionError("No passive voice in the single-panel synthetic fixture.")
        self._controller = VoiceController(no_passive, fixture.synthetic_decode, no_passive, no_passive,
                                           start_dictation_capture=fixture.synthetic_capture,
                                           deliver_dictation=self._publish)

    def url_for_test(self, origin, local_key):
        # Returned only to the trusted in-process harness. Never logged/stored/served as state.
        return f"{origin}/#{local_key}.{self.__ticket}"

    def authorized(self, ticket):
        return (type(ticket) is str and len(ticket) == 43 and ticket.isascii()
                and hmac.compare_digest(self.__ticket, ticket))

    def _clear_locked(self):
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None
        stop = self._attempt is not None
        self._live, self._grant, self._attempt, self._draft, self._taken = False, None, None, None, None
        return stop

    def _revoke(self):
        with self._state:
            stop = self._clear_locked()
        if stop:
            self._controller.mute()

    def revoke(self, *, closing=False):
        with self._ops:
            self._closed |= closing
            self._revoke()

    def _expired_locked(self, now):
        return self._live and (now >= self._until or self._draft is not None and now >= self._draft_until)

    def _arm_timer_locked(self):
        if self._timer is not None:
            self._timer.cancel()
        due = min(self._until, self._draft_until) if self._draft is not None else self._until
        timer = self._timer = threading.Timer(max(0.0, due - time.monotonic()), self._expire)
        timer.daemon = True
        timer.start()

    def _expire(self):
        with self._ops:
            # Even a timer already dispatched when canceled cannot kill a newer lease.
            with self._state:
                if not self._expired_locked(time.monotonic()):
                    return
            self._revoke()

    def _publish(self, text, permit):
        if (type(text) is not str or not 0 < len(text.encode("utf-16-le", errors="surrogatepass")) <= 4000
                or not text.strip() or any(unicodedata.category(c) in {"Cc", "Cf", "Cs", "Zl", "Zp"} for c in text)):
            return False
        # Separate from Host.lock. The controller calls its sink without its
        # own lock; its one-use permit is checked immediately before storing.
        with self._state:
            now = time.monotonic()
            if not self._live or self._expired_locked(now) or self._attempt is None or self._draft is not None:
                return False
            if not permit():
                return False
            self._draft = {"id": secrets.token_hex(16), "attempt": self._attempt, "text": text}
            self._draft_until = now + DRAFT_SECONDS
            return True

    def handle(self, body, *, admitted):
        op, page, generation = body.get("op"), body.get("page"), body.get("generation")
        fields = {"op", "page", "generation"}
        additions = {"status": set(), "revoke": set(), "start": {"grant", "attempt"},
                     "take": {"attempt", "draftId"}}
        if (type(op) is not str or op not in additions or set(body) != fields | additions[op]
                or not _id(page) or type(generation) is not int or not 1 <= generation <= _MAX_GENERATION):
            return False, {}
        with self._ops:
            if self._closed or (self._owner is not None and self._owner != page):
                return False, {}
            if self._owner is None:
                if op != "status" or not admitted:
                    return False, {}
                self._owner = page  # one document per injected instance; no handover/reload
            with self._state:
                expired = self._expired_locked(time.monotonic())
                advance = generation > self._generation
                if generation < self._generation:
                    return False, {}
            if expired or advance or not admitted or op == "revoke":
                self._revoke()
            if advance:
                with self._state:
                    self._generation, self._spent = generation, False
                    if admitted and op == "status":
                        self._live = True
                        self._until = time.monotonic() + LEASE_SECONDS
                        self._arm_timer_locked()
            if not admitted or op == "revoke":
                return op == "revoke", {}
            if op == "status":
                stage = self._controller.view()["stage"]
                with self._state:
                    now = time.monotonic()
                    expired = self._expired_locked(now)
                    if not expired:
                        grant = None
                        if self._live:
                            self._until = now + LEASE_SECONDS
                            if not self._spent and stage in {"off", "error"}:
                                if self._grant is None or now >= self._grant_until:
                                    self._grant = secrets.token_hex(16)
                                    self._grant_until = now + LEASE_SECONDS
                                grant = self._grant
                            if self._attempt:
                                self._arm_timer_locked()
                        return True, {"generation":generation, "lease":self._live, "stage":stage, "grant":grant,
                                      "attempt":self._attempt if self._live else None,
                                      "taken":self._taken if self._live else None,
                                      "draft":dict(self._draft) if self._live and self._draft else None}
                # A request waiting for the controller's state cannot revive
                # a lease that expired during the wait.
                self._revoke()
                return True, {"generation":generation, "lease":False, "stage":self._controller.view()["stage"]}
            if op == "start":
                grant, attempt = body["grant"], body["attempt"]
                with self._state:
                    if (not self._live or self._expired_locked(time.monotonic()) or self._spent
                            or not _id(grant) or grant != self._grant or time.monotonic() >= self._grant_until
                            or not _id(attempt)):
                        return False, {}
                    self._attempt, self._spent, self._grant = attempt, True, None
                    self._arm_timer_locked()
                if self._controller.start_dictation():
                    return True, {"attempt":attempt}
                self._revoke()
                return False, {}
            with self._state:
                if (not self._live or self._expired_locked(time.monotonic()) or self._draft is None
                        or body["attempt"] != self._attempt or body["draftId"] != self._draft["id"]):
                    return False, {}
                consumed = self._draft["id"]
                self._draft, self._taken = None, consumed
                return True, {"draftId":consumed}
