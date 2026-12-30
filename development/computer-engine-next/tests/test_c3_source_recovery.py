"""Original native selected C3 source retention; offline synthetic peer only."""
from tests import test_c3_selected_goal as fixture
from tests import test_c3_display_mark_scheduler as marks

class C3PinnedSource(fixture.SelectedGoal):
    for _n in dir(fixture.SelectedGoal):
        if _n.startswith("test_"):locals()[_n]=None

    async def test_first_source_pin_survives_24_real_rolling_observations(self):
        self.dynamic_first_scene=True;self.dynamic_first_frames=24;self.desired=1
        h,tx=self.transaction()
        _,r=await self.submit(h,tx)
        self.assertEqual(r["status"],"completed")
        self.assertFalse(self.physical())
        entry=self.s._first_ipc._active[h["request_id"]]
        frame=entry.result.lease._original
        self.assertNotIn(frame.seq,[x.seq for x in self.s.ring.latest(16)])
        self.assertIs(entry.result.lease.original_for_owner(),frame)
        await self.accept(h,tx,r);await self.finish()
        self.assertEqual(self.states,["running","verified"])
        self.assertEqual(len(self.physical()),1)
        self.assertEqual(self.physical()[0]["frame_seq"],frame.seq)

    async def test_invalid_model_action_preserves_only_exact_semantic_goal(self):
        self.proposal="click 500 500 middle x2"
        h,tx=self.transaction()
        _,r=await self.submit(h,tx)
        self.assertEqual(r["status"],"blocked_visual")
        self.assertEqual(r["route"],"C")
        self.assertEqual(r["goal"],"synthetic visible scroll")
        self.assertNotIn(h["request_id"],self.s._first_ipc._active)
        fact=tx.blocked_goal(r,now_ns=0,current=lambda *_:True)
        self.assertIsNotNone(fact);self.assertEqual(fact[2],r["goal"])
        self.assertIsNone(tx.accept(r,now_ns=0,current=lambda *_:True))
        self.assertFalse(self.physical());self.assertFalse(self.s.tasks.list())
        counts=self.s._direct_owner_runtime.metrics.snapshot()["lanes"]["first"]["counts"]
        self.assertEqual(counts["firstVisualActionTrialMismatch"],1)
        self.assertNotIn("firstVisualWitnessMissing",counts)

    async def test_continuation_source_pin_survives_24_real_rolling_observations(self):
        self.desired=2;self.plans=["click 750 500"];rolled=[]
        async def after_model_started():
            if rolled:return
            before=self.s.ring.newest().seq
            for n in range(24):await self.frame("blue" if n%2 else "red",self.at+.15)
            self.assertNotIn(before,[x.seq for x in self.s.ring.latest(16)])
            rolled.append(before)
        self.before_continuation=after_model_started
        await self.start_c();await self.finish()
        self.assertEqual(self.states,["running","verified"]);self.assertEqual(len(self.physical()),2)
        self.assertEqual(self.physical()[1]["frame_seq"],rolled[0])

class C3RetiredDisplay(marks.MarkGoal):
    for _n in dir(marks.MarkGoal):
        if _n.startswith("test_"):locals()[_n]=None

    async def test_old_unknown_display_only_does_not_trap_new_physical_input(self):
        self.proposal="circle 500 500 100";self.desired=0;self.omit_mark_receipt=True
        await self.start_c();await self.finish()
        old=self.seed()
        self.assertFalse(old.action_ledger.ready)
        self.assertEqual(old.action_ledger.input_count,0)
        from computer_engine.runtime.c2_quiescence import ledger_issue
        self.assertEqual(ledger_issue(old),"c2QuietAckUnsettled")
        await self.frame("cyan",self.at+.15);await self.native_state()
        self.assertIsNone(ledger_issue(old,retired_c3_input_only=True))
        self.assertFalse(old.action_ledger.ready)
        # Exact old task retirement remains mandatory; missing overlay ACK
        # must not make a stopped old logical goal count as held input.
        await self.send(dict(old._kouwen_exact_cancel[0]))
        self.assertEqual(old._c3_goal.state,"stopped")
        await self.frame("green",self.at+.15);await self.native_state()
        self.proposal="click 500 500";self.desired=1
        h,tx=self.transaction(2,source="text")
        _,r=await self.submit(h,tx);await self.accept(h,tx,r);await self.finish()
        self.assertEqual(len(self.physical()),1)
        self.assertEqual(self.states[-2:],["running","verified"])
        self.assertFalse(old.action_ledger.ready)
