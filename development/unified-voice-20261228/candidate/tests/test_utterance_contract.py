import unittest
from dataclasses import replace

from computer_engine.runtime.utterance_contract import UtteranceLane, VoiceScope


class SpeechTests(unittest.TestCase):
    def setUp(self):
        self.scope = VoiceScope(1, 3)
        self.lane = UtteranceLane(self.scope, pre_roll=1, max_frames=4)

    def frame(self, seq, event):
        return self.lane.feed(self.scope, seq, bytes([seq]) * 960, event)

    def test_order_and_single_use(self):
        self.frame(0, "idle")
        self.frame(1, "idle")
        self.frame(2, "start")
        self.assertIsNone(self.frame(2, "end"))
        self.frame(3, "speech")
        ticket = self.frame(4, "end")
        self.assertEqual(ticket.pcm, b"".join(bytes([i])*960 for i in range(1, 5)))
        self.assertIsNone(self.lane.complete(replace(ticket), final_text="late"))
        result = self.lane.complete(ticket, final_text=" 你好 ")
        self.assertEqual(result.final_text, "你好")
        self.assertNotIn("你好", repr(result))
        self.assertIsNone(self.lane.complete(ticket, final_text="duplicate"))

    def test_gap(self):
        self.frame(1, "start")
        self.frame(3, "speech")
        self.assertIsNone(self.frame(4, "end"))
        self.frame(5, "start")
        self.assertEqual(len(self.frame(6, "end").pcm), 1920)

    def test_overflow(self):
        self.frame(0, "start")
        for i in range(1, 200):
            self.assertIsNone(self.frame(i, "speech"))
        self.assertIsNone(self.frame(200, "end"))

    def test_busy_then_failure(self):
        self.frame(1, "start")
        ticket = self.frame(2, "end")
        self.frame(3, "start")
        self.assertIsNone(self.lane.complete(ticket, final_text=None))
        self.assertIsNone(self.frame(4, "end"))
        self.frame(5, "start")
        self.assertIsNotNone(self.frame(6, "end"))

    def test_retire_and_late_callback(self):
        self.frame(1, "start")
        ticket = self.frame(2, "end")
        self.lane.retire()
        self.assertIsNone(self.lane.complete(ticket, final_text="late"))
        self.frame(3, "start")
        self.assertIsNone(self.frame(4, "end"))
        fresh = UtteranceLane(VoiceScope(2, 4), pre_roll=0, max_frames=2)
        self.assertIsNone(fresh.feed(self.scope, 1, ticket.pcm[:960], "start"))
        self.assertIsNone(fresh.feed(fresh.scope, 2, ticket.pcm[:960], "end"))

    def test_bad_audio(self):
        self.frame(1, "start")
        self.lane.feed(self.scope, 2, b"", "speech")
        self.assertIsNone(self.frame(3, "end"))
