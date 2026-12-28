"""Existing App pipe and ComputerSession owner WebSocket extension.

Python endpoint tests; the intermediate Rust serde/forwarding is a synthetic
fixture here. No Rust build, real provider, screen, OS input or DSH Session.
"""
import asyncio
import json
import time
import unittest
from unittest.mock import patch
from freefall.config import Config
from computer_engine.runtime.first_decision_ipc import (EVENT,FirstOwnerIPC,reserve_message,
    request_message,valid_reply_wire,digest)
from computer_engine.runtime.native_control import NativePipeOwner,input_control
from computer_engine.runtime.session import ComputerSession
from computer_engine.runtime.unified_route import Binding

class Writer:
    def __init__(self):self.data=[];self.closed=False
    def write(self,b):self.data.append(b)
    async def drain(self):pass
    def close(self):self.closed=True
    async def wait_closed(self):pass

class WS:
    def __init__(self):self.messages=asyncio.Queue()
    async def send(self,raw):self.messages.put_nowait(json.loads(raw))
    async def close(self):pass

class NativeFirstPipeTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.reader=asyncio.StreamReader()
        self.writer=Writer()
        self.observed=[]
        self.pipe=NativePipeOwner(self.reader,self.writer,on_event=self.observed.append)
        await self.pipe.start(brain_url="ws://127.0.0.1:8765/v1/session",mode="dry-run")
        self.feed({"type":"ready","session":"original"})
        await self.pipe.poll()
        self.now=time.monotonic_ns()
        self.b=Binding("profile","task",1,"utt",1,1,1,4,"a"*32,"deepseek:deepseek-flash",
                   self.now+1_000_000_000,"fictional final")
        self.header=reserve_message(self.b,request_seq=1,clock_ref="owner-clock")
    async def asyncTearDown(self):
        self.reader.feed_eof()
        await self.pipe.close()
    def feed(self,value):self.reader.feed_data(json.dumps(value).encode()+b"\n")
    def reserved(self):
        return {"v":1,"op":"reserved","request_id":self.b.request_id,"nonce":"b"*64,
                "header_hash":digest(self.header),"frame_hash":None,"max_tokens":512}

    async def test_actual_python_pipe_and_same_owner_emits_unavailable(self):
        ws=WS()
        s=ComputerSession(Config(provider="fake",decider="fake",stt="fake",log_sessions=False),ws)
        self.addAsyncCleanup(s.close);s.owner=True
        lane=FirstOwnerIPC(session=s,generation=4,clock_ref="owner-clock",now_ns=lambda:self.now,
              channel_current=lambda:s.owner,prepare=lambda _:None,
              emit=lambda _:self.fail("wire must use original owner WebSocket"),
              accept_c=lambda *_:self.fail("no C task"))
        self.assertTrue(s.bind_first_ipc(lane,native_wire=True))
        await self.pipe.send(EVENT,self.header)
        req=json.loads(self.writer.data[-1])
        self.assertEqual(req,{"kind":"input","event":{"type":"first_decision","request":self.header}})
        # Synthetic forwarding at the same two actual endpoint boundaries.
        # The new Rust typed bridge has its own pending compile/test.
        with patch.object(s,"brain",side_effect=AssertionError("no model owner fallback")):
            await s.receive(json.dumps({"type":EVENT,"data":req["event"]["request"]}))
            while True:
                reply=await asyncio.wait_for(ws.messages.get(),.5)
                if reply["type"]==EVENT:break
        self.assertEqual(reply["session"],s.id)
        self.assertEqual(reply["data"]["op"],"unavailable")
        self.feed({"type":"first_decision","data":reply["data"]})
        received=await self.pipe.poll()
        self.assertEqual(received["data"]["header_hash"],digest(self.header))
        self.assertTrue(valid_reply_wire(received["data"]))

    async def test_private_pipe_accepts_only_typed_first_wire(self):
        before=len(self.writer.data)
        for bad in (dict(self.header,api_key="fixture"),dict(self.header,request_seq=0),
                    dict(self.header,text="unauthorized field"),dict(self.header,frame="raw")):
            with self.assertRaises(ValueError):await self.pipe.send(EVENT,bad)
        self.assertEqual(len(self.writer.data),before)
        req=request_message(self.header,self.reserved(),self.b.final_text)
        await self.pipe.send(EVENT,req)
        self.assertEqual(json.loads(self.writer.data[-1])["event"]["request"],req)
        # Old typed speech path preserved exactly.
        self.assertEqual(input_control("kouwen.speech.start",{"id":"old-u"}),
                         {"kind":"input","event":{"type":"speech_start","id":"old-u"}})
    async def test_capture_hint_is_exact_local_metadata_not_speech_or_model(self):
        data={"generation":1,"ordinal":2,"active":True}
        await self.pipe.send("kouwen.capture.hint",data)
        self.assertEqual(json.loads(self.writer.data[-1]),{"kind":"input","event":{"type":"capture_hint",**data}})
        for bad in (dict(data,ordinal=0),dict(data,active=1),dict(data,text="not permitted")):
            with self.assertRaises(ValueError):await self.pipe.send("kouwen.capture.hint",bad)
    async def test_no_raw_C_command_and_missing_terminal_rejected(self):
        r={"v":1,"op":"receipt","request_id":self.b.request_id,"nonce":"b"*64,
           "header_hash":digest(self.header),"status":"completed","model_terminal":True,
           "route":"C","goal":"fixture","relation":"new","proposal_hash":"c"*64}
        self.assertTrue(valid_reply_wire(r))
        self.assertFalse(valid_reply_wire(dict(r,model_terminal=False)))
        self.feed({"type":"first_decision","data":dict(r,proposal="click 2 3")})
        with self.assertRaises(ValueError):await self.pipe.poll()
        self.assertTrue(self.pipe.closed)
    async def test_stopping_pipe_drops_late_first_ack(self):
        await self.pipe.begin_stop()
        before=len(self.writer.data)
        with self.assertRaises(RuntimeError):await self.pipe.send(EVENT,self.header)
        self.assertEqual(len(self.writer.data),before)
        self.feed({"type":"first_decision","data":self.reserved()})
        self.assertIsNone(await self.pipe.poll())
        self.assertFalse(self.pipe.ready)

if __name__=="__main__":unittest.main()
