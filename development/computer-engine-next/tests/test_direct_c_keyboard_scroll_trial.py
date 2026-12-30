"""Offline actual owner/scheduler C1 trial; no physical input or real HTTP."""
import asyncio,json,os,time,unittest
from dataclasses import replace
from unittest.mock import patch
import httpx
from freefall.providers import _http
from tests import test_direct_owner_bootstrap_regression as fixture
from tests.test_direct_c_original_scheduler import sse,jpeg
from io import BytesIO
from PIL import Image,ImageDraw
from computer_engine.runtime.direct_owner_bootstrap import TRIAL_SLOT,KEYBOARD_SCROLL_ONCE
from computer_engine.runtime.direct_first_provider import BASE_URL
from computer_engine.runtime.direct_action_effect import EFFECT_NAME,VERIFIED,UNKNOWN
from computer_engine.runtime.multi_target_route import ExecutionTarget,TargetSet
from computer_engine.runtime.multi_target_wire import reserve_message,HostTargetTransaction,cancel_message
from computer_engine.runtime.session import ComputerSession
from computer_engine.runtime.verified_readback import COMMAND_CLOCK_CAPABILITY,COMMAND_CLOCK_FIELD

class C1Trial(unittest.IsolatedAsyncioTestCase):
    fixture_witness_signature="f"*64
    fixture_trial=KEYBOARD_SCROLL_ONCE
    header=fixture.DirectBootstrap.header
    event=fixture.DirectBootstrap.event
    send=fixture.DirectBootstrap.send

    async def asyncSetUp(self):
        create=ComputerSession.create
        async def actual_create(owner,data):
            self.initial_ring=owner.ring
            with patch.dict(os.environ,{TRIAL_SLOT:self.fixture_trial}):
                return await create(owner,dict(data,capabilities=[*data.get("capabilities",[]),COMMAND_CLOCK_CAPABILITY]))
        def jpeg_value(value):
            return value if type(value) is bytes else jpeg(value)
        with patch.object(ComputerSession,"create",actual_create),patch(
                "tests.test_direct_c_original_scheduler.jpeg",new=jpeg_value):
            await fixture.ActualDirectC.asyncSetUp(self)
        self.config.max_turns=4;self.config.replan_check=True
        self.lanes=[];self.states=[];self.stamps={}
        self.proposal="scroll 750 500 0 120";self.whole_done=.99;self.effect=VERIFIED
        self.first_http_status=200;self.first_wire_override=None;self.first_complete=True;self.change_frame_during_model=False;self.first_update_frame=None
        self.omit_clock=False;self.wait_verify=None;self.verify_wire_override=None
        self.verify_started=asyncio.Event()
        receive=self.s.receive;original_send=self.ws.send
        async def stamped(msg):
            if not isinstance(msg,bytes):
                e=json.loads(msg)
                if e.get("type")=="computer.command.results" and not self.omit_clock:
                    for r in e["data"]["results"]:
                        stamp=time.monotonic_ns();self.stamps[r["cmd_id"]]=stamp
                        r[COMMAND_CLOCK_FIELD]=dict(clock_ref=fixture.CLOCK,mono_ns=stamp)
                    msg=json.dumps(e)
                    if getattr(self,"fixture_c2_state",False) and not getattr(self,"omit_native_state",False):
                        # Authenticated original native state AFTER its real
                        # synthetic monotonic command stamp and BEFORE ACK.
                        await receive(json.dumps(dict(type="client.state",id="fixture",session=self.s.id,ts=self.at,
                            data={"held":[],"pointer":{"x":0.,"y":0.},"drive_consent":True})))
            return await receive(msg)
        self.s.receive=stamped
        async def native_send(raw):
            m=json.loads(raw);d=m["data"]
            await original_send(raw)
            if m["type"]=="computer.commands" and any(c["line"].startswith("scroll") for c in d["cmds"]):
                await self.frame("yellow",self.at+.15)
            if d.get("op")=="computer_state":self.states.append(d["status"])
        self.ws.send=native_send
        async def http(req):
            self.assertEqual(str(req.url),BASE_URL+"/chat/completions")
            body=json.loads(await req.aread());self.posts.append(body)
            content=body["messages"][-1]["content"];payload=next(x["text"] for x in content if x["type"]=="text")
            pics=[x for x in content if x["type"]=="image_url"]
            try:data=json.loads(payload)
            except ValueError:data=None
            if isinstance(data,dict) and "utterance" in data:
                self.lanes.append("first")
                self.assertEqual(len(pics),1)
                if self.first_http_status!=200:
                    return httpx.Response(self.first_http_status,headers={"content-type":"application/json"},
                                          content=json.dumps({"error":{"message":"synthetic private body"}}))
                if data["utterance"]=="synthetic ordinary question":
                    text='{"v":2,"route":"A","disposition":"ready"}\nsynthetic answer'
                else:
                    text=json.dumps(dict(v=2,route="C",target="new",relation="new",goal=data["utterance"],proposal=self.proposal))+"\n"
                if self.first_wire_override is not None:text=self.first_wire_override
                if self.change_frame_during_model:await self.frame("red",self.at+.15)
                if self.first_update_frame is not None:await self.frame(self.first_update_frame,self.at+.15)
            elif isinstance(data,dict) and "questions" in data:
                self.lanes.append("verify")
                self.assertEqual(len(pics),2);self.verify_started.set()
                if self.wait_verify is not None:await self.wait_verify.wait()
                rows=[]
                for q in data["questions"]:
                    row=dict(name=q["name"],type=q["type"])
                    if q["name"]==EFFECT_NAME:row["choice"]=self.effect
                    else:row["probability"]=self.whole_done if q["name"]=="step_done" else 0.
                    rows.append(row)
                text=json.dumps({"answers":rows}) if self.verify_wire_override is None else self.verify_wire_override
            else:
                self.lanes.append("unexpected continuation")
                text="scroll 750 500 0 120\n"
            return httpx.Response(200,headers={"content-type":"text/event-stream"},content=sse(text,
                complete=self.first_complete if isinstance(data,dict) and "utterance" in data else True))
        client=httpx.AsyncClient(transport=httpx.MockTransport(http));self.addAsyncCleanup(client.aclose)
        self.enterContext(patch.object(_http,"client",return_value=client))

    def transaction(self,seq=1,*,source="text",allowed=frozenset({("C","new")}),dsh=None,signature="f"*64,final="synthetic visible scroll"):
        b,base=self.header(seq,{("A",None)}|set(allowed),scope="selected-display",input_scope="selected-display",dsh=dsh,target_signature=signature)
        b=replace(b,source=source,final_text=final,deadline_ns=time.monotonic_ns()+10_000_000_000)
        env=TargetSet(b,(ExecutionTarget("new",b.task_id,1,allowed),) if allowed else ())
        grant=base["direct_grant"]
        from computer_engine.runtime.chained_trial import is_c3_trial
        if is_c3_trial(self.fixture_trial) and source=="voice":grant=dict(grant,c3_voice_generation=getattr(self,"fixture_voice_generation",1))
        h=reserve_message(env,request_seq=seq,clock_ref=fixture.CLOCK,direct=grant)
        return h,HostTargetTransaction(env,h)

    async def submit(self,h,tx):
        await self.send(h);r=await self.event("reserved")
        await self.send(tx.request(r));await self.event("submitted")
        rec=await self.event("receipt")
        return r,rec

    async def accept(self,h,tx,rec):
        await self.send(tx.accept(rec,now_ns=0,current=lambda *_:True))
        current=await self.event("claimed")
        self.assertIsNotNone(tx.claim(current,now_ns=0,current=lambda *_:True))
        return current

    async def finish(self):
        await asyncio.wait_for(self.s.job,5)
        async with asyncio.timeout(1):
            while not any(x in ("verified","unknown","stopped") for x in self.states):await asyncio.sleep(.001)

    def physical(self):
        return [c for c in self.commands if c["line"].startswith(("click","scroll","press","type","drag","move","open"))]

    async def test_one_native_notch_then_independent_whole_task_verification(self):
        h,tx=self.transaction();_,r=await self.submit(h,tx)
        self.assertEqual(r["route"],"C");self.assertFalse(self.physical())
        prompt=self.posts[-1]["messages"][0]["content"]
        self.assertIn('"target":"new","relation":"new"',prompt)
        self.assertIn("不要 Markdown",prompt)
        self.assertNotIn("new|continue|revise",prompt)
        self.assertNotIn('D:',prompt)
        self.assertIn("X Y 用本次画面确定的整数坐标替换",prompt)
        await self.accept(h,tx,r);await self.finish()
        self.assertEqual([c["line"] for c in self.physical()],["scroll 240 90 0 120"])
        self.assertEqual(self.lanes,["first","verify"])
        self.assertEqual(self.states,["running","verified"])
        seed=self.s.last_planned[1]._kouwen_session_seed
        self.assertTrue(seed.action_ledger.ready);self.assertEqual(len(seed.action_ledger.actions),1)
        self.assertEqual(seed._proof.ack_clock.mono_ns,self.stamps[self.physical()[0]["cmd_id"]])
        action=seed.action_ledger.actions[0]
        self.assertGreaterEqual(action.effect.captured_ns,action.native_clock.mono_ns)
        self.assertEqual(seed._brain.cfg.max_turns,1)
        self.assertEqual(self.config.max_turns,4,"trial must not change owner Config")

    async def test_whole_task_not_proved_no_second_input_or_planner(self):
        self.whole_done=.05
        h,tx=self.transaction();_,r=await self.submit(h,tx)
        await self.accept(h,tx,r);await self.finish()
        self.assertEqual(len(self.physical()),1);self.assertEqual(self.lanes,["first","verify"])
        self.assertEqual(self.states,["running","unknown"])

    async def test_other_verbs_amounts_and_outside_coordinates_are_not_rewritten(self):
        for seq,proposal in enumerate(("click 500 500","scroll 750 500 120 0","scroll 750 500 0 240",
                                      "scroll 750 500 0 0","scroll -10 500 0 120","scroll 750 500 0 120\\nscroll 750 500 0 120"),1):
            self.proposal=proposal
            h,tx=self.transaction(seq);_,r=await self.submit(h,tx)
            self.assertIn(r["status"],("blocked_visual","unknown"))
            self.assertFalse(self.physical())
        self.assertEqual(self.lanes,["first"]*6)

    @staticmethod
    def unrelated_change(box):
        im=Image.new("RGB",(320,180),"blue")
        ImageDraw.Draw(im).rectangle(box,fill="red")
        b=BytesIO();im.save(b,format="JPEG");return b.getvalue()

    async def test_scroll_target_region_unchanged_through_real_claim_and_wire_post(self):
        self.first_update_frame=self.unrelated_change((0,0,16,16))
        h,tx=self.transaction();_,r=await self.submit(h,tx)
        self.assertEqual(r["route"],"C");self.assertFalse(self.physical())
        # Latest image advances once more before claim; original exact
        # normalized scroll target stays the same independent RGB region.
        await self.frame(self.unrelated_change((0,0,32,32)),self.at+.15)
        await self.accept(h,tx,r);await self.finish()
        self.assertEqual([c["line"] for c in self.physical()],["scroll 240 90 0 120"])
        self.assertEqual(self.physical()[0]["target"],{"x":240,"y":90,"display":1})
        self.assertEqual(self.lanes,["first","verify"])
        self.assertEqual(self.states,["running","verified"])
        counts=self.s._direct_owner_runtime.metrics.snapshot()["lanes"]["first"]["counts"]
        self.assertEqual(counts["firstVisualScrollTargetBound"],1)
        self.assertEqual(counts["firstVisualScrollOutsideChangedVerified"],1)

    async def test_scroll_target_changed_after_valid_receipt_refuses_claim_input(self):
        h,tx=self.transaction();_,r=await self.submit(h,tx)
        self.assertEqual(r["route"],"C");self.assertFalse(self.physical())
        await self.frame(self.unrelated_change((221,72,256,108)),self.at+.15)
        await self.send(tx.accept(r,now_ns=0,current=lambda *_:True))
        self.assertFalse(self.physical());self.assertIsNone(self.s.current)

    async def test_scroll_region_witness_does_not_authorize_mutated_wire_target(self):
        from computer_engine.runtime.session_seed import SessionSeed
        before=SessionSeed.before_post
        exercised=[]
        def tamper(seed,cmd,frame,item,owner):
            item["target"]={**item["target"],"x":item["target"]["x"]+1}
            exercised.append(True)
            return before(seed,cmd,frame,item,owner)
        h,tx=self.transaction();_,r=await self.submit(h,tx)
        with patch.object(SessionSeed,"before_post",new=tamper):
            await self.accept(h,tx,r);await self.finish()
        self.assertEqual(exercised,[True]);self.assertFalse(self.physical())
        self.assertNotIn("verified",self.states)

    async def test_visual_rejection_distinguishes_real_frame_change_and_model_action(self):
        self.change_frame_during_model=True
        h,tx=self.transaction();_,r=await self.submit(h,tx)
        self.assertEqual(r["status"],"blocked_visual");self.assertFalse(self.physical())
        counts=self.s._direct_owner_runtime.metrics.snapshot()["lanes"]["first"]["counts"]
        self.assertEqual(counts["firstVisualRejected"],1)
        self.assertEqual(counts["firstVisualContentChanged"],1)
        self.assertNotIn("firstVisualActionInvalid",counts)
        self.change_frame_during_model=False
        self.proposal="scroll 750 500 0 240"
        h,tx=self.transaction(2);_,r=await self.submit(h,tx)
        self.assertEqual(r["status"],"blocked_visual");self.assertFalse(self.physical())
        counts=self.s._direct_owner_runtime.metrics.snapshot()["lanes"]["first"]["counts"]
        self.assertEqual(counts["firstVisualRejected"],2)
        self.assertEqual(counts["firstVisualContentChanged"],1)
        self.assertEqual(counts["firstVisualActionTrialMismatch"],1)
        self.assertEqual(counts["firstVisualActionInvalid"],1)
        self.assertEqual(self.lanes,["first","first"])

    async def test_voice_c_d_legacy_unsigned_and_missing_clock_never_reach_provider(self):
        for seq,changes in enumerate((dict(source="voice"),dict(allowed=frozenset({("D","new")}),dsh="b"*64),
                                     dict(signature=None),dict(signature="e"*64)),1):
            h,_=self.transaction(seq,**changes)
            await self.send(h);await self.event("unavailable")
        _,h=self.header(5,{("A",None),("C","new")},scope="selected-display",input_scope="selected-display",target_signature=self.fixture_witness_signature)
        await self.send(h);await self.event("unavailable")
        self.s.capabilities.remove(COMMAND_CLOCK_CAPABILITY)
        h,_=self.transaction(6);await self.send(h);await self.event("unavailable")
        self.assertFalse(self.lanes);self.assertFalse(self.physical())

    async def test_C1_keyboard_A_candidate_authentication_failure_distinguished_from_parser(self):
        self.first_http_status=401
        h,tx=self.transaction(final="synthetic ordinary question")
        _,r=await self.submit(h,tx)
        self.assertEqual(r["status"],"unknown");self.assertFalse(self.physical())
        counts=self.s._direct_owner_runtime.metrics.snapshot()["lanes"]["first"]["counts"]
        self.assertEqual(counts["http401"],1);self.assertEqual(counts["responseHeaders"],1)
        self.assertEqual(counts["exhausted"],0);self.assertEqual(counts["firstAttemptException"],1)
        self.assertNotIn("firstParserRejected",counts)
        self.first_http_status=200;self.first_wire_override="not permitted JSON\nsynthetic private"
        h,tx=self.transaction(2,final="synthetic ordinary question")
        _,r=await self.submit(h,tx)
        self.assertEqual(r["status"],"unknown");self.assertFalse(self.physical())
        counts=self.s._direct_owner_runtime.metrics.snapshot()["lanes"]["first"]["counts"]
        self.assertEqual(counts["http401"],1);self.assertEqual(counts["responseHeaders"],2)
        self.assertEqual(counts["firstParserRejected"],1)
        self.assertEqual(counts["firstHeaderFormat"],1)
        self.assertEqual(counts["exhausted"],0)
        self.first_wire_override=None
        h,tx=self.transaction(3,final="synthetic ordinary question")
        _,r=await self.submit(h,tx)
        self.assertEqual(r["route"],"A");await self.accept(h,tx,r)
        counts=self.s._direct_owner_runtime.metrics.snapshot()["lanes"]["first"]["counts"]
        self.assertEqual(counts["strictVerified"],1);self.assertEqual(counts["exhausted"],1)
        self.assertEqual(self.lanes,["first"]*3);self.assertFalse(self.physical())

    async def test_complete_c_object_without_final_newline_uses_same_strict_owner(self):
        self.first_wire_override=json.dumps(dict(v=2,route="C",target="new",relation="new",
            goal="synthetic goal",proposal=self.proposal))
        h,tx=self.transaction();_,r=await self.submit(h,tx)
        self.assertEqual(r["route"],"C")
        self.assertFalse(self.physical())
        await self.accept(h,tx,r);await self.finish()
        self.assertEqual(len(self.physical()),1)
        self.assertEqual(self.lanes,["first","verify"])
        self.assertEqual(self.states,["running","verified"])
        counts=self.s._direct_owner_runtime.metrics.snapshot()["lanes"]["first"]["counts"]
        self.assertEqual(counts["firstCObjectNoLF"],1)

    async def test_c_object_without_lf_cannot_execute_without_strict_sse_terminal(self):
        self.first_wire_override=json.dumps(dict(v=2,route="C",target="new",relation="new",
            goal="synthetic goal",proposal=self.proposal))
        self.first_complete=False
        h,tx=self.transaction();_,r=await self.submit(h,tx)
        self.assertEqual(r["status"],"unknown");self.assertFalse(self.physical())
        counts=self.s._direct_owner_runtime.metrics.snapshot()["lanes"]["first"]["counts"]
        self.assertEqual(counts["strictVerified"],0)
        self.assertNotIn("firstCObjectNoLF",counts)

    async def test_parser_stays_strict_and_distinguishes_bad_header_and_trailing_body(self):
        valid=dict(v=2,route="C",target="new",relation="new",goal="synthetic goal",proposal=self.proposal)
        variants=(
            ("{invalid JSON}\n","firstHeaderJSON"),
            (json.dumps({**valid,"v":1})+"\n","firstHeaderVersion"),
            (json.dumps({**valid,"target":"t1"})+"\n","firstHeaderTarget"),
            (json.dumps({**valid,"extra":True})+"\n","firstHeaderFields"),
            (json.dumps(valid)+"\n"+ "forbidden follow-up prose","firstHeaderOrBodyRejected"),
        )
        for seq,(wire,expected) in enumerate(variants,1):
            self.first_wire_override=wire
            h,tx=self.transaction(seq);_,r=await self.submit(h,tx)
            self.assertEqual(r["status"],"unknown")
            self.assertFalse(self.physical())
        counts=self.s._direct_owner_runtime.metrics.snapshot()["lanes"]["first"]["counts"]
        self.assertEqual(counts["firstParserRejected"],len(variants))
        for _,expected in variants[:-1]:self.assertEqual(counts[expected],1)
        self.assertEqual(counts.get("firstHeaderOrBodyRejected",0)+counts.get("firstBodyRejected",0),1)
        self.assertEqual(counts["strictVerified"],0)
        self.assertEqual(self.lanes,["first"]*len(variants))

    async def test_voice_and_keyboard_A_share_scope_without_native_input(self):
        for seq,source in enumerate(("voice","text"),1):
            h,tx=self.transaction(seq,source=source,allowed=frozenset(),final="synthetic ordinary question")
            _,r=await self.submit(h,tx);self.assertEqual(r["route"],"A")
            await self.accept(h,tx,r)
        self.assertEqual(self.lanes,["first","first"]);self.assertFalse(self.physical())

    async def test_missing_required_native_ack_clock_is_not_success_or_retried(self):
        self.omit_clock=True
        h,tx=self.transaction();_,r=await self.submit(h,tx)
        await self.accept(h,tx,r);await self.finish()
        self.assertEqual(len(self.physical()),1);self.assertNotIn("verified",self.states)
        self.assertNotIn("unexpected continuation",self.lanes)

    async def test_exact_stop_before_host_claim_never_allocates_task(self):
        h,tx=self.transaction();reserved,r=await self.submit(h,tx)
        self.assertEqual(r["route"],"C")
        accept=tx.accept(r,now_ns=0,current=lambda *_:True)
        await self.send(cancel_message(h,reserved))
        await self.event("retired")
        await self.send(accept)
        self.assertFalse(self.physical());self.assertIsNone(self.s.current)
        self.assertEqual(self.lanes,["first"])

    async def test_two_new_verified_keyboard_requests_each_have_one_exact_action(self):
        for seq,dy in enumerate((120,-120),1):
            self.states.clear()
            self.proposal=f"scroll 750 500 0 {dy}"
            h,tx=self.transaction(seq);_,r=await self.submit(h,tx)
            content=self.posts[-1]["messages"][-1]["content"]
            payload=json.loads(next(x["text"] for x in content if x["type"]=="text"))
            if seq==1:self.assertNotIn("prior_verified_scroll",payload)
            else:self.assertEqual(payload["prior_verified_scroll"],"down")
            self.assertEqual(r["route"],"C");await self.accept(h,tx,r);await self.finish()
            self.assertEqual(self.states,["running","verified"])
        self.assertEqual([c["line"] for c in self.physical()],
                         ["scroll 240 90 0 120","scroll 240 90 0 -120"])
        self.assertEqual(self.lanes,["first","verify","first","verify"])

    async def test_ordinary_burst_during_strict_verify_keeps_original_action_and_readback(self):
        # A 4fps real capture source may advance beyond the default 8
        # slots while the one independent cloud verifier is still reading.
        self.wait_verify=asyncio.Event()
        h,tx=self.transaction();_,r=await self.submit(h,tx);await self.accept(h,tx,r)
        await asyncio.wait_for(self.verify_started.wait(),1)
        original=self.s._kouwen_active_c_seed._action.frame
        readback=self.s._kouwen_active_c_seed._verify_frame
        for _ in range(9):await self.frame("yellow",self.at+.15)
        self.wait_verify.set();await self.finish()
        self.assertEqual(self.states,["running","verified"])
        self.assertIs(self.s.ring,self.initial_ring)
        self.assertEqual(self.s.ring._frames.maxlen,16)
        self.assertEqual(self.config.ring_size,8)
        self.assertTrue(any(f is original for f in self.s.ring.latest(16)))
        self.assertTrue(any(f is readback for f in self.s.ring.latest(16)))
        self.assertEqual(self.lanes,["first","verify"]);self.assertEqual(len(self.physical()),1)
        counts=self.s._direct_owner_runtime.metrics.snapshot()["lanes"]
        self.assertEqual(counts["verify"]["counts"]["effectModelVerified"],1)
        self.assertEqual(counts["native"]["counts"]["independentEffect"],1)

    async def test_verified_historical_action_pair_survives_rolling_eviction_only_for_original_C1(self):
        from computer_engine.runtime.verified_readback import PinnedActionEvidence,retained
        self.wait_verify=asyncio.Event()
        h,tx=self.transaction();_,r=await self.submit(h,tx);await self.accept(h,tx,r)
        await asyncio.wait_for(self.verify_started.wait(),1)
        seed=self.s._kouwen_active_c_seed;pin=seed._effect_pin
        source=seed._action.frame;after=seed._verify_frame
        self.assertIs(type(pin),PinnedActionEvidence)
        self.assertTrue(pin.source_valid(seed,source,seed._action.identity))
        after_id=pin.readback_identity(seed,after)
        self.assertIsNotNone(after_id);self.assertTrue(retained(self.s.ring,source));self.assertTrue(retained(self.s.ring,after))
        for _ in range(17):await self.frame("yellow",self.at+.15)
        self.assertFalse(retained(self.s.ring,source));self.assertFalse(retained(self.s.ring,after))
        self.assertTrue(pin.source_valid(seed,source,seed._action.identity))
        self.assertEqual(pin.readback_identity(seed,after),after_id)
        # No pin can revive the consumed original input lease or next frame.
        self.assertIsNone(seed.lease.original_for_owner())
        self.wait_verify.set();await self.finish()
        self.assertEqual(self.states,["running","verified"])
        self.assertEqual(self.lanes,["first","verify"]);self.assertEqual(len(self.physical()),1)
        self.assertIs(seed._proof.historical_pin,pin)
        self.assertIs(seed._proof.original,after);self.assertEqual(seed._proof.identity,after_id)
        self.assertIsNone(seed._effect_pin);self.assertFalse(pin.current(seed))
        latest=self.s._direct_owner_runtime.owner._kouwen_native_frame_factory.latest
        later=replace(seed.binding,request_id="f"*32,frame_identity=latest,
                      deadline_ns=time.monotonic_ns()+1_000_000_000)
        self.assertFalse(seed._proof.admits_frame(later,self.s.ring.newest(),self.s.ring))
        counts=self.s._direct_owner_runtime.metrics.snapshot()["lanes"]
        self.assertEqual(counts["verify"]["counts"]["strictVerified"],1)
        self.assertEqual(counts["verify"]["counts"]["effectModelVerified"],1)
        self.assertEqual(counts["verify"]["counts"]["effectHistoricalSourcePinned"],1)
        self.assertEqual(counts["verify"]["counts"]["effectHistoricalReadbackPinned"],1)
        self.assertEqual(counts["verify"]["counts"]["effectHistoricalSourceUsed"],1)
        self.assertEqual(counts["verify"]["counts"]["effectHistoricalReadbackUsed"],1)
        self.assertEqual(counts["native"]["counts"]["independentEffect"],1)

    async def test_pin_cannot_forge_source_evicted_before_original_physical_post(self):
        h,tx=self.transaction();_,r=await self.submit(h,tx)
        self.assertEqual(r["route"],"C")
        for _ in range(17):await self.frame("blue",self.at+.15)
        await self.send(tx.accept(r,now_ns=0,current=lambda *_:True))
        self.assertFalse(self.physical());self.assertIsNone(self.s.current)
        counts=self.s._direct_owner_runtime.metrics.snapshot()["lanes"]
        self.assertNotIn("effectHistoricalSourcePinned",counts["verify"]["counts"])

    async def test_pin_rejects_historical_source_mutation_despite_strict_model_verified(self):
        self.wait_verify=asyncio.Event()
        h,tx=self.transaction();_,r=await self.submit(h,tx);await self.accept(h,tx,r)
        await asyncio.wait_for(self.verify_started.wait(),1)
        seed=self.s._kouwen_active_c_seed;pin=seed._effect_pin;source=seed._action.frame
        for _ in range(17):await self.frame("yellow",self.at+.15)
        self.assertTrue(pin.source_valid(seed,source,seed._action.identity))
        source.jpeg=jpeg("red")
        self.assertFalse(pin.source_valid(seed,source,seed._action.identity))
        self.wait_verify.set();await self.finish()
        self.assertEqual(self.states,["running","unknown"])
        self.assertEqual(len(self.physical()),1)
        self.assertEqual(self.s._direct_owner_runtime.metrics.snapshot()["lanes"]["native"]["counts"]["independentEffect"],0)

    async def test_pin_rejects_historical_readback_clock_metadata_mutation(self):
        self.wait_verify=asyncio.Event()
        h,tx=self.transaction();_,r=await self.submit(h,tx);await self.accept(h,tx,r)
        await asyncio.wait_for(self.verify_started.wait(),1)
        seed=self.s._kouwen_active_c_seed;pin=seed._effect_pin;after=seed._verify_frame
        for _ in range(17):await self.frame("yellow",self.at+.15)
        self.assertIsNotNone(pin.readback_identity(seed,after))
        after.meta["captured"]+=.01
        self.assertIsNone(pin.readback_identity(seed,after))
        self.wait_verify.set();await self.finish()
        self.assertEqual(self.states,["running","unknown"])
        self.assertEqual(len(self.physical()),1)
        self.assertEqual(self.s._direct_owner_runtime.metrics.snapshot()["lanes"]["native"]["counts"]["independentEffect"],0)

    async def test_pin_rejects_current_native_clock_permission_loss(self):
        self.wait_verify=asyncio.Event()
        h,tx=self.transaction();_,r=await self.submit(h,tx);await self.accept(h,tx,r)
        await asyncio.wait_for(self.verify_started.wait(),1)
        seed=self.s._kouwen_active_c_seed;pin=seed._effect_pin
        for _ in range(17):await self.frame("yellow",self.at+.15)
        self.assertTrue(pin.current(seed))
        self.s.capabilities.remove(COMMAND_CLOCK_CAPABILITY)
        self.assertFalse(pin.current(seed))
        self.wait_verify.set();await self.finish()
        self.assertEqual(self.states,["running","unknown"])
        self.assertEqual(len(self.physical()),1)
        self.assertEqual(self.s._direct_owner_runtime.metrics.snapshot()["lanes"]["native"]["counts"]["independentEffect"],0)

    async def test_strict_sse_model_effect_unknown_has_separate_anonymous_reason(self):
        self.effect=UNKNOWN
        h,tx=self.transaction();_,r=await self.submit(h,tx);await self.accept(h,tx,r);await self.finish()
        self.assertEqual(self.states,["running","unknown"])
        counts=self.s._direct_owner_runtime.metrics.snapshot()["lanes"]
        self.assertEqual(counts["verify"]["counts"]["strictVerified"],1)
        self.assertEqual(counts["verify"]["counts"]["effectModelUnknown"],1)
        self.assertNotIn("effectModelVerified",counts["verify"]["counts"])
        self.assertEqual(counts["native"]["counts"]["independentEffect"],0)

    async def test_strict_sse_malformed_effect_reply_not_confused_with_model_unknown(self):
        self.verify_wire_override='{"answers":[]}'
        h,tx=self.transaction();_,r=await self.submit(h,tx);await self.accept(h,tx,r);await self.finish()
        self.assertEqual(self.states,["running","unknown"])
        counts=self.s._direct_owner_runtime.metrics.snapshot()["lanes"]
        self.assertEqual(counts["verify"]["counts"]["strictVerified"],1)
        self.assertEqual(counts["verify"]["counts"]["effectReplyMalformed"],1)
        self.assertNotIn("effectModelUnknown",counts["verify"]["counts"])
        self.assertEqual(counts["native"]["counts"]["independentEffect"],0)

    async def test_exact_stop_after_input_during_independent_effect(self):
        self.wait_verify=asyncio.Event()
        h,tx=self.transaction();_,r=await self.submit(h,tx);c=await self.accept(h,tx,r)
        await asyncio.wait_for(self.verify_started.wait(),1)
        native_id=c["native_ref"]["native_task_id"]
        seed=self.s._kouwen_active_c_seed;pin=seed._effect_pin
        for _ in range(17):await self.frame("yellow",self.at+.15)
        self.assertTrue(pin.current(seed))
        await self.s.receive(json.dumps({"type":"kouwen.speech.cancel","data":{"scope":"task","id":str(native_id)}}))
        self.assertFalse(pin.current(seed))
        self.wait_verify.set()
        if self.s.job is not None:
            try:await asyncio.wait_for(self.s.job,5)
            except asyncio.CancelledError:pass
        self.assertEqual(len(self.physical()),1);self.assertNotIn("verified",self.states)
        self.assertEqual(self.lanes,["first","verify"])
