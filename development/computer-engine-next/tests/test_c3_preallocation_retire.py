"""Original selected C3 owner: terminal model C, exact accept loses frame.

No synthetic permit creation or physical command, only unavailable actual
native frame admission and original authenticated owner reply.
"""
from . import test_c3_selected_goal as fixture
from unittest.mock import patch

class PreallocationRetire(fixture.SelectedGoal):
    async def test_exact_terminal_accept_after_local_frame_loss_retires_immediately(self):
        h,tx=self.transaction(1,source="voice")
        _,r=await self.submit(h,tx)
        self.assertEqual(r["route"],"C");self.assertEqual(len(self.posts),1)
        permit=self.s._direct_owner_runtime.pending
        with patch.object(permit,"request_current",return_value=False):
            await self.send(tx.accept(r,now_ns=0,current=lambda *_:True))
            rec=await self.event("retired")
        self.assertTrue(rec["local_only"]);self.assertFalse(self.physical());self.assertIsNone(self.s._direct_owner_runtime.pending)
        # A subsequent exact final can immediately reserve and post.
        h,tx=self.transaction(2,source="voice",allowed=frozenset(),final="synthetic ordinary question")
        _,r=await self.submit(h,tx);self.assertEqual(r["route"],"A");self.assertEqual(len(self.posts),2)
        await self.send(tx.accept(r,now_ns=0,current=lambda *_:True));self.assertEqual((await self.event("claimed"))["route"],"A")
    async def test_exact_claim_gate_failure_before_scheduler_retires_immediately(self):
        h,tx=self.transaction(1,source="voice");_,r=await self.submit(h,tx)
        permit=self.s._direct_owner_runtime.pending
        with patch.object(type(permit.lease),"original_for_owner",return_value=None):
            await self.send(tx.accept(r,now_ns=0,current=lambda *_:True));rec=await self.event("retired")
        self.assertTrue(rec["local_only"]);self.assertFalse(self.physical());self.assertEqual(len(self.posts),1)
