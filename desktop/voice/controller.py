"""Opt-in desktop speech: bounded local audio only, not an authorization source."""
from array import array
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
import sys
import unicodedata
import threading
import time

from desktop.grounding.order_turn import classify_order_cue
from .mic import MicrophoneSessionExpired
from .wake import match_wake
from .kws_policy import decide_wake
from .mic import Capture, MicrophoneOverflow, MicrophoneTeardownError, SESSION_LIMIT, SUPERVISED_LIMIT
from .weak_wake_review import WeakWakeReview
from .mic import MicrophoneDriverUnavailable, MicrophoneUnavailable
from .local_asr import ASRError
from .local_kws import KWSError
from .dictation_diagnostics import DictationDiagnostics

FRAME_SAMPLES = 480
MIN_VOICED = 4
SILENT_END = 19
FOLLOW_SILENT_END = 30  # 900ms; terminal confirmation, not a wider wake window
MAX_FRAMES = 245
FOLLOW_SECONDS = 9
FOLLOW_ONSET_QUIET = 4  # 120 ms; abandon only a still-unconfirmed onset
DICTATION_SECONDS = 12  # absolute press-to-delivery; cannot renew on speech or decode
DICTATION_ONSET_S = 4  # armed ADC time, not driver callback arrival
_DICTATION_ACTIVE = frozenset(("dictation_starting", "dictation", "dictation_finishing",
                                "dictation_decoding", "dictation_release_unknown"))
_PASSIVE_REQUEST_ACTIVE = frozenset(("starting", "wake", "instruction", "decoding"))
_RELEASE_UNKNOWN = frozenset(("release_unknown", "dictation_release_unknown"))
LEVEL = 320
STOPS = {"停止", "暂停", "停下", "停止任务", "马上停下", "立即停止"}
_WAKE_HINT = "第 1 步：先单独说「你好虚空」。等状态变成「请说指令」，再说完整一句。"
_DRAFT_STAGED_HINT = "已生成听写草稿。可点「填入听写」，核对后手动发送。"
_EMPTY_FOLLOWUP_HINT = ("本次未转写出可用文字，没有生成新的听写草稿。"
                        "请先单独说「你好虚空」，等「请说指令」后再试，或继续用文字。")
_WITHDRAW_PASSIVE_DRAFT = "撤回听写草稿"
_STANDBY_STOP_HINT = "同一句未发出停止请求。请用「停止任务」并看回执。继续语音时，先单独说唤醒词，等「请说指令」。"


class _PassiveRequest(threading.Event):
    def __init__(self, deadline):
        super().__init__()
        self.deadline = deadline
        self.supervision = None
        self.timeline_capture = None


def _passive_ended(event):
    # The heartbeat watchdog can be asleep while the decoder or Host is
    # finishing a handoff. Check the same lease, not a fresh one, at use.
    if not event.is_set():
        scope = getattr(event, "supervision", None)
        if scope is not None and not scope.current():
            event.set()
    return event.is_set()


@dataclass(frozen=True, slots=True, eq=False)
class _DraftPublication:
    owner: object


@dataclass(frozen=True, slots=True)
class _DraftPermit:
    check: Callable[[], bool]
    publication: _DraftPublication
    dsh_witness: object = None
    dsh_guarded: bool = False

    def __call__(self):
        return self.check()


def voiced_pcm(chunk):
    """The same 30ms energy decision used by the existing local VAD."""
    if not isinstance(chunk,bytes) or len(chunk)!=FRAME_SAMPLES*2:
        raise ValueError("麦克风块格式无效。")
    a=array("h")
    a.frombytes(chunk)
    if sys.byteorder!="little":a.byteswap()
    return sum(v*v for v in a)>=len(a)*LEVEL*LEVEL


class Utterances:
    """30 ms PCM16 frames. Oversized input is discarded through the next silence."""
    def __init__(self, *, followup=False):
        self._end_after = FOLLOW_SILENT_END if followup else SILENT_END
        self.pre = deque(maxlen=5)
        self.frames = []
        self.voiced = self.quiet = 0
        self.discard = False

    def feed(self, chunk):
        loud=voiced_pcm(chunk)
        if not self.frames and not self.discard:
            if not loud:
                self.pre.append(chunk)
                return None
            self.frames.extend(self.pre)
            self.pre.clear()
        self.quiet = 0 if loud else self.quiet + 1
        if self.discard:
            if self.quiet >= self._end_after:
                self.discard = False
                self.quiet = 0
            return None
        self.frames.append(chunk)
        self.voiced += int(loud)
        # Only settling silence after the provisional end is free. If
        # speech continues, the pause becomes interior and counts again.
        finalized_size = len(self.frames) - max(0, self.quiet - SILENT_END)
        if finalized_size > MAX_FRAMES:
            self.frames.clear()
            self.voiced = 0
            self.discard = True
            return None
        if self.quiet < self._end_after:
            return None
        pcm = b"".join(self.frames[:finalized_size]) if self.voiced >= MIN_VOICED else None
        self.frames.clear()
        self.quiet = self.voiced = 0
        return pcm


