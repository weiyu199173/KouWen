"""Actual selected C3 native mark source path. Synthetic native/HTTP only."""
import json
from io import BytesIO
from PIL import Image,ImageDraw
from unittest.mock import patch
from tests.test_c3_selected_goal import SelectedGoal
from computer_engine.runtime.session import ComputerSession
from computer_engine.runtime.c3_display_mark import C3_MARK_CAPABILITY

class MarkGoal(SelectedGoal):
    test_real_selected_c3_goal_exceeds_dormant_ceiling_without_extra_first_request=None
    test_c3_native_pointer_profile_multiple_primitives=None
    test_c3_missing_native_pointer_receipt_never_verifies=None
    test_c3_observe_wait_real_fresh_frame_then_action_progress=None
    test_c3_observe_no_fresh_frame_pauses_not_success=None

    async def asyncSetUp(self):
        create=ComputerSession.create
        async def selected_create(owner,data):
            return await create(owner,dict(data,capabilities=[*data.get("capabilities",[]),C3_MARK_CAPABILITY]))
        with patch.object(ComputerSession,"create",selected_create):
            await super().asyncSetUp()
        self.omit_mark_receipt=False;self.mark_rows=[]
        receive=self.s.receive;send=self.ws.send
        async def mark_receipt(msg):
            if not isinstance(msg,bytes):
                m=json.loads(msg)
                if m.get("type")=="computer.command.results":
                    for row in m["data"]["results"]:
                        wire=next((c for c in self.commands if c["cmd_id"]==row["cmd_id"]),None)
                        if wire and wire["line"].startswith("circle") and not self.omit_mark_receipt:
                            receipt=dict(v=1,kind="circle",mapped=True,input_passthrough=True,
                                frame_seq=wire["frame_seq"],ttl_ms=2500)
                            row["observed"]={"kouwen_c3_mark":receipt};self.mark_rows.append(receipt)
                    msg=json.dumps(m)
            return await receive(msg)
        async def mark_wire(raw):
            m=json.loads(raw)
            await send(raw)
            if m["type"]=="computer.commands":
                for c in m["data"]["cmds"]:
                    if c["line"].startswith("circle"):
                        _,x,y,radius=c["line"].split();x,y,radius=map(int,(x,y,radius))
                        im=Image.new("RGB",(320,180),"green");d=ImageDraw.Draw(im)
                        d.ellipse((x-radius,y-radius,x+radius,y+radius),outline="orange",width=2)
                        f=BytesIO();im.save(f,format="JPEG")
                        await self.frame(f.getvalue(),self.at+.15)
        self.s.receive=mark_receipt;self.ws.send=mark_wire

    async def test_circle_first_goal_has_no_physical_input_budget(self):
        self.proposal="circle 500 500 100";self.desired=0
        await self.start_c();await self.finish()
        self.assertEqual(self.states,["running","verified"])
        self.assertEqual(len(self.physical()),0)
        marks=[c for c in self.commands if c["line"].startswith("circle")]
        self.assertEqual([m["line"] for m in marks],["circle 160 90 25"])
        self.assertEqual(self.lanes,["first","continue","goal_check"])
        seed=self.seed();self.assertEqual(seed.action_ledger.input_count,0)
        self.assertEqual(seed.action_ledger.display_count,1);self.assertEqual(seed.action_ledger.native_step_count,1)
        self.assertTrue(seed.action_ledger.ready);self.assertEqual(seed.action_ledger.verified_effect_count,0)
        self.assertEqual(seed._c3_noninput_turn_count,2) # display + final goal_check
        self.assertEqual(seed._brain.cfg.max_turns,6)
        self.assertIsNotNone(seed._proof.mark_receipt)

    async def test_circle_between_two_physical_actions(self):
        self.desired=2;self.plans=["circle 500 500 100","click 750 500"]
        await self.start_c();await self.finish()
        self.assertEqual(self.states,["running","verified"])
        self.assertEqual(len(self.physical()),2)
        seed=self.seed();self.assertEqual(seed.action_ledger.input_count,2);self.assertEqual(seed.action_ledger.display_count,1)
        self.assertEqual(self.lanes,["first","continue","continue","continue","goal_check"])
        self.assertTrue(seed.action_ledger.ready)

    async def test_mark_success_ack_without_mapped_receipt_never_goal_verified(self):
        self.proposal="circle 500 500 100";self.desired=0;self.omit_mark_receipt=True
        await self.start_c();await self.finish()
        self.assertEqual(len(self.physical()),0);self.assertNotIn("verified",self.states)
        self.assertFalse(self.seed().action_ledger.ready)
        self.assertEqual(self.lanes,["first"])

    async def test_no_arbitrary_draw_or_outside_circle(self):
        for n,line in enumerate(("highlight 200 200 100 100","circle 999 999 100","circle 500 500 100 \"label\""),1):
            self.proposal=line
            h,tx=self.transaction(seq=n);_,r=await self.submit(h,tx)
            self.assertNotEqual(r["status"],"completed")
        self.assertFalse(self.commands);self.assertEqual(len(self.s.tasks.list()),0)
