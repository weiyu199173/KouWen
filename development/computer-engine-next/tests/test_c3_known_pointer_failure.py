"""Exact original C3 checked failure ACK: real scheduler software only."""
import json
from unittest.mock import patch
from tests.test_c3_selected_goal import SelectedGoal
from computer_engine.runtime.session import ComputerSession
from computer_engine.runtime.c3_pointer_failure import C3_POINTER_FAILURE_CAPABILITY,parse_failure
from computer_engine.runtime.verified_readback import SettledFrameReadback

class KnownPointerFailure(SelectedGoal):
    test_real_selected_c3_goal_exceeds_dormant_ceiling_without_extra_first_request=None
    test_c3_native_pointer_profile_multiple_primitives=None
    test_c3_missing_native_pointer_receipt_never_verifies=None
    test_c3_observe_wait_real_fresh_frame_then_action_progress=None
    test_c3_observe_no_fresh_frame_pauses_not_success=None

    async def asyncSetUp(self):
        create=ComputerSession.create
        async def c3_create(owner,data):
            return await create(owner,dict(data,capabilities=[*data.get("capabilities",[]),C3_POINTER_FAILURE_CAPABILITY]))
        with patch.object(ComputerSession,"create",c3_create):
            await super().asyncSetUp()
        self.fail_first=True;self.malformed_failure=False
        self.failure_seen=None
        self.desired=2;self.plans=["click 750 500"]
        receive=self.s.receive
        async def native_failure(msg):
            if not isinstance(msg,bytes):
                m=json.loads(msg)
                if m.get("type")=="computer.command.results" and self.fail_first:
                    for row in m["data"]["results"]:
                        wire=next((c for c in self.commands if c["cmd_id"]==row["cmd_id"]),None)
                        if wire and wire["line"].startswith("click"):
                            row["ok"]=False;row["error"]="synthetic checked pointer failure"
                            proof=dict(v=1,kind="click",motion_count=1,button_down_count=0,button_pairs=0,
                                       wheel_pairs=1 if self.malformed_failure else 0,
                                       rollback_released=False,release_known=True,settled=True)
                            self.failure_seen=(row["cmd_id"],proof)
                            row["observed"]={"kouwen_c3_pointer_failure":proof}
                            self.fail_first=False
                    msg=json.dumps(m)
            return await receive(msg)
        # SelectedGoal's pointer-receipt wrapper always writes success
        # sidecar. This checked-failure wrapper must remain last before
        # the original stamped actual result consumer, not replace peer.
        # Re-wrap underlying receive so it sees false as the final result.
        # Existing wrapper may add harmless success metadata outside failure key.
        self.s.receive=native_failure

    async def test_actual_checked_false_ack_reobserves_then_different_action(self):
        await self.start_c();await self.finish()
        self.assertEqual(self.states,["running","verified"])
        self.assertEqual([c["line"] for c in self.physical()],["click 160 90 left","click 240 90 left"])
        self.assertEqual(self.lanes,["first","continue","continue","goal_check"])
        self.assertEqual(self.verify_count,0)
        seed=self.seed();rows=seed.action_ledger.actions
        self.assertEqual([a.native_ok for a in rows],[False,True])
        self.assertIsNotNone(rows[0].pointer_failure)
        self.assertTrue(all(a.observed_state is not None and a.effect is None for a in rows))
        self.assertTrue(seed.action_ledger.ready)
        self.assertEqual(seed.action_ledger.verified_effect_count,0)

    async def test_false_ack_with_wrong_gesture_counts_stays_unresolved(self):
        self.malformed_failure=True
        await self.start_c();await self.finish()
        self.assertEqual(len(self.physical()),1)
        self.assertNotIn("verified",self.states)
        self.assertFalse(self.seed().action_ledger.ready)
        self.assertEqual(self.lanes,["first"])

    async def test_false_ack_without_positive_post_ack_held_state_does_not_replan(self):
        self.omit_native_state=True
        await self.start_c();await self.finish()
        self.assertEqual(len(self.physical()),1)
        self.assertNotIn("verified",self.states)
        self.assertFalse(self.seed().action_ledger.ready)
        self.assertEqual(self.lanes,["first"])

    async def test_failure_checkpoint_keeps_exact_false_ack_and_rejects_conflicting_late_receipt(self):
        self.desired=6
        self.plans=["click 750 500","scroll 750 500 0 120","click 650 450","scroll 500 500 0 -120","click 600 500"]
        await self.start_c();await self.finish()
        self.assertEqual(self.states,["running","verified"])
        self.assertEqual(len(self.physical()),6)
        seed=self.seed();cid=self.failure_seen[0]
        old=seed.action_ledger._goal_checkpointed[cid]
        self.assertEqual(old.outcome,"settled_failure");self.assertIs(old.native_ok,False)
        from computer_engine.runtime.verified_readback import COMMAND_CLOCK_FIELD
        receipt=dict(cmd_id=cid,ok=False,at=old.native_at,
                     observed={"kouwen_c3_pointer_failure":old.pointer_failure.wire()})
        receipt[COMMAND_CLOCK_FIELD]=dict(clock_ref=old.native_clock.clock_ref,mono_ns=old.native_clock.mono_ns)
        self.assertTrue(seed.action_ledger.native_ack(cid,receipt))
        self.assertFalse(seed.action_ledger.incomplete)
        bad=dict(receipt,ok=True)
        self.assertFalse(seed.action_ledger.native_ack(cid,bad))
        self.assertTrue(seed.action_ledger.incomplete)
