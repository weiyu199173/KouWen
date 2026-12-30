"""Actual trusted native editor and sealed PCM final entry with fictional pipe.

The no-image model is the original DeepSeek provider with MockTransport.
The native peer and frames are synthetic typed events, never real input.
"""
import json,time,unittest
from unittest.mock import patch
import httpx
from freefall.providers import _http
from computer_engine.runtime.first_decision_ipc import digest
from computer_engine.runtime.direct_first_provider import ENDPOINT
from desktop.assistant.native_c_trial import C_TRIAL_GOAL_CONTINUOUS
from desktop.assistant.native_first_application import NativeFirstApplication
from desktop.qa import test_native_direct_asr_p0 as base
from desktop.qa import test_native_c3_goal_host as goal_fixture
GoalPeer=goal_fixture.GoalPeer
from desktop.qa.test_direct_native_launcher import Writer

class BlindPeer(GoalPeer):
    blind=False
    refuse_after_reserve=False
    block_plan=False
    def __init__(self,reader):
        super().__init__(reader);self.hold_retire_text=set();self.delayed_retired={}
    def write(self,raw):
        ctl=json.loads(raw)
        if ctl["kind"]=="input" and ctl["event"]["type"]=="first_decision":
            d=ctl["event"]["request"]
            if d["op"]=="reserve" and (self.blind or self.block_plan and "c3_intent_plan" in d["direct_grant"]):
                Writer.write(self,raw);self.headers[d["request_id"]]=d
                self._reply(dict(v=2,op="unavailable",request_id=d["request_id"],header_hash=digest(d),target_set_hash=d["target_set_hash"]))
                return
            if d["op"]=="accept" and self.app is not None:
                t=self.app.ingress._turns.get(d["request_id"])
                if t is not None and t.ticket.input.text in self.hold_retire_text:
                    from computer_engine.runtime import multi_target_wire as wire
                    Writer.write(self,raw);self.accepted.append(d)
                    self.delayed_retired[d["request_id"]]=wire.owner_reply(self.headers[d["request_id"]],self.reservations[d["request_id"]],"retired",local_only=True)
                    return
            if d["op"]=="request" and self.refuse_after_reserve:
                from computer_engine.runtime import multi_target_wire as wire
                Writer.write(self,raw);h=self.headers[d["request_id"]];r=self.reservations[d["request_id"]]
                self._reply(wire.owner_reply(h,r,"receipt",status="not_admitted",model_terminal=False));return
        super().write(raw)

