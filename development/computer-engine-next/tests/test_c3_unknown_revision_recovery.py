"""Unknown old semantic outcome does not prohibit exact released revision.

The old task genuinely completes three native checked ACK/observations and
then its actual park transaction fails. No status/ACK is invented. New
model revision reuses the logical task only after native release/current
frame independently permit it. Synthetic hardware/model fixtures only.
"""
import time
from . import test_c3_admission_recovery as fixture
from .test_c3_selected_goal import SelectedPause

class UnknownRevision(fixture.AdmissionRecovery):
    followup=SelectedPause.followup
    async def test_unknown_old_exact_release_allows_model_continue_same_task(self):
        prior,seed=await self._old_unknown()
        await self.frame("yellow",self.at+.15);await self.native_state()
        self.desired=4
        h,tx=self.followup(prior,seq=2,relation="continue")
        _,r=await self.submit(h,tx)
        self.assertEqual((r["route"],r["relation"]),("C","continue"))
        self.assertEqual(len(self.physical()),3)
        m=tx.accept(r,now_ns=0,current=lambda *_:True,retained_final="e"*64)
        await self.send(m);claim=await self.event("claimed")
        self.assertEqual(claim["native_ref"]["task_id"],prior["task_id"])
        self.assertEqual(claim["native_ref"]["native_task_id"],prior["native_task_id"])
        self.assertEqual(claim["native_ref"]["revision"],prior["revision"]+1)
        await self.finish()
        self.assertEqual(len(self.physical()),4)
        self.assertEqual(seed._c3_terminal_status,"unknown")
        self.assertEqual(self.states[-1],"verified")
    async def test_unknown_unproved_held_blocks_revision_but_not_model(self):
        prior,seed=await self._old_unknown()
        await self.frame("yellow",self.at+.15);await self.native_state()
        self.s.state["held"]=["synthetic held"]
        h,tx=self.followup(prior,seq=2,relation="continue");_,r=await self.submit(h,tx)
        self.assertEqual(r["route"],"C")
        await self.send(tx.accept(r,now_ns=0,current=lambda *_:True,retained_final="e"*64))
        self.assertTrue((await self.event("retired"))["local_only"])
        self.assertEqual(len(self.physical()),3);self.assertEqual(seed._c3_terminal_status,"unknown")
