"""钉住 mic.py 每个时间戳所属的时钟域；不打开真实设备。

结论（2026-12-20 复核）：mic.py 里只有两个时钟源。
- 设备钟：PortAudio 的 inputBufferAdcTime / currentTime / Pa_GetStreamTime，
  出现在 TimedScope.floor_s 与 TimedFrame.start_s/end_s/support_*。
- 宿主单调钟：time.monotonic() / time.monotonic_ns()，用于会话时限、
  读取超时、以及把设备阻断投影成 frame_observed_ns。

两者只在 `stamp = arrival - (current - adc)` 一处单向换算，其余每个长度比较
的减数与被减数都来自同一域。下面的用例把这条性质变成可证伪的断言：
如果谁把墙钟时间塞进事件时间戳，或拿宿主时间减设备时间，用例会给出
具体的偏差量（纳秒/秒），而不是静静放过。
"""
from types import SimpleNamespace
import time
import unittest
from unittest.mock import patch

from . import mic
from .deliberate_stop import DeliberateVoiceStop, WINDOW_S
from .test_mic import PortAudio

DEVICE_BASE = 3_600_000.0  # 约 41.7 天：既不等于宿主开机秒数，也不等于墙钟
FRAME_S = 480 / 16000  # 30 ms


class StubClock:
    """可注入的 time 替身：两个时钟各自独立，并记录墙钟有没有被读过。"""

    def __init__(self, monotonic, wall=None, *, wall_as_monotonic=False):
        self._monotonic = float(monotonic)
        self._wall = time.time() if wall is None else float(wall)
        self._wall_as_monotonic = wall_as_monotonic
        self.wall_calls = 0

    def monotonic(self):
        return self._wall if self._wall_as_monotonic else self._monotonic

    def monotonic_ns(self):
        return int(self.monotonic() * 1e9)

    def time(self):
        self.wall_calls += 1
        return self._wall


def _open(driver, **kw):
    with patch.object(mic.importlib, "import_module", return_value=driver):
        return mic.Capture.start(authorized=True, **kw)


class TimedFrameDomain(unittest.TestCase):
    def test_timed_length_is_device_only_and_origin_independent(self):
        """同一段 30 ms 音频，设备钟起点挪到 0.5 s / 3.6e6 s / 1.6e9 s，时长不变。"""
        for base in (0.5, DEVICE_BASE, 1.6e9):
            with self.subTest(base=base):
                driver = PortAudio()
                driver.time = base
                capture = _open(driver)
                try:
                    scope = capture.arm_timed()
                    self.assertEqual(scope.floor_s, base)
                    driver.feed(adc=base + 0.012)
                    frame = capture.read_timed(scope, 0)
                    self.assertEqual(frame.start_s, base + 0.012)
                    self.assertAlmostEqual(frame.end_s - frame.start_s, FRAME_S, delta=1e-6)
                    if base > 1000:
                        # 设备起点与宿主单调钟不是同一个数轴（差值 > 1e6 s）。
                        self.assertGreater(abs(scope.floor_s - time.monotonic()), 1e6)
                finally:
                    capture.close()

    def test_device_clock_on_wall_clock_epoch_is_still_self_consistent(self):
        """即使设备钟起点恰好是墙钟纪元秒，也不与宿主钟相减。"""
        base = time.time()
        driver = PortAudio()
        driver.time = base
        capture = _open(driver)
        try:
            scope = capture.arm_timed()
            self.assertEqual(scope.floor_s, base)
            driver.feed(adc=base + 0.012)
            frame = capture.read_timed(scope, 0)
            self.assertAlmostEqual(frame.end_s - frame.start_s, FRAME_S, delta=1e-6)
        finally:
            capture.close()

    def test_observed_stamp_lands_on_host_monotonic_not_wall(self):
        """frame_observed_ns 只能是宿主单调钟：实测比回调到达早约 30 ms。"""
        driver = PortAudio()
        driver.time = DEVICE_BASE
        capture = _open(driver, stamp_frames=True)
        try:
            driver.cfg["callback"](
                b"\x01\x00" * 480, 480,
                SimpleNamespace(inputBufferAdcTime=DEVICE_BASE + 0.012,
                                currentTime=DEVICE_BASE + 0.042), False)
            before = time.monotonic_ns()
            self.assertEqual(capture.read_chunk(0), b"\x01\x00" * 480)
            after = time.monotonic_ns()
            stamp = capture.frame_observed_ns
            self.assertIsNotNone(stamp)
            # 回调在 before 之前进入，投影再退掉 30 ms 的 ADC 延迟。
            self.assertLessEqual(stamp, before - 30_000_000)
            self.assertGreaterEqual(stamp, before - 45_000_000)
            self.assertLessEqual(stamp, after)
            self.assertLess(_stamp_error_ns(stamp), 10**9)  # 与宿主单调钟同量级
        finally:
            capture.close()

    def test_guard_detects_wall_clock_in_place_of_monotonic_ns(self):
        """反例：把 arrival 换成墙钟纳秒，上面的守门断言会以 ~1.8e18 ns 失败。"""
        base = time.monotonic()
        clock = StubClock(base, wall_as_monotonic=True)  # monotonic_ns() -> 墙钟纳秒
        driver = PortAudio()
        driver.time = DEVICE_BASE
        with patch.object(mic, "time", clock):
            capture = _open(driver, stamp_frames=True)
        try:
            with patch.object(mic, "time", clock):
                driver.cfg["callback"](
                    b"\x01\x00" * 480, 480,
                    SimpleNamespace(inputBufferAdcTime=DEVICE_BASE + 0.012,
                                    currentTime=DEVICE_BASE + 0.042), False)
                capture.read_chunk(0)
            stamp = capture.frame_observed_ns
            self.assertGreater(_stamp_error_ns(stamp), 10**17)
        finally:
            with patch.object(mic, "time", clock):
                capture.close()


