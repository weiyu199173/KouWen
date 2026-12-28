import unittest
from desktop.assistant.first_turn_metrics import FirstTurnMetrics

class BoundedLocalMetrics(unittest.TestCase):
    def test_smallest_rank_percentiles_bounded_history_and_idempotent_boundaries(self):
        current=[0]
        m=FirstTurnMetrics(lambda:current[0])
        for ms in range(1,151):
            t=m.begin("voice")
            current[0]+=ms*1_000_000
            m.mark(t,"drive");m.mark(t,"drive");m.mark(t,"arbitrary private text")
        s=m.snapshot()["sources"]["voice"]
        self.assertEqual(s["counts"]["drive"],150)
        self.assertEqual(s["durations"]["queue"],{"n":128,"p50Ms":86.0,"p95Ms":144.0})
        self.assertNotIn("arbitrary private text",str(s))
        self.assertIsNone(m.begin("arbitrary private text"))
    def test_only_same_clock_voice_marks_join_an_observed_route(self):
        m=FirstTurnMetrics(lambda:1_000_000_000)
        t=m.begin("voice",(200_000_000,900_000_000));m.mark(t,"routeHint");m.mark(t,"scheduledC")
        for marks in (None,(0,1_000_000_001),(100,99)):
            bad=m.begin("voice",marks);m.mark(bad,"routeHint")
        text=m.begin("text",(1,2));m.mark(text,"scheduledC")
        out=m.snapshot()["sources"]
        self.assertEqual(out["voice"]["durations"]["voiceSealToRoute"],{"n":1,"p50Ms":100.0,"p95Ms":100.0})
        self.assertEqual(out["voice"]["durations"]["voiceObservedToCScheduled"]["p50Ms"],800.0)
        self.assertNotIn("voiceObservedToCScheduled",out["text"]["durations"])
