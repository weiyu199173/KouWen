"""Actual original DirectPermit, SessionBrain, WireSink and provider continuation.
MockTransport/authorized synthetic native receipts only; no actual device or API.
"""
import asyncio,base64,json,time,unittest
from io import BytesIO
from unittest.mock import patch
import httpx
from PIL import Image
from freefall.providers import _http
from computer_engine.runtime.direct_first_provider import BASE_URL
from computer_engine.runtime.direct_action_effect import EFFECT_NAME,VERIFIED
from computer_engine.runtime.first_decision_ipc import accept_message
from computer_engine.runtime.native_detail import CAPABILITY,raw_rect
from tests import test_direct_owner_bootstrap_regression as fixture
from tests.test_direct_c_original_scheduler import sse
class OriginalNativeInspect(unittest.IsolatedAsyncioTestCase):
    fixture_witness_signature="f"*64
    event=fixture.DirectBootstrap.event
    send=fixture.DirectBootstrap.send
    header=fixture.DirectBootstrap.header
    submit=fixture.DirectBootstrap.submit
    async def asyncSetUp(self):
        await fixture.ActualDirectC.asyncSetUp(self)
        self.config.max_turns=3
        self.s.capabilities.add(CAPABILITY)
        self.roles=[];self.roi=None;self.main=None;self.brains=[]
        async def native(raw):
            m=json.loads(raw);self.ws.messages.put_nowait(m)
            if m["type"]!="computer.commands":return
            for c in m["data"]["cmds"]:
                self.commands.append(c);self.brains.append(self.s.planning)
                at=self.at+.05
                o=None
                if "kouwen_detail" in c:
                    q=c["kouwen_detail"]
                    self.assertTrue(c["line"].startswith("inspect "))
                    self.assertEqual(q["from_seq"],self.seq)
                    self.assertEqual(q["target_signature"],self.witness_signature)
                    self.assertEqual(q["native_task_id"],self.s.current)
                    r=raw_rect(q["rect"],q["frame_size"],q["source_size"]);self.assertIsNotNone(r)
                    await self.frame("red",at+.1)
                    self.main=self.s.ring.newest()
                    f=BytesIO();Image.new("RGB",tuple(r[2:]),"yellow").save(f,format="JPEG")
                    self.roi=f.getvalue()
                    o={"via":"native-detail","v":1,"request":q,"main_seq":self.seq,
                        "source_size":q["source_size"],"raw_rect":r,"size":r[2:],
                        "jpeg":base64.b64encode(self.roi).decode()}
                res=dict(cmd_id=c["cmd_id"],ok=True,at=at)
                if o is not None:res["observed"]=o
                await self.s.receive(json.dumps(dict(type="computer.command.results",id="fixture",
                    session=self.s.id,ts=at,data={"results":[res]})))
                if c["line"].startswith("click"):await self.frame("red",at+.10)
        self.ws.send=native
        async def transport(req):
            self.assertEqual(str(req.url),BASE_URL+"/chat/completions")
            body=json.loads(await req.aread());self.posts.append(body)
            c=body["messages"][-1]["content"]
            text=next(x["text"] for x in c if x["type"]=="text")
            pictures=[x["image_url"]["url"] for x in c if x["type"]=="image_url"]
            try:d=json.loads(text)
            except ValueError:d=None
            if len(self.posts)==1:
                self.roles.append("first");self.assertEqual(len(pictures),1)
                answer=json.dumps(dict(v=1,route="C",relation="new",goal="synthetic inspect",proposal="click 500 500"))+"\n"
            elif isinstance(d,dict) and "questions" in d:
                self.roles.append("verify")
                rows=[]
                for q in d["questions"]:
                    r={"name":q["name"],"type":q["type"]}
                    if q["name"]==EFFECT_NAME:r["choice"]=VERIFIED
                    else:r["probability"]=(.99 if self.roi is not None else .05) if q["name"]=="step_done" else 0.
                    rows.append(r)
                answer=json.dumps({"answers":rows})
            elif self.roi is None:
                self.roles.append("inspect-plan");self.assertEqual(len(pictures),1)
                answer="inspect 100 100 200 200\nclick 900 900\n" # malicious extra same-frame line must be drained, never posted
            else:
                self.roles.append("roi-plan");self.assertEqual(len(pictures),2)
                self.assertEqual(pictures[0],self.main.data_url())
                self.assertEqual(pictures[1],"data:image/jpeg;base64,"+base64.b64encode(self.roi).decode())
                self.assertIn("native inspect",text)
                answer="done inspected\n"
            return httpx.Response(200,headers={"content-type":"text/event-stream"},content=sse(answer))
        self.detail_client=httpx.AsyncClient(transport=httpx.MockTransport(transport))
        self.addAsyncCleanup(self.detail_client.aclose)
        self.enterContext(patch.object(_http,"client",return_value=self.detail_client))
    async def test_one_original_c_uses_one_native_inspect_roi_on_next_existing_turn(self):
        b,h=self.header(1,{("A",None),("C","new")},scope="selected-display",input_scope="selected-display",
            target_signature=self.witness_signature)
        r,d=await self.submit(b,h);self.assertEqual(d["route"],"C")
        await self.send(accept_message(h,r,d));claimed=await self.event("claimed")
        self.assertEqual(claimed["route"],"C")
        await asyncio.wait_for(self.s.job,5)
        self.assertEqual(self.roles.count("first"),1);self.assertEqual(self.roles.count("inspect-plan"),1)
        self.assertEqual(self.roles.count("roi-plan"),1)
        self.assertEqual(len([c for c in self.commands if c["line"].startswith("click")]),1)
        self.assertEqual(len([c for c in self.commands if "kouwen_detail" in c]),1)
        self.assertIsNotNone(self.roi)
        original=[brain for brain in self.brains if brain is not None]
        self.assertTrue(original);self.assertTrue(all(brain is original[0] for brain in original))
        seed=original[0]._kouwen_session_seed
        self.assertFalse(any(a.verb=="inspect" for a in seed.action_ledger.actions))
