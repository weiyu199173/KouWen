"""Original selected C3 owner: retired display-only failure cannot hold keys."""
from . import test_c3_display_mark_scheduler as marks
from . import test_c3_key_nav as keys
from . import test_c3_intent_visual_plan as intent
from . import test_c3_selected_goal as selected

class RetiredDisplayKeyboard(marks.MarkGoal,keys.WindowKeyboardGoal):
    for _base in (marks.MarkGoal,keys.WindowKeyboardGoal):
        for _n in dir(_base):
            if _n.startswith('test_'):locals()[_n]=None
    intent_transaction=intent.IntentVisualPlan.intent_transaction
    followup=selected.SelectedPause.followup

    async def _old_unknown_mark(self):
        self.proposal='circle 500 500 100';self.desired=0;self.omit_mark_receipt=True
        from unittest.mock import patch
        from computer_engine.runtime.c3_goal_slices import GoalSliceLifecycle
        # Original failure of cooperative park publication yields UNKNOWN
        # after the actual display command with missing mapped receipt.
        with patch.object(GoalSliceLifecycle,'pause_native_task',return_value=False):
            claim=await self.start_c();await self.finish()
        seed=self.seed()
        self.assertEqual(self.states,['running','unknown'])
        self.assertEqual(seed.action_ledger.input_count,0)
        self.assertFalse(seed.action_ledger.ready);self.assertFalse(self.physical())
        await self.frame('cyan',self.at+.15);await self.native_state()
        self.proposal='type fixture';self.plans=['press Return'];self.desired=2
        return claim['native_ref'],seed

    async def test_retained_new_after_unknown_display_only_gets_actual_type_and_return(self):
        prior,old=await self._old_unknown_mark()
        h,tx=self.intent_transaction(2)
        _,r=await self.submit(h,tx)
        self.assertEqual((r['route'],r['relation']),('C','new'))
        self.assertFalse(self.physical())
        claim=await self.accept(h,tx,r);await self.finish()
        self.assertNotEqual(claim['native_ref']['task_id'],prior['task_id'])
        self.assertEqual([c['line'] for c in self.physical()],['type fixture','press Return'])
        self.assertFalse(old.action_ledger.ready)
        self.assertEqual(self.states,['running','unknown','interrupted','running','verified'])
        counters=self.s._direct_owner_runtime.metrics.snapshot()['lanes']['native']['counts']
        self.assertEqual(counters['inputIntent'],2);self.assertEqual(counters['ackTrue'],2)
        self.assertNotIn('c3RecoveryReleaseAttempt',counters)

    async def test_same_goal_unknown_display_only_revision_uses_new_plan_not_old_mark(self):
        prior,old=await self._old_unknown_mark()
        h,tx=self.followup(prior,seq=2,relation='continue')
        _,r=await self.submit(h,tx)
        self.assertEqual((r['route'],r['relation']),('C','continue'))
        await self.send(tx.accept(r,now_ns=0,current=lambda *_:True,retained_final='e'*64))
        claim=await self.event('claimed');await self.finish()
        self.assertEqual(claim['native_ref']['task_id'],prior['task_id'])
        self.assertEqual(claim['native_ref']['native_task_id'],prior['native_task_id'])
        self.assertEqual(claim['native_ref']['revision'],prior['revision']+1)
        self.assertEqual([c['line'] for c in self.physical()],['type fixture','press Return'])
        self.assertFalse(old.action_ledger.ready);self.assertEqual(old._c3_terminal_status,'unknown')
        self.assertEqual(sum(c['line'].startswith('circle') for c in self.commands),1)
        self.assertEqual(self.states[-1],'verified')

    async def test_retired_mark_with_held_input_still_denies_revision(self):
        prior,old=await self._old_unknown_mark()
        self.s.state['held']=['shift']
        h,tx=self.followup(prior,seq=2,relation='continue')
        _,r=await self.submit(h,tx)
        self.assertEqual(r['route'],'C')
        await self.send(tx.accept(r,now_ns=0,current=lambda *_:True,retained_final='e'*64))
        self.assertTrue((await self.event('retired'))['local_only'])
        self.assertFalse(self.physical());self.assertFalse(old.action_ledger.ready)

    async def test_naturally_paused_mark_retires_for_newer_retained_goal(self):
        from dataclasses import replace
        from computer_engine.runtime.multi_target_route import TargetSet
        from computer_engine.runtime.multi_target_wire import reserve_message,HostTargetTransaction
        from .test_c3_latest_physical_generation import LatestPhysicalGeneration
        self.proposal='circle 500 500 100';self.desired=0;self.omit_mark_receipt=True
        h,tx=LatestPhysicalGeneration.intent(*self.transaction(1,source='voice'),1)
        _,r=await self.submit(h,tx);await self.accept(h,tx,r);await self.finish()
        seed=self.seed();self.assertEqual(self.states,['running','goal_paused'])
        self.assertFalse(seed.action_ledger.ready);self.assertFalse(self.physical())
        await self.frame('cyan',self.at+.15);await self.native_state()
        self.proposal='type fixture';self.plans=['press Return'];self.desired=2
        # Genuine new finalized model choice; no stale physical permit.
        h2,tx2=LatestPhysicalGeneration.intent(*self.transaction(2,source='voice',final='retained independent goal'),2)
        _,r=await self.submit(h2,tx2);self.assertEqual(r['route'],'C')
        await self.send(tx2.accept(r,now_ns=0,current=lambda *_:True))
        self.assertTrue((await self.event('retired'))['local_only'])
        self.assertFalse(self.physical())
        def fresh(seq):
            temp,tt=self.intent_transaction(seq)
            b=replace(tx2.envelope.request,request_id=tt.envelope.request.request_id,deadline_ns=tt.envelope.request.deadline_ns)
            env=TargetSet(b,tx2.envelope.targets)
            h=reserve_message(env,request_seq=seq,clock_ref=temp['clock_ref'],direct=dict(temp['direct_grant'],c3_intent_generation=2))
            return h,HostTargetTransaction(env,h)
        f,_=fresh(3);await self.send(f);await self.event('unavailable')
        import asyncio
        async with asyncio.timeout(2):
            while self.states[-1]!='stopped':await asyncio.sleep(.005)
        await self.frame('orange',self.at+.15);await self.native_state()
        f,ft=fresh(4);_,r=await self.submit(f,ft)
        await self.accept(f,ft,r);await self.finish()
        self.assertEqual([c['line'] for c in self.physical()],['type fixture','press Return'])
        self.assertFalse(seed.action_ledger.ready);self.assertEqual(self.states[-1],'verified')

    async def test_naturally_paused_display_only_same_goal_fresh_revision(self):
        self.proposal='circle 500 500 100';self.desired=0;self.omit_mark_receipt=True
        claim=await self.start_c();await self.finish();old=self.seed();prior=claim['native_ref']
        self.assertEqual(self.states,['running','goal_paused']);self.assertFalse(old.action_ledger.ready)
        await self.frame('cyan',self.at+.15);await self.native_state()
        self.proposal='type fixture';self.plans=['press Return'];self.desired=2
        h,tx=self.followup(prior,seq=2,relation='continue')
        _,r=await self.submit(h,tx)
        self.assertEqual((r['route'],r['relation']),('C','continue'))
        await self.send(tx.accept(r,now_ns=0,current=lambda *_:True,retained_final='e'*64))
        new=await self.event('claimed');await self.finish()
        self.assertEqual(new['native_ref']['native_task_id'],prior['native_task_id'])
        self.assertEqual(new['native_ref']['revision'],prior['revision']+1)
        self.assertEqual([c['line'] for c in self.physical()],['type fixture','press Return'])
        self.assertEqual(sum(c['line'].startswith('circle') for c in self.commands),1)
        self.assertFalse(old.action_ledger.ready);self.assertEqual(self.states[-1],'verified')
