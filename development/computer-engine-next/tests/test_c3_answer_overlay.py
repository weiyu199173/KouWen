"""One real owner/strict model stream; synthetic native peer, no hardware/API."""
import asyncio,json,unittest
from unittest.mock import patch
from tests import test_c3_selected_goal as fixture
from computer_engine.runtime.session import ComputerSession
from computer_engine.runtime.answer_overlay import CAPABILITY,actual_receipt
from computer_engine.runtime.c3_display_mark import C3_MARK_CAPABILITY,C3_ANNOTATION_CAPABILITY,C3_TEXT_CAPABILITY

class AnswerOverlay(fixture.SelectedGoal):
    for _n in dir(fixture.SelectedGoal):
        if _n.startswith("test_"):locals()[_n]=None

    async def asyncSetUp(self):
        create=ComputerSession.create
        async def selected_create(owner,data):
            return await create(owner,dict(data,capabilities=[*data.get("capabilities",[]),
                C3_MARK_CAPABILITY,C3_ANNOTATION_CAPABILITY,C3_TEXT_CAPABILITY,CAPABILITY]))
        with patch.object(ComputerSession,"create",selected_create):
            await super().asyncSetUp()
        self.bad_ack=False;self.batch_posts=[]
        recv=self.s.receive
        async def receive(msg):
            if not isinstance(msg,bytes):
                m=json.loads(msg)
                if m.get("type")=="computer.command.results":
                    for r in m["data"]["results"]:
                        c=next((c for c in self.commands if c["cmd_id"]==r["cmd_id"]),None)
                        if c and c["line"].startswith("answer_overlay ") and not self.bad_ack:
                            lines=json.loads(c["line"].split(" ",1)[1])
                            r["observed"]={"kouwen_c3_answer_overlay":[dict(v=2,kind=line.split()[0],
                                mapped=True,input_passthrough=True,frame_seq=c["frame_seq"],
                                ttl_ms=0 if line.split()[0] in ("clear","erase") else 60000) for line in lines]}
                    msg=json.dumps(m)
            return await recv(msg)
        self.s.receive=receive
        self.first_wire_override=json.dumps(dict(v=2,route="A",disposition="ready",
              overlay=["clear",'text 100 200 "解：x² = 4"','text 100 350 "x = ±2"']),ensure_ascii=False)+"\n完整答案：x = ±2"

    async def _submit(self,**kw):
        h,tx=self.transaction(final="synthetic ordinary question",**kw)
        _,r=await self.submit(h,tx)
        return h,tx,r

    async def test_single_first_request_actual_batch_ack_no_c_task(self):
        h,tx,r=await self._submit()
        self.assertEqual(r["route"],"A");self.assertEqual(r["overlay_count"],3)
        self.assertEqual(r["answer"],"完整答案：x = ±2")
        self.assertFalse(self.commands)
        a=await self.accept(h,tx,r)
        self.assertIs(a["overlay_presented"],True)
        self.assertEqual(self.lanes,["first"]);self.assertEqual(len(self.posts),1)
        self.assertEqual(len(self.commands),1);self.assertFalse(self.physical())
        c=self.commands[0]
        self.assertEqual(set(c),{"cmd_id","line","frame_seq","seq","mode"})
        self.assertEqual(json.loads(c["line"].split(" ",1)[1]),["clear",'text 32 36 "解：x² = 4"','text 32 62 "x = ±2"'])
        self.assertEqual(len(self.s.tasks.list()),0);self.assertIsNone(self.s.planning)
        self.assertIn("独立的屏幕讲解层",self.posts[0]["messages"][0]["content"])

    async def test_native_ack_missing_preserves_real_answer(self):
        self.bad_ack=True
        h,tx,r=await self._submit();a=await self.accept(h,tx,r)
        self.assertFalse(a["overlay_presented"])
        self.assertEqual(r["answer"],"完整答案：x = ±2")
        self.assertEqual(self.lanes,["first"]);self.assertEqual(len(self.s.tasks.list()),0)

    async def test_invalid_action_is_answer_fallback_no_post(self):
        self.first_wire_override='{"v":2,"route":"A","disposition":"ready","overlay":["click 50 50","text 20 20 \\"answer\\""]}\n真实答复'
        h,tx,r=await self._submit();a=await self.accept(h,tx,r)
        self.assertEqual(r["answer"],"真实答复");self.assertNotIn("overlay_count",r);self.assertNotIn("overlay_presented",a)
        self.assertFalse(self.commands)

    async def test_missing_new_capability_keeps_old_a(self):
        self.s.capabilities.discard(CAPABILITY)
        self.first_wire_override='{"v":2,"route":"A","disposition":"ready"}\n真实答复'
        h,tx,r=await self._submit();a=await self.accept(h,tx,r)
        self.assertEqual(r["answer"],"真实答复");self.assertNotIn("overlay_count",r);self.assertFalse(self.commands)
        self.assertNotIn("独立的屏幕讲解层",self.posts[0]["messages"][0]["content"])

    async def test_scope_cut_before_claim_never_posts(self):
        h,tx,r=await self._submit()
        self.s.capabilities.discard(CAPABILITY)
        a=await self.accept(h,tx,r)
        self.assertFalse(a["overlay_presented"]);self.assertFalse(self.commands)

    async def test_stop_before_claim_no_overlay(self):
        from computer_engine.runtime.multi_target_wire import cancel_message
        h,tx=self.transaction(final="synthetic ordinary question")
        reserved,r=await self.submit(h,tx)
        accept=tx.accept(r,now_ns=0,current=lambda *_:True)
        await self.send(cancel_message(h,reserved))
        await self.send(accept)
        await asyncio.sleep(.03)
        self.assertFalse(self.commands);self.assertEqual(len(self.s.tasks.list()),0)

    async def test_late_ack_after_stop_never_claims_success_or_blocks_new_answer(self):
        from computer_engine.runtime.multi_target_wire import cancel_message
        h,tx=self.transaction(final="synthetic ordinary question")
        reserved,r=await self.submit(h,tx)
        actual_send=self.ws.send
        posted=asyncio.Event()
        async def delayed(raw):
            msg=json.loads(raw)
            if msg["type"]=="computer.commands":
                self.commands.extend(msg["data"]["cmds"]);posted.set();return
            await actual_send(raw)
        self.ws.send=delayed
        await self.send(tx.accept(r,now_ns=0,current=lambda *_:True))
        await asyncio.wait_for(posted.wait(),.5)
        c=self.commands[0]
        await self.send(cancel_message(h,reserved))
        self.first_wire_override='{"v":2,"route":"A","disposition":"ready"}\n后续答复'
        new,nt,nr=await self._submit(seq=2)
        # Actual authenticated synthetic owner now returns the late old ACK.
        await self.s.receive(json.dumps(dict(type="computer.command.results",id="fixture",
            session=self.s.id,ts=self.at+.05,data={"results":[dict(cmd_id=c["cmd_id"],ok=True,at=self.at+.05)]})))
        a=await self.accept(new,nt,nr)
        self.assertEqual(a["request_id"],new["request_id"])
        self.assertNotIn("overlay_presented",a)
        self.assertEqual(len(self.commands),1);self.assertEqual(len(self.s.tasks.list()),0)

    async def test_new_generation_cuts_old_unclaimed_overlay(self):
        from computer_engine.runtime.multi_target_wire import reserve_message,HostTargetTransaction
        def gen(seq):
            h,tx=self.transaction(seq,source="voice",final="synthetic ordinary question")
            g=dict(h["direct_grant"],c3_intent_generation=seq)
            h=reserve_message(tx.envelope,request_seq=seq,clock_ref=h["clock_ref"],direct=g)
            return h,HostTargetTransaction(tx.envelope,h)
        old,ot=gen(1);_,r=await self.submit(old,ot)
        old_accept=ot.accept(r,now_ns=0,current=lambda *_:True)
        self.first_wire_override='{"v":2,"route":"A","disposition":"ready"}\n新的真实回覆'
        newer,nt=gen(2);_,nr=await self.submit(newer,nt)
        await self.send(old_accept)
        a=await self.accept(newer,nt,nr)
        self.assertNotIn("overlay_presented",a)
        self.assertFalse(self.commands);self.assertEqual(self.lanes,["first","first"])

    async def test_outside_frame_falls_back(self):
        self.first_wire_override='{"v":2,"route":"A","disposition":"ready","overlay":["text 99999 100 \\"bad\\""]}\n真实答复'
        h,tx,r=await self._submit();a=await self.accept(h,tx,r)
        self.assertFalse(a["overlay_presented"]);self.assertFalse(self.commands)

