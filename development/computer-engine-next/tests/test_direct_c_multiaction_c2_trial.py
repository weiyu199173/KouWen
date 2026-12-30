"""Actual C2 owner/Brain; offline synthetic native geometry, focus and HTTP only."""
import asyncio,json,time,unittest
from unittest.mock import patch
import httpx
from freefall.providers import _http
from tests.test_direct_owner_bootstrap_regression import CLOCK
from tests import test_direct_c_keyboard_scroll_trial as c1
from tests.test_direct_c_original_scheduler import sse
from computer_engine.runtime.chained_trial import C2_TRIAL,C2_FOCUS_CAPABILITY
from computer_engine.runtime.direct_first_provider import BASE_URL
from computer_engine.runtime.direct_action_effect import EFFECT_NAME,VERIFIED,UNKNOWN
from computer_engine.runtime.session import ComputerSession

class C2Trial(unittest.IsolatedAsyncioTestCase):
    fixture_witness_signature="f"*64
    fixture_trial=C2_TRIAL
    fixture_c2_state=True
    header=c1.C1Trial.header;event=c1.C1Trial.event;send=c1.C1Trial.send
    transaction=c1.C1Trial.transaction;submit=c1.C1Trial.submit;accept=c1.C1Trial.accept
    physical=c1.C1Trial.physical
    async def finish(self):
        await asyncio.wait_for(self.s.job,5)
        async with asyncio.timeout(1):
            while not any(x in ("verified","unknown","retired_unknown","stopped") for x in self.states):await asyncio.sleep(.001)

    async def asyncSetUp(self):
        create=ComputerSession.create
        async def actual_create(owner,data):
            return await create(owner,dict(data,capabilities=[*data.get("capabilities",[]),C2_FOCUS_CAPABILITY]))
        with patch.object(ComputerSession,"create",actual_create):
            await c1.C1Trial.asyncSetUp(self)
        self.omit_native_state=False
        self.s.state={};self.s.state_t=0.
        await self.native_state()
        self.proposal="click 500 500"
        self.plans=["scroll 750 500 0 120","click 750 500"]
        self.plan_count=0;self.verify_count=0;self.goal_check_count=0;self.desired=3
        self.goal_frames=[]
        self.refuse_effect_at=None;self.truncated=False;self.wait_at=None
        self.focus_fixture=False;self.focus_live=False;self.focus_navigation=True
        self.focus_token="d"*64;self.focus_rows=[]
        self.continuation_started=asyncio.Event();self.release_continuation=None
        self.before_continuation=None
        receive=self.s.receive;original_send=self.ws.send
        async def focus_capture(msg):
            if not isinstance(msg,bytes):
                m=json.loads(msg)
                if m.get("type")=="media.frame.meta" and self.focus_live:
                    d=m["data"];g=d["kouwen_geometry"]
                    d["kouwen_focus"]=dict(v=1,frame_seq=g["seq"],capture_epoch=g["capture_epoch"],
                        layout_revision=g["layout_revision"],target_signature=g["target_signature"],
                        clock_ref=g["clock_ref"],observed_mono_ns=time.monotonic_ns(),
                        token=self.focus_token,editable=True,navigation=self.focus_navigation,rect=[120,70,150,70])
                    self.focus_rows.append(d["kouwen_focus"]);msg=json.dumps(m)
            return await receive(msg)
        self.s.receive=focus_capture
        async def wire(raw):
            m=json.loads(raw);d=m["data"]
            if m["type"]=="computer.commands":
                for cmd in d["cmds"]:
                    if cmd["line"].startswith("click"):
                        self.focus_live=self.focus_fixture
                        self.frame_color="red" if not self.commands else "green"
                    if cmd["line"].startswith(("type","press")):
                        # Synthetic native endpoint must receive original exact sidecar.
                        if getattr(self,"fixture_scope_keyboard",False):
                            self.assertNotIn("kouwen_key_nav",cmd)
                            self.assertNotIn("kouwen_focus",cmd)
                            self.assertNotIn("kouwen_document_focus",cmd)
                        elif getattr(self,"fixture_key_nav",False) and cmd.get("kouwen_key_nav") is not None:
                            self.assertIn(cmd["kouwen_key_nav"],self.nav_rows)
                            self.assertNotIn("kouwen_focus",cmd)
                            self.assertNotIn("kouwen_document_focus",cmd)
                        elif getattr(self,"fixture_document",False):
                            self.assertIn(cmd.get("kouwen_document_focus"),self.document_rows)
                            self.assertNotIn("kouwen_focus",cmd)
                        else:self.assertIn(cmd.get("kouwen_focus"),self.focus_rows)
            await original_send(raw)
            if m["type"]=="computer.commands":
                for cmd in d["cmds"]:
                    if cmd["line"].startswith("type"):await self.frame("magenta",self.at+.15)
                    elif cmd["line"].startswith("press"):
                        self.focus_live=False
                        await self.frame("cyan",self.at+.15)
        self.ws.send=wire
        async def http(req):
            self.assertEqual(str(req.url),BASE_URL+"/chat/completions")
            body=json.loads(await req.aread())
            self.posts.append(body)
            content=body["messages"][-1]["content"]
            self.assertIsInstance(content,list)
            payload=next(x["text"] for x in content if x["type"]=="text")
            pics=[x for x in content if x["type"]=="image_url"]
            try:data=json.loads(payload)
            except ValueError:data=None
            complete=True
            from computer_engine.runtime.chained_trial import is_c3_trial
            c3=is_c3_trial(self.fixture_trial)
            if isinstance(data,dict) and "utterance" in data:
                self.lanes.append("first");self.assertEqual(len(pics),1)
                if data["utterance"]=="synthetic ordinary question":
                    text='{"v":2,"route":"A","disposition":"ready"}\nsynthetic answer'
                else:text=json.dumps(dict(v=2,route="C",target="new",relation="new",goal=data["utterance"],proposal=self.proposal))
                if self.first_wire_override is not None:text=self.first_wire_override
                if c3 and getattr(self,"dynamic_first_scene",False):
                    for n in range(getattr(self,"dynamic_first_frames",1)):
                        await self.frame("blue" if n%2 else "red",self.at+.15)
            elif isinstance(data,dict) and "questions" in data and c3:
                # Only independent whole-goal read of one actual current
                # frame in selected C3, never a per-action semantic check.
                self.lanes.append("goal_check");self.assertEqual(len(pics),1)
                self.goal_check_count+=1
                if getattr(self,"goal_feedback_candidate",None) is not None:self.assertIn(self.goal_feedback_candidate,payload)
                self.assertEqual([q["name"] for q in data["questions"]],["kouwen_c3_whole_goal"])
                self.assertNotIn("kouwen_action_effect",payload)
                self.assertTrue(self.s._kouwen_active_c_seed.action_ledger.ready)
                choice=("whole_goal_incomplete_or_unknown" if getattr(self,"goal_unknown",False) else
                        "whole_goal_not_complete" if getattr(self,"goal_incomplete",False)
                        else "whole_goal_established")
                text=json.dumps({"answers":[dict(name="kouwen_c3_whole_goal",type="choice",choice=choice)]})
            elif isinstance(data,dict) and "questions" in data:
                self.lanes.append("verify");self.assertEqual(len(pics),2)
                self.verify_count+=1;self.verify_started.set()
                self.assertEqual(self.verify_count,len(self.physical()))
                if self.wait_at==self.verify_count:await self.wait_verify.wait()
                rows=[]
                for q in data["questions"]:
                    row=dict(name=q["name"],type=q["type"])
                    if q["name"]==EFFECT_NAME:row["choice"]=UNKNOWN if self.refuse_effect_at==self.verify_count else VERIFIED
                    elif q["name"]=="kouwen_c3_whole_goal":
                        row["choice"]=("whole_goal_established" if self.verify_count>=self.desired and not getattr(self,"goal_unknown",False) else "whole_goal_incomplete_or_unknown")
                    else:row["probability"]=(.99 if self.verify_count>=self.desired else .05) if q["name"]=="step_done" else 0.
                    rows.append(row)
                text=json.dumps({"answers":rows})
            else:
                self.lanes.append("continue");self.assertEqual(len(pics),1)
                if c3:
                    from computer_engine.runtime.verified_readback import SettledFrameReadback
                    seed=self.s._kouwen_active_c_seed
                    self.assertIn(seed.binding.final_text,payload)
                    self.assertIs(type(seed._proof),SettledFrameReadback)
                    self.assertTrue(seed.action_ledger.ready)
                    self.assertEqual(seed.action_ledger.verified_effect_count,0)
                else:
                    self.assertIn("synthetic continuous operation",payload)
                    self.assertEqual(len(self.physical()),self.plan_count+1)
                self.continuation_started.set()
                if self.release_continuation is not None:await self.release_continuation.wait()
                if self.before_continuation is not None:await self.before_continuation()
                if c3 and len(self.physical())>=self.desired:
                    # A deliberate model goal_check requests a strictly newer
                    # actual original synthetic frame; no command is emitted.
                    value=dict(v=1,kind="goal_check")
                    if getattr(self,"goal_feedback_candidate",None) is not None:value["result_text"]=self.goal_feedback_candidate
                    if not getattr(self,"omit_goal_frame",False):
                        async def fresh_goal():
                            await asyncio.sleep(.15)
                            await self.frame("blue",self.at+.15)
                        self.goal_frames.append(asyncio.create_task(fresh_goal()))
                else:
                    value=self.plans[self.plan_count];self.plan_count+=1
                if c3 and type(value) is tuple and len(value)==2 and value[0]=="raw":
                    text=value[1]
                    # Only tests intentionally inject a new real synthetic observation
                    # for the no-input repair path.
                    async def fresh_repair():
                        await asyncio.sleep(.15)
                        await self.frame("blue",self.at+.15)
                    self.goal_frames.append(asyncio.create_task(fresh_repair()))
                elif c3:text=json.dumps(value if type(value) is dict else dict(v=1,kind="action",action=value))
                else:text=value
                complete=not self.truncated
            return httpx.Response(200,headers={"content-type":"text/event-stream"},content=sse(text,complete=complete))
        client=httpx.AsyncClient(transport=httpx.MockTransport(http));self.addAsyncCleanup(client.aclose)
        self.enterContext(patch.object(_http,"client",return_value=client))

    async def native_state(self):
        await self.s.receive(json.dumps(dict(type="client.state",id="fixture",session=self.s.id,ts=self.at,
            data={"held":[],"pointer":{"x":0.,"y":0.},"drive_consent":True})))

    async def start_c(self,source="voice",seq=1):
        h,tx=self.transaction(seq,source=source,final="synthetic continuous operation")
        _,r=await self.submit(h,tx);self.assertEqual(r["route"],"C");self.assertFalse(self.physical())
        return await self.accept(h,tx,r)

    def seed(self):
        return self.s.last_planned[1]._kouwen_session_seed

    def assert_verified_chain(self,expected):
        self.assertEqual([c["line"] for c in self.physical()],expected)
        n=len(expected);self.assertEqual(self.lanes,["first","verify"]+["continue","verify"]*(n-1))
        self.assertEqual(self.states,["running","verified"])
        seed=self.seed()
        self.assertTrue(seed.action_ledger.ready)
        self.assertEqual(seed._brain.cfg.max_turns,4)
        self.assertEqual(len(seed.action_ledger.actions),n)
        self.assertIsNone(seed._effect_pin)
        for a in seed.action_ledger.actions:
            self.assertIsNotNone(a.effect);self.assertGreater(a.effect.frame_seq,a.source.frame_seq)
            self.assertGreaterEqual(a.effect.captured_ns,a.native_clock.mono_ns)
        counts=self.s._direct_owner_runtime.metrics.snapshot()["lanes"]
        self.assertEqual([counts[k]["counts"]["postAttempt"] for k in ("first","continuation","verify")],[1,n-1,n])
        self.assertEqual(counts["native"]["counts"]["independentEffect"],n)
        self.assertEqual(counts["continuation"]["counts"]["c2PlanAdmitted"],n-1)
        labels={"click":"c2ClickVerified","scroll":"c2ScrollVerified","type":"c2TypeVerified","press":"c2ReturnVerified"}
        for verb,label in labels.items():
            k=sum(line.startswith(verb+" ") for line in expected)
            self.assertEqual(counts["native"]["counts"].get(label,0),k)
        self.assertIsNone(seed._c2_focus);self.assertIsNone(seed._c2_plan)

    async def test_one_voice_final_three_pointer_actions_same_real_brain(self):
        await self.start_c();await self.finish()
        self.assert_verified_chain(["click 160 90 left","scroll 240 90 0 120","click 240 90 left"])

    async def test_unknown_second_effect_stops_third(self):
        self.refuse_effect_at=2
        await self.start_c("text");await self.finish()
        self.assertEqual(len(self.physical()),2)
        self.assertEqual(self.lanes,["first","verify","continue","verify"])
        self.assertEqual(self.states,["running","retired_unknown"])
        self.assertFalse(self.seed().action_ledger.ready)
        counts=self.s._direct_owner_runtime.metrics.snapshot()["lanes"]["native"]["counts"]
        self.assertEqual(counts["c2ClickIntent"],1);self.assertEqual(counts["c2ScrollIntent"],1)
        self.assertEqual(counts["c2ClickVerified"],1);self.assertNotIn("c2ScrollVerified",counts)
        self.assertEqual(counts["taskRetiredUnknown"],1)


    async def test_retired_unknown_two_acknowledged_actions_then_fresh_explicit_request(self):
        self.refuse_effect_at=2
        first=await self.start_c("text");await self.finish()
        self.assertEqual(self.states,["running","retired_unknown"])
        old=self.seed();self.assertFalse(old.action_ledger.ready)
        self.assertEqual(len(self.physical()),2)
        self.assertIsNone(self.s._direct_owner_runtime.c1_verified_scroll)
        self.assertIsNone(self.s._direct_owner_runtime.executing)
        self.refuse_effect_at=None;self.desired=3;self.proposal="scroll 750 500 0 -120"
        h,tx=self.transaction(2,source="voice",final="synthetic continuous operation")
        _,r=await self.submit(h,tx)
        self.assertEqual(r["route"],"C");self.assertEqual(len(self.physical()),2)
        later=await self.accept(h,tx,r);await self.finish()
        async with asyncio.timeout(1):
            while len(self.states)<4:await asyncio.sleep(.001)
        self.assertNotEqual(first["native_ref"]["native_task_id"],later["native_ref"]["native_task_id"])
        self.assertEqual(len(self.physical()),3);self.assertIsNot(self.seed(),old)
        self.assertEqual(self.states,["running","retired_unknown","running","verified"])
        self.assertFalse(old.action_ledger.ready)


    async def test_exact_zero_post_retirement_allows_new_explicit_request(self):
        from computer_engine.runtime.session_seed import SessionSeed
        before=SessionSeed.before_post
        def change_target(seed,cmd,frame,item,owner):
            if seed._first_active:item["target"]={**item["target"],"x":item["target"]["x"]+1}
            return before(seed,cmd,frame,item,owner)
        with patch.object(SessionSeed,"before_post",change_target):
            await self.start_c();await self.finish()
        self.assertEqual(self.states,["running","retired_unknown"])
        old=self.seed();self.assertFalse(self.physical());self.assertFalse(old.action_ledger.actions)
        self.assertFalse(old._sent);self.assertIsNone(old._action)
        self.desired=1
        h,tx=self.transaction(2,source="text",final="synthetic continuous operation")
        _,r=await self.submit(h,tx);await self.accept(h,tx,r)
        await self.finish()
        async with asyncio.timeout(1):
            while len(self.states)<4:await asyncio.sleep(.001)
        self.assertEqual(self.states,["running","retired_unknown","running","verified"])
        self.assertEqual(len(self.physical()),1)


    async def test_initial_missing_native_state_is_not_empty(self):
        self.s.state={};self.s.state_t=0.
        h,tx=self.transaction(source="voice")
        _,r=await self.submit(h,tx)
        await self.send(tx.accept(r,now_ns=0,current=lambda *_:True))
        reply=await self.event("retired")
        from computer_engine.runtime.multi_target_wire import valid_reply_wire
        self.assertTrue(valid_reply_wire(reply))
        self.assertIsNone(tx.claim(reply,now_ns=0,current=lambda *_:True))
        self.assertFalse(self.physical())
        counts=self.s._direct_owner_runtime.metrics.snapshot()["lanes"]["native"]["counts"]
        self.assertEqual(counts["c2QuietNoHeldReport"],1)
        await self.native_state()
        self.desired=1
        await self.start_c(seq=2);await self.finish()
        self.assertEqual(self.states,["running","verified"])

    async def test_lost_or_stale_post_ack_state_is_technical_not_old_effect_authority(self):
        self.desired=1;self.refuse_effect_at=1
        self.omit_native_state=True
        await self.start_c();await self.finish()
        self.assertEqual(self.states,["running","unknown"])
        self.assertEqual(len(self.physical()),1)
        counts=self.s._direct_owner_runtime.metrics.snapshot()["lanes"]["native"]["counts"]
        self.assertEqual(counts["c2QuietStaleHeldReport"],1)
        h,tx=self.transaction(2,source="voice",final="synthetic continuous operation")
        _,r=await self.submit(h,tx)
        await self.send(tx.accept(r,now_ns=0,current=lambda *_:True))
        await self.event("retired")
        self.assertEqual(len(self.physical()),1)
        self.omit_native_state=False;await self.native_state()
        h,tx=self.transaction(3,source="text",final="synthetic continuous operation")
        self.refuse_effect_at=None
        _,r=await self.submit(h,tx);self.assertEqual(r["route"],"C")
        await self.accept(h,tx,r);await self.finish()
        async with asyncio.timeout(1):
            while len(self.states)<4:await asyncio.sleep(.001)
        self.assertEqual(self.states,["running","unknown","running","verified"])
        self.assertEqual(len(self.physical()),2)

    async def test_stop_after_acked_action_allows_new_explicit_task_without_effect(self):
        self.wait_at=1;self.wait_verify=asyncio.Event()
        r=await self.start_c();await asyncio.wait_for(self.verify_started.wait(),2)
        old=self.s.job
        await self.s.receive(json.dumps(dict(type="kouwen.speech.cancel",
            data=dict(scope="task",id=str(r["native_ref"]["native_task_id"])))))
        self.assertTrue(old.done());self.assertEqual(len(self.physical()),1)
        self.assertNotIn("retired_unknown",self.states)
        self.wait_at=None;self.desired=2;await self.frame("red",self.at+.15);await self.native_state()
        h,tx=self.transaction(2,source="voice",final="synthetic continuous operation")
        _,r=await self.submit(h,tx);self.assertEqual(r["route"],"C")
        await self.accept(h,tx,r);await self.finish()
        async with asyncio.timeout(1):
            while not "verified" in self.states:await asyncio.sleep(.001)
        self.assertEqual(len(self.physical()),2)


    async def test_late_exact_old_native_ack_cannot_claim_or_stop_new_explicit_task(self):
        from computer_engine.runtime.verified_readback import COMMAND_CLOCK_FIELD
        self.desired=1;self.refuse_effect_at=1
        old_claim=await self.start_c();await self.finish()
        self.assertEqual(self.states,["running","retired_unknown"])
        old=self.seed();previous=old.action_ledger.actions[0]
        self.wait_at=2;self.wait_verify=asyncio.Event();self.refuse_effect_at=None
        h,tx=self.transaction(2,source="text",final="synthetic continuous operation")
        _,r=await self.submit(h,tx);new_claim=await self.accept(h,tx,r)
        self.assertNotEqual(old_claim["native_ref"]["native_task_id"],new_claim["native_ref"]["native_task_id"])
        async with asyncio.timeout(2):
            while self.verify_count<2:await asyncio.sleep(.001)
        new=self.s._kouwen_active_c_seed;job=self.s.job
        # Exact duplicate old native response reaches original authenticated
        # ComputerSession method, not the fixture's command timestamp helper.
        await ComputerSession.receive(self.s,json.dumps(dict(type="computer.command.results",id="fixture",
            session=self.s.id,ts=self.at,data={"results":[{
                "cmd_id":previous.cmd_id,"ok":True,"at":previous.native_at,
                COMMAND_CLOCK_FIELD:{"clock_ref":previous.native_clock.clock_ref,"mono_ns":previous.native_clock.mono_ns}
            }]})))
        self.assertIs(self.s.job,job);self.assertIs(self.s._kouwen_active_c_seed,new)
        self.assertFalse(job.done());self.assertEqual(old.action_ledger.actions[0],previous)
        self.assertNotEqual(new.action_ledger.actions[0].cmd_id,previous.cmd_id)
        self.assertEqual(len(self.physical()),2)
        self.wait_verify.set();await self.finish()
        async with asyncio.timeout(1):
            while len(self.states)<4:await asyncio.sleep(.001)
        self.assertEqual(self.states,["running","retired_unknown","running","verified"])
        self.assertFalse(old.action_ledger.ready);self.assertTrue(new.action_ledger.ready)

    async def test_missing_native_clock_is_unknown_not_clean_retired(self):
        self.omit_clock=True
        await self.start_c();await self.finish()
        self.assertEqual(len(self.physical()),1)
        self.assertEqual(self.states,["running","unknown"])
        self.omit_clock=False;await self.native_state()
        h,tx=self.transaction(2,source="text",final="synthetic continuous operation")
        _,r=await self.submit(h,tx)
        await self.send(tx.accept(r,now_ns=0,current=lambda *_:True))
        await self.event("retired")
        self.assertEqual(len(self.physical()),1)
        counts=self.s._direct_owner_runtime.metrics.snapshot()["lanes"]["native"]["counts"]
        self.assertEqual(counts["c2QuietAckUnsettled"],2)

    async def test_c2_scroll_direction_verifier_and_only_verified_singleton_context(self):
        self.proposal="scroll 750 500 0 120";self.desired=1
        await self.start_c();await self.finish()
        self.assertEqual(self.states,["running","verified"])
        self.assertIn('"proposal":"scroll X Y 0 120"',self.posts[0]["messages"][0]["content"])
        counts=self.s._direct_owner_runtime.metrics.snapshot()["lanes"]["native"]["counts"]
        self.assertEqual(counts["c2ScrollIntent"],1);self.assertEqual(counts["c2ScrollVerified"],1)
        req=self.posts[-1]["messages"][-1]["content"]
        text=next(x["text"] for x in req if x["type"]=="text")
        self.assertIn("one vertical wheel notch down",text)
        self.assertIn("Judge whole-task completion separately",text)
        self.assertEqual(self.s._direct_owner_runtime.c1_verified_scroll[3],"down")
        h,tx=self.transaction(2,source="text",final="synthetic ordinary question")
        _,r=await self.submit(h,tx)
        content=self.posts[-1]["messages"][-1]["content"]
        payload=json.loads(next(x["text"] for x in content if x["type"]=="text"))
        self.assertEqual(payload["prior_verified_scroll"],"down")
        await self.accept(h,tx,r)
        self.assertEqual(len(self.physical()),1)

    async def test_two_lines_never_post_a_prefix(self):
        self.plans=["scroll 750 500 0 120\nclick 750 500"]
        await self.start_c();await self.finish()
        self.assertEqual(len(self.physical()),1)
        self.assertEqual(self.lanes,["first","verify","continue"])
        self.assertEqual(self.states,["running","retired_unknown"])

    async def test_truncated_continuation_never_posts_prefix(self):
        self.truncated=True
        await self.start_c();await self.finish()
        self.assertEqual(len(self.physical()),1)
        self.assertEqual(self.lanes,["first","verify","continue"])
        self.assertEqual(self.states,["running","retired_unknown"])

    async def test_stop_between_second_ack_and_effect(self):
        self.wait_at=2;self.wait_verify=asyncio.Event()
        r=await self.start_c();await asyncio.wait_for(self.verify_started.wait(),2)
        async with asyncio.timeout(2):
            while self.verify_count<2:await asyncio.sleep(.001)
        old=self.s.job
        await self.s.receive(json.dumps(dict(type="kouwen.speech.cancel",
            data=dict(scope="task",id=str(r["native_ref"]["native_task_id"])))))
        self.assertTrue(old.done());self.assertEqual(len(self.physical()),2)
        self.assertNotIn("verified",self.states);self.assertNotIn("retired_unknown",self.states);self.assertIsNone(self.s._direct_owner_runtime.executing)

    async def test_keyboard_requires_actual_attested_field(self):
        self.plans=["type synthetic"]
        await self.start_c();await self.finish()
        self.assertEqual(len(self.physical()),1)
        self.assertEqual(self.states,["running","retired_unknown"])
        counts=self.s._direct_owner_runtime.metrics.snapshot()["lanes"]["continuation"]["counts"]
        self.assertEqual(counts["c2FocusUnavailable"],1)

    async def test_synthetic_native_same_field_click_type_return(self):
        self.focus_fixture=True;self.plans=["type synthetic","press return"]
        await self.start_c();await self.finish()
        self.assert_verified_chain(["click 160 90 left","type synthetic","press return"])
        self.assertEqual(len([c for c in self.physical() if c.get("kouwen_focus") is not None]),2)

    async def test_missing_focus_protocol_rejects_c_before_provider(self):
        self.s.capabilities.remove(C2_FOCUS_CAPABILITY)
        h,_=self.transaction(source="voice")
        await self.send(h);await self.event("unavailable")
        self.assertFalse(self.posts);self.assertFalse(self.physical())

    async def test_navigation_false_denies_return_but_accepts_short_type(self):
        self.focus_fixture=True;self.focus_navigation=False;self.plans=["type synthetic","press return"]
        await self.start_c();await self.finish()
        self.assertEqual([c["line"] for c in self.physical()],["click 160 90 left","type synthetic"])
        self.assertEqual(self.states,["running","retired_unknown"])

    async def test_changed_live_focus_token_cannot_reuse_source_receipt(self):
        self.focus_fixture=True;self.plans=["type synthetic"]
        async def other_focus():
            self.focus_token="e"*64
            await self.frame("red",self.at+.15)
        self.before_continuation=other_focus
        await self.start_c();await self.finish()
        self.assertEqual(len(self.physical()),1)
        self.assertEqual(self.states,["running","retired_unknown"])

    async def test_disappeared_live_focus_cannot_reuse_source_receipt(self):
        self.focus_fixture=True;self.plans=["type synthetic"]
        async def other_focus():
            self.focus_live=False
            await self.frame("red",self.at+.15)
        self.before_continuation=other_focus
        await self.start_c();await self.finish()
        self.assertEqual(len(self.physical()),1)
        self.assertEqual(self.states,["running","retired_unknown"])

    async def test_original_known_risky_target_not_replaced_with_navigation_semantic(self):
        from freefall.safety.gate import SafetyGate
        assess=SafetyGate.assess
        async def original_target(gate,cmd,*args,**kw):
            # Synthetic native/AX conflicting existing target. No actual
            # check is mocked: the original assess reads it and denies.
            if cmd.verb=="press":kw["targets"]=[{"role":"button","title":"Send"}]
            return await assess(gate,cmd,*args,**kw)
        self.focus_fixture=True;self.plans=["type synthetic","press return"]
        with patch.object(SafetyGate,"assess",original_target):
            await self.start_c();await self.finish()
        self.assertEqual([c["line"] for c in self.physical()],["click 160 90 left","type synthetic"])
        self.assertNotIn("verified",self.states)

    async def test_first_keyboard_and_oversized_pointer_rejected_before_native(self):
        for i,line in enumerate(("press return","type synthetic","click 500 500 right","double 500 500","scroll 750 500 0 240"),1):
            self.proposal=line
            h,tx=self.transaction(i,source="voice")
            _,r=await self.submit(h,tx)
            self.assertEqual(r["status"],"blocked_visual")
            self.assertFalse(self.physical())

    async def test_actual_max_four_with_each_independent_effect_no_fifth(self):
        self.desired=5;self.plans=["scroll 750 500 0 120","click 750 500","scroll 750 500 0 -120","click 500 500"]
        await self.start_c();await self.finish()
        self.assertEqual(len(self.physical()),4)
        self.assertEqual(self.lanes,["first","verify"]+["continue","verify"]*3)
        self.assertEqual(self.states,["running","retired_unknown"])
        self.assertTrue(self.seed().action_ledger.ready)


    async def test_each_action_pin_survives_rollover_but_next_input_uses_fresh_ring(self):
        from computer_engine.runtime.verified_readback import retained
        self.wait_at=2;self.wait_verify=asyncio.Event()
        await self.start_c()
        async with asyncio.timeout(2):
            while self.verify_count<2:await asyncio.sleep(.001)
        seed=self.s._kouwen_active_c_seed
        source,readback=seed._action.frame,seed._verify_frame
        self.assertIsNotNone(seed._effect_pin);self.assertIsNotNone(readback)
        self.assertTrue(retained(self.s.ring,source));self.assertTrue(retained(self.s.ring,readback))
        for _ in range(17):await self.frame("yellow",self.at+.15)
        fresh=self.s.ring.newest()
        self.assertFalse(retained(self.s.ring,source));self.assertFalse(retained(self.s.ring,readback))
        self.wait_verify.set();await self.finish()
        self.assert_verified_chain(["click 160 90 left","scroll 240 90 0 120","click 240 90 left"])
        self.assertEqual(self.physical()[-1]["frame_seq"],fresh.seq)
        counts=self.s._direct_owner_runtime.metrics.snapshot()["lanes"]["verify"]["counts"]
        self.assertEqual(counts["effectHistoricalSourceUsed"],1);self.assertEqual(counts["effectHistoricalReadbackUsed"],1)

    async def test_original_wire_stale_focus_echo_not_admitted(self):
        from computer_engine.runtime.session_seed import SessionSeed
        original=SessionSeed.before_post
        def tamper(seed,cmd,frame,item,owner):
            if cmd.verb=="type":item["kouwen_focus"]={"token":"e"*64}
            return original(seed,cmd,frame,item,owner)
        self.focus_fixture=True;self.plans=["type synthetic"]
        with patch.object(SessionSeed,"before_post",tamper):
            await self.start_c();await self.finish()
        self.assertEqual(len(self.physical()),1);self.assertNotIn("verified",self.states)


