"""Same immutable next execution revision may serve continue OR revise.
Actual prepared original Session/Brain and strict HTTP/socket fixtures only.
"""
import asyncio,unittest
from unittest.mock import patch
import httpx
from computer_engine.runtime.session import ComputerSession
from computer_engine.runtime.c_scheduler import relation_revision_current
from computer_engine.runtime.active_c_handoff import handoff_admission,handoffs
from computer_engine.runtime.native_handoff_wire import KIND
from tests.test_c_scheduler_regression import Fixture

class ExecutionRevisionTests(unittest.IsolatedAsyncioTestCase):
 async def asyncSetUp(self):
    self.f=Fixture(ComputerSession);self.s=self.f.s
    self.external=patch.object(httpx.AsyncHTTPTransport,"handle_async_request",side_effect=AssertionError("real HTTP forbidden"));self.external.start()
    self.addAsyncCleanup(self.s.close);self.permits=[];self.queue=[]
 async def asyncTearDown(self):self.external.stop()
 def permit(self,r,c,prior):
    b=c.decision.binding
    self.permits.append((prior,b.revision,c.decision.relation))
    return (r.session is self.s and self.f.task_live(b)
            and self.s._kouwen_c_native[(b.profile_ref,b.task_id)] is prior and b.revision==prior.revision+1)
 async def schedule(self,r,c,advance=None):
    f=self.f;old=f.callbacks
    if advance is None:return await f.schedule(r,c)
    with patch.object(f,"callbacks",side_effect=lambda context="":{**old(context),"advance_current":advance}):
        return await f.schedule(r,c)
 async def old(self,active=False):
    f=self.f;r,c=await f.claim("old")
    f.ws.pause=active
    old=await f.schedule(r,c);self.assertEqual(old.status,"scheduled")
    if active:await asyncio.wait_for(f.ws.working.wait(),2)
    else:await old.job
    return old
 async def test_continuation_next_revision_requires_exact_host_old_next_permit(self):
    f=self.f;old=await self.old()
    r,c=await f.claim("unpermitted",relation="continue",revision=2,text="more")
    self.assertEqual((await self.schedule(r,c)).status,"not_admitted")
    r,c=await f.claim("wrong-permit",relation="continue",revision=2,text="more")
    self.assertEqual((await self.schedule(r,c,lambda *_:False)).status,"not_admitted")
    r,c=await f.claim("valid",relation="continue",revision=2,text="more")
    original=c.decision.binding
    nxt=await self.schedule(r,c,self.permit);await nxt.job
    self.assertEqual(nxt.status,"scheduled");self.assertEqual(nxt.native_ref.native_task_id,old.native_ref.native_task_id)
    self.assertEqual(nxt.native_ref.revision,2);self.assertIs(c.decision.binding,original)
    self.assertEqual(self.permits,[(old.native_ref,2,"continue")]);self.assertEqual(len(f.s.tasks.list()),1)
 async def test_gap_stale_and_new_permit_cannot_fall_back_to_old_grant(self):
    f=self.f;old=await self.old()
    gap,c=await f.claim("gap",relation="revise",revision=3,text="different")
    self.assertEqual((await self.schedule(gap,c,self.permit)).status,"not_admitted")
    legacy,c=await f.claim("oldcompat",relation="continue",revision=1,text="more")
    self.assertEqual((await self.schedule(legacy,c,self.permit)).status,"not_admitted")
    self.assertEqual(self.permits,[])
    revise,c=await f.claim("new",relation="revise",revision=2,text="different")
    nxt=await self.schedule(revise,c,self.permit);await nxt.job
    self.assertEqual(nxt.native_ref.native_task_id,old.native_ref.native_task_id)
    stale,c=await f.claim("stale",relation="continue",revision=1,text="stale")
    self.assertEqual((await self.schedule(stale,c,self.permit)).status,"not_admitted")
    legacy,c=await f.claim("legacy-valid",relation="continue",revision=2,text="old-compatible next turn")
    again=await self.schedule(legacy,c);await again.job
    self.assertEqual(again.native_ref.revision,2);self.assertEqual(len(f.s.tasks.list()),1)
 async def test_strict_native_revise_uses_same_exact_next_permit(self):
    f=self.f;old=await self.old();self.s.capabilities.add(KIND)
    r,c=await f.claim("strict-revise",relation="revise",revision=2,text="different")
    self.assertFalse(relation_revision_current(self.s,r,c,old.native_ref,None))
    self.assertTrue(relation_revision_current(self.s,r,c,old.native_ref,self.permit))
    self.assertFalse(relation_revision_current(self.s,r,c,replace_prior_match(old.native_ref),self.permit))
 async def test_active_same_next_revision_correction_supersedes_prior_final(self):
    f=self.f;old=await self.old(active=True)
    r,c=await f.claim("first-update",relation="continue",revision=2,text="scroll further")
    d=await self.s._defer_claimed_c(r,c,host_current=f.host_current,
        enqueue_final=lambda u:self.queue.append(u) is None,advance_current=self.permit)
    self.assertEqual(d.status,"deferred");self.assertTrue(old.job.done())
    r,c=await f.claim("correction",relation="revise",revision=2,text="open a different item")
    d=await self.s._defer_claimed_c(r,c,host_current=f.host_current,
        enqueue_final=lambda u:self.queue.append(u) is None,advance_current=self.permit)
    self.assertEqual(d.status,"deferred");self.assertEqual(len(self.queue),2)
    self.assertEqual([u.revision for u in self.queue],[2,2])
    f.publish("blue",f.client_at+1);receipt=self.s._complete_c_handoff(old.native_ref,f.frame,f.identity,
         release_current=lambda *_:True,effect_current=lambda *_:True,observation_current=lambda *_:True)
    self.assertEqual(receipt.status,"ready_to_reobserve")
    oldest,newest=self.queue
    r,c=await f.claim("obsolete-reroute",relation="continue",revision=2,text=oldest.final_text,utterance_id=oldest.utterance_id)
    self.assertFalse(handoff_admission(self.s,c.decision.binding,"continue")[0])
    self.assertEqual((await self.schedule(r,c,self.permit)).status,"blocked_prior_outcome")
    r,c=await f.claim("current-reroute",relation="revise",revision=2,text=newest.final_text,utterance_id=newest.utterance_id)
    f.ws.pause=False;next_=await self.schedule(r,c,self.permit);await next_.job
    self.assertEqual(next_.native_ref.revision,2);self.assertEqual(next_.native_ref.native_task_id,old.native_ref.native_task_id)
    self.assertEqual(len(f.ws.commands),1);self.assertFalse(handoffs(self.s))
def replace_prior_match(prior):
    from dataclasses import replace
    return replace(prior,native_task_id=prior.native_task_id+1)
