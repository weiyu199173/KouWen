"""In-process integration only: actual Host + local synthetic capture/control.

Never imported by the app. No HTTP/UI/CLI injection route and no device. The
recording fixture owns its simulated ADC timestamps; product Capture does not
yet furnish the equivalent provenance to VoiceController.
"""
from dataclasses import dataclass, field
from pathlib import Path
import struct
import tempfile
import threading
import unittest

from .assistant import Assistant
from .execution.calculator import Unsupported, _run
from .host import Host
from .voice.controller import FRAME_SAMPLES, FOLLOW_SILENT_END, Utterances
from .voice.deliberate_stop import DeliberateVoiceStop, WINDOW_S

FRAME_S = .030
LOUD = struct.pack("<h", 900) * FRAME_SAMPLES
QUIET = bytes(FRAME_SAMPLES * 2)


@dataclass(frozen=True)
class _Frame:
    capture: object
    index: int
    start: float
    end: float
    pcm: bytes


class _SyntheticCapture:
    """A recording-clock source only for this fixture, not input from JSON/ASR."""
    def __init__(self):
        self.key = object()
        self.index = 0

    @property
    def now(self):
        return 150.0 + self.index * FRAME_S

    def record(self, voiced):
        start = self.now
        self.index += 1
        return _Frame(self.key, self.index, start, self.now, LOUD if voiced else QUIET)


@dataclass
class _Armed:
    task_id: str
    grant: object
    floor: float
    buffer: Utterances = field(default_factory=lambda: Utterances(followup=True))
    first: _Frame | None = None
    prior: _Frame | None = None
    decoding: bool = False


class _TrustedTestBoundary:
    def __init__(self, host, decode_local, clock):
        self.host = host
        self.capture = _SyntheticCapture()
        self._decode = decode_local
        self._gate = DeliberateVoiceStop(enabled=True, clock=clock)
        self._armed = None

    def _clear_locked(self):
        self._armed = None
        self._gate.revoke()

    def _acting_id_locked(self):
        task = self.host.task
        if (self.host._closing or self.host.phase != "acting" or task is None
                or self.capture is None or self.host.cancel.is_set()):
            self._clear_locked()
            return None
        if self._armed is not None and self._armed.task_id != task.id:
            self._clear_locked()
        return task.id

    def press_visible_control(self, rendered_task_id):
        """Test harness' deliberate native-control injection; not Host.command."""
        with self.host.lock:
            task_id = self._acting_id_locked()
            if task_id is None or rendered_task_id != task_id:
                return False
            floor = self.capture.now
            grant = self._gate.arm_from_visible_control(task_id, self.capture.key, audio_floor=floor)
            if grant is None:
                return False
            self._armed = _Armed(task_id, grant, floor)
            return True

    def disconnect(self):
        with self.host.lock:
            self.capture = None
            self._clear_locked()

    def read_frame(self, frame):
        # Collect provenance in the task lock but always decode *outside* it:
        # manual stop and worker completion must not wait for recognition.
        with self.host.lock:
            task_id = self._acting_id_locked()
            armed = self._armed
            if (task_id is None or armed is None or armed.decoding
                    or type(frame) is not _Frame or frame.capture is not self.capture.key
                    or frame.start <= armed.floor):
                return False
            if (frame.end-armed.floor >= WINDOW_S
                    or (armed.prior is not None and
                        (frame.index != armed.prior.index+1 or frame.start != armed.prior.end))):
                self._clear_locked()
                return False
            if armed.first is None:
                armed.first = frame
            armed.prior = frame
            pcm = armed.buffer.feed(frame.pcm)
            if pcm is None:
                return False
            armed.decoding = True
        try:
            text = self._decode(pcm)
        except Exception:
            with self.host.lock:
                if armed is self._armed:
                    self._clear_locked()
            return False
        with self.host.lock:
            active = self._acting_id_locked()
            if active is None or armed is not self._armed:
                return False
            stop_id = self._gate.final_task_id(
                active, frame.capture, armed.grant, text, whole_final=True,
                start_s=armed.first.start, end_s=frame.end,
            )
            self._clear_locked()
            # Same lock as the check; intentionally never stop_current().
            return stop_id is not None and self.host.stop(stop_id)


