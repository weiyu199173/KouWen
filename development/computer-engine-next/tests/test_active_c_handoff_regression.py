"""Actual prepared owner C handoff and existing VoiceRuntime final inlet.

The original strict provider, owner and scheduler run against synthetic
HTTP/native receipts and in-memory JPEGs. No real devices/API or second scheduler.
"""
from dataclasses import replace
import asyncio, unittest
from unittest.mock import patch
import httpx
from computer_engine.runtime.session import ComputerSession
from computer_engine.runtime.active_c_handoff import handoff_admission
from computer_engine.runtime.c_scheduler import CExecutionBarrier
from computer_engine.speech.pipeline import SpeechStart,Transcript,Cancel
from tests.test_c_scheduler_regression import Fixture

class HandoffTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.f=Fixture(ComputerSession)
        self.external=patch.object(httpx.AsyncHTTPTransport,"handle_async_request",
                                    side_effect=AssertionError("real HTTP forbidden"))
        self.external.start()
        self.addAsyncCleanup(self.f.s.close)
        self.finals=[];self.deferred=[];self.offer_ok=True;self.source_live=True
        self.f.s._install_unified_voice_final(self.offer,lambda _:self.source_live)
    async def asyncTearDown(self):self.external.stop()
    def offer(self,intent):
        if not self.offer_ok:return False
        self.finals.append(intent);return True
    def queue(self,intent):
        self.deferred.append(intent);return True
    async def voice(self,uid,text,correction=None):
        await self.f.s.voice_event(SpeechStart(uid,0.0))
        return await self.f.s.voice_event(Transcript(uid,1,text,True,1.0),correction_of=correction)
    async def old_running(self,barrier=None):
        f=self.f;r,c=await f.claim("old")
        f.ws.pause=barrier is None
        old=await f.schedule(r,c,execution_barrier=barrier)
        self.assertEqual(old.status,"scheduled")
        if barrier is None:await asyncio.wait_for(f.ws.working.wait(),2)
        return r,c,old
    async def defer(self,r,c,enqueue=None):
        f=self.f
        return await f.s._defer_claimed_c(r,c,host_current=f.host_current,
                                         enqueue_final=enqueue or self.queue)
    def complete(self,prior,*,release=True,effect=True,frame=None):
        f=self.f;frame=frame or f.frame
        return f.s._complete_c_handoff(prior,frame,f.identities[frame.seq],
                 release_current=lambda *_:release,effect_current=lambda *_:effect,
                 observation_current=lambda *_:True)
    async def test_active_c_a_final_and_answer_leave_original_execution(self):
        f=self.f;r,c,old=await self.old_running()
        with patch.object(f.s,"start",side_effect=AssertionError("legacy replan")):
            ack=await self.voice("voice-a","what time is it",correction=old.native_ref.native_task_id)
        self.assertEqual(ack.status,"accepted")
        self.assertEqual(len(self.finals),1)
        self.assertEqual(self.finals[0].text,"what time is it")
        a,claim=await f.claim("answer",route="A",text="what time is it")
        self.assertEqual(a.decision.route,"A")
        self.assertIsNone(a.lease)
        self.assertIs(f.s.job,old.job);self.assertFalse(old.job.done())
        self.assertIsNotNone(r.lease.original_for_owner())
        self.assertEqual(len(f.brains),1)
        f.ws.release.set();await old.job
        self.assertEqual(len(f.ws.commands),1)
    async def test_continue_host_retained_freeze_actual_release_then_same_task(self):
        f=self.f;r,c,old=await self.old_running()
        r2,c2=await f.claim("more",relation="continue",text="scroll further")
        d=await self.defer(r2,c2)
        self.assertEqual(d.status,"deferred")
        self.assertEqual(len(self.deferred),1);u=self.deferred[0]
        self.assertEqual(u.final_text,"scroll further");self.assertEqual(u.old_native_id,old.native_ref.native_task_id)
        self.assertFalse(hasattr(u,"proposal"));self.assertFalse(hasattr(u,"frame_identity"))
        self.assertTrue(old.job.done());self.assertEqual(f.ws.commands,[])
        self.assertIsNone(r2.lease.original_for_owner());self.assertIsNone(r.lease.original_for_owner())
        self.assertEqual(len(f.brains),1)
        # A raw old result or new request before actual release/effect proof
        # cannot schedule the same or a new native action.
        self.assertEqual(self.complete(old.native_ref).status,"awaiting_readback") # original frame is never release readback
        f.publish("blue",f.client_at+1)
        self.assertEqual(self.complete(old.native_ref,release=False).status,"awaiting_readback")
        self.assertEqual(self.complete(old.native_ref,effect=False).status,"awaiting_readback")
        r3,c3=await f.claim("premature",relation="continue",text=u.final_text,utterance_id=u.utterance_id)
        self.assertEqual((await f.schedule(r3,c3)).status,"blocked_prior_outcome")
        self.assertEqual(len(f.brains),1);self.assertEqual(f.ws.commands,[])
        self.assertEqual(self.complete(old.native_ref).status,"ready_to_reobserve")
        # Readback captured before verification is already usable. No new
        # frame is captured just because independent verification returned.
        readback=f.frame;seq=readback.seq
        r4,c4=await f.claim("fresh",relation="continue",text=u.final_text,utterance_id=u.utterance_id)
        self.assertIs(r4.lease.original_for_owner(),readback)
        self.assertEqual(f.s.ring.seq,seq)
        f.ws.pause=False
        second=await f.schedule(r4,c4);await second.job
        self.assertEqual(second.status,"scheduled")
        self.assertEqual(second.native_ref.native_task_id,old.native_ref.native_task_id)
        self.assertEqual(second.native_ref.revision,old.native_ref.revision)
        self.assertEqual(len(f.brains),2);self.assertEqual(len(f.s.tasks.list()),1)
        self.assertEqual(f.brains[-1].task,"scroll further")
        self.assertEqual(len(f.ws.commands),1)
        self.assertEqual(f.ws.commands[0]["frame_seq"],seq)
    async def test_revise_exact_old_revision_other_task_untouched_and_stale_claim(self):
        f=self.f;r,c,old=await self.old_running()
        other=f.s.tasks.add("unrelated queued task",activate=False)
        r0,c0=await f.claim("wrong",relation="revise",revision=2,task="other-task",text="not this execution")
        denied=await self.defer(r0,c0)
        self.assertNotEqual(denied.status,"deferred")
        self.assertFalse(old.job.done())
        r2,c2=await f.claim("revise",relation="revise",revision=2,text="open other item")
        d=await self.defer(r2,c2)
        self.assertEqual(d.status,"deferred")
        self.assertTrue(old.job.done())
        self.assertEqual(f.s.tasks.get(other.id).status,"queued")
        self.assertNotIn(other.id,f.s.stopped)
        self.assertEqual(len(self.deferred),1);u=self.deferred[0]
        self.assertEqual((u.old_revision,u.revision),(1,2))
        f.publish("blue",f.client_at+1);self.assertEqual(self.complete(old.native_ref).status,"ready_to_reobserve")
        stale=replace(c2.decision.binding,frame_identity=f.identity)
        self.assertFalse(handoff_admission(f.s,stale,"revise")[0]) # retired proposal request cannot replay
        r3,c3=await f.claim("reroute",relation="revise",revision=2,text=u.final_text,utterance_id=u.utterance_id)
        f.ws.pause=False
        new=await f.schedule(r3,c3);await new.job
        self.assertEqual(new.native_ref.native_task_id,old.native_ref.native_task_id)
        self.assertEqual(new.native_ref.revision,2)
        self.assertEqual(f.s.tasks.get(other.id).status,"queued")
        self.assertEqual(len(f.ws.commands),1)
    async def test_later_revise_while_handoff_pending_supersedes_old_continue(self):
        f=self.f;r,c,old=await self.old_running()
        r2,c2=await f.claim("more",relation="continue",text="scroll more")
        self.assertEqual((await self.defer(r2,c2)).status,"deferred")
        self.assertTrue(old.job.done())
        # Host still receives another finalized utterance while old release
        # is unverified. Its newer revision supersedes the earlier continue.
        f.publish("blue",f.client_at+1)
        r3,c3=await f.claim("revise",relation="revise",revision=2,text="different item")
        self.assertEqual((await self.defer(r3,c3)).status,"deferred")
        self.assertEqual([x.final_text for x in self.deferred],["scroll more","different item"])
        self.assertEqual(len(f.brains),1);self.assertEqual(f.ws.commands,[])
        self.assertEqual(self.complete(old.native_ref).status,"ready_to_reobserve")
        first=self.deferred[0]
        a,c=await f.claim("obsolete",relation="continue",text=first.final_text,utterance_id=first.utterance_id)
        self.assertEqual((await f.schedule(a,c)).status,"blocked_prior_outcome")
        second=self.deferred[1]
        a,c=await f.claim("latest",relation="revise",revision=2,text=second.final_text,utterance_id=second.utterance_id)
        f.ws.pause=False
        new=await f.schedule(a,c);await new.job
        self.assertEqual(new.native_ref.native_task_id,old.native_ref.native_task_id)
        self.assertEqual(new.native_ref.revision,2)
        self.assertEqual(len(f.ws.commands),1)

    async def test_queue_failure_never_stops_old_task(self):
        f=self.f;r,c,old=await self.old_running()
        r2,c2=await f.claim("more",relation="continue",text="further")
        failed=await self.defer(r2,c2,enqueue=lambda _:False)
        self.assertEqual(failed.status,"final_not_queued")
        self.assertFalse(old.job.done());self.assertIsNotNone(r.lease.original_for_owner())
        self.assertEqual(f.ws.commands,[])
        f.ws.release.set();await old.job
        self.assertEqual(len(f.ws.commands),1)
    async def test_native_targeted_stop_preserves_independent_asr_and_mute(self):
        f=self.f;r,c,old=await self.old_running()
        asr_stop=asyncio.Event()
        asr=asyncio.create_task(asr_stop.wait());f.s.transcription=asr
        try:
            await f.s.voice_event(Cancel(None,"speech","mute",0.0))
            self.assertFalse(old.job.done())
            self.assertFalse(asr.done())
            # Original authenticated native user-input NACK (already locally
            # released by the fixture owner), now targets only current C.
            await f.s.receive('{"type":"computer.input.nack","data":{"scope":"user-input"}}')
            self.assertTrue(old.job.done());self.assertEqual(f.ws.commands,[])
            self.assertFalse(asr.done())
        finally:asr_stop.set();await asr
    async def test_active_pending_transfer_stop_has_no_input_and_no_asr_cancel(self):
        f=self.f;barrier=CExecutionBarrier();r,c,old=await self.old_running(barrier)
        asr_stop=asyncio.Event();asr=asyncio.create_task(asr_stop.wait());f.s.transcription=asr
        try:
            r2,c2=await f.claim("revise",relation="revise",revision=2,text="change")
            deferred=await self.defer(r2,c2)
            self.assertEqual(deferred.status,"deferred")
            self.assertTrue(old.job.done());self.assertFalse(barrier.pending)
            self.assertEqual(f.ws.commands,[]);self.assertFalse(asr.done())
        finally:asr_stop.set();await asr
    async def test_voice_queue_backpressure_exact_final_no_legacy_replan(self):
        f=self.f;self.offer_ok=False
        with patch.object(f.s,"start",side_effect=AssertionError("legacy start")):
            first=await self.voice("v1","scroll later")
            self.assertEqual(first.status,"awaiting_host")
            self.assertEqual(self.finals,[])
            self.offer_ok=True
            changed=await f.s.voice_event(Transcript("v1",1,"changed",True,1.0))
            self.assertEqual(changed.status,"not_admitted")
            second=await self.voice("v2","time")
            self.assertEqual(second.status,"accepted")
            retry=await f.s.voice_input.retry_unified_final("v1",1)
            self.assertEqual(retry.status,"accepted")
            self.assertEqual([x.text for x in self.finals],["time","scroll later"])
            self.assertEqual((await f.s.voice_input.retry_unified_final("v1",1)).status,"not_admitted")
        self.assertEqual(f.brains,[]);self.assertEqual(f.s.tasks.list(),[])
    async def test_late_retired_voice_stop_cannot_touch_current_task(self):
        f=self.f;r,c,old=await self.old_running()
        self.source_live=False
        stop=await self.voice("old-source","stop")
        self.assertEqual(stop.status,"source_retired")
        self.assertFalse(old.job.done())
        self.source_live=True
        await self.voice("current-source","stop")
        self.assertTrue(old.job.done());self.assertEqual(f.ws.commands,[])

if __name__=="__main__":unittest.main()
