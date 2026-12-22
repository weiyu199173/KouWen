"""The shipped capture/ASR, deliberately isolated from commands and draft storage."""
from collections.abc import Callable
from dataclasses import dataclass
from threading import Lock, RLock, Timer, get_ident
from time import monotonic

from desktop.voice.controller import VoiceController
from desktop.voice.local_asr import LocalASR, PartialStream
from desktop.voice.mic import Capture, MicrophoneClosed

_MAX_SECONDS = 20.0
_CAN_START = frozenset(("off", "error", "expired"))
_STATUS = {
    "off": "未开启麦克风。",
    "starting": "正在验证本机模型或打开麦克风。可随时停止。",
    "wake": "麦克风已开启。请单独说「你好虚空」。",
    "instruction": "请说完整一句，例如「选这条，算了」。",
    "decoding": "本机核对语音状态中。未执行。",
    "releasing": "已撤销采音，仍在等待驱动关闭。请勿重开。",
    "release_unknown": "已拒绝后续输入，但无法确认驱动已释放。请检查系统麦克风。",
    "expired": "已到时限。下次必须重新手动开启。",
    "error": "本机语音未能完成。请检查麦克风及固定本地模型。",
}


@dataclass(slots=True, eq=False)
class _Attempt:
    owner: object
    expires: float
    source_live: Callable[[], bool]
    timer: Timer | None = None


class _VoiceEvents:
    """Fence typed output without acquiring the UI or VoiceController lock."""
    def __init__(self, timeline):
        self._timeline, self._lock = timeline, Lock()
        self._thread = self._source_live = None

    def begin_voice_capture(self):
        # The controller opens its lifetime before the worker binds a source.
        return self._timeline.begin_voice_capture()

    def end_voice_capture(self, capture):
        # Late shutdown must retire only the matching capture.
        self._timeline.end_voice_capture(capture)

    def bind(self, source_live):
        # The GUI closes this gate before asking VoiceController to mute.
        with self._lock:
            self._thread = get_ident()
            self._source_live = source_live

    def revoke(self):
        with self._lock:
            self._thread = self._source_live = None

    def record(self, *args, **kwargs):
        with self._lock:
            if self._thread == get_ident() and self._source_live():
                self._timeline.record(*args, **kwargs)


class OwnedVoiceQA:
    """One short, explicit mic lifetime for the in-process Host's typed events.

    This is not registered as Host.voice: no HTTP, generic commands, transcript
    UI, persisted text, drafts, or voice-controlled Stop in these windows.
    """
    def __init__(self, timeline, model_dir, *, clock=monotonic, timer=Timer):
        self._clock, self._timer = clock, timer
        self._lock = RLock()
        self._active = None
        self._closed = False
        self._timed_out = False
        self._decoder = LocalASR(model_dir)
        self._events = _VoiceEvents(timeline)
        self._voice = VoiceController(self._open_capture, self._decoder.decode_pcm16,
                                      lambda _text: False, lambda: False, timeline=self._events,
                                      preview_factory=lambda: PartialStream(self._decoder))

    def _open_capture(self, cancelled):
        # VoiceController calls this off its state lock and off the GUI thread.
        with self._lock:
            attempt = self._active
        if attempt is None or cancelled.is_set():
            raise MicrophoneClosed("本次 QA 麦克风请求已撤销。")
        self._decoder.validate()
        with self._lock:
            remaining = attempt.expires - self._clock()
            if self._active is not attempt or remaining <= 0 or cancelled.is_set() or not attempt.source_live():
                raise MicrophoneClosed("本次 QA 麦克风请求已撤销。")
            self._events.bind(attempt.source_live)
        # Keep the click's original deadline through driver construction,
        # even if the independent timer has not run. The same monotonic
        # deadline is enforced by Capture before and after stream start.
        return Capture.start(authorized=True, cancelled=cancelled, seconds=remaining, stamp_frames=True,
                             request_deadline=attempt.expires)

    def _drop_locked(self):
        self._events.revoke()
        active, self._active = self._active, None
        if active is not None:
            active.timer.cancel()

    def _stage_locked(self):
        state = self._voice.view()
        if state["stage"] in _CAN_START or state["stage"] == "release_unknown":
            self._drop_locked()
        return state

    def controls(self, owner):
        with self._lock:
            stage = self._stage_locked()["stage"]
            # Only stable fixed stage labels escape this class; do not expose
            # VoiceController.view()['partial'] or any decoder/driver details.
            note = _STATUS.get(stage, _STATUS["error"])
            if self._active is not None and self._active.owner is not owner:
                note = "另一测试窗正在使用本机麦克风；本窗不会自动接管。"
            if self._timed_out and stage in _CAN_START:
                note = _STATUS["expired"]
            return (not self._closed and self._active is None and stage in _CAN_START,
                    not self._closed and self._active is not None and self._active.owner is owner,
                    note)

    def start(self, owner, *, source_live=lambda: True):
        with self._lock:
            state = self._stage_locked()
            if (self._closed or owner is None or self._active is not None
                    or state["stage"] not in _CAN_START or source_live() is not True):
                return False
            run = _Attempt(owner, self._clock() + _MAX_SECONDS, source_live)
            run.timer = self._timer(max(0., run.expires - self._clock()), lambda: self._expire(run))
            run.timer.daemon = True
            self._active = run
            self._timed_out = False
            try:
                run.timer.start()
            except RuntimeError:
                self._drop_locked()
                return False
            if not self._voice.set_capture_target(True, state["captureRevision"]):
                self._drop_locked()
                return False
            return True

    def _expire(self, run):
        with self._lock:
            if self._active is not run:
                return  # Never interrupt a replacement window's explicit new session.
            self._timed_out = True
            self._drop_locked()
            self._voice.mute()

    def stop(self, owner):
        # Stop, WindowDeactivate and source loss all pass the exact owner.
        with self._lock:
            if self._active is not None and self._active.owner is owner:
                self._drop_locked()
                return self._voice.mute()
            return None

    def release_uncertain(self):
        return self._voice.view()["stage"] == "release_unknown"

    def close(self):
        with self._lock:
            self._closed = True
            self._drop_locked()
            return self._voice.mute()
