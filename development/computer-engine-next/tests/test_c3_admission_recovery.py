"""C3 cloud admission independent of old physical state; offline original owner."""
import asyncio,json
from unittest.mock import patch
from computer_engine.runtime.c3_goal_slices import GoalSliceLifecycle
from . import test_c3_independent_goal_scheduler as fixture

class AdmissionRecovery(fixture.IndependentGoal):
    async def _old_unknown(self):
        # Inject a failure of the actual original job's logical park write,
        # after three checked, settled inputs. The production job and progress
        # callbacks naturally report unknown; no fabricated state/receipt.
        self.desired=15
        async def stop_at_settled_three():
            if len(self.physical())==3:
                self.s._kouwen_active_c_seed._brain.interrupted.set()
        self.before_continuation=stop_at_settled_three
        with patch.object(GoalSliceLifecycle,"pause_native_task",return_value=False):
            old=await self.start_c();prior=old["native_ref"]
            await self.finish()
        seed=self.seed()
        self.assertEqual(self.states,["running","unknown"])
        self.assertEqual(len(self.physical()),3)
        self.assertTrue(seed.action_ledger.ready)
        self.assertEqual(seed._c3_terminal_status,"unknown")
        self.assertEqual(self.s.tasks.get(prior["native_task_id"]).status,"done")
        self.before_continuation=None
        await self.native_state()
        return prior,seed

    async def test_unknown_old_replacement_releases_and_reobserves(self):
        prior,seed=await self._old_unknown()
        h=await self.retain(prior,"replace")
        self.assertEqual(len(self.physical()),3)
        async with asyncio.timeout(2):
            while self.states[-1]!="interrupted":await asyncio.sleep(.01)
        self.assertEqual(seed._c3_goal.state,"interrupted")
        self.assertEqual(seed._c3_terminal_status,"interrupted")
        self.assertNotIn("verified",self.states)
        await self.frame("yellow",self.at+.15);await self.native_state()
        ready=await self.event("reobserve")
        self.desired=4
        new=await self.fresh(prior,h,ready)
        self.assertNotEqual(new["native_ref"]["task_id"],prior["task_id"])
        self.assertEqual(len(self.physical()),4)
        self.assertEqual(self.states,["running","verified"])

    async def test_unknown_old_incomplete_ledger_allows_cloud_but_no_input(self):
        prior,seed=await self._old_unknown()
        seed.action_ledger.incomplete=True # explicit injected adverse receipt conflict
        post_count=len(self.posts)
        h=await self.retain(prior,"replace")
        ready=await self.event("reobserve")
        self.assertEqual(ready["status"],"unverified")
        self.assertEqual(seed._c3_terminal_status,"unknown")
        self.assertEqual(len(self.physical()),3)
        self.assertEqual(len(self.posts),post_count+1)

    async def test_stale_prior_manifest_cloud_A_but_never_physical_claim(self):
        prior,seed=await self._old_unknown()
        stale=dict(prior,revision=prior["revision"]+1)
        h,tx=self.new_goal(stale,seq=2)
        self.first_wire_override='{"v":2,"route":"A","disposition":"ready"}\nsynthetic ordinary answer'
        count=len(self.posts)
        _,r=await self.submit(h,tx)
        self.assertEqual(r["route"],"A")
        await self.send(tx.accept(r,now_ns=0,current=lambda *_:True))
        self.assertEqual((await self.event("claimed"))["route"],"A")
        self.assertEqual(len(self.posts),count+1)
        self.assertEqual(len(self.physical()),3)
        self.assertEqual(self.states,["running","unknown"])
        self.assertEqual(seed._c3_terminal_status,"unknown")
        # A stale, authenticated C manifest can still receive a real model
        # choice, but cannot adopt the stale original target or post an input.
        h,tx=self.new_goal(stale,seq=3)
        _,r=await self.submit(h,tx)
        self.assertEqual(r["route"],"C")
        import time
        a=tx.accept(r,now_ns=0,current=lambda *_:True,retained_final="e"*64,
                    retained_goal_deadline_ns=time.monotonic_ns()+10_000_000_000)
        await self.send(a)
        reply=await self.event("retired")
        self.assertTrue(reply["local_only"])
        self.assertEqual(len(self.posts),count+2)
        self.assertEqual(len(self.physical()),3)

    async def test_rapid_replacement_supersedes_own_retained_goal_before_release(self):
        self.desired=5;self.release_continuation=asyncio.Event()
        old=await self.start_c();prior=old["native_ref"]
        await asyncio.wait_for(self.continuation_started.wait(),2)
        seed=self.s._kouwen_active_c_seed;rt=self.s._direct_owner_runtime
        h1=await self.retain(prior,"replace",goal="obsolete synthetic goal")
        first=rt._c3_new_goal
        self.assertEqual(seed._c3_goal.state,"pause_pending")
        self.assertIsNotNone(first.prior_park_worker)
        self.assertEqual(len(self.physical()),1)
        h2=await self.retain(prior,"replace",seq=3,token="b"*64,goal="latest synthetic goal")
        second=rt._c3_new_goal
        self.assertIs(second.prior_park_worker,first.prior_park_worker)
        self.assertFalse(first.live());self.assertTrue(second.live())
        self.assertEqual(len(self.physical()),1)
        await asyncio.gather(second.job,return_exceptions=True)
        await asyncio.sleep(.08);await self.frame("yellow",self.at+.15);await self.native_state()
        async with asyncio.timeout(2):
            while self.states[-1]!="stopped":await asyncio.sleep(.01)
        await self.frame("cyan",self.at+.15);await self.native_state()
        while True:
            ready=await self.event("reobserve")
            if ready["request_id"]==h2["request_id"]:break
            self.assertEqual(ready["status"],"unverified")
        self.assertEqual(ready["status"],"ready")
        self.assertEqual(len(self.physical()),1)
        self.states.clear();self.release_continuation=None;self.desired=2
        await self.frame("red",self.at+.15);await self.native_state()
        fresh,tx=self.new_goal(prior,seq=4,base=h2,token="b"*64,goal="latest synthetic goal")
        _,r=await self.submit(fresh,tx);actual=await self.accept(fresh,tx,r);await self.finish()
        self.assertNotEqual(actual["native_ref"]["task_id"],prior["task_id"])
        self.assertEqual(len(self.physical()),2)
        self.assertEqual(self.states,["running","verified"])

    async def test_replacement_joins_real_explicit_pause_release_in_progress(self):
        self.desired=5;self.release_continuation=asyncio.Event()
        old=await self.start_c();prior=old["native_ref"]
        await asyncio.wait_for(self.continuation_started.wait(),2)
        seed=self.s._kouwen_active_c_seed;rt=self.s._direct_owner_runtime
        await self.send(dict(seed._kouwen_exact_cancel[0],op="pause"))
        pause=seed._c3_user_pause
        self.assertIsNotNone(pause);self.assertIsInstance(pause.worker,asyncio.Task)
        self.assertEqual(seed._c3_goal.state,"pause_pending")
        h=await self.retain(prior,"replace")
        slot=rt._c3_new_goal
        self.assertIs(slot.prior_park_worker,pause.worker)
        self.assertEqual(len(self.physical()),1)
        await asyncio.gather(slot.job,return_exceptions=True)
        await asyncio.sleep(.08);await self.frame("yellow",self.at+.15);await self.native_state()
        async with asyncio.timeout(2):
            while self.states[-1]!="stopped":await asyncio.sleep(.01)
        await self.frame("cyan",self.at+.15);await self.native_state()
        ready=await self.event("reobserve")
        self.desired=2;self.release_continuation=None
        await self.fresh(prior,h,ready)
        self.assertEqual(len(self.physical()),2)
        self.assertEqual(self.states,["running","verified"])
