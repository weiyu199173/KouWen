"""Actual Capture and PointTurn, scripted PortAudio only; optional fixed public ASR samples.

No microphone, screen, external service, private audio or model/recording writes.
"""
from dataclasses import replace
import hashlib
import io
import os
from pathlib import Path
from types import SimpleNamespace
import threading
import time
import unittest
from unittest.mock import patch
import wave

from PIL import Image
from desktop.control.loop import Frame
from desktop.dsh_visual.reference_evidence import Bounds

from desktop.dsh_visual.native import Surface
from desktop.dsh_visual.point_sources import BoardSource, PointFeed
from desktop.dsh_visual.point_voice import PointSpeechReader
from desktop.voice import mic
from desktop.voice.controller import SILENT_END, MAX_FRAMES, Utterances
from desktop.voice.local_asr import LocalASR
from desktop.voice.test_mic import PortAudio

QUIET = bytes(960)
LOUD = b"\x00\x04" * 480
SAMPLES = {"0.wav": "668bf8df51a10027b84d5d8816a1ce11ae93545538dc05cfe2aa6811d399c250",
           "1.wav": "30edbabea84ca4c076f5b43bb44495f436f6711319c32a200d3fc5c67c1fee1d"}


class PointVoice(unittest.TestCase):
    def open(self, asr=None, *, text="看看这个"):
        self.live = self.present = True
        self.app, self.owner = object(), object()
        self.task = SimpleNamespace(task_id="fictional-task", revision=2)
        self.board = BoardSource(Surface(55, 80, 40, 1, 12, 4), owner=self.owner)
        self.driver = PortAudio()
        with patch.object(mic.importlib, "import_module", return_value=self.driver):
            self.capture = mic.Capture.start(authorized=True)
        self.addCleanup(self.capture.close)
        self.scope = self.capture.arm_timed(pointing=True)
        self.feed = PointFeed(self.app, self.task, self.board, self.capture, self.scope)
        self.turn = self.feed.begin(self.app, self.task, lambda: self.live, lambda: self.present)
        self.assertIsNotNone(self.turn)
        if asr is None:
            asr = LocalASR("/fixture-no-model")
            decoder = patch.object(asr, "decode_pcm16", return_value=text)
            self.decode = decoder.start()
            self.addCleanup(decoder.stop)
        self.reader = PointSpeechReader(self.turn, asr, source_current=lambda:self.present)
        self.addCleanup(self.reader.cancel)
        self.frame_number = 0

    def frame(self, pcm, *, adc=True, consume=True):
        t = 30 + .002 + self.frame_number * .03
        self.frame_number += 1
        if consume:
            self.driver.time = t - .0001
            self.reader.step(0)  # bound source time independently before receipt
        self.driver.time = t + .03
        self.driver.feed(pcm, adc=t if adc else None)
        return self.reader.step(0) if consume else None

    def speech(self):
        drafts = [draft for pcm in [QUIET]*6+[LOUD]*20+[QUIET]*SILENT_END
                  if (draft := self.frame(pcm)) is not None]
        self.assertEqual(len(drafts), 1)
        return drafts[0]

    def test_exact_original_utterance_once_no_automatic_verdict(self):
        self.open()
        with self.assertRaises(ValueError):
            PointSpeechReader(self.turn, LocalASR("/fixture-no-model"), source_current=lambda:self.present)
        draft = self.speech()
        self.assertEqual((draft.capture_id, draft.utterance), (self.feed.capture_id, self.turn.utterance))
        self.assertIs(draft.origin, self.turn.window.origin)
        self.assertNotIn(draft.text, repr(draft))
        self.assertEqual(self.turn.window.voice[:2], (draft.capture_id, draft.utterance))
        self.assertIsNone(self.turn.verdict)
        self.assertIsNone(self.turn.result())
        self.decode.assert_called_once()
        self.assertTrue(self.reader.resolve(draft, "read_only_reference", owner_current=lambda: True))
        self.assertEqual(self.turn.verdict, "read_only_reference")
        # This is still the original local witness, not image success/permission.
        self.assertIsNone(self.turn.result())
        self.assertIsNone(self.frame(QUIET))
        self.frame(LOUD)  # ordinary new onset invalidates even a previously routed read-only reference
        self.assertFalse(self.turn.available())
        self.assertFalse(self.capture.point_scope_is_live(self.scope))
        self.assertNotIn("close", self.driver.names())  # owner independently gets hardware receipt

    def test_pcm_and_draft_never_wait_for_private_page_challenge(self):
        self.open()
        with patch.object(self.turn,"present",side_effect=AssertionError("audio cannot request private page presence")) as challenge:
            draft=self.speech()
            self.assertIsNone(self.turn.verdict)
            self.assertTrue(self.reader.resolve(draft,"read_only_reference",owner_current=lambda:True))
            challenge.assert_not_called()
        self.assertEqual(self.turn.verdict,"read_only_reference")

    def test_same_fields_or_ordinary_route_cannot_recreate_draft(self):
        self.open()
        draft = self.speech()
        self.assertFalse(self.reader.resolve(replace(draft), "read_only_reference", owner_current=lambda:True))
        self.assertIsNone(self.turn.verdict)
        self.assertFalse(self.turn.available())

    def test_unverified_owner_refuses(self):
        self.open()
        draft = self.speech()
        self.assertFalse(self.reader.resolve(draft, "read_only_reference", owner_current=lambda: 1))
        self.assertIsNone(self.turn.verdict)
        self.assertFalse(self.turn.available())

    def test_recognized_stop_is_not_intent_even_with_read_only_route(self):
        self.open(text="停止任务。")
        draft = self.speech()
        self.assertFalse(self.reader.resolve(draft, "read_only_reference", owner_current=lambda:True))
        self.assertIsNone(self.turn.verdict)

    def test_explicit_correction_is_not_read_only(self):
        self.open(text="不是这个")
        draft = self.speech()
        self.assertFalse(self.reader.resolve(draft, "read_only_reference", owner_current=lambda:True))
        self.assertFalse(self.turn.available())

    def test_queued_correction_during_owner_check_refuses(self):
        self.open()
        draft = self.speech()
        def reconsidered():
            self.frame(LOUD, consume=False)
            return True
        self.assertFalse(self.reader.resolve(draft, "read_only_reference", owner_current=reconsidered))
        self.assertIsNone(self.turn.verdict)
        self.assertFalse(self.turn.available())

    def test_owner_stopped_or_revision_changed_while_decoding(self):
        self.open()
        entered, release = threading.Event(), threading.Event()
        def decoding(_):
            entered.set()
            if not release.wait(4):raise AssertionError("test did not release decoder")
            return "看看这个"
        self.decode.side_effect = decoding
        for pcm in [QUIET]*6+[LOUD]*20+[QUIET]*(SILENT_END-1):
            self.assertIsNone(self.frame(pcm))
        result = []
        owner = threading.Thread(target=lambda:result.append(self.frame(QUIET)))
        owner.start()
        try:
            self.assertTrue(entered.wait(2))
            self.task.revision += 1
            self.reader.cancel()
            self.assertFalse(self.capture.point_scope_is_live(self.scope))
            self.assertFalse(self.turn.available())
        finally:
            release.set()
            owner.join(4)
        self.assertEqual(result, [None])
        self.assertIsNone(self.turn.verdict)

    def test_expired_or_changed_revision_draft_never_routes(self):
        self.open()
        draft = self.speech()
        self.task.revision += 1
        self.assertFalse(self.reader.resolve(draft, "read_only_reference", owner_current=lambda: True))
        self.assertIsNone(self.turn.verdict)

    def test_draft_deadline_never_routes(self):
        self.open()
        draft = self.speech()
        with patch("desktop.dsh_visual.point_voice.time.monotonic", return_value=self.reader._deadline+1):
            self.assertFalse(self.reader.resolve(draft, "read_only_reference", owner_current=lambda:True))
        self.assertIsNone(self.turn.verdict)

    def test_equal_visible_task_identity_replacement_refuses(self):
        self.open()
        draft=self.speech()
        self.feed.task=SimpleNamespace(task_id=self.task.task_id,revision=self.task.revision)
        self.assertFalse(self.reader.resolve(draft,"read_only_reference",owner_current=lambda:True))
        self.assertIsNone(self.turn.verdict)

    def test_source_hidden_retires_draft_and_local_pixels(self):
        self.open()
        draft = self.speech()
        self.present=False
        self.assertIsNone(self.reader.step(0))
        self.assertFalse(self.turn.available())
        self.assertEqual(self.turn.images, {})
        self.assertFalse(self.reader.resolve(draft, "read_only_reference", owner_current=lambda: True))

    def test_missing_adc_before_final_never_decodes(self):
        self.open()
        self.frame(LOUD, adc=False)
        self.decode.assert_not_called()
        self.assertFalse(self.turn.available())

    def test_oversized_source_does_not_decode(self):
        self.open()
        for _ in range(MAX_FRAMES+1):
            self.frame(LOUD)
        self.decode.assert_not_called()
        self.assertFalse(self.turn.available())

    def test_short_source_never_decodes(self):
        self.open()
        for pcm in [LOUD]*2+[QUIET]*SILENT_END:
            self.frame(pcm)
        self.decode.assert_not_called()
        self.assertFalse(self.turn.available())

    def test_competing_reader_cannot_splice_quiet_pcm(self):
        self.open()
        self.frame(LOUD)
        self.frame(QUIET, consume=False)
        self.assertIsNotNone(self.capture.read_timed(self.scope, 0))
        self.frame(LOUD)
        self.assertFalse(self.turn.available())
        self.decode.assert_not_called()

    def test_capture_backlog_fault_refuses(self):
        self.open()
        for _ in range(mic.MAX_QUEUE):
            self.frame(QUIET, consume=False)
        with self.assertRaises(self.driver.CallbackAbort):
            self.frame(LOUD, consume=False)
        self.assertIsNone(self.reader.step(0))
        self.decode.assert_not_called()
        self.assertFalse(self.turn.available())

    def test_new_voice_queued_during_final_decode_never_publishes_old_draft(self):
        self.open()
        def decode(_):
            self.frame(LOUD, consume=False)
            return "看看这个"
        self.decode.side_effect=decode
        for pcm in [LOUD]*20+[QUIET]*SILENT_END:
            self.assertIsNone(self.frame(pcm))
        self.assertIsNone(self.turn.verdict)
        self.assertFalse(self.turn.available())

    def test_real_local_pair_and_original_runner_close_keep_only_live_receipt(self):
        self.open()
        drafts=[]
        surface=self.board.surface
        for i,pcm in enumerate([QUIET]*3+[LOUD]*20+[QUIET]*SILENT_END):
            d=self.frame(pcm)
            if d is not None:drafts.append(d)
            tick=time.monotonic_ns()
            self.assertTrue(self.board.clock_sample(self.owner, i+1, Bounds(tick,tick)))
            if i in (7,10):
                self.assertTrue(self.board.pointer(self.owner, i+1, 10, 9))
            if i in (8,25):
                stamp=time.monotonic_ns()
                image=io.BytesIO()
                Image.new("RGB", (surface.width,surface.height), "white" if i==8 else "navy").save(image,"PNG")
                f=Frame(image.getvalue(), surface.width,surface.height,surface.focus,
                        stamp/1e9,target_scope=surface.witness())
                self.assertTrue(self.board.observed(self.owner,f,Bounds(stamp,stamp)))
        draft,=drafts
        self.assertIsNone(self.turn.result())
        self.assertTrue(self.reader.resolve(draft,"read_only_reference",owner_current=lambda:True))
        result=self.turn.result()
        self.assertIsNotNone(result)
        with Image.open(io.BytesIO(result)) as im:
            self.assertEqual(im.size,(162,40))
            self.assertEqual(im.getpixel((0,0)),(255,255,255))
            self.assertEqual(im.getpixel((82,0)),(0,0,128))
        # The existing Host closes its observation after copying this local
        # image; capture must remain intact only while its original gate lives.
        self.turn.close()
        self.assertIsNone(self.frame(QUIET))
        self.assertTrue(self.feed.matches(self.app,self.task))
        self.assertIsNone(self.turn.result())
        self.frame(LOUD)
        self.assertFalse(self.feed.matches(self.app,self.task))

    @unittest.skipUnless(os.environ.get("XK_POINT_ASR_MODEL"), "fixed public model/samples not provided")
    def test_fixed_public_real_local_asr_receives_exact_original_timed_capture(self):
        root = Path(os.environ["XK_POINT_ASR_MODEL"])
        asr = LocalASR(root)
        asr.validate()
        for name, digest in SAMPLES.items():
            with self.subTest(sample=name):
                # Test is optional and accepts only the pinned, public samples.
                path = root / "test_wavs" / name
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), digest)
                with wave.open(str(path)) as f:
                    self.assertEqual((f.getframerate(), f.getnchannels(), f.getsampwidth()), (16000, 1, 2))
                    pcm = f.readframes(f.getnframes())
                chunks = [pcm[i:i+960].ljust(960, b"\0") for i in range(0,len(pcm),960)]
                chunks += [QUIET] * (SILENT_END+4)
                segmenter = Utterances()
                exact = [s for c in chunks if (s := segmenter.feed(c)) is not None]
                self.assertEqual(len(exact), 1)
                expected = asr.decode_pcm16(exact[0])
                self.assertTrue(expected)
                self.open(asr)
                try:
                    drafts = [d for c in chunks if (d := self.frame(c)) is not None]
                    self.assertEqual(len(drafts), 1)
                    self.assertEqual(drafts[0].text, expected)
                    self.assertEqual(self.turn.window.voice[:2], (drafts[0].capture_id, drafts[0].utterance))
                    self.assertIsNone(self.turn.verdict)
                    # Sample content is NOT an owner's deictic request; even
                    # real ASR cannot grant a read-only or execution verdict.
                    self.assertFalse(self.reader.resolve(drafts[0], "control_or_ambiguous", owner_current=lambda: True))
                    self.assertIsNone(self.turn.result())
                finally:
                    self.reader.cancel()
                    self.capture.close()
                self.assertTrue(self.driver.closed)
