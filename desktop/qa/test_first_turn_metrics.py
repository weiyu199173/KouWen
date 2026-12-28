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


class NativeStartupMetricsTest(unittest.TestCase):
    def test_exact_stage_partition_reuse_and_no_fabricated_readiness(self):
        from desktop.assistant.first_turn_metrics import NativeStartupMetrics
        ticks=[1_000_000_000]
        m=NativeStartupMetrics(clock=lambda:ticks[0])
        def advance(ms):ticks.__setitem__(0,ticks[0]+ms*1_000_000)
        m.paired_observed("scope")  # no official app yet
        m.config_attempt();advance(3);m.config_verified();m.config_verified()
        m.preflight_attempt();advance(10);m.preflight_verified()
        m.spawn_attempt();advance(1);m.spawned();advance(100);m.paired_observed("d")
        advance(1000);m.paired_observed("scope");m.paired_observed("d")
        cold=m.activation();advance(2);cold.owner_attempt(False);advance(20)
        cold.generation_launched();advance(50);cold.owner_ready();advance(5);cold.capture_armed();cold.capture_armed()
        warm=m.activation();warm.owner_attempt(True);advance(4);warm.owner_ready();advance(2);warm.capture_armed()
        failed=m.activation();failed.owner_attempt(False);failed.capture_armed()
        s=m.snapshot();d=s["durations"];c=s["counts"]
        self.assertEqual(d["directConfigValidation"]["p50Ms"],3)
        self.assertEqual(d["companionPreflight"]["p50Ms"],10)
        self.assertEqual(d["officialSpawnToDMetadata"]["p50Ms"],101)
        self.assertEqual(d["officialSpawnToFirstScopeObservation"]["p50Ms"],1101)
        self.assertEqual(d["scopeAcceptedToGenerationLaunch"]["p50Ms"],22)
        self.assertEqual(d["generationLaunchToTypedGate"]["p50Ms"],50)
        self.assertEqual(d["scopeAcceptedToCaptureNew"]["p50Ms"],77)
        self.assertEqual(d["scopeAcceptedToCaptureReused"]["p50Ms"],6)
        self.assertEqual(c["newOwnerAttempt"],2);self.assertEqual(c["typedGateReady"],1)
        self.assertEqual(c["captureArmedNew"],1);self.assertEqual(c["captureArmedReused"],1)
        self.assertEqual(c["pairedScopeObserved"],1);self.assertEqual(c["configVerified"],1)
        self.assertNotIn("uiVisible",str(s))
