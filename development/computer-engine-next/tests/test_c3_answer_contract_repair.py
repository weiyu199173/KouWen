"""Exact original provider/owner lane and selected C3 A presentation tests."""
import json, unittest
from unittest.mock import patch
from tests import test_c3_selected_goal as fixture
from computer_engine.runtime.session import ComputerSession
from computer_engine.runtime.answer_overlay import CAPABILITY
from computer_engine.runtime.c3_display_mark import C3_MARK_CAPABILITY,C3_ANNOTATION_CAPABILITY,C3_TEXT_CAPABILITY
from tests.test_multi_target_route_regression import binding,frame,Provider
from computer_engine.runtime.multi_target_route import TargetSet,MultiTargetDecisionTurn,TargetAuthority

def a(**extra):
    return dict(v=2,route="A",disposition="ready",answer="解：7 × 8 = 56\n完整过程。",**extra)

class Format(unittest.TestCase):
    def parse(self,wire,*,allow=True,verified=True,split=True):
        env=TargetSet(binding(frame()),())
        p=Provider();t=MultiTargetDecisionTurn(env,allow_answer_overlay=allow)
        for chunk in wire if split else [wire]:t.feed(p,chunk)
        p.complete(verified)
        return t,t.finish(p,exhausted=True)
    def test_complete_one_object_without_lf_and_common_exact_fence(self):
        obj=a(overlay=['text18 100 200 "7 × 8 = 56"'])
        compact=json.dumps(obj,ensure_ascii=False)
        fence=chr(96)*3
        for wire in (compact,"  "+compact+"  ",json.dumps(obj,ensure_ascii=False,indent=2),
                     fence+"json\n"+json.dumps(obj,ensure_ascii=False,indent=2)+"\n"+fence+"\n"):
            t,p=self.parse(wire)
            self.assertIsNotNone(p, (t.diagnostic,t.failure_shape))
            self.assertEqual(p.decision.answer,obj["answer"])
            self.assertEqual(p.answer_overlay,tuple(obj["overlay"]))
            c=t.claim(TargetAuthority(p.envelope,True,True),now_ns=50)
            self.assertIsNone(c.execution)
    def test_legacy_plain_answer_exact_header_and_lf_remains(self):
        t,p=self.parse('{"v":2,"route":"A","disposition":"ready"}\n真实答复')
        self.assertEqual(p.decision.answer,"真实答复")
    def test_no_scope_old_mode_does_not_accept_new_contract(self):
        t,p=self.parse(json.dumps(a()),allow=False)
        self.assertIsNone(p)
    def test_invalid_format_and_incomplete_terminal_never_claimed(self):
        raw=json.dumps(a())
        fence=chr(96)*3
        cases=[raw+"\n"+raw,raw+" extra",
            fence+"json\n"+raw,fence+"json\n"+raw+"\n"+fence+" trailing",
            raw[:-1],json.dumps(a(task="invented")),
            '{"v":2,"route":"A","disposition":"ready","answer":"one","answer":"two"}',
            '{"v":2,"route":"A","disposition":"ready"}','自然答复并非路由']
        for wire in cases:
            t,p=self.parse(wire)
            self.assertIsNone(p,(wire,t.diagnostic))
            self.assertIsNone(t.claim(TargetAuthority(t.envelope,True,True),now_ns=50))
        t,p=self.parse(raw,verified=False);self.assertIsNone(p)
    def test_malformed_visual_plan_keeps_real_answer_and_closed_indicator(self):
        t,p=self.parse(json.dumps(a(overlay=["click 500 500 left"])))
        self.assertIsNotNone(p);self.assertTrue(t.answer_overlay_declared)
        self.assertEqual(p.answer_overlay,());self.assertEqual(p.decision.answer,a()["answer"])

    def test_c3_c_no_lf_exact_unchanged_with_overlay_capable_parser(self):
        from computer_engine.runtime.chained_trial import C3_TRIAL
        from computer_engine.runtime.multi_target_route import ExecutionTarget,TargetGrant
        b=binding(frame());candidate=ExecutionTarget("new",b.task_id,1,frozenset({("C","new")}))
        env=TargetSet(b,(candidate,))
        raw=json.dumps(dict(v=2,route="C",target="new",relation="new",goal="synthetic",proposal="click 500 500 left"))
        for wire,allowed in ((raw,True),(raw+"\n",True),(raw+"\nextra",False),
                             (raw[:-1]+',"answer":"not permitted"}',False),(chr(96)*3+"json\n"+raw+"\n"+chr(96)*3,False)):
            t=MultiTargetDecisionTurn(env,allow_c_object_end=True,scroll_trial=C3_TRIAL,allow_answer_overlay=True)
            p=Provider()
            for piece in wire:t.feed(p,piece)
            p.complete();out=t.finish(p,exhausted=True)
            self.assertEqual(out is not None,allowed,(wire,t.diagnostic))
            if allowed:
                auth=TargetAuthority(env,True,True,(TargetGrant(candidate,"C","new",computer_allowed=True,input_allowed=True),))
                self.assertIsNotNone(t.claim(auth,now_ns=50,target_current=lambda *_:True,frame_current=lambda *_:True))
    def test_fixed_shape_diagnostics(self):
        for wire,shape in (("","firstShapeEmpty"),("自然回复","firstShapePlainText"),
             ('{"v":2',"firstShapeIncompleteObject"),
             ('{"v":2,"route":"A","disposition":"ready"}',"firstShapeAWithoutAnswer"),
             (json.dumps(a())+"x","firstShapeTrailingData")):
            t,p=self.parse(wire)
            self.assertIsNone(p)
            self.assertEqual(t.failure_shape,shape)

