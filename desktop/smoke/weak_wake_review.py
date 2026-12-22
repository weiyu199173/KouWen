"""Explicit in-process engineering Host; no web/CLI API or default routing."""
from desktop.host import Host
from desktop.voice.controller import VoiceController
from desktop.voice.weak_wake_review import WeakWakeReview


class EngineeringWeakWakeHost(Host):
    def __init__(self, assistant, start_local_capture, decode_local, detect_local_wake):
        super().__init__(assistant)
        self._review = WeakWakeReview()
        self.voice = VoiceController(start_local_capture,decode_local,self._store_voice_draft,
                                     self.stop_current,detect_wake=detect_local_wake,
                                     engineering_review=self._review)

    def start_for_explicit_local_review(self):
        # This is not Host.command. Active/other recordings are never replaced.
        with self._voice_ctl:
            if self.voice.view()["active"]:
                return False
            with self.lock:
                if self.task is not None or self._closing or self.phase in ("acting","stopping","awaiting_approval"):
                    return False
                lease=self._review.arm()
            if self.voice.toggle():
                return True
            self._review.revoke(lease)
            return False

    def take_after_explicit_local_review(self):
        # Nothing in the normal view exposes this pull or any transcript.
        with self.lock:
            if self.task is not None or self._closing:
                self._review.revoke()
                return None
            return self._review.take_for_local_review()

    def stop(self, tid, deny=False):
        with self.lock:
            self._review.revoke()
            return super().stop(tid,deny)

    def stop_current(self):
        with self.lock:
            self._review.revoke()
            return super().stop_current()

    def approve(self, tid):
        # Test-only review can observe a task selection, but has no path
        # into any native executor, including the inherited calculator.
        return False

    def command(self, payload):
        if payload.get("kind")!="text":
            return super().command(payload)
        with self.lock:
            before=self.task
            accepted=super().command(payload)
            if self.task is not before:
                self._review.revoke()
            return accepted
