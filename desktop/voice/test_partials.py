"""Preview is presentation-only even when a provisional transcript says Stop."""
import hashlib
import os
from pathlib import Path
from queue import Queue, Empty
import threading
import unittest
import wave
from unittest.mock import patch

from desktop.timeline import Timeline
from .controller import VoiceController, SILENT_END, FOLLOW_SILENT_END, MAX_FRAMES
from .local_asr import LocalASR, PartialStream
from .test_controller import LOUD, QUIET, Mic, wait


class FeedMic(Mic):
    def __init__(self):
        super().__init__()
        self.queue = Queue()

    def read_chunk(self, timeout):
        try:
            return self.queue.get(timeout=.02)
        except Empty:
            return None

    def push(self, loud, quiet=0):
        for frame in [LOUD]*loud + [QUIET]*quiet:
            self.queue.put(frame)


class PreviewTests(unittest.TestCase):
    def start(self, feed, final="不要停止", *, enabled=True):
        self.mic = FeedMic()
        self.drafts, self.stops = [], []
        self.timeline = Timeline()
        self.inputs = []
        answers = iter(["你好虚空", final])

        def decode(pcm):
            self.inputs.append(pcm)
            return next(answers)

        class Preview:
            def feed(self, pcm):
                return feed(pcm)

        self.voice = VoiceController(lambda _: self.mic, decode, self.drafts.append,
                                     lambda: self.stops.append(True), timeline=self.timeline,
                                     preview_factory=Preview if enabled else None)
        self.voice.toggle()
        self.addCleanup(self.close)
        self.mic.push(10, SILENT_END)
        wait(lambda: self.voice.view()["stage"] == "instruction")

    def close(self):
        worker = self.voice.mute()
        if worker:
            worker.join(2)
            self.assertFalse(worker.is_alive())

    def test_revisions_replace_text_without_executing_or_persisting(self):
        chunks = []
        def feed(pcm):
            chunks.append(pcm)
            return "停止" if len(chunks) == 1 else "不要停止"
        self.start(feed)
        for text in ("停止", "不要停止"):
            self.mic.push(8)
            wait(lambda: self.voice.view().get("partial") == text)
            self.assertFalse(self.drafts or self.stops)
            self.assertEqual(len(self.inputs), 1)
        self.assertEqual(chunks, [LOUD*8, LOUD*8])
        self.mic.push(0, FOLLOW_SILENT_END)
        wait(lambda: self.drafts)
        self.assertEqual(self.drafts, ["不要停止"])
        self.assertFalse(self.stops)
        self.assertNotIn("partial", self.voice.view())
        self.assertNotIn("停止", str(self.timeline.snapshot()))
        self.assertEqual(self.inputs[1], LOUD*16 + QUIET*SILENT_END)

    def test_late_preview_after_mute_is_invisible(self):
        entered, release = threading.Event(), threading.Event()
        def delay(_):
            entered.set()
            release.wait(2)
            return "停止"
        self.start(delay)
        self.mic.push(8)
        self.assertTrue(entered.wait(1))
        worker = self.voice.mute()
        release.set()
        worker.join(2)
        self.assertNotIn("partial", self.voice.view())
        self.assertEqual(self.voice._partial, "")
        self.assertFalse(self.drafts or self.stops)

    def test_oversize_turn_revokes_preview(self):
        self.start(lambda _: "停止")
        self.mic.push(8)
        wait(lambda: "partial" in self.voice.view())
        preview = self.timeline.snapshot()["events"][-1]
        self.assertEqual(preview["kind"], "preview")
        self.mic.push(MAX_FRAMES, FOLLOW_SILENT_END - 1)
        wait(self.mic.queue.empty)
        self.assertEqual(self.timeline.snapshot()["events"][-1], preview)
        self.assertEqual(self.voice.view()["stage"], "instruction")
        self.mic.push(0, 1)
        wait(lambda: self.voice.view()["stage"] == "wake")
        self.assertNotIn("partial", self.voice.view())
        turn = [e for e in self.timeline.snapshot()["events"] if e["revision"] == preview["revision"]]
        self.assertEqual([(e["kind"], e["orderCue"], e["lastVoicedUs"]) for e in turn],
                         [("preview", None, None), ("preview_discarded", None, None)])
        self.assertEqual(len(self.inputs), 1)
        self.assertFalse(self.drafts or self.stops)

    def test_oversize_without_nonempty_preview_adds_no_event(self):
        self.start(lambda _: "")
        initial = self.timeline.snapshot()["events"]
        self.mic.push(MAX_FRAMES + 1, FOLLOW_SILENT_END)
        wait(lambda: self.voice.view()["stage"] == "wake")
        self.assertEqual(self.timeline.snapshot()["events"], initial)
        self.assertEqual(len(self.inputs), 1)
        self.assertFalse(self.drafts or self.stops)

    def test_failure_keeps_final_stop_path(self):
        calls = []
        def broken(_):
            calls.append(True)
            raise ValueError
        self.start(broken, final="停止")
        self.mic.push(20, FOLLOW_SILENT_END)
        wait(lambda: self.stops)
        self.assertEqual(calls, [True])
        self.assertFalse(self.drafts)
        self.assertNotIn("partial", self.voice.view())

    def test_order_cue_only_uses_the_final_followup(self):
        self.start(lambda _: "选这条", final="这条，算了")
        self.assertTrue(all(e["orderCue"] is None for e in self.timeline.snapshot()["events"]))
        self.mic.push(8)
        wait(lambda: self.voice.view().get("partial") == "选这条")
        self.assertTrue(all(e["orderCue"] is None for e in self.timeline.snapshot()["events"]))
        self.mic.push(0, FOLLOW_SILENT_END)
        wait(lambda: self.drafts)
        events = self.timeline.snapshot()["events"]
        self.assertEqual(events[-1]["orderCue"], "cancel")
        self.assertEqual([(e["kind"],e["revision"]) for e in events[-3:]],
                         [("preview",2), ("untimed",2), ("decoded",2)])
        self.assertNotIn("这条", str(events))
        self.assertFalse(self.stops)

    def test_acoustic_only_wake_never_starts_preview(self):
        from .kws_policy import AcousticWake
        mic = FeedMic()
        calls, drafts = [], []
        answers = iter(["你好揣问", "明早开会"])
        voice = VoiceController(lambda _: mic, lambda _: next(answers), drafts.append, lambda: False,
                                detect_wake=lambda pcm: AcousticWake("你好叩问", .1, .55, len(pcm)/32000),
                                preview_factory=lambda: calls.append(True))
        voice.toggle()
        try:
            mic.push(20, SILENT_END)
            wait(lambda: voice.view()["stage"] == "instruction")
            mic.push(20, FOLLOW_SILENT_END)
            wait(lambda: drafts)
            self.assertFalse(calls)
        finally:
            voice.mute().join(2)

    def test_default_never_previews(self):
        calls = []
        self.start(calls.append, enabled=False)
        self.mic.push(20, FOLLOW_SILENT_END)
        wait(lambda: self.drafts)
        self.assertFalse(calls)


