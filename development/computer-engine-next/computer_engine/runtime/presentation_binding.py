"""Single-owner UI observer for the existing native and speech callbacks.

The application supplies already accepted events on its view thread. This
module does not register a microphone, socket, executor, history, speech
recognizer or sender. An actual native capture lifecycle is separate from
VAD, and actual output is separate from a cancellation request.
"""
from dataclasses import dataclass

from computer_engine.speech.pipeline import SpeechStart, SpeechEnd, Transcript, Cancel, TtsState
from .presentation import SessionPresentation, View
from .visual_motion import VisualMotion, Motion


@dataclass(frozen=True)
class PresentationFrame:
    view: View
    motion: Motion


class PresentationBinding:
    def __init__(self):
        self.state = SessionPresentation()
        self.motion = VisualMotion()
        self.generation = None
        self.mic_epoch = None
        self._turn = None
        self._revision = -1
        self._final = False

    def begin(self, generation, now):
        self.generation = generation
        self.mic_epoch = self._turn = None
        self._revision = -1
        self._final = False
        self.state.begin(generation)
        self.motion.begin(generation, now)

    def close(self, generation):
        if generation != self.generation: return False
        if not self.state.close(generation): return False
        self.generation = self.mic_epoch = self._turn = None
        self.motion = VisualMotion()
        return True

    def microphone(self, generation, mic_epoch, *, opened, now):
        """Only real owner start/stop callback, not an intent to open."""
        if generation != self.generation or generation is None: return False
        if opened:
            if mic_epoch is None or mic_epoch == self.mic_epoch: return False
            self.mic_epoch = mic_epoch
        else:
            if self.mic_epoch is None or mic_epoch != self.mic_epoch: return False
            self.mic_epoch = None
        self._turn = None
        self._revision = -1
        self._final = False
        self.state.microphone(generation, open=opened, speech=False)
        self.motion.signal(generation, 'mic_opened' if opened else 'mic_closed', now)
        return True

    def speech(self, generation, mic_epoch, event):
        """Tap the existing local typed speech events after pipeline validation.

        UI keeps only the latest turn; actual task delivery still sees every
        committed turn independently. A canceled playback request is not
        proof the player has stopped. Only playback_state changes that flag.
        """
        if generation != self.generation or mic_epoch is None or mic_epoch != self.mic_epoch:
            return False
        if isinstance(event, SpeechStart):
            self._turn, self._revision, self._final = event.id, -1, False
            return self.state.microphone(generation, open=True, speech=True)
        if isinstance(event, Cancel):
            if event.scope != 'speech' or (event.id is not None and event.id != self._turn): return False
            self._turn = None
            return self.state.microphone(generation, open=True, speech=False)
        if getattr(event, 'id', None) != self._turn or self._turn is None: return False
        if isinstance(event, SpeechEnd):
            return self.state.microphone(generation, open=True, speech=False)
        if isinstance(event, Transcript):
            if self._final or event.revision < self._revision or (event.revision == self._revision and not event.final): return False
            self._revision, self._final = event.revision, event.final
            return self.state.user_transcript(generation, event.text, final=event.final)
        return False

    def playback_state(self, generation, event):
        """The existing SpeechDelivery.publish_state callback is TtsState."""
        if not isinstance(event, TtsState): return False
        return self.state.playback(generation, speaking=event.speaking)

    def native_event(self, generation, kind, data):
        """Existing authenticated, redacted session events only."""
        return self.state.event(generation, kind, data)

    def native_stop(self, generation, phase, stop_id, now):
        if not self.state.native_stop(generation, phase, stop_id): return False
        self.motion.signal(generation, 'stop_started' if phase == 'stopping' else 'stop_released', now)
        return True

    def view_event(self, generation, event, now):
        base = self.state.snapshot().motion
        return self.motion.signal(generation, event, now, base=base)

    def frame(self, now, *, companion_visible=True, reduced_motion=False):
        view = self.state.snapshot(companion_visible)
        return PresentationFrame(view, self.motion.pose(self.generation, view.motion, now, reduced_motion=reduced_motion))
