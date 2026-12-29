"""Actual selected C3 native document proof -> original key gate.
Offline synthetic native receipt+frame+HTTP only, no hardware.
"""
import asyncio,json,time
from unittest.mock import patch
from tests.test_c3_selected_goal import SelectedGoal
from computer_engine.runtime.session import ComputerSession
from computer_engine.runtime.native_document_focus import C3_DOCUMENT_CAPABILITY

class DocumentGoal(SelectedGoal):
    fixture_document=True
    test_real_selected_c3_goal_exceeds_dormant_ceiling_without_extra_first_request=None
    test_c3_native_pointer_profile_multiple_primitives=None
    test_c3_missing_native_pointer_receipt_never_verifies=None
    test_c3_observe_wait_real_fresh_frame_then_action_progress=None
    test_c3_observe_no_fresh_frame_pauses_not_success=None

    async def asyncSetUp(self):
        create=ComputerSession.create
        async def actual_create(owner,data):
            return await create(owner,dict(data,capabilities=[*data.get("capabilities",[]),C3_DOCUMENT_CAPABILITY]))
        with patch.object(ComputerSession,"create",actual_create):
            await super().asyncSetUp()
        self.document_rows=[];self.doc_live=False;self.doc_token="d"*64
        self.focus_fixture=False # NO generic navigation/focus receipt
        receive=self.s.receive;send=self.ws.send
        async def doc_capture(msg):
            if not isinstance(msg,bytes):
                m=json.loads(msg)
                if m.get("type")=="media.frame.meta" and self.doc_live:
                    d=m["data"];g=d["kouwen_geometry"]
                    doc=dict(v=1,frame_seq=g["seq"],capture_epoch=g["capture_epoch"],
                             layout_revision=g["layout_revision"],target_signature=g["target_signature"],
                             clock_ref=g["clock_ref"],observed_mono_ns=time.monotonic_ns(),
                             token=self.doc_token,rect=[100,50,200,120],kind="document_editable",multiline=True)
                    d["kouwen_document_focus"]=doc;self.document_rows.append(doc);msg=json.dumps(m)
            return await receive(msg)
        async def doc_wire(raw):
            m=json.loads(raw)
            if m["type"]=="computer.commands":
                for c in m["data"]["cmds"]:
                    if c["line"].startswith("click"):self.doc_live=True
            await send(raw)
        self.s.receive=doc_capture;self.ws.send=doc_wire

    async def test_actual_doc_type_return_type_without_generic_navigation(self):
        self.desired=4
        self.plans=['type "synthetic paragraph"',"press return",'type "next synthetic paragraph"']
        await self.start_c();await self.finish()
        self.assertEqual(self.states,["running","verified"])
        self.assertEqual([c["line"].split()[0] for c in self.physical()],["click","type","press","type"])
        self.assertEqual(self.goal_check_count,1);self.assertEqual(self.verify_count,0)
        self.assertTrue(self.seed().action_ledger.ready)
        self.assertEqual(self.seed().action_ledger.verified_effect_count,0)
        keys=[c for c in self.physical() if c["line"].startswith(("type","press"))]
        self.assertTrue(all(c.get("kouwen_document_focus") in self.document_rows and "kouwen_focus" not in c for c in keys))
        self.assertEqual(len({c["kouwen_document_focus"]["frame_seq"] for c in keys}),3)

    async def test_changed_document_focus_before_model_terminal_blocks_key(self):
        self.desired=2;self.plans=["press return"]
        async def change():
            self.doc_token="e"*64;await self.frame("cyan",self.at+.15)
        self.before_continuation=change
        await self.start_c();await self.finish()
        self.assertEqual(len(self.physical()),1)
        self.assertNotIn("verified",self.states)
        self.assertEqual(self.goal_check_count,0)

if __name__=="__main__":
    import unittest;unittest.main()
