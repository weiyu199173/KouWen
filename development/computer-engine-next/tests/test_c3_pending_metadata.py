"""Ordinary selected C3 half-frame pairing is a transport wait, not authority."""
import asyncio,json
from . import test_c3_selected_goal as fixture

class PendingMetadata(fixture.SelectedGoal):
    async def test_reserve_waits_exact_next_metadata_before_single_cloud_and_action(self):
        self.desired=1
        meta=await self.frame("yellow",self.at+.15,metadata=False)
        h,tx=self.transaction(1,source="voice")
        await self.send(h)
        self.assertFalse(self.posts);self.assertFalse(self.physical())
        self.assertIsNone(self.s._direct_owner_runtime.pending)
        await self.s.receive(meta)
        reserved=await self.event("reserved")
        await self.send(tx.request(reserved));await self.event("submitted")
        receipt=await self.event("receipt")
        self.assertEqual(receipt["route"],"C")
        self.assertEqual(len(self.posts),1)
        self.assertFalse(self.physical())
        await self.accept(h,tx,receipt);await self.finish()
        self.assertEqual(self.states,["running","verified"])
        self.assertEqual(len(self.physical()),1)

    async def test_request_pending_metadata_renews_only_unsent_original(self):
        self.desired=1
        h,tx=self.transaction(1,source="voice")
        await self.send(h);first=await self.event("reserved")
        meta=await self.frame("yellow",self.at+.15,metadata=False)
        await self.send(tx.request(first))
        self.assertFalse(self.posts);self.assertFalse(self.physical())
        await self.s.receive(meta)
        await self.event("submitted")
        renewed=await self.event("reserved")
        self.assertNotEqual(renewed["nonce"],first["nonce"])
        self.assertNotEqual(renewed["frame_hash"],first["frame_hash"])
        await self.send(tx.renew_unsent_frame(renewed));await self.event("submitted")
        receipt=await self.event("receipt")
        self.assertEqual(len(self.posts),1)
        self.assertEqual(receipt["route"],"C")
        await self.accept(h,tx,receipt);await self.finish()
        self.assertEqual(len(self.physical()),1)
        self.assertEqual(self.states,["running","verified"])

    async def test_missing_metadata_wait_does_not_mint_model_or_input(self):
        meta=await self.frame("yellow",self.at+.15,metadata=False)
        h,tx=self.transaction(1,source="voice")
        await self.send(h)
        self.assertEqual((await self.event("unavailable"))["op"],"unavailable")
        self.assertFalse(self.posts);self.assertFalse(self.physical())
        await self.s.receive(meta)
        h2,tx2=self.transaction(2,source="voice",allowed=frozenset(),final="synthetic ordinary question")
        self.first_wire_override='{"v":2,"route":"A","disposition":"ready"}\nsynthetic answer'
        _,r=await self.submit(h2,tx2)
        await self.send(tx2.accept(r,now_ns=0,current=lambda *_:True))
        self.assertEqual((await self.event("claimed"))["route"],"A")
        self.assertEqual(len(self.posts),1)
        self.assertFalse(self.physical())

    async def test_c_terminal_pending_metadata_keeps_model_result_and_fresh_physical_gate(self):
        self.desired=1;self.dynamic_first_scene=True
        frame=self.frame;delayed=[]
        async def half(color,at,*,metadata=True):
            if not delayed and color=="red":
                meta=await frame(color,at,metadata=False)
                async def pair():
                    await asyncio.sleep(.015);await self.s.receive(meta)
                delayed.append(asyncio.create_task(pair()))
                return meta
            return await frame(color,at,metadata=metadata)
        self.frame=half
        claim=await self.start_c();await self.finish()
        await asyncio.gather(*delayed)
        self.assertEqual(self.lanes.count("first"),1)
        self.assertEqual(len(self.physical()),1)
        self.assertEqual(self.states,["running","verified"])

    async def test_continuation_pending_metadata_no_extra_planning_round(self):
        self.desired=2;self.plans=["click 750 500"];delayed=[]
        async def pair_race():
            if delayed:return
            meta=await self.frame("magenta",self.at+.15,metadata=False)
            async def pair():
                await asyncio.sleep(.015);await self.s.receive(meta)
            delayed.append(asyncio.create_task(pair()))
        self.before_continuation=pair_race
        await self.start_c();await self.finish()
        await asyncio.gather(*delayed)
        self.assertEqual(len(self.physical()),2)
        self.assertEqual(self.lanes,["first","continue","continue","goal_check"])
        self.assertEqual(self.states,["running","verified"])

    async def test_wrong_display_signature_pending_frame_never_waits_or_reserves(self):
        meta=await self.frame("yellow",self.at+.15,metadata=False)
        h,tx=self.transaction(1,source="voice",signature="e"*64)
        await self.send(h);self.assertEqual((await self.event("unavailable"))["op"],"unavailable")
        self.assertFalse(self.posts);self.assertFalse(self.physical())
        await self.s.receive(meta)
        self.assertNotIn("c3PendingMetadataWait",self.s._direct_owner_runtime.metrics.snapshot()["lanes"]["native"]["counts"])

    async def test_late_unclaimed_reserve_cannot_lock_new_mic_generation(self):
        self.desired=1
        meta=await self.frame("yellow",self.at+.15,metadata=False)
        h,tx=self.transaction(1,source="voice")
        await self.send(h)
        await self.s.receive(meta)
        old_reserved=await self.event("reserved")
        rt=self.s._direct_owner_runtime;old=rt.pending
        self.assertIsNotNone(old);self.assertFalse(self.posts)
        # The old Host turn was retired before seeing its reserve ACK/nonce;
        # it cannot send an exact cancel. No original model request was sent.
        self.fixture_voice_generation=2
        h2,tx2=self.transaction(2,source="voice")
        await self.send(h2)
        reserved=await self.event("reserved")
        self.assertEqual(old.phase,"retired")
        self.assertIsNot(rt.pending,old)
        # Late old nonce must not spend any original model/input permission.
        await self.send(tx.request(old_reserved))
        self.assertFalse(self.posts)
        await self.send(tx2.request(reserved));await self.event("submitted")
        r=await self.event("receipt")
        self.assertEqual(len(self.posts),1)
        await self.accept(h2,tx2,r);await self.finish()
        self.assertEqual(len(self.physical()),1)
        self.assertEqual(self.states,["running","verified"])

    async def test_late_waiting_exact_request_is_pre_model_and_can_retire(self):
        self.desired=1
        h,tx=self.transaction(1,source="voice")
        await self.send(h);old_reserved=await self.event("reserved")
        old=self.s._direct_owner_runtime.pending
        meta=await self.frame("blue",self.at+.15,metadata=False)
        await self.send(tx.request(old_reserved))
        self.assertFalse(self.posts)
        self.fixture_voice_generation=2
        h2,tx2=self.transaction(2,source="voice")
        await self.send(h2)
        self.assertEqual(old.phase,"retired")
        await self.s.receive(meta)
        reserved=await self.event("reserved")
        self.assertEqual(reserved["request_id"],h2["request_id"])
        await self.send(tx2.request(reserved));await self.event("submitted")
        r=await self.event("receipt")
        self.assertEqual(len(self.posts),1)
        await self.accept(h2,tx2,r);await self.finish()
        self.assertEqual(len(self.physical()),1)

    async def test_newer_wrong_scope_does_not_retire_old_prepared_permit(self):
        h,tx=self.transaction(1,source="voice")
        await self.send(h);old_reserved=await self.event("reserved")
        rt=self.s._direct_owner_runtime;old=rt.pending
        self.fixture_voice_generation=2
        h2,tx2=self.transaction(2,source="voice",signature="e"*64)
        await self.send(h2);self.assertEqual((await self.event("unavailable"))["op"],"unavailable")
        self.assertIs(rt.pending,old);self.assertEqual(old.phase,"prepared")
        self.assertFalse(self.posts);self.assertFalse(self.physical())
        # Actual old exact cancel still retires its own nonce.
        from computer_engine.runtime.multi_target_wire import cancel_message
        await self.send(cancel_message(h,old_reserved));await self.event("retired")
        self.assertIsNone(rt.pending)

    async def test_new_turn_does_not_cancel_already_submitted_model(self):
        import asyncio
        h,tx=self.transaction(1,source="voice",allowed=frozenset(),final="synthetic ordinary question")
        await self.send(h);reserved=await self.event("reserved")
        old=self.s._direct_owner_runtime.pending
        stream=old.provider.stream;entered=asyncio.Event();release=asyncio.Event()
        async def held(*args,**kwargs):
            entered.set();await release.wait()
            async for delta in stream(*args,**kwargs):yield delta
        old.provider.stream=held
        await self.send(tx.request(reserved));await self.event("submitted")
        await asyncio.wait_for(entered.wait(),1)
        self.fixture_voice_generation=2
        h2,tx2=self.transaction(2,source="voice")
        await self.send(h2)
        self.assertEqual((await self.event("unavailable"))["op"],"unavailable")
        self.assertIs(self.s._direct_owner_runtime.pending,old)
        release.set();rec=await self.event("receipt")
        self.assertEqual(rec["route"],"A")
        await self.send(tx.accept(rec,now_ns=0,current=lambda *_:True))
        self.assertEqual((await self.event("claimed"))["route"],"A")
        self.assertFalse(self.physical())