@unittest.skipUnless(os.getenv("XK_PREVIEW_MODEL"), "requires pinned model and official test WAVs")
class ModelTests(unittest.TestCase):
    def test_partial_progress_before_end_and_unchanged_final(self):
        root = Path(os.environ["XK_PREVIEW_MODEL"])
        asr = LocalASR(root)
        for i, digest in enumerate(("668bf8df51a10027b84d5d8816a1ce11ae93545538dc05cfe2aa6811d399c250",
                                    "30edbabea84ca4c076f5b43bb44495f436f6711319c32a200d3fc5c67c1fee1d")):
            path = root/"test_wavs"/f"{i}.wav"
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), digest)
            with wave.open(str(path)) as f:
                pcm = f.readframes(f.getnframes())
            expected = asr.decode_pcm16(pcm)
            self.assertTrue(expected)
            stream = PartialStream(asr)
            revisions = {stream.feed(pcm[n:n+7680]) for n in range(0, len(pcm)-7680, 7680)}
            self.assertGreater(len(revisions - {""}), 1)
            self.assertEqual(asr.decode_pcm16(pcm), expected)

    def test_host_publishes_real_speech_before_final_draft(self):
        from desktop.host import Host
        from . import mic
        from .test_mic import PortAudio
        root = Path(os.environ["XK_PREVIEW_MODEL"])
        path = root/"test_wavs"/"0.wav"
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),
                         "668bf8df51a10027b84d5d8816a1ce11ae93545538dc05cfe2aa6811d399c250")
        with wave.open(str(path)) as f:
            pcm = f.readframes(f.getnframes())
        host = Host(None, timeline=True)
        host.configure_voice(root, partials=True)
        voice, driver = host.voice, PortAudio()
        # Only the wake and PortAudio hardware are synthetic. Keep real VAD,
        # streaming and final recognizers, and Host draft delivery.
        decode = voice._decode
        voice._decode = lambda _: "你好虚空"
        def feed(frames, base):
            for i, frame in enumerate(frames):
                with voice._capture._cond:
                    driver.feed(frame, adc=base+.03*i)
                wait(lambda: not voice._capture._queue)
        try:
            with patch.object(mic.importlib, "import_module", return_value=driver):
                self.assertTrue(host.command(dict(kind="voice_capture", enabled=True, captureRevision=0)))
                wait(lambda: voice.view()["stage"] == "wake")
            feed([LOUD]*20+[QUIET]*SILENT_END, 28)
            wait(lambda: voice.view()["stage"] == "instruction")
            voice._decode = decode
            chunks = [pcm[i:i+960].ljust(960, b"\0") for i in range(0, len(pcm), 960)]
            feed(chunks[:80], 31)
            wait(lambda: voice.view().get("partial"))
            self.assertIsNone(host._voice_draft)
            feed(chunks[80:]+[QUIET]*FOLLOW_SILENT_END, 33.4)
            wait(lambda: host._voice_draft)
            self.assertTrue(host._voice_draft["text"])
            self.assertNotIn("partial", voice.view())
            self.assertIsNone(host.task)
        finally:
            worker = voice.mute()
            if worker:
                worker.join(2)