class Receipt(unittest.TestCase):
    def test_no_partial_wrong_frame_or_wrong_kind(self):
        key="answer_"+"1"*32
        row=dict(v=2,kind="text",mapped=True,input_passthrough=True,frame_seq=1,ttl_ms=60000)
        def ok(rows):return actual_receipt(dict(cmd_id=key,ok=True,observed={"kouwen_c3_answer_overlay":rows}),key,1,["text"])
        self.assertTrue(ok([row]))
        for rows in ([],[dict(row,mapped=False)],[dict(row,input_passthrough=False)],[dict(row,frame_seq=2)],[dict(row,kind="line")],[row,row]):
            self.assertFalse(ok(rows))

class PresentationAge(unittest.TestCase):
    def test_longer_display_source_not_physical_lease_and_never_stale_latest(self):
        from dataclasses import replace
        from hashlib import sha256
        from types import SimpleNamespace
        from freefall.types import Frame
        from computer_engine.runtime.frame_contract import FrameIdentity,FrameMapping,FrameMailbox
        from computer_engine.runtime.frame_lease import FrameLease
        from computer_engine.runtime.unified_route import Binding,Authority
        frames=[Frame(b"syntheticA",320,180,1.,seq=1,meta={"meta_received":True,"captured":1.})]
        base=FrameIdentity(1,1,"scope","source","clock",1,1_000_000_000,
            FrameMapping("display",1,640,360,320,180,(0,0,640,360)),sha256(frames[0].jpeg).hexdigest())
        mailbox=FrameMailbox(base.epoch);now=[1_001_000_000]
        self.assertTrue(mailbox.publish(base,received_ns=now[0],now_clock_ref="clock"))
        b=Binding("profile","task",1,"utt",1,2,3,1,"request","fixture",15_000_000_000,"fixture utterance",frame_identity=base)
        ring=SimpleNamespace(latest=lambda _:frames,newest=lambda:frames[-1])
        a=Authority(b,model_allowed=True,image_allowed=True,computer_allowed=True,input_allowed=True)
        lease=FrameLease(b,ring=ring,mailbox=mailbox,authority=lambda:a,
            now_ns=lambda:now[0],clock_ref="clock",max_age_ns=3_000_000_000,target_current=lambda *_:True)
        self.assertEqual(lease.take(),frames[0].jpeg)
        def fresh(ns):
            now[0]=ns+1_000_000
            f=Frame(b"syntheticB",320,180,ns/1e9,seq=len(frames)+1,meta={"meta_received":True,"captured":ns/1e9})
            frames.append(f)
            latest=replace(base,frame_seq=f.seq,captured_ns=ns,content_sha256=sha256(f.jpeg).hexdigest())
            self.assertTrue(mailbox.publish(latest,received_ns=now[0],now_clock_ref="clock"))
        fresh(5_000_000_000)
        self.assertIs(lease.original_for_presentation(),frames[0])
        self.assertIsNone(lease.original_for_model());self.assertIsNone(lease.original_for_owner())
        now[0]=8_100_000_000
        self.assertIsNone(lease.original_for_presentation()) # latest stale
        fresh(9_100_000_000)
        self.assertIsNone(lease.original_for_presentation()) # source stale > 8s
