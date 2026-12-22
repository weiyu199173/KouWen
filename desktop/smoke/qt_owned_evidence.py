"""Bounded, opt-in evidence for the dedicated two-window read-only QA."""
from time import monotonic_ns


class OwnedPreviewEvidence:
    """Observe actual local projections, never infer an unobserved transition.

    Call only from the owned Qt windows' GUI thread. No I/O or authority.
    """
    def __init__(self, *, voice_requested, clock=monotonic_ns):
        self._voice_requested = voice_requested is True
        self._clock = clock
        self._start = None
        self._milestones = {}
        self._baseline_a = None
        self._seen_voice = 0

    def _mark(self, name):
        if name in self._milestones:
            return
        now = self._clock()
        if self._start is None:
            self._start = now
        self._milestones[name] = max(0, (now-self._start)//1_000_000)

    def _cancel_observed(self, timeline):
        # Ordinary typed events only: no PCM, words or user/device metadata.
        if (not self._voice_requested or "voice-cancel-cue" in self._milestones
                or "a-stop-acknowledged" in self._milestones or "a-scope-absent" in self._milestones):
            return
        fence, head = timeline.order_cursor()
        if head <= self._seen_voice:
            return
        # Require the current voice fence. Replays of old terminal revisions
        # may be logged, but must never be counted as a new observed change.
        previous, self._seen_voice = self._seen_voice, head
        if fence <= previous:
            return
        events = timeline.snapshot()["events"]
        if (timeline.order_cursor()[0] == fence
                and any(event["seq"] == fence and event["source"] == "voice"
                        and event["kind"] == "decoded" and event["orderCue"] == "cancel"
                        for event in events)):
            self._mark("voice-cancel-cue")

    def observe(self, state, timeline):
        scope = state.get("orderPreviewScope")
        preview = state.get("orderPreview")
        candidate, revision = None, None
        if (type(preview) is dict and preview.get("source") == "owned_qt_fixture"
                and preview.get("reason") == "confirmed_owned_read"
                and type(scope) is int and scope > 0 and type(preview.get("revision")) is int
                and preview["revision"] > 0):
            candidate, revision = preview.get("candidateId"), preview["revision"]

        if self._baseline_a is None:
            if candidate == "QA-ATLAS-01":
                self._baseline_a = scope, revision
                self._seen_voice = timeline.order_cursor()[1]
                self._mark("qa-atlas-01-visible")
            return

        scope_a, revision_a = self._baseline_a
        if scope == scope_a:
            self._cancel_observed(timeline)
        if "orderPreviewScope" in state and scope is None:
            self._mark("a-scope-absent")
        if "a-scope-absent" not in self._milestones:
            return
        if candidate == "QA-ATLAS-01" and (scope == scope_a or revision <= revision_a):
            self._mark("retired-a-reappeared")
        if candidate == "QA-SEEDS-01" and scope > scope_a and revision > revision_a:
            self._mark("qa-seeds-01-new-source-visible")

    def stop_receipt(self, scope, receipt):
        # Only the actual local Stop result may establish a manual revocation.
        # Timer expiry, focus loss and a competing scope can only show absence.
        if (self._baseline_a is not None and "a-scope-absent" not in self._milestones
                and type(scope) is int and scope == self._baseline_a[0]
                and type(receipt) is dict and not receipt):
            self._mark("a-stop-acknowledged")

    def report(self):
        required = ["qa-atlas-01-visible"]
        if self._voice_requested:
            required.append("voice-cancel-cue")
        required += ["a-stop-acknowledged", "a-scope-absent", "qa-seeds-01-new-source-visible"]
        missing = [item for item in required if item not in self._milestones]
        stale = "retired-a-reappeared" in self._milestones
        return {"kind":"owned-qt-read-only-sequence", "voiceRequested":self._voice_requested,
                "readOnlySequenceObserved":not missing and not stale,
                "nativeReleaseQualified":False, "effectsEnabled":False,
                "missing":missing, "retiredAReappeared":stale,
                "observed":[{"kind":kind,"elapsedMs":at} for kind,at in self._milestones.items()]}
