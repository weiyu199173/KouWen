"""First-model IPC through the actual ComputerSession owner, synthetic HTTP only.

The public fixture does not impersonate an official keyless provider lease.
It injects an already-reserved in-memory provider on the original owner lane;
a missing official lease returns unavailable. No DSH session or OS input.
"""
import asyncio
from dataclasses import replace
from hashlib import sha256
import json
import time
import unittest
from unittest.mock import patch

import httpx
from PIL import Image
from freefall.capture import encode_jpeg
from freefall.commands import NORM1000
from freefall.config import Config
from freefall.providers import _http
from freefall.providers.deepseek import DeepSeekProvider
from freefall.types import Frame

from computer_engine.runtime.first_decision import FirstDecisionAttempt
from computer_engine.runtime.first_decision_ipc import (EVENT,FirstOwnerIPC,OwnerReservation,
    reserve_message,request_message,accept_message,cancel_message)
from computer_engine.runtime.frame_contract import FrameIdentity,FrameMapping,FrameMailbox
from computer_engine.runtime.frame_lease import FrameLease
from computer_engine.runtime.session import ComputerSession
from computer_engine.runtime.unified_route import Authority,Binding

URL="https://first-ipc.invalid"
A='{"v":1,"route":"A","disposition":"ready"}\nfixture A answer'
C='{"v":1,"route":"C","relation":"new","goal":"fixture C","proposal":"click 500 500"}\n'
D='{"v":1,"route":"D","relation":"continue","goal":"fixture D"}\n'
def event(content=None,reason=None):
    return b"data: "+json.dumps({"choices":[{"index":0,"delta":{} if content is None else {"content":content},
                 "finish_reason":reason}]}).encode()+b"\n\n"
DONE=b"data: [DONE]\n\n"
VERBS=frozenset(("click","press","type"))

class Bytes(httpx.AsyncByteStream):
    def __init__(self,parts,stall=False):
        self.parts,self.stall=parts,stall
        self.waiting=asyncio.Event()
        self.closed=False
    async def __aiter__(self):
        for item in self.parts:yield item
        if self.stall:
            self.waiting.set()
            await asyncio.Event().wait()
    async def aclose(self):self.closed=True

class ReplyQueueTests(unittest.IsolatedAsyncioTestCase):
    async def test_merge_only_exact_adjacent_text_and_preserve_control_order(self):
        from computer_engine.runtime.first_decision_ipc import FirstReplyQueue
        base=dict(v=2,op="provisional",request_id="1"*32,nonce="2"*64,
                  header_hash="3"*64,target_set_hash="4"*64)
        q=FirstReplyQueue(maxsize=5)
        first=dict(base,delta="一")
        self.assertFalse(q.put_nowait(first))
        self.assertTrue(q.put_nowait(dict(base,delta="二\n")))
        # No mutation of the already-validated caller's packet.
        self.assertEqual(first["delta"],"一")
        hint=dict(base,route="A")
        self.assertFalse(q.put_nowait(hint))
        self.assertFalse(q.put_nowait(dict(base,delta="三")))
        other=dict(base,nonce="5"*64,delta="四")
        self.assertFalse(q.put_nowait(other))
        self.assertTrue(q.put_nowait(dict(other,delta="五")))
        terminal=dict(base,op="receipt",status="completed",model_terminal=True,route="A",disposition="ready",answer="raw")
        self.assertFalse(q.put_nowait(terminal))
        with self.assertRaises(asyncio.QueueFull):q.put_nowait(dict(base,delta="不得跨过终稿合并"))
        self.assertEqual([await q.get() for _ in range(5)],[dict(base,delta="一二\n"),hint,
                         dict(base,delta="三"),dict(other,delta="四五"),terminal])

    async def test_no_merge_of_control_or_different_target_or_unbounded_payload(self):
        from computer_engine.runtime.first_decision_ipc import FirstReplyQueue
        base=dict(v=2,op="provisional",request_id="1"*32,nonce="2"*64,
                  header_hash="3"*64,target_set_hash="4"*64)
        for field,value in (("request_id","5"*32),("nonce","5"*64),("header_hash","5"*64),("target_set_hash","5"*64)):
            q=FirstReplyQueue(maxsize=1)
            original=dict(base,delta="x")
            q.put_nowait(original)
            with self.assertRaises(asyncio.QueueFull):
                q.put_nowait({**original,field:value})
            self.assertEqual(await q.get(),original)
        q=FirstReplyQueue(maxsize=1)
        first=dict(base,delta="a"*FirstReplyQueue.MERGE_BYTES)
        q.put_nowait(first)
        with self.assertRaises(asyncio.QueueFull):q.put_nowait(dict(base,delta="b"))
        self.assertEqual(await q.get(),first)


class FirstIPCTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.no_external=patch.object(httpx.AsyncHTTPTransport,"handle_async_request",
                                      side_effect=AssertionError("no external HTTP"))
        self.no_external.start()
        self.s=ComputerSession(Config(provider="deepseek:deepseek-flash",decider="fake",stt="fake",
            log_sessions=False,app_notes=False,coordinate_space=NORM1000,max_tokens=512))
        self.addAsyncCleanup(self.s.close)
        # Explicit fictional authentication on actual owner session.
        self.s.owner=True;self.s.platform="linux"
        self.now=time.monotonic_ns()
        self.clock="fixture-monotonic"
        self.generation=4
        jpg=encode_jpeg(Image.new("RGB",(320,180),"blue"))
        self.frame=self.s.ring.push(Frame(jpg,320,180,0.0,
                            meta={"meta_received":True,"captured":1.0,"client_ts":1.01}))
        self.ident=FrameIdentity(self.generation,2,"scope","source",self.clock,self.frame.seq,self.now-1_000_000,
               FrameMapping("display",1,640,360,320,180,(0,0,640,360)),sha256(jpg).hexdigest())
        self.box=FrameMailbox(self.ident.epoch)
        self.assertTrue(self.box.publish(self.ident,received_ns=self.now,now_clock_ref=self.clock))
        self.providers={};self.grants={};self.responses={};self.streams={};self.frames={};self.host_headers={}
        self.finish=[];self.out=[];self.requests=[];self.c_brains=[]
        self.channel=True
        self.provider_available=True
        self.transfer_ok=True
        self.c_barriers=[]
        self.counter=0
        self.ipc=FirstOwnerIPC(session=self.s,generation=self.generation,clock_ref=self.clock,
              now_ns=lambda:self.now,channel_current=lambda:self.channel and self.s.owner,
              prepare=self.prepare,emit=self.out.append,accept_c=self.accept_c)
        self.assertTrue(self.s.bind_first_ipc(self.ipc))
        async def handle(req):
            self.assertEqual(str(req.url),URL+"/chat/completions")
            body=json.loads(await req.aread())
            self.requests.append(body)
            content=body["messages"][-1]["content"]
            raw=content[-1]["text"] if isinstance(content,list) else content
            text=json.loads(raw)["utterance"]
            parts,stall=self.responses[text]
            stream=Bytes(parts,stall)
            self.streams[text]=stream
            return httpx.Response(200,headers={"content-type":"text/event-stream"},stream=stream)
        self.client=httpx.AsyncClient(transport=httpx.MockTransport(handle))
        self.addAsyncCleanup(self.client.aclose)
        self.mock_client=patch.object(_http,"client",return_value=self.client)
        self.mock_client.start()
    async def asyncTearDown(self):
        await self.ipc.close()
        self.mock_client.stop()
        self.no_external.stop()

    def authority(self,b):
        g=self.grants[b.request_id]
        return Authority(b,model_allowed=g["active"],image_allowed=g["image"],
              computer_allowed=g["input"],input_allowed=g["input"],dsh_allowed=g["dsh"],
              dsh_create_allowed=g["create"],accepted_relation=g["relation"])

    def prepare(self,h):
        if not self.provider_available:return None
        rid=h["request_id"]
        if self.host_headers.get(rid)!=h:return None
        p=self.providers[rid];g=self.grants[rid]
        if not g["active"]:return None
        identity=self.ident if h["want_frame"] and g["image"] else None
        def current(header,binding):
            return (self.channel and self.s.owner and header==h and self.grants[rid]["active"]
                    and p is self.providers[rid] and (binding is None or binding.authority_epoch==g["epoch"]))
        def make(b,ctx,stop,consume,route_cb,text_cb):
            from computer_engine.runtime.multi_target_wire import bind_targets
            lease=(FrameLease(b,ring=self.s.ring,mailbox=self.box,authority=lambda:self.authority(b),
                  now_ns=lambda:self.now,clock_ref=self.clock,max_age_ns=5_000_000_000,
                  target_current=lambda *_:self.grants[rid]["image"]) if identity is not None else None)
            self.frames[rid]=lease
            verbs=VERBS if identity is not None and g["input"] else frozenset()
            return FirstDecisionAttempt(b,p,session=self.s,verbs=verbs,frame_lease=lease,
                  reserve_once=consume,authority=self.authority,
                  owner_current=lambda bound,provider,owner,brain,space,cap,actual_verbs:
                      current(h,bound) and provider is p and owner is self.s and brain is None
                      and space==NORM1000 and cap==512 and actual_verbs==verbs,
                  now_ns=lambda:self.now,stop=stop,max_tokens=512,
                  minimal_context=ctx,context_allowed=h["context_allowed"],
                  on_route=route_cb,on_text=text_cb,target_set=bind_targets(h,b,ctx) if h["v"]==2 else None)
        def finish(reason):
            self.finish.append((rid,reason))
            return self.transfer_ok if reason=="transferred" else True
        def accept_authority(selected,result):
            return (h["v"]==2 and self.grants[rid]["active"] and result.decision.binding.request_id==rid
                    and (selected["relation"] is None or selected["relation"]==g["relation"]))
        return OwnerReservation(p,self.s,identity,512,True,current,self.authority,make,finish,
                                accept_authority if h["v"]==2 else None)

    async def accept_c(self,result,claim,barrier):
        b=claim.decision.binding
        # Synthetic trusted original Host task mapping now, not at reserve.
        native=self.s.tasks.add(b.final_text,activate=True)
        self.s.current=native.id;self.s.user_tasks.add(native.id)
        brain=result.adopt_c(claim,owner_current=lambda r,c,brain:
              self.grants[b.request_id]["active"] and self.s.current==native.id,
              install_seed=lambda brain,c,l: self.c_brains.append((brain,c,l)) is None)
        if brain is None:return False
        self.c_barriers.append(barrier)
        # This protocol fixture never posts input. Still bind the same
        # barrier contract required by the actual gated scheduler.
        return barrier.bind(lambda:result.lease.cancel())

    def setup_request(self,body,*,image=True,input=False,relation="new",dsh_ref=None,stall=False,terminal=True):
        self.counter+=1;rid=format(self.counter,"032x")
        text="fictional content "+rid
        provider=DeepSeekProvider("deepseek-flash","fixture-only",URL)
        provider.strict_action_stream=True
        self.providers[rid]=provider  # already-reserved original model instance; not a new Brain
        self.grants[rid]={"active":True,"image":image,"input":input,"dsh":True,
                          "create":True,"relation":relation,"epoch":7}
        self.responses[text]=([event(body),event(reason="stop"),DONE] if terminal else [event(body),DONE],stall)
        b=Binding("profile","task-"+rid,1,"utt-"+rid,1,2,7,self.generation,rid,provider.name,
                  self.now+10_000_000_000,text,dsh_session_ref=dsh_ref)
        h=reserve_message(b,"fixture context",request_seq=self.counter,clock_ref=self.clock,context_allowed=True,want_frame=image)
        self.host_headers[rid]=dict(h)
        return b,h

    async def send(self,data):
        return await self.s.receive(json.dumps({"type":EVENT,"data":data}))
    async def receipt(self,rid):
        async with asyncio.timeout(1):
            while True:
                for r in self.out:
                    if r.get("request_id")==rid and r.get("op")=="receipt":return r
                await asyncio.sleep(.001)
    async def submit(self,b,h):
        a=await self.send(h)
        self.assertEqual(a["op"],"reserved")
        self.assertNotIn(b.final_text,json.dumps(h))
        self.assertNotIn("jpeg",json.dumps(a))
        req=request_message(h,a,b.final_text,"fixture context")
        self.assertIs(await self.send(dict(req,nonce="0"*64)),None)
        with patch.object(self.s,"brain",side_effect=AssertionError("pre-route brain")),\
             patch.object(self.s,"start",side_effect=AssertionError("old task entry")):
            ack=await self.send(req)
            self.assertEqual(ack["op"],"submitted")
            self.assertTrue(ack["local_only"])
            self.assertIsNone(await self.send(req))  # exact nonce one use
            r=await self.receipt(b.request_id)
        return a,r

    def setup_v2(self,route,alias="t2",rel="continue",image=True):
        from computer_engine.runtime.multi_target_route import ExecutionTarget,TargetSet
        from computer_engine.runtime import multi_target_wire as w
        obj=dict(v=2,route=route)
        if route=="A":obj["disposition"]="ready"
        else:obj.update(target=alias,relation=rel,goal="actual synthetic D goal")
        body=json.dumps(obj,separators=(",",":"))+"\n"+("same A response" if route=="A" else "")
        b,_=self.setup_request(body,image=image,input=False,relation=rel)
        e=TargetSet(b,(ExecutionTarget("new",b.task_id,1,frozenset({("D","new")})),
            ExecutionTarget("t1","task-one",3,frozenset({("D","revise")}),2,dsh_session_ref="session-"+"1"*32),
            ExecutionTarget("t2","task-two",4,frozenset({("D","continue")}),3,dsh_session_ref="session-"+"2"*32)))
        g=dict(configuration="a"*64,dsh_configuration="b"*64,screen="selected-display" if image else "none",
            input="none",allowed=[["A",None],["D","continue"],["D","new"],["D","revise"]])
        h=w.reserve_message(e,request_seq=self.counter,clock_ref=self.clock,direct=g)
        self.host_headers[b.request_id]=h
        return b,e,h

    async def test_v2_explicit_opt_in_one_actual_owner_A_D_claims(self):
        from computer_engine.runtime.multi_target_wire import HostTargetTransaction
        b,e,h=self.setup_v2("D")
        with self.assertRaises(ValueError):await self.send(h)
        self.assertEqual(self.requests,[])
        self.ipc._multi_target=True # test the actual explicit owner capability
        for i,(route,alias,rel) in enumerate((("D","t2","continue"),("D","new","new"),("A","t2","continue"))):
            if i:b,e,h=self.setup_v2(route,alias,rel)
            reserved=await self.send(h)
            tx=HostTargetTransaction(e,h);request=tx.request(reserved)
            self.assertIsNone(await self.send(dict(request,target_set_hash="0"*64)))
            with patch.object(self.s,"brain",side_effect=AssertionError("no competing Brain")):
                self.assertEqual((await self.send(request))["op"],"submitted")
                result=await self.receipt(b.request_id)
                self.assertEqual(result["route"],route)
                accept=tx.accept(result,now_ns=self.now,current=lambda *_:True)
                claimed=await self.send(accept)
                verified=tx.claim(claimed,now_ns=self.now,current=lambda *_:True)
            self.assertIsNotNone(verified);self.assertIs(verified.request_binding,b)
            if route=="A":self.assertEqual(verified.answer,"same A response");self.assertIsNone(verified.execution)
            else:
                self.assertEqual(verified.execution.task_id,e.target(alias).task_id)
                self.assertEqual(verified.execution.dsh_session_ref,e.target(alias).dsh_session_ref)
            self.assertIsNone(await self.send(accept))
            self.assertIsNone(self.frames[b.request_id].original_for_model())
        self.assertEqual(len(self.requests),3);self.assertEqual(self.c_brains,[])

    async def test_v2_wrong_target_accept_spends_exact_turn_no_D_claim(self):
        from computer_engine.runtime.multi_target_wire import HostTargetTransaction
        self.ipc._multi_target=True
        b,e,h=self.setup_v2("D")
        tx=HostTargetTransaction(e,h);r=await self.send(h)
        await self.send(tx.request(r));receipt=await self.receipt(b.request_id)
        accept=tx.accept(receipt,now_ns=self.now,current=lambda *_:True)
        wrong=dict(accept,target_alias="t1")
        self.assertIsNone(await self.send(wrong))
        self.assertIsNone(await self.send(accept))
        self.assertEqual(len(self.requests),1)
        self.assertIsNone(self.frames[b.request_id].original_for_model())

    async def test_A_D_same_model_without_brain_or_DSH_session(self):
        for body,relation,sref in ((A,"new","existing"),(D,"continue","existing")):
            b,h=self.setup_request(body,relation=relation,dsh_ref=sref,image=True,input=False)
            a,r=await self.submit(b,h)
            self.assertIsNotNone(a["frame_hash"])
            self.assertTrue(r["model_terminal"])
            self.assertEqual(r["route"],"A" if body==A else "D")
            claim=await self.send(accept_message(h,a,r))
            self.assertEqual(claim["op"],"claimed")
            self.assertTrue(claim["local_only"])
            self.assertEqual(claim["dsh_session_ref"],None if body==A else "existing")
            self.assertIsNone(await self.send(accept_message(h,a,r)))
            self.assertIsNone(await self.send(h))
            self.assertIsNone(self.frames[b.request_id].original_for_model())
        self.assertEqual(len(self.requests),2)
        self.assertEqual(len(self.c_brains),0)
        self.assertEqual(len(self.finish),2)

    def test_direct_selected_display_target_signature_exact_and_header_bound(self):
        from computer_engine.runtime.first_decision_ipc import direct_grant,valid_direct_grant,valid_header,digest
        b,h=self.setup_request(A,image=True)
        g=direct_grant("a"*64,None,"selected-display","none",{("A",None)},target_signature="c"*64)
        h=dict(h,direct_grant=g)
        self.assertTrue(valid_header(h));self.assertEqual(g["target_signature"],"c"*64)
        self.assertNotEqual(digest(h),digest(dict(h,direct_grant=dict(g,target_signature="d"*64))))
        self.assertNotEqual(digest(h),digest(dict(h,direct_grant={k:v for k,v in g.items() if k!="target_signature"})))
        for bad in (None,"", "A"*64,"c"*63,True):
            self.assertFalse(valid_direct_grant(dict(g,target_signature=bad)))
        for screen in ("none","selected-window"):
            self.assertFalse(valid_direct_grant(dict(g,screen=screen)))
            with self.assertRaises(ValueError):direct_grant("a"*64,None,screen,"none",{("A",None)},target_signature="c"*64)

    async def test_direct_reservation_requires_explicit_host_accept_authority(self):
        from computer_engine.runtime.first_decision_ipc import direct_grant,valid_request_wire
        b,h=self.setup_request(A,image=False)
        h=dict(h,direct_grant=direct_grant("a"*64,None,"none","none",frozenset({("A",None)})))
        self.host_headers[b.request_id]=dict(h)
        self.assertEqual((await self.send(h))["op"],"unavailable") # no direct receiver
        self.assertEqual(self.requests,[])
        called=[]
        old=self.ipc._prepare
        def prepare(h):
            return replace(old(h),accept_authority=lambda grant,result: called.append((grant,result.status)) or True)
        self.ipc._prepare=prepare
        def fresh():
            b,h=self.setup_request(A,image=False)
            h=dict(h,direct_grant=direct_grant("a"*64,None,"none","none",frozenset({("A",None)})))
            self.host_headers[b.request_id]=dict(h);return b,h
        b,h=fresh()
        a,r=await self.submit(b,h);m=accept_message(h,a,r)
        self.assertTrue(valid_request_wire(m))
        self.assertEqual(called,[]) # no model-only claim
        m["direct_accept"]["configuration"]="b"*64
        self.assertIsNone(await self.send(m))
        self.assertEqual(called,[])
        self.assertIsNone(await self.send(accept_message(h,a,r)))
        b,h=fresh()
        a,r=await self.submit(b,h);m=accept_message(h,a,r)
        claim=await self.send(m)
        self.assertEqual(claim["op"],"claimed")
        self.assertEqual(called,[(m["direct_accept"],"completed")])
        self.assertIsNone(await self.send(m))

    async def test_C_deferred_is_local_retirement_not_transfer(self):
        from computer_engine.runtime.c_scheduler import CDispatchReceipt
        from computer_engine.runtime.first_decision_ipc import valid_reply_wire
        b,h=self.setup_request(C,input=True)
        a,r=await self.submit(b,h)
        async def deferred(result,claim,barrier):
            self.assertFalse(barrier.bound)
            return CDispatchReceipt("deferred","fixture retained final only")
        self.ipc._accept_c=deferred
        ack=await self.send(accept_message(h,a,r))
        self.assertEqual(ack["op"],"deferred")
        self.assertEqual(ack["route"],"C")
        self.assertTrue(valid_reply_wire(ack))
        self.assertFalse(valid_reply_wire(dict(ack,route="A")))
        self.assertEqual(self.finish,[(b.request_id,"retired")])
        self.assertIsNone(self.frames[b.request_id].original_for_model())
        self.assertIsNone(await self.send(accept_message(h,a,r)))
        self.assertEqual(self.c_brains,[])
        self.assertEqual(len(self.requests),1)

    async def test_C_proposal_stays_owner_until_accepted(self):
        b,h=self.setup_request(C,input=True)
        a,r=await self.submit(b,h)
        self.assertEqual(r["route"],"C")
        self.assertIn("proposal_hash",r)
        self.assertNotIn("click 500 500",json.dumps(r))
        self.assertEqual(self.c_brains,[])
        m=accept_message(h,a,r)
        self.assertIsNone(await self.send(dict(m,receipt_hash="f"*64)))
        with patch.object(self.s,"brain",wraps=self.s.brain) as create:
            claim=await self.send(m)
            self.assertEqual(claim["op"],"claimed")
            self.assertEqual(create.call_count,1)
            self.assertIsNone(await self.send(m))
            self.assertEqual(create.call_count,1)
        self.assertEqual(len(self.c_brains),1)
        brain,original,lease=self.c_brains[0]
        self.assertIs(brain.provider,self.providers[b.request_id])
        self.assertIs(brain.ring,self.s.ring)
        self.assertEqual(brain.space,NORM1000)
        self.assertEqual(original.decision.proposal,"click 500 500")
        self.assertIs(lease.original_for_owner(),self.frame)
        self.assertEqual(self.finish,[(b.request_id,"transferred")])
        self.assertEqual(len(self.requests),1)

    async def test_async_C_accept_duplicate_or_cancel_before_transfer(self):
        b,h=self.setup_request(C,input=True);a,r=await self.submit(b,h)
        entered,release=asyncio.Event(),asyncio.Event()
        original=self.ipc._accept_c
        async def held(result,claim,barrier):
            self.assertTrue(await original(result,claim,barrier))
            entered.set();await release.wait()
            return True
        self.ipc._accept_c=held
        m=accept_message(h,a,r)
        first=asyncio.create_task(self.send(m))
        await asyncio.wait_for(entered.wait(),1)
        try:
            self.assertIsNone(await self.send(m))
            self.assertEqual((await self.send(cancel_message(h,a)))["op"],"retired")
        finally:release.set()
        self.assertIsNone(await first)
        self.assertFalse(await self.c_barriers[0].wait())
        self.assertNotIn((b.request_id,"transferred"),self.finish)

    async def test_C_without_current_authority_or_frame_never_claimed(self):
        for img,inp in ((False,True),(True,False)):
            b,h=self.setup_request(C,image=img,input=inp)
            a,r=await self.submit(b,h)
            self.assertEqual(r["status"],"blocked_visual")
            with self.assertRaises(ValueError):accept_message(h,a,r)
        self.assertEqual(self.c_brains,[])
        b,h=self.setup_request(C,input=True)
        a,r=await self.submit(b,h)
        self.grants[b.request_id]["input"]=False
        self.assertIsNone(await self.send(accept_message(h,a,r)))
        self.assertEqual(self.c_brains,[])

    async def test_missing_provider_and_tampered_header_or_text_no_POST(self):
        b,h=self.setup_request(A)
        self.provider_available=False
        r=await self.send(h)
        self.assertEqual(r["op"],"unavailable")
        self.assertIsNone(await self.send(h))
        self.provider_available=True
        b,h=self.setup_request(A)
        self.assertIsNone(await self.send(dict(h,clock_ref="other")))
        self.assertIsNone(await self.send(dict(h,owner_generation=self.generation+1)))
        a=await self.send(h)
        req=request_message(h,a,b.final_text,"fixture context")
        self.assertIsNone(await self.send(dict(req,text="different")))
        self.assertIsNone(await self.send(req))
        self.assertEqual(self.requests,[])

    async def test_exact_input_local_attempt_failure_is_not_admitted_without_timeout(self):
        from computer_engine.runtime.first_decision_ipc import valid_reply_wire
        b,h=self.setup_request(A)
        original=self.ipc._prepare
        self.ipc._prepare=lambda h:replace(original(h),make_attempt=lambda *_:None)
        a=await self.send(h)
        r=await self.send(request_message(h,a,b.final_text,"fixture context"))
        self.assertEqual(r["op"],"receipt")
        self.assertEqual(r["status"],"not_admitted")
        self.assertFalse(r["model_terminal"])
        self.assertTrue(valid_reply_wire(r))
        self.assertIsNone(await self.send(request_message(h,a,b.final_text,"fixture context")))
        self.assertEqual(self.requests,[])
        self.assertEqual(self.finish,[(b.request_id,"retired")])

    async def test_cancel_only_own_inflight_and_other_request_completes(self):
        b,h=self.setup_request(A,stall=True)
        a=await self.send(h)
        req=request_message(h,a,b.final_text,"fixture context")
        self.assertEqual((await self.send(req))["op"],"submitted")
        async with asyncio.timeout(1):
            while b.final_text not in self.streams:await asyncio.sleep(.001)
        await asyncio.wait_for(self.streams[b.final_text].waiting.wait(),.5)
        b2,h2=self.setup_request(D,relation="continue",dsh_ref="other")
        a2=await self.send(h2)
        retired=await self.send(cancel_message(h,a))
        self.assertEqual(retired["op"],"retired")
        self.assertTrue(retired["local_only"])
        self.assertEqual((await self.send(request_message(h2,a2,b2.final_text,"fixture context")))["op"],"submitted")
        r2=await self.receipt(b2.request_id)
        claim2=await self.send(accept_message(h2,a2,r2))
        self.assertEqual(claim2["dsh_session_ref"],"other")
        async with asyncio.timeout(1):
            while not self.streams[b.final_text].closed:await asyncio.sleep(.001)
        self.assertEqual(len(self.requests),2)
        self.assertIn((b.request_id,"retired"),self.finish)
        self.assertIn((b2.request_id,"retired"),self.finish)
        self.assertIsNone(self.frames[b.request_id].original_for_model())
        self.assertIsNone(await self.send(req))

    async def test_wrong_terminal_no_route_and_old_owner_boundary(self):
        b,h=self.setup_request(A,terminal=False)
        a,r=await self.submit(b,h)
        self.assertEqual(r["status"],"unknown")
        self.assertFalse(r["model_terminal"])
        self.assertNotIn("route",r)
        with self.assertRaises(ValueError):accept_message(h,a,r)
        self.s.owner=False
        b2,h2=self.setup_request(A)
        with self.assertRaises(ValueError):await self.send(h2)
        self.assertEqual(len(self.requests),1)

    async def test_duplicate_new_wire_fields_and_no_default_activation(self):
        b,h=self.setup_request(A)
        data=json.dumps(h)
        with self.assertRaises(ValueError):
            await self.s.receive('{"type":"'+EVENT+'","data":'+data[:-1]+',"request_id":"bad"}}')
        unbound=ComputerSession(Config(provider="fake",decider="fake",stt="fake",log_sessions=False))
        self.addAsyncCleanup(unbound.close)
        unbound.owner=True
        with self.assertRaises(ValueError):
            await unbound.receive(json.dumps({"type":EVENT,"data":h}))
        self.assertEqual(self.requests,[])

    async def test_provider_instance_exclusive_and_reserve_expiry(self):
        first,h=self.setup_request(A)
        ack=await self.send(h)
        second,h2=self.setup_request(A)
        self.providers[second.request_id]=self.providers[first.request_id]
        denied=await self.send(h2)
        self.assertEqual(denied["op"],"unavailable")
        self.assertEqual(self.requests,[])
        self.assertEqual((await self.send(cancel_message(h,ack)))["op"],"retired")
        b,h=self.setup_request(A)
        h["deadline_ns"]=self.now+5_000_000
        self.host_headers[b.request_id]=dict(h)
        ack=await self.send(h)
        self.assertEqual(ack["op"],"reserved")
        await asyncio.sleep(.02)
        self.assertIsNone(await self.send(request_message(h,ack,b.final_text,"fixture context")))
        self.assertEqual(self.requests,[])

    async def test_C_transfer_failure_is_not_claimed_or_retried(self):
        b,h=self.setup_request(C,input=True)
        a,r=await self.submit(b,h)
        self.transfer_ok=False
        m=accept_message(h,a,r)
        self.assertIsNone(await self.send(m))
        self.assertEqual(len(self.c_brains),1)  # fixture installed seed, never ran it
        self.assertEqual(len(self.c_barriers),1)
        self.assertFalse(await self.c_barriers[0].wait())
        self.assertIsNone(self.frames[b.request_id].original_for_owner())
        self.assertEqual(self.finish,[(b.request_id,"transferred")])
        self.assertIsNone(await self.send(m))
        self.assertEqual(len(self.requests),1)

    async def test_long_generation_sequence_and_expired_replay(self):
        # A short TTL ledger, not a lifetime request quota. Denied/missing
        # reservations still burn their sequence and never hit a model.
        self.provider_available=False
        first,h=self.setup_request(A)
        self.assertEqual((await self.send(h))["op"],"unavailable")
        for _ in range(4200):
            self.now+=11_000_000_000
            self.counter+=1
            rid=format(self.counter,"032x")
            b=replace(first,request_id=rid,deadline_ns=self.now+10_000_000_000)
            next_h=reserve_message(b,"fixture context",request_seq=self.counter,
                             clock_ref=self.clock,context_allowed=True,want_frame=False)
            self.assertEqual((await self.send(next_h))["op"],"unavailable")
        self.assertLessEqual(len(self.ipc._seen),1)
        self.assertIsNone(await self.send(dict(h,deadline_ns=self.now+10_000_000_000)))
        # Even if an ID is resubmitted at a new seq and deadline after TTL,
        # original immutable owner Host reservation rejects that renewal.
        self.provider_available=True
        self.counter+=1
        renewal=dict(h,request_seq=self.counter,deadline_ns=self.now+10_000_000_000)
        self.assertEqual((await self.send(renewal))["op"],"unavailable")
        # Legitimate new request in the same long-lived generation works.
        b,new_h=self.setup_request(A,image=False)
        self.assertEqual((await self.send(new_h))["op"],"reserved")
        self.assertEqual(self.requests,[])
        # Fresh sequence but same still-valid ID cannot be used before expiry.
        self.counter+=1
        self.assertIsNone(await self.send(dict(new_h,request_seq=self.counter)))

if __name__=="__main__":unittest.main()
