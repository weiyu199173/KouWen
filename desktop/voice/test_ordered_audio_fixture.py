"""Actual original ordered Capture + ContinuousSpeechSource with scripted
PortAudio only. No device, API, model, file recording or external send.
"""
from array import array
from dataclasses import replace
import threading
import time
import unittest
from unittest.mock import patch

from . import mic
from .continuous import ContinuousSpeechSource
from .controller import FOLLOW_SILENT_END
from .kws_policy import AcousticWake
from .ordered_audio_fixture import FrameTicket,MAX_FIXTURE_AUDIO_FRAMES
from .test_continuous import Driver,wait


class AudioIngressTests(unittest.TestCase):
    def make(self,rate=16000,*,wake=False,text=None):
        d=Driver(self,rate,ordered=True);opened=threading.Event();wakes=[]
        s=ContinuousSpeechSource(decode=text or (lambda _: "公开虚构完整语句"),
            on_open=lambda *_:opened.set() or True,on_onset=lambda *_:True,on_final=lambda *_:True,
            on_retire=lambda *_:None,read_mode="ordered_pcm",chat_only=True,diagnostics=True,
            local_wake_preview=wake,detect_wake=(lambda _:AcousticWake("你好叩问",.1,.6,1.0)) if wake else None,
            on_wake=(lambda *args:wakes.append(args[-1]) or True) if wake else None)
        self.addCleanup(lambda:(s.stop(),s.join(3)))
        token=s.start(authorized=True)
        self.assertTrue(opened.wait(2));self.assertTrue(s.current(token))
        return d,s,token,wakes

    def quiet_gate(self,d,s):
        for _ in range(FOLLOW_SILENT_END):d.push(d.frame(0))
        self.assertTrue(wait(lambda:not s.diagnostic_view()["gatePending"]))

    def push(self,d,s,value=0):
        before=s.diagnostic_view()["validFrames"]
        d.push(d.frame(value))
        self.assertTrue(wait(lambda:s.diagnostic_view()["validFrames"]>before))

    def open(self,s,t,owner=None,deadline=None):
        owner=object() if owner is None else owner
        lane=s.open_fixture_audio(t,owner,s._deadline if deadline is None else deadline,fixture_only=True)
        self.assertIsNotNone(lane)
        return owner,lane

    def test_actual_scope_boundary_exact_ticket_once_and_fir_history_three_rates(self):
        for rate in (16000,44100,48000):
            with self.subTest(rate=rate):
                # Driver mocks are scoped per subcase via explicit cleanup.
                d,s,t,_=self.make(rate);owner=object()
                self.assertIsNone(s.open_fixture_audio(t,owner,s._deadline,fixture_only=True))
                self.assertTrue(s.attend(t))
                self.assertIsNone(s.open_fixture_audio(t,owner,s._deadline,fixture_only=True))
                self.quiet_gate(d,s)
                self.assertIsNone(s.open_fixture_audio(t,owner,s._deadline))
                self.assertIsNone(s.open_fixture_audio(object(),owner,s._deadline,fixture_only=True))
                self.assertIsNone(s.open_fixture_audio(t,"owner",s._deadline,fixture_only=True))
                self.push(d,s,100) # a legitimate earlier received fixture block
                owner,lane=self.open(s,t,owner)
                cutoff=lane._floor
                self.assertEqual(cutoff,s._capture._callback_sequence)
                self.assertIsNone(s.open_fixture_audio(t,object(),s._deadline,fixture_only=True))
                self.push(d,s,200)
                if rate!=16000:
                    self.assertIsNone(lane.take(owner),"first fresh block still has pre-boundary FIR support")
                    self.push(d,s,300)
                self.assertIsNone(lane.take(object()))
                ticket=lane.take(owner)
                self.assertIs(type(ticket),FrameTicket)
                self.assertIs(ticket.source,t);self.assertIs(ticket.scope,s._scope)
                self.assertEqual(ticket.sequence,cutoff+(1 if rate==16000 else 2))
                self.assertEqual(ticket.epoch,s._epoch)
                self.assertIsNone(ticket.utterance)
                self.assertFalse(hasattr(ticket,"pcm"))
                self.assertIsNone(lane.take(owner))
                self.assertIsNone(lane.claim(object(),ticket))
                self.assertIsNone(lane.claim(owner,replace(ticket)))
                self.assertTrue(lane.current(owner,ticket))
                pcm=lane.claim(owner,ticket)
                self.assertIs(type(pcm),bytes);self.assertEqual(len(pcm),960)
                if rate==16000:self.assertEqual(pcm,d.frame(200))
                self.assertIsNone(lane.claim(owner,ticket))
                self.assertTrue(lane.current(owner,ticket)) # only latest receipt before next take
                self.push(d,s,400);following=lane.take(owner)
                self.assertEqual(following.sequence,ticket.sequence+1)
                self.assertFalse(lane.current(owner,ticket))
                self.assertTrue(lane.retire(owner));self.assertIsNone(lane.claim(owner,following))
                self.assertIsNone(s.open_fixture_audio(t,owner,s._deadline,fixture_only=True))
                s.stop();self.assertTrue(s.join(2));self.assertTrue(s.release_known)
                self.assertEqual((d.device.names().count("open"),d.device.names().count("close")),(1,1))
                # Each new subcase re-patches the current fixture wrapper;
                # restore all mock state before constructing another Driver.
                self.doCleanups()

    def test_weak_wake_never_opens_lane_strong_confirmed_wake_does(self):
        texts=iter(("你好口问","你好叩问"))
        d,s,t,wakes=self.make(wake=True,text=lambda _:next(texts))
        self.quiet_gate(d,s);d.utterance(voiced=9)
        self.assertTrue(wait(lambda:len(wakes)==1));self.assertEqual(wakes[0].source,"acoustic_followup")
        self.assertTrue(s._awake)
        self.assertIsNone(s.open_fixture_audio(t,object(),s._deadline,fixture_only=True))
        self.assertTrue(s.standby(t))
        d.utterance(voiced=9)
        self.assertTrue(wait(lambda:len(wakes)==2 and s._fixture_attention_confirmed))
        self.assertEqual(wakes[-1].source,"agreement")
        owner,lane=self.open(s,t)
        self.push(d,s);token=lane.take(owner)
        self.assertIs(type(token),FrameTicket)
        self.assertEqual(len(lane.claim(owner,token)),960)

    def test_total_queue_including_held_backpressure_retires_without_dropped_frame_resume(self):
        d,s,t,_=self.make();self.assertTrue(s.attend(t));self.quiet_gate(d,s)
        owner,lane=self.open(s,t)
        self.push(d,s);held=lane.take(owner);self.assertIs(type(held),FrameTicket)
        for i in range(MAX_FIXTURE_AUDIO_FRAMES-1):self.push(d,s)
        self.assertIsNone(lane.reason)
        self.push(d,s)
        self.assertEqual(lane.reason,"backpressure")
        self.assertIsNone(lane.claim(owner,held));self.assertIsNone(lane.take(owner))
        self.assertFalse(lane.current(owner,held))
        self.assertIsNone(s.open_fixture_audio(t,owner,s._deadline,fixture_only=True))
        self.assertTrue(s.current(t),"fixture failure grants no fallback/new lane; original local source unaffected")

    def test_real_source_standby_epoch_and_close_drop_held_audio(self):
        d,s,t,_=self.make();self.assertTrue(s.attend(t));self.quiet_gate(d,s)
        owner,lane=self.open(s,t);self.push(d,s);held=lane.take(owner)
        self.assertTrue(s.standby(t));self.assertEqual(lane.reason,"source_changed")
        self.assertIsNone(lane.claim(owner,held));self.assertTrue(s.current(t))
        self.assertIsNone(s.open_fixture_audio(t,owner,s._deadline,fixture_only=True))
        self.assertTrue(s.attend(t));new_owner,next_lane=self.open(s,t)
        self.push(d,s);new_ticket=next_lane.take(new_owner)
        self.assertNotEqual(new_ticket.epoch,held.epoch);self.assertIsNone(lane.claim(owner,held))
        self.assertTrue(s.stop());self.assertIsNone(next_lane.claim(new_owner,new_ticket))
        self.assertTrue(s.join(2));self.assertTrue(s.release_known)
        self.assertEqual(d.device.names().count("close"),1)

    def test_deadline_and_invalid_ordered_frame_retire_the_lane_only(self):
        d,s,t,_=self.make();self.assertTrue(s.attend(t));self.quiet_gate(d,s)
        owner,lane=self.open(s,t,deadline=time.monotonic()+.15)
        self.push(d,s);held=lane.take(owner)
        self.assertTrue(wait(lambda:lane.reason=="expired",seconds=1))
        self.assertIsNone(lane.claim(owner,held))
        self.assertTrue(s.standby(t));self.assertTrue(s.attend(t))
        owner,lane=self.open(s,t)
        real=mic.Capture.read_sequence
        def altered(c,scope,timeout=.05):
            frame=real(c,scope,timeout)
            if frame is not None:return replace(frame,sequence=frame.sequence+1,support_first=frame.sequence+1,support_last=frame.sequence+1)
            return frame
        with patch.object(mic.Capture,"read_sequence",altered):
            # The first iteration may already be waiting in old reader.
            # Ensure at least one actual later callback reads via this patch.
            for _ in range(3):self.push(d,s)
            self.assertIn(lane.reason,("sequence_changed","frame_invalid"))
            self.assertIsNone(lane.take(owner))
        self.assertTrue(s.current(t))

    def test_actual_capture_fault_immediately_denies_already_held_ticket(self):
        d,s,t,_=self.make();self.assertTrue(s.attend(t));self.quiet_gate(d,s)
        owner,lane=self.open(s,t);self.push(d,s)
        held=lane.take(owner);self.assertTrue(lane.current(owner,held))
        # The actual source reader would soon consume this fault. A claimed
        # local packet already held by another worker must fail immediately.
        try:d.device.feed(status=True)
        except d.device.CallbackAbort:pass
        self.assertFalse(lane.current(owner,held));self.assertIsNone(lane.claim(owner,held))
        self.assertTrue(s.join(2));self.assertTrue(s.release_known)
        self.assertEqual(s.reason,"capture_failed")
        self.assertIn(s.diagnostic_view()["captureFailureKind"],("callback_status","callback_reader_busy"))
        self.assertEqual(lane.reason,"source_changed")

    def test_nonblocking_boundary_only_exact_scope(self):
        d,s,t,_=self.make();self.assertTrue(s.attend(t));self.quiet_gate(d,s)
        c,scope=s._capture,s._scope
        self.assertIsNone(c.sequence_boundary(mic.SequenceScope(object(),0,16000)))
        ready,release=threading.Event(),threading.Event()
        def hold():
            with c._cond:ready.set();release.wait(2)
        th=threading.Thread(target=hold)
        th.start()
        try:
            self.assertTrue(ready.wait(1))
            begin=time.monotonic()
            self.assertIsNone(c.sequence_boundary(scope))
            self.assertLess(time.monotonic()-begin,.10)
        finally:release.set();th.join(1)

if __name__=="__main__":unittest.main()
