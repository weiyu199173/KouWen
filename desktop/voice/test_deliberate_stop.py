"""Trusted capture/control doubles, never a real device, voiceprint or task operation."""
import threading
import unittest

from .deliberate_stop import DeliberateVoiceStop, WINDOW_S

A = "a"*24
B = "b"*24


class DeliberateStopTests(unittest.TestCase):
    def setUp(self):
        self.now = 40.0
        self.capture = object()
        self.voice = DeliberateVoiceStop(enabled=True, clock=lambda:self.now)

    def arm(self, task=A, capture=None):
        return self.voice.arm_from_visible_control(task, self.capture if capture is None else capture, audio_floor=300)

    def final(self, grant, text="立即停止", *, task=A, capture=None, **kwargs):
        return self.voice.final_task_id(task, self.capture if capture is None else capture, grant, text,
                **({"whole_final":True,"start_s":300.10,"end_s":301.20}|kwargs))

    def test_disabled_or_missing_grant_no_side_effect_even_if_words_match(self):
        off = DeliberateVoiceStop()
        self.assertIsNone(off.arm_from_visible_control(A,self.capture,audio_floor=300))
        self.assertIsNone(off.final_task_id(A,self.capture,None,"停止",whole_final=True,start_s=301,end_s=302))
        self.assertIsNone(self.final(None))  # passive/strict wake text or model text
        key = self.arm()
        self.assertIsNone(self.final(object()))
        self.assertEqual(self.final(key), A)

    def test_only_fresh_final_exact_phrase_consumes_on_live_task(self):
        key = self.arm()
        self.assertIsNone(self.final(key, whole_final=False))
        self.assertEqual(self.final(key, "立即停止。"), A)
        self.assertIsNone(self.final(key))
        self.assertIsNone(self.final(key,"停下"))

    def test_a_fresh_denied_final_cannot_leave_ambient_speech_armed(self):
        for text in ("不要现在停止", "说‘立即停止’", "立即停止，但先别停", "停止？",
                     "屏幕写着暂停", "停止，", "停止！！", "停止\n", " 停止", "停止 ", "Stop", ""):
            with self.subTest(text=text):
                key = self.arm()
                self.assertIsNotNone(key)
                self.assertIsNone(self.final(key,text))
                self.assertIsNone(self.final(key))

    def test_never_use_evidence_from_before_or_outside_the_local_capture_window(self):
        for start,end in ((299.9,300.3),(300,301),(301,301),(301,300.9),
                          (301,305),(float("nan"),302),(301,None),(True,302),(301,float("inf"))):
            with self.subTest(start=start,end=end):
                key = self.arm()
                self.assertIsNone(self.final(key,start_s=start,end_s=end))
                self.assertEqual(self.final(key),A)  # legitimate fresh final can still arrive
        for cue in (0,None,float("nan"),True):
            self.assertIsNone(self.voice.arm_from_visible_control(A,self.capture,audio_floor=cue))

    def test_expiry_is_checked_before_accepting_late_recognizer_result_and_never_renewed(self):
        key = self.arm()
        self.now += WINDOW_S-0.1
        self.assertIsNone(self.arm())
        self.now += 0.1
        self.assertIsNone(self.final(key))  # even if every sample preceded timeout
        current = self.arm()
        self.assertIsNone(self.final(key))
        self.assertEqual(self.final(current),A)

    def test_wall_clock_anomaly_fails_closed(self):
        key=self.arm()
        self.now -= 1
        self.assertIsNone(self.final(key))
        self.now += 1
        self.assertIsNone(self.final(key))

    def test_unknown_active_task_declines_and_revokes(self):
        for task in (None, B, "unknown", A.upper()):
            with self.subTest(task=task):
                key=self.arm()
                self.assertIsNone(self.final(key,task=task))
                self.assertIsNone(self.final(key))
        self.assertIsNone(self.arm(False))
        self.assertIsNone(self.arm(None))

    def test_late_old_task_and_audio_cannot_retarget_or_revoke_new_task(self):
        key_a = self.arm()
        self.voice.revoke()  # completion/cancel. New task receives a new physical press.
        capture_b = object()
        key_b = self.arm(B,capture_b)
        self.assertIsNone(self.final(key_a,task=A))
        self.assertIsNone(self.final(key_a,task=B,capture=capture_b))
        self.assertEqual(self.final(key_b,task=B,capture=capture_b),B)
        self.assertIsNone(self.final(key_b,task=B,capture=capture_b))

    def test_manual_stop_and_capture_loss_immediately_revoke_old_grant(self):
        for reason in ("manual stop","mute","capture disconnect","task finish","shutdown"):
            with self.subTest(reason=reason):
                key = self.arm()
                self.voice.revoke()
                self.assertIsNone(self.final(key))
        key = self.arm()
        self.assertIsNone(self.final(key,capture=object()))
        self.assertIsNone(self.final(key))  # same nominal task but different live capture

    def test_synthetic_source_does_not_supply_liveness_even_when_authorized(self):
        # This evidence is structurally indistinguishable from real speech
        # in a deliberately armed window. The gate is not speaker verification.
        key=self.arm()
        self.assertEqual(self.final(key,"现在停止"),A)

    def test_concurrent_final_delivers_one_task_id_only(self):
        key=self.arm()
        line=threading.Barrier(9)
        got=[]
        def worker():
            line.wait(timeout=2)
            got.append(self.final(key))
        workers=[threading.Thread(target=worker) for _ in range(8)]
        for t in workers: t.start()
        line.wait(timeout=2)
        for t in workers: t.join(2)
        self.assertCountEqual(got,[A,*([None]*7)])


if __name__ == "__main__":
    unittest.main()
