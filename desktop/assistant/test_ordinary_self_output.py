"""Original authorized synthetic PCM/Capture and ordinary ASR receipt path.
No device, speaker, network or actual TTS. Gate the captured acoustic input
during trusted local output and prove no echo can create an official task.
"""
import threading,time
from unittest import TestCase
from desktop.assistant import test_official_ordinary_voice_host as fixture
from desktop.voice.test_continuous import wait

class SelfOutput(TestCase):
    setUp=fixture.VoiceHost.setUp
    open=fixture.VoiceHost.open
    say=fixture.VoiceHost.say
    settled=fixture.VoiceHost.settled
    def pump(self,predicate,seconds=3,value=0):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            if predicate():return True
            self.driver.push(self.driver.frame(value));time.sleep(.015)
        return predicate()
    def drain(self,gate):
        self.assertTrue(self.pump(lambda:self.c.end_self_output(gate,True),.5))
    def test_original_source_suppresses_echo_and_real_tail_then_user_speaks(self):
        self.open();source=self.c._source;lease=self.c._lease;rev=self.c.capture_view()["captureRevision"]
        gate=self.c.begin_self_output()
        self.assertIsNotNone(gate);self.assertTrue(self.c.self_output_current(gate))
        self.assertIsNone(self.c.begin_self_output());self.assertFalse(self.c.end_self_output(object(),True))
        self.assertFalse(self.c.end_self_output(gate,False))
        # Loud synthetic speaker speech followed by enough natural endpoint
        # quiet would have produced an ASR upload without the self-output gate.
        self.say()
        self.assertTrue(self.pump(lambda:source.diagnostic_view().get("selfOutputDiscarded",0)>=40))
        self.assertEqual(self.uploads,[]);self.assertEqual(self.tasks,[])
        self.assertIs(self.c._source,source);self.assertIs(self.c._lease,lease)
        self.assertEqual(self.driver.device.names().count("open"),1)
        self.assertEqual(self.c.capture_view()["captureRevision"],rev)
        self.drain(gate)
        self.assertFalse(self.c.self_output_current(gate))
        # Loud output tail after the actual playback close is not a new
        # utterance. Require real quiet after the exact callback boundary.
        for _ in range(12):self.driver.push(self.driver.frame(3500))
        self.assertTrue(self.pump(lambda:source.diagnostic_view()["gatePending"] is False,2.5))
        self.assertEqual(self.uploads,[])
        self.say();self.settled(1)
        self.assertEqual(len(self.uploads),1);self.assertEqual(len(self.tasks),1)
        self.assertIs(self.c._source,source);self.assertEqual(self.driver.device.names().count("open"),1)
    def test_inflight_old_asr_retires_no_task_and_next_actual_utterance(self):
        self.open();self.hold=threading.Event()
        self.say();self.assertTrue(self.pump(lambda:len(self.uploads)==1))
        gate=self.c.begin_self_output();self.assertIsNotNone(gate)
        self.hold.set();self.hold=None
        self.say();self.assertTrue(self.pump(lambda:self.c._source.diagnostic_view().get("selfOutputDiscarded",0)>=40))
        self.assertEqual(len(self.uploads),1);self.assertEqual(self.tasks,[])
        self.drain(gate)
        self.assertTrue(self.pump(lambda:self.c._source.diagnostic_view()["gatePending"] is False,2.5))
        self.say();self.settled(1);self.assertEqual(len(self.uploads),2)
    def test_mic_off_independent_and_unknown_output_drain_cannot_reopen(self):
        self.open();gate=self.c.begin_self_output();self.assertIsNotNone(gate)
        v=self.c.capture_view();self.assertTrue(self.host.command(dict(kind="voice_capture",enabled=False,captureRevision=v["captureRevision"])))
        self.assertTrue(self.c.join(2));self.assertTrue(self.c._source.release_known)
        v=self.c.capture_view();self.assertFalse(v["active"]);self.assertFalse(v["captureOpenAllowed"])
        self.assertFalse(self.c.end_self_output(gate,False));self.assertFalse(self.host.command(dict(kind="voice_capture",enabled=True,captureRevision=v["captureRevision"])))
        self.assertTrue(self.c.end_self_output(gate,True))
        self.assertFalse(self.c.capture_view()["active"]);self.assertEqual(self.driver.device.names().count("open"),1)
        self.open();self.say();self.settled(1)
        self.assertEqual(self.driver.device.names().count("open"),2)
    def test_off_source_gate_never_opens_mic_or_auto_reopens(self):
        gate=self.c.begin_self_output();self.assertIsNotNone(gate)
        v=self.c.capture_view();self.assertFalse(v["active"]);self.assertFalse(v["captureOpenAllowed"])
        self.assertFalse(self.host.command(dict(kind="voice_capture",enabled=True,captureRevision=v["captureRevision"])))
        self.assertEqual(self.driver.device.names(),[])
        self.assertTrue(self.c.end_self_output(gate,True));self.assertTrue(self.c.capture_view()["captureOpenAllowed"])
        self.assertEqual(self.driver.device.names(),[])
