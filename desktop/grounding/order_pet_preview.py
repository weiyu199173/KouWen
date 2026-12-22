"""Bounded in-memory read-only handoff for the built-in fictional order list."""
from hmac import compare_digest
import re
from secrets import token_urlsafe
from time import monotonic
from threading import Event

from desktop.grounding.order_demo import match_demo

_ORDER_IDS = {1: "A-017", 2: "B-025", 3: "C-031", 4: "D-048", 5: "E-052", 6: "F-063"}
_NATIVE_FIXTURE_IDS = {
    ("atlas","atlas-lake"): "QA-ATLAS-01", ("atlas","atlas-bridge"): "QA-ATLAS-02",
    ("seeds","seeds-salt"): "QA-SEEDS-01", ("seeds","seeds-moss"): "QA-SEEDS-02",
}
_TICKET = re.compile(r"[A-Za-z0-9_-]{43}")
_LEASE_MS = 30_000
_PROPOSAL_MS = 800
_VIEW_MS = 1_200
_DRAFT_MS = 12_000


class OwnedNativePreviewSource:
    """One trusted local fixture lifetime; never constructed from web input."""
    def __init__(self):
        self._lost = Event()

    def revoke(self):
        # May run under a native witness lock; never calls back into Host or Qt.
        self._lost.set()

    @property
    def live(self):
        return not self._lost.is_set()


