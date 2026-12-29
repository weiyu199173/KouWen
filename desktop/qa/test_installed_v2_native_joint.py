"""Actual installed factory -> original Host, v2 lane and same native Brain.

Only the native subprocess/device and external model/DSH carriers are
synthetic. Use the real reviewed activation, installed DirectNativeLauncher
factory, original NativeFirstApplication, NativePipeOwner and real prepared
ComputerSession. No real device, service credentials or persistent user data.
"""
import asyncio,json,sqlite3,time,threading
from hashlib import sha256
from unittest.mock import patch
from desktop.assistant import delegation
from desktop.qa import test_direct_native_launcher as launcher_fixture
from computer_engine.runtime.native_control import NativePipeOwner
from computer_engine.runtime.direct_first_provider import KEY_SLOT
from computer_engine.runtime.first_decision_ipc import EVENT
from computer_engine.runtime.verified_readback import COMMAND_CLOCK_CAPABILITY,COMMAND_CLOCK_FIELD
from tests import test_direct_owner_bootstrap_regression as engine_fixture
CLOCK=engine_fixture.CLOCK


class PipeWriter(launcher_fixture.Writer):
    def __init__(self,reader,session):
        super().__init__(reader);self.session=session;self.inputs=asyncio.Queue()
    def write(self,raw):
        m=json.loads(raw)
        if m["kind"]=="open":
            self.sent.append(m)
            review=m["selection"]["direct_review"]
            self.evidence=dict(review=review,session=self.session,display=m["selection"]["display"],
                               source="x11",target_signature=review["target_signature"])
            self.push(dict(type="direct_consent_request",id=1,evidence=self.evidence))
        elif m["kind"]=="direct_consent":
            self.sent.append(m)
            assert m["evidence"]==self.evidence and m["accepted"] is True
            self.push(dict(type="ready",session=self.session))
        elif m["kind"]=="input":
            self.sent.append(m);self.inputs.put_nowait(m["event"])
        else:super().write(raw)


class FictionalDevice:
    def __init__(self,case,selection,key,signature):
        self.case=case;self.fixture_owner_generation=selection.generation
        self.fixture_token_cap=selection.max_tokens;self.fixture_key=key
        self.fixture_witness_signature=signature;self.cleanups=[]
    def __getattr__(self,name):return getattr(self.case,name)
    def addAsyncCleanup(self,fn):self.cleanups.append(fn)
    def synthetic_first(self,data):
        text=data["utterance"]
        targets=json.loads(data["authorized_context"])["targets"]
        if text=="unauthorized professional":return '{"v":2,"route":"D","target":"new","relation":"new","goal":"fictional denied"}\n'
        if text=="burst":return '{"v":2,"route":"A","disposition":"ready"}\n'+("合成流式答复。"*55)
        if text=="hi":return '{"v":2,"route":"A","disposition":"ready"}\nsynthetic greeting'
        if text=="chat":return '{"v":2,"route":"A","disposition":"ready"}\nsynthetic answer'
        route,rel,action={
            "professional":("D","new",None),
            "computer first":("C","new","click 500 500"),
            "computer revise":("C","revise","click 750 500")
        }[text]
        selected=[t for t in targets if [route,rel] in t["allowed"]]
        self.assertEqual(len(selected),1)
        res=dict(v=2,route=route,target=selected[0]["alias"],relation=rel,goal=text)
        if action is not None:res["proposal"]=action
        return json.dumps(res)+"\n"
    async def prepare(self):
        from computer_engine.runtime.session import ComputerSession
        create=ComputerSession.create
        async def stamped_capability(owner,data):
            caps=[*data.get("capabilities",[]),COMMAND_CLOCK_CAPABILITY]
            if self.case.hold_reobserve:
                from computer_engine.runtime.native_handoff_wire import KIND
                caps.append(KIND)
            return await create(owner,dict(data,capabilities=caps))
        with patch.object(ComputerSession,"create",stamped_capability):
            await engine_fixture.ActualDirectC.asyncSetUp(self)
        receive=self.s.receive;self.stamps={}
        async def stamped(msg):
            if not isinstance(msg,bytes):
                e=json.loads(msg)
                if e.get("type")=="computer.command.results":
                    for r in e["data"]["results"]:
                        at=time.monotonic_ns();self.stamps[r["cmd_id"]]=at
                        r[COMMAND_CLOCK_FIELD]=dict(clock_ref=CLOCK,mono_ns=at)
                    msg=json.dumps(e)
            return await receive(msg)
        self.s.receive=stamped


