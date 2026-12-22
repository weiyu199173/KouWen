"""Follow-up prompts with the real Host and controller, no physical audio."""
from contextlib import ExitStack
import unittest
from unittest.mock import patch

from desktop.host import Host
from . import local_asr, local_kws, mic
from .controller import FOLLOW_SILENT_END, SILENT_END
from .kws_policy import AcousticWake
from .test_controller import LOUD, QUIET, wait
from .test_mic import PortAudio


class FollowupCue(unittest.TestCase):
    def cue(self, *, first, acoustic, inner=False):
        driver = PortAudio()
        host = Host(None)
        words = iter([first] + (["你好虚空"] if inner else []))

        class Decoder:
            def validate(self):
                pass

            def decode_pcm16(self, _):
                return next(words)

        class Keyword:
            def validate(self):
                pass

            def find_pcm16(self, pcm):
                return AcousticWake("你好虚空", .1, .55, len(pcm)/32000)

        with ExitStack() as setup:
            setup.enter_context(patch.object(local_asr, "LocalASR", return_value=Decoder()))
            if acoustic:
                setup.enter_context(patch.object(local_kws, "LocalKWS", return_value=Keyword()))
            host.configure_voice("qa-local-stub", "qa-keyword-stub" if acoustic else None)

        voice = host.voice
        try:
            with patch.object(mic.importlib, "import_module", return_value=driver):
                self.assertTrue(host.command({"kind":"voice_capture", "enabled":True,
                                              "captureRevision":voice.view()["captureRevision"]}))
                wait(lambda: voice.view()["stage"] == "wake")

            def feed(start, cutoff):
                for i, chunk in enumerate([LOUD]*8+[QUIET]*cutoff):
                    driver.feed(chunk, adc=start+.03*i)
                    wait(lambda: not voice._capture._queue)

            feed(28, SILENT_END)
            wait(lambda: voice.view()["stage"] == "instruction")
            first_hint = voice.view()["hint"]
            self.assertIsNone(host._voice_draft)
            self.assertIsNone(host.task)
            if not inner:
                return first_hint, None
            driver.time = 30.3
            feed(31, FOLLOW_SILENT_END)
            wait(lambda: voice.view()["stage"] == "instruction" and voice._capture._follow_after == 30.3)
            self.assertIsNone(host._voice_draft)
            self.assertIsNone(host.task)
            return first_hint, voice.view()["hint"]
        finally:
            worker = voice.mute()
            if worker is not None:
                worker.join(3)
                self.assertFalse(worker.is_alive())

    def test_confirmed_idle_wake_invites_a_command(self):
        for acoustic in (False, True):
            with self.subTest(acoustic=acoustic):
                hint, _ = self.cue(first="你好虚空", acoustic=acoustic)
                self.assertTrue(hint.startswith("第 2 步：请说指令。"), hint)
                self.assertIn("本轮只尝试听写", hint)
                self.assertIn("不会自动发送", hint)

    def test_weak_wake_says_it_is_uncertain_even_on_inner_wake(self):
        hint, after_inner = self.cue(first="你好须空", acoustic=True, inner=True)
        for value in (hint, after_inner):
            self.assertIn("可能听到了唤醒词", value)
            self.assertIn("请说完整一句", value)
            self.assertIn("本轮只尝试听写", value)
            self.assertIn("不会自动发送", value)
            self.assertNotIn("第 2 步", value)


if __name__ == "__main__":
    unittest.main()