class _BlockedNative:
    """The real calculator executor waits here; no external app or submitted input."""
    def __init__(self):
        self.entered = threading.Event()
        self.release = threading.Event()
        self.closed = threading.Event()

    def open_fresh(self, check):
        self.entered.set()
        if not self.release.wait(2):
            raise AssertionError("fixture did not release native driver")
        check()  # Real executor computes status from the Host cancellation event.
        raise Unsupported("隔离夹具，不接触本机计算器。")

    def close(self):
        self.closed.set()


class TrustedVoiceStopHostTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.drivers = []
        self.addCleanup(self._release_drivers)
        self.host = Host(Assistant(Path(tmp.name)/"state.sqlite3"), self._executor)
        self.now = 10.0
        self.boundary = _TrustedTestBoundary(self.host, lambda _:"立即停止", lambda:self.now)

    def _release_drivers(self):
        for driver in self.drivers:
            driver.release.set()
        worker = self.host._worker
        if worker is not None:
            worker.join(2)

    def _executor(self, a, op, b, *, approved, cancelled, on_event):
        return _run(a, op, b, approved, cancelled, on_event, lambda:self.drivers[-1])

    def _prepare(self):
        self.assertTrue(self.host.command({"kind":"text","text":"算 27×13"}))
        return self.host.snapshot()["taskId"]

    def _start(self, tid=None):
        driver = _BlockedNative()
        self.drivers.append(driver)
        tid = tid or self._prepare()
        self.assertTrue(self.host.approve(tid))
        self.assertTrue(driver.entered.wait(2))
        return tid, driver

    def _end(self, driver):
        driver.release.set()
        self.host._worker.join(2)
        self.assertTrue(driver.closed.is_set())

    def _frames(self, *, trailing=FOLLOW_SILENT_END):
        capture = self.boundary.capture
        return [capture.record(v) for v in ([True]*12 + [False]*trailing)]

    def _submit(self, frames):
        return [self.boundary.read_frame(f) for f in frames]

    def _still_acting(self, tid):
        state = self.host.snapshot(native=True)
        self.assertEqual((state["phase"],state["taskId"]),("acting",tid))
        self.assertFalse(self.host.cancel.is_set())

    def test_only_explicit_local_window_reaches_exact_task_stop_and_real_receipt(self):
        tid = self._prepare()
        self.assertFalse(self.boundary.press_visible_control(tid))  # not acting yet
        tid, driver = self._start(tid)
        self.assertFalse(self.host.command({"kind":"voice_stop","taskId":tid,"text":"立即停止"}))
        self.assertFalse(any(self._submit(self._frames())))  # passive sound alone
        stale = self._frames()  # recorded by the same device before the press
        self.assertFalse(self.boundary.press_visible_control("f"*24))
        self.assertTrue(self.boundary.press_visible_control(tid))
        self.assertFalse(self.boundary.press_visible_control(tid))
        self.assertFalse(any(self._submit(stale)))
        live = self._frames()
        self.assertFalse(any(self._submit(live[:-1])))
        self._still_acting(tid)
        self.assertTrue(self.boundary.read_frame(live[-1]))
        self.assertFalse(self.boundary.read_frame(live[-1]))
        state = self.host.snapshot(native=True)
        self.assertEqual((state["phase"],state["taskId"]),("stopping",tid))
        self.assertTrue(self.host.cancel.is_set())
        self.assertFalse(state["receipt"] and state["receipt"].get("stopConfirmed"))
        self._end(driver)
        receipt = self.host.snapshot(native=True)["receipt"]
        self.assertEqual((receipt["taskId"],receipt["status"],receipt["submittedCount"]),(tid,"stopped",0))
        self.assertTrue(receipt["stopRequested"])
        self.assertTrue(receipt["stopConfirmed"])

    def test_denied_final_ends_window_without_later_ambient_stop(self):
        tid, _ = self._start()
        for text in ("不要立即停止", "屏幕写着立即停止", "立即停止？", "你好叩问"):
            with self.subTest(text=text):
                self.boundary._decode = lambda _,t=text:t
                self.assertTrue(self.boundary.press_visible_control(tid))
                self.assertFalse(any(self._submit(self._frames())))
                self._still_acting(tid)
                self.boundary._decode = lambda _:"立即停止"
                self.assertFalse(any(self._submit(self._frames())))
                self._still_acting(tid)

    def _pending_decode(self):
        entered, release = threading.Event(),threading.Event()
        def delay(_):
            entered.set()
            if not release.wait(2):
                raise AssertionError("fixture decode blocked")
            return "立即停止"
        self.boundary._decode = delay
        frames = self._frames()
        answers = []
        thread = threading.Thread(target=lambda: answers.extend(self._submit(frames)),daemon=True)
        self.addCleanup(thread.join,2)
        self.addCleanup(release.set)
        thread.start()
        self.assertTrue(entered.wait(2))
        return thread,release,answers

    def test_manual_stop_inflight_decode_and_stale_a_cannot_stop_or_revoke_b(self):
        task_a, native_a = self._start()
        self.assertTrue(self.boundary.press_visible_control(task_a))
        decoder, release, answers = self._pending_decode()
        self.assertTrue(self.host.command({"kind":"stop","taskId":task_a}))
        self.assertTrue(decoder.is_alive())
        self.assertEqual(self.host.snapshot()["phase"],"stopping")
        self._end(native_a)
        task_b, native_b = self._start()
        self.assertNotEqual(task_a,task_b)
        self.assertFalse(self.boundary.press_visible_control(task_a))  # stale button
        self.assertTrue(self.boundary.press_visible_control(task_b))
        release.set()
        decoder.join(2)
        self.assertFalse(any(answers))
        self._still_acting(task_b)
        self.boundary._decode = lambda _:"立即停止"
        self.assertTrue(any(self._submit(self._frames())))
        self.assertEqual(self.host.snapshot()["phase"],"stopping")
        self._end(native_b)
        self.assertEqual(self.host.snapshot()["receipt"]["taskId"],task_b)

    def test_late_final_after_disconnect_cannot_act(self):
        tid, _ = self._start()
        self.assertTrue(self.boundary.press_visible_control(tid))
        decoder, release, answers = self._pending_decode()
        self.boundary.disconnect()
        release.set()
        decoder.join(2)
        self.assertFalse(any(answers))
        self.assertFalse(self.boundary.press_visible_control(tid))
        self._still_acting(tid)
        self.assertTrue(self.host.command({"kind":"stop","taskId":tid}))
        self.assertEqual(self.host.snapshot()["phase"],"stopping")

    def test_matching_final_after_expiry_cannot_act_even_with_early_adc(self):
        tid, _ = self._start()
        self.assertTrue(self.boundary.press_visible_control(tid))
        decoder, release, answers = self._pending_decode()
        self.now += WINDOW_S
        release.set()
        decoder.join(2)
        self.assertFalse(any(answers))
        self._still_acting(tid)

    def test_foreign_capture_frames_and_dropped_real_block_cannot_form_a_final(self):
        tid, _ = self._start()
        self.assertTrue(self.boundary.press_visible_control(tid))
        foreign = _SyntheticCapture()
        self.assertFalse(any(self._submit([foreign.record(True) for _ in range(12)])))
        live = self._frames()
        self.assertFalse(any(self._submit(live[:4]+live[5:])))
        self.assertFalse(any(self._submit(self._frames())))
        self._still_acting(tid)
