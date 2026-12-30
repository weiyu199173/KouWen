"""One existing owner ring, one image handoff, retained-frame revalidation."""
from threading import Event, Lock
from .unified_route import Authority, Binding
from .verified_readback import VerifiedReadback, matches_frame, retained

class FrameLease:
    """Owner supplies live authority, actual ring, and target witness.

    take() is one-shot and may use the latest frame, or an independently
    verified readback frame still retained and current. A C proposal uses
    original_for_owner() to revalidate that exact observed Frame; a later
    heartbeat alone does not revoke it. No remapping/relabeling. Stop cancels
    without waiting on a target witness. The original native input lease and
    last-post boundary remain authoritative.
    """
    def __init__(self, binding: Binding, *, ring, mailbox, authority, now_ns,
                 clock_ref, max_age_ns, target_current, readback=None, scroll_witness_factory=None,c2_witness_factory=None,c3_witness_factory=None,presentation_target=None,presentation_pin=None,c3_source_pin=None,c3_source_current=None):
        if type(binding) is not Binding or binding.frame_identity is None:
            raise ValueError("bound frame required")
        if readback is not None and type(readback) is not VerifiedReadback:
            raise ValueError("trusted owner evidence required")
        if type(max_age_ns) is not int or max_age_ns <= 0:
            raise ValueError("valid owner age required")
        self.binding = binding
        self._ring, self._mailbox = ring, mailbox
        self._authority, self._now = authority, now_ns
        self._clock, self._age, self._target = clock_ref, max_age_ns, target_current
        if scroll_witness_factory is not None and (not callable(scroll_witness_factory) or readback is not None):
            raise ValueError("exact fresh scroll witness factory required")
        if c2_witness_factory is not None and (not callable(c2_witness_factory) or readback is not None
                or scroll_witness_factory is not None):
            raise ValueError("exact fresh C2 pointer witness required")
        if c3_witness_factory is not None and (not callable(c3_witness_factory) or readback is not None
                or scroll_witness_factory is not None or c2_witness_factory is not None):
            raise ValueError("exact fresh C3 action witness required")
        if presentation_target is not None and (not callable(presentation_target) or readback is not None):
            raise ValueError("exact independent display presentation witness required")
        self._presentation_target=presentation_target
        self._presentation_pin_factory=presentation_pin
        self._presentation_release=None
        if c3_source_pin is not None and (c3_witness_factory is None or not callable(c3_source_pin) or not callable(c3_source_current)):
            raise ValueError("exact C3 retained source callbacks required")
        self._c3_source_pin=c3_source_pin;self._c3_source_current=c3_source_current;self._c3_unpin=None
        self._c3_factory=c3_witness_factory
        self._c2_factory=c2_witness_factory
        self._c2_command=None
        self._readback = readback
        self._scroll_factory=scroll_witness_factory
        self._scroll_command=None
        self._attempt, self._cancelled = Lock(), Event()
        self._original = None
        # Fixed local diagnostic only; never stores media, IDs, or coordinates.
        self.last_issue = None

    def cancel(self):
        self._cancelled.set()
        if self._presentation_release is not None:self._presentation_release()
        if callable(self._c3_unpin):
            try:self._c3_unpin()
            except Exception:pass
            self._c3_unpin=None

    def _allowed(self, *, input=False):
        a = self._authority()
        return (type(a) is Authority and a.binding == self.binding
                and a.image_allowed and a.model_allowed
                and (not input or (a.computer_allowed and a.input_allowed))
                and not self._cancelled.is_set())

    def _reject(self, reason):
        self.last_issue = reason
        return False

    def _current(self, frame, *, input=False, initial=False, presentation=False):
        self.last_issue = None
        try:
            ident = self.binding.frame_identity
            latest = self._mailbox.latest
            newest = self._ring.newest()
            if not self._allowed(input=input):
                return self._reject("authority")
            if not matches_frame(frame, ident):
                return self._reject("original_mismatch")
            pinned=presentation and not initial and not input and self._presentation_release is not None
            if not pinned and not retained(self._ring, frame):
                return self._reject("ring_evicted")
            if not matches_frame(newest, latest):
                return self._reject("latest_mismatch")
            # A dynamic C3 model reading may use its exact retained signed
            # reservation even if a fresh heartbeat arrived before the
            # one-shot handoff. Its actual dynamic witness below still
            # proves continuous same scope/mapping and current age.
            if initial and self._c3_factory is None and self._readback is None and (latest != ident or newest is not frame):
                return self._reject("initial_stale")
            if self._readback is not None and not self._readback.admits_frame(
                    self.binding, frame, self._ring):
                return self._reject("readback")
            now = self._now()
            if type(now) is not int or now < 0 or now >= self.binding.deadline_ns:
                return self._reject("deadline")
            # Only the separately negotiated display-only A renderer may
            # retain an observed source up to 8s. Latest signed observation,
            # original ring identity, target mapping and all physical/model
            # paths keep their existing freshness limits.
            age=8_000_000_000 if presentation and not input and not initial else self._age
            extra={"max_proposal_age_ns":age} if presentation else {}
            if self._c3_source_current is not None:extra["pinned_source_current"]=self._c3_source_current
            # Independently pinned A source; physical ring remains unchanged.
            if pinned:
                if latest is None or latest.epoch!=ident.epoch or latest.mapping!=ident.mapping:
                    return self._reject("mapping_changed")
                if not 0<=now-ident.captured_ns<=age:return self._reject("proposal_expired")
                if not 0<=now-latest.captured_ns<=self._age:return self._reject("latest_expired")
                if self._presentation_target(ident,latest) is not True:return self._reject("target_unverified")
                check=None
            else:check = self._mailbox.validate_for_proposal(
                ident, now_ns=now, now_clock_ref=self._clock,
                max_age_ns=self._age,
                target_current=(self._presentation_target if presentation and self._presentation_target is not None
                                else self._target),**extra)
            if check is not None and not check.ok:
                if check.reason == "target_unverified" and ident.content_sha256 != latest.content_sha256:
                    return self._reject("content_changed")
                return self._reject(check.reason)
            if not self._allowed(input=input):
                return self._reject("authority")
            end = self._now()
            if type(end) is not int or not now <= end < self.binding.deadline_ns:
                return self._reject("deadline")
            if not 0 <= end - ident.captured_ns <= age:
                return self._reject("proposal_expired")
            if not 0 <= end - latest.captured_ns <= self._age:
                return self._reject("latest_expired")
            if (self._mailbox.latest is not latest or self._ring.newest() is not newest
                    or not matches_frame(frame, ident) or not matches_frame(newest, latest)
                    or (not pinned and not retained(self._ring, frame)) or self._cancelled.is_set()):
                return self._reject("changed_during_witness")
            return True
        except Exception:
            return self._reject("other")

    def take(self):
        if not self._attempt.acquire(blocking=False):
            return None
        # This lock intentionally stays held for the entire one-use lifetime.
        if self._cancelled.is_set():
            return None
        ident = self.binding.frame_identity
        frames = self._ring.latest(16)
        found = [f for f in frames if f.seq == ident.frame_seq]
        if len(found) != 1 or not self._current(found[0], initial=True):
            return None
        self._original = found[0]
        if self._presentation_pin_factory is not None:
            self._presentation_release=self._presentation_pin_factory(self._original)
        if self._c3_source_pin is not None:
            # Best effort retention; the normal original Ring path remains
            # valid if no pin is available. No additional capture or grant.
            try:self._c3_unpin=self._c3_source_pin(self.binding,self._original)
            except Exception:pass
        return self._original.jpeg

    @property
    def scroll_target_bound(self):
        return self._scroll_command is not None

    def bind_scroll_target(self, frame, cmd):
        """One trusted trial-only point after the complete strict model result.

        The factory is supplied only by the original authenticated native
        owner for a fresh C1 request. No change to the model image, Binding,
        original pixel coordinate, permission, age, or ring/clock checks.
        """
        from .first_decision import trial_scroll_command
        if (self._scroll_factory is None or self._scroll_command is not None
                or frame is not self._original or not self._allowed(input=True)
                or not trial_scroll_command(cmd)):
            return False
        try:
            point=(cmd.args["x"],cmd.args["y"])
            if not (0<=point[0]<frame.width and 0<=point[1]<frame.height):return False
            witness=self._scroll_factory(self.binding,frame,point)
            if not callable(witness) or not self._allowed(input=True):return False
            self._scroll_command=(point[0],point[1],cmd.args["dx"],cmd.args["dy"],cmd.as_written,cmd.raw)
            self._target=witness
            return True
        except Exception:return False

    def scroll_target_matches(self, frame, cmd):
        """Final original parsed command must be the exact immutable point."""
        from .first_decision import trial_scroll_command
        return (self._scroll_command is not None and frame is self._original
                and trial_scroll_command(cmd)
                and self._scroll_command==(cmd.args["x"],cmd.args["y"],cmd.args["dx"],cmd.args["dy"],cmd.as_written,cmd.raw))

    def scroll_target_current(self, frame, cmd):
        return self.scroll_target_matches(frame,cmd) and self.original_for_owner() is frame

    @property
    def c2_target_bound(self):
        return self._c2_command is not None

    def bind_c2_target(self,frame,cmd):
        from .chained_trial import c2_command_allowed,c2_command_key,c3_command_allowed,c3_command_key
        c3=self._c3_factory is not None
        # The exact C3 native factory below is the capability authority;
        # it independently refuses window keyboard without its negotiated
        # positive native focus proof. C2 retains the old first-action shape.
        allowed=(lambda c,first=False:c3_command_allowed(c,first=first,window_keyboard=True)) if c3 else c2_command_allowed
        key=c3_command_key if c3 else c2_command_key
        if (not c3 and self._c2_factory is None or self._c2_command is not None or frame is not self._original
                or not self._allowed(input=True) or not allowed(cmd,first=True)):return False
        try:
            witness=(self._c3_factory(self.binding,frame,cmd) if c3
                     else self._c2_factory(self.binding,frame,(cmd.args["x"],cmd.args["y"])))
            if not callable(witness) or not self._allowed(input=True):return False
            self._c2_command=key(cmd)
            self._target=witness
            return True
        except Exception:return False

    def c2_target_current(self,frame,cmd):
        from .chained_trial import c2_command_key,c3_command_key
        key=c3_command_key if self._c3_factory is not None else c2_command_key
        return (self._c2_command is not None and frame is self._original
                and self._c2_command==key(cmd) and self.original_for_owner() is frame)

    def original_for_model(self):
        """Current exact image for authorized model recipient, not input grant."""
        frame = self._original
        return frame if frame is not None and self._current(frame) else None

    def original_for_presentation(self):
        """Same retained model image for C3 display-only native annotations.

        No input grant, no C target witness binding, and no permitted use of
        this accessor by a physical executor. The native batch independently
        checks the same current selected mapping and actual ink raster.
        """
        frame=self._original
        return frame if frame is not None and self._readback is None and self._current(frame,presentation=True) else None

    def original_for_owner(self):
        """Recheck after model latency and again at final input boundary."""
        frame = self._original
        if self._c3_factory is not None and self._c2_command is None:
            # Dynamic model observation is not native input permission.
            # The exact parsed C3 action must bind its own target first.
            self.last_issue = "owner_witness_missing"
            return None
        if frame is None:
            self.last_issue = "no_original"
            return None
        return frame if self._current(frame, input=True) else None