class ActualA(fixture.SelectedGoal):
    for _n in dir(fixture.SelectedGoal):
        if _n.startswith("test_"):locals()[_n]=None
    async def asyncSetUp(self):
        create=ComputerSession.create
        async def selected_create(owner,data):
            return await create(owner,dict(data,capabilities=[*data.get("capabilities",[]),
                C3_MARK_CAPABILITY,C3_ANNOTATION_CAPABILITY,C3_TEXT_CAPABILITY,CAPABILITY]))
        with patch.object(ComputerSession,"create",selected_create):
            await super().asyncSetUp()
        self.bad_ack=False;self.native_error=None
        receive=self.s.receive
        async def mapped(msg):
            if not isinstance(msg,bytes):
                m=json.loads(msg)
                if m.get("type")=="computer.command.results":
                    for r in m["data"]["results"]:
                        c=next((c for c in self.commands if c["cmd_id"]==r["cmd_id"]),None)
                        if c and c["line"].startswith("answer_overlay ") and self.native_error is not None:
                            r.update(ok=False,error=self.native_error)
                        elif c and c["line"].startswith("answer_overlay ") and not self.bad_ack:
                            lines=json.loads(c["line"].split(" ",1)[1])
                            kinds=["text" if line.split()[0].startswith("text") else line.split()[0] for line in lines if line!="retain"]
                            r["observed"]={"kouwen_c3_answer_overlay":[dict(v=2,kind=k,
                                mapped=True,input_passthrough=True,frame_seq=c["frame_seq"],
                                ttl_ms=0 if k in ("clear","erase") else 60000) for k in kinds]}
                    msg=json.dumps(m)
            return await receive(msg)
        self.s.receive=mapped
        self.first_wire_override=json.dumps(a(overlay=["clear",'text18 100 200 "7 × 8 = 56"']),ensure_ascii=False)
    async def answer(self):
        h,tx=self.transaction(final="synthetic ordinary question")
        _,r=await self.submit(h,tx)
        self.assertEqual(r["route"],"A");self.assertEqual(r["overlay_count"],2)
        self.assertEqual(r["answer"],a()["answer"])
        self.assertFalse(self.commands)
        claimed=await self.accept(h,tx,r)
        self.assertEqual(self.lanes,["first"]);self.assertEqual(len(self.posts),1)
        self.assertFalse(self.physical());self.assertEqual(len(self.s.tasks.list()),0)
        return r,claimed
    async def test_actual_strict_no_lf_a_overlay_one_model_no_c_task(self):
        r,c=await self.answer()
        self.assertTrue(c["overlay_presented"])
        self.assertEqual(len(self.commands),1)
        self.assertIn("text18",self.commands[0]["line"])
        self.assertIn('"answer":"解答和过程"',self.posts[0]["messages"][0]["content"])
    async def test_no_physical_candidate_still_one_a_overlay(self):
        h,tx=self.transaction(final="synthetic ordinary question",allowed=frozenset())
        _,r=await self.submit(h,tx)
        self.assertEqual(r["route"],"A")
        self.assertEqual(r["overlay_count"],2)
        claim=await self.accept(h,tx,r)
        self.assertTrue(claim["overlay_presented"])
        self.assertEqual(self.lanes,["first"]);self.assertFalse(self.physical())
        self.assertEqual(len(self.s.tasks.list()),0)
        prompt=self.posts[0]["messages"][0]["content"]
        self.assertNotIn("首行必须为完整JSON对象，随后换行",prompt)
        self.assertIn("本轮没有 C 候选，只允许 A 对象",prompt)

    async def test_actual_structured_model_layout_no_lf_real_native_mark_ack(self):
        self.first_wire_override=json.dumps(a(overlay=[dict(kind="clear"),
            dict(kind="text",x=100,y=200,size=18,text="7 × 8 = 56")]),ensure_ascii=False)
        r,c=await self.answer()
        self.assertTrue(c["overlay_presented"])
        self.assertEqual(len(self.commands),1)
        self.assertEqual(json.loads(self.commands[0]["line"].split(" ",1)[1]),
            ["clear",'text18 32 36 "7 × 8 = 56"'])
        self.assertIn("A ready 必须同时给完整 answer 和 overlay 数组",self.posts[0]["messages"][0]["content"])
    def native_counts(self):
        return self.s._direct_owner_runtime.metrics.snapshot()["lanes"]["native"]["counts"]

    async def test_explicit_retain_is_native_batch_policy_not_ink_receipt_or_input(self):
        self.first_wire_override=json.dumps(a(overlay=[{"kind":"retain"},{"kind":"text","x":100,"y":200,"size":18,"text":"continued"}]))
        h,tx=self.transaction(final="synthetic ordinary question",allowed=frozenset())
        _,r=await self.submit(h,tx)
        claim=await self.accept(h,tx,r)
        self.assertTrue(claim["overlay_presented"])
        self.assertEqual(json.loads(self.commands[0]["line"].split(" ",1)[1]),["retain",'text18 32 36 "continued"'])
        self.assertFalse(self.physical())

    async def test_dynamic_a_only_signed_same_display_draws_without_physical_candidate(self):
        h,tx=self.transaction(final="synthetic ordinary question",allowed=frozenset())
        _,r=await self.submit(h,tx)
        self.assertEqual(r["route"],"A")
        lease=self.s._direct_owner_runtime.pending.lease
        original=lease.original_for_presentation()
        self.assertIsNotNone(original)
        await self.frame("red",self.at+.15) # actual signed fresh frame, changed pixels, same mapping
        self.assertIsNone(lease.original_for_model()) # original exact legacy image witness not broadened
        self.assertIsNone(lease.original_for_owner()) # A has absolutely no physical grant
        self.assertIs(lease.original_for_presentation(),original)
        claim=await self.accept(h,tx,r)
        self.assertTrue(claim["overlay_presented"])
        self.assertEqual(len(self.commands),1)
        self.assertEqual(self.commands[0]["frame_seq"],original.seq) # no relabeling
        self.assertEqual(self.native_counts()["aInkPosted"],1)
        self.assertEqual(self.native_counts()["aInkNativeAck"],1)
        self.assertEqual(self.native_counts()["aInkMapped"],1)
        self.assertFalse(self.physical());self.assertEqual(len(self.s.tasks.list()),0)

    async def test_rolling_evicted_source_exact_a_pin_not_physical(self):
        import asyncio
        h,tx=self.transaction(final="synthetic ordinary question",allowed=frozenset())
        native_frame=self.frame
        self.dynamic_first_scene=True
        original_box=[]
        async def rolling(color,at):
            lease=self.s._direct_owner_runtime.pending.lease
            original_box.append(lease.original_for_presentation())
            for i in range(17):
                await asyncio.sleep(.25)
                await native_frame("red" if i%2 else "blue",self.at+.25)
                await self.native_state()
                self.assertTrue(lease.original_for_presentation() is original_box[0],lease.last_issue)
        self.frame=rolling
        await self.send(h);r=await self.event("reserved")
        await self.send(tx.request(r));await self.event("submitted")
        async with asyncio.timeout(7):
            while True:
                item=await self.ws.messages.get()
                if item.get("data",{}).get("op")=="receipt":
                    rec=item["data"];break
        original=original_box[0]
        self.assertNotIn(original.seq,[f.seq for f in self.s.ring.latest(16)])
        self.assertIsNone(self.s._direct_owner_runtime.pending.lease.original_for_owner())
        claim=await self.accept(h,tx,rec)
        self.assertTrue(claim["overlay_presented"])
        self.assertEqual(self.commands[0]["frame_seq"],original.seq)
        self.assertEqual(self.native_counts()["aInkMapped"],1)
        self.assertFalse(self.physical())

    async def test_native_raster_failure_not_success_and_exact_anonymous_reason(self):
        self.native_error="annotation outside actual visible geometry or font unavailable"
        r,c=await self.answer()
        self.assertFalse(c["overlay_presented"])
        self.assertEqual(self.native_counts()["aInkFailNativeRaster"],1)
        self.assertEqual(self.native_counts()["aInkPosted"],1)
        self.assertEqual(self.native_counts()["aInkNativeAck"],1)
        self.assertEqual(self.native_counts()["aInkFallback"],1)

    async def test_native_failure_preserves_full_answer(self):
        self.bad_ack=True
        r,c=await self.answer()
        self.assertFalse(c["overlay_presented"]);self.assertEqual(r["answer"],a()["answer"])
        self.assertEqual(self.native_counts()["aInkFailNativeReceipt"],1)