class SessionLimitDomain(unittest.TestCase):
    def test_session_limit_is_host_monotonic_and_never_reads_wall_clock(self):
        clock = StubClock(time.monotonic())
        driver = PortAudio()
        with patch.object(mic, "time", clock):
            capture = _open(driver, seconds=30)
        try:
            self.assertEqual(clock.wall_calls, 0)
            self.assertLessEqual(capture._deadline - time.monotonic(), 30.0)
            self.assertGreater(capture._deadline - time.monotonic(), 20.0)
        finally:
            capture.close()

    def test_guard_detects_wall_clock_session_limit(self):
        """反例：时限若建立在墙钟上，_deadline 与宿主单调钟会差约 1.8e9 s。"""
        clock = StubClock(time.monotonic(), wall_as_monotonic=True)
        driver = PortAudio()
        with patch.object(mic, "time", clock):
            capture = _open(driver, seconds=30)
        try:
            self.assertGreater(capture._deadline - time.monotonic(), 10**8)
        finally:
            with patch.object(mic, "time", clock):
                capture.close()


class StopWindowDomain(unittest.TestCase):
    def test_stop_window_uses_audio_clock_only(self):
        """5 s 停止窗口按音频钟算：两个钟起点差 3.6e6 s 也不影响判定。"""
        task = "0123456789abcdef01234567"
        key = object()
        floor = DEVICE_BASE
        clock = StubClock(1000.0)  # 宿主钟比设备钟小 3.599e6 s
        gate = DeliberateVoiceStop(enabled=True, clock=clock.monotonic)
        grant = gate.arm_from_visible_control(task, key, audio_floor=floor)
        self.assertIsNotNone(grant)
        accepted = gate.final_task_id(
            task, key, grant, "停止", whole_final=True,
            start_s=floor + 0.100, end_s=floor + 4.900)
        self.assertEqual(accepted, task)
        grant = gate.arm_from_visible_control(task, key, audio_floor=floor)
        self.assertIsNotNone(grant)
        rejected = gate.final_task_id(
            task, key, grant, "停止", whole_final=True,
            start_s=floor + 0.100, end_s=floor + 5.001)
        self.assertIsNone(rejected)


def _stamp_error_ns(stamp):
    """事件时间戳与宿主单调钟的偏差；墙钟混入时会是 1e18 量级。"""
    return abs(stamp - time.monotonic_ns())


if __name__ == "__main__":
    unittest.main()
