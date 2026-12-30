"""Explicit-consent, short-lived local PortAudio input. No network or file I/O."""
from __future__ import annotations

from array import array
from collections import deque
from dataclasses import dataclass, field
import importlib
import math
import sys
import threading
import time


RATE = 16000
BLOCK_MS = 30
SAMPLES = RATE * BLOCK_MS // 1000
BYTES_PER_CHUNK = SAMPLES * 2
MAX_QUEUE = 16  # 480 ms
MAX_DIRECT_QUEUE = 32  # 960 ms bounded SPSC buffer, normally near empty
SESSION_LIMIT = 30.0
ORDINARY_LONG_CAPTURE_LIMIT = 60.0  # distinct explicitly approved one-utterance ordered audio preview
LOCAL_WAKE_PREVIEW_LIMIT = 90.0  # explicitly authorized local ordered-only wake QA
SUPERVISED_LIMIT = 300.0
# Numerical tolerance for ADC boundary comparisons only; never snap/rewrite
# a timestamp. 1 us is far less than one 48 kHz input sample (~20.8 us).
_ADC_EPS = 1e-6
_FIR_HISTORY = 30
_RELEASE_UNKNOWN = "尚未确认系统已释放麦克风。"

class MicError(RuntimeError): pass
class MicrophoneClosed(MicError): pass
class MicrophoneSessionExpired(MicrophoneClosed): pass
class MicrophoneOverflow(MicError): pass
class MicrophoneUnavailable(MicError): pass
class MicrophoneDriverUnavailable(MicrophoneUnavailable): pass
class MicrophoneTeardownError(MicError): pass

# Local content-free observations only. Never infer ADC or a particular
# driver condition from an exception's text, and never change admission.
CAPTURE_FAILURE_KINDS=frozenset(("callback_reader_busy","callback_input_overflow","callback_status",
    "callback_frame_count","callback_byte_count","callback_queue_full","driver_finished",
    "sequence_format_or_history","sequence_order","sequence_byte_count","sequence_conversion",
    "reader_frame_contract","unknown"))

def _tag_capture_error(error,kind):
    error.capture_failure_kind=kind
    return error

def _callback_rejection(status,frames,data,expected,queued,limit=MAX_QUEUE):
    # Preserve the original short-circuit validation order. Only a positive
    # PortAudio input-overflow flag supports that specific diagnosis.
    if status:
        try:overflow=getattr(status,"input_overflow",None) is True
        except Exception:overflow=False
        return "callback_input_overflow" if overflow else "callback_status"
    if frames != expected:return "callback_frame_count"
    if len(data) != expected*2:return "callback_byte_count"
    if len(queued)>=limit:return "callback_queue_full"
    return None

@dataclass(frozen=True, slots=True, eq=False)
class TimedScope:
    capture_key: object = field(repr=False)
    floor_s: float
    input_rate: int = RATE


@dataclass(frozen=True, slots=True)
class TimedFrame:
    scope: TimedScope
    start_s: float
    end_s: float  # raw ADC frame end (exclusive)
    support_start_s: float  # oldest real captured sample that could affect this PCM
    support_end_s: float  # exclusive conservative bound of that support
    pcm: bytes = field(repr=False)



@dataclass(frozen=True, slots=True, eq=False)
class SequenceScope:
    """One explicitly admitted local text/chat capture, never a timed scope."""
    capture_key: object = field(repr=False)
    floor: int
    input_rate: int


@dataclass(frozen=True, slots=True)
class SequenceFrame:
    """Callback acceptance order only, NOT a physical timestamp or ADC proof."""
    scope: SequenceScope
    sequence: int
    support_first: int
    support_last: int
    pcm: bytes = field(repr=False)


def _adc_seconds(value):
    if type(value) not in (int, float):
        return None
    try:
        seconds = float(value)
    except OverflowError:
        return None
    return seconds if math.isfinite(seconds) and seconds > 0 else None


def _usable_rate(rate):
    return type(rate) is int and 16000 <= rate <= 96000 and rate % 100 == 0