class FocusReceipt(unittest.TestCase):
    def test_exact_current_native_metadata_only(self):
        from types import SimpleNamespace
        from computer_engine.runtime.native_frame_factory import parse_native_focus
        owner=SimpleNamespace(capabilities={C2_FOCUS_CAPABILITY})
        sig="f"*64
        g=dict(captured_mono_ns=1000,seq=4,capture_epoch=2,layout_revision=3,
            clock_ref=CLOCK,region=[0.,0.,320.,180.],source_kind="x11_sync",scope_kind="screen")
        w=dict(v=1,frame_seq=4,capture_epoch=2,layout_revision=3,target_signature=sig,
            clock_ref=CLOCK,observed_mono_ns=1020,token="d"*64,editable=True,navigation=True,rect=[120,70,150,70])
        parse=lambda raw:parse_native_focus(owner,{"kouwen_focus":raw},g,sig,1100)
        self.assertEqual(parse(w).wire(),w)
        for changed in (dict(frame_seq=3),dict(capture_epoch=1),dict(layout_revision=5),dict(observed_mono_ns=999),
                        dict(observed_mono_ns=1101),dict(target_signature="e"*64),dict(clock_ref="other"),
                        dict(rect=[300,0,30,20]),dict(editable=False),dict(navigation="yes"),dict(token="bad"),
                        dict(extra="not an original receipt")):
            with self.subTest(changed=list(changed)):
                with self.assertRaises(ValueError):parse(dict(w,**changed))
        owner.capabilities.clear()
        with self.assertRaises(ValueError):parse(w)
        self.assertIsNone(parse_native_focus(owner,{},g,sig,1100))


class C2TextBound(unittest.TestCase):
    def test_text_bound_matches_native_short_batch(self):
        from freefall.commands import Command
        from computer_engine.runtime.chained_trial import c2_command_allowed
        allowed=lambda value:c2_command_allowed(Command("type",{"text":value},"type fixture"))
        for text in ("a"*128,"中"*128,"😀"*128):self.assertTrue(allowed(text))
        for text in ("a"*129,"😀"*129,"a\n", "a\u2028", "a\u2029", " ", "", "\ud800"):
            self.assertFalse(allowed(text))
