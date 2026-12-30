"""Original CompanionHost final gate + real Python native pipe, fictional peer.

No microphone, real provider, desktop input or DSH Session. The peer supplies
test-only already authenticated-owner proposals; the strict owner/real
provider and Rust transport have independent suites.
"""
import asyncio
from dataclasses import replace
import json
import threading
import time
import unittest
from types import SimpleNamespace

from computer_engine.runtime.first_decision_ipc import EVENT,digest
from computer_engine.runtime.native_control import NativePipeOwner
from desktop.assistant.first_decision_host import (HostFirstIngress,HostFirstProjection,HostTaskSelection,
    OfficialDshExecutionAdapter,DshDispatchReceipt)
from desktop.assistant.ordinary_audio_consent import ListeningFinal
from desktop.assistant.persistent_interaction_consent import InteractionScope,InteractionReceiver
from desktop.qa.native_official_companion_text import CompanionHost

class Writer:
    def __init__(self):self.items=asyncio.Queue();self.closed=False
    def write(self,b):self.items.put_nowait(json.loads(b))
    async def drain(self):pass
    def close(self):self.closed=True
    async def wait_closed(self):pass

class Source:
    def __init__(self,owner):
        self.owner=owner
        self.token=object()
        self.spent=set()
    def claim_listening_final(self,owner,receipt):
        if owner is not self.owner or receipt.source is not self or receipt.token is not self.token or receipt in self.spent:
            return False
        self.spent.add(receipt)
        return True

class ConversationProjectionBounds(unittest.TestCase):
    def test_overlay_success_only_suppresses_notification_but_keeps_full_details(self):
        host=SimpleNamespace(lock=threading.RLock(),assistant=object(),dsh_project=None,_closing=False,
            task=None,_local_reply=None,_dsh_task=None,_task_matches=lambda _:False,phase="done",detail="old")
        projection=HostFirstProjection(host)
        def ticket(i):
            rid=f"{i:032x}"
            return SimpleNamespace(profile=host.assistant,project=None,
                binding=SimpleNamespace(task_id=rid,request_id=rid,revision=1),input=SimpleNamespace(text="合成问题"))
        t=ticket(1)
        projection.report(t,"route_hint","A")
        self.assertTrue(projection.publish_answer(t,"完整答案","ready",overlay_presented=True))
        self.assertEqual(projection.view(),())
        self.assertEqual(projection.conversation()[0]["text"],"完整答案")
        self.assertEqual(host.detail,"old") # no conventional local-chat bubble
        q=ticket(2)
        self.assertTrue(projection.publish_answer(q,"未成功展示，完整答案","ready"))
        self.assertEqual(projection.view()[0]["text"],"未成功展示，完整答案")
        self.assertEqual(len(projection.conversation()),2)
        from desktop.assistant.native_c_trial import C_TRIAL_GOAL_CONTINUOUS
        fallback=ticket(3)
        # The actual v2 Host Binding has no native frame; its scope and
        # authenticated reserve's frame hash, not a fabricated Host frame,
        # establish the selected screen presentation mode.
        fallback.scope=SimpleNamespace(c_trial=C_TRIAL_GOAL_CONTINUOUS,screen="selected-display")
        fallback.binding.frame_identity=None
        prior_detail=host.detail
        projection.report(fallback,"route_hint","A")
        projection.report(fallback,"answer_delta","合成未完成正文")
        self.assertFalse(any("合成未完成正文" in row["text"] for row in projection.view()))
        self.assertTrue(projection.publish_answer(fallback,"示例正文","ready"))
        self.assertEqual(host.detail,prior_detail)
        self.assertFalse(any("示例正文" in row["text"] for row in projection.view()))
        self.assertTrue(any(row["text"]=="示例正文" for row in projection.conversation()))
    def test_whole_answer_history_bounded_by_count_and_utf8_without_truncation(self):
        from desktop.assistant.first_decision_host import CONVERSATION_LIMIT,CONVERSATION_BYTES
        host=SimpleNamespace(lock=threading.RLock(),assistant=object(),dsh_project=None,_closing=False,
            task=None,_local_reply=None,_dsh_task=None,_task_matches=lambda _:False,phase="done")
        projection=HostFirstProjection(host)
        def ticket(i):
            rid=f"{i:032x}"
            return SimpleNamespace(profile=host.assistant,project=None,
                binding=SimpleNamespace(task_id=rid,request_id=rid,revision=1),input=SimpleNamespace(text="合成问题"))
        for i in range(CONVERSATION_LIMIT+5):
            t=ticket(i)
            projection.report(t,"route_hint","A")
            projection.report(t,"answer_delta","未核实")
            self.assertFalse(any(r["requestId"]==t.binding.request_id for r in projection.conversation()))
            self.assertTrue(projection.publish_answer(t,"完整回答","ready"))
        rows=projection.conversation()
        self.assertEqual(len(projection.view()),3)
        self.assertEqual(len(rows),CONVERSATION_LIMIT)
        self.assertEqual(rows[0]["requestId"],ticket(5).binding.request_id)
        projection.clear()
        answer="完整中文"*1000  # 12KiB and never reduced to a recent-context preview
        for i in range(20):
            self.assertTrue(projection.publish_answer(ticket(i),answer,"ready"))
        rows=projection.conversation()
        self.assertLess(len(rows),20)
        self.assertEqual(rows[-1]["requestId"],ticket(19).binding.request_id)
        self.assertTrue(all(r["text"]==answer for r in rows))
        self.assertLessEqual(len(json.dumps(rows,ensure_ascii=False).encode()),CONVERSATION_BYTES+2)
        host.assistant=object()
        self.assertEqual(projection.conversation(),())
        self.assertTrue(projection.publish_answer(ticket(20),"新作用域","ready"))
        self.assertEqual(len(projection.conversation()),1)

class HostFirstTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.gateway=SimpleNamespace(is_loopback_fixture=True,voice_preview=False,listening_native=False,
                   ask=lambda *_:self.fail("old D preview must not be used"))
        self.profile=SimpleNamespace(local_model=None)
        self.host=CompanionHost(self.profile,dsh=self.gateway,dsh_text_only=True)
        self.host._measure_native_first=self._testMethodName=="test_optional_aggregate_actual_host_boundary"
        self.owner=object()
        self.source=Source(self.owner)
        self.controller=SimpleNamespace(_source=self.source,_approval=SimpleNamespace(activation=None))
        self.host._listening_fixture=self.controller
        rec=InteractionReceiver("fixture","https://fixture.invalid/model","a"*64)
        self.scope=InteractionScope(rec,rec,screen="selected-display",input="selected-display")
        self.reader=asyncio.StreamReader();self.writer=Writer()
        self.pipe=NativePipeOwner(self.reader,self.writer)
        await self.pipe.start(brain_url="ws://127.0.0.1:8765/v1/session",mode="dry-run")
        self.assertEqual((await self.writer.items.get())["kind"],"open")
        self.feed({"type":"ready","session":"original"})
        await self.pipe.poll()
        self.projection=HostFirstProjection(self.host)
        self.selections={};self.responses={};self.reserve_headers={};self.requests=[];self.accepts=[]
        self.results={};self.dsh_calls=[];self.ended=[];self.cancelled=[];self.cancel_receipts={}
        self.authorized=set();self.rejected=set();self.deferred=set();self.provider_ready=True
        self.ordinal=0;self.pending_response={}
        def selected():return self.scope
        def bind(a,scope):
            # Synthetic actual Host task reservation. Never invokes DSH.
            self.assertTrue(self.host.lock._is_owned())
            route,relation,ref,*_=self.responses[a.text]
            allowed=frozenset({("A",None),(route,relation)}) if route!="A" else frozenset({("A",None)})
            target=object()
            self.selections[a.request_id]=(target,a.text,scope)
            return HostTaskSelection(target,"profile",None,"task-"+a.request_id,1,7,"deepseek:deepseek-flash",
                                     ref,allowed,512,want_frame=scope.screen!="none")
        def current(ticket):
            ref=self.selections.get(ticket.binding.request_id)
            return (ref is not None and ref[0] is ticket.selection.target and ref[1]==ticket.binding.final_text
                    and self.provider_ready and ticket.binding.authority_epoch==7)
        def authorize(ticket,r,a):
            self.assertTrue(self.host.lock._is_owned())
            self.assertEqual(ticket.binding.request_id,r["request_id"])
            self.assertEqual(a["header_hash"],r["header_hash"])
            if ticket.binding.request_id in self.rejected:return False
            self.authorized.add(ticket.binding.request_id)
            return True
        async def official_new(ticket,goal,session_ref,still_current):
            self.assertIsNone(session_ref);self.assertTrue(still_current())
            self.dsh_calls.append(("new",ticket.binding.task_id,goal,None))
            return DshDispatchReceipt("submitted","session-"+"1"*32)
        async def official_continue(ticket,goal,session_ref,still_current):
            self.assertTrue(still_current())
            self.dsh_calls.append(("continue",ticket.binding.task_id,goal,session_ref))
            return DshDispatchReceipt("submitted",session_ref)
        async def official_revise(ticket,goal,session_ref,still_current):
            self.assertTrue(still_current())
            self.dsh_calls.append(("revise",ticket.binding.task_id,goal,session_ref))
            return DshDispatchReceipt("submitted",session_ref)
        dsh=OfficialDshExecutionAdapter(new=official_new,continue_=official_continue,
                                       revise=official_revise,current=current)
        self.bridge=HostFirstIngress(self.host,self.gateway,pipe=self.pipe,loop=asyncio.get_running_loop(),
            owner_generation=4,clock_ref="host-clock",ttl_ns=1_000_000_000,
            selected=selected,provider_ready=lambda scope:self.provider_ready,os_permission=lambda _:True,
            bind_input=bind,current=current,authorize=authorize,publish_answer=self.projection.publish_answer,
            report=self.projection.report,finish_input=lambda a,s,reason:self.ended.append((a.request_id,reason)),
            dsh_executor=dsh)
        self.binding=self.bridge.native_binding()
        self.pipe.on_event=lambda event:self.bridge.on_native_event(4,event)
        async def pump():
            while await self.pipe.poll() is not False:pass
        self.pump=asyncio.create_task(pump())
        self.peer=asyncio.create_task(self.run_peer())

    async def asyncTearDown(self):
        await self.bridge.close()
        self.reader.feed_eof()
        await self.pipe.close()
        self.peer.cancel()
        await asyncio.gather(self.peer,self.pump,return_exceptions=True)

    def feed(self,value):
        self.reader.feed_data(json.dumps(value).encode()+b"\n")
    def owner_reply(self,data):
        self.feed({"type":"first_decision","data":data})
    def final(self,text,route="A",relation=None,session_ref=None,*,frame=True,stall=False):
        self.responses[text]=(route,relation,session_ref,frame,stall)
        self.ordinal+=1
        r=ListeningFinal(self.source,self.source.token,1,2,self.ordinal,text)
        ok=self.host._accept_listening_fixture(self.controller,self.owner,r,self.binding.admit)
        return ok,r

    async def run_peer(self):
        while True:
            control=await self.writer.items.get()
            if control["kind"]!="input":continue
            data=control["event"]["request"];op=data["op"];rid=data["request_id"]
            if op=="reserve":
                self.assertTrue(self.bridge.authoritative_reservation(data))
                self.assertFalse(self.bridge.authoritative_reservation(dict(data,deadline_ns=data["deadline_ns"]+1)))
                self.assertNotIn("text",data);self.assertNotIn("context",data)
                self.reserve_headers[rid]=data
                text=self.selections[rid][1]
                response=self.responses[text]
                base={"v":1,"request_id":rid,"nonce":"d"*64,"header_hash":digest(data)}
                self.owner_reply(dict(base,op="reserved",max_tokens=512,
                              frame_hash="e"*64 if response[3] and data["want_frame"] else None))
            else:
                base={k:data[k] for k in ("v","request_id","nonce","header_hash")}
                if op=="request":
                    self.requests.append(data)
                    self.owner_reply(dict(base,op="submitted",local_only=True))
                    route,relation,ref,frame,stall=self.responses[data["text"]]
                    self.owner_reply(dict(base,op="provisional",route=route))
                    body=(dict(disposition="ready",answer="A from the actual receipt fixture") if route=="A"
                            else dict(relation=relation,goal="resolved fixture task"))
                    if route=="A":
                        self.owner_reply(dict(base,op="provisional",delta="A from the "))
                        self.owner_reply(dict(base,op="provisional",delta="actual receipt fixture"))
                    if route=="C":body["proposal_hash"]="f"*64
                    r=dict(base,op="receipt",status="completed",model_terminal=True,route=route,**body)
                    self.results[rid]=r
                    if not stall:self.owner_reply(r)
                elif op=="accept":
                    self.assertIn(rid,self.authorized)
                    r=self.results[rid]
                    self.assertEqual(data["receipt_hash"],digest(r))
                    self.accepts.append(data)
                    if rid in self.deferred:
                        self.owner_reply(dict(base,op="deferred",route="C",local_only=True))
                        continue
                    ref=self.responses[self.selections[rid][1]][2] if r["route"]=="D" and r["relation"]!="new" else None
                    self.owner_reply(dict(base,op="claimed",route=r["route"],local_only=True,dsh_session_ref=ref))
                elif op=="cancel":
                    self.cancelled.append(rid)
                    if rid in self.cancel_receipts:self.cancel_receipts[rid].set()
                    self.owner_reply(dict(base,op="retired",local_only=True))

    async def wait(self,n):
        async with asyncio.timeout(1):
            while len(self.ended)<n:await asyncio.sleep(.001)

    async def test_optional_aggregate_actual_host_boundary(self):
        for index,(text,route,relation) in enumerate((
                ("private synthetic text","A",None),("private scope","C","new"),("private session","D","new"))):
            self.assertTrue(self.final(text,route,relation)[0])
            await self.wait(index+1)
        report=self.bridge.performance_snapshot()
        self.assertEqual(report["evidence"],"local-host-observation")
        voice=report["sources"]["voice"]
        for stage in ("admitted","drive","requestWritten","submitted"):
            self.assertEqual(voice["counts"][stage],3,stage)
        for stage in ("publishedA","scheduledC","submittedD"):
            self.assertEqual(voice["counts"][stage],1,stage)
        self.assertEqual(voice["durations"]["queue"]["n"],3)
        self.assertEqual(report["sources"]["text"]["counts"]["submitted"],0)
        raw=json.dumps(report)
        for secret in ("private synthetic text","private scope","private session",
                       "fixture.invalid",next(iter(self.reserve_headers))):self.assertNotIn(secret,raw)

    async def test_multibyte_provisional_overflow_never_claimed(self):
        self.assertTrue(self.final("bounded",stall=True)[0])
        async with asyncio.timeout(1):
            while not self.results:await asyncio.sleep(.001)
        receipt=next(iter(self.results.values()))
        base={k:receipt[k] for k in ("v","request_id","nonce","header_hash")}
        for _ in range(2):
            self.owner_reply(dict(base,op="provisional",delta="声"*2800))
        await self.wait(1)
        self.assertFalse(self.accepts)
        self.assertEqual(self.projection.view()[-1]["text"],"")

    async def test_actual_final_gate_A_body_and_duplicate_no_second_model(self):
        ok,receipt=self.final("first")
        self.assertTrue(ok)
        self.assertFalse(self.host._accept_listening_fixture(self.controller,self.owner,receipt,self.binding.admit))
        self.assertFalse(self.bridge.admit(receipt)) # defensive direct replay
        await self.wait(1)
        self.assertEqual(self.host.detail,"A from the actual receipt fixture")
        self.assertEqual(self.host._reply_source,"local_chat")
        self.assertEqual(self.projection.view()[-1]["text"],self.host.detail)
        self.assertEqual(len(self.requests),1)
        self.assertEqual(len(self.accepts),1)
        self.assertEqual(self.dsh_calls,[])
        self.assertNotIn("token",json.dumps(self.reserve_headers))
        self.assertEqual(self.ended[0][1],"claimed")

    async def test_A_does_not_hide_other_D_status(self):
        # Fictional pre-existing visible task; the first A request may not
        # overwrite the original task's phase/detail/stop context.
        old=SimpleNamespace(project=self.host.dsh_project)
        self.host._dsh_task=old;self.host._dsh_profile=self.profile
        self.host.phase="thinking";self.host.detail="existing D task"
        self.assertTrue(self.final("answer while another task")[0])
        await self.wait(1)
        self.assertIs(self.host._dsh_task,old)
        self.assertEqual((self.host.phase,self.host.detail),("thinking","existing D task"))
        self.assertEqual(self.projection.view()[-1]["text"],"A from the actual receipt fixture")
        self.assertEqual(self.dsh_calls,[])

    async def test_only_D_claim_dispatches_original_adapter_same_session(self):
        session="session-"+"3"*32
        for i,(relation,ref) in enumerate((("new",None),("continue",session),("revise",session))):
            self.assertTrue(self.final("D "+relation,"D",relation,ref)[0])
            await self.wait(i+1)
        self.assertEqual([x[0] for x in self.dsh_calls],["new","continue","revise"])
        self.assertEqual([x[3] for x in self.dsh_calls],[None,session,session])
        self.assertEqual(len(self.accepts),3)
        self.assertEqual(len(self.requests),3)
        self.assertEqual([h["request_seq"] for h in self.reserve_headers.values()],[1,2,3])

    async def test_missing_frame_C_never_authorizes_or_dispatches(self):
        self.assertTrue(self.final("visual unavailable","C","new",frame=False)[0])
        await self.wait(1)
        self.assertEqual(self.accepts,[])
        self.assertEqual(self.authorized,set())
        self.assertEqual(self.dsh_calls,[])
        async with asyncio.timeout(.5):
            while not self.cancelled:await asyncio.sleep(.001)
        self.assertTrue(self.final("visual with owner scope","C","new")[0])
        await self.wait(2)
        self.assertEqual(len(self.accepts),1)
        self.assertEqual(self.projection.view()[-1]["status"],"computer_scheduled")
        self.assertEqual(self.dsh_calls,[])

    async def test_target_stop_independent_and_late_receipt_ignored(self):
        self.assertTrue(self.final("pending answer",stall=True)[0])
        async with asyncio.timeout(.5):
            while not self.requests:await asyncio.sleep(.001)
        first=next(iter(self.reserve_headers));header=self.reserve_headers[first]
        self.assertTrue(self.bridge.stop(header["task_id"],header["revision"]))
        self.assertTrue(self.final("another A")[0])
        await self.wait(2)
        self.owner_reply(self.results[first]) # late exact old request
        await asyncio.sleep(.02)
        self.assertEqual(len(self.accepts),1)
        self.assertNotEqual(self.accepts[0]["request_id"],first)
        self.assertIn(first,self.cancelled)
        self.assertEqual(len(self.requests),2)
        self.assertEqual(self.projection.view()[-1]["text"],"A from the actual receipt fixture")

    async def test_mute_source_epoch_does_not_withdraw_an_admitted_reply(self):
        self.assertTrue(self.final("accepted before mute",stall=True)[0])
        async with asyncio.timeout(.5):
            while not self.requests:await asyncio.sleep(.001)
        # Source change only: the actual Host task reservation stays current.
        self.controller._source=Source(self.owner)
        rid=self.requests[0]["request_id"]
        self.owner_reply(self.results[rid])
        await self.wait(1)
        self.assertEqual(self.host.detail,"A from the actual receipt fixture")
        self.assertEqual(len(self.requests),1)

    async def test_provider_not_ready_or_receipt_authority_denied_no_effect(self):
        self.provider_ready=False
        self.assertFalse(self.final("unavailable")[0])
        self.assertEqual(self.requests,[])
        self.provider_ready=True
        ok,_=self.final("denied D","D","new",stall=True)
        self.assertTrue(ok)
        async with asyncio.timeout(.5):
            while not self.requests:await asyncio.sleep(.001)
        rid=self.requests[-1]["request_id"];self.rejected.add(rid)
        self.cancel_receipts[rid]=asyncio.Event()
        self.owner_reply(self.results[rid])
        await self.wait(1)
        # The Host retirement and the paired reader consuming the exact
        # transmitted Cancel are independent scheduling boundaries.
        await asyncio.wait_for(self.cancel_receipts[rid].wait(),.5)
        self.assertEqual(self.accepts,[])
        self.assertEqual(self.dsh_calls,[])
        self.assertIn(rid,self.cancelled)

    async def test_fifo_exact_final_queue_and_no_early_model_or_rebind(self):
        self.assertTrue(self.final("first A",stall=True)[0])
        async with asyncio.timeout(.5):
            while not self.requests:await asyncio.sleep(.001)
        first=self.requests[0]["request_id"]
        self.assertTrue(self.final("second A")[0]);self.assertTrue(self.final("third A")[0])
        await asyncio.sleep(.03)
        self.assertEqual(len(self.requests),1)
        queued=[t for t in self.bridge._turns.values() if t.ticket.binding.request_id!=first]
        self.assertEqual(len(queued),2)
        self.assertEqual([t.ticket.binding.final_text for t in queued],["second A","third A"])
        self.assertTrue(all(t.task is None and not self.bridge.authoritative_reservation(t.header) for t in queued))
        self.assertEqual([x["status"] for x in self.projection.view()[-2:]],["queued","queued"])
        original=[t.header.copy() for t in queued]
        self.owner_reply(self.results[first])
        await self.wait(3)
        self.assertEqual([r["text"] for r in self.requests],["first A","second A","third A"])
        self.assertEqual([self.reserve_headers[h["request_id"]] for h in original],original)
        self.assertEqual([h["request_seq"] for h in self.reserve_headers.values()],[1,2,3])
        self.assertEqual(len(self.accepts),3);self.assertEqual(self.dsh_calls,[])

    async def test_queued_stale_target_and_exact_stop_never_model_submit(self):
        self.assertTrue(self.final("active A",stall=True)[0])
        async with asyncio.timeout(.5):
            while not self.requests:await asyncio.sleep(.001)
        first=self.requests[0]["request_id"]
        self.assertTrue(self.final("stale selected task")[0])
        self.assertTrue(self.final("withdraw this exact task")[0])
        stale,stopped=[t for t in self.bridge._turns.values() if t.ticket.binding.request_id!=first]
        self.selections.pop(stale.ticket.binding.request_id)
        self.assertTrue(self.bridge.stop(stopped.ticket.binding.task_id,stopped.ticket.binding.revision))
        async with asyncio.timeout(.5):
            while not self.ended:await asyncio.sleep(.001)
        self.assertEqual(self.ended[0],(stopped.ticket.binding.request_id,"retired"))
        self.assertEqual(len(self.requests),1)
        self.owner_reply(self.results[first])
        await self.wait(3)
        self.assertEqual(len(self.requests),1)
        self.assertEqual(len(self.accepts),1)
        view=self.projection.view()
        self.assertEqual(sum(x["status"]=="queue_retired" for x in view),2)
        self.assertTrue(self.final("next fresh A")[0]);await self.wait(4)
        self.assertEqual([r["text"] for r in self.requests],["active A","next fresh A"])

    async def test_queue_resource_bound_not_lifetime_quota_and_close_releases_all(self):
        self.assertTrue(self.final("first waiting",stall=True)[0])
        async with asyncio.timeout(.5):
            while not self.requests:await asyncio.sleep(.001)
        for i in range(7):self.assertTrue(self.final("waiting "+str(i))[0])
        self.assertFalse(self.final("overflow")[0])
        self.assertEqual(len(self.bridge._turns),8)
        first=self.requests[0]["request_id"]
        self.owner_reply(self.results[first])
        await self.wait(8)
        self.assertEqual(len(self.requests),8)
        self.assertTrue(self.final("later after eight",stall=True)[0])
        async with asyncio.timeout(.5):
            while len(self.requests)<9:await asyncio.sleep(.001)
        self.assertTrue(self.final("queued at shutdown")[0])
        await self.bridge.close()
        self.assertEqual(len(self.bridge._turns),0)
        self.assertEqual(len(self.requests),9)
        self.assertEqual(len(self.ended),10)

    async def test_deferred_C_not_claimed_or_retried(self):
        self.assertTrue(self.final("active C correction","C","new",stall=True)[0])
        async with asyncio.timeout(.5):
            while not self.requests:await asyncio.sleep(.001)
        rid=self.requests[0]["request_id"]
        self.deferred.add(rid)
        self.owner_reply(self.results[rid])
        await self.wait(1)
        self.assertEqual(self.ended,[(rid,"deferred")])
        self.assertEqual(self.projection.view()[-1]["status"],"computer_deferred")
        self.assertEqual(len(self.requests),1)
        self.assertEqual(self.dsh_calls,[])
        self.assertNotIn(rid,self.cancelled)

