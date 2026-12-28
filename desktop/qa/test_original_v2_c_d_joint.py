"""Original Host/SQLite + actual v2 selected target + original native owner.

The isolated prepared-source peer uses strict SSE MockTransport, fictional
screen/native input receipts, synthetic official-submit response and a test
scope approval. No real remote API, DSH Session, physical device or user data.
The independent D rows are the actual original durable delegation store.
"""
import asyncio,json,sqlite3,time
from hashlib import sha256
from unittest.mock import patch
from desktop.assistant import delegation
from desktop.assistant.official_first_dsh import OfficialDshConfiguration
from desktop.assistant.persistent_interaction_consent import InteractionReceiver
from desktop.qa import test_original_native_c_joint as joint_fixture
from computer_engine.runtime.verified_readback import COMMAND_CLOCK_FIELD
from tests.test_direct_owner_bootstrap_regression import CLOCK


class OriginalV2Joint(joint_fixture.JointNativeC):
    async def start_v2(self):
        dsh=InteractionReceiver("deepseek-official","https://api.deepseek.com/anthropic/v1/messages","c"*64)
        self.dcfg=OfficialDshConfiguration("fictional-workspace","/owner-selected/fictional",
            "agent-default","deepseek-official","deepseek-flash","off",dsh.configuration,dsh.endpoint)
        self.dsh_calls=[]
        cap=joint_fixture.NativeFirstCapability;app=joint_fixture.NativeFirstApplication
        def actual_cap(*args,**kwargs):
            return cap(*args,**kwargs,dsh_receiver=dsh,multi_target=True,context_allowed=True)
        def actual_app(*args,**kwargs):
            return app(*args,**kwargs,dsh_describe=lambda:self.dcfg,dsh_dispatch=self.dsh_dispatch)
        with patch.object(joint_fixture,"NativeFirstCapability",side_effect=actual_cap), \
                patch.object(joint_fixture,"NativeFirstApplication",side_effect=actual_app):
            await self.start_original(command_clock=True)
        self.acks={};receive=self.s.receive
        async def stamped(msg):
            if not isinstance(msg,bytes):
                e=json.loads(msg)
                if e.get("type")=="computer.command.results":
                    for row in e["data"]["results"]:
                        n=time.monotonic_ns();self.acks[row["cmd_id"]]=n
                        row[COMMAND_CLOCK_FIELD]=dict(clock_ref=CLOCK,mono_ns=n)
                    msg=json.dumps(e)
            return await receive(msg)
        self.s.receive=stamped

    async def dsh_dispatch(self,scope,goal,current,*,admit):
        # Actual exact original keyed delegation is written before this
        # synthetic official service message and consumed only once.
        self.assertTrue(current())
        t=delegation.native_owned(self.host.assistant,self.host.dsh_project,scope["taskId"])
        self.assertIsNotNone(t)
        self.assertTrue(delegation.current(self.host.assistant,t))
        self.assertEqual((t.task_id,t.revision),(scope["taskId"],scope["revision"]))
        with sqlite3.connect(self.host.assistant.path) as db:
            row=db.execute("SELECT task_id,revision,session_ref,request_id,goal_hash,state FROM dsh_official_first_submission WHERE task_id=? AND revision=?",
                (t.task_id,t.revision)).fetchone()
            self.assertEqual(row,(t.task_id,t.revision,scope["sessionId"],scope["requestId"],sha256(goal.encode()).hexdigest(),"reserved"))
        self.dsh_calls.append((dict(scope),goal))
        self.assertFalse(admit(dict(scope,revision=scope["revision"]+1)))
        self.assertTrue(admit(scope));self.assertFalse(admit(scope))
        proof={**{k:scope[k] for k in ("taskId","revision","requestId","goalHash")},
               "createdAt":12345,"messageId":"fictional-owned-"+scope["requestId"]}
        return {"status":"submitted","session_ref":scope["sessionId"],"proof":proof}

    def synthetic_first(self,data):
        text=data["utterance"];targets=json.loads(data["authorized_context"])["targets"]
        if text=="chat":return '{"v":2,"route":"A","disposition":"ready"}\nsynthetic answer'
        if text=="first":route,rel,act="C","new","click 500 500"
        elif text=="second C":route,rel,act="C","new","click 750 500"
        elif text=="change":
            self.revisions+=1;route,rel="C","revise"
            act="click 400 400" if self.revisions==1 else "click 750 500"
        elif text in ("external first","external second"):route,rel,act="D","new",None
        elif text=="revise external first":route,rel,act="D","revise",None
        else:self.fail("unexpected synthetic utterance")
        choices=[r for r in targets if [route,rel] in r["allowed"]]
        if text=="revise external first":choices=[r for r in choices if r.get("context")=="external first"]
        self.assertEqual(len(choices),1,(text,targets))
        result=dict(v=2,route=route,target=choices[0]["alias"],relation=rel,goal=text)
        if act is not None:result["proposal"]=act
        return json.dumps(result)+"\n"

    async def task_rows(self):
        async with asyncio.timeout(1):
            while len(self.dsh_calls)<1:await asyncio.sleep(.001)
        return delegation.native_owned_tasks(self.host.assistant,self.host.dsh_project)

    async def wait_c_state(self,ref,status):
        async with asyncio.timeout(1.5):
            while not any(r["requestId"]==ref.request_id and r["status"]==status
                          for r in self.app.view()["records"]):
                await asyncio.sleep(.001)

    async def test_v2_independent_C_A_D_and_real_retained_old_C_revision(self):
        await self.start_v2()
        self.assertEqual(await self.submit("external first"),"claimed")
        rows=await self.task_rows();self.assertEqual(len(rows),1)
        old_d=rows[0]
        self.assertEqual(await self.submit("first"),"claimed")
        await asyncio.wait_for(self.started.wait(),1)
        prior=self.app.native_c_prior();self.assertIsNotNone(prior)
        self.assertEqual(await self.submit("change"),"deferred")
        req=await asyncio.wait_for(self.releases.get(),1)
        self.assertEqual(await self.submit("chat"),"claimed")
        self.assertEqual(await self.submit("external second"),"claimed")
        self.assertEqual(len(self.dsh_calls),2)
        self.assertEqual(self.app.native_c_prior(),prior)
        # The ordinary A and second independent D cannot replace old D or C.
        rows=await self.task_rows();self.assertEqual(len(rows),2);self.assertIn(old_d,rows)
        self.assertEqual(await self.submit("revise external first"),"claimed")
        self.assertEqual(len(self.dsh_calls),3)
        self.assertEqual(self.dsh_calls[0][0]["taskId"],self.dsh_calls[-1][0]["taskId"])
        self.assertEqual(self.dsh_calls[-1][0]["revision"],2)
        self.assertEqual(self.dsh_calls[0][0]["sessionId"],self.dsh_calls[-1][0]["sessionId"])
        self.assertEqual(self.app.native_c_prior(),prior)
        await self.native_release(req)
        self.assertEqual((await asyncio.wait_for(self.finished.get(),2))[1],"claimed")
        latest=self.app.native_c_prior()
        await asyncio.wait_for(self.s.job,2)
        self.assertEqual((latest.task_id,latest.revision,latest.native_task_id),(prior.task_id,2,prior.native_task_id))
        await self.wait_c_state(latest,"computer_verified")
        changed=self.headers[2];fresh=self.headers[-1]
        self.assertFalse(any(["C","new"] in t["allowed"] for t in changed["targets"]))
        self.assertEqual(changed["utterance_id"],fresh["utterance_id"])
        self.assertEqual(changed["utterance_revision"],fresh["utterance_revision"])
        self.assertNotEqual(changed["request_id"],fresh["request_id"])
        self.assertNotEqual(changed["task_id"],fresh["task_id"])
        seed=self.s.last_planned[1]._kouwen_session_seed
        self.assertEqual((seed.binding.task_id,seed.binding.revision),(fresh["task_id"],1))
        self.assertEqual((seed.execution.task_id,seed.execution.revision),(prior.task_id,2))
        click=next(c for c in self.commands if c["line"].startswith("click"))
        self.assertEqual(click["line"],"click 240 90 left")
        self.assertEqual(len([c for c in self.commands if c["line"].startswith("click")]),1)
        self.assertEqual(seed._proof.ack_clock.mono_ns,self.acks[click["cmd_id"]])
        self.assertEqual(len(self.posts),8)
        self.assertTrue(all(h["v"]==2 for h in self.headers))
        self.assertIsNone(self.host._dsh_task) # no legacy fixed slot
        self.assertEqual(len(self.resumes),1)


    async def targeted_stop_pending(self,text):
        await self.start_v2()
        self.assertEqual(await self.submit("external first"),"claimed")
        row=(await self.task_rows())[0]
        self.assertEqual(await self.submit("first"),"claimed")
        await asyncio.wait_for(self.started.wait(),1)
        prior=self.app.native_c_prior()
        self.assertEqual(await self.submit("change"),"deferred")
        await asyncio.wait_for(self.releases.get(),1)
        sent=[]
        def native_stop(task_id,revision):
            self.assertEqual((task_id,revision),(prior.task_id,prior.revision))
            sent.append(asyncio.create_task(self.send_native("kouwen.speech.cancel",
                           dict(scope="task",id=str(prior.native_task_id)),self.at+.1)))
            return True
        self.app._stop_c=native_stop
        self.hold_final=True
        pending=asyncio.create_task(self.submit(text))
        self.addAsyncCleanup(self.settle_pending,pending)
        await asyncio.wait_for(self.held_final.wait(),1)
        self.assertTrue(self.host.native_first_stop(self.owner,prior.task_id,prior.revision+1))
        await asyncio.gather(*sent)
        self.release_final.set()
        status=await asyncio.wait_for(pending,1)
        self.assertEqual(len(sent),1)
        self.assertFalse(self.app.ingress._kept_c)
        self.assertFalse(self.commands);self.assertFalse(self.resumes)
        self.assertIn(row,await self.task_rows())
        self.assertEqual(len(self.posts),4)
        return status

    async def test_v2_exact_retained_C_stop_does_not_cancel_unclassified_A(self):
        self.assertEqual(await self.targeted_stop_pending("chat"),"claimed")
        # The independent keyed D task keeps the original foreground
        # projection; A's own first-turn card still gives the full answer.
        self.assertTrue(any(r.get("route")=="A" and r["status"]=="answer" and r["text"]=="synthetic answer"
                            for r in self.app.view()["records"]))

    async def test_v2_exact_retained_C_stop_does_not_cancel_independent_D(self):
        self.assertEqual(await self.targeted_stop_pending("external second"),"claimed")
        self.assertEqual(len(await self.task_rows()),2)

    async def test_v2_exact_retained_C_stop_rejects_only_a_late_old_C_claim(self):
        self.assertEqual(await self.targeted_stop_pending("change"),"retired")
        self.assertEqual(len(await self.task_rows()),1)

    async def settle_pending(self,task):
        self.release_final.set()
        await asyncio.gather(task,return_exceptions=True)


    async def test_verified_old_C_and_new_independent_C_both_available(self):
        await self.start_v2();self.hold_when="never"
        self.assertEqual(await self.submit("external first"),"claimed")
        d=(await self.task_rows())[0]
        self.assertEqual(await self.submit("first"),"claimed")
        prior=self.app.native_c_prior()
        await asyncio.wait_for(self.s.job,2)
        await self.wait_c_state(prior,"computer_verified")
        self.frame_color="yellow"
        self.assertEqual(await self.submit("second C"),"claimed")
        latest=self.app.native_c_prior()
        self.assertNotEqual((latest.task_id,latest.native_task_id),(prior.task_id,prior.native_task_id))
        self.assertEqual(latest.revision,1)
        await asyncio.wait_for(self.s.job,2)
        await self.wait_c_state(latest,"computer_verified")
        target_rows=self.headers[-1]["targets"]
        self.assertTrue(any(t["alias"]=="new" and ["C","new"] in t["allowed"] for t in target_rows))
        self.assertTrue(any(t["native_task_id"]==prior.native_task_id and ["C","revise"] in t["allowed"] for t in target_rows))
        self.assertEqual([r["line"] for r in self.commands if r["line"].startswith("click")],
                         ["click 160 90 left","click 240 90 left"])
        self.assertIn(d,await self.task_rows())
        self.assertEqual(len(self.posts),5)
        self.assertIsNone(self.host._dsh_task)


    async def test_unknown_old_C_does_not_open_new_C_candidate(self):
        await self.start_v2();self.hold_when="never";receive=self.s.receive
        async def refuse(msg):
            if not isinstance(msg,bytes):
                e=json.loads(msg)
                if e.get("type")=="computer.command.results":
                    for row in e["data"]["results"]:row["ok"]=False
                    msg=json.dumps(e)
            return await receive(msg)
        self.s.receive=refuse
        self.assertEqual(await self.submit("first"),"claimed")
        prior=self.app.native_c_prior()
        await asyncio.wait_for(self.s.job,2)
        await self.wait_c_state(prior,"computer_unknown")
        self.assertEqual(await self.submit("chat"),"claimed")
        targets=self.headers[-1]["targets"]
        self.assertFalse(any(["C","new"] in t["allowed"] for t in targets))
        self.assertTrue(any(t["native_task_id"]==prior.native_task_id and ["C","revise"] in t["allowed"] for t in targets))

# Reuse the physical-free setup helpers, not the parent's v1 tests.
for _name in dir(joint_fixture.JointNativeC):
    if _name.startswith("test_"):setattr(OriginalV2Joint,_name,None)
