"""Actual Host/private grant/SQLite delegation with synthetic paired receipts.

No physical microphone/screen/input, actual provider, official AppImage or
DSH Session. The paired fake explicitly supplies and consumes the same
reservation contract; its receipt is never evidence of an external task.
"""
import asyncio,json,sqlite3,unittest
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from desktop.assistant import Assistant,delegation
from desktop.assistant.official_desktop_link import OfficialDesktopLink,_json,_mac
from desktop.assistant.persistent_interaction_consent import InteractionReceiver
from desktop.assistant.official_first_dsh import OfficialDshConfiguration
from desktop.assistant.native_first_application import NativeFirstApplication,NativeFirstCapability
from desktop.qa.native_official_companion_text import CompanionHost
from desktop.qa.test_first_decision_host import Writer
from computer_engine.runtime.first_decision_ipc import digest
from computer_engine.runtime.native_control import NativePipeOwner
from computer_engine.runtime.c_scheduler import NativeCTaskRef

class NativeFirstApplicationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp=self.enterContext(TemporaryDirectory())
        self.root=Path(self.tmp);pair=self.root/"pair";pair.mkdir(mode=0o700)
        self.link=OfficialDesktopLink(pair,"a"*64,object(),listening_native=True)
        self.host=CompanionHost(Assistant(self.root/"profile.sqlite3"),dsh=self.link,dsh_text_only=True)
        audio=InteractionReceiver("deepseek-official","https://api.deepseek.com/v1/tools/asr","a"*64)
        model=InteractionReceiver("deepseek-direct","https://api.deepseek.com/chat/completions","b"*64)
        dsh=InteractionReceiver("deepseek-official","https://api.deepseek.com/anthropic/v1/messages","c"*64)
        status=pair/"native-listening-provider-status.json"
        status.write_bytes(_json(dict(kind="native-listening-provider-status",ready=True,recipient=audio.value(),
            proof=_mac(self.link.secret,["kouwen-native-listening-provider-status-v2",True,
                audio.provider,audio.endpoint,audio.configuration]))));status.chmod(0o600)
        self.cap=NativeFirstCapability(object(),1,model,"deepseek:deepseek-flash",
                     "selected-display","selected-display",True,512,dsh_receiver=dsh)
        self.config=OfficialDshConfiguration("fictional-workspace","/owner-selected/fictional",
                         "agent-default","deepseek-official","deepseek-flash","off",dsh.configuration,dsh.endpoint)
        self.reader=asyncio.StreamReader();self.writer=Writer();self.pipe=NativePipeOwner(self.reader,self.writer)
        await self.pipe.start(brain_url="ws://127.0.0.1:8765/v1/session",mode="dry-run")
        await self.writer.items.get();self.feed({"type":"ready","session":"fixture-original-owner"});await self.pipe.poll()
        self.authorized=[];self.finished=[];self.requests=[];self.scopes={};self.model_results={}
        self.hints=[];self.dsh_calls=[];self.closed=[];self.dsh_mode="submitted"
        self.stall=set();self.held={};self.defer_once=set();self.reobserve={};self.v2_target_ids={};self.v2_reserves={};self.v2_receipts={}
        async def close_owner():
            self.closed.append(True);return True
        self.app=NativeFirstApplication(self.host,self.link,pipe=self.pipe,loop=asyncio.get_running_loop(),
          owner_generation=1,clock_ref="local-test",ttl_ns=2_000_000_000,
          capability=lambda:self.cap,capability_current=lambda c:c is self.cap,
          os_permission=lambda _:True,authorize_owner=self.authorize,
          claimed_c_current=lambda t,prior:any(x[0] is t and x[3] is prior for x in self.authorized),
          retire_input=lambda sel,reason:self.finished.append((sel,reason)),stop_c=lambda *_:False,
          close_owner=close_owner,dsh_describe=lambda:self.config,dsh_dispatch=self.dsh_dispatch)
        self.assertTrue(self.host.bind_native_first_application(self.app))
        self.consent=self.host._interaction_consent;self.owner=self.consent._owner
        # Original durable review/activation; substitute ONLY actual capture
        # start with a software no-device receipt.
        self.reviews=[]
        self.enterContext(patch("desktop.assistant.persistent_interaction_consent.present_native_interaction_scope",
            side_effect=lambda s:self.reviews.append(s) or True))
        self.enterContext(patch.object(self.consent,"_start",return_value=True))
        self.assertTrue(self.consent.enable(self.owner))
        self.pump=asyncio.create_task(self.pump_events());self.peer=asyncio.create_task(self.run_peer())

    async def asyncTearDown(self):
        self.host.begin_shutdown()
        if self.app._shutdown_future is not None:
            await asyncio.wrap_future(self.app._shutdown_future)
        self.reader.feed_eof();self.peer.cancel()
        await asyncio.gather(self.peer,self.pump,return_exceptions=True)
        creator=getattr(self.host.assistant,"_dsh_live_creator",None)
        if creator is not None:creator.close()

    def authorize(self,ticket,proposal,reserved,c_prior,d_prior):
        self.assertTrue(self.host.lock._is_owned())
        self.authorized.append((ticket,proposal,reserved,c_prior,d_prior))
        return True

    async def dsh_dispatch(self,scope,goal,current,*,admit):
        # Before the (fictional) official enqueue, inspect the REAL original
        # private profile and same original task/delegation row.
        self.assertTrue(current())
        t=self.host._dsh_task
        if t is None and self.cap.multi_target:t=delegation.native_owned(self.host.assistant,self.host.dsh_project,scope["taskId"])
        self.assertTrue(delegation.current(self.host.assistant,t))
        self.assertEqual((t.task_id,t.revision),(scope["taskId"],scope["revision"]))
        with sqlite3.connect(self.host.assistant.path) as db:
            row=db.execute("SELECT task_id,revision,session_ref,request_id,goal_hash,state FROM dsh_official_first_submission WHERE task_id=? AND revision=?",(t.task_id,t.revision)).fetchone()
            self.assertEqual(row,(t.task_id,t.revision,scope["sessionId"],scope["requestId"],
                                   sha256(goal.encode()).hexdigest(),"reserved"))
        self.dsh_calls.append((scope,goal))
        if self.dsh_mode=="no-consume":
            return {"status":"submitted","session_ref":scope["sessionId"],
                    "proof":self.proof(scope)}
        self.assertFalse(admit(dict(scope,revision=scope["revision"]+1)))
        self.assertTrue(admit(scope));self.assertFalse(admit(scope))
        if self.dsh_mode=="unknown":return {"status":"unknown","session_ref":scope["sessionId"],"proof":None}
        return {"status":"submitted","session_ref":scope["sessionId"],"proof":self.proof(scope)}

    @staticmethod
    def proof(scope):
        return {**{k:scope[k] for k in ("taskId","revision","requestId","goalHash")},
                "createdAt":12345,"messageId":"fictional-owned-"+scope["requestId"]}

    def feed(self,e):self.reader.feed_data(json.dumps(e).encode()+b"\n")
    def reply(self,d):self.feed({"type":"first_decision","data":d})
    async def pump_events(self):
        while await self.pipe.poll() is not False:pass
    async def run_peer(self):
        while True:
            ctl=await self.writer.items.get()
            if ctl["kind"]!="input":continue
            e=ctl["event"]
            if e["type"]!="first_decision":
                self.hints.append(e);continue
            d=e["request"];rid=d["request_id"];op=d["op"]
            if d.get("v")==2:
                self.run_v2_peer(d);continue
            if op=="reserve":
                self.assertTrue(self.app.ingress.authoritative_reservation(d))
                self.scopes[rid]=d
                self.reply(dict(v=1,op="reserved",request_id=rid,nonce="f"*64,header_hash=digest(d),
                       frame_hash="e"*64 if d["want_frame"] else None,max_tokens=512))
                continue
            base={k:d[k] for k in ("v","request_id","nonce","header_hash")}
            if op=="request":
                text=d["text"];route,rel=self.model_results[text];self.requests.append((d,self.scopes[rid]))
                self.reply(dict(base,op="submitted",local_only=True))
                if route=="A":
                    self.reply(dict(base,op="provisional",route="A"))
                    self.reply(dict(base,op="provisional",delta="完整虚构答复"))
                    result=dict(base,op="receipt",status="completed",model_terminal=True,
                         route="A",disposition="ready",answer="完整虚构答复")
                    if text in self.stall:self.held[text]=result
                    else:self.reply(result)
                else:
                    fields=dict(route=route,relation=rel,goal=text)
                    if route=="C":fields["proposal_hash"]="c"*64
                    self.reply(dict(base,op="receipt",status="completed",model_terminal=True,**fields))
            if op=="accept":
                ticket,receipt,_,_,_=self.authorized[-1]
                self.assertEqual(ticket.binding.request_id,rid)
                self.assertEqual(d["receipt_hash"],digest(receipt))
                if ticket.binding.final_text in self.defer_once:
                    self.defer_once.remove(ticket.binding.final_text)
                    k=self.app.ingress._kept_c[rid]
                    self.assertEqual((k.binding.final_text,k.token),(ticket.binding.final_text,d["direct_accept"]["retained_final"]))
                    self.reobserve[ticket.binding.final_text]=dict(base,op="reobserve",route="C",status="ready",
                        retained_final=k.token,frame_hash="d"*64)
                    self.reply(dict(base,op="deferred",route="C",local_only=True));continue
                ref=ticket.binding.dsh_session_ref if receipt["route"]=="D" and receipt["relation"]!="new" else None
                ack=dict(base,op="claimed",route=receipt["route"],dsh_session_ref=ref,local_only=True)
                if receipt["route"]=="C" and "direct_grant" in self.scopes[rid]:
                    # Synthetic original native mapping witness; root direct
                    # scheduler separately verifies actual native task/ref.
                    from dataclasses import asdict
                    prior=self.authorized[-1][3]
                    native_id=prior.native_task_id if prior is not None else 11
                    ack["native_ref"]=asdict(NativeCTaskRef.from_binding(ticket.binding,native_id))
                    ack["native_ref"]["phase"]="scheduled"
                self.reply(ack)
            if op=="cancel":self.reply(dict(base,op="retired",local_only=True))

    def run_v2_peer(self,d):
        # Deliberately synthetic already-authenticated peer/proposal for
        # actual Host/SQLite test. Actual strict provider tested separately.
        from computer_engine.runtime import multi_target_wire as w
        from dataclasses import asdict
        rid=d["request_id"];op=d["op"]
        if op=="reserve":
            self.assertTrue(self.app.ingress.authoritative_reservation(d));self.scopes[rid]=d
            reserved=w.owner_reserved(d,nonce="f"*64,frame_hash="e"*64 if d["want_frame"] else None,max_tokens=512)
            self.v2_reserves[rid]=reserved;self.reply(reserved);return
        h=self.scopes[rid];a=self.v2_reserves[rid]
        if op=="request":
            text=d["text"];route,rel=self.model_results[text];self.requests.append((d,h))
            self.assertEqual(d["target_set_hash"],h["target_set_hash"])
            self.reply(w.owner_reply(h,a,"submitted",local_only=True))
            attrs=dict(status="completed",model_terminal=True,route=route)
            if route=="A":
                self.reply(w.owner_reply(h,a,"provisional",route="A"))
                self.reply(w.owner_reply(h,a,"provisional",delta="完整虚构答复"))
                attrs.update(disposition="ready",answer="完整虚构答复")
            else:
                task=self.v2_target_ids.get(text)
                target=next((t for t in h["targets"] if t["task_id"]==task),None) if task is not None else next(
                    (t for t in h["targets"] if t["alias"]=="new"),None)
                self.assertIsNotNone(target)
                attrs.update(relation=rel,goal=text,target_alias=target["alias"])
                if route=="C":attrs["proposal_hash"]="c"*64
            receipt=w.owner_reply(h,a,"receipt",**attrs);self.v2_receipts[rid]=receipt
            if text in self.stall:self.held[text]=receipt
            else:self.reply(receipt)
            return
        if op=="accept":
            ticket,receipt,_,prior,_=self.authorized[-1]
            self.assertEqual(ticket.binding.request_id,rid)
            self.assertEqual(w.accept_message(h,a,receipt,retained_final=d["direct_accept"].get("retained_final")),d)
            route=receipt["route"]
            if route=="A":self.reply(w.owner_reply(h,a,"claimed",route="A",local_only=True,
                 dsh_session_ref=None,receipt_hash=d["receipt_hash"]));return
            selected=w.execution_ref(self.app.ingress._turns[rid].target_tx.envelope,receipt["target_alias"])
            kwargs=dict(route=route,local_only=True,receipt_hash=d["receipt_hash"],
                        target_alias=receipt["target_alias"],execution_ref=asdict(selected))
            if ticket.binding.final_text in self.defer_once:
                self.defer_once.remove(ticket.binding.final_text);k=self.app.ingress._kept_c[rid]
                self.assertEqual(ticket.binding.final_text,k.binding.final_text)
                self.assertEqual(k.token,d["direct_accept"]["retained_final"])
                self.reobserve[ticket.binding.final_text]=w.owner_reply(h,a,"reobserve",route="C",
                    target_alias=receipt["target_alias"],execution_ref=asdict(selected),receipt_hash=d["receipt_hash"],
                    retained_final=k.token,status="ready",frame_hash="d"*64)
                self.reply(w.owner_reply(h,a,"deferred",**kwargs));return
            kwargs["dsh_session_ref"]=selected.dsh_session_ref
            if route=="C":
                kwargs["native_ref"]=asdict(NativeCTaskRef.from_binding(selected,prior.native_task_id if prior else 11))
                kwargs["native_ref"]["phase"]="scheduled"
            self.reply(w.owner_reply(h,a,"claimed",**kwargs));return
        if op=="cancel":self.reply(w.owner_reply(h,a,"retired",local_only=True))

    async def submit(self,text,route="A",rel=None):
        n=len(self.finished);self.model_results[text]=(route,rel)
        self.assertTrue(self.host.native_first_text(self.owner,text,1))
        async with asyncio.timeout(1.5):
            while len(self.finished)==n:await asyncio.sleep(.001)
        return self.finished[-1]

    async def test_v2_actual_two_independent_D_same_session_and_unclassified_A_stop(self):
        self.cap=replace(self.cap,multi_target=True,context_allowed=True)
        self.assertEqual((await self.submit("第一个专业任务","D","new"))[1],"claimed")
        p1=self.app.dsh.native_priors()[0]
        self.assertEqual((await self.submit("第二个独立专业任务","D","new"))[1],"claimed")
        ps=self.app.dsh.native_priors();self.assertEqual(len(ps),2)
        p2=next(p for p in ps if p.task.task_id!=p1.task.task_id)
        self.assertNotEqual(p1.session_ref,p2.session_ref);self.assertIsNone(self.host._dsh_task)
        self.v2_target_ids["继续第一个"]=p1.task.task_id
        self.assertEqual((await self.submit("继续第一个","D","continue"))[1],"claimed")
        now=self.app.dsh.prior_task(p1.task.task_id)
        self.assertEqual((now.session_ref,now.task.revision,now.task.goal),(p1.session_ref,2,p1.task.goal))
        self.assertEqual(self.app.dsh.prior_task(p2.task.task_id),p2)
        self.assertEqual(len(self.dsh_calls),3)
        # A unclassified while user Stops another previously owned D.
        text="普通问题";self.model_results[text]=("A",None);self.stall.add(text);n=len(self.finished)
        self.assertTrue(self.host.native_first_text(self.owner,text,1))
        async with asyncio.timeout(1):
            while text not in self.held:await asyncio.sleep(.001)
        self.assertFalse(self.host.native_first_stop(self.owner,p2.task.task_id,p2.task.revision)) # local veto, remote unknown
        self.reply(self.held[text])
        async with asyncio.timeout(1):
            while len(self.finished)==n:await asyncio.sleep(.001)
        self.assertEqual(self.finished[-1][1],"claimed");self.assertTrue(any(r.get("status")=="answer" for r in self.app.view()["records"]))
        self.assertEqual(len(self.dsh_calls),3);self.assertEqual(self.app.dsh.prior_task(p1.task.task_id),now)
        self.assertTrue(all(h["v"]==2 for _,h in self.requests))

    async def test_v2_retained_C_same_execution_and_independent_D_new_while_waiting(self):
        self.cap=replace(self.cap,multi_target=True,context_allowed=True)
        self.assertEqual((await self.submit("初次电脑操作","C","new"))[1],"claimed")
        prior=self.app.native_c_prior();self.assertIsNotNone(prior)
        change="改口继续";self.v2_target_ids[change]=prior.task_id;self.defer_once.add(change)
        self.assertEqual((await self.submit(change,"C","revise"))[1],"deferred")
        self.assertEqual((await self.submit("独立专业任务","D","new"))[1],"claimed")
        self.assertEqual(len(self.app.dsh.native_priors()),1)
        self.assertEqual((await self.submit("普通回复"))[1],"claimed")
        rec=self.reobserve[change];n=len(self.finished)
        self.reply(dict(rec,target_set_hash="0"*64));await asyncio.sleep(.01)
        self.assertEqual(len(self.finished),n)
        self.reply(rec);self.reply(rec)
        async with asyncio.timeout(1):
            while len(self.finished)==n:await asyncio.sleep(.001)
        self.assertEqual(self.finished[-1][1],"claimed")
        old,new=[t[0] for t in self.authorized if t[0].binding.final_text==change]
        self.assertNotEqual((old.binding.request_id,old.binding.task_id),(new.binding.request_id,new.binding.task_id))
        self.assertEqual(old.binding.utterance_id,new.binding.utterance_id)
        self.assertEqual((new.binding.revision,new.selection.targets[0].task_id,new.selection.targets[0].revision),
                         (1,prior.task_id,prior.revision+1))
        self.assertEqual(self.app.native_c_prior().task_id,prior.task_id)
        self.assertEqual(self.app.native_c_prior().native_task_id,prior.native_task_id)
        self.assertEqual(self.app.ingress._kept_c,{})
        self.assertEqual(len(self.dsh_calls),1)

    async def test_retained_revise_allows_A_while_waiting_and_reobserves_same_target_once(self):
        await self.submit("first","C","new")
        prior=self.app.native_c_prior()
        self.assertIsNotNone(prior)
        self.defer_once.add("change")
        self.assertEqual((await self.submit("change","C","revise"))[1],"deferred")
        self.assertEqual(len(self.app.ingress._kept_c),1)
        self.assertEqual((await self.submit("chat"))[1],"claimed")
        self.assertEqual(self.app.native_c_prior(),prior)
        req=self.reobserve["change"];before=len(self.finished)
        self.reply(dict(req,retained_final="f"*64));await asyncio.sleep(.01)
        self.assertEqual(len(self.finished),before)
        self.reply(req);self.reply(req)
        async with asyncio.timeout(1):
            while len(self.finished)==before:await asyncio.sleep(.001)
        self.assertEqual(self.finished[-1][1],"claimed")
        previous,last=[row[0] for row in self.authorized if row[0].binding.final_text=="change"]
        self.assertNotEqual(previous.binding.request_id,last.binding.request_id)
        self.assertEqual(previous.binding.utterance_id,last.binding.utterance_id)
        self.assertEqual((last.binding.task_id,last.binding.revision),(prior.task_id,2))
        self.assertEqual(self.app.ingress._kept_c,{})

    async def test_unknown_release_or_User_Stop_never_resubmits_retained_final(self):
        await self.submit("first","C","new")
        for text,act in (("stop me","stop"),("unknown","unknown")):
            self.defer_once.add(text)
            self.assertEqual((await self.submit(text,"C","revise"))[1],"deferred")
            req=self.reobserve[text];n=len(self.authorized);prior=self.app.native_c_prior()
            if act=="stop":
                self.assertTrue(self.host.native_first_stop(self.owner,prior.task_id,prior.revision+1))
                self.reply(req)
            else:self.reply(dict(req,status="unverified",frame_hash=None))
            await asyncio.sleep(.02)
            self.assertEqual(self.app.ingress._kept_c,{})
            self.assertEqual(len(self.authorized),n)
            expected="computer_update_stopped" if act=="stop" else "computer_update_unverified"
            self.assertEqual(self.app.view()["records"][-1]["status"],expected)

    async def test_A_uses_real_durable_grant_not_activation_and_ui_scope_retires(self):
        self.assertTrue(self.consent.mute(self.owner))
        self.assertFalse(self.consent._active.local_current())
        self.assertEqual(len(self.reviews),1)
        self.assertEqual((await self.submit("普通问题"))[1],"claimed")
        self.assertEqual(self.host.detail,"完整虚构答复")
        self.assertIsNone(self.host._dsh_task)
        view=self.host.snapshot(native=True)["nativeFirstDecision"]
        self.assertEqual(view["records"][-1]["status"],"answer")
        self.assertEqual(view["records"][-1]["inputText"],"普通问题")
        self.assertTrue(self.consent.revoke(self.owner))
        self.assertNotIn("nativeFirstDecision",self.host.snapshot(native=True))
        self.assertFalse(self.host.native_first_text(self.owner,"撤权后",2))
        self.assertTrue(self.consent.enable(self.owner))
        self.assertEqual(len(self.reviews),2)
        self.assertEqual(self.host.snapshot(native=True)["nativeFirstDecision"]["records"],())

    async def test_D_new_continue_revise_same_real_delegation_and_session(self):
        self.assertIsNone(self.host._dsh_task)
        self.assertEqual((await self.submit("原始任务","D","new"))[1],"claimed")
        first=self.app.dsh.prior();self.assertIsNotNone(first)
        self.assertEqual(first.task.goal,"原始任务")
        self.assertEqual(first.task.revision,1)
        self.assertEqual(self.host._dsh_task.task_id,self.requests[0][1]["task_id"])
        self.assertEqual((await self.submit("补充但不改目标","D","continue"))[1],"claimed")
        continued=self.app.dsh.prior();self.assertIsNotNone(continued)
        self.assertEqual((continued.task.task_id,continued.session_ref,continued.task.revision),
                         (first.task.task_id,first.session_ref,2))
        self.assertEqual(continued.task.goal,first.task.goal)
        self.assertEqual((await self.submit("修订目标","D","revise"))[1],"claimed")
        revised=self.app.dsh.prior();self.assertIsNotNone(revised)
        self.assertEqual((revised.task.task_id,revised.session_ref,revised.task.revision,revised.task.goal),
                         (first.task.task_id,first.session_ref,3,"修订目标"))
        self.assertEqual(len(self.dsh_calls),3);self.assertEqual(self.link.model_posts,0)
        self.assertEqual([s["revision"] for s,_ in self.dsh_calls],[1,2,3])
        self.assertEqual([s["sessionId"] for s,_ in self.dsh_calls],[first.session_ref]*3)
        self.assertEqual(self.host.snapshot(native=True)["nativeFirstDecision"]["records"][-1]["status"],"dsh_submitted")

    async def test_two_A_during_real_D_submission_keep_same_original_task_and_queue(self):
        await self.submit("持续D任务","D","new")
        prior=self.app.dsh.prior();self.assertIsNotNone(prior)
        self.stall.add("普通问题一")
        self.model_results["普通问题一"]=self.model_results["普通问题二"]=("A",None)
        self.assertTrue(self.host.native_first_text(self.owner,"普通问题一",1))
        async with asyncio.timeout(.5):
            while "普通问题一" not in self.held:await asyncio.sleep(.001)
        self.assertTrue(self.host.native_first_text(self.owner,"普通问题二",1))
        await asyncio.sleep(.03)
        self.assertEqual(len(self.requests),2)
        self.assertEqual(self.host.snapshot(native=True)["nativeFirstDecision"]["records"][-1]["status"],"queued")
        self.assertTrue(self.consent.mute(self.owner)) # accepted input survives mute
        self.reply(self.held["普通问题一"])
        async with asyncio.timeout(1.5):
            while len(self.finished)<3:await asyncio.sleep(.001)
        self.assertEqual([r[0]["text"] for r in self.requests],["持续D任务","普通问题一","普通问题二"])
        self.assertEqual(self.app.dsh.prior(),prior)
        self.assertIs(self.host._dsh_task,prior.task)
        self.assertEqual(len(self.dsh_calls),1)
        self.assertEqual([s[1] for s in self.finished[-2:]],["claimed","claimed"])
        self.assertEqual(self.host.snapshot(native=True)["nativeFirstDecision"]["records"][-1]["status"],"answer")

    async def test_unknown_or_unconsumed_d_submission_cannot_resubmit(self):
        self.dsh_mode="no-consume"
        await self.submit("未知委托","D","new")
        self.assertIsNone(self.app.dsh.prior())
        self.assertEqual(len(self.dsh_calls),1)
        with sqlite3.connect(self.host.assistant.path) as db:
            saved=db.execute("SELECT session_ref,state FROM dsh_official_first_submission").fetchone()
        self.assertEqual(saved,(self.dsh_calls[0][0]["sessionId"],"unknown"))
        self.assertEqual((await self.submit("不能自动复发","D","new"))[1],"retired")
        self.assertEqual(len(self.dsh_calls),1)
        self.assertFalse(self.host.native_first_stop(self.owner,self.host._dsh_task.task_id,1))
        self.assertFalse(self.link._cancel.is_set()) # exact local Stop != pairing reset
        self.assertTrue(self.host._dsh_paused)

    async def test_C_continue_and_revise_use_immutable_next_from_actual_prior_receipt(self):
        pr=self.consent.store._bound[2]
        prior=NativeCTaskRef(pr,"native-task-x",None,17,1,3,"a"*32,"scheduled")
        self.cap=replace(self.cap,c_prior=prior)
        self.assertEqual((await self.submit("继续原原生任务","C","continue"))[1],"claimed")
        t=self.authorized[-1][0]
        self.assertEqual((t.binding.task_id,t.binding.revision),(prior.task_id,18))
        self.assertIs(self.authorized[-1][3],prior)
        self.assertEqual(t.selection.allowed,frozenset({("A",None),("C","continue"),("C","revise")}))
        self.cap=replace(self.cap,c_prior=replace(prior,revision=18,request_id=t.binding.request_id))
        self.assertEqual((await self.submit("修订原原生任务","C","revise"))[1],"claimed")
        self.assertEqual(self.authorized[-1][0].binding.revision,19)
        self.assertEqual(len(self.dsh_calls),0)
        self.assertIsNone(self.host._dsh_task)

    async def test_no_explicit_d_receiver_does_not_inherit_direct_first_scope(self):
        self.assertTrue(self.consent.mute(self.owner))
        self.cap=replace(self.cap,dsh_receiver=None)
        self.assertTrue(self.consent.enable(self.owner))
        self.assertIsNone(self.consent._active.scope.dsh_receiver)
        self.assertEqual((await self.submit("未批准D接收方","D","new"))[1],"retired")
        self.assertEqual(self.dsh_calls,[])
        self.assertIsNone(self.host._dsh_task)

    async def test_no_actual_inline_image_means_selected_screen_not_ready(self):
        self.cap=replace(self.cap,inline_image=False)
        self.assertIsNone(self.app.selected())
        self.assertFalse(self.host.native_first_text(self.owner,"not routed",1))
        self.assertEqual(self.requests,[])
        self.assertIsNone(self.host._dsh_task)

    async def test_no_screen_hint_only_current_reviewed_activation(self):
        old=self.consent._active.generation
        self.assertTrue(self.consent.mute(self.owner))
        self.cap=replace(self.cap,screen="none",input="none",target_signature=None,target_label=None)
        self.assertTrue(self.consent.enable(self.owner))
        g=self.consent._active.generation
        self.app.capture_hint(old,1,True);self.app.capture_hint(g,1,True)
        async with asyncio.timeout(.5):
            while not self.hints:await asyncio.sleep(.001)
        self.assertEqual(self.hints,[{"type":"capture_hint","generation":g,"ordinal":1,"active":True}])
        self.assertTrue(self.consent.mute(self.owner))
        self.app.capture_hint(g,1,False);self.app.capture_hint(g,2,True)
        async with asyncio.timeout(.5):
            while len(self.hints)<2:await asyncio.sleep(.001)
        await asyncio.sleep(.04)
        self.assertEqual(self.hints[-1],{"type":"capture_hint","generation":g,"ordinal":1,"active":False})
        self.assertEqual(len(self.hints),2);self.assertEqual(self.requests,[])

    async def test_capture_hint_existing_pipe_and_exact_activation(self):
        g=self.consent._active.generation
        self.app.capture_hint(g,1,True)
        async with asyncio.timeout(.5):
            while not self.hints:await asyncio.sleep(.001)
        self.assertEqual(self.hints[-1],{"type":"capture_hint","generation":g,"ordinal":1,"active":True})
        self.assertTrue(self.consent.mute(self.owner))
        self.app.capture_hint(g,1,False)
        self.app.capture_hint(g,2,True)
        async with asyncio.timeout(.5):
            while len(self.hints)<2:await asyncio.sleep(.001)
        await asyncio.sleep(.04)
        self.assertEqual(self.hints[-1],{"type":"capture_hint","generation":g,"ordinal":1,"active":False})
        self.assertEqual(len(self.hints),2)
        self.assertEqual(self.requests,[])