class FullHostOwnerTests(unittest.IsolatedAsyncioTestCase):
    async def test_original_final_gate_through_real_owner_C_scheduler(self):
        await self._run_actual_owner("C")

    async def test_original_final_gate_A_on_actual_provider_without_brain(self):
        await self._run_actual_owner("A")

    async def _run_actual_owner(self,route):
        # Same public C regression fixture: actual Session/Brain/parser/gate
        # and independent synthetic ACK/frame, plus actual Host gate/pipe.
        import httpx
        from unittest.mock import patch
        from freefall.providers import _http
        from computer_engine.runtime.session import ComputerSession
        from computer_engine.runtime.frame_lease import FrameLease
        from computer_engine.runtime.first_decision import FirstDecisionAttempt
        from computer_engine.runtime.first_decision_ipc import FirstOwnerIPC,OwnerReservation
        from computer_engine.runtime.unified_route import Authority
        from tests.test_c_scheduler_regression import Fixture,VERBS,URL,event

        f=Fixture(ComputerSession);s=f.s
        self.addAsyncCleanup(s.close)
        no_external=patch.object(httpx.AsyncHTTPTransport,"handle_async_request",
                                 side_effect=AssertionError("no real HTTP"))
        no_external.start();self.addCleanup(no_external.stop)
        reader=asyncio.StreamReader();writer=Writer()
        pipe=NativePipeOwner(reader,writer)
        self.addAsyncCleanup(pipe.close)
        await pipe.start(brain_url="ws://127.0.0.1:8765/v1/session",mode="drive",drive_selected=True)
        await writer.items.get()
        def feed(data):reader.feed_data(json.dumps(data).encode()+b"\n")
        feed({"type":"ready","session":s.id});await pipe.poll()
        old_send=f.ws.send
        async def original_native_wire(raw):
            v=json.loads(raw)
            if v["type"]==EVENT:
                # Rust forwarding is simulated at the real transport
                # boundaries; its own typed tests compile separately.
                feed({"type":"first_decision","data":v["data"]})
            else:await old_send(raw)
        f.ws.send=original_native_wire
        gateway=SimpleNamespace(is_loopback_fixture=True,listening_native=False,voice_preview=False)
        profile=SimpleNamespace(local_model=None)
        host=CompanionHost(profile,dsh=gateway,dsh_text_only=True)
        owner=object();source=Source(owner)
        controller=SimpleNamespace(_source=source,_approval=SimpleNamespace(activation=None))
        host._listening_fixture=controller
        rec=InteractionReceiver("fixture","https://fixture.invalid/model","a"*64)
        scope=InteractionScope(rec,rec,screen="selected-display",input="selected-display")
        projection=HostFirstProjection(host)
        tickets={};finished=[];reserved=[];scheduled=[];transfers=[]
        def bind(a,selected):
            sel=HostTaskSelection(object(),"profile",None,"task-"+a.request_id,1,1,f.provider.name,
                     None,frozenset({("A",None),("C","new")}),512,want_frame=True)
            tickets[a.request_id]=sel
            return sel
        def current(t):return tickets.get(t.binding.request_id) is t.selection
        def authorize(t,r,ack):
            b=f.authorities[t.binding.request_id].binding
            self.assertEqual(r["route"],route)
            self.assertEqual(b.task_id,t.binding.task_id)
            self.assertEqual(b.final_text,t.binding.final_text)
            self.assertIsNotNone(ack["frame_hash"])
            f.authorities[b.request_id]=replace(f.authorities[b.request_id],accepted_relation="new" if route=="C" else None)
            return True
        bridge=HostFirstIngress(host,gateway,pipe=pipe,loop=asyncio.get_running_loop(),
            owner_generation=1,clock_ref="host",ttl_ns=1_000_000_000,selected=lambda:scope,
            provider_ready=lambda _:True,os_permission=lambda _:True,bind_input=bind,current=current,
            authorize=authorize,publish_answer=projection.publish_answer,report=projection.report,
            finish_input=lambda a,sel,reason:finished.append((a.request_id,reason)),now_ns=lambda:f.now)
        self.addAsyncCleanup(bridge.close)
        pipe.on_event=lambda e:bridge.on_native_event(1,e)
        async def pump():
            while await pipe.poll() is not False:pass
        pumper=asyncio.create_task(pump())
        async def native_forward():
            while True:
                control=await writer.items.get()
                if control["kind"]=="input":
                    await s.receive(json.dumps({"type":EVENT,"data":control["event"]["request"]}))
        native=asyncio.create_task(native_forward())
        def prepare(h):
            self.assertTrue(bridge.authoritative_reservation(h))
            rid=h["request_id"]
            def still_current(header,bound):
                if not bridge.authoritative_reservation(header):return False
                # The synthetic original Host already authorized this exact
                # immutable input scope at reserve, before model construction.
                if bound is not None and rid not in f.authorities:
                    f.authorities[rid]=Authority(bound,model_allowed=True,image_allowed=True,
                        computer_allowed=True,input_allowed=True,dsh_allowed=False)
                return bound is None or f.task_live(bound)
            def make(b,ctx,stop,consume,on_route,on_text):
                f.authorities[rid]=Authority(b,model_allowed=True,image_allowed=True,
                    computer_allowed=True,input_allowed=True,dsh_allowed=False)
                lease=FrameLease(b,ring=s.ring,mailbox=f.box,authority=lambda:f.authority(b),
                    now_ns=lambda:f.now,clock_ref="host",max_age_ns=100,target_current=lambda *_:True)
                return FirstDecisionAttempt(b,f.provider,session=s,verbs=VERBS,frame_lease=lease,
                    reserve_once=consume,authority=f.authority,owner_current=lambda *_:still_current(h,b),
                    now_ns=lambda:f.now,stop=stop,max_tokens=512,on_route=on_route,on_text=on_text)
            def finish(reason):
                self.assertEqual(f.ws.commands,[])
                transfers.append(reason);return True
            reserved.append(h)
            return OwnerReservation(f.provider,s,f.identity,512,False,still_current,f.authority,make,finish)
        async def accept_c(r,c,barrier):
            f.claims[c.decision.binding.request_id]=c
            result=await f.schedule(r,c,execution_barrier=barrier)
            scheduled.append(result)
            self.assertEqual(f.ws.commands,[])
            return result.status=="scheduled"
        lane=FirstOwnerIPC(session=s,generation=1,clock_ref="host",now_ns=lambda:f.now,
                          channel_current=lambda:s.owner,prepare=prepare,emit=lambda _:None,accept_c=accept_c)
        self.assertTrue(s.bind_first_ipc(lane,native_wire=True))
        async def http(req):
            f.requests.append(json.loads(await req.aread()))
            body=('{"v":1,"route":"C","relation":"new","goal":"fixture","proposal":"click 500 500"}\n'
                  if route=="C" else '{"v":1,"route":"A","disposition":"ready"}\nactual first-stream fixture answer')
            return httpx.Response(200,headers={"content-type":"text/event-stream"},
                         content=event(body)+event(reason="stop")+b"data: [DONE]\n\n")
        try:
            async with httpx.AsyncClient(transport=httpx.MockTransport(http)) as client:
                with patch.object(_http,"client",return_value=client):
                    receipt=ListeningFinal(source,source.token,1,1,1,"fictional final through original Host")
                    self.assertTrue(host._accept_listening_fixture(controller,owner,receipt,bridge.native_binding().admit))
                    async with asyncio.timeout(1):
                        while not finished:await asyncio.sleep(.001)
                    if route=="C":
                        self.assertEqual(len(scheduled),1)
                        await scheduled[0].job
            self.assertEqual(len(f.requests),1)
            self.assertEqual(finished[0][1],"claimed")
            if route=="C":
                self.assertEqual(len(f.brains),1)
                self.assertIs(f.brains[0].provider,f.provider)
                self.assertEqual(len(f.ws.commands),1)
                self.assertEqual(transfers,["transferred"])
                self.assertEqual(projection.view()[-1]["status"],"computer_scheduled")
                self.assertIsNotNone(f.brains[0]._kouwen_session_seed._proof)
            else:
                self.assertEqual(scheduled,[])
                self.assertEqual(f.brains,[])
                self.assertEqual(f.ws.commands,[])
                self.assertEqual(transfers,["retired"])
                self.assertEqual(host.detail,"actual first-stream fixture answer")
                self.assertEqual(projection.view()[-1]["status"],"answer")
        finally:
            reader.feed_eof()
            native.cancel()
            await asyncio.gather(native,pumper,return_exceptions=True)


if __name__=="__main__":unittest.main()