class OrderPetPreview:
    """Caller serializes all calls under Host.lock. Only one publisher at a time."""

    def __init__(self, clock=monotonic):
        self._clock = clock
        self._revision = 0
        self._scope = 0
        self._voice_fence = 0
        self._draft_seen_revision = 0
        self.revoke()

    def revoke(self):
        self._discard_draft()
        self._end_preview()

    def _discard_draft(self):
        self._draft = self._draft_taken = None

    def _end_preview(self):
        self._owner = self._native = None
        self._until = 0
        self._seq = 0
        self._proposal = self._visible = None
        self._visible_voice = None

    def _live(self, now):
        if (self._owner is not None and now < self._until
                or self._native is not None and self._native.live and now < self._until):
            return True
        if self._owner is not None or self._native is not None:
            self._end_preview()
        return False

    def active_scope(self):
        return self._scope if self._live(self._clock()) else None

    def _sync_voice(self, fence):
        if fence > self._voice_fence:
            self._voice_fence = fence
            # Preserve ownership and sequence. A late request must not clear B
            # or reopen a revoked publisher; only its evidence was superseded.
            self._proposal = self._visible = None
            self._discard_draft()

    def projection(self, voice_fence=0):
        """Return scope and candidate from the same lifetime/time observation."""
        self._sync_voice(voice_fence)
        now = self._clock()
        if not self._live(now):
            return None, None
        scope = self._scope
        if self._visible is None:
            return scope, None
        candidate, revision, until = self._visible
        remaining = int((until - now) * 1000)
        if remaining <= 0:
            self._visible = None
            return scope, None
        source, reason = ("owned_qt_fixture", "confirmed_owned_read") if self._native is not None else (
            "builtin_order_demo", "single_demo_row")
        return scope, {"candidateId": candidate, "reason": reason, "source": source,
                       "revision": revision, "remainingMs": min(remaining, _VIEW_MS)}

    def snapshot(self, voice_fence=0):
        return self.projection(voice_fence)[1]

    def prepare_native(self, source, dataset, row, read_fence, voice_fence):
        self._sync_voice(voice_fence)
        if type(read_fence) is not int or read_fence != self._voice_fence:
            return None
        # Only after the GUI's explicit read gesture and native pre-check.
        if type(source) is not OwnedNativePreviewSource or not source.live:
            return None
        if type(dataset) is not str or type(row) is not str:
            return None
        candidate = _NATIVE_FIXTURE_IDS.get((dataset,row))
        if candidate is None:
            return None
        now = self._clock()
        if self._live(now):
            if self._native is not source:
                return None
        else:
            self._native = source
            self._scope += 1
        self._until = now + _LEASE_MS / 1000
        ticket = object()
        self._proposal = ticket, candidate, now + _PROPOSAL_MS / 1000
        self._visible = None
        return ticket

    def commit_native(self, source, ticket, voice_fence):
        self._sync_voice(voice_fence)
        now = self._clock()
        if (not self._live(now) or self._native is not source or self._native is None
                or self._proposal is None or self._proposal[0] is not ticket):
            return False
        _,candidate,deadline = self._proposal
        self._proposal = None
        if now >= deadline:
            return False
        self._discard_draft()
        self._revision += 1
        self._visible = candidate,self._revision,now + _VIEW_MS / 1000
        return True

    def owns(self, lease):
        return (self._live(self._clock()) and self._owner is not None and type(lease) is str and _TICKET.fullmatch(lease)
                and compare_digest(lease, self._owner))

    def planner_evidence(self, voice_head):
        view = self.snapshot(voice_head)
        if view is not None and view["source"] == "builtin_order_demo":
            return self._scope, view["revision"], view["candidateId"], voice_head, self._visible[2]
        return None

    def _draft_view(self, offer, now):
        if offer is None:
            return None
        key, candidate, deadline = offer
        left = int((deadline - now) * 1000)
        if left < 1:
            return None
        return {"id": key, "candidateId": candidate, "remainingMs": min(left, _DRAFT_MS)}

    def draft_snapshot(self, voice_fence):
        self._sync_voice(voice_fence)
        now = self._clock()
        taken = self._draft_view(self._draft_taken, now)
        return self._draft_view(self._draft, now), taken["id"] if taken else None

    def draft_command(self, data, voice_cursor):
        """Transfer only a manually copied, historical built-in ID; no task authority."""
        fence, head = voice_cursor
        self._sync_voice(fence)
        kind = data["kind"]
        now = self._clock()
        if kind == "draft_stage":
            if set(data) != {"kind", "lease", "revision", "candidateId", "seenSeq"} or any(
                    type(data[key]) is not int or not 0 <= data[key] < 2**53 for key in ("revision", "seenSeq")):
                raise ValueError("invalid draft source request")
            _, view = self.projection(fence)
            if (not self.owns(data["lease"]) or view is None or view["source"] != "builtin_order_demo"
                    or data["seenSeq"] < fence or data["seenSeq"] > head or data["revision"] != view["revision"]
                    or data["candidateId"] != view["candidateId"] or data["revision"] <= self._draft_seen_revision):
                return None
            self._draft_seen_revision = data["revision"]
            self._draft_taken = None
            self._draft = (token_urlsafe(32), view["candidateId"], now + _DRAFT_MS / 1000)
            return {"candidateId": view["candidateId"], "revision": view["revision"]}
        if (kind not in ("draft_take", "draft_proof", "draft_discard") or set(data) != {"kind", "id"}
                or type(data["id"]) is not str or not _TICKET.fullmatch(data["id"])):
            raise ValueError("invalid draft id")
        index = self._draft_taken if kind == "draft_proof" else self._draft
        candidate = self._draft_view(index, now)
        if kind == "draft_discard" and candidate is None:
            candidate = self._draft_view(self._draft_taken, now)
        if candidate is None or not compare_digest(candidate["id"], data["id"]):
            return None
        if kind == "draft_take":
            self._draft_taken, self._draft = self._draft, None
        elif kind == "draft_discard":
            self._discard_draft()
            return {}
        return candidate

    def handle(self, data, voice_cursor=(0, 0)):
        fence, head = voice_cursor
        self._sync_voice(fence)
        if type(data) is not dict:
            raise ValueError("invalid request")
        kind = data.get("kind")
        now = self._clock()
        alive = self._live(now)
        if kind == "open" and set(data) == {"kind"}:
            if alive:
                return None  # No takeover by a second observer.
            self._owner = token_urlsafe(32)
            self._scope += 1
            self._until = now + _LEASE_MS / 1000
            return {"lease": self._owner, "leaseMs": _LEASE_MS, "scope": self._scope}
        if kind == "stop":
            # The scoped Stop revokes only the visible synchronization, never
            # a replacement page or a native task. Scope is not a capability.
            scope = data.get("scope")
            if set(data) != {"kind", "scope"} or type(scope) is not int or not 0 < scope < 2**53:
                raise ValueError("invalid scope")
            if not alive or scope != self._scope:
                return None
            self.revoke()
            return {}
        expected = {"kind", "lease"} if kind == "close" else {"kind", "lease", "seq"}
        if kind == "close" and data.get("discardDraft") is True:
            expected.add("discardDraft")
        if kind == "prepare":
            expected.add("sample")
        elif kind == "commit":
            expected.add("proposal")
        elif kind not in ("clear", "close"):
            raise ValueError("invalid request")
        if kind in ("prepare", "commit") and "seenSeq" in data:
            expected.add("seenSeq")
        lease = data.get("lease")
        if set(data) != expected or type(lease) is not str or not _TICKET.fullmatch(lease):
            raise ValueError("invalid request")
        if not alive or self._owner is None or not compare_digest(lease, self._owner):
            return None
        if kind == "close":
            if data.get("discardDraft") is True:
                self._discard_draft()
            self._end_preview()
            return {}
        seq = data["seq"]
        if type(seq) is not int or not 0 < seq < 2**53:
            raise ValueError("invalid sequence")
        if kind in ("prepare", "commit"):
            seen = data.get("seenSeq", 0)  # Old clients work only before the first voice fence.
            if type(seen) is not int or not 0 <= seen < 2**53:
                raise ValueError("invalid timeline cursor")
            if not self._voice_fence <= seen <= head:
                return None  # Reject before advancing publisher seq or removing a newer result.
        if kind == "commit":
            proof = data["proposal"]
            if type(proof) is not str or not _TICKET.fullmatch(proof):
                raise ValueError("invalid proposal")
            pending = self._proposal
            if (seq != self._seq or pending is None or now >= pending[2]
                    or not compare_digest(proof, pending[0])):
                return None
            self._proposal = None  # At most once; never extend an existing preview on replay.
            self._discard_draft() # A different accepted selection supersedes any unclaimed text.
            self._revision += 1
            self._visible = pending[1], self._revision, now + _VIEW_MS / 1000
            # The owner can now tie a later read-only plan to its own accepted
            # source, not another snapshot or a request still in transit.
            return {"revision": self._revision}
        if seq <= self._seq:
            return None
        self._seq = seq
        self._proposal = self._visible = None
        if kind == "clear":
            return {}
        result = match_demo(data["sample"])
        self._until = now + _LEASE_MS / 1000
        ids = result["ids"]
        candidate = _ORDER_IDS.get(ids[0]) if len(ids) == 1 else None
        proof = token_urlsafe(32) if candidate else None
        if proof:
            self._proposal = proof, candidate, now + _PROPOSAL_MS / 1000
        return {**result, "proposal": proof, "leaseMs": _LEASE_MS}