class VoiceController:
    def __init__(self, start_capture, decode, deliver, stop_task, *, detect_wake=None, clock=time.monotonic,
                 engineering_review=None, start_dictation_capture=None, deliver_dictation=None,
                 deliver_passive=None, withdraw_passive=None, bind_passive_stop=None, timeline=None, preview_factory=None,
                 bind_dsh_onset=None, dictation_diagnostics=None):
        if dictation_diagnostics is not None and type(dictation_diagnostics) is not DictationDiagnostics:
            raise TypeError("expected optional local content-free diagnostics")
        self._dictation_diagnostics = dictation_diagnostics
        self._preview_factory = preview_factory
        self._partial = ""
        self._instruction_prompt = None
        self._timeline = timeline
        self._utterance = 0
        self._start_capture, self._decode = start_capture, decode
        self._start_dictation_capture = start_dictation_capture if callable(start_dictation_capture) else None
        self._deliver_dictation = deliver_dictation if callable(deliver_dictation) else None
        self._detect_wake = detect_wake
        self._review = engineering_review if type(engineering_review) is WeakWakeReview else None
        self._clock = clock
        self._deliver, self._stop_task = deliver, stop_task
        self._deliver_passive = deliver_passive
        self._withdraw_passive = withdraw_passive
        self._draft_owner = object()
        self._draft_publication = None
        self._bind_dsh_onset = bind_dsh_onset
        self._bind_passive_stop = bind_passive_stop
        self._lock = threading.RLock()
        self._thread = self._capture = self._signal = None
        self._control_revision = 0
        self._stage, self._hint = "off", "麦克风未开启。需要听写时，请点「开启本机语音」。"

    def view(self):
        with self._lock:
            active = self._stage in ("starting", "wake", "instruction", "decoding", "release_unknown") or self._stage in _DICTATION_ACTIVE
            state = {"available": True, "active": active, "stage": self._stage, "hint": self._hint,
                    "captureRevision": self._control_revision}
            if self._stage in _PASSIVE_REQUEST_ACTIVE and getattr(self._signal, "supervision", None):
                state["hint"] = "整屏监督中，请留意计算操作。关麦可接管。" + self._hint
            if (self._stage == "starting" and isinstance(self._signal, _PassiveRequest)
                    and self._clock() >= self._signal.deadline):
                state["hint"] = "本次语音开启请求已到时限，仍在等待设备或识别组件返回；可请求停止。"
            elif self._hint == _DRAFT_STAGED_HINT and self._withdraw_passive is not None:
                state["hint"] += "未填入可重新唤醒后说「撤回听写草稿」。"
            if self._stage == "instruction":
                # Optional streaming recognition can block outside this lock.
                # Don't project an older revision or invitation past the lease.
                # The worker still owns the device and its release receipt.
                if isinstance(self._signal, _PassiveRequest) and self._clock() >= self._signal.deadline:
                    state["hint"] = "本次语音已到时限，临时转写不再显示；仍在等待本机语音结束，可请求停止。"
                    return state
                # A fixed display cue, not an instruction or permission.
                state["prompt"] = self._instruction_prompt
                if self._partial:
                    state["partial"] = self._partial
            return state

    def try_draft_view(self):
        """A bounded, private sample; caller must not hold the Host lock."""
        if not self._lock.acquire(blocking=False):
            return None
        try:
            state = self.view()
            ready = self._hint == _DRAFT_STAGED_HINT
            return state, self._draft_owner, ready, self._draft_publication if ready else None
        finally:
            self._lock.release()

    def toggle(self):
        with self._lock:
            if self._stage == "releasing" or self._stage in _RELEASE_UNKNOWN:
                return False
            if self.view()["active"]:
                self.mute()
                return True
            return self._start_passive_locked()

    def _start_passive_locked(self, supervision=None):
        if self._thread is not None and self._thread.is_alive():
            return False
        self._control_revision += 1
        duration = SUPERVISED_LIMIT if supervision else SESSION_LIMIT
        e = self._signal = _PassiveRequest(self._clock() + duration)
        e.supervision = supervision
        self._stage, self._hint = "starting", "正在准备本机语音。请等第 1 步提示再说话。"
        lease = self._review.capture_lease() if self._review is not None else None
        self._thread = threading.Thread(target=self._run, args=(e,lease), daemon=True, name="xukong-local-voice")
        if self._timeline is not None:
            e.timeline_capture = self._timeline.begin_voice_capture()
        try:
            self._thread.start()
        except (RuntimeError, OSError):
            if self._timeline is not None:
                self._timeline.end_voice_capture(e.timeline_capture)
            e.set()
            self._thread = self._signal = None
            if lease is not None:
                self._review.revoke(lease)
            self._stage, self._hint = "error", "未能启动本机语音，未开启麦克风。"
            return False
        return True

    def supervise(self, action, owner, revision, create):
        with self._lock:
            if type(revision) is not int or revision != self._control_revision:
                return False
            if action == "start":
                if self._stage not in ("off", "expired", "error"):
                    return False
                scope = create(owner)
                if not self._start_passive_locked(scope):
                    return False
                def watch(event):
                    while not event.wait(.25):
                        with self._lock:
                            if event is not self._signal or self._stage not in _PASSIVE_REQUEST_ACTIVE:
                                return
                            if not scope.current() or self._clock() >= event.deadline:
                                self.mute()
                                return
                try:
                    threading.Thread(target=watch, args=(self._signal,), daemon=True).start()
                except (RuntimeError, OSError):
                    self.mute()
                    return False
                return True
            scope = getattr(self._signal, "supervision", None)
            if not scope or scope.owner != owner or self._signal.is_set():
                return False
            if action == "stop":
                self.mute()
                return True
            return action == "pulse" and scope.pulse()

    def set_capture_target(self, enabled, revision):
        """Apply one explicit direction only to the exact current capture control state."""
        if type(enabled) is not bool or type(revision) is not int or not 0 <= revision < 2**53:
            return False
        with self._lock:
            if revision != self._control_revision:
                return False
            if enabled:
                if self._stage not in ("off", "error", "expired"):
                    return False
                return self._start_passive_locked()
            if self._stage not in _PASSIVE_REQUEST_ACTIVE:
                return False
            self.mute()
            return True

    def mute(self):
        """Invalidate deliveries immediately, even if the audio driver is not yet idle."""
        with self._lock:
            self._draft_publication = None
            self._partial = ""
            if self._stage in _RELEASE_UNKNOWN:
                return self._thread  # no false off receipt or automatic second device attempt
            if self._review is not None:
                self._review.revoke()
            if self._signal is not None:
                if self._timeline is not None:
                    self._timeline.end_voice_capture(getattr(self._signal, "timeline_capture", None))
                if not self._signal.is_set() and (self._stage in _PASSIVE_REQUEST_ACTIVE or self._stage in _DICTATION_ACTIVE):
                    self._control_revision += 1
                self._signal.set()
                if getattr(self._signal, "supervision", None):
                    self._signal.supervision.end()
            if self._capture is not None:
                try:
                    self._capture.request_stop()
                except Exception:
                    pass
            if self._stage in _DICTATION_ACTIVE:
                self._stage, self._hint = "dictation_finishing", "已撤销本次听写，正在等待录音或识别结束。"
            elif self._thread is not None and self._thread.is_alive() and self._stage not in ("off", "error", "expired"):
                self._stage, self._hint = "releasing", "已停用语音指令，正在等待麦克风关闭。"
            return self._thread

    def _diagnose(self, method, *args, **kwargs):
        # Optional aggregate observation, never an authority or decision.
        if self._dictation_diagnostics is not None:
            try:getattr(self._dictation_diagnostics, method)(*args, **kwargs)
            except Exception:pass  # no diagnostic fault may alter original dictation

    def start_dictation(self):
        """A visible trusted local press; open one fresh review-only capture.

        Requires a separately configured trusted local Capture factory and
        local decoder. The dedicated sink stages text only after calling its
        single-use permit immediately before commit, under the sink's own state lock.
        No ambient wake, model route, task Stop or permission follows from it.
        """
        with self._lock:
            if self._stage == "releasing" or self._stage in _RELEASE_UNKNOWN:
                return False
            if (self._start_dictation_capture is None or self._deliver_dictation is None or self.view()["active"]
                    or self._thread is not None and self._thread.is_alive()):
                return False
            now = self._clock()
            if type(now) not in (int, float) or not 0 <= now <= 1e12:
                return False
            self._control_revision += 1
            event = self._signal = threading.Event()
            self._stage, self._hint = "dictation_starting", "正在打开本次听写的本机麦克风。"
            self._diagnose("begin", level=LEVEL, min_voiced=MIN_VOICED, tail_frames=FOLLOW_SILENT_END)
            self._thread = threading.Thread(target=self._run_dictation, args=(event, now), daemon=True,
                                            name="xukong-one-local-dictation")
            try:
                self._thread.start()
            except RuntimeError:
                self._stage, self._hint = "error", "未能启动本次听写。"
                self._diagnose("finish", "device_open_failed", release_known=None)
                return False
            return True

    def _dictation_live(self, event, pressed_at):
        now = self._clock()
        return (not event.is_set() and type(now) in (int, float)
                and 0 <= now <= 1e12 and 0 <= now - pressed_at < DICTATION_SECONDS)

    def _run_dictation(self, event, pressed_at):
        capture = None
        close_attempted = False
        closed = True
        stage, hint = "off", "本次听写超时，未生成草稿。"
        diagnostic_phase, diagnostic_result = "opening", "deadline"
        self._diagnose("phase", diagnostic_phase)
        try:
            if not self._dictation_live(event, pressed_at):
                return
            candidate = self._start_dictation_capture(event)
            if type(candidate) is not Capture:
                raise TypeError("听写要求本机带时间凭证的录音。")
            capture, closed = candidate, False
            self._diagnose("configured_rate", getattr(capture._conversion,"rate",None))
            with self._lock:
                self._capture = capture
                if not self._dictation_live(event, pressed_at):
                    return
            diagnostic_phase = "arming"
            self._diagnose("phase", diagnostic_phase)
            try:scope = capture.arm_timed()
            finally:
                try:self._diagnose("arm_observation",capture.timed_arm_observation())
                except Exception:pass  # observer/getter cannot change the original arm outcome
            self._diagnose("timed_rate", scope.input_rate)
            with self._lock:
                if not self._dictation_live(event, pressed_at):
                    return
                self._stage, self._hint = "dictation", "请说一句话。只生成待核对的文字，不会执行或发送。"
            diagnostic_phase = "listening"
            self._diagnose("phase", diagnostic_phase)
            buffer = Utterances(followup=True)
            while self._dictation_live(event, pressed_at):
                frame = capture.read_timed(scope, timeout=.05)
                if not self._dictation_live(event, pressed_at):
                    return  # a late frame cannot complete the turn
                if frame is None:
                    self._diagnose("missing_poll")
                    continue  # a missing frame cannot supply terminal silence
                if not frame.end_s - scope.floor_s < DICTATION_SECONDS:
                    diagnostic_result = "timed_window_expired"
                    return
                self._diagnose("observe", frame.pcm)
                if not buffer.frames and not frame.end_s - scope.floor_s < DICTATION_ONSET_S:
                    diagnostic_result = "no_onset"
                    hint = "没有在本次听写窗口内听到开头，未生成草稿。"
                    return
                pcm = buffer.feed(frame.pcm)
                if buffer.discard:
                    diagnostic_result = "utterance_limit"
                    hint = "本次听写过长，已丢弃整句，未生成部分草稿。"
                    return
                if pcm:
                    break
            else:
                return
            diagnostic_phase = "sealing"
            self._diagnose("phase", diagnostic_phase)
            capture.seal_timed(scope)
            with self._lock:
                if self._dictation_live(event, pressed_at):
                    self._stage, self._hint = "dictation_finishing", "听写录音已结束，正在释放麦克风。"
            diagnostic_phase = "releasing"
            self._diagnose("phase", diagnostic_phase)
            close_attempted = True
            capture.close()  # no decoder use until the exact capture has closed
            closed = True
            with self._lock:
                self._capture = None
                if not self._dictation_live(event, pressed_at):
                    return
                self._stage, self._hint = "dictation_decoding", "麦克风已关闭，正在本机转成文字。"
            diagnostic_phase = "decoding"
            self._diagnose("phase", diagnostic_phase)
            spoken = self._decode(pcm)
            del pcm
            if (type(spoken) is not str or len(spoken) > 2000
                    or any(c not in "\t\n" and unicodedata.category(c) in ("Cc", "Cf", "Cs") for c in spoken)):
                spoken = ""
            if not self._dictation_live(event, pressed_at):
                return
            diagnostic_phase = "publishing"
            self._diagnose("phase", diagnostic_phase)
            diagnostic_result = "asr_empty" if not spoken.strip() else "draft_refused"
            try:
                if spoken.strip() and self._publish_dictation(spoken.strip(), event, pressed_at):
                    diagnostic_result = "draft_ready"
                    hint = "已生成听写草稿，请核对后发送。"
                elif self._dictation_live(event, pressed_at):
                    hint = "没有生成听写草稿，请再试一次。"
            except Exception:
                diagnostic_result = "draft_publish_failed"
                stage, hint = "error", "听写草稿交接未确认，请查看草稿区；不会自动发送。"
        except MicrophoneTeardownError:
            diagnostic_result = "release_unknown"
            closed = False
        except Exception as error:
            if isinstance(error, MicrophoneDriverUnavailable):diagnostic_result = "driver_unavailable"
            elif isinstance(error, MicrophoneSessionExpired):diagnostic_result = "deadline"
            else:
                diagnostic_result = {"opening":"device_open_failed", "arming":"timed_arm_rejected",
                    "listening":"timed_frame_rejected", "sealing":"seal_rejected",
                    "releasing":"release_unknown", "decoding":"asr_failed",
                    "publishing":"draft_publish_failed"}.get(diagnostic_phase,"unexpected_failure")
            stage, hint = "error", "本次听写的录音无法核验，或本机识别未完成，未生成草稿。"
        finally:
            if capture is not None and not close_attempted:
                try:
                    capture.close()
                    closed = True
                except Exception:
                    closed = False
            with self._lock:
                self._control_revision += 1
                if not closed:
                    self._stage = "dictation_release_unknown"
                    self._hint = "已拒绝本次听写结果，未确认麦克风硬件已释放。"
                else:
                    self._capture = None
                    self._stage = "off" if event.is_set() else stage
                    self._hint = "麦克风已关闭。" if event.is_set() else hint
            if not closed:diagnostic_result = "release_unknown"
            elif event.is_set():diagnostic_result = "withdrawn"
            self._diagnose("finish", diagnostic_result, release_known=closed if capture is not None else None)

    def _publish_dictation(self, text, event, pressed_at):
        # Never hold the controller lock while calling the trusted sink. It
        # may wait for its own state lock; mute must still revoke us, and the
        # permit must re-check expiry at the sink's final commit decision.
        # The permit cannot escape the synchronous local draft sink.
        open_permit, consumed = True, False
        owner = threading.current_thread()

        def permit():
            nonlocal consumed
            with self._lock:
                if (threading.current_thread() is not owner or not open_permit or consumed
                        or self._signal is not event or not self._dictation_live(event, pressed_at)):
                    return False
                consumed = True
                return True

        try:
            return self._deliver_dictation(text, permit) is True and consumed
        finally:
            open_permit = False

    def _publish_passive_locked(self, text, event, capture, *, witness=None, guarded=False):
        self._draft_publication = None
        if self._deliver_passive is None:
            return self._deliver(text)  # Unchanged injected legacy fixtures.
        publication = _DraftPublication(self._draft_owner)
        accepted = self._with_passive_permit_locked(
            event, capture, lambda permit: self._deliver_passive(text, _DraftPermit(permit, publication, witness, guarded))
        )
        if accepted:
            self._draft_publication = publication
        return accepted

    def _with_passive_permit_locked(self, event, capture, sink):
        if not isinstance(capture, Capture):
            return False
        # The synchronous sink rechecks under its existing Host lock. Do not
        # acquire any lock here or hold the audio callback's lock across it.
        owner_ident = threading.get_ident()
        allowed, spent, accepted = True, False, False

        def permit():
            nonlocal spent, accepted
            if not allowed or spent or threading.get_ident() != owner_ident:
                return False
            spent = True
            if self._signal is not event or self._capture is not capture or event.is_set():
                return False
            # This is an observation, not an atomic promise about future faults.
            capture.check_passive_current()
            if _passive_ended(event):
                return False
            accepted = True
            return True

        try:
            return sink(permit) is True and accepted
        finally:
            allowed = False

    def _run(self, event, review_lease=None):
        scope = getattr(event, "supervision", None)
        capture = None
        closed = True
        error_hint = "语音已停止：未能打开麦克风或完成识别。"
        expired = False
        try:
            capture = self._start_capture(event)
            with self._lock:
                if _passive_ended(event):
                    return
                if isinstance(capture, Capture):
                    capture.check_passive_current()
                self._capture = capture
                self._stage, self._hint = "wake", _WAKE_HINT
            onset = last_voiced = None
            preview = None
            preview_allowed = False
            consumed = 0
            preview_announced = False
            confirmed_followup = False
            speech_witness, speech_guarded = None, False
            current_draft = invited_draft = None
            standby_hint = _WAKE_HINT
            buffer = Utterances()
            deadline = 0.0
            followup_can_stop = False
            weak_wake_hint = False  # Presentation only; not a permission or a capture state.
            stop_scope = None
            while not _passive_ended(event):
                chunk = capture.read_chunk(timeout=.25)
                if _passive_ended(event):
                    break
                # The deadline gates speech onset, not its final syllable
                # or recognition. A short, broken onset is not a sentence:
                # do not let a click preserve the invitation across a gap.
                # A close-spaced onset may still reach MIN_VOICED; a confirmed
                # turn or an oversize discard must run to its normal boundary.
                if (deadline and self._clock() >= deadline and not buffer.discard
                        and (not buffer.frames or (buffer.voiced < MIN_VOICED
                                                  and buffer.quiet >= FOLLOW_ONSET_QUIET))):
                    deadline = 0.0
                    preview_allowed = False
                    followup_can_stop = False
                    stop_scope = None
                    with self._lock:
                        if not _passive_ended(event):
                            self._stage, self._hint = "wake", "未收到后续指令。请先单独说「你好虚空」，等「请说指令」再说整句。"
                    buffer = Utterances()
                if chunk is None:
                    continue
                discarding = buffer.discard
                starting = not buffer.frames and not discarding
                pcm = buffer.feed(chunk)
                if starting and buffer.frames and not buffer.quiet:
                    speech_witness, speech_guarded = None, False
                    if deadline and confirmed_followup and self._bind_dsh_onset is not None:
                        # Bind before recognition can block. A missing proof rejects the final;
                        # it must not become a correction of whichever task is current later.
                        speech_guarded = True
                        def bind(permit):
                            nonlocal speech_witness
                            speech_witness = self._bind_dsh_onset(permit)
                            return speech_witness is not None
                        with self._lock:
                            self._with_passive_permit_locked(event, capture, bind)
                if self._timeline is not None and buffer.frames and not buffer.quiet:
                    # The VAD already classified this frame. Do not count pre-roll,
                    # interior pauses or the silence that finalizes the utterance.
                    last_voiced = getattr(capture, "frame_observed_ns", None)
                    if starting:
                        onset = last_voiced
                if deadline and preview_allowed:
                    # VAD owns the bounded frame list, including pre-roll. Only
                    # feed new frames. A discarded or short turn cannot leak
                    # recognizer state into the next attempt.
                    if not buffer.frames:
                        preview, consumed = None, 0
                        with self._lock:
                            self._partial = ""
                    elif buffer.voiced >= MIN_VOICED and len(buffer.frames) - consumed >= 8:
                        try:
                            if preview is None:
                                preview = self._preview_factory()
                            text = preview.feed(b"".join(buffer.frames[consumed:]))
                            consumed = len(buffer.frames)
                        except Exception:
                            # Preview is optional. The original complete PCM
                            # path below remains the sole command decoder.
                            preview, preview_allowed, text = None, False, ""
                        with self._lock:
                            if _passive_ended(event):
                                break
                            if isinstance(capture, Capture):
                                capture.check_passive_current()
                            self._partial = text
                            # One content-free invalidation per follow-up. Reserve
                            # the turn even if mute or overflow discards its end.
                            if text and self._timeline is not None and not preview_announced:
                                self._utterance += 1
                                preview_announced = True
                                self._timeline.record(self._utterance, "voice", "preview",
                                                      capture=event.timeline_capture)
                        del text
                if deadline and discarding and not buffer.discard:
                    # Only reset after the oversize turn's trailing silence.
                    # A discarded suffix must never become a fresh utterance.
                    deadline = 0.0
                    preview_allowed = False
                    followup_can_stop = False
                    stop_scope = None
                    buffer = Utterances()
                    with self._lock:
                        if not _passive_ended(event):
                            if (preview_announced and self._signal is event
                                    and self._capture is capture):
                                if isinstance(capture, Capture):
                                    capture.check_passive_current()
                                # Presentation cleanup for the reserved preview,
                                # never a decoded turn or a statement about release.
                                self._timeline.record(self._utterance, "voice", "preview_discarded",
                                                      capture=event.timeline_capture)
                            if review_lease is not None:
                                self._review.revoke(review_lease)
                            self._stage, self._hint = "wake", "指令过长，已丢弃整句。请重新说唤醒词。"
                    preview_announced = False
                if not pcm:
                    continue
                with self._lock:
                    if _passive_ended(event):
                        break
                    self._stage, self._hint = "decoding", "正在本机识别语音。"
                if self._timeline is not None:
                    if not preview_announced:
                        self._utterance += 1
                    preview_announced = False
                    self._timeline.record(self._utterance, "voice",
                                          "speech" if onset is not None else "untimed", onset,
                                          last_voiced_ns=last_voiced, capture=event.timeline_capture)
                following = bool(deadline)
                acoustic = None
                if self._detect_wake is not None and not following:
                    acoustic = self._detect_wake(pcm)
                    if _passive_ended(event):
                        break
                    if acoustic is None:
                        del pcm
                        with self._lock:
                            if not _passive_ended(event):
                                self._stage, self._hint = "wake", standby_hint
                        continue
                spoken = self._decode(pcm)
                del pcm
                if (type(spoken) is not str or len(spoken) > 2000
                        or any(c != "\t" and unicodedata.category(c) in {"Cc", "Cf", "Cs", "Zl", "Zp"}
                               for c in spoken)):
                    spoken, picked = "", None
                elif self._detect_wake is not None and not following:
                    picked = decide_wake(spoken, acoustic, require_acoustic=True)
                else:
                    picked = match_wake(spoken)
                if following and not any(unicodedata.category(ch)[0] in "LNS" for ch in spoken):
                    spoken, picked = "", None
                with self._lock:
                    if _passive_ended(event):
                        break
                    # PortAudio stays open in passive mode. A known overflow
                    # during synchronous recognition must not publish a draft
                    # or trigger a voice stop from this now-invalid capture.
                    if isinstance(capture, Capture):
                        capture.check_passive_current()
                    if self._timeline is not None:
                        # Read-only cue, never an instruction or authorization.
                        cue = classify_order_cue(spoken) if following and confirmed_followup and spoken else None
                        self._timeline.record(self._utterance, "voice", "decoded" if spoken else "empty",
                                              order_cue=cue, capture=event.timeline_capture)
                    command = picked.command if picked else (spoken.strip() if following else None)
                    if picked and picked.capture_next:
                        standby_hint = _WAKE_HINT
                        # A configured acoustic-only reaction is ambiguous. It
                        # may invite an editable draft, never authorize Stop.
                        # Text from the already-open follow-up cannot upgrade
                        # that trust: no independent acoustic hit ran there.
                        if not following:
                            weak_wake_hint = getattr(picked, "source", None) == "acoustic_followup"
                            followup_can_stop = (self._detect_wake is None or picked.source == "agreement")
                            if self._bind_passive_stop is not None:
                                stop_scope = (self._bind_passive_stop()
                                              if followup_can_stop and isinstance(capture, Capture) else None)
                                followup_can_stop = stop_scope is not None
                        elif self._bind_passive_stop is not None:
                            # An inner wake without fresh acoustic eligibility never renews the scope.
                            stop_scope, followup_can_stop = None, False
                        # Never confuse device backlog with the fresh turn
                        # we are about to invite. Legacy test fixtures can be
                        # memory-only; production Capture authenticates the boundary.
                        arm = getattr(capture, "arm_followup", None)
                        if arm is not None:
                            arm()
                        if review_lease is not None and not following and picked.source=="acoustic_followup":
                            self._review.offer(review_lease,spoken,acoustic)
                        # Only a fresh, confirmed wake permits visible preview.
                        # Never show standby audio or an acoustic-only guess.
                        confirmed_followup = not following and not weak_wake_hint
                        # Bind the already-staged passive draft at a fresh,
                        # confirmed wake. This variable never crosses captures.
                        invited_draft = current_draft if confirmed_followup else None
                        preview_allowed = self._preview_factory is not None and confirmed_followup
                        preview, consumed = None, 0
                        buffer = Utterances(followup=True)
                        deadline = self._clock() + FOLLOW_SECONDS
                        self._stage = "instruction"
                        self._instruction_prompt = "possible" if weak_wake_hint else "speak"
                        if followup_can_stop:
                            self._hint = "第 2 步：请说指令。请说完整一句，普通内容只生成听写草稿。"
                            if scope:
                                self._hint = "监督模式，请说指令。计算会直接执行，其他内容仅听写。"
                        else:
                            prompt = ("可能听到了唤醒词。请说完整一句。" if weak_wake_hint
                                      else "第 2 步：请说指令。请说完整一句。")
                            self._hint = prompt + "本轮只尝试听写，不会自动发送。要停止任务，请点「停止任务」。"
                    elif command:
                        if review_lease is not None:
                            self._review.revoke(review_lease)
                        deadline = 0.0
                        buffer = Utterances()  # normal exact wake mode again
                        stop = command.strip().rstrip("。！!，,")
                        stop_allowed = following and followup_can_stop
                        followup_can_stop = False
                        request_stop, stop_scope = stop_scope, None
                        if stop in STOPS and not following:
                            # Standby cuts at 570 ms; an apparent complete
                            # stop can be a prefix before a later "不要停".
                            # This turn must never act or arm its own follow-up.
                            standby_hint = _STANDBY_STOP_HINT
                            self._stage, self._hint = "wake", standby_hint
                            continue
                        standby_hint = _WAKE_HINT
                        if stop in STOPS and not stop_allowed:
                            self._stage, self._hint = "wake", (
                                "本轮没有发出语音停止请求。请点「停止任务」。"
                                if self._bind_passive_stop is not None else
                                "未确认唤醒，没有发出语音停止请求。请用「停止任务」。")
                            continue
                        if (following and self._withdraw_passive is not None
                                and stop == _WITHDRAW_PASSIVE_DRAFT):
                            old = invited_draft
                            invited_draft = None
                            withdrawn = (
                                confirmed_followup and old is not None
                                and self._draft_publication is old
                                and self._with_passive_permit_locked(
                                    event, capture, lambda permit: self._withdraw_passive(old, permit))
                            )
                            if withdrawn:
                                self._draft_publication = current_draft = None
                            hint = ("已撤回尚未填入的听写草稿。其他任务未变。"
                                    if withdrawn else "没有撤回听写草稿。草稿可能已取用或变化，未修改。")
                        elif stop in STOPS:
                            if self._bind_passive_stop is None:
                                requested = self._stop_task()
                            else:
                                requested = request_stop is not None and self._with_passive_permit_locked(
                                    event, capture, request_stop
                                )
                            hint = ("已发出停止请求，请查看任务回执。" if requested
                                    else "没有发出停止请求，请查看任务状态。")
                        elif (scope and following and confirmed_followup
                              and scope.matches(command)):
                            accepted = self._with_passive_permit_locked(
                                event, capture, lambda permit: scope.submit(command, permit))
                            hint = ("监督模式已接收计算指令，请查看桌宠回执。" if accepted else
                                    "本次计算未启动，请检查任务和监督状态。")
                        else:
                            staged = self._publish_passive_locked(command, event, capture, witness=speech_witness,
                                                                  guarded=speech_guarded)
                            current_draft = self._draft_publication if staged else None
                            hint = (_DRAFT_STAGED_HINT if staged
                                    else "没有生成听写草稿。请先单独说「你好虚空」，再重试。")
                        self._stage, self._hint = "wake", hint
                    else:
                        if following:
                            # Even an empty final consumes the one invited turn.
                            # Give feedback only after an invited turn, never after standby audio.
                            standby_hint = _EMPTY_FOLLOWUP_HINT
                            deadline = 0.0
                            followup_can_stop = False
                            stop_scope = None
                            buffer = Utterances()
                            if review_lease is not None:
                                self._review.revoke(review_lease)
                        self._stage, self._hint = "wake", standby_hint
        except MicrophoneSessionExpired:
            expired = True
        except MicrophoneTeardownError:
            # Capture.start can fail while closing a late permission grant,
            # before it returns a capture to this worker.
            closed = False
        except MicrophoneOverflow:
            error_hint = "语音输入中断，听写已停止。如有已生成的草稿，可核对后手动发送。请重新开启麦克风。"
        except (ASRError, KWSError) as error:
            # Startup validates any configured local models before opening the
            # audio device. Describe the failed dependency, not its raw error.
            if capture is None:
                dependency = ("本机唤醒模型或组件" if isinstance(error, KWSError)
                              else "本机中文转写模型或识别组件")
                error_hint = (dependency + "未就绪；未开启麦克风，也未切换在线服务。"
                              "请核对本机模型和组件，或继续用文字。")
        except MicrophoneUnavailable as error:
            if capture is None:
                if isinstance(error, MicrophoneDriverUnavailable):
                    error_hint = "本机录音组件未安装或无法加载；未开启麦克风。可继续用文字。"
                else:
                    error_hint = "未能开启本机默认麦克风；未开始监听。请检查默认输入设备和录音权限，或继续用文字。"
            else:
                error_hint = "麦克风输入不可用，听写已停止。如有已生成的草稿，可核对后手动发送。请重新开启麦克风。"
        except Exception:
            pass  # Never surface driver or model exception text.
        finally:
            if self._timeline is not None:
                self._timeline.end_voice_capture(event.timeline_capture)
            if scope:
                scope.end()
            if review_lease is not None:
                self._review.revoke(review_lease)
            if capture is not None:
                with self._lock:
                    self._partial = ""
                    self._stage, self._hint = "releasing", "已停用语音指令，正在等待麦克风关闭。"
                try:
                    capture.close()
                except Exception:
                    closed = False
            with self._lock:
                self._control_revision += 1
                if not closed:
                    self._stage = "release_unknown"
                    self._hint = "已拒绝后续语音指令，未确认麦克风硬件已释放。请检查系统麦克风状态。"
                else:
                    self._capture = None
                    if event.is_set():
                        self._stage, self._hint = "off", "麦克风已关闭。"
                    elif expired:
                        self._stage = "expired"
                        self._hint = ("本次语音已到时限。若有草稿，可核对后手动发送。"
                                      if capture is not None else
                                      "本次语音开启请求已到时限，未进入监听。请手动重新开启。")
                    else:
                        self._stage, self._hint = "error", error_hint
