"""Known PortAudio capture faults invalidate a late passive ASR result."""
import threading
import unittest
from unittest.mock import patch

from . import mic
from .controller import VoiceController, FOLLOW_SILENT_END, SILENT_END
from .test_controller import LOUD, QUIET, wait
from .test_mic import Abort, PortAudio


class PassiveCaptureFaultTest(unittest.TestCase):
    def test_queue_overflow_during_recognition_discards_late_transcript(self):
        for overflow in (False, True):
            with self.subTest(overflow=overflow):
                driver = PortAudio()
                started = threading.Event()
                decode_entered = threading.Event()
                resume_decode = threading.Event()
                drafts = []
                opened = []

                def start(event):
                    with patch.object(mic.importlib, "import_module", return_value=driver):
                        opened.append(mic.Capture.start(authorized=True, cancelled=event))
                    started.set()
                    return opened[0]

                def decode(_):
                    decode_entered.set()
                    if not resume_decode.wait(2):
                        raise RuntimeError("test synchronization error")
                    return "你好虚空，把当前表格标题写到草稿"

                voice = VoiceController(start, decode, lambda text: drafts.append(text) or True,
                                        lambda: self.fail("unexpected stop"))
                self.assertTrue(voice.toggle())
                try:
                    self.assertTrue(started.wait(2))
                    # Feed one block at a time until ASR explicitly blocks.
                    for frame in [LOUD] * 8 + [QUIET] * SILENT_END:
                        with opened[0]._cond:
                            driver.feed(frame)
                        wait(lambda: not opened[0]._queue)
                    self.assertTrue(decode_entered.wait(2))
                    if overflow:
                        for _ in range(mic.MAX_QUEUE):
                            driver.feed(QUIET)
                        with self.assertRaises(Abort):
                            driver.feed(QUIET)
                    resume_decode.set()
                    if overflow:
                        wait(lambda: voice.view()["stage"] == "error")
                        self.assertEqual(drafts, [])
                        self.assertIn("输入中断", voice.view()["hint"])
                    else:
                        wait(lambda: bool(drafts))
                        self.assertEqual(drafts, ["把当前表格标题写到草稿"])
                finally:
                    resume_decode.set()
                    voice.mute().join(2)

    def test_followup_stop_rejects_known_fault_and_keeps_correction_editable(self):
        for text, overflow, expected in (
            ("停止", True, []),
            ("停止", False, [("stop", None)]),
            ("停止，但不要停", False, [("draft", "停止，但不要停")]),
        ):
            with self.subTest(text=text, overflow=overflow):
                driver = PortAudio()
                opened = []
                entered = threading.Event()
                resume = threading.Event()
                calls = []
                decoded = []

                def start(event):
                    with patch.object(mic.importlib, "import_module", return_value=driver):
                        opened.append(mic.Capture.start(authorized=True, cancelled=event))
                    return opened[0]

                def decode(pcm):
                    decoded.append(len(pcm))
                    if len(decoded) == 1:
                        return "你好虚空"
                    entered.set()
                    if not resume.wait(2):
                        raise RuntimeError("test synchronization error")
                    return text

                def feed(blocks, adc):
                    for offset, frame in enumerate(blocks):
                        with opened[0]._cond:
                            driver.feed(frame, adc=adc + .03 * offset)
                        wait(lambda: not opened[0]._queue)

                voice = VoiceController(start, decode, lambda value: calls.append(("draft", value)) or True,
                                        lambda: calls.append(("stop", None)) or True)
                self.assertTrue(voice.toggle())
                try:
                    wait(lambda: voice.view()["stage"] == "wake")
                    feed([LOUD] * 8 + [QUIET] * SILENT_END, 28.)
                    wait(lambda: voice.view()["stage"] == "instruction")
                    frames = [LOUD] * 8
                    if "不要停" in text:
                        frames += [QUIET] * 22 + [LOUD] * 8  # 660 ms mid-turn correction
                    feed(frames + [QUIET] * FOLLOW_SILENT_END, 31.)
                    self.assertTrue(entered.wait(2))
                    if overflow:
                        for i in range(mic.MAX_QUEUE):
                            driver.feed(QUIET, adc=34. + .03 * i)
                        with self.assertRaises(Abort):
                            driver.feed(QUIET, adc=35.)
                    resume.set()
                    wait(lambda: voice.view()["stage"] == ("error" if overflow else "wake"))
                    self.assertEqual(calls, expected)
                    self.assertEqual(len(decoded), 2)
                    if "不要停" in text:
                        self.assertEqual(decoded[1], (8 + 22 + 8 + SILENT_END) * len(LOUD))
                finally:
                    resume.set()
                    voice.mute().join(2)
