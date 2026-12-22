"""Real Host/VoiceController engineering path; no actual mic or model calls here."""
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import unittest
from unittest.mock import patch

from desktop.assistant import Assistant
from desktop.voice.controller import VoiceController
from desktop.voice.kws_policy import AcousticWake
from desktop.voice.test_controller import Mic, long_utterance, wait
from desktop.voice.weak_wake_review import WeakWakeReview
from .weak_wake_review import EngineeringWeakWakeHost

RAW = "你好揣问明天提醒我写笔记"
AC = AcousticWake("你好叩问", .12, .85, 1.44)


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.t=TemporaryDirectory()
        self.addCleanup(self.t.cleanup)

    def setup_host(self,raw=RAW):
        capture=Mic(long_utterance())
        def decode(_):
            return raw() if callable(raw) else raw
        assistant=Assistant(Path(self.t.name)/"state.sqlite3")
        h=EngineeringWeakWakeHost(assistant,lambda _:capture,decode,lambda _:AC)
        def cleanup():
            t=h.mute_voice()
            if t is not None:
                t.join(1)
        self.addCleanup(cleanup)
        return h

    def active_review(self):
        h=self.setup_host()
        self.assertTrue(h.start_for_explicit_local_review())
        wait(lambda:h.voice.view()["stage"]=="instruction")
        return h

    def test_by_explicit_pull_only_full_raw_one_time_no_draft_or_persistence(self):
        h=self.active_review()
        before=h.snapshot()
        self.assertFalse(h.command({"kind":"weak_wake_review"}))
        self.assertIsNone(before["voiceDraft"])
        self.assertIsNone(before["taskId"])
        self.assertNotIn(RAW,repr(before))
        pulled=h.take_after_explicit_local_review()
        self.assertEqual(pulled.text,RAW)
        self.assertIn("仅待核对",pulled.caption)
        self.assertIn("回放",pulled.caption)
        self.assertNotIn(RAW,repr(pulled))
        self.assertIsNone(h.take_after_explicit_local_review())
        self.assertIsNone(h.snapshot()["voiceDraft"])
        self.assertIsNone(h.snapshot()["receipt"])
        with h.assistant._db() as db:
            for table in ("recent","notes","reminders","results"):
                self.assertEqual(db.execute("SELECT count(*) FROM "+table).fetchone()[0],0)

    def test_normal_voice_capture_does_not_arm_review(self):
        h=self.setup_host()
        self.assertFalse(h.command({"kind":"voice"}))
        self.assertTrue(h.command({"kind":"voice_capture", "enabled":True,
                                   "captureRevision":h.voice.view()["captureRevision"]}))
        wait(lambda:h.voice.view()["stage"]=="instruction")
        self.assertIsNone(h.take_after_explicit_local_review())
        self.assertIsNone(h.snapshot()["voiceDraft"])

    def test_mute_manual_stop_and_new_task_revoke_existing_review(self):
        for how in ("mute","manual stop","task change"):
            with self.subTest(reason=how):
                h=self.active_review()
                if how=="mute":
                    h.mute_voice()
                elif how=="manual stop":
                    self.assertFalse(h.stop_current())  # no active task, still drops review
                else:
                    self.assertTrue(h.command({"kind":"text","text":"算 7×8"}))
                    task_id=h.snapshot()["taskId"]
                    self.assertIsNotNone(task_id)
                    self.assertFalse(h.command({"kind":"approve","taskId":task_id}))
                    self.assertEqual(h.snapshot()["phase"],"awaiting_approval")
                self.assertIsNone(h.take_after_explicit_local_review())

    def test_old_decode_cannot_reoffer_after_manual_stop(self):
        entered,release=threading.Event(),threading.Event()
        def delayed():
            entered.set()
            if not release.wait(2): raise AssertionError()
            return RAW
        h=self.setup_host(delayed)
        self.addCleanup(release.set)
        self.assertTrue(h.start_for_explicit_local_review())
        self.assertTrue(entered.wait(1))
        h.stop_current()
        release.set()
        wait(lambda:h.voice.view()["stage"]=="instruction")
        self.assertIsNone(h.take_after_explicit_local_review())
        self.assertIsNone(h.snapshot()["voiceDraft"])

    def test_offered_text_is_not_a_second_command_or_a_stop(self):
        raw="你好揣问现在停止"
        h=self.setup_host(raw)
        self.assertTrue(h.start_for_explicit_local_review())
        wait(lambda:h.voice.view()["stage"]=="instruction")
        self.assertEqual(h.take_after_explicit_local_review().text,raw)
        self.assertIsNone(h.snapshot()["taskId"])
        self.assertIsNone(h.snapshot()["receipt"])
        self.assertFalse(h.cancel.is_set())

    def test_empty_unusable_context_negative_and_strict_agreement_are_not_candidates(self):
        for raw in ("","！","嗯","你好揣问","不要说你好揣问明天提醒我写笔记",
                    "引用：你好揣问明天提醒我写笔记","你好叩问明天提醒我写笔记"):
            with self.subTest(raw=raw):
                slot=WeakWakeReview()
                lease=slot.arm()
                self.assertFalse(slot.offer(lease,raw,AC))
                self.assertIsNone(slot.take_for_local_review())

    def test_expiry_drops_slot_and_cannot_rearm_old_capture(self):
        from desktop.voice import weak_wake_review as mod
        slot=WeakWakeReview()
        old=slot.arm()
        with patch.object(mod,"REVIEW_SECONDS",.025):
            self.assertTrue(slot.offer(old,RAW,AC))
            wait(lambda:slot.capture_lease() is None)
        self.assertIsNone(slot.take_for_local_review())
        self.assertFalse(slot.offer(old,RAW,AC))
        new=slot.arm()
        slot.revoke(old)
        self.assertTrue(slot.offer(new,RAW,AC))
        self.assertEqual(slot.take_for_local_review().text,RAW)
