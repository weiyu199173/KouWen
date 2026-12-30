"""Actual original owner transfer when the Host misses its first claim."""
import asyncio,json
from . import test_c3_physical_release as fixture
from . import test_c3_admission_recovery as admission_fixture
from computer_engine.runtime.multi_target_wire import cancel_message

class OrphanRecovery(fixture.PhysicalRecovery):
    _old_unknown=admission_fixture.AdmissionRecovery._old_unknown
    async def _stop_before_claim_seen(self,*,held_unknown=False):
        send=self.ws.send;working=asyncio.Event();block=asyncio.Event()
        async def hold_working(raw):
            m=json.loads(raw)
            if m["type"]=="computer.label.updated" and m["data"].get("label")=="Working":
                working.set();await block.wait()
            return await send(raw)
        self.ws.send=hold_working
        h,tx=self.transaction(1,source="voice")
        reserved,receipt=await self.submit(h,tx)
        # Exact accepted first request goes to native. Deliberately never
        # consume/claim its native reply into the Host's transaction.
        await self.send(tx.accept(receipt,now_ns=0,current=lambda *_:True))
        await asyncio.wait_for(working.wait(),2)
        seed=self.s._kouwen_active_c_seed
        self.assertFalse(self.physical())
        if held_unknown:self.s.state.pop("held",None)
        await self.send(cancel_message(h,reserved))
        await self.event("retired")
        await asyncio.gather(self.s.job,return_exceptions=True)
        self.assertFalse(self.physical())
        self.assertEqual(self.states[-1],"unknown" if held_unknown else "stopped")
        self.ws.send=send
        return seed

    async def _new_no_prior(self,seq,*,should_schedule=True):
        self.first_wire_override=None
        h,tx=self.transaction(seq,source="voice",final="synthetic fresh independent goal")
        self.assertNotIn("prior_c",h["direct_grant"])
        _,r=await self.submit(h,tx);self.assertEqual(r["route"],"C")
        if should_schedule:return await self.accept(h,tx,r)
        await self.send(tx.accept(r,now_ns=0,current=lambda *_:True))
        self.assertTrue((await self.event("retired"))["local_only"])
        return None

    async def test_host_missed_first_claim_no_post_known_stop_new_generation_works(self):
        seed=await self._stop_before_claim_seen()
        self.fixture_voice_generation=2;self.desired=1;self.states.clear()
        await self.frame("cyan",self.at+.15);await self.native_state()
        fresh=await self._new_no_prior(2);await self.finish()
        self.assertNotEqual(fresh["native_ref"]["native_task_id"],seed._native_id)
        self.assertEqual(len(self.physical()),1)
        self.assertEqual(self.states,["running","verified"])

    async def test_host_missed_claim_unknown_stop_no_post_later_positive_held_allows_new(self):
        seed=await self._stop_before_claim_seen(held_unknown=True)
        self.fixture_voice_generation=2;self.desired=1;self.states.clear()
        await self.frame("cyan",self.at+.15);await self.native_state()
        fresh=await self._new_no_prior(2);await self.finish()
        self.assertNotEqual(fresh["native_ref"]["native_task_id"],seed._native_id)
        self.assertEqual(len(self.physical()),1)
        self.assertEqual(seed._c3_terminal_status,"interrupted")
        self.assertNotIn("release all",[cmd["line"] for cmd in self.commands])
        self.assertEqual(self.states,["interrupted","running","verified"])

    async def test_no_prior_missing_old_action_ack_can_recover_without_replaying(self):
        old,seed=await self._lose_original_ack()
        self.fixture_voice_generation=2;self.desired=2
        await self.frame("cyan",self.at+.15);await self.native_state()
        await self._new_no_prior(2,should_schedule=False)
        rt=self.s._direct_owner_runtime;release=rt._c3_physical_recovery
        self.assertTrue(await asyncio.wait_for(asyncio.shield(release.worker),2))
        self.assertEqual(len(self.physical()),1)
        self.assertEqual(len(self.cleanup),1)
        self.assertFalse(seed.action_ledger.ready)
        self.states.clear()
        await self.frame("red",self.at+.15);await self.native_state()
        fresh=await self._new_no_prior(3);await self.finish()
        self.assertNotEqual(fresh["native_ref"]["native_task_id"],old["native_task_id"])
        self.assertEqual(len(self.physical()),2)
        self.assertIsNone(seed.action_ledger.actions[0].native_ok)
        self.assertEqual(self.states,["interrupted","running","verified"])

    async def test_no_prior_rejected_cleanup_allows_new_cloud_but_not_physical_input(self):
        old,seed=await self._lose_original_ack()
        self.fixture_voice_generation=2;self.cleanup_mode="rejected"
        await self.frame("cyan",self.at+.15);await self.native_state()
        await self._new_no_prior(2,should_schedule=False)
        rt=self.s._direct_owner_runtime
        self.assertFalse(await asyncio.wait_for(asyncio.shield(rt._c3_physical_recovery.worker),2))
        self.assertEqual(len(self.physical()),1)
        self.assertEqual(len(self.cleanup),1)
        self.assertEqual(seed._c3_terminal_status,"unknown")
        self.first_wire_override='{"v":2,"route":"A","disposition":"ready"}\nsynthetic ordinary answer'
        h,tx=self.transaction(3,source="voice",allowed=frozenset(),final="synthetic ordinary question")
        _,r=await self.submit(h,tx)
        await self.send(tx.accept(r,now_ns=0,current=lambda *_:True))
        self.assertEqual((await self.event("claimed"))["route"],"A")
        await self.frame("yellow",self.at+.15);await self.native_state()
        await self._new_no_prior(4,should_schedule=False)
        self.assertFalse(await asyncio.wait_for(asyncio.shield(rt._c3_physical_recovery.worker),2))
        self.assertEqual(len(self.physical()),1)
        self.assertEqual(len(self.cleanup),2)

    async def test_same_voice_generation_exact_old_unknown_positive_release_allows_new(self):
        prior,seed=await self._old_unknown()
        self.desired=4
        await self.frame("yellow",self.at+.15);await self.native_state()
        fresh=await self._new_no_prior(2);await self.finish()
        self.assertNotEqual(fresh["native_ref"]["task_id"],prior["task_id"])
        self.assertNotEqual(fresh["native_ref"]["native_task_id"],prior["native_task_id"])
        self.assertEqual(len(self.physical()),4)
        self.assertEqual(seed._c3_terminal_status,"interrupted")
        self.assertNotIn("release all",[cmd["line"] for cmd in self.commands])
        self.assertEqual(self.states[-3:],["interrupted","running","verified"])

    async def test_same_voice_generation_positive_old_held_report_must_not_be_faked(self):
        prior,seed=await self._old_unknown()
        await self.frame("yellow",self.at+.15);await self.native_state()
        self.s.state["held"]=["synthetic held"]
        await self._new_no_prior(2,should_schedule=False)
        self.assertEqual(len(self.physical()),3);self.assertNotIn("release all",[cmd["line"] for cmd in self.commands])
        self.assertEqual(seed._c3_terminal_status,"unknown")

    async def test_same_voice_generation_active_old_task_never_preempted_by_plain_orphan_new(self):
        self.desired=3;self.release_continuation=asyncio.Event()
        prior=(await self.start_c())["native_ref"]
        await asyncio.wait_for(self.continuation_started.wait(),2)
        old_job=self.s.job
        await self._new_no_prior(2,should_schedule=False)
        self.assertIs(self.s.job,old_job);self.assertFalse(old_job.done())
        self.assertEqual(self.s.current,prior["native_task_id"])
        self.release_continuation.set();await self.finish()
        self.assertEqual(len(self.physical()),3)
        self.assertEqual(self.states[-1],"verified")

    async def test_same_voice_generation_unknown_no_prior_cannot_cleanup_or_resume(self):
        old,seed=await self._lose_original_ack()
        await self._new_no_prior(2,should_schedule=False)
        self.assertEqual(len(self.physical()),1)
        self.assertEqual(len(self.cleanup),0)
        self.assertEqual(seed._c3_terminal_status,"unknown")

    async def test_positive_held_mid_cleanup_cannot_overtake_release_worker(self):
        seed=await self._stop_before_claim_seen()
        self.fixture_voice_generation=2;self.desired=1
        receive=self.s.receive;posted=asyncio.Event();acks=[]
        async def hold_release(raw):
            if not isinstance(raw,bytes):
                m=json.loads(raw)
                if m.get("type")=="computer.command.results":
                    row=m["data"]["results"][0]
                    cmd=next((c for c in self.commands if c["cmd_id"]==row["cmd_id"]),None)
                    if cmd is not None and cmd["line"]=="release all":
                        row["observed"]={"via":"hid-events","released":[]}
                        acks.append(json.dumps(m));posted.set();return
            return await receive(raw)
        self.s.receive=hold_release
        self.s.state.pop("held",None)
        await self.frame("yellow",self.at+.15)
        await self._new_no_prior(2,should_schedule=False)
        await asyncio.wait_for(posted.wait(),2)
        rt=self.s._direct_owner_runtime
        self.assertFalse(rt._c3_physical_recovery.worker.done())
        # A held-empty report on its own does not serialize the delayed
        # actual cleanup ACK. The next model may decide but must not post.
        await self.native_state();await self.frame("red",self.at+.15)
        await self._new_no_prior(3,should_schedule=False)
        self.assertFalse(self.physical())
        self.assertFalse(rt._c3_physical_recovery.worker.done())
        await receive(acks[0]);await self.frame("cyan",self.at+.15);await self.native_state()
        self.assertTrue(await asyncio.wait_for(asyncio.shield(rt._c3_physical_recovery.worker),2))
        fresh=await self._new_no_prior(4);await self.finish()
        self.assertNotEqual(fresh["native_ref"]["native_task_id"],seed._native_id)
        self.assertEqual(len(self.physical()),1)
