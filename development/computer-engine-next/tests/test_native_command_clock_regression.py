"""Actual one original direct C pipeline, synthetic native absolute ACK.

Uses the installed original DirectPermit/SessionBrain and strict SSE
MockTransport fixture. No hardware, real credentials, provider or additional
screen source. A deliberately stale capture with a newer *relative* timestamp
must not become proof. The next already available exact native observation
can establish the effect without a repeat model/planner/input.
"""
from __future__ import annotations
import asyncio,json,time
from unittest.mock import patch
from freefall.server.session import HEADER
from computer_engine.runtime.session import ComputerSession
from computer_engine.runtime.native_frame_factory import native_factory
from computer_engine.runtime.verified_readback import COMMAND_CLOCK_CAPABILITY,COMMAND_CLOCK_FIELD
from computer_engine.runtime.first_decision_ipc import accept_message
from tests import test_direct_owner_bootstrap_regression as fixture
from tests.test_direct_c_original_scheduler import jpeg

class ClockFixture(fixture.ActualDirectC):
    async def asyncSetUp(self):
        create=ComputerSession.create
        async def actual_create(s,data):
            d=dict(data);d["capabilities"]=[*d.get("capabilities",[]),COMMAND_CLOCK_CAPABILITY]
            return await create(s,d)
        with patch.object(ComputerSession,"create",actual_create):
            await super().asyncSetUp()
        self.ack_mode="valid";self.stale_capture=False;self.later_frame=False
        self.first_stamp=None;self.stale_seq=None;self.extra_frame=None
        self.initial_mono=native_factory(self.s).latest.captured_ns
        original=self.s.receive
        async def receive(msg):
            if isinstance(msg,bytes):return await original(msg)
            e=json.loads(msg)
            if e.get("type")=="computer.command.results":
                for r in e["data"]["results"]:
                    mono=time.monotonic_ns()
                    first=(self.first_stamp is None and self.commands and self.commands[-1]["line"].startswith("click"))
                    if first:self.first_stamp=mono
                    r[COMMAND_CLOCK_FIELD]=(None if self.ack_mode=="missing" and first else
                        dict(clock_ref=("linux-monotonic:"+"f"*64 if self.ack_mode=="wrong" and first else fixture.CLOCK),mono_ns=mono))
                msg=json.dumps(e)
            elif (e.get("type")=="media.frame.meta" and self.stale_capture and self.first_stamp is not None):
                g=e["data"]["kouwen_geometry"]
                g["captured_mono_ns"]=max(self.initial_mono,self.first_stamp-1)
                self.stale_seq=g["seq"];self.stale_capture=False
                msg=json.dumps(e)
                out=await original(msg)
                if self.later_frame:
                    async def next_frame():
                        await asyncio.sleep(.01)
                        self.seq+=1;self.at+=.15
                        await original(HEADER.pack(1,self.at+.01,self.seq)+jpeg("red"))
                        ng=dict(g,seq=self.seq,captured_mono_ns=time.monotonic_ns()-100,native_captured=self.at)
                        nd=dict(e["data"],seq=self.seq,captured=self.at,kouwen_geometry=ng)
                        await original(json.dumps(dict(e,ts=self.at+.02,data=nd)))
                    self.extra_frame=asyncio.create_task(next_frame())
                return out
            return await original(msg)
        self.s.receive=receive

# Do not duplicate the base fixture's independently targeted regressions.
for _name in dir(fixture.ActualDirectC):
    if _name.startswith("test_"):setattr(ClockFixture,_name,None)

class StrictAckTests(ClockFixture):
    async def run_click(self):
        b,h=self.header(1,{("A",None),("C","new")},scope="selected-display",input_scope="selected-display")
        r,res=await self.submit(b,h);self.assertEqual(res.get("route"),"C")
        await self.send(accept_message(h,r,res));self.assertEqual((await self.event("claimed"))["route"],"C")
        await asyncio.wait_for(self.s.job,5)
        if self.extra_frame is not None:await self.extra_frame
        clicks=[c for c in self.commands if c["line"].startswith("click")]
        self.assertEqual(len(clicks),1)
        return self.s.last_planned[1]._kouwen_session_seed

    async def test_actual_same_absolute_ack_and_proof(self):
        seed=await self.run_click()
        self.assertEqual(len(self.posts),2);self.assertIsNotNone(seed._proof)
        self.assertEqual(seed._proof.ack_clock.mono_ns,self.first_stamp)
        self.assertGreaterEqual(seed._proof.identity.captured_ns,self.first_stamp)
        self.assertTrue(seed.action_ledger.ready)
    async def test_new_relative_but_old_absolute_capture_is_not_proof(self):
        self.stale_capture=True
        seed=await self.run_click()
        self.assertIsNotNone(self.stale_seq)
        self.assertIsNone(seed._proof);self.assertFalse(seed.action_ledger.ready)
        self.assertEqual(len(self.posts),1)
    async def test_reuse_next_received_actual_readback_after_absolute_command(self):
        self.stale_capture=True;self.later_frame=True
        seed=await self.run_click()
        self.assertIsNotNone(seed._proof);self.assertGreater(seed._proof.identity.frame_seq,self.stale_seq)
        self.assertGreaterEqual(seed._proof.identity.captured_ns,self.first_stamp)
        self.assertEqual(len(self.posts),2)
    async def test_missing_absolute_stamp_on_advertised_capability_not_legacy(self):
        self.ack_mode="missing"
        seed=await self.run_click()
        self.assertIsNone(seed._ack);self.assertIsNone(seed._proof);self.assertEqual(len(self.posts),1)
        self.assertTrue(any(a.conflict for a in seed.action_ledger.actions))
    async def test_wrong_absolute_clock_not_proof(self):
        self.ack_mode="wrong"
        seed=await self.run_click()
        self.assertIsNone(seed._proof);self.assertEqual(len(self.posts),1)
        self.assertTrue(any(a.conflict for a in seed.action_ledger.actions))
