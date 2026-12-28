"""Original WireSink command IDs and old native effect receipt tests.
Actual prepared Session/Brain/FrameRing, synthetic HTTP and original WS replies.
No hardware, cloud API or additional verifier call per ordinary action.
"""
import asyncio,json,unittest
from unittest.mock import patch
import httpx
from computer_engine.runtime.session import ComputerSession
from computer_engine.runtime.native_handoff_wire import KIND,native_channel
from computer_engine.runtime.active_c_handoff import handoffs
from computer_engine.runtime.verified_readback import VerifiedReadback
from tests.test_c_scheduler_regression import Fixture

class ActionLedgerTests(unittest.IsolatedAsyncioTestCase):
 async def asyncSetUp(self):
    self.f=Fixture(ComputerSession);self.s=self.f.s
    self.external=patch.object(httpx.AsyncHTTPTransport,"handle_async_request",side_effect=AssertionError("real HTTP forbidden"));self.external.start()
    self.addAsyncCleanup(self.s.close);self.queue=[];self.requests=[]
 async def asyncTearDown(self):self.external.stop()
 async def test_normal_original_action_ack_and_existing_readback_need_no_extra_model(self):
    f=self.f;r,c=await f.claim("ordinary")
    result=await f.schedule(r,c);await result.job
    ledger=f.brains[0]._kouwen_session_seed.action_ledger
    self.assertTrue(ledger.ready);self.assertEqual(len(ledger.actions),1)
    a=ledger.actions[0];self.assertEqual(a.verb,"click");self.assertTrue(a.native_ok)
    self.assertIsNotNone(a.effect);self.assertEqual(a.cmd_id,f.ws.commands[0]["cmd_id"])
    self.assertEqual(a.source.frame_seq,f.identities[a.source.frame_seq].frame_seq)
    self.assertNotIn(f.ws.commands[0]["line"],repr(a));self.assertEqual(len(a.line_digest),64)
    self.assertEqual(len(f.requests),1);self.assertEqual(len(f.ws.commands),1)
 async def send_receipt(self,kind,data,session=None):
    return await self.s.receive(json.dumps(dict(type=kind,id="native-fixture",session=session or self.s.id,ts=self.f.client_at,data=data)))
 async def wait_for(self,p):
    async with asyncio.timeout(2):
        while not p():await asyncio.sleep(.001)
 async def pending_old(self):
    f=self.f;self.s.capabilities.add(KIND)
    original=f.ws.send;posted=asyncio.Event()
    async def send(raw):
        m=json.loads(raw);kind=m["type"]
        if kind==KIND:self.requests.append(m["data"]);return
        if kind=="computer.commands":
            # The real WireSink is awaiting this native command. Do not send
            # success or timeout automatically; it may already be in flight.
            for item in m["data"]["cmds"]:f.ws.commands.append(item)
            posted.set()
            await asyncio.Event().wait()
            return
        return await original(raw)
    f.ws.send=send
    r,c=await f.claim("old")
    old=await f.schedule(r,c);await asyncio.wait_for(posted.wait(),2)
    seed=f.brains[0]._kouwen_session_seed
    self.assertEqual(len(seed.action_ledger.actions),1)
    self.assertIsNone(seed.action_ledger.actions[0].native_ok)
    r2,c2=await f.claim("deferred",relation="continue",text="continue")
    d=await self.s._defer_claimed_c(r2,c2,host_current=f.host_current,enqueue_final=lambda u:self.queue.append(u) is None)
    self.assertEqual(d.status,"deferred")
    h=handoffs(self.s)[("profile","task")]
    await self.wait_for(lambda:self.requests)
    self.assertTrue(old.job.done());self.assertEqual(self.requests[0]["op"],"release")
    return old,h,seed.action_ledger,self.requests[0]["binding"]
 async def release(self,h,b,cancelled=()):
    f=self.f
    await self.send_receipt("computer.input.nack",dict(scope="user-input",cmd_ids=list(cancelled),released=[],kouwen_handoff=b))
    ok=await self.send_receipt(KIND,dict(v=1,op="release_receipt",binding=b,receipt=dict(session=self.s.id,
      handoff_seq=b["handoff_seq"],handoff_id=b["handoff_id"],status="released",at=f.client_at+.5,
      frame_floor=f.frame.seq,cancelled_cmd_ids=list(cancelled),released=[])))
    self.assertTrue(ok);await h.freeze_worker
    self.assertEqual(h.phase,"release_pending")
 def complete(self,old,effect):
    f=self.f;return self.s._complete_c_handoff(old.native_ref,f.frame,f.identity,
          release_current=lambda *_:True,effect_current=effect,observation_current=lambda *_:True)
 async def test_late_actual_correlated_ack_is_not_effect_and_requires_exact_readback(self):
    f=self.f;old,h,ledger,b=await self.pending_old()
    await self.release(h,b)
    a=ledger.actions[0];cmd_id=a.cmd_id
    ack=dict(cmd_id=cmd_id,ok=True,at=f.client_at+.2)
    with self.assertRaises(ValueError):await self.send_receipt("computer.command.results",dict(results=[ack]),session="wrong")
    self.assertIsNone(ledger.actions[0].native_ok)
    # Original request was cancelled, but same authenticated owner ACK is
    # still tracked rather than dropped as a stale current cmd_id.
    await self.send_receipt("computer.command.results",dict(results=[ack]))
    self.assertTrue(ledger.actions[0].native_ok);self.assertFalse(ledger.ready)
    f.publish("blue",f.client_at+1);frame=f.frame;identity=f.identity
    # Naked bool and a merely fresh frame cannot establish old effect.
    self.assertEqual(self.complete(old,lambda *_:True).status,"awaiting_readback")
    proof=VerifiedReadback.attest(h.seed.binding,ring=self.s.ring,command_id=cmd_id,native_reply=ack,
         observed_frame=frame,observed_identity=identity,effect_current=lambda *_:True,
         authority_current=lambda *_:True)
    self.assertIsNotNone(proof)
    seen=[]
    def verified(prior,seed,job,f_,i_,owner,pending):
        self.assertEqual(pending,ledger.unresolved);self.assertIs(f_,frame);self.assertEqual(i_,identity)
        seen.append(pending);return [proof]
    self.assertEqual(self.complete(old,verified).status,"ready_to_reobserve")
    self.assertTrue(ledger.ready);self.assertEqual(len(seen),1)
    # No redundant new verifier or frame capture once old effect is known.
    self.assertEqual(self.complete(old,lambda *_:self.fail("no repeated verifier")).status,"ready_to_reobserve")
    self.assertIs(self.s.ring.newest(),frame);self.assertEqual(len(f.ws.commands),1)
 async def test_checked_native_cancelled_queue_id_requires_no_visual_verifier(self):
    old,h,ledger,b=await self.pending_old();f=self.f;cmd=ledger.actions[0].cmd_id
    await self.release(h,b,(cmd,))
    self.assertTrue(ledger.actions[0].cancelled);self.assertTrue(ledger.ready)
    f.publish("blue",f.client_at+1)
    self.assertEqual(self.complete(old,lambda *_:self.fail("never verify actually cancelled queue item")).status,"ready_to_reobserve")
    # A conflicting late success is not washed away by the cancellation.
    await self.send_receipt("computer.command.results",dict(results=[dict(cmd_id=cmd,ok=True,at=f.client_at)]))
    self.assertTrue(ledger.actions[0].conflict);self.assertFalse(ledger.ready)
    self.assertEqual(self.complete(old,None).status,"awaiting_readback")
 async def test_missing_ack_and_no_cancelled_id_cannot_be_retried_or_marked_complete(self):
    old,h,ledger,b=await self.pending_old();f=self.f
    await self.release(h,b);f.publish("blue",f.client_at+1)
    self.assertFalse(ledger.ready)
    self.assertEqual(self.complete(old,lambda *_:True).status,"awaiting_readback")
    self.assertEqual(self.complete(old,lambda *_:[]).status,"awaiting_readback")
    self.assertEqual(len(f.ws.commands),1);self.assertEqual(len(self.requests),1)
