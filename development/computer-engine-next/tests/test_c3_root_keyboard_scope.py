"""Original owner/Brain gate with actual signed desktop root and monitor list.

Synthetic X11 peer, no user desktop or network. Native real scope-only queue
has independent OS verification; this exercises the previously missed Python
whole-root scope gate above that actual original queue.
"""
from . import test_c3_key_nav as keys
from . import test_c3_display_mark_scheduler as marks
from computer_engine.runtime.x11_display_preflight import WHOLE_DESKTOP_ID
from freefall.commands import PIXELS

MONITOR1=dict(id=1,x=0,y=0,width=320,height=180)
MONITOR2=dict(id=2,x=160,y=0,width=160,height=180)
ROOT=dict(id=WHOLE_DESKTOP_ID,x=0,y=0,width=320,height=180)

class WholeRootKeys(marks.MarkGoal,keys.WindowKeyboardGoal):
    for _base in (marks.MarkGoal,keys.WindowKeyboardGoal):
        for _n in dir(_base):
            if _n.startswith('test_'):locals()[_n]=None
    fixture_coordinate_space='auto'
    fixture_selected_display=WHOLE_DESKTOP_ID
    fixture_displays=[ROOT,MONITOR1,MONITOR2]

    async def test_first_key_with_real_root_plus_monitors_rolls_then_type_return(self):
        self.dynamic_first_scene=True;self.dynamic_first_frames=24
        self.proposal='press Ctrl+L';self.plans=['type synthetic scope text','press Return'];self.desired=3
        await self.start_c();await self.finish()
        self.assertEqual(self.config.coordinate_space,PIXELS)
        self.assertEqual(self.s.display,self.fixture_selected_display)
        self.assertEqual(set(self.s.displays),{d['id'] for d in self.fixture_displays})
        self.assertEqual([c['line'] for c in self.physical()],['press Ctrl+L','type synthetic scope text','press Return'])
        self.assertEqual(self.states,['running','verified'])
        self.assertTrue(self.seed().action_ledger.ready);self.assertFalse(self.nav_rows)
        counts=self.s._direct_owner_runtime.metrics.snapshot()['lanes']['native']['counts']
        self.assertEqual(counts['inputIntent'],3);self.assertEqual(counts['ackTrue'],3)
        self.assertEqual(counts['c3KeyPrePostAdmitted'],3)
        self.assertNotIn('c3GateScopeTopologyDenied',counts)

    async def test_old_display_mark_then_new_first_key_and_pointer(self):
        self.proposal='circle 293 150 18';self.desired=0
        await self.start_c();await self.finish()
        old=self.seed();self.assertTrue(old.action_ledger.ready)
        self.assertEqual(self.states,['running','verified']);self.assertFalse(self.physical())
        await self.frame('cyan',self.at+.15);await self.native_state()
        self.dynamic_first_scene=True;self.dynamic_first_frames=24
        self.proposal='type synthetic scope text';self.plans=['press Return','click 293 150 left'];self.desired=3
        h,tx=self.transaction(2,source='voice',final='second independent synthetic goal')
        _,r=await self.submit(h,tx);await self.accept(h,tx,r);await self.finish()
        self.assertEqual([c['line'] for c in self.physical()],['type synthetic scope text','press Return','click 293 150 left'])
        self.assertEqual(self.states,['running','verified','running','verified'])
        self.assertTrue(old.action_ledger.ready);self.assertIsNot(old,self.seed())

class SinglePhysicalPlusRoot(keys.WindowKeyboardGoal):
    for _n in dir(keys.WindowKeyboardGoal):
        if _n.startswith('test_'):locals()[_n]=None
    fixture_coordinate_space='auto'
    fixture_selected_display=1
    fixture_displays=[MONITOR1,ROOT]
    async def test_reserved_root_metadata_not_a_second_physical_display(self):
        self.proposal='type synthetic scope text';self.plans=['press Return'];self.desired=2
        await self.start_c();await self.finish()
        self.assertEqual([c['line'] for c in self.physical()],['type synthetic scope text','press Return'])
        self.assertEqual(self.states,['running','verified'])

class UnapprovedPartialRoot(keys.WindowKeyboardGoal):
    for _n in dir(keys.WindowKeyboardGoal):
        if _n.startswith('test_'):locals()[_n]=None
    fixture_coordinate_space='auto'
    fixture_selected_display=1
    fixture_displays=[MONITOR1,MONITOR2,ROOT]
    async def test_two_physical_monitors_without_selected_actual_root_remain_denied(self):
        self.proposal='type synthetic scope text';h,tx=self.transaction(1,source='voice')
        _,r=await self.submit(h,tx)
        self.assertNotEqual(r['status'],'completed')
        self.assertFalse(self.physical());self.assertFalse(self.s.tasks.list())
