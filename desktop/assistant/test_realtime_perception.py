"""Provider-neutral normalized fixture, no external provider or device."""
from dataclasses import replace
import json
import time
import unittest
from threading import Event,Thread
from unittest.mock import patch

from .realtime_perception import (MemoryRealtimeTransport,RealtimePerception,
                                  AudioChunk,InputEvent,FRAME_BYTES)

PCM=b"\x11\x00"*(FRAME_BYTES//2)


class PerceptionContract(unittest.TestCase):
    def make(self,capacity=8,frames=12,seconds=20):
        self.owner,self.source,self.epoch=object(),object(),object()
        self.live=True;self.ord=1;self.frame_live=True;self.end_live=True;self.awake=False
        self.retired=0;self.endpoint=object();self.last=None;self.witness=object()
        self.transport=MemoryRealtimeTransport(capacity)
        def current(src,epoch):return self.live and self.awake and src is self.source and epoch is self.epoch
        def activity(a):return a.source is self.source and a.epoch is self.epoch and a.ordinal==self.ord
        def frame(c):return self.frame_live and c.receipt is self.witness and c.pcm==PCM
        def endpoint(a,last,proof):return self.end_live and proof is self.endpoint and last==self.last
        def retire():self.retired+=1;return True
        self.args=dict(owner=self.owner,source=self.source,epoch=self.epoch,current=current,
            activity_current=activity,frame_current=frame,endpoint_current=endpoint,retire_ingress=retire,
            deadline=time.monotonic()+seconds,max_frames=frames)
        self.r=RealtimePerception(self.transport,**self.args)
        self.addCleanup(self.r.revoke,self.owner)
        return self.r

    def start(self,first=10):
        self.awake=True
        self.assertTrue(self.r.start(self.owner,confirmed=True,awake=True))
        return self.begin(first)

    def begin(self,first=10):
        a=self.r.begin(self.owner,self.ord,first)
        self.assertIsNotNone(a)
        out=self.transport.take_sent();self.assertEqual(out.kind,"begin");self.assertIs(out.activity,a)
        return a

    def chunk(self,a,n):return AudioChunk(a,n,PCM,self.witness)
    def audio(self,a,n):
        self.assertTrue(self.r.send_audio(self.owner,self.chunk(a,n)))
        out=self.transport.take_sent()
        self.assertEqual((out.kind,out.sequence,out.pcm),("audio",n,PCM));self.assertIs(out.activity,a)
    def seal(self,a,n):
        self.last=n
        self.assertTrue(self.r.seal(self.owner,a,n,self.endpoint))
        out=self.transport.take_sent();self.assertEqual((out.kind,out.sequence),("end",n));self.assertIs(out.activity,a)
    def event(self,a,n,kind,text=""):
        self.assertTrue(self.transport.inject(InputEvent(a,n,kind,text)))
        return self.r.poll(self.owner)
    def assert_retired(self,why):
        f=self.r.report()
        self.assertTrue(f["retired"]);self.assertEqual(f["reason"],why)
        self.assertTrue(f["localCloseKnown"]);self.assertTrue(f["ingressRetireKnown"])
        self.assertEqual(self.retired,1)
        self.assertIsNone(self.transport.take_sent())
        self.assertFalse(self.r.start(self.owner,confirmed=True,awake=True))
        self.assertIsNone(self.r.begin(self.owner,self.ord+1,200))

    def test_no_pre_wake_open_audio_wrong_owner_or_second_transport_owner(self):
        self.make()
        self.assertFalse(self.r.start(self.owner,confirmed=True,awake=False))
        self.assertFalse(self.r.start(object(),confirmed=True,awake=True))
        self.assertIsNone(self.r.begin(self.owner,1,10))
        self.assertEqual(self.r.report()["audioAttempts"],0)
        self.assertFalse(self.r.report()["opened"])
        self.assertIsNone(self.transport.take_sent())
        # A mere second owner cannot reserve/close the existing transport.
        with self.assertRaises(ValueError):RealtimePerception(self.transport,**{**self.args,"owner":object()})
        self.assertFalse(self.r.revoke(object()))
        self.assertTrue(self.r.revoke(self.owner));self.awake=True
        self.assert_retired("withdrawn")
        self.assertFalse(self.r.report()["opened"])
        # Even an explicitly claimed awake start cannot override current
        # source rejection. Observed invalid epoch is permanently closed.
        self.make()
        self.assertFalse(self.r.start(self.owner,confirmed=True,awake=True))
        self.awake=True
        self.assert_retired("source_retired")

    def test_partial_only_final_requires_local_seal_and_one_take_old_event_ignored(self):
        self.make();a=self.start();self.audio(a,10);self.audio(a,11)
        partial=self.event(a,1,"input_partial","先安排")
        self.assertEqual((partial.final,partial.text),(False,"先安排"))
        self.assertTrue(self.r.caption_current(self.owner,partial))
        self.assertIsNone(self.r.take_final(self.owner,a))
        self.seal(a,11)
        self.assertIsNone(self.event(a,2,"input_final","先安排一次合成读书计划"))
        self.assertIsNone(self.r.take_final(object(),a))
        final=self.r.take_final(self.owner,a)
        self.assertTrue(final.final);self.assertEqual(final.text,"先安排一次合成读书计划")
        self.assertIsNone(self.r.take_final(self.owner,a))
        self.assertFalse(self.r.caption_current(self.owner,partial))
        self.assertTrue(self.r.candidate_current(self.owner,final))
        self.ord=2;b=self.begin(20)
        self.assertFalse(self.r.candidate_current(self.owner,final))
        # Late event tied to a previous, consumed activity can't appear in
        # the new transcript or act as new user speech.
        self.assertIsNone(self.event(a,3,"input_final","旧合成文字"))
        self.assertIsNone(self.event(a,4,"interrupted"))
        self.audio(b,20);self.seal(b,20)
        self.event(b,1,"input_final","另一合成完整语句")
        self.assertEqual(self.r.take_final(self.owner,b).text,"另一合成完整语句")
        report=self.r.report()
        self.assertEqual((report["audioAttempts"],report["audioAccepted"],report["controlAttempts"],
                          report["completeCandidates"],report["oldEvents"]),(3,3,4,2,2))
        self.assertNotIn("合成",json.dumps(report,ensure_ascii=False))
        self.assertNotIn("pcm",json.dumps(report))

    def test_provider_early_final_and_model_tool_audio_screen_never_make_goals(self):
        for kind in ("input_final","turnComplete","model_text","audio_out","tool_call","screen_understanding"):
            with self.subTest(kind=kind):
                self.make();a=self.start();self.audio(a,10)
                self.assertIsNone(self.event(a,1,kind,"不得自动提交的合成消息"))
                self.assertIsNone(self.r.take_final(self.owner,a));self.assert_retired("protocol_invalid")

    def test_wrong_sequence_or_receipt_never_reaches_transport(self):
        for bad in ("gap","foreign","size","revoked_receipt"):
            with self.subTest(bad=bad):
                self.make();a=self.start();c=self.chunk(a,10)
                if bad=="gap":c=replace(c,sequence=11)
                elif bad=="foreign":c=replace(c,receipt=object())
                elif bad=="size":c=replace(c,pcm=b"\0")
                else:self.frame_live=False
                self.assertFalse(self.r.send_audio(self.owner,c));self.assert_retired("frame_invalid")
                self.assertEqual(self.r.report()["audioAttempts"],0)

    def test_endpoint_must_be_exact_before_and_at_final_consumption(self):
        self.make();a=self.start();self.audio(a,10);self.last=10
        self.assertFalse(self.r.seal(self.owner,a,10,object()));self.assert_retired("endpoint_invalid")
        self.make();a=self.start();self.audio(a,10);self.seal(a,10)
        self.event(a,1,"input_final","合成计划")
        self.end_live=False
        self.assertIsNone(self.r.take_final(self.owner,a));self.assert_retired("endpoint_invalid")

    def test_new_activity_while_old_unsettled_vetoes_old_epoch_without_retry(self):
        self.make();a=self.start();self.audio(a,10)
        self.event(a,1,"input_partial","尚未完整的语段")
        self.ord=2
        self.assertIsNone(self.r.begin(self.owner,2,20));self.assert_retired("interrupted")
        self.assertFalse(self.transport.inject(InputEvent(a,2,"input_final","迟来的旧语段")))
        self.assertIsNone(self.r.take_final(self.owner,a))
        self.assertEqual(self.r.report()["audioAttempts"],1)

    def test_disconnect_or_source_revoke_before_pending_final(self):
        for why in ("disconnected","source_retired","muted","stop","withdrawn"):
            with self.subTest(why=why):
                self.make();a=self.start();self.audio(a,10);self.seal(a,10)
                self.event(a,1,"input_final","尚未交给原Host的合成结果")
                if why=="disconnected":self.transport.disconnect()
                elif why=="source_retired":self.live=False
                else:self.assertTrue(self.r.revoke(self.owner,why))
                self.assertIsNone(self.r.take_final(self.owner,a));self.assert_retired(why)

    def test_post_delivery_revocation_deauthorizes_original_owner_handoff(self):
        self.make();a=self.start();self.audio(a,10);self.seal(a,10)
        self.event(a,1,"input_final","虚构交付候选")
        final=self.r.take_final(self.owner,a)
        self.assertTrue(self.r.candidate_current(self.owner,final))
        self.transport.disconnect()
        self.assertFalse(self.r.candidate_current(self.owner,final))
        self.assert_retired("disconnected")

    def test_memory_backpressure_inbound_or_outbound_is_not_a_silent_drop(self):
        self.make(capacity=1);a=self.start()
        self.assertTrue(self.r.send_audio(self.owner,self.chunk(a,10))) # no drain
        self.assertFalse(self.r.send_audio(self.owner,self.chunk(a,11)))
        self.assert_retired("backpressure")
        self.assertEqual((self.r.report()["audioAttempts"],self.r.report()["audioAccepted"]),(2,1))
        self.make(capacity=1);a=self.start();self.audio(a,10)
        self.assertTrue(self.transport.inject(InputEvent(a,1,"input_partial","片段")))
        self.assertFalse(self.transport.inject(InputEvent(a,2,"input_partial","下一个片段")))
        self.assertIsNone(self.r.poll(self.owner));self.assert_retired("backpressure")

    def test_inflight_send_revocation_and_post_send_receipt_loss(self):
        self.make();a=self.start()
        entered,go=Event(),Event();self.addCleanup(go.set);out=[]
        orig=self.transport.send
        def held(lease,packet):
            entered.set();self.assertTrue(go.wait(3));return orig(lease,packet)
        with patch.object(self.transport,"send",side_effect=held):
            t=Thread(target=lambda:out.append(self.r.send_audio(self.owner,self.chunk(a,10))))
            t.start()
            try:
                self.assertTrue(entered.wait(1));before=time.monotonic()
                self.assertTrue(self.r.revoke(self.owner,"muted"))
                self.assertLess(time.monotonic()-before,1)
                self.assertTrue(t.is_alive())
            finally:go.set();t.join(2)
        self.assertEqual(out,[False]);self.assert_retired("muted")
        self.assertEqual((self.r.report()["audioAttempts"],self.r.report()["audioAccepted"]),(1,0))
        self.make();a=self.start();orig=self.transport.send
        def lost(lease,packet):
            result=orig(lease,packet);self.frame_live=False;return result
        with patch.object(self.transport,"send",side_effect=lost):
            self.assertFalse(self.r.send_audio(self.owner,self.chunk(a,10)))
        self.assert_retired("frame_invalid")
        self.assertEqual((self.r.report()["audioAttempts"],self.r.report()["audioAccepted"]),(1,0))

    def test_absolute_deadline_and_budget_not_refunded(self):
        self.make(seconds=.15);a=self.start();self.audio(a,10)
        time.sleep(.16)
        self.assertIsNone(self.r.poll(self.owner));self.assert_retired("expired")
        self.make(frames=1);a=self.start();self.audio(a,10)
        self.assertFalse(self.r.send_audio(self.owner,self.chunk(a,11)));self.assert_retired("budget")
        self.assertEqual(self.r.report()["audioAttempts"],1)

    def test_repeated_or_unknown_provider_receipt_rejected(self):
        self.make();a=self.start();self.audio(a,10)
        self.event(a,1,"input_partial","第一个临时片段")
        self.assertIsNone(self.event(a,1,"input_partial","重复"))
        self.assert_retired("protocol_invalid")
        self.make();a=self.start();self.audio(a,10)
        self.assertIsNone(self.event(object(),1,"input_partial","未知归属"))
        self.assert_retired("protocol_invalid")


if __name__=="__main__":unittest.main()