class Conversion:
    """Native-rate int16 blocks -> deterministic 30 ms, mono little-endian PCM16."""
    def __init__(self, rate):
        if not _usable_rate(rate):
            raise ValueError("unsupported input sample rate")
        self.rate = rate
        self.frames = rate * BLOCK_MS // 1000
        self.history = [0] * _FIR_HISTORY
        self.rows = None
        if rate != RATE:
            # Windowed sinc low-pass before downsampling. Use the same block
            # phase each 30 ms; adjacent blocks share their filter history.
            rings = {}
            rows = []
            for i in range(SAMPLES):
                index, remainder = divmod(i * self.frames, SAMPLES)
                if remainder not in rings:
                    rings[remainder] = self._phase_taps(remainder)
                rows.append((index, rings[remainder]))
            self.rows = tuple(rows)
    def _phase_taps(self, remainder):
        fc = 6900.0 / self.rate
        frac = remainder / SAMPLES
        filt = []
        for k in range(_FIR_HISTORY + 1):
            x = k - _FIR_HISTORY // 2 + frac
            sinc = 2 * fc if x == 0 else math.sin(2 * math.pi * fc * x) / (math.pi * x)
            filt.append(sinc * (.54 - .46 * math.cos(2 * math.pi * k / _FIR_HISTORY)))
        total = sum(filt)
        return tuple(c / total for c in filt)

    def timed_support_shape(self):
        """Audited rational phases and exclusive input index of the last output."""
        if self.rate == RATE and self.frames == SAMPLES and self.rows is None:
            return 0, self.frames
        if (self.rate not in (44100, 48000)
                or self.frames != self.rate * BLOCK_MS // 1000
                or type(self.rows) is not tuple or len(self.rows) != SAMPLES):
            return None
        # For 44.1 kHz there are 1323 input samples and 480 outputs per
        # exact 30ms block, with periodic rational phases (not a float
        # resample clock). Verify the actual index *and* coefficient phase
        # of each row, including index 1320 at i=479. 48 kHz has index 1437.
        phases = {}
        for i, row in enumerate(self.rows):
            index, remainder = divmod(i * self.frames, SAMPLES)
            if remainder not in phases:
                phases[remainder] = self._phase_taps(remainder)
            if row != (index, phases[remainder]):
                return None
        return _FIR_HISTORY, self.rows[-1][0] + 1

    def convert(self, raw):
        if self.rows is None and sys.byteorder == "little": return raw
        block = array("h")
        block.frombytes(raw)
        if self.rows is None:
            block.byteswap()
            return block.tobytes()
        source = self.history + block.tolist()
        values = array("h")
        for index, filt in self.rows:
            newest = index + _FIR_HISTORY
            val = round(sum(source[newest-k] * w for k, w in enumerate(filt)))
            values.append(max(-32768, min(32767, val)))
        self.history = source[-_FIR_HISTORY:]
        if sys.byteorder != "little": values.byteswap()
        return values.tobytes()
    def clear(self):
        self.history = [0] * _FIR_HISTORY

