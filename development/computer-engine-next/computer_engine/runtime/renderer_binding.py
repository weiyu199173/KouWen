"""Production callback adapters for the existing single owner and renderer.

Wire these when constructing the existing SpeechDelivery and SpeechPipeline.
No extra event queue, task, microphone, socket, renderer or input device is
created. Only a clip/busy bit goes to the web visual sink; local text stays in
the existing presentation view. The owner controls its usual event loop.
"""
from __future__ import annotations

import logging
import time
from .presentation_binding import PresentationBinding
from .guide_projection import GuideProjection
from computer_engine.speech.pipeline import TtsState

_LOG = logging.getLogger(__name__)


class RendererBinding:
    def __init__(self, publish, *, clock=time.monotonic, publish_guide=None):
        self.binding = PresentationBinding()
        self.publish = publish
        self.clock = clock
        self._last = None
        self.guide = GuideProjection()
        self.publish_guide = publish_guide
        self._last_guide = None

    def begin(self, generation):
        self.guide.begin(generation)
        self._refresh_guide()
        self.binding.begin(generation, self.clock())
        self._last = None
        self.refresh()

    def close(self, generation):
        if not self.binding.close(generation): return False
        self.guide.close(generation)
        self._refresh_guide()
        self.refresh()
        return True

    def microphone(self, generation, mic_epoch, opened):
        ok = self.binding.microphone(generation, mic_epoch, opened=opened, now=self.clock())
        if ok: self.refresh()
        return ok

    def emit_for(self, delivery, identity):
        """SpeechPipeline.emit: forward once to the real existing delivery.

        The original pipeline already emits VAD/transcript/cancel events. We
        only observe them after forwarding; order/dispatch stays unchanged.
        `identity()` is the owner's current (session generation, mic epoch).
        It is evaluated at the synchronous producer callback, so a live
        pipeline need not be rebuilt when its real microphone is reopened.
        TtsState is the actual player's event; the original ordered
        SpeechDelivery.publish_state still runs unchanged and is not observed
        a second time or replaced by the UI.
        """
        def emit(event, **kwargs):
            delivery.emit(event, **kwargs)
            try:
                generation,mic_epoch=identity()
                if isinstance(event, TtsState):
                    accepted=self.binding.playback_state(generation,event)
                else:
                    accepted=self.binding.speech(generation,mic_epoch,event)
                if accepted: self.refresh()
            except Exception:
                _LOG.warning('speech presentation observation failed')
        return emit

    def native_event(self, generation, kind, data):
        if kind in ('ready','frame','guide_target','stopped'):
            if kind=='guide_target' and self.binding.state.snapshot().stop_state in ('stopping','released','unverified'):return False
            ok = self.guide.event(generation, kind, data)
            if ok: self._refresh_guide()
            return ok
        if not self.binding.native_event(generation, kind, data): return False
        self.refresh(); return True

    def native_stop(self, generation, phase, stop_id):
        if not self.binding.native_stop(generation, phase, stop_id, self.clock()): return False
        if phase != 'new_turn':
            self.guide.clear(generation)
            self._refresh_guide()
        self.refresh(); return True

    def view_event(self, generation, event):
        if not self.binding.view_event(generation, event, self.clock()): return False
        self.refresh(); return True

    def frame(self):
        return self.binding.frame(self.clock())

    def _refresh_guide(self):
        if self.publish_guide is None or self.guide.latest == self._last_guide: return
        try:
            self.publish_guide(self.guide.latest)
        except Exception:
            _LOG.warning('native guide presentation sink failed')
            return
        self._last_guide = self.guide.latest

    def refresh(self):
        """Called also by the owner's existing UI tick, never schedules work."""
        self._refresh_guide()
        if self.binding.generation is None:
            current = (None, False)
        else:
            frame = self.frame()
            current = (frame.motion.clip, frame.view.indicator != 'none')
        if current == self._last: return
        try:
            self.publish({'clip': current[0], 'active': current[1]})
        except Exception:
            # Presentation failures must not drop a real user utterance or
            # prevent its original Stop or playback callback from completing.
            _LOG.warning('native presentation sink failed')
            return
        self._last = current