class InstalledOwnerProcess(launcher_fixture.Process):
    def __init__(self,reader,writer,owner,device):
        super().__init__(reader,writer,owner);self.device=device
        self.peer=asyncio.create_task(self.forward());self.error=None;self.processed_cancels=[]
    async def forward(self):
        try:
            while True:
                event=await self.writer.inputs.get()
                if event["type"]=="first_decision":
                    await self.device.s.receive(json.dumps(dict(type=EVENT,data=event["request"])))
                    if event["request"]["op"]=="cancel":self.processed_cancels.append(event["request"])
                elif event["type"]=="cancel":
                    await self.device.s.receive(json.dumps(dict(type="kouwen.speech.cancel",
                        data={k:event[k] for k in ("scope","id")})))
                    self.processed_cancels.append(event)
        except asyncio.CancelledError:raise
        except Exception as exc:self.error=exc;raise
    async def close(self):
        if self.stopped:return self.exit_code
        self.peer.cancel()
        await asyncio.gather(self.peer,return_exceptions=True)
        for fn in self.device.cleanups:await fn()
        return await super().close()


class InstalledV2Joint(launcher_fixture.InstalledLaunch):
    display=1;signature="f"*64;label="synthetic selected X11 display"
    def setUp(self):
        super().setUp();self.dsh_calls=[];self.hold_c_claim=False;self.hold_before_input=False;self.hold_reobserve=False
        self.burst_relay=False;self.burst_count=0
        async def launch(**kw):
            self.assertTrue(kw["direct_activation_current"]())
            key=kw["provider_env"][KEY_SLOT]
            self.assertEqual(key,"synthetic-no-real-key")
            device=FictionalDevice(self,kw["direct_selection"],key,kw["direct_review"]["target_signature"])
            await device.prepare()
            reader=asyncio.StreamReader();writer=PipeWriter(reader,device.s.id)
            original=device.ws.send
            device.claim_waiting=threading.Event();device.at_input=threading.Event()
            device.input_release=asyncio.Event();device.held_claim=None
            device.release_packet=None;device.held_reobserve=None;batch=[]
            async def native_send(raw):
                e=json.loads(raw);data=e["data"]
                if e["type"]==EVENT:
                    if self.burst_relay and data.get("op")=="provisional" and "delta" in data:
                        batch.append(dict(type="first_decision",data=data));return
                    if self.burst_relay and data.get("op")=="receipt" and batch:
                        self.burst_count=len(batch)
                        # Authentic ordered native events, buffered by the
                        # relay/read scheduling, then delivered in one burst.
                        for event in batch:writer.push(event)
                        batch.clear()
                    if self.hold_c_claim and data.get("op")=="claimed" and data.get("route")=="C":
                        device.held_claim=data;device.claim_waiting.set();return
                    if self.hold_reobserve and data.get("op")=="reobserve":
                        device.held_reobserve=data;return
                    writer.push(dict(type="first_decision",data=data))
                elif self.hold_reobserve and e["type"]=="kouwen.handoff.v1":
                    if data["op"]!="release":raise AssertionError("retired fixture must not resume")
                    device.release_packet=data;return
                else:
                    if self.hold_before_input and e["type"]=="computer.label.updated" and data.get("label")=="Thinking":
                        device.at_input.set();await device.input_release.wait()
                    await original(raw)
            device.ws.send=native_send
            pipe=NativePipeOwner(reader,writer)
            await pipe.start(brain_url="ws://127.0.0.1:8765/v1/session",mode=kw["mode"],
                drive_selected=kw["drive_selected"],direct_review=kw["direct_review"],display=kw["display"])
            process=InstalledOwnerProcess(reader,writer,pipe,device);self.launches.append(process)
            return process
        self.enterContext(patch("desktop.assistant.direct_native_launcher.OwnerGeneration.launch",side_effect=launch))
        async def dispatch(scope,goal,current,*,admit,**kwargs):
            self.assertTrue(current())
            t=delegation.native_owned(self.h.assistant,self.h.dsh_project,scope["taskId"])
            self.assertIsNotNone(t)
            with sqlite3.connect(self.h.assistant.path) as db:
                row=db.execute("SELECT session_ref,request_id,goal_hash,state FROM dsh_official_first_submission WHERE task_id=? AND revision=?",
                                (t.task_id,t.revision)).fetchone()
                self.assertEqual(row,(scope["sessionId"],scope["requestId"],sha256(goal.encode()).hexdigest(),"reserved"))
            self.assertTrue(admit(scope));self.assertFalse(admit(scope))
            self.dsh_calls.append(dict(scope))
            proof={**{k:scope[k] for k in ("taskId","revision","requestId","goalHash")},
                   "createdAt":12345,"messageId":"fictional-owned-"+scope["requestId"]}
            return {"status":"submitted","session_ref":scope["sessionId"],"proof":proof}
        self.enterContext(patch.object(self.factory.access,"dispatch",side_effect=dispatch))
        self.enterContext(patch.object(self.factory.access,"observe_d",return_value=None))
        self.enterContext(patch.object(self.factory.access,"stop_d",return_value=None))

    def submit(self,text,status,timeout=3.):
        proc=self.launches[0];rows=lambda:[m["event"]["request"] for m in proc.writer.sent
               if m["kind"]=="input" and m["event"]["type"]=="first_decision" and m["event"]["request"]["op"]=="reserve"]
        count=len(rows())
        self.assertTrue(self.h.native_first_text(self.binding.owner,text,1))
        self.eventually(lambda:len(rows())>count)
        req=rows()[-1];rid=req["request_id"]
        self.eventually(lambda:any(r["requestId"]==rid and r["status"]==status
                                  for r in self.h._native_first_application.view()["records"]),timeout=timeout)
        self.assertEqual(req["v"],2)
        self.assertEqual(req["direct_grant"]["target_signature"],self.signature)
        return req

    def test_current_scoped_conversation_is_not_three_slot_or_durable(self):
        self.assertTrue(self.consent.enable(self.binding.owner))
        proc=self.launches[0];app=self.h._native_first_application
        request_ids=[]
        for i in range(6):
            text="chat" if i%2==0 else "hi"
            request_ids.append(self.submit(text,"answer")["request_id"])
        state=self.h.snapshot()
        visible=state["nativeFirstDecision"];conversation=state["nativeConversation"]
        self.assertEqual(conversation["scope"],visible["scope"])
        self.assertEqual(len(visible["records"]),3)
        self.assertEqual([r["requestId"] for r in conversation["records"]],request_ids)
        self.assertEqual([r["inputText"] for r in conversation["records"]],["chat","hi"]*3)
        self.assertEqual([r["text"] for r in conversation["records"]],["synthetic answer","synthetic greeting"]*3)
        self.assertTrue(all(set(r)=={"taskId","requestId","revision","route","inputText","text","status"}
                            and r["route"]=="A" and r["status"]=="answer" for r in conversation["records"]))
        with sqlite3.connect(self.h.assistant.path) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM recent").fetchone()[0],0)
        # A transient read contention hides both projections but does not
        # erase the prior exact authorized view; no DB busy positive cache.
        with sqlite3.connect(self.h.assistant.path,timeout=0) as db:
            db.execute("BEGIN EXCLUSIVE")
            self.assertEqual(app.views(),(None,None))
            db.rollback()
        self.assertEqual(self.h.snapshot()["nativeConversation"],conversation)
        self.assertTrue(self.consent.revoke(self.binding.owner))
        self.assertNotIn("nativeConversation",self.h.snapshot())
        self.assertFalse(proc.device.commands)

    def test_strict_complete_many_token_deltas_survive_buffered_native_relay(self):
        self.h._measure_native_first=True
        from tests.test_direct_c_original_scheduler import sse
        def fragmented(content,complete=True):
            header,sep,body=content.partition("\n")
            self.assertTrue(sep)
            def chunk(delta,reason=None):
                return "data: "+json.dumps({"choices":[{"index":0,"delta":delta,"finish_reason":reason}]})+"\n\n"
            return (chunk({"role":"assistant","content":header+"\n"})
                    +"".join(chunk({"content":ch}) for ch in body)
                    +(chunk({},"stop")+"data: [DONE]\n\n" if complete else ""))
        self.enterContext(patch("tests.test_direct_c_original_scheduler.sse",side_effect=fragmented))
        self.assertTrue(self.consent.enable(self.binding.owner))
        self.burst_relay=True
        proc=self.launches[0];dev=proc.device
        async def heartbeat():
            # Same original authenticated native stream continues while
            # the strict SSE response runs; no artificially stale frame.
            while True:
                await asyncio.sleep(.2)
                await dev.frame("blue",dev.at+.20)
        refresh=asyncio.run_coroutine_threadsafe(heartbeat(),self.factory.loop)
        try:self.submit("burst","answer",timeout=12.)
        finally:refresh.cancel()
        self.assertGreater(self.burst_count,128)
        self.assertEqual(len(dev.posts),1)
        row=self.h.snapshot()["nativeConversation"]["records"][-1]
        self.assertEqual(row["text"],"合成流式答复。"*55)
        self.assertEqual(row["status"],"answer")
        self.assertFalse(dev.commands);self.assertEqual(self.dsh_calls,[])
        counts=dev.s._direct_owner_runtime.metrics.snapshot()["lanes"]["first"]["counts"]
        self.assertEqual((counts["postAttempt"],counts["strictVerified"]),(1,1))
        host=self.h._native_first_application.ingress.performance_snapshot()["sources"]["text"]["counts"]
        self.assertEqual((host["routeHint"],host["unknown"],host["terminalA"],host["publishedA"]),(1,0,1,1))
        self.assertEqual((host["replyDeltaCoalesced"],host["replyQueueFull"]),(1,0))

    def test_consecutive_keyboard_A_when_frame_changes_after_second_reserve(self):
        # The actual original Host, NativePipeOwner, ComputerSession, strict
        # provider SSE and terminal claim; only screen and HTTP are fixtures.
        self.assertTrue(self.consent.enable(self.binding.owner))
        proc=self.launches[0];dev=proc.device
        self.submit("chat","answer")
        self.assertEqual(len(dev.posts),1)
        receive=dev.s.receive;swapped=[];requests=[]
        async def interleave(raw):
            msg=json.loads(raw) if type(raw) is str else {}
            if msg.get("type")==EVENT and msg["data"]["op"]=="request":
                requests.append(msg["data"])
                if not swapped:
                    swapped.append(True)
                    await dev.frame("green",dev.at+.10)
            return await receive(raw)
        dev.s.receive=interleave
        second=self.submit("hi","answer")
        self.assertTrue(swapped)
        self.assertEqual(len(requests),2) # exact old and renewed local envelope
        self.assertNotEqual(requests[0]["nonce"],requests[1]["nonce"])
        self.assertEqual({k:v for k,v in requests[0].items() if k!="nonce"},
                         {k:v for k,v in requests[1].items() if k!="nonce"})
        self.assertEqual(set(row["request_id"] for row in requests),{second["request_id"]})
        self.assertEqual(len(dev.posts),2) # never replay a started model call
        # Observe the exact synthetic payloads at the original HTTP transport:
        # the second POST carries the fresh green image, never the stale blue.
        import base64
        from tests.test_direct_c_original_scheduler import jpeg
        image=lambda body: next(x["image_url"]["url"] for x in body["messages"][-1]["content"] if x["type"]=="image_url")
        self.assertEqual([base64.b64decode(image(body).split(",",1)[1]) for body in dev.posts],
                         [jpeg("blue"),jpeg("green")])
        self.assertFalse(dev.commands);self.assertEqual(self.dsh_calls,[])
        self.assertIsNone(proc.error)

    def test_exhausted_frame_renewal_never_replays_or_sends_stale_image(self):
        self.assertTrue(self.consent.enable(self.binding.owner))
        proc=self.launches[0];dev=proc.device
        self.submit("chat","answer")
        receive=dev.s.receive;requests=[]
        async def interleave(raw):
            msg=json.loads(raw) if type(raw) is str else {}
            if msg.get("type")==EVENT and msg["data"]["op"]=="request":
                requests.append(msg["data"])
                # New fully authenticated frame between *both* local handshakes.
                await dev.frame("green" if len(requests)==1 else "red",dev.at+.10)
            return await receive(raw)
        dev.s.receive=interleave
        self.submit("hi","not_admitted")
        self.assertEqual((len(requests),len({r["request_id"] for r in requests}),len(dev.posts)),(2,1,1))
        self.assertFalse(dev.commands);self.assertEqual(self.dsh_calls,[])
        dev.s.receive=receive
        self.submit("hi","answer") # only a genuinely new user send can continue
        self.assertEqual(len(dev.posts),2)
        self.assertIsNone(proc.error)

    def test_Stop_with_original_nonce_vetoes_reserved_replacement(self):
        self.assertTrue(self.consent.enable(self.binding.owner))
        proc=self.launches[0];dev=proc.device
        self.submit("chat","answer")
        receive=dev.s.receive;requests=[];stopped=threading.Event()
        async def interleave(raw):
            msg=json.loads(raw) if type(raw) is str else {}
            if msg.get("type")==EVENT and msg["data"]["op"]=="request":
                request=msg["data"];requests.append(request)
                if len(requests)==1:
                    await dev.frame("red",dev.at+.10)
                elif len(requests)==2:
                    # Replayed prior nonce cannot send; Stop racing publication
                    # of the replacement still vetoes this exact same request.
                    await receive(json.dumps(dict(type=EVENT,data=requests[0])))
                    cancel={k:v for k,v in requests[0].items() if k not in ("text","context")}
                    await receive(json.dumps(dict(type=EVENT,data=dict(cancel,op="cancel"))))
                    await receive(raw);stopped.set();return
            return await receive(raw)
        dev.s.receive=interleave
        self.assertTrue(self.h.native_first_text(self.binding.owner,"hi",1))
        self.eventually(stopped.is_set)
        self.assertEqual(len(requests),2)
        self.assertEqual(len(dev.posts),1)
        self.assertIsNone(dev.s._direct_owner_runtime.pending);self.assertFalse(dev.commands)
        self.assertEqual(self.dsh_calls,[]);self.assertIsNone(proc.error)

    def test_actual_installed_factory_routes_and_same_native_revision(self):
        self.assertEqual(self.launches,[]);self.assertEqual(self.reviews,[])
        self.assertTrue(self.consent.enable(self.binding.owner))
        self.assertEqual((len(self.launches),len(self.reviews)),(1,1))
        proc=self.launches[0];d=proc.device;app=self.h._native_first_application
        self.assertEqual(app.generation,self.factory.state.generation)
        self.assertEqual(app.generation,d.s._direct_owner_runtime.selection.generation)
        self.assertEqual(app.pipe.direct_evidence["target_signature"],self.signature)
        self.submit("chat","answer")
        self.assertEqual(len(d.posts),1)
        self.assertIsNone(d.s.last_planned)
        self.assertEqual(self.dsh_calls,[])
        self.submit("professional","dsh_submitted")
        self.assertEqual(len(d.posts),2)
        self.assertIsNone(d.s.last_planned)
        self.assertEqual(len(self.dsh_calls),1)
        original_d=delegation.native_owned_tasks(self.h.assistant,self.h.dsh_project)[0]
        self.submit("computer first","computer_verified")
        self.assertEqual(len(d.posts),4)
        prior=app.native_c_prior();self.assertIsNotNone(prior)
        d.frame_color="green"
        next_req=self.submit("computer revise","computer_verified")
        latest=app.native_c_prior()
        self.assertEqual((latest.task_id,latest.revision,latest.native_task_id),
                         (prior.task_id,prior.revision+1,prior.native_task_id))
        seed=d.s.last_planned[1]._kouwen_session_seed
        self.assertEqual((seed.binding.task_id,seed.binding.revision),(next_req["task_id"],1))
        self.assertEqual((seed.execution.task_id,seed.execution.revision),(prior.task_id,2))
        self.assertEqual(len(d.posts),6)
        clicks=[c for c in d.commands if c["line"].startswith("click")]
        self.assertEqual([c["line"] for c in clicks],["click 160 90 left","click 240 90 left"])
        self.assertTrue(seed.action_ledger.ready)
        self.assertEqual(seed._proof.ack_clock.mono_ns,d.stamps[clicks[-1]["cmd_id"]])
        self.assertGreaterEqual(seed._proof.identity.captured_ns,seed._proof.ack_clock.mono_ns)
        self.assertIn(original_d,delegation.native_owned_tasks(self.h.assistant,self.h.dsh_project))
        # Existing original C/D owners remain authoritative; conversation is
        # a display-only copy of attributed statuses, not a second task list.
        conversation=self.h.snapshot()["nativeConversation"]["records"]
        self.assertEqual([r["route"] for r in conversation],["A","D","C","C"])
        self.assertEqual([r["status"] for r in conversation],["answer","dsh_submitted","computer_verified","computer_verified"])
        self.assertEqual(conversation[0]["inputText"],"chat")
        self.assertTrue(all("inputText" not in r for r in conversation[1:]))
        self.assertTrue(all(r["text"]=="" and "officialUrl" not in r for r in conversation[1:]))
        self.assertNotIn("elapsedMs",conversation[1])
        self.assertTrue(all(type(r["elapsedMs"]) is int and r["elapsedMs"]>=0 for r in conversation[2:]))
        notifications=self.h.snapshot()["nativeFirstDecision"]["records"]
        self.assertTrue(all("inputText" not in r and r["text"]=="" for r in notifications if r["route"]!="A"))
        # The exact lifecycle source can carry a task result for the old
        # professional UI. Neither new conversation nor notification sends
        # that professional body back into this display.
        d_row=conversation[1]
        with patch.object(app.dsh,"lifecycle_views",return_value=(
                dict(d_row,status="dsh_completed",text="synthetic professional result body"),)):
            state=self.h.snapshot()
            for lane in ("nativeConversation","nativeFirstDecision"):
                row=next(r for r in state[lane]["records"] if r["requestId"]==d_row["requestId"])
                self.assertEqual((row["status"],row["text"]),("dsh_completed",""))
                self.assertNotIn("inputText",row)
        self.assertIsNone(proc.error);self.assertIsNone(self.h._dsh_task)
        self.assertTrue(self.consent.revoke(self.binding.owner))
        self.eventually(lambda:proc.stopped)
        self.assertEqual(len(self.launches),1)



    def test_real_installed_Stop_after_transfer_before_Host_receives_claim(self):
        from computer_engine.runtime.multi_target_wire import cancel_message
        self.hold_c_claim=True;self.hold_before_input=True
        self.assertTrue(self.consent.enable(self.binding.owner))
        proc=self.launches[0];d=proc.device;app=self.h._native_first_application
        self.assertTrue(self.h.native_first_text(self.binding.owner,"computer first",1))
        self.eventually(lambda:d.claim_waiting.is_set() and d.at_input.is_set())
        old=d.s.job
        self.assertIsNotNone(d.s._direct_owner_runtime.executing)
        self.assertIsNone(app.native_c_prior()) # Host has not seen the native task id
        with self.h.lock:
            turn=app.ingress._active_turn
            self.assertTrue(turn.accepted);self.assertFalse(turn.veto.is_set())
            req=dict(turn.header);cancel=cancel_message(req,turn.reserved)
        # A structurally valid but different nonce/manifest must NEVER
        # cancel the actual already-transferred native reservation.
        for wrong in (dict(cancel,nonce="0"*64),dict(cancel,target_set_hash="1"*64),dict(cancel,header_hash="2"*64)):
            asyncio.run_coroutine_threadsafe(d.s.receive(json.dumps(dict(type=EVENT,data=wrong))),self.factory.loop).result(timeout=2.)
            self.assertIs(d.s.job,old);self.assertFalse(old.done())
        self.assertFalse(d.commands)
        # Real independent A final is already admitted behind this still
        # unclaimed C. Stopping C must not revoke that FIFO neighbour.
        self.assertTrue(self.h.native_first_text(self.binding.owner,"chat",1))
        self.assertTrue(self.h.native_first_stop(self.binding.owner,req["task_id"],req["revision"]))
        self.eventually(lambda:old.done())
        self.assertFalse(d.commands)
        self.assertIsNone(d.s._direct_owner_runtime.executing)
        # The formerly delayed claim is genuinely stale and may not
        # resurrect the exact canceled task or interfere with unrelated A.
        self.factory.loop.call_soon_threadsafe(proc.writer.push,dict(type="first_decision",data=d.held_claim))
        self.hold_before_input=False
        self.eventually(lambda:any(r.get("route")=="A" and r["status"]=="answer" and r["text"]=="synthetic answer"
                                   for r in app.view()["records"]))
        self.assertEqual(len(d.posts),2)
        self.assertFalse(d.commands)
        self.assertIsNone(app.native_c_prior())
        self.assertTrue(self.consent.revoke(self.binding.owner))
        self.eventually(lambda:proc.stopped)


    def test_delayed_exact_old_Stop_cannot_stop_new_revision_using_same_native_number(self):
        self.assertTrue(self.consent.enable(self.binding.owner))
        proc=self.launches[0];d=proc.device;app=self.h._native_first_application
        self.submit("computer first","computer_verified")
        prior=app.native_c_prior();self.assertEqual(prior.revision,1)
        original=proc.owner.send;gate=asyncio.Event();waiting=threading.Event()
        delayed=[]
        async def hold_old_stop(kind,data):
            old_numeric=kind=="kouwen.speech.cancel" and data.get("scope")=="task"
            old_typed=kind==EVENT and data.get("op")=="cancel" and data.get("request_id")==prior.request_id
            if old_numeric or old_typed:
                delayed.append((kind,data));waiting.set();await gate.wait()
            return await original(kind,data)
        with patch.object(proc.owner,"send",side_effect=hold_old_stop):
            # The old exact Stop is initiated while rev1 is still selected.
            # Delay the actual outgoing typed message, not a fabricated
            # session state; the following real C revision can advance.
            self.assertTrue(self.h.native_first_stop(self.binding.owner,prior.task_id,1))
            self.eventually(waiting.is_set)
            self.hold_before_input=True;d.frame_color="green"
            self.assertTrue(self.h.native_first_text(self.binding.owner,"computer revise",1))
            self.eventually(lambda:d.at_input.is_set() and app.native_c_prior() is not None
                            and app.native_c_prior().revision==2)
            latest=app.native_c_prior();job=d.s.job
            self.assertEqual((latest.task_id,latest.native_task_id),(prior.task_id,prior.native_task_id))
            self.assertFalse(job.done())
            n=len(proc.processed_cancels)
            self.factory.loop.call_soon_threadsafe(gate.set)
            self.eventually(lambda:len(proc.processed_cancels)>n)
            self.assertIs(d.s.job,job)
            self.assertFalse(job.done(),"late old revision Stop cancelled current native job")
            self.hold_before_input=False
            self.factory.loop.call_soon_threadsafe(d.input_release.set)
            self.eventually(lambda:any(r["requestId"]==latest.request_id and r["status"]=="computer_verified"
                                      for r in app.view()["records"]))
            self.assertEqual([r["line"] for r in d.commands if r["line"].startswith("click")],
                             ["click 160 90 left","click 240 90 left"])
            self.assertEqual(len(d.posts),4)
            self.assertEqual(len(delayed),1)
        self.assertTrue(self.consent.revoke(self.binding.owner))
        self.eventually(lambda:proc.stopped)


    def test_exact_retained_Stop_after_native_release_retires_real_old_witness(self):
        from computer_engine.runtime.native_handoff_wire import KIND,native_channel
        from computer_engine.runtime.active_c_handoff import handoffs
        self.hold_reobserve=True;self.hold_before_input=True
        self.assertTrue(self.consent.enable(self.binding.owner))
        proc=self.launches[0];d=proc.device;app=self.h._native_first_application
        self.assertTrue(self.h.native_first_text(self.binding.owner,"computer first",1))
        self.eventually(lambda:d.at_input.is_set() and app.native_c_prior() is not None)
        prior=app.native_c_prior();old=d.s.job
        self.assertTrue(self.h.native_first_text(self.binding.owner,"computer revise",1))
        self.eventually(lambda:d.release_packet is not None and app.ingress._kept_c
                        and any(k.confirmed for k in app.ingress._kept_c.values()))
        self.assertTrue(old.done());self.assertIsNone(d.s._direct_owner_runtime.executing)
        self.assertFalse(d.commands)
        async def native_release():
            rb=d.release_packet["binding"];at=d.at+.1
            async def send(kind,data):
                await d.s.receive(json.dumps(dict(type=kind,id="fixture",session=d.s.id,ts=at,data=data)))
            await send("computer.input.nack",dict(scope="user-input",released=[],cmd_ids=[],kouwen_handoff=rb))
            await send(KIND,dict(v=1,op="release_receipt",binding=rb,receipt=dict(session=d.s.id,
                handoff_seq=rb["handoff_seq"],handoff_id=rb["handoff_id"],status="released",
                at=at,frame_floor=d.seq,cancelled_cmd_ids=[],released=[])))
            await d.frame("yellow",at+.1)
        asyncio.run_coroutine_threadsafe(native_release(),self.factory.loop).result(timeout=2.)
        self.eventually(lambda:d.held_reobserve is not None)
        self.assertEqual(d.held_reobserve["status"],"ready")
        active=handoffs(d.s)[(prior.profile_ref,prior.task_id)]
        self.assertEqual(active.phase,"ready")
        before=len(proc.processed_cancels)
        self.assertTrue(self.h.native_first_stop(self.binding.owner,prior.task_id,prior.revision+1))
        self.eventually(lambda:len(proc.processed_cancels)>before)
        self.assertEqual(active.phase,"cancelled")
        lane=native_channel(d.s)
        self.assertTrue(lane is None or not lane.live())
        self.assertFalse(app.ingress._kept_c)
        self.factory.loop.call_soon_threadsafe(proc.writer.push,dict(type="first_decision",data=d.held_reobserve))
        self.hold_before_input=False
        self.submit("chat","answer")
        self.submit("professional","dsh_submitted")
        self.assertEqual(len(d.posts),4)
        self.assertFalse(d.commands)
        self.assertFalse(app.ingress._kept_c)
        self.assertEqual(app.native_c_prior(),prior)
        self.assertTrue(self.consent.revoke(self.binding.owner))
        self.eventually(lambda:proc.stopped)