class Capture:
    """A single device/reader, bounded explicit session. No automatic renewal."""
    _active = threading.Lock()

    def __init__(self, cancelled, seconds):
        self._external = cancelled
        self._local = threading.Event()
        self._seconds = seconds
        self._ordered_wake_only = False
        self._ordered_direct_only = False
        self._deadline = float("inf")
        self._cond = threading.Condition()
        self._close_lock = threading.Lock()
        self._read_lock = threading.Lock()
        self._mode_attempt_lock = threading.Lock()
        self._queue = deque()
        self._callback_sequence = 0
        self._legacy_read_seen = False
        self._timed_attempted = self._sequence_attempted = False
        self._sequence_scope = None
        self._sequence_previous = None
        self._sequence_rows = None
        self._sequence_history = None
        self._sequence_shape = None
        self._sequence_fault = False
        self._sequence_failure_kind = None
        self._stamp_frames = False
        self.frame_observed_ns = None
        self._follow_after = None
        self._capture_key = object()
        self._point_only=False
        self._point_observer=None
        self._timed_scope = None
        self._timed_shape = None
        self._timed_previous = None
        self._timed_rows = None
        self._timed_history = None
        self._timed_fault = False
        self._stream = None
        self._release_unknown = False
        self._fault = None
        self._conversion = None
        self._owns_slot = True

    def _stop_requested(self):
        return self._local.is_set() or (self._external is not None and self._external.is_set())

    def _ended(self):
        return self._stop_requested() or time.monotonic() >= self._deadline

    def _ensure_live(self):
        if self._stop_requested():
            raise MicrophoneClosed("麦克风输入已停止。")
        fault=self._fault
        if fault is not None:
            error=fault[0](fault[1])
            if len(fault)==3:error=_tag_capture_error(error,fault[2])
            raise error
        if time.monotonic() >= self._deadline:
            raise MicrophoneSessionExpired("本次麦克风会话已到时限。")

    @classmethod
    def start(cls, *, authorized=False, cancelled=None, seconds=SESSION_LIMIT, stamp_frames=False,
              request_deadline=None, local_ordered_wake=False):
        """Open after consent; an absolute monotonic deadline can only shorten capture."""
        if authorized is not True:
            raise MicrophoneUnavailable("请先主动开启本次麦克风输入。")
        supervised = getattr(cancelled, "supervision", None) is not None and request_deadline is not None
        if type(local_ordered_wake) is not bool or (local_ordered_wake and
                (supervised or stamp_frames is not False or cancelled is None or request_deadline is None)):
            raise ValueError("local ordered wake preview requires a distinct bounded capture")
        long_direct=False
        persistent_direct=False
        if seconds is None:
            from desktop.assistant.ordinary_audio_consent import _ListeningCaptureCancel
            if (type(cancelled) is _ListeningCaptureCancel and not supervised and not local_ordered_wake
                    and stamp_frames is False and request_deadline is None):
                persistent_direct=cancelled.claim_unbounded() is True
        # No boolean or existing supervision/local wake grants this
        # independent ceiling. It needs the exact original reserved source.
        if type(seconds) in (int,float) and seconds>SESSION_LIMIT:
            from .ordinary_direct_source import _DirectCaptureCancel
            if type(cancelled) is _DirectCaptureCancel:
                if local_ordered_wake or supervised or stamp_frames is not False or request_deadline is None:
                    raise ValueError("direct ordered capture cannot use another capture mode")
                long_direct=cancelled._claim_long_capture(seconds,request_deadline) is True
        limit = (ORDINARY_LONG_CAPTURE_LIMIT if long_direct else LOCAL_WAKE_PREVIEW_LIMIT if local_ordered_wake
                 else SUPERVISED_LIMIT if supervised else SESSION_LIMIT)
        if not persistent_direct and (type(seconds) not in (int,float) or not 0<seconds<=limit):
            raise ValueError("invalid microphone session limit")
        if cancelled is not None and not hasattr(cancelled, "is_set"):
            raise TypeError("cancelled must be a threading.Event or None")
        if cancelled is not None and cancelled.is_set():
            raise MicrophoneClosed("麦克风请求已取消。")
        if request_deadline is not None:
            if type(request_deadline) not in (int, float) or not 0 <= request_deadline < float("inf"):
                raise ValueError("invalid microphone request deadline")
            if time.monotonic() >= request_deadline:
                raise MicrophoneSessionExpired("本次麦克风会话已到时限。")
        if not cls._active.acquire(blocking=False):
            raise MicrophoneUnavailable("已有麦克风会话；上一会话需要先结束。")
        capture = cls(cancelled,float("inf") if persistent_direct else seconds)
        capture._ordered_wake_only=local_ordered_wake
        capture._ordered_direct_only=long_direct or persistent_direct
        if request_deadline is not None:
            capture._deadline = request_deadline
        capture._stamp_frames = stamp_frames
        try:
            capture._open()
            return capture
        except BaseException as exc:
            capture.close()  # never leave a late permission grant streaming
            if isinstance(exc, (MicError, KeyboardInterrupt, SystemExit)): raise
            raise MicrophoneUnavailable("麦克风不可用。请检查本机录音权限和默认输入设备。") from None

    def _open(self):
        self._ensure_live()
        try: sd = importlib.import_module("sounddevice")
        except (ImportError, OSError):
            raise MicrophoneDriverUnavailable("缺少受支持的本机录音组件。") from None
        self._ensure_live()
        info = sd.query_devices(kind="input")
        self._ensure_live()
        dev = int(info["index"])
        if dev < 0 or info["max_input_channels"] < 1:
            raise MicrophoneUnavailable("没有可用的默认麦克风。")
        rate = float(info["default_samplerate"])
        # A request rejected by the same device is surfaced, not retried by
        # opening other endpoints or changing system audio configuration.
        rate = int(rate) if math.isfinite(rate) and rate.is_integer() and _usable_rate(int(rate)) else RATE
        self._conversion = Conversion(rate)
        sd.check_input_settings(device=dev,channels=1,dtype="int16",samplerate=rate)
        self._ensure_live()
        expected=self._conversion.frames
        def ingest(data, frames, _time, status):
            arrival = time.monotonic_ns() if self._stamp_frames else None
            reduce = False
            if self._ended():
                raise sd.CallbackAbort
            if self._ordered_direct_only and sys.implementation.name=="cpython":
                # The explicitly authorized ordered direct stream is one
                # PortAudio producer, one original reader. CPython deque
                # append/popleft are thread-safe; no consumer adds frames.
                # Never turn an ordinary consumer mutex collision into a
                # microphone disconnect. A notification is best effort;
                # the reader already polls at <=50 ms. Real overflow and
                # invalid data still fail closed, no inserted silence.
                if self._fault is not None:raise sd.CallbackAbort
                rejection=_callback_rejection(status,frames,data,expected,self._queue,MAX_DIRECT_QUEUE)
                if rejection is not None:
                    self._fault=(MicrophoneOverflow,"录音帧不完整，本次语音未采纳。",rejection)
                    raise sd.CallbackAbort
                raw=bytes(data)
                if self._ended():raise sd.CallbackAbort
                # Sequence is reserved before append; a concurrent arm may
                # conservatively discard this startup frame (<= its floor).
                # It never accepts audio from before that callback boundary.
                self._callback_sequence+=1
                self._queue.append((None,raw,None,self._callback_sequence))
                if self._cond.acquire(blocking=False):
                    try:self._cond.notify()
                    finally:self._cond.release()
                if self._ended():raise sd.CallbackAbort
                return
            # Legacy/timed capture still honors its original atomic ADC
            # queue boundary and rejects lock contention without blocking.
            if not self._cond.acquire(blocking=False):
                self._fault = (MicrophoneOverflow,"录音处理来不及，本次语音未采纳。","callback_reader_busy")
                raise sd.CallbackAbort
            try:
                if self._ended(): reduce = True
                elif (rejection:=_callback_rejection(status,frames,data,expected,self._queue)) is not None:
                    self._queue.clear()
                    self._fault=(MicrophoneOverflow,"录音帧不完整，本次语音未采纳。",rejection)
                    reduce=True
                else:
                    # Timestamp belongs to the first captured sample, not
                    # callback arrival (the driver can deliver an old block late).
                    adc = getattr(_time, "inputBufferAdcTime", None)
                    adc = _adc_seconds(adc)
                    # PortAudio currentTime and inputBufferAdcTime share a device
                    # clock. Project the first sample onto the host clock only
                    # for diagnostics. This estimate never grants a stop permit.
                    stamp = None
                    if arrival is not None and adc is not None:
                        current = _adc_seconds(getattr(_time, "currentTime", None))
                        if current is not None and 0 <= current - adc <= 1:
                            stamp = arrival - round((current - adc) * 1e9)
                    self._callback_sequence += 1
                    self._queue.append((adc, bytes(data), stamp, self._callback_sequence))
                self._cond.notify()
            finally:
                self._cond.release()
            if reduce: raise sd.CallbackAbort
        def finished():
            with self._cond:
                if not self._ended() and self._fault is None:
                    self._fault = (MicrophoneUnavailable,"本机已断开麦克风，本次语音未采纳。","driver_finished")
                self._queue.clear()
                self._cond.notify_all()
        self._stream = sd.RawInputStream(device=dev,samplerate=rate,channels=1,dtype="int16",
                                         blocksize=expected,latency="high",
                                         callback=ingest,finished_callback=finished)
        self._ensure_live()
        self._deadline = min(self._deadline, time.monotonic()+self._seconds)
        self._ensure_live()
        self._stream.start()
        self._ensure_live()  # handles permission/cancel race after driver start

    def arm_followup(self):
        """Start a fresh turn at the stream clock, discarding driver backlog."""
        if self._ordered_wake_only or self._ordered_direct_only:raise MicrophoneUnavailable("本次预览仅允许有序文字录音。")
        if not self._read_lock.acquire(blocking=False):
            raise MicError("录音组件只接受一个读取者。")
        try:
            self._ensure_live()
            if self._timed_scope is not None or self._sequence_attempted:
                raise MicError("已启用专用录音，请先关闭此录音。")
            self._follow_after = self._record_clock(error="无法核验录音时间，未接收后续指令。")
            with self._cond:
                self._ensure_live()
                # Reclaim only slots proven to precede the passive boundary.
                # Like read_chunk(), retain the frame exactly at the boundary.
                self._queue = deque(
                    frame for frame in self._queue
                    if frame[0] is None or frame[0] >= self._follow_after
                )
            self._conversion.clear()
            self._ensure_live()
        finally:
            self._read_lock.release()

    def _record_clock(self, *, error="无法核验本机录音时钟。"):
        try:
            stamp = self._stream.time
        except (AttributeError, OSError, RuntimeError) as exc:
            raise MicrophoneUnavailable(error) from exc
        stamp = _adc_seconds(stamp)
        if stamp is None:
            raise MicrophoneUnavailable(error)
        return stamp

    def arm_timed(self, *, pointing=False):
        """Arm one exclusive audited 16/44.1/48 kHz scope on an opened capture.

        Point-only admission is still limited to its previously audited 16/48 kHz.

        The floor uses the same PortAudio clock as inputBufferAdcTime.
        This never requests permissions or opens/reconfigures a device.
        Once armed, close this capture to end the scope; do not switch
        back to passive reading or re-arm on top of a failed scope.
        """
        # Even an unsuccessful/contended timed *attempt* excludes later
        # ordered admission on this same device handle. Never auto-fallback.
        if self._ordered_wake_only or self._ordered_direct_only:raise MicrophoneUnavailable("本次预览不能取得设备时钟或指认范围。")
        with self._mode_attempt_lock:
            if self._sequence_attempted:
                raise MicrophoneUnavailable("不能从本机纯文字录音切换到定时录音。")
            self._timed_attempted=True
        if not self._read_lock.acquire(blocking=False):
            raise MicError("录音组件只接受一个读取者。")
        try:
            self._ensure_live()
            if self._timed_scope is not None or self._sequence_attempted:
                raise MicError("已启用专用录音，请先关闭此录音。")
            unavailable = ("此指认录音流不支持已核验的 16 或 48 kHz 采集时间。"
                           if pointing is True else
                           "此录音流不支持可核验的 16、44.1 或 48 kHz 采集时间。")
            try:
                rate = self._stream.samplerate
            except (AttributeError, OSError, RuntimeError):
                raise MicrophoneUnavailable(unavailable) from None
            shape = self._conversion.timed_support_shape()
            if (shape is None or type(rate) not in (int, float) or rate != self._conversion.rate
                    or (pointing is True and rate == 44100)):
                raise MicrophoneUnavailable(unavailable)
            floor = self._record_clock()
            if math.ulp(floor) > _ADC_EPS / 2:
                raise MicrophoneUnavailable("本机录音时钟精度不足，无法核验采集时间。")
            self._conversion.clear()
            with self._cond:
                self._ensure_live()
                # Free old queue slots before another callback. Never use
                # callback arrival, queue order alone, or a missing timestamp
                # to decide whether a frame was captured before the floor.
                self._queue = deque(
                    item for item in self._queue if item[0] is None or item[0] > floor
                )
                self._point_only = pointing is True
                self._timed_shape = shape
                self._timed_rows = self._conversion.rows  # tuple of immutable rows/taps
                self._timed_history = tuple(self._conversion.history)
                self._timed_scope = TimedScope(self._capture_key, floor, self._conversion.rate)
            return self._timed_scope
        finally:
            self._read_lock.release()

    def arm_sequence(self, *, local_text_only=False):
        """Explicit low-authority callback order for local speech text/chat only.

        New fresh capture only. No ADC time claims, alternate device/format,
        point observer, legacy/timed switching, or scope upgrade. Consent
        precedes Capture.start; floor is accepted callback order, not ADC.
        """
        if local_text_only is not True:
            raise MicrophoneUnavailable("本机纯文字语音模式需要明确选择。")
        with self._mode_attempt_lock:
            if self._timed_attempted or self._sequence_attempted:
                raise MicrophoneUnavailable("不能从其他录音模式切换到本机纯文字语音。")
            self._sequence_attempted=True
        if not self._read_lock.acquire(blocking=False):
            raise MicError("录音组件只接受一个读取者。")
        try:
            self._ensure_live()
            if self._legacy_read_seen or self._follow_after is not None:
                raise MicrophoneUnavailable("不能从其他录音模式切换到本机纯文字语音。")
            try:rate=self._stream.samplerate
            except (AttributeError,OSError,RuntimeError):
                raise MicrophoneUnavailable("本机纯文字录音格式无法核验。") from None
            shape=self._conversion.timed_support_shape()
            if shape is None or type(rate) not in (int,float) or rate!=self._conversion.rate:
                raise MicrophoneUnavailable("本机纯文字录音格式无法核验。")
            self._conversion.clear()
            with self._cond:
                self._ensure_live()
                # Explicit boundary: discard startup backlog once. No
                # assertion that driver samples began at this callback floor.
                self._queue.clear()
                self._sequence_shape=shape
                self._sequence_rows=self._conversion.rows
                self._sequence_history=tuple(self._conversion.history)
                self._sequence_scope=SequenceScope(self._capture_key,self._callback_sequence,self._conversion.rate)
                return self._sequence_scope
        finally:self._read_lock.release()

    def sequence_scope_is_live(self,scope):
        return (type(scope) is SequenceScope and scope is self._sequence_scope
                and not self._sequence_fault and self._fault is None and not self._ended())

    def sequence_boundary(self,scope):
        """Snapshot only received callback order, no device clock or grant.

        A busy/invalid source cannot establish a new fixture boundary.
        This says nothing about driver-buffered physical capture time.
        """
        if self._ordered_direct_only and sys.implementation.name=="cpython":
            # A conservative callback-order floor is a single integer
            # snapshot, not an ADC timestamp or a permission grant.
            n=self._callback_sequence
            return n if (self.sequence_scope_is_live(scope) and type(n) is int
                         and scope.floor<=n<2**53) else None
        if not self._cond.acquire(blocking=False):return None
        try:
            n=self._callback_sequence
            return n if (self.sequence_scope_is_live(scope) and type(n) is int
                          and scope.floor<=n<2**53) else None
        finally:self._cond.release()

    def failure_observation(self):
        """Known capture fault when a reader lost currentness without an exception.

        No device/clock calls. Multiple contradictory fault paths don't
        justify choosing one. This read never provides ongoing authority.
        """
        fault=self._fault
        callback=fault[2] if type(fault) is tuple and len(fault)==3 else None
        sequence=self._sequence_failure_kind
        if fault is not None and callback is None:return None
        if callback is not None and sequence is not None and callback!=sequence:return None
        kind=callback if callback is not None else sequence
        return kind if type(kind) is str and kind in CAPTURE_FAILURE_KINDS else None

    def read_sequence(self, scope, timeout=.20):
        """Strict received callback sequence; no missing audio becomes silence."""
        if type(timeout) not in (int,float) or not 0<=timeout<=1:
            raise ValueError("invalid microphone read timeout")
        if not self._read_lock.acquire(blocking=False):
            raise MicError("录音组件只接受一个读取者。")
        try:
            self._ensure_live()
            if not self.sequence_scope_is_live(scope):
                raise MicrophoneUnavailable("本机纯文字录音范围不可用。")
            def fail(kind):
                self._sequence_fault=True
                self._sequence_failure_kind=kind
                self._queue.clear()
                raise _tag_capture_error(MicrophoneUnavailable("本机纯文字录音格式或帧序已变化，已拒绝本次录音。"),kind)
            try:
                rate=self._stream.samplerate
                conv=self._conversion
                valid=(type(rate) in (int,float) and rate==scope.input_rate
                       and conv.rate==scope.input_rate and conv.frames==scope.input_rate*BLOCK_MS//1000
                       and conv.rows is self._sequence_rows
                       and tuple(conv.history)==self._sequence_history)
            except Exception:valid=False
            remaining_until=time.monotonic()+timeout
            with self._cond:
                if not valid:fail("sequence_format_or_history")
                while True:
                    self._ensure_live()
                    if self._queue:
                        _,raw,_,sequence=self._queue.popleft()
                        if (self._ordered_direct_only and self._sequence_previous is None
                                and type(sequence) is int and sequence<=scope.floor):
                            # A direct callback reserved a sequence before
                            # arm's exact boundary but appended after the
                            # queue was cleared. Startup backlog is not
                            # admitted; later duplicates/gaps still fail.
                            continue
                        expected=(scope.floor if self._sequence_previous is None else self._sequence_previous)+1
                        if type(sequence) is not int or sequence!=expected:fail("sequence_order")
                        if len(raw)!=scope.input_rate*BLOCK_MS//1000*2:fail("sequence_byte_count")
                        break
                    remaining=remaining_until-time.monotonic()
                    if remaining<=0:return None
                    self._cond.wait(min(.05,remaining))
            first=(self._sequence_previous if self._sequence_shape[0] and self._sequence_previous is not None
                   else sequence)
            try:pcm=self._conversion.convert(raw)
            except Exception:
                with self._cond:fail("sequence_conversion")
            self._ensure_live()
            self._sequence_previous=sequence
            self._sequence_history=tuple(self._conversion.history)
            return SequenceFrame(scope,sequence,first,sequence,pcm)
        finally:
            if self._ended() or self._fault is not None or self._sequence_fault:
                self._conversion.clear()
                self._sequence_history=None
            self._read_lock.release()

    def timed_scope_is_live(self, scope):
        """Advisory check for a consumer before using a delayed final result."""
        return (scope is not None and scope is self._timed_scope and not self._timed_fault
                and self._fault is None and not self._ended())

    def _timed_bounds(self, adc, raw, scope):
        def fail():
            self._timed_fault = True
            self._queue.clear()  # read inside the condition lock
            raise MicrophoneUnavailable("录音采集时间缺失或不连续，已拒绝这次录音。")
        prior = self._timed_previous
        if adc is None:
            fail()
        if adc <= scope.floor_s:
            if prior is not None:
                fail()  # after fresh capture starts, an older block breaks ordering
            return None  # startup backlog, including any overlap of the floor
        frames = len(raw)//2
        if len(raw) != 2 * frames or frames != scope.input_rate * BLOCK_MS // 1000:
            fail()  # independently of callback size check
        duration = frames / scope.input_rate
        if ((prior is None and adc - scope.floor_s > duration + _ADC_EPS)
                or (prior is not None and abs(adc-prior[1]) > _ADC_EPS)):
            fail()
        raw_end = adc + duration
        lookback, stop_sample = self._timed_shape
        if not lookback:  # native 16 kHz: no FIR support outside these raw bounds
            return adc, raw_end, adc, raw_end
        # History is initially zeros, then exactly the last authenticated raw
        # block's tail. Use the prior ADC timestamp, not the current ADC minus
        # an assumed delay; round derived support outward.
        start = adc if prior is None else math.nextafter(
            prior[0] + (frames-lookback)/scope.input_rate, -math.inf)
        end = math.nextafter(adc + stop_sample/scope.input_rate, math.inf)
        if start <= scope.floor_s:
            fail()
        return adc, raw_end, start, end

    def seal_timed(self, scope):
        """Deny additional frames and discard backlog after a proven terminal read.

        Readiness is checked against the exact timed scope under the same
        read/queue locks. Call close() for the separate hardware receipt.
        """
        if not self._read_lock.acquire(blocking=False):
            raise MicError("录音组件只接受一个读取者。")
        try:
            with self._cond:
                self._ensure_live()
                if (type(scope) is not TimedScope or scope is not self._timed_scope
                        or self._timed_fault or self._timed_previous is None):
                    raise MicrophoneUnavailable("录音时间范围不可用；未采纳本次录音。")
                self._local.set()
                self._queue.clear()
                self._conversion.clear()
                self._timed_history = None
                self._cond.notify_all()
        finally:
            self._read_lock.release()

    def check_passive_current(self):
        """Reject a known fault or ended capture before using a decoded turn.

        This is a freshness observation, not a device lease. Do not hold
        the callback condition while the recognition worker does this check.
        """
        if self._ordered_wake_only or self._ordered_direct_only:raise MicrophoneUnavailable("本次预览仅允许有序文字录音。")
        self._ensure_live()

    def read_chunk(self, timeout=.20):
        """Return exact PCM16 frame, None if no frame arrives yet, or explicit error."""
        if self._ordered_wake_only or self._ordered_direct_only:raise MicrophoneUnavailable("本次预览仅允许有序文字录音。")
        return self._read(timeout)

    def point_scope_is_live(self,scope):
        return self._point_only and self.timed_scope_is_live(scope)
    def observe_point(self,scope,observer):
        if not self.point_scope_is_live(scope) or self._point_observer is not None:return False
        self._point_observer=observer
        return True
    def forget_point(self,observer):
        if self._point_observer is observer:self._point_observer=None
    def _point_anchor(self,observer,scope):
        # Bound a stream-clock read between host samples; never use callback
        # arrival as the timestamp of recorded audio.
        lo=time.monotonic_ns();v=self._record_clock();hi=time.monotonic_ns()
        observer.anchor(scope,v,lo,hi)
    def read_timed(self, scope, timeout=.20):
        """Return PCM with ADC provenance from this exact armed capture, or None."""
        if type(scope) is not TimedScope:
            raise MicrophoneUnavailable("录音时间范围尚未启用。")
        observer=self._point_observer if self.point_scope_is_live(scope) else None
        if observer:
            try:self._point_anchor(observer,scope)
            except Exception:observer.close();observer=None
        frame=self._read(timeout, scope)
        if observer and observer is self._point_observer:
            try:
                self._point_anchor(observer,scope)
                if frame is not None:
                    from .controller import voiced_pcm
                    observer.audio(scope,frame,voiced_pcm(frame.pcm))
            except Exception:observer.close()
        return frame

    def _read(self, timeout, scope=None):
        if type(timeout) not in (int,float) or not 0 <= timeout <= 1:
            raise ValueError("invalid microphone read timeout")
        if not self._read_lock.acquire(blocking=False):
            raise MicError("录音组件只接受一个读取者。")
        try:
            self._ensure_live()
            if (self._sequence_attempted or scope is not self._timed_scope
                    or (scope is not None and self._timed_fault)):
                raise MicrophoneUnavailable("录音时间范围不可用；请检查当前录音。")
            if scope is None:self._legacy_read_seen=True
            if scope is not None:
                # Verify the armed converter and stream format outside the
                # callback condition lock; never change rate or FIR mid-scope.
                try:
                    rate = self._stream.samplerate
                    conversion = self._conversion
                    valid = (type(rate) in (int, float) and rate == scope.input_rate
                             and conversion.rate == scope.input_rate
                             and conversion.frames == scope.input_rate * BLOCK_MS // 1000
                             and conversion.rows is self._timed_rows
                             and tuple(conversion.history) == self._timed_history)
                except Exception:
                    valid = False
                if not valid:
                    self._timed_fault = True
                    with self._cond:
                        self._queue.clear()
                    raise MicrophoneUnavailable("录音格式或重采样历史已变化，已拒绝这次录音。")
            remaining_until = time.monotonic()+timeout
            with self._cond:
                while True:
                    self._ensure_live()
                    while self._queue:
                        adc, raw, stamp, _ = self._queue.popleft()
                        if scope is not None:
                            bounds = self._timed_bounds(adc, raw, scope)
                            if bounds is not None:
                                break
                        elif self._follow_after is None or (adc is not None and adc >= self._follow_after):
                            break
                    else:
                        remaining = remaining_until-time.monotonic()
                        if remaining <= 0: return None
                        self._cond.wait(min(.05, remaining))
                        continue
                    break
            try:
                pcm = self._conversion.convert(raw)
            except Exception:
                if scope is not None:
                    self._timed_fault = True  # history must never advance after failed conversion
                    raise MicrophoneUnavailable("录音转换未完成，已拒绝这次录音。") from None
                raise
            self._ensure_live()  # a concurrent stop discards in-flight conversion
            if scope is None:
                self.frame_observed_ns = stamp
                return pcm
            self._timed_previous = bounds[:2]  # commit raw provenance only with its converted history
            self._timed_history = tuple(self._conversion.history)
            return TimedFrame(scope, *bounds, pcm)
        finally:
            if self._ended() or self._fault is not None or self._timed_fault:
                self._conversion.clear()
                self._timed_history = None
            self._read_lock.release()

    def request_stop(self):
        """Immediately deny further frames; call close on a worker for the receipt."""
        self._local.set()
        with self._cond:
            self._queue.clear()
            self._cond.notify_all()

    def close(self):
        """Discard queued audio and release the microphone; may block on the driver."""
        self.request_stop()
        with self._close_lock:
            if self._release_unknown:
                raise MicrophoneTeardownError(_RELEASE_UNKNOWN)
            if self._stream is not None:
                try: self._stream.abort()
                except Exception: pass  # even abort failure still requires closing
                try: self._stream.close(ignore_errors=False)
                except Exception:
                    # sounddevice drops its native pointer even on a close error.
                    # A second call cannot prove release; keep the process-wide slot.
                    self._release_unknown = True
                    raise MicrophoneTeardownError(_RELEASE_UNKNOWN) from None
                self._stream=None
            if self._conversion is not None and self._read_lock.acquire(blocking=False):
                try:
                    self._conversion.clear()
                    self._timed_history = self._sequence_history = None
                finally: self._read_lock.release()
            if self._owns_slot:
                self._owns_slot=False
                self._active.release()

    def __enter__(self): return self
    def __exit__(self, *exc):
        self.close()

