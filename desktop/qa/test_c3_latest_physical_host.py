"""Original Host external complete final parks old exact physical goal."""
import unittest
from unittest.mock import patch
from desktop.qa import test_native_c3_goal_host as fixture
from desktop.assistant.direct_listening_asr import DirectListeningAsrAccess

class LatestPhysicalHost(unittest.TestCase):
    c_trial=fixture.GoalHost.c_trial
    capture_with_driver=True
    setUp=fixture.GoalHost.setUp
    eventually=fixture.GoalHost.eventually
    native_send=fixture.GoalHost.native_send
    guide_review=fixture.GoalHost.guide_review
    answered=fixture.GoalHost.answered
    warm=fixture.GoalHost.warm
    start_goal=fixture.GoalHost.start_goal
    open_voice=fixture.GoalHost.open_voice
    send_peer=fixture.GoalHost.send_peer
    def test_new_ordinary_voice_final_sends_exact_mechanical_park_not_end(self):
        from desktop.voice.test_continuous import Driver
        self.warm()
        old=self.start_goal("old task",goal="Old logical goal")
        driver=Driver(self,ordered=True)
        final="ordinary independent user question"
        with patch.object(DirectListeningAsrAccess,"_exchange",autospec=True,return_value=final):
            src=self.open_voice(driver);driver.utterance(3700,voiced=10,quiet=33)
            wire=self.eventually(lambda:self.writer.pauses[-1] if self.writer.pauses else None)
            self.assertEqual(wire["request_id"],old.request_id)
            self.assertEqual(wire["nonce"],self.writer.reservations[old.request_id]["nonce"])
            self.assertEqual(wire["op"],"pause")
            self.assertEqual(self.app._c3_fenced_ref,old)
            self.assertIsNone(self.app._c3_user_paused)
            self.eventually(lambda:self.answered(final))
            self.assertFalse(any(c["request_id"]==old.request_id for c in self.writer.cancelled))
            # Actual peer park observation, not an invented release or an
            # explicit user-end semantic label. Old logical context remains.
            self.send_peer(self.writer.state(old.request_id,"goal_paused"))
            self.eventually(lambda:self.app._c_observed[9]=="goal_paused")
            self.assertEqual(self.app._c_observed_goal,"Old logical goal")
            self.assertIsNone(self.app._c3_user_paused)
            self.assertTrue(self.consent.mute(self.owner));self.assertTrue(src.join(2))
