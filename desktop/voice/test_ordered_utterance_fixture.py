"""Actual original VAD, Capture and continuous source; fake PortAudio/decoders only."""
from dataclasses import replace
import unittest

from .continuous import ContinuousSpeechSource,OrderedSpeechMark
from .controller import FOLLOW_SILENT_END,MAX_FRAMES
from .kws_policy import AcousticWake
from .ordered_audio_fixture import UtteranceSnapshot,MIN_FIXTURE_PREFIX_FRAMES
from .test_continuous import Driver,wait


class UtteranceFixtureTests(unittest.TestCase):
    def make(self,rate=16000):
        d=Driver(self,rate,ordered=True);opened=[];decodes=[];finals=[];incomplete=[]
        source=ContinuousSpeechSource(decode=lambda pcm:decodes.append(pcm) or "虚构原本机文字",
            on_open=lambda *_:opened.append(True) or True,on_onset=lambda *_:True,
            on_final=lambda *a:finals.append(a) or True,on_incomplete=lambda *a:incomplete.append(a[-1]) or True,
            on_retire=lambda *_:None,read_mode="ordered_pcm",chat_only=True,diagnostics=True)
        self.addCleanup(lambda:(source.stop(),source.join(2)))
        token=source.start(authorized=True)
        self.assertTrue(wait(lambda:bool(opened)))
        self.assertIsNotNone(token)
        self.assertTrue(source.attend(token))
        for _ in range(FOLLOW_SILENT_END):d.push(d.frame(0))
        self.assertTrue(wait(lambda:not source.diagnostic_view()["gatePending"]))
        return d,source,token,decodes,finals,incomplete

    def bind(self,s,t,deadline=None):
        owner=object()
        lane=s.open_fixture_utterances(t,owner,s._deadline if deadline is None else deadline,fixture_only=True)
        self.assertIsNotNone(lane)
        return owner,lane

    def frames(self,d,values):
        for x in values:d.push(d.frame(x))

    def receipt(self,lane,owner):
        found=[]
        def get():
            result=lane.take_snapshot(owner)
            if result is not None:found.append(result)
            return bool(found)
        self.assertTrue(wait(get),lane.reason)
        return found[0]

    def test_actual_retained_prefix_and_final_equal_original_local_pcm_all_rates(self):
        values=[0]*8+[3000+i for i in range(36)]
        for rate in (16000,44100,48000):
            with self.subTest(rate=rate):
                d,s,t,decodes,finals,_=self.make(rate)
                self.frames(d,values+[0]*(FOLLOW_SILENT_END+3))
                self.assertTrue(wait(lambda:len(finals)==1))
                original=decodes[0]
                original_start,original_end=finals[0][2:4]
                self.assertTrue(s.stop());self.assertTrue(s.join(2));self.assertTrue(s.release_known)
                self.doCleanups()
                d,s,t,decodes,finals,_=self.make(rate)
                owner,lane=self.bind(s,t)
                self.assertIsNone(s.open_fixture_audio(t,object(),s._deadline,fixture_only=True))
                self.frames(d,values)
                prefix=self.receipt(lane,owner)
                self.assertIs(type(prefix),UtteranceSnapshot);self.assertFalse(prefix.complete)
                self.assertIs(prefix.source,t);self.assertIs(prefix.scope,s._scope)
                self.assertEqual(prefix.epoch,s._epoch)
                self.assertIs(type(prefix.start),OrderedSpeechMark);self.assertIs(type(prefix.end),OrderedSpeechMark)
                self.assertGreaterEqual(len(prefix.pcm),MIN_FIXTURE_PREFIX_FRAMES*960)
                self.assertEqual(len(prefix.pcm),(prefix.last_sequence-prefix.first_sequence+1)*960)
                self.assertEqual((prefix.start.sequence,prefix.end.sequence),
                    (prefix.first_sequence-(rate!=16000),prefix.last_sequence+1))
                self.assertTrue(lane.snapshot_current(owner,prefix))
                self.assertFalse(lane.snapshot_current(object(),prefix))
                self.assertFalse(lane.snapshot_current(owner,replace(prefix)))
                self.assertIsNone(lane.take_snapshot(owner))
                self.assertIsNone(lane.take(owner));self.assertEqual(len(lane._queue),0)
                self.frames(d,[0]*(FOLLOW_SILENT_END+3))
                final=self.receipt(lane,owner)
                self.assertTrue(final.complete);self.assertIs(final.source,t)
                self.assertEqual(final.ordinal,prefix.ordinal)
                self.assertEqual(final.start,prefix.start)
                self.assertEqual((final.start.sequence,final.end.sequence),(original_start.sequence,original_end.sequence))
                self.assertEqual(final.pcm,original,"fixture must use exact original retained tail and FIR PCM")
                self.assertTrue(final.pcm.startswith(prefix.pcm))
                self.assertEqual(len(final.pcm),(final.last_sequence-final.first_sequence+1)*960)
                self.assertFalse(lane.snapshot_current(owner,prefix))
                self.assertTrue(lane.snapshot_current(owner,final))
                self.assertIsNone(lane.take_snapshot(owner))
                self.assertEqual(decodes,[]);self.assertEqual(finals,[]) # no second local/DSH turn
                self.frames(d,[3500])
                self.assertTrue(wait(lambda:not lane.snapshot_current(owner,final)))
                s.stop();self.assertTrue(s.join(2));self.assertTrue(s.release_known)
                self.doCleanups()

    def test_in_progress_before_binding_refuses_whole_and_never_local_fallback(self):
        d,s,t,decodes,finals,_=self.make()
        self.frames(d,[3200]*5)
        self.assertTrue(wait(lambda:s.diagnostic_view()["onsets"]==1))
        owner,lane=self.bind(s,t)
        self.frames(d,[3200]*35+[0]*(FOLLOW_SILENT_END+2))
        self.assertTrue(wait(lambda:lane.reason=="frame_invalid"))
        self.assertIsNone(lane.take_snapshot(owner))
        self.assertEqual(decodes,[]);self.assertEqual(finals,[])
        self.assertIsNone(s.open_fixture_utterances(t,object(),s._deadline,fixture_only=True))
        self.assertTrue(s.current(t))
        # New explicit epoch is needed, never resurrected on old lane/token.
        self.assertTrue(s.standby(t));self.assertTrue(s.attend(t))
        self.frames(d,[0]*(FOLLOW_SILENT_END+2))
        self.assertTrue(wait(lambda:not s.diagnostic_view()["gatePending"]))
        new_owner,new_lane=self.bind(s,t)
        self.frames(d,[0]*6+[3400]*12+[0]*(FOLLOW_SILENT_END+2))
        final=self.receipt(new_lane,new_owner)
        self.assertTrue(final.complete);self.assertNotEqual(final.epoch,lane._epoch)
        self.assertEqual(decodes,[]);self.assertEqual(finals,[])

    def test_only_strong_actual_standby_signal_opens_snapshot_and_no_awake_decode(self):
        d=Driver(self,ordered=True);opened=[];wakes=[];decodes=[];finals=[]
        texts=iter(("你好口问","你好叩问"))
        source=ContinuousSpeechSource(decode=lambda pcm:decodes.append(len(pcm)) or next(texts),
            on_open=lambda *_:opened.append(True) or True,on_onset=lambda *_:True,
            on_final=lambda *a:finals.append(a) or True,on_retire=lambda *_:None,
            detect_wake=lambda _:AcousticWake("你好叩问",.1,.6,1.0),
            on_wake=lambda *a:wakes.append(a[-1]) or True,
            read_mode="ordered_pcm",chat_only=True,diagnostics=True,local_wake_preview=True)
        self.addCleanup(lambda:(source.stop(),source.join(2)))
        token=source.start(authorized=True)
        self.assertTrue(wait(lambda:bool(opened)))
        self.frames(d,[0]*FOLLOW_SILENT_END)
        self.assertTrue(wait(lambda:not source.diagnostic_view()["gatePending"]))
        d.utterance(voiced=9)
        self.assertTrue(wait(lambda:len(wakes)==1))
        self.assertEqual(wakes[0].source,"acoustic_followup")
        self.assertIsNone(source.open_fixture_utterances(token,object(),source._deadline,fixture_only=True))
        self.assertTrue(source.standby(token))
        d.utterance(voiced=9)
        self.assertTrue(wait(lambda:len(wakes)==2 and source._fixture_attention_confirmed))
        self.assertEqual(wakes[1].source,"agreement")
        owner,lane=self.bind(source,token)
        self.frames(d,[0]*7+[3400]*10+[0]*(FOLLOW_SILENT_END+2))
        receipt=self.receipt(lane,owner)
        self.assertTrue(receipt.complete)
        self.assertEqual(len(decodes),2) # two actual standby candidates only
        self.assertEqual(finals,[]) # awake result only original PCM fixture
        self.assertTrue(lane.snapshot_current(owner,receipt))

    def test_unclaimed_prefix_superseded_and_retire_held_final(self):
        d,s,t,decodes,finals,_=self.make()
        owner,lane=self.bind(s,t)
        self.frames(d,[0]*7+[3200]*45+[0]*(FOLLOW_SILENT_END+2))
        self.assertTrue(wait(lambda:s.diagnostic_view()["segments"]==1))
        self.assertTrue(wait(lambda:lane._snapshot is not None and lane._snapshot.complete))
        receipt=self.receipt(lane,owner)
        self.assertTrue(receipt.complete);self.assertIsNone(lane.take_snapshot(owner))
        self.assertTrue(lane.snapshot_current(owner,receipt))
        self.assertTrue(s.standby(t))
        self.assertFalse(lane.snapshot_current(owner,receipt))
        self.assertIsNone(lane.take_snapshot(owner))
        self.assertEqual(decodes,[]);self.assertEqual(finals,[])
        self.assertTrue(s.stop());self.assertTrue(s.join(2));self.assertTrue(s.release_known)

    def test_original_overlong_incomplete_retires_prefix_no_final_or_local_fallback(self):
        d,s,t,decodes,finals,incomplete=self.make()
        owner,lane=self.bind(s,t)
        self.frames(d,[0]*6+[3000]*40)
        prefix=self.receipt(lane,owner);self.assertFalse(prefix.complete)
        self.frames(d,[3000]*(MAX_FRAMES+2)+[0]*(FOLLOW_SILENT_END+2))
        self.assertTrue(wait(lambda:"too_long" in incomplete))
        self.assertFalse(lane.snapshot_current(owner,prefix))
        self.assertIsNone(lane.take_snapshot(owner))
        self.assertEqual(decodes,[]);self.assertEqual(finals,[])
        self.assertTrue(s.current(t))
        # Explicit consumer retirement also suppresses the same epoch local
        # fallback, including a later otherwise complete utterance.
        self.assertTrue(lane.retire(owner))
        self.assertTrue(wait(lambda:d.index==d.scheduled))
        self.frames(d,[0]*6+[3900]*10+[0]*(FOLLOW_SILENT_END+2))
        self.assertTrue(wait(lambda:s.diagnostic_view()["segments"]>=1))
        self.assertIsNone(lane.take_snapshot(owner));self.assertEqual(decodes,[]);self.assertEqual(finals,[])

if __name__=="__main__":unittest.main()