class NoFrameHost(unittest.TestCase):
    c_trial=C_TRIAL_GOAL_CONTINUOUS
    capture_with_driver=True
    native_send=goal_fixture.GoalHost.native_send
    guide_review=goal_fixture.GoalHost.guide_review
    answered=goal_fixture.GoalHost.answered
    eventually=goal_fixture.GoalHost.eventually
    open_voice=goal_fixture.GoalHost.open_voice
    warm=goal_fixture.GoalHost.warm
    def setUp(self):
        self.enterContext(patch.object(base,"AOnlyWriter",BlindPeer))
        self.enterContext(patch("desktop.assistant.direct_native_launcher.NativeFirstApplication",side_effect=lambda *a,**k:NativeFirstApplication(*a,**dict(k,enable_intent_only=True))))
        base.StandaloneIntegration.setUp(self)
        self.h._measure_native_first=True
        self.warm();self.initial=len(self.writer.model_requests)
        self.calls=[];self.outputs={};self.payloads=[]
        async def respond(req):
            assert str(req.url)==ENDPOINT
            p=json.loads(await req.aread());assert "image_url" not in json.dumps(p)
            content=p["messages"][1]["content"]
            if type(content) is list:content=content[-1]["text"]
            payload=json.loads(content);self.payloads.append(payload)
            final=payload["utterance"];self.calls.append(final)
            raw=self.outputs[final]
            chunks=[{"object":"chat.completion.chunk","id":"fixture","model":"deepseek-flash","choices":[{"index":0,"delta":{"role":"assistant","content":raw},"finish_reason":None}]},
                    {"object":"chat.completion.chunk","id":"fixture","model":"deepseek-flash","choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}]
            return httpx.Response(200,headers={"content-type":"text/event-stream"},content="".join("data: "+json.dumps(x)+"\n\n" for x in chunks)+"data: [DONE]\n\n")
        self.client=httpx.AsyncClient(transport=httpx.MockTransport(respond))
        self.enterContext(patch.object(_http,"client",return_value=self.client))
        self.addCleanup(lambda:__import__('asyncio').run(self.client.aclose()))
    def frame(self,n=1):
        self.launcher.loop.call_soon_threadsafe(self.writer.push,dict(type="frame",sent=True,frame_seq=n))
    def test_native_claim_wait_and_new_voice_intent_use_one_pinned_cloud_path(self):
        from desktop.voice.test_continuous import Driver
        from desktop.assistant.direct_listening_asr import DirectListeningAsrAccess
        old="old C awaiting native receipt";question="question while old physical claim is pending"
        new="replace with independent goal";goal="Open calculator after pending physical claim"
        self.writer.plans[old]=("C","new","Old synthetic goal")
        self.writer.hold_claim_text.add(old)
        self.outputs[question]='{"v":2,"route":"A","disposition":"ready"}\nanswer while physical claim pending'
        self.outputs[new]=json.dumps(dict(v=2,route="C",target="new",relation="new",goal=goal))
        with patch.object(DirectListeningAsrAccess,"_exchange",autospec=True,side_effect=[old,question,new]):
            driver=Driver(self,ordered=True);src=self.open_voice(driver)
            driver.utterance(3700,voiced=10,quiet=33)
            rid=self.eventually(lambda:next(iter(self.writer.delayed_claims),None))
            self.eventually(lambda:self.app.ingress._claim_lane(self.app.ingress._turns[rid]))
            # The real native reader responds unavailable before POST while
            # its sole physical permit is held. Same pinned provider's
            # intent-only path sees the original new final, once.
            self.writer.blind=True
            driver.utterance(3700,voiced=10,quiet=33)
            self.eventually(lambda:any(r.get("status")=="answer" and r.get("text")=="answer while physical claim pending" for r in self.app.projection.conversation()),timeout=3)
            self.assertEqual(self.calls,[question]);self.eventually(lambda:rid not in self.app.ingress._turns)
            self.eventually(lambda:any(c["request_id"]==rid for c in self.writer.cancelled))
            self.launcher.loop.call_soon_threadsafe(self.writer._reply,self.writer.delayed_claims[rid])
            self.assertIsNone(self.app.native_c_prior())
            driver.utterance(3700,voiced=10,quiet=33)
            kept=self.eventually(lambda:self.app.ingress._intent_wait,timeout=3)
            self.assertEqual(kept.goal,goal);self.assertEqual(self.calls,[question,new])
            self.assertEqual(len(self.writer.model_requests),self.initial+1)
            self.assertTrue(self.consent.mute(self.owner));self.assertTrue(src.join(2))
            self.eventually(lambda:rid not in self.app.ingress._turns)
            self.assertIsNone(self.app.ingress._intent_wait)
            self.assertIsNone(self.app.native_c_prior())

    def test_confirmed_screen_answer_is_context_for_subsequent_voice_and_text(self):
        from desktop.voice.test_continuous import Driver
        from desktop.assistant.direct_listening_asr import DirectListeningAsrAccess
        first="synthetic arithmetic question";answer="synthetic answer fifteen"
        second="refer to previous answer and act";goal="Write synthetic answer fifteen on screen"
        self.writer.overlay_answers[first]=answer
        self.native_send(first)
        self.eventually(lambda:any(r.get("text")==answer for r in self.app.projection.conversation()))
        self.assertFalse(any(r.get("text")==answer for r in self.app.projection.view()))
        # No frame: same original text-only DeepSeek provider still gets the
        # exact previously published answer, not a guessed new intent.
        self.writer.blind=True;self.outputs[second]=json.dumps(dict(v=2,route="C",target="new",relation="new",goal=goal))
        with patch.object(DirectListeningAsrAccess,"_exchange",autospec=True,return_value=second):
            driver=Driver(self,ordered=True);src=self.open_voice(driver);driver.utterance(3700,voiced=10,quiet=33)
            k=self.eventually(lambda:self.app.ingress._intent_wait)
            self.assertEqual(k.goal,goal)
            history=json.loads(self.payloads[-1]["historical_context"])
            self.assertIn({"用户":first,"叩问已确认回答":answer},history)
            third="keyboard follow up";self.writer.blind=False
            self.native_send(third);self.eventually(lambda:self.answered(third))
            h=self.writer.headers[self.writer.model_requests[-1]["request_id"]]
            history=json.loads(h["direct_grant"]["c3_previous_context"])
            self.assertIn({"用户":first,"叩问已确认回答":answer},history)
            self.assertTrue(any(r.get("叩问曾确认目标（不等于完成）")==goal for r in history))
            self.assertIsNone(self.app.ingress._intent_wait)
            self.assertTrue(self.consent.mute(self.owner));self.assertTrue(src.join(2))

    def test_replied_text_only_answer_flows_to_visual_model_and_scope_fence(self):
        first="synthetic offline A";answer="confirmed offline answer"
        self.writer.blind=True;self.outputs[first]='{"v":2,"route":"A","disposition":"ready"}\n'+answer
        self.native_send(first)
        self.eventually(lambda:any(r.get("text")==answer for r in self.app.projection.conversation()))
        self.writer.blind=False;second="synthetic visual followup"
        self.native_send(second);self.eventually(lambda:self.answered(second))
        h=self.writer.headers[self.writer.model_requests[-1]["request_id"]]
        history=json.loads(h["direct_grant"]["c3_previous_context"])
        self.assertIn({"用户":first,"叩问已确认回答":answer},history)
        self.assertLessEqual(len(h["direct_grant"]["c3_previous_context"].encode()),4096)
        # This different local visual-session identity cannot receive old
        # private conversation, even with the same scope value.
        with self.h.lock,patch.object(self.h,"_visual_selection",object()):
            self.assertEqual(self.app.ingress._historical_context(self.app.selected()),("",None))

    def test_history_uses_actual_c_state_from_verified_projection(self):
        text="synthetic C goal";goal="perform one synthetic operation"
        self.writer.plans[text]=("C","new",goal)
        self.native_send(text);ref=self.eventually(lambda:self.app.native_c_prior())
        self.launcher.loop.call_soon_threadsafe(self.writer._reply,self.writer.state(ref.request_id,"verified"))
        self.eventually(lambda:any(r.get("requestId")==ref.request_id and r.get("status")=="computer_verified"
                                   for r in self.app.projection.conversation()))
        followup="synthetic question about C result"
        self.native_send(followup);self.eventually(lambda:self.answered(followup))
        h=self.writer.headers[self.writer.model_requests[-1]["request_id"]]
        history=json.loads(h["direct_grant"]["c3_previous_context"])
        self.assertIn({"用户":text,"叩问曾确认目标（不等于完成）":goal,"实际相关任务状态":"computer_verified"},history)

    def test_keyboard_answer_during_frame_outage(self):
        self.writer.blind=True;self.outputs["question"]='{"v":2,"route":"A","disposition":"ready"}\nreal text-only answer'
        self.native_send("question")
        self.eventually(lambda:any(r.get("status")=="answer" and r.get("text")=="real text-only answer" for r in self.app.projection.conversation()))
        self.assertEqual(self.calls,["question"]);self.assertEqual(len(self.writer.model_requests),self.initial)
        self.assertFalse(any(r.get("text")=="real text-only answer" for r in self.app.projection.view()))
        self.assertIsNone(self.app.native_c_prior())
    def test_voice_goal_waits_for_actual_frame_and_plans_once(self):
        from desktop.voice.test_continuous import Driver
        from desktop.assistant.direct_listening_asr import DirectListeningAsrAccess
        final="请打开计算器并计算七乘八";goal="Open calculator and compute 7 times 8"
        self.writer.blind=True;self.outputs[final]=json.dumps(dict(v=2,route="C",target="new",relation="new",goal=goal))
        with patch.object(DirectListeningAsrAccess,"_exchange",autospec=True,return_value=final):
            driver=Driver(self,ordered=True);src=self.open_voice(driver);driver.utterance(3700,voiced=10,quiet=33)
            k=self.eventually(lambda:self.app.ingress._intent_wait)
            self.assertEqual(k.goal,goal);self.assertEqual(self.calls,[final]);self.assertEqual(len(self.writer.model_requests),self.initial)
            self.assertIsNone(self.app.native_c_prior());self.assertEqual(len(self.writer.accepted),self.initial)
            self.frame(1) # stale/incorrect hint cannot grant input, actual owner still unavailable
            self.eventually(lambda:len(self.writer.headers)>=3)
            self.assertEqual(len(self.writer.model_requests),self.initial)
            self.writer.blind=False;self.writer.plans[goal]=("C","new",goal)
            self.frame(2)
            ref=self.eventually(lambda:self.app.native_c_prior())
            self.assertEqual(ref.task_id,k.decision.envelope.request.task_id)
            self.assertEqual(self.writer.model_requests[-1]["text"],goal)
            self.assertEqual(self.writer.headers[ref.request_id]["direct_grant"]["c3_intent_plan"],"new")
            self.assertEqual(self.calls,[final]);self.assertEqual(len(self.writer.model_requests),self.initial+1)
            snapshot=self.app.ingress.performance_snapshot()
            counts=snapshot["sources"]["voice"]["counts"]
            self.assertEqual(counts["intentGeneration"],1)
            self.assertEqual(counts["textOnlyC"],1)
            self.assertEqual(counts["scheduledC"],0)
            visual=snapshot["visualPlans"]["voice"]["counts"]
            self.assertEqual(visual["unavailable"],1)
            self.assertEqual(visual["submitted"],1)
            self.assertEqual(visual["scheduledC"],1)
            for private in (final,goal,ref.request_id,ref.task_id):
                self.assertNotIn(private,json.dumps(snapshot,ensure_ascii=False))
            self.frame(3);time.sleep(.1);self.assertEqual(len(self.writer.model_requests),self.initial+1)
            self.assertTrue(self.consent.mute(self.owner));self.assertTrue(src.join(2))
    def test_exact_unsent_refusal_after_reserve_allows_text_intent(self):
        self.writer.refuse_after_reserve=True;self.outputs["question after reserve"]='{"v":2,"route":"A","disposition":"ready"}\nno image answer'
        self.native_send("question after reserve")
        self.eventually(lambda:any(r.get("status")=="answer" and r.get("text")=="no image answer" for r in self.app.projection.conversation()))
        self.assertEqual(self.calls,["question after reserve"]);self.assertEqual(len(self.writer.model_requests),self.initial)

    def test_new_model_goal_supersedes_waiting_goal_without_replaying_old(self):
        self.writer.blind=True
        for final,goal in (("first goal","old retained goal"),("changed goal","latest retained goal")):
            self.outputs[final]=json.dumps(dict(v=2,route="C",target="new",relation="new",goal=goal))
            self.native_send(final);self.eventually(lambda:self.app.ingress._intent_wait is not None and self.app.ingress._intent_wait.goal==goal)
        self.assertEqual(self.calls,["first goal","changed goal"])
        self.assertEqual(len(self.writer.model_requests),self.initial)
        self.writer.blind=False;self.writer.plans["latest retained goal"]=("C","new","latest retained goal")
        self.frame(1);self.eventually(lambda:self.app.native_c_prior())
        self.assertEqual(self.writer.model_requests[-1]["text"],"latest retained goal")
        self.assertEqual(len(self.writer.model_requests),self.initial+1)
        self.assertFalse(any(x["text"]=="old retained goal" for x in self.writer.model_requests))
    def test_mute_retires_waiting_intent_before_later_frame(self):
        from desktop.voice.test_continuous import Driver
        from desktop.assistant.direct_listening_asr import DirectListeningAsrAccess
        final="synthetic voice goal";goal="synthetic retained model goal"
        self.writer.blind=True;self.outputs[final]=json.dumps(dict(v=2,route="C",target="new",relation="new",goal=goal))
        with patch.object(DirectListeningAsrAccess,"_exchange",autospec=True,return_value=final):
            driver=Driver(self,ordered=True);src=self.open_voice(driver);driver.utterance(3700,voiced=10,quiet=33)
            self.eventually(lambda:self.app.ingress._intent_wait is not None)
            self.assertTrue(self.consent.mute(self.owner));self.assertTrue(src.join(2))
            self.eventually(lambda:self.app.ingress._intent_wait is None)
            self.writer.blind=False;self.writer.plans[goal]=("C","new",goal)
            self.frame(1);time.sleep(.15)
            self.assertEqual(self.calls,[final]);self.assertEqual(len(self.writer.model_requests),self.initial)
            self.assertIsNone(self.app.native_c_prior())

    def test_visual_local_retired_retains_goal_until_actual_native_ready(self):
        final="original user final";goal="strict retained model goal"
        self.writer.plans[final]=("C","new",goal)
        self.writer.technical_c=True;self.writer.block_plan=True
        self.native_send(final)
        k=self.eventually(lambda:self.app.ingress._intent_wait)
        self.assertEqual(k.goal,goal);task_id=k.decision.envelope.request.task_id
        self.assertEqual(len(self.writer.model_requests),self.initial+1)
        self.assertIsNone(self.app.native_c_prior());self.assertFalse(self.calls)
        for n in range(1,4):self.frame(n);time.sleep(.06)
        self.assertIs(self.app.ingress._intent_wait,k)
        self.assertEqual(len(self.writer.model_requests),self.initial+1) # local probes only
        self.writer.technical_c=False;self.writer.block_plan=False
        self.writer.plans[goal]=("C","new",goal);self.frame(5)
        ref=self.eventually(lambda:self.app.native_c_prior())
        self.assertEqual(ref.task_id,task_id)
        self.assertEqual(self.writer.model_requests[-1]["text"],goal)
        self.assertEqual(self.writer.headers[ref.request_id]["direct_grant"]["c3_intent_plan"],"new")
        self.assertEqual([v["text"] for v in self.writer.model_requests].count(final),1)
        self.assertEqual([v["text"] for v in self.writer.model_requests].count(goal),1)
        self.assertIsNone(self.app.ingress._intent_wait)

    def test_invalid_unclaimed_fresh_plan_retains_same_selected_goal(self):
        final="original sealed operation";goal="model selected retained operation"
        self.writer.plans[final]=("C","new",goal)
        self.writer.technical_c=True;self.writer.block_plan=True
        self.native_send(final)
        k=self.eventually(lambda:self.app.ingress._intent_wait)
        self.assertEqual(k.goal,goal)
        task_id=k.decision.envelope.request.task_id
        # Native readiness is now positive in this fixture, but the next
        # visual model returns A instead of the authorized C-only plan.
        self.writer.technical_c=False;self.writer.block_plan=False
        self.frame(1)
        self.eventually(lambda:any(m["text"]==goal for m in self.writer.model_requests))
        self.eventually(lambda:self.app.ingress._intent_wait is k and k.rejected_plans>=1)
        self.assertIsNone(self.app.native_c_prior())
        self.assertEqual([m["text"] for m in self.writer.model_requests].count(final),1)
        # A later fresh observation can plan the same goal, not re-submit
        # or classify the original request.
        self.writer.plans[goal]=("C","new",goal)
        self.eventually(lambda:self.app.ingress._now()>=k.next_probe_ns,timeout=4)
        self.frame(2)
        r=self.eventually(lambda:self.app.native_c_prior(),timeout=4)
        self.assertEqual(r.task_id,task_id)
        self.assertEqual([m["text"] for m in self.writer.model_requests].count(final),1)
        self.assertIsNone(self.app.ingress._intent_wait)

    def test_late_exact_retired_old_visual_cannot_overwrite_new_model_choice(self):
        old="old command delayed receipt";new="new command exact decline"
        self.writer.plans[old]=("C","new","old selected goal")
        self.writer.hold_retire_text.add(old);self.writer.block_plan=True
        self.native_send(old)
        rid=self.eventually(lambda:next(iter(self.writer.delayed_retired),None))
        self.eventually(lambda:self.app.ingress._claim_lane(self.app.ingress._turns[rid]))
        self.writer.plans[new]=("C","new","new selected goal");self.writer.technical_c=True
        self.native_send(new)
        k=self.eventually(lambda:self.app.ingress._intent_wait if self.app.ingress._intent_wait is not None and self.app.ingress._intent_wait.goal=="new selected goal" else None)
        self.launcher.loop.call_soon_threadsafe(self.writer._reply,self.writer.delayed_retired[rid])
        self.eventually(lambda:rid not in self.app.ingress._turns)
        self.assertIs(self.app.ingress._intent_wait,k)
        self.writer.technical_c=False;self.writer.block_plan=False;self.writer.plans[k.goal]=("C","new",k.goal);self.frame(3)
        ref=self.eventually(lambda:self.app.native_c_prior())
        self.assertEqual(ref.task_id,k.decision.envelope.request.task_id)
        self.assertFalse(any(r["text"]=="old selected goal" for r in self.writer.model_requests))

    def test_second_final_before_old_model_reply_posts_independently_and_late_C_no_claim(self):
        old="first held user command";new="second current question"
        self.writer.plans[old]=("C","new","old unclaimed model goal")
        self.writer.held_text.add(old)
        self.native_send(old)
        self.eventually(lambda:self.writer.pending is not None)
        old_packet=self.writer.pending;rid=old_packet["request_id"]
        old_generation=self.writer.headers[rid]["direct_grant"]["c3_intent_generation"]
        self.native_send(new)
        self.eventually(lambda:self.answered(new),timeout=3)
        self.assertEqual([x["text"] for x in self.writer.model_requests].count(old),1)
        self.assertEqual([x["text"] for x in self.writer.model_requests].count(new),1)
        h=list(self.writer.headers.values())[-1]
        self.assertEqual(h["direct_grant"]["c3_intent_generation"],old_generation+1)
        self.assertIn(old,h["direct_grant"]["c3_previous_context"])
        self.launcher.loop.call_soon_threadsafe(self.writer._reply,old_packet);time.sleep(.10)
        self.assertFalse(any(x["request_id"]==rid for x in self.writer.accepted));self.assertIsNone(self.app.native_c_prior())
        counts=self.app.ingress.performance_snapshot()["sources"]["text"]["counts"]
        self.assertEqual(counts["intentGeneration"],3)  # includes warm-up
        self.assertEqual(counts["turnSuperseded"],1)
        self.assertIsNone(self.app.ingress._intent_wait)

    def test_second_A_does_not_restore_older_retained_native_goal_after_release(self):
        final="first command";goal="old retained model goal"
        self.writer.plans[final]=("C","new",goal);self.writer.technical_c=True;self.writer.block_plan=True
        self.native_send(final)
        k=self.eventually(lambda:self.app.ingress._intent_wait)
        self.native_send("ordinary second question")
        self.eventually(lambda:self.answered("ordinary second question"))
        self.assertIsNone(self.app.ingress._intent_wait)
        self.writer.technical_c=False;self.writer.block_plan=False;self.writer.plans[goal]=("C","new",goal)
        self.frame(1);time.sleep(.15)
        self.assertIsNone(self.app.native_c_prior());self.assertFalse(any(r["text"]==goal for r in self.writer.model_requests))
        self.assertEqual([r["text"] for r in self.writer.model_requests].count(final),1)
        # Fresh explicitly selected goal can execute; internal planning does
        # not move the external intent highwater.
        self.writer.plans["third independent request"]=("C","new","fresh third goal")
        self.native_send("third independent request");ref=self.eventually(lambda:self.app.native_c_prior())
        self.assertNotEqual(ref.task_id,k.logical_task_id)
        self.assertEqual(self.writer.headers[ref.request_id]["direct_grant"]["c3_intent_generation"],k.original.input.intent_generation+2)

    def test_exact_stop_withdraws_offline_goal_before_first_visual_reserve(self):
        final="synthetic keyboard final"
        goal="synthetic retained objective"
        self.writer.blind=True
        self.outputs[final]=json.dumps(dict(v=2,route="C",target="new",relation="new",goal=goal))
        self.native_send(final)
        kept=self.eventually(lambda:self.app.ingress._intent_wait)
        self.eventually(lambda:not self.app.ingress._turns)
        target=kept.decision.envelope.target(kept.decision.alias)
        self.assertFalse(self.app.stop_task(target.task_id,target.revision+1))
        self.assertIs(self.app.ingress._intent_wait,kept)
        actions=self.h.native_first_user_actions()
        choices=actions["stop_choices"]()
        self.assertEqual([(x.task_id,x.revision) for x in choices],[(target.task_id,target.revision)])
        from dataclasses import replace
        self.assertFalse(actions["stop_choice"](replace(choices[0],intent_request_id="stale")))
        self.assertIs(self.app.ingress._intent_wait,kept)
        self.assertEqual(actions["stop_choice"](choices[0]),"pending_requested")
        self.assertFalse(actions["stop_choice"](choices[0]))
        self.assertIsNone(self.app.ingress._intent_wait)
        self.assertEqual(self.app.projection._items[kept.original.binding.request_id]["status"],"computer_update_stopped")
        self.writer.blind=False
        self.frame(2)
        self.eventually(lambda:self.app.ingress._intent_frame_cue)
        self.assertEqual(self.calls,[final])
        self.assertEqual(len(self.writer.model_requests),self.initial)
        self.assertIsNone(self.app.native_c_prior())

    def test_owner_loss_during_visual_planning_preserves_goal_without_old_accept(self):
        from desktop.voice.test_continuous import Driver
        from desktop.assistant.direct_listening_asr import DirectListeningAsrAccess
        final="synthetic voice final"
        goal="independent synthetic objective"
        self.writer.blind=True
        self.outputs[final]=json.dumps(dict(v=2,route="C",target="new",relation="new",goal=goal))
        with patch.object(DirectListeningAsrAccess,"_exchange",autospec=True,return_value=final):
            driver=Driver(self,ordered=True)
            src=self.open_voice(driver)
            driver.utterance(3700,voiced=10,quiet=33)
            plan=self.eventually(lambda:self.app.ingress._intent_wait)
            self.writer.blind=False
            self.writer.held_text.add(goal)
            self.writer.plans[goal]=("C","new",goal)
            self.frame()
            pending=self.eventually(lambda:self.writer.pending)
            self.launcher.loop.call_soon_threadsafe(self.writer.reader.feed_eof)
            self.eventually(lambda:len(self.processes)==2 and not self.app.ingress._physical_detached)
            self.eventually(lambda:pending["request_id"] not in self.app.ingress._turns)
            self.assertIs(self.app.ingress._intent_wait,plan)
            self.assertFalse(any(x["request_id"]==pending["request_id"] for x in self.writer.accepted))
            peer=self.processes[1].writer
            peer.app=self.app
            peer.plans[goal]=("C","new",goal)
            self.launcher.loop.call_soon_threadsafe(peer.push,dict(type="frame",sent=True,frame_seq=1))
            ref=self.eventually(lambda:self.app.native_c_prior())
            self.assertEqual(ref.task_id,plan.logical_task_id)
            self.assertEqual(ref.owner_generation,self.app.generation)
            self.assertEqual([x["text"] for x in peer.model_requests],[goal])
            self.assertEqual(self.calls,[final])
            self.assertTrue(self.consent.mute(self.owner))
            self.assertTrue(src.join(2))

    def test_detached_unknown_release_stop_updates_same_logical_conversation(self):
        from desktop.voice.test_continuous import Driver
        driver=Driver(self,ordered=True);src=self.open_voice(driver)
        self.processes[0].exit_code=1
        self.launcher.loop.call_soon_threadsafe(self.writer.reader.feed_eof)
        self.eventually(lambda:self.app.ingress._physical_detached and self.consent._owner_release_unknown)
        text="synthetic detached keyboard retained goal"
        self.outputs[text]=json.dumps(dict(v=2,route="C",target="new",relation="new",goal="independent synthetic objective"))
        self.native_send(text)
        plan=self.eventually(lambda:self.app.ingress._intent_wait)
        self.eventually(lambda:not self.app.ingress._turns)
        target=plan.decision.envelope.target(plan.decision.alias)
        actions=self.h.native_first_user_actions()
        choices=actions["stop_choices"]()
        choice=next(x for x in choices if x.intent_request_id==plan.original.binding.request_id)
        self.assertEqual((choice.task_id,choice.revision),(target.task_id,target.revision))
        self.assertEqual(actions["stop_choice"](choice),"pending_requested")
        self.assertIsNone(self.app.ingress._intent_wait)
        rid=plan.original.binding.request_id
        self.assertEqual(self.app.projection._items[rid]["status"],"computer_update_stopped")
        self.assertEqual(self.app.projection._conversation[rid]["status"],"computer_update_stopped")
        self.assertFalse(actions["stop_choice"](choice))
        self.assertIsNotNone(self.consent._owner_release_unknown)
        self.assertEqual(len(self.processes),1)
        self.assertEqual(self.calls,[text]);self.assertIsNone(self.app.native_c_prior())
        self.assertTrue(self.consent.revoke(self.owner));self.assertTrue(src.join(2))

    def test_keyboard_while_release_unknown_reaches_only_authorized_text_provider(self):
        from desktop.voice.test_continuous import Driver
        driver=Driver(self,ordered=True)
        src=self.open_voice(driver)
        self.processes[0].exit_code=1
        self.launcher.loop.call_soon_threadsafe(self.writer.reader.feed_eof)
        self.eventually(lambda:self.app.ingress._physical_detached and self.consent._owner_release_unknown)
        final="synthetic offline keyboard"
        self.outputs[final]=json.dumps(dict(v=2,route="C",target="new",relation="new",goal="pending objective"))
        self.native_send(final)
        plan=self.eventually(lambda:self.app.ingress._intent_wait)
        self.assertEqual(plan.original.input.source,"text")
        self.assertTrue(plan.original.input.offline_intent)
        self.assertEqual(self.calls,[final])
        self.assertEqual(len(self.processes),1)
        self.assertIsNone(self.app.native_c_prior())
        self.assertEqual(len(self.writer.model_requests),self.initial)
        self.assertTrue(self.consent.revoke(self.owner))
        self.assertTrue(src.join(2))
        self.assertFalse(self.consent.enable(self.owner))
        self.assertEqual(len(self.processes),1)
