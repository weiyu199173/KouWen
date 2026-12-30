"""Actual C3 native session reader stays available during physical claim."""
import asyncio
from unittest.mock import patch
from . import test_c3_selected_goal as fixture
from computer_engine.runtime.c_scheduler import CDispatchReceipt

class ClaimLaneReader(fixture.SelectedGoal):
    async def test_native_accept_wait_does_not_block_new_reserve_or_stop(self):
        h,tx=self.transaction(1,source="voice");_,rec=await self.submit(h,tx)
        lane=self.s._first_ipc
        entered=asyncio.Event();release=asyncio.Event()
        async def pending_allocation(*args,**kw):
            entered.set()
            await release.wait()
            return CDispatchReceipt("owner_input_unavailable","fictional scheduler preallocation stop")
        with patch.object(lane,"_accept_c",side_effect=pending_allocation):
            await asyncio.wait_for(self.send(tx.accept(rec,now_ns=0,current=lambda *_:True)),.5)
            await asyncio.wait_for(entered.wait(),.5)
            self.assertIn(h["request_id"],lane._c3_claim_jobs)
            # Exact original native runtime is still reserved for physical
            # claim, not permitted to create another live physical permit.
            # Reader still returns the new pre-POST unavailable receipt,
            # allowing Host's same pinned cloud intent-only path immediately.
            h2,tx2=self.transaction(2,source="voice",allowed=frozenset(),final="independent ordinary voice question")
            await asyncio.wait_for(self.send(h2),.5)
            response=await asyncio.wait_for(self.event("unavailable"),.5)
            self.assertEqual(response["request_id"],h2["request_id"])
            self.assertEqual(len(self.posts),1)
            self.assertFalse(self.physical())
            release.set()
            retired=await asyncio.wait_for(self.event("retired"),.5)
            self.assertEqual(retired["request_id"],h["request_id"])
            self.assertTrue(retired["local_only"])
        h3,tx3=self.transaction(3,source="voice",allowed=frozenset(),final="synthetic ordinary question")
        _,r3=await self.submit(h3,tx3)
        self.assertEqual(r3["route"],"A")
        await self.accept(h3,tx3,r3)
        self.assertEqual(len(self.posts),2)
        self.assertFalse(self.physical())
