"""Actual original ComputerSession / FirstOwnerIPC and keyless relay.
The authenticated private peer is simulated in memory; neither a remote
provider, new Brain, native device, task, socket nor DSH Session is run.
"""
import asyncio,json,time,unittest
from freefall.config import Config
from computer_engine.runtime.session import ComputerSession
from computer_engine.runtime.first_decision_ipc import (EVENT,FirstOwnerIPC,reserve_message,request_message,accept_message)
from computer_engine.runtime.unified_route import Binding,Authority
from computer_engine.runtime import keyless_provider_wire as wire
from computer_engine.runtime.keyless_first_provider import (BrainFirstProviderRelay,OfficialPairedTextProvider,keyless_reservation)
from computer_engine.runtime.first_decision import no_frame_first_prompt
from computer_engine.runtime.native_control import input_control

class WS:
    def __init__(self):self.messages=asyncio.Queue()
    async def send(self,raw):self.messages.put_nowait(json.loads(raw))
    async def close(self):pass

class KeylessFirstRelay(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.ws=WS();self.s=ComputerSession(Config(provider="fake",decider="fake",stt="fake",
            log_sessions=False,app_notes=False,max_tokens=512),self.ws)
        self.s.owner=True;self.s.platform="linux";self.addAsyncCleanup(self.s.close)
        self.relay=BrainFirstProviderRelay(self.s);self.assertTrue(self.s.bind_first_provider_relay(self.relay))
        self.profiles=[];self.live=True;self.provider=None;self.header=None
        self.lane=FirstOwnerIPC(session=self.s,generation=4,clock_ref="owner-clock",now_ns=time.monotonic_ns,
            channel_current=lambda:self.s.owner,prepare=self.prepare,emit=lambda _:None,
            accept_c=lambda *_:self.fail("no C visual route"))
        self.assertTrue(self.s.bind_first_ipc(self.lane,native_wire=True))
    def prepare(self,h):
        self.header=h
        p=keyless_reservation(self.s,self.relay,h,configuration="d"*64,max_tokens=512,context_allowed=False,
            current=lambda header,b:self.live and self.s.owner and header==self.header,
            authority=lambda b:Authority(b,model_allowed=self.live),
            finish=lambda _:True,now_ns=time.monotonic_ns)
        if p:self.provider=p.provider
        return p
    async def event(self,kind,op):
        while True:
            item=await asyncio.wait_for(self.ws.messages.get(),1.)
            if item.get("type")==kind and item["data"].get("op")==op:return item["data"]
    async def send(self,kind,data):
        await self.s.receive(json.dumps({"type":kind,"data":data},ensure_ascii=False))
    async def start(self,want_frame=False):
        self.b=Binding("profile","task",1,"utt",1,1,1,4,"a"*32,OfficialPairedTextProvider.NAME,
                       time.monotonic_ns()+3_000_000_000,"fictional final")
        h=reserve_message(self.b,request_seq=1,clock_ref="owner-clock",want_frame=want_frame)
        await self.send(EVENT,h)
        if want_frame:return await self.event(EVENT,"unavailable")
        r=await self.event(EVENT,"reserved")
        await self.send(EVENT,request_message(h,r,self.b.final_text))
        q=await self.event(wire.EVENT,"request")
        self.assertTrue(wire.valid_from_brain(q));self.assertTrue(wire.same_ticket(q,r))
        self.assertEqual(q["system"],no_frame_first_prompt())
        self.assertEqual(json.loads(q["text"]),{"utterance":"fictional final"})
        self.assertTrue(self.provider.strict_action_stream);self.assertFalse(self.provider.supports_images)
        self.assertIsNone(self.provider._key)
        return h,r
    async def test_true_terminal_only_after_actual_relay_exhaustion(self):
        h,r=await self.start()
        self.assertFalse(self.provider.timing.full_completion_verified)
        delta='{"v":1,"route":"A","disposition":"ready"}\nfictional answer'
        data=wire.envelope(r,"delta",seq=1,text=delta)
        self.assertEqual(input_control(wire.EVENT,data)["event"]["type"],"first_provider")
        with self.assertRaises(ValueError):input_control(wire.EVENT,dict(data,api_key="fixture"))
        await self.send(wire.EVENT,data)
        await self.event(EVENT,"provisional")
        self.assertFalse(self.provider.timing.full_completion_verified)
        await self.send(wire.EVENT,wire.envelope(r,"terminal",seq=2,reason="stop"))
        receipt=await self.event(EVENT,"receipt")
        self.assertEqual(receipt["status"],"completed")
        self.assertEqual(receipt["answer"],"fictional answer")
        self.assertTrue(self.provider.timing.full_completion_verified)
        await self.send(EVENT,accept_message(h,r,receipt))
        self.assertEqual((await self.event(EVENT,"claimed"))["route"],"A")
    async def test_truncated_model_never_completed(self):
        h,r=await self.start()
        await self.send(wire.EVENT,wire.envelope(r,"delta",seq=1,text='{"v":1,"route":"A","disposition":"ready"}\npartial'))
        await self.send(wire.EVENT,wire.envelope(r,"error",seq=2,status="unknown"))
        receipt=await self.event(EVENT,"receipt")
        self.assertEqual(receipt["status"],"unknown")
        self.assertFalse(receipt["model_terminal"]);self.assertFalse(self.provider.timing.full_completion_verified)
    async def test_wrong_sequence_never_completed(self):
        h,r=await self.start()
        await self.send(wire.EVENT,wire.envelope(r,"delta",seq=2,text="wrong sequence"))
        receipt=await self.event(EVENT,"receipt")
        self.assertEqual(receipt["status"],"unknown");self.assertFalse(self.provider.timing.full_completion_verified)
    async def test_wanted_frame_never_downgraded(self):
        r=await self.start(want_frame=True)
        self.assertEqual(r["op"],"unavailable");self.assertIsNone(self.provider)



class HostProviderRelay(unittest.IsolatedAsyncioTestCase):
    async def test_queued_or_mutated_provider_request_no_dispatch_and_terminal_once(self):
        import threading
        from types import SimpleNamespace
        from computer_engine.runtime.first_decision_ipc import digest
        from computer_engine.runtime.native_control import NativePipeOwner
        from desktop.assistant.official_owner_access import OfficialOwnerAccess
        from desktop.assistant.first_decision_host import HostFirstIngress,_Turn
        from desktop.assistant.official_first_provider_relay import OfficialFirstProviderRelay
        class Writer:
            def __init__(self):self.values=[]
            def write(self,data):self.values.append(json.loads(data))
            async def drain(self):pass
            def close(self):pass
            async def wait_closed(self):pass
        reader=asyncio.StreamReader();writer=Writer();pipe=NativePipeOwner(reader,writer)
        pipe.ready=True;pipe.closed=False;pipe.opened=True
        gateway=object();profile=object()
        b=Binding("profile","task",1,"utt",1,1,1,4,"b"*32,OfficialPairedTextProvider.NAME,
                  time.monotonic_ns()+3_000_000_000,"fictional final")
        h=reserve_message(b,request_seq=1,clock_ref="owner-clock")
        a={"v":1,"op":"reserved","request_id":b.request_id,"nonce":"b"*64,
           "header_hash":digest(h),"frame_hash":None,"max_tokens":512}
        ticket=SimpleNamespace(binding=b,profile=profile,project="project",
            input=SimpleNamespace(offline_intent=False),selection=SimpleNamespace(context=""),scope=SimpleNamespace(c_trial=None,model_receiver=SimpleNamespace(configuration="d"*64)))
        turn=_Turn(ticket,h,reserved=a,request_sent=True)
        i=object.__new__(HostFirstIngress)
        i._physical_detached=False
        i.gateway=gateway;i.pipe=pipe;i.loop=asyncio.get_running_loop();i.generation=4
        i.host=SimpleNamespace(lock=threading.RLock(),_closing=False,dsh=gateway,
                              assistant=profile,dsh_project="project")
        i._closed=False;i._now=time.monotonic_ns;i._current=lambda t:t is ticket
        i._turns={b.request_id:turn};i._active_turn=None
        access=object.__new__(OfficialOwnerAccess);access.link=gateway
        calls=[];withdrawals=[]
        def first_stream(binding,**kw):
            calls.append(binding)
            if not kw["current"]() or not kw["admit"]():raise RuntimeError("unaccepted software fixture")
            yield {"kind":"delta","text":"fixture part"}
            yield {"kind":"finish","reason":"stop"}
        access.first_stream=first_stream
        access.retire=lambda request_id,op:withdrawals.append((request_id,op))
        relay=OfficialFirstProviderRelay(i,access)
        request=wire.envelope(a,"request",configuration="d"*64,max_tokens=512,
            system=no_frame_first_prompt(),text='{"utterance":"fictional final"}')
        event=lambda value:{"type":"first_provider","data":value}
        self.assertTrue(relay.on_event(4,event(request)))
        self.assertFalse(turn.provider_started);self.assertFalse(calls)
        i._active_turn=turn
        self.assertTrue(relay.on_event(4,event(dict(request,system="extra prompt"))))
        self.assertTrue(relay.on_event(4,event(dict(request,text='{"utterance":"tampered"}'))))
        self.assertFalse(turn.provider_started);self.assertFalse(calls)
        self.assertTrue(relay.on_event(4,event(request)))
        for _ in range(100):
            if relay.active is None:break
            await asyncio.sleep(.01)
        self.assertIsNone(relay.active)
        self.assertEqual(calls,[h]);self.assertTrue(turn.provider_admitted)
        self.assertEqual([m["event"]["data"]["op"] for m in writer.values],["delta","terminal"])
        self.assertTrue(relay.on_event(4,event(request)))
        self.assertEqual(calls,[h]);self.assertFalse(withdrawals)

if __name__=="__main__":unittest.main()
