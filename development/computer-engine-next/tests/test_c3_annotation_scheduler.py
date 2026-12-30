"""Actual C3 scheduler paths; synthetic native and model, no desktop input."""
import json,unittest
from io import BytesIO
from PIL import Image,ImageDraw
from unittest.mock import patch
from tests.test_c3_display_mark_scheduler import MarkGoal
from computer_engine.runtime.session import ComputerSession
from computer_engine.runtime.c3_display_mark import (
    MARK_VERBS,C3_ANNOTATION_CAPABILITY,C3_TEXT_CAPABILITY,parse_mark_receipt,
)
class AnnotationGoal(MarkGoal):
    for _n in dir(MarkGoal):
        if _n.startswith("test_"):locals()[_n]=None
    async def asyncSetUp(self):
        create=ComputerSession.create
        async def annotation_create(owner,data):
            return await create(owner,dict(data,capabilities=[*data.get("capabilities",[]),C3_ANNOTATION_CAPABILITY,C3_TEXT_CAPABILITY]))
        with patch.object(ComputerSession,"create",annotation_create):
            await super().asyncSetUp()
        self.receipt_kind=None;self.overlay=[]
        receive=self.s.receive;send=self.ws.send
        async def recv(msg):
            if not isinstance(msg,bytes):
                m=json.loads(msg)
                if m.get("type")=="computer.command.results":
                    for row in m["data"]["results"]:
                        c=next((c for c in self.commands if c["cmd_id"]==row["cmd_id"]),None)
                        v=c["line"].split()[0] if c else None
                        if v in MARK_VERBS-{"circle"} and row["ok"]:
                            row["observed"]={"kouwen_c3_mark":dict(v=2,kind=self.receipt_kind or v,mapped=True,input_passthrough=True,
                                frame_seq=c["frame_seq"],ttl_ms=0 if v in ("clear","erase") else 60000)}
                    msg=json.dumps(m)
            return await receive(msg)
        async def output(raw):
            m=json.loads(raw);await send(raw)
            if m["type"]=="computer.commands":
                for c in m["data"]["cmds"]:
                    v=c["line"].split()[0]
                    if v not in MARK_VERBS-{"circle"}:continue
                    self.overlay.append(c);im=Image.new("RGB",(320,180),"green")
                    d=ImageDraw.Draw(im)
                    d.line((10,10,len(self.overlay)*20+20,60),fill="orange",width=3)
                    f=BytesIO();im.save(f,format="JPEG");self.mark_image=f.getvalue()
                    await self.frame(self.mark_image,self.at+.15)
        self.s.receive=recv;self.ws.send=output
    async def check_mark(self,line,verb):
        self.proposal=line;self.desired=0
        await self.start_c();await self.finish()
        self.assertEqual(self.states,["running","verified"])
        self.assertEqual(len(self.physical()),0)
        self.assertEqual(len(self.overlay),1)
        self.assertNotIn("target",self.overlay[0])
        s=self.seed();self.assertTrue(s.action_ledger.ready)
        self.assertEqual(s.action_ledger.input_count,0);self.assertEqual(s.action_ledger.display_count,1)
        self.assertEqual(s._proof.mark_receipt.kind,verb)
    async def test_line(self):await self.check_mark("line 100 100 700 650","line")
    async def test_arrow(self):await self.check_mark("arrow 100 100 700 650","arrow")
    async def test_stroke(self):await self.check_mark("stroke 100 100 300 400 500 200 100 100","stroke")
    async def test_highlight(self):await self.check_mark("highlight 100 200 300 200","highlight")
    async def test_unicode_text(self):await self.check_mark('text 100 100 "解：x² + √2 = 3"',"text")
    async def test_erase(self):await self.check_mark("erase 100 100 300 200","erase")
    async def test_undo(self):await self.check_mark("erase @last","erase")
    async def test_clear(self):await self.check_mark("clear","clear")
    async def test_mixed_continuation_preserves_marks_and_physical_credit(self):
        self.proposal='text 100 100 "第一步：x² = 4"';self.desired=1
        self.plans=["stroke 100 100 200 200 400 100","arrow 400 100 600 200","click 700 600"]
        await self.start_c();await self.finish()
        self.assertEqual(self.states,["running","verified"])
        self.assertEqual([c["line"].split()[0] for c in self.overlay],["text","stroke","arrow"])
        self.assertEqual(len(self.physical()),1)
        seed=self.seed();self.assertTrue(seed.action_ledger.ready)
        self.assertEqual(seed.action_ledger.display_count,3);self.assertEqual(seed.action_ledger.input_count,1)

    async def test_unproved_receipt_never_accepted(self):
        self.proposal="arrow 100 100 700 650";self.desired=0;self.receipt_kind="line"
        await self.start_c();await self.finish()
        self.assertNotIn("verified",self.states)
        self.assertEqual(len(self.physical()),0)
        self.assertFalse(self.seed().action_ledger.ready)
    async def test_strict_outside_or_options_denied(self):
        for n,line in enumerate(("stroke 100 100 9999 200","text 100 100 \"Type the password\"",
                                 "highlight 100 100 300 300 keep","erase @id","clear 100 200"),1):
            self.proposal=line;h,tx=self.transaction(seq=n);_,r=await self.submit(h,tx)
            self.assertNotEqual(r["status"],"completed",line)
        self.assertEqual(self.commands,[])
    async def test_missing_capability_not_advertised_or_executed(self):
        self.s.capabilities.discard(C3_ANNOTATION_CAPABILITY);self.s.capabilities.discard(C3_TEXT_CAPABILITY)
        self.proposal="stroke 100 100 300 400"
        h,tx=self.transaction();_,r=await self.submit(h,tx)
        self.assertNotEqual(r["status"],"completed")
        self.assertEqual(self.commands,[])
        self.assertNotIn("stroke X1",self.posts[0]["messages"][0]["content"])

class ExactAnnotationReceipt(unittest.TestCase):
    def test_kind_version_ttl_and_frame_must_match(self):
        r=dict(v=2,kind="arrow",mapped=True,input_passthrough=True,frame_seq=9,ttl_ms=60000)
        parse=lambda x:parse_mark_receipt(dict(ok=True,observed={"kouwen_c3_mark":x}),9,"arrow")
        self.assertIsNotNone(parse(r))
        for wrong in (dict(kind="line"),dict(v=1),dict(ttl_ms=10000),dict(input_passthrough=False),dict(frame_seq=10)):
            self.assertIsNone(parse(dict(r,**wrong)))
