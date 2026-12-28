"""Actual prepared Session/Brain/FrameRing and synthetic native handoff WS.
No real OS/backend/model/network. Native core actual Rust is tested separately.
"""
from dataclasses import replace
import asyncio,json,unittest
from unittest.mock import patch
import httpx
from computer_engine.runtime.session import ComputerSession
from computer_engine.runtime.c_scheduler import CExecutionBarrier
from computer_engine.runtime.native_handoff_wire import KIND,native_channel
from computer_engine.runtime.active_c_handoff import handoffs
from computer_engine.speech.pipeline import SpeechStart,Transcript
from tests.test_c_scheduler_regression import Fixture

class StrictHandoffTests(unittest.IsolatedAsyncioTestCase):
 async def asyncSetUp(self):
    self.f=Fixture(ComputerSession);self.s=self.f.s;self.s.capabilities.add(KIND)
    self.external=patch.object(httpx.AsyncHTTPTransport,"handle_async_request",side_effect=AssertionError("real HTTP forbidden"));self.external.start()
    self.addAsyncCleanup(self.s.close)
    self.finals=[];self.queued=[];self.wire=[]
    self.s._install_unified_voice_final(lambda u:self.finals.append(u) is None,lambda _:True)
    original=self.f.ws.send
    async def send(raw):
        m=json.loads(raw)
        if m["type"]==KIND:
            self.wire.append(m["data"])
            return
        return await original(raw)
    self.f.ws.send=send
 async def asyncTearDown(self):self.external.stop()
 async def wait_for(self,predicate):
    async with asyncio.timeout(2):
        while not predicate():await asyncio.sleep(.001)
 def envelope(self,kind,d,session=None):
    return json.dumps(dict(type=kind,id="native-fixture",session=session or self.s.id,ts=self.f.client_at,data=d))
 async def receive(self,kind,d,session=None):
    return await self.s.receive(self.envelope(kind,d,session))
 async def running(self):
    f=self.f;r,c=await f.claim("old");f.ws.pause=True
    old=await f.schedule(r,c);self.assertEqual(old.status,"scheduled")
    await asyncio.wait_for(f.ws.working.wait(),2)
    return r,old
 async def deferred(self):
    r,old=await self.running();f=self.f
    r2,c2=await f.claim("next",relation="continue",text="scroll more")
    async with asyncio.timeout(.2):
        d=await self.s._defer_claimed_c(r2,c2,host_current=f.host_current,
                        enqueue_final=lambda u:self.queued.append(u) is None)
    self.assertEqual(d.status,"deferred");self.assertEqual(len(self.queued),1)
    self.assertIsNone(r.lease.original_for_owner());self.assertIsNone(r2.lease.original_for_owner())
    h=handoffs(self.s)[("profile","task")]
    await self.wait_for(lambda:self.wire)
    self.assertEqual(self.wire[0]["op"],"release")
    self.assertTrue(old.job.done());self.assertIsNone(self.s.current)
    self.assertEqual(f.ws.commands,[])
    return old,h,self.wire[0]
 async def ack_release(self,request,*,status="released",tag=True,wrong=False):
    b=request["binding"];f=self.f
    if tag:
        await self.receive("computer.input.nack",dict(scope="user-input",released=[],cmd_ids=[],kouwen_handoff=b))
    data=dict(v=1,op="release_receipt",binding=b,receipt=dict(session=self.s.id,
          handoff_seq=b["handoff_seq"],handoff_id=b["handoff_id"],status=status,
          at=f.client_at+.5,frame_floor=f.frame.seq,cancelled_cmd_ids=[],released=[]))
    if wrong:data["receipt"]["handoff_id"]="f"*64
    return await self.receive(KIND,data)
 def complete(self,old):
    f=self.f
    return self.s._complete_c_handoff(old.native_ref,f.frame,f.identity,release_current=lambda *_:True,
                         effect_current=lambda *_:True,observation_current=lambda *_:True)
 async def next_job(self):
    f=self.f;u=self.queued[0]
    r,c=await f.claim("reroute",relation="continue",text=u.final_text,utterance_id=u.utterance_id)
    barrier=CExecutionBarrier();next_=await f.schedule(r,c,execution_barrier=barrier)
    self.assertEqual(next_.status,"scheduled");self.assertEqual(f.ws.commands,[])
    self.assertTrue(barrier.release())
    await self.wait_for(lambda:len(self.wire)>1)
    self.assertEqual(self.wire[1]["op"],"resume");return next_
 async def test_real_reader_unblocked_and_same_frame_no_plan_before_resume_ack(self):
    old,h,release=await self.deferred();f=self.f
    await self.s.voice_event(SpeechStart("speech-during-release",0.0))
    offer=await self.s.voice_event(Transcript("speech-during-release",1,"what time is it",True,1.0))
    self.assertEqual(offer.status,"accepted");self.assertEqual(len(self.finals),1)
    # A native receipt omitting the matching tagged NACK is not accepted.
    self.assertFalse(await self.ack_release(release,tag=False))
    self.assertFalse(await self.ack_release(release,wrong=True))
    # A correct receipt arrives on the same original WS receive lane as frames.
    self.assertTrue(await self.ack_release(release,tag=False))
    await h.freeze_worker
    self.assertEqual(h.phase,"release_pending")
    self.assertEqual(self.complete(old).status,"awaiting_readback")
    f.publish("white",f.client_at+.25)
    self.assertEqual(self.complete(old).status,"awaiting_readback") # real native at > capture
    f.publish("blue",f.client_at+1)
    self.assertEqual(self.complete(old).status,"ready_to_reobserve")
    ref=f.frame;seq=ref.seq;f.ws.pause=False
    next_=await self.next_job()
    self.assertEqual(f.ws.commands,[]);self.assertFalse(next_.job.done())
    resume=self.wire[1];self.assertEqual(resume["frame_seq"],seq)
    self.assertEqual(self.s.ring.newest().seq,seq)
    wrong=dict(resume,op="resume_receipt",frame_hash="0"*64)
    self.assertFalse(await self.receive(KIND,wrong))
    self.assertEqual(f.ws.commands,[])
    self.assertTrue(await self.receive(KIND,dict(resume,op="resume_receipt")))
    await next_.job
    self.assertEqual(next_.native_ref.native_task_id,old.native_ref.native_task_id)
    self.assertEqual(len(f.ws.commands),1);self.assertEqual(f.ws.commands[0]["frame_seq"],seq)
    self.assertEqual(len(f.requests),3);self.assertEqual(len(f.brains),2)
    self.assertFalse(handoffs(self.s));self.assertIsNone(native_channel(self.s).ticket)
 async def test_unknown_driver_status_cannot_be_replaced_with_a_bool_callback(self):
    old,h,release=await self.deferred();f=self.f
    self.assertTrue(await self.ack_release(release,status="unknown"))
    await h.freeze_worker;self.assertEqual(h.phase,"release_unknown")
    f.publish("blue",f.client_at+1)
    self.assertEqual(self.complete(old).status,"awaiting_readback")
    r,c=await f.claim("blocked",relation="continue",text=self.queued[0].final_text,utterance_id=self.queued[0].utterance_id)
    result=await f.schedule(r,c,execution_barrier=CExecutionBarrier());self.assertEqual(result.status,"blocked_prior_outcome")
    self.assertEqual(len(self.wire),1);self.assertEqual(f.ws.commands,[])
 async def test_untagged_user_stop_retires_handoff_without_stopping_asr(self):
    old,h,release=await self.deferred();f=self.f
    await self.receive("computer.input.nack",dict(scope="user-input",cmd_ids=[],released=[]))
    self.assertEqual(h.phase,"cancelled")
    await asyncio.gather(h.freeze_worker,return_exceptions=True)
    f.publish("blue",f.client_at+1)
    self.assertEqual(self.complete(old).status,"awaiting_readback")
    await self.s.voice_event(SpeechStart("post-stop",0.0))
    ack=await self.s.voice_event(Transcript("post-stop",1,"ordinary question",True,1.0))
    self.assertEqual(ack.status,"accepted")
    self.assertEqual(f.ws.commands,[])
 async def test_wrong_session_stale_nack_and_revoked_resume_do_not_post(self):
    old,h,release=await self.deferred();f=self.f
    d=dict(scope="user-input",released=[],cmd_ids=[],kouwen_handoff=release["binding"])
    with self.assertRaises(ValueError):await self.receive("computer.input.nack",d,session="wrong")
    self.assertTrue(await self.ack_release(release));await h.freeze_worker
    f.publish("blue",f.client_at+1);self.assertEqual(self.complete(old).status,"ready_to_reobserve")
    next_=await self.next_job();resume=self.wire[1];f.authorities["reroute"]=replace(f.authorities["reroute"],input_allowed=False)
    self.assertTrue(await self.receive(KIND,dict(resume,op="resume_receipt")))
    await next_.job;self.assertEqual(f.ws.commands,[]);self.assertIsNone(self.s.current)
    self.assertEqual(h.phase,"resume_unknown")
 async def test_resume_missing_receipt_never_replays_or_posts(self):
    old,h,release=await self.deferred();f=self.f
    self.assertTrue(await self.ack_release(release));await h.freeze_worker
    f.publish("blue",f.client_at+1);self.assertEqual(self.complete(old).status,"ready_to_reobserve")
    with patch("computer_engine.runtime.native_handoff_wire.TIMEOUT",.05):
        next_=await self.next_job();await asyncio.wait_for(next_.job,1)
    self.assertEqual(f.ws.commands,[]);self.assertEqual(len(self.wire),2);self.assertEqual(h.phase,"resume_unknown")