class RestrictedInstalledV2(InstalledV2Joint):
    dsh_enabled=False
    input="none"

    def test_restricted_owner_does_not_dispatch_or_offer_d(self):
        self.assertIsNone(self.factory.selected().dsh_receiver)
        self.assertTrue(self.consent.enable(self.binding.owner))
        app=self.h._native_first_application
        self.assertIsNone(app.dsh)
        proc=self.launches[0]
        req=self.submit("chat","answer")
        self.assertEqual(req["targets"], [])
        self.assertIsNone(req["direct_grant"]["dsh_configuration"])
        before=len(proc.device.posts)
        self.assertTrue(self.h.native_first_text(self.binding.owner,"unauthorized professional",1))
        self.eventually(lambda:len(proc.device.posts)>before)
        self.eventually(lambda:app.ingress._active_turn is None)
        self.assertEqual(self.dsh_calls,[])
        self.assertFalse(delegation.native_owned_tasks(self.h.assistant,self.h.dsh_project))
        self.assertEqual([c for c in proc.device.commands if c["line"].startswith(("click","scroll","type"))],[])
        self.assertIsNone(proc.error)

for _name in dir(launcher_fixture.InstalledLaunch):
    if _name.startswith("test_"):setattr(InstalledV2Joint,_name,None)

for _name in dir(InstalledV2Joint):
    if _name.startswith("test_"):setattr(RestrictedInstalledV2,_name,None)
