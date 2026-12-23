"""Local, one-shot point-utterance draft seam for an already granted PointTurn.

The existing Capture remains the only PCM reader/source and the original
PointTurn remains the only speech/pointer/pixel witness. This component never
opens a device, grants a scope, calls a model service, or routes a command.
Only the trusted *local* voice owner may resolve the exact draft after its
own Stop/correction/intent routing. No HTTP, persistence or fallback.
"""
from dataclasses import dataclass, field
from threading import Event, Lock
import time

from desktop.grounding.order_turn import classify_order_cue
from desktop.voice.controller import Utterances, FRAME_SAMPLES, STOPS, voiced_pcm
from desktop.voice.local_asr import LocalASR
from desktop.voice.mic import MAX_QUEUE, TimedFrame, _ADC_EPS

from .point_sources import PointTurn

_DRAFT_SECONDS = 3.0


@dataclass(frozen=True, slots=True, eq=False)
class PointSpeechDraft:
    capture_id: int
    utterance: int
    origin: object = field(repr=False)
    text: str = field(repr=False)


class PointSpeechReader:
    """One trusted owner on one exact pointing Capture; prewarm ASR *before* capture.

    Repeated step() calls drain 30ms frames (also while the owner reviews the
    draft). A new voiced frame after finalization retires the old reference,
    rather than silently deciding whether it is a correction or Stop. The
    owner handles those commands and closes the hardware separately.
    """

    def __init__(self, turn, asr, *, source_current):
        # A real Host's turn.present() performs an independent private page
        # challenge (up to 1.25 seconds). It belongs to image acceptance and
        # Host final review, NEVER to each 30ms audio frame. The trusted
        # local owner supplies its nonblocking same-source/consent predicate;
        # the existing turn.live and capture/task identity remain independent.
        if (type(turn) is not PointTurn or type(asr) is not LocalASR
                or not callable(source_current) or not turn.available()):
            raise ValueError("existing point turn and local recognizer required")
        with turn.lock:
            if turn.closed or turn.utterance is not None or hasattr(turn, "_speech_reader"):
                raise ValueError("point speech reader must own the unstarted turn")
            turn._speech_reader = object()
        self._turn, self._asr = turn, asr
        self._source_current = source_current
        self._feed = turn.feed
        self._app, self._task, self._board = turn.feed.app, turn.feed.task, turn.feed.board
        self._capture, self._scope = turn.feed.capture, turn.feed.scope
        self._capture_id = turn.feed.capture_id
        self._previous_end = None
        self._origin = turn.window.origin
        self._segments = Utterances()
        self._operation = Lock()
        self._cancelled = Event()
        self._draft, self._deadline, self._resolved = None, None, False

    def _current(self):
        try:
            turn, feed = self._turn, self._feed
            task = feed.task
            # The original runner closes its observation immediately after
            # producing the local image. Continue draining that same live
            # capture for the original receipt's lifetime, only after an
            # accepted disposition. Never reopen the closed observation.
            source_current = (turn.available() and feed.board.port is turn
                              or self._resolved and turn.closed and feed.board.port is None
                              and turn.live() is True and feed.matches(self._app, self._task))
            return (not self._cancelled.is_set()
                    and (self._deadline is None or time.monotonic() < self._deadline)
                    and turn.feed is feed and feed.app is self._app and task is self._task
                    and feed.board is self._board and turn.window.origin is self._origin
                    and feed.capture is self._capture and feed.scope is self._scope and feed.capture_id == self._capture_id
                    and task.task_id == self._origin.task_id
                    and task.revision == self._origin.revision
                    and source_current and self._source_current() is True)
        except Exception:
            return False

    def _same_utterance(self, utterance):
        with self._turn.lock:
            if (self._turn.closed or not self._turn.ended
                    or self._turn.utterance != utterance or utterance is None):
                return False
        with self._turn.window.lock:
            voice = self._turn.window.voice
            return (not self._turn.window.closed and voice is not None
                    and voice[:2] == (self._capture_id, utterance))

    def _retire(self):
        # Do not wait for the local ASR or a blocked reader to revoke. This
        # is not a hardware-release receipt; only the owner can close().
        self._cancelled.set()
        self._draft = None
        self._capture.request_stop()
        self._turn.close()

    def _release(self):
        if self._cancelled.is_set():
            self._draft = None
            self._segments = Utterances()
        self._operation.release()

    def cancel(self):
        """Immediately retire this scope; never start, re-arm or close another capture."""
        self._retire()
        if self._operation.acquire(blocking=False):
            self._release()

    def retired(self):
        """Only a local veto bit, never a hardware-release receipt."""
        return self._cancelled.is_set()

    def _read(self, timeout):
        if not self._current():
            self._retire()
            return None
        frame = self._capture.read_timed(self._scope, timeout)
        if not self._current():
            self._retire()
            return None
        if frame is not None:
            # A competing read must not silently splice two disjoint PCM
            # chunks into the same utterance, even if it took a quiet frame.
            if (type(frame) is not TimedFrame or frame.scope is not self._scope
                    or self._previous_end is None
                    and frame.start_s - self._scope.floor_s > frame.end_s - frame.start_s + _ADC_EPS
                    or self._previous_end is not None
                    and abs(frame.start_s - self._previous_end) > _ADC_EPS):
                self._retire()
                return None
            self._previous_end = frame.end_s
        return frame

    def _drain_quiet(self):
        # Drain only already-delivered bounded frames. Never override the
        # original queue limit or interpret later speech as this utterance.
        for _ in range(MAX_QUEUE + 1):
            frame = self._read(0)
            if frame is None:
                return self._current()
            if voiced_pcm(frame.pcm):
                self._retire()
                return False
        self._retire()
        return False

    def step(self, timeout=.05):
        """Return at most one final, private draft; never a verdict or instruction."""
        if not self._operation.acquire(blocking=False):
            return None
        try:
            frame = self._read(timeout)
            if frame is None:
                return None
            if self._draft is not None or self._resolved:
                if voiced_pcm(frame.pcm):
                    self._retire()
                return None
            pcm = self._segments.feed(frame.pcm)
            if self._segments.discard or (pcm is None and self._turn.ended):
                self._retire()
                return None
            if pcm is None:
                return None
            utterance = self._turn.utterance
            size = FRAME_SAMPLES * 2
            voiced = sum(voiced_pcm(pcm[i:i+size]) for i in range(0, len(pcm), size))
            # The segmenter and source observer must have received the same
            # complete utterance; no decoder partial, VAD alone or time guess.
            if not self._same_utterance(utterance) or voiced != self._turn.voiced:
                self._retire()
                return None
            text = self._asr.decode_pcm16(pcm)
            if not text or not self._current() or not self._same_utterance(utterance) or not self._drain_quiet():
                self._retire()
                return None
            self._deadline = time.monotonic() + _DRAFT_SECONDS
            draft = PointSpeechDraft(self._capture_id, utterance, self._origin, text)
            self._draft = draft
            # A contemporaneous cancel/expiry must never revive a draft.
            if not self._current():
                self._retire()
                return None
            return draft
        except Exception:
            self._retire()
            return None
        finally:
            self._release()

    def resolve(self, draft, disposition, *, owner_current):
        """Explicit owner-routed local read-only intent, never ASR-derived authority.

        owner_current is the original local owner's live consent/route check,
        not a new permission. A failed check, changed draft, known Stop/
        retraction or ambiguous cue never permits this point result.
        """
        if not self._operation.acquire(blocking=False):
            self.cancel()
            return False
        try:
            if (type(draft) is not PointSpeechDraft or draft is not self._draft
                    or self._resolved or disposition != "read_only_reference"
                    or not callable(owner_current) or not self._current()
                    or not self._same_utterance(draft.utterance)
                    or draft.text.rstrip("，,、。；;！! ") in STOPS
                    or classify_order_cue(draft.text) in ("cancel", "reject", "clarify")):
                self._retire()
                return False
            if owner_current() is not True or not self._current():
                self._retire()
                return False
            if not self._drain_quiet() or not self._same_utterance(draft.utterance):
                self._retire()
                return False
            ok = self._feed.resolve_utterance(self._scope, draft.utterance, disposition)
            if not ok:
                self._retire()
                return False
            # This is only a local disposition receipt. The existing
            # PointTurn + Host independently decide whether a referenced
            # image was witnessed and whether the private receipt is live.
            self._draft = None
            self._deadline = None
            self._resolved = True
            if not self._current():
                self._retire()
                return False
            return True
        except Exception:
            self._retire()
            return False
        finally:
            self._release()
