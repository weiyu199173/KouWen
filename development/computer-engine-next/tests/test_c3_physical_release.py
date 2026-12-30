"""Original owner lost native ACK and bounded fixed release-only recovery."""
import asyncio,json,time
from unittest.mock import patch
from . import test_c3_independent_goal_scheduler as fixture
from computer_engine.runtime import c3_physical_release as release

class PhysicalRecovery(fixture.IndependentGoal):
    async def _lose_original_ack(self):
        self.desired=20
        self.lost=[];self.cleanup=[];self.release_receipts=[]
        self.cleanup_mode="positive"
        receive=self.s.receive;send=self.ws.send;request=self.s.request
        async def drop_or_release(raw):
            if not isinstance(raw,bytes):
                m=json.loads(raw)
                if m.get("type")=="computer.command.results":
                    row=m["data"]["results"][0]
                    cmd=next((c for c in self.commands if c["cmd_id"]==row["cmd_id"]),None)
                    if cmd is not None and not self.lost and cmd["line"].startswith("click"):
                        self.lost.append(raw)
                        return
                    if cmd is not None and cmd["line"]=="release all":
                        self.cleanup.append(cmd["cmd_id"])
                        if self.cleanup_mode=="lost":
                            self.release_receipts.append(raw)
                            return
                        if self.cleanup_mode=="rejected":
                            row["ok"]=False;row["error"]="input_release_unknown"
                        else:row["observed"]={"via":"hid-events","released":[]}
                        raw=json.dumps(m)
            return await receive(raw)
        self.s.receive=drop_or_release
        async def limited(key,kind,timeout,**data):
            if kind=="computer.commands" and not self.lost:
                timeout=min(timeout,.15)
            return await request(key,kind,timeout,**data)
        self.s.request=limited
        async def wire(raw):
            m=json.loads(raw)
            await send(raw)
            if m["type"]=="computer.commands" and m["data"]["cmds"][0]["line"]=="release all":
                await self.frame("orange",self.at+.15)
                if self.cleanup_mode!="held":
                    await self.native_state()
                else:
                    await self.s.receive(json.dumps(dict(type="client.state",id="fixture",session=self.s.id,
                        ts=self.at,data={"held":["shift"],"drive_consent":True})))
        self.ws.send=wire
        old=await self.start_c();prior=old["native_ref"];await self.finish()
        seed=self.seed()
        self.assertEqual(len(self.lost),1)
        self.assertEqual(len(self.physical()),1)
        self.assertEqual(seed.action_ledger.actions[0].native_ok,None)
        self.assertFalse(seed.action_ledger.ready)
        self.assertFalse(seed.action_ledger.incomplete)
        self.assertIn(seed._c3_terminal_status,("unknown","goal_paused"))
        return prior,seed

    async def _ready(self,h,seed):
        async with asyncio.timeout(2):
            while self.states[-1]!="interrupted":await asyncio.sleep(.005)
        self.assertEqual(seed.action_ledger.actions[0].native_ok,None)
        self.assertFalse(seed.action_ledger.ready)
        self.assertNotIn("verified",self.states)
        await self.frame("cyan",self.at+.15);await self.native_state()
        ready=await self.event("reobserve")
        self.assertEqual(ready["request_id"],h["request_id"])
        self.assertEqual(ready["status"],"ready")
        return ready

    async def _run_new(self,prior,h,seed,*,seq=3,token="a"*64,goal="preserved strict independent goal"):
        self.states.clear();self.desired=2
        await self.frame("cyan",self.at+.15);await self.native_state()
        h2,tx=self.new_goal(prior,seq=seq,base=h,token=token,goal=goal)
        _,r=await self.submit(h2,tx);actual=await self.accept(h2,tx,r);await self.finish()
        self.assertNotEqual(actual["native_ref"]["native_task_id"],prior["native_task_id"])
        self.assertEqual(len(self.physical()),2)
        self.assertEqual(self.states,["running","verified"])
        self.assertFalse(seed.action_ledger.ready)
        self.assertIsNone(seed.action_ledger.actions[0].native_ok)

    async def test_lost_action_ack_positive_release_allows_distinct_new_goal(self):
        prior,seed=await self._lose_original_ack()
        h=await self.retain(prior,"replace")
        await self._ready(h,seed)
        self.assertEqual(len(self.cleanup),1)
        self.assertEqual(len(self.physical()),1)
        await self._run_new(prior,h,seed)

    async def test_lost_cleanup_ack_later_goal_retries_without_old_replay(self):
        prior,seed=await self._lose_original_ack()
        self.cleanup_mode="lost"
        with patch.object(release,"RELEASE_ACK_SECONDS",.12):
            h=await self.retain(prior,"replace")
            self.assertEqual((await self.event("reobserve"))["status"],"unverified")
        self.assertEqual(len(self.cleanup),1)
        self.assertEqual(len(self.physical()),1)
        self.assertFalse(seed.action_ledger.ready)
        self.cleanup_mode="positive"
        # A late prior positive cleanup receipt cannot become the new goal's
        # evidence after its own bounded wait expired. Only fresh release.
        for raw in self.release_receipts:await self.s.receive(raw)
        await self.frame("red",self.at+.15);await self.native_state()
        h2=await self.retain(prior,"replace",seq=3,token="b"*64,goal="latest goal")
        await self._ready(h2,seed)
        self.assertEqual(len(set(self.cleanup)),2)
        await self._run_new(prior,h2,seed,seq=4,token="b"*64,goal="latest goal")

    async def test_held_report_after_release_ack_blocks_new_until_positive(self):
        prior,seed=await self._lose_original_ack()
        self.cleanup_mode="held"
        with patch.object(release,"RELEASE_OBSERVATION_SECONDS",.15):
            h=await self.retain(prior,"replace")
            self.assertEqual((await self.event("reobserve"))["status"],"unverified")
        self.assertEqual(len(self.physical()),1)
        self.assertEqual(len(self.cleanup),1)
        self.assertNotIn("interrupted",self.states)
        self.cleanup_mode="positive"
        await self.frame("red",self.at+.15);await self.native_state()
        h2=await self.retain(prior,"replace",seq=3,token="b"*64,goal="new after held cleanup")
        await self._ready(h2,seed)
        self.assertEqual(len(self.cleanup),2)
        await self._run_new(prior,h2,seed,seq=4,token="b"*64,goal="new after held cleanup")

    async def test_native_release_rejection_never_fakes_success_and_A_remains(self):
        prior,seed=await self._lose_original_ack()
        self.cleanup_mode="rejected"
        await self.retain(prior,"replace")
        self.assertEqual((await self.event("reobserve"))["status"],"unverified")
        self.assertEqual(len(self.cleanup),1)
        self.assertEqual(len(self.physical()),1)
        self.assertNotIn("interrupted",self.states)
        self.first_wire_override='{"v":2,"route":"A","disposition":"ready"}\nsynthetic ordinary answer'
        h,tx=self.transaction(3,source="voice",allowed=frozenset(),final="synthetic ordinary question")
        _,r=await self.submit(h,tx)
        await self.send(tx.accept(r,now_ns=0,current=lambda *_:True))
        self.assertEqual((await self.event("claimed"))["route"],"A")
        self.assertEqual(len(self.physical()),1)

    async def test_exact_cancel_before_any_physical_post_can_report_stopped(self):
        send=self.ws.send;before=asyncio.Event();block=asyncio.Event()
        async def hold_working(raw):
            m=json.loads(raw)
            if m["type"]=="computer.label.updated" and m["data"].get("label")=="Working":
                before.set();await block.wait()
            return await send(raw)
        self.ws.send=hold_working
        old=await self.start_c()
        await asyncio.wait_for(before.wait(),2)
        seed=self.s._kouwen_active_c_seed
        self.assertFalse(self.physical())
        await self.send(dict(seed._kouwen_exact_cancel[0]))
        await self.event("retired")
        await asyncio.gather(self.s.job,return_exceptions=True)
        self.assertFalse(self.physical())
        self.assertEqual(self.states[-1],"stopped")
        self.assertEqual(self.s.tasks.get(old["native_ref"]["native_task_id"]).status,"done")

    async def test_exact_cancel_inflight_missing_ack_is_unknown_not_stopped(self):
        receive=self.s.receive;posted=asyncio.Event()
        async def omit_ack(raw):
            if not isinstance(raw,bytes):
                m=json.loads(raw)
                if m["type"]=="computer.command.results":
                    row=m["data"]["results"][0]
                    cmd=next((c for c in self.commands if c["cmd_id"]==row["cmd_id"]),None)
                    if cmd is not None and cmd["line"].startswith("click"):
                        posted.set();return
            return await receive(raw)
        self.s.receive=omit_ack
        old=await self.start_c()
        await asyncio.wait_for(posted.wait(),2)
        seed=self.s._kouwen_active_c_seed
        await self.send(dict(seed._kouwen_exact_cancel[0]));await self.event("retired")
        await asyncio.gather(self.s.job,return_exceptions=True)
        self.assertEqual(len(self.physical()),1)
        self.assertEqual(self.states[-1],"unknown")
        self.assertIsNone(seed.action_ledger.actions[0].native_ok)
