"""Exact f764 original private native pipe, SQLite and current Task. No
actual input, capture, external model, permission dialog or user device."""
import threading,time,unittest
from desktop.assistant import delegation,task_history,visual_progress
from .test_full_desktop import NativeDesktopTest as _Base
from .full_desktop import DesktopDecision
from .official_desktop_vision import OfficialNativeDesktopCapability

class TaskOnlyInterrupt(unittest.TestCase):
    setUp=_Base.setUp
    construct=_Base.construct

    def run_case(self,*,submitted,whole_stop=False):
        cap,workers,confirmation,policy,*_=self.construct()
        cap._track_lease=True
        entered=threading.Event();release=threading.Event();stop=threading.Event()
        first=delegation.start(self.app,'fictional','fictional first goal')
        ticket=task_history.begin_capability(self.app,first,'visual','a'*24);self.assertIsNotNone(ticket)
        calls=[];results=[];errors=[];owner_checks=[]
        def factory(app,task,stop_event,current):
            def ask(png,facts,history):
                calls.append((task.task_id,facts['after_action']))
                if task is first and submitted and not facts['after_action']:
                    return DesktopDecision('action','none','click 25 20','')
                if task is first:
                    entered.set()
                    # A provider-held old task is interrupted locally, before
                    # any stale late response can re-enter review or write.
                    until=time.monotonic()+4
                    while current() and time.monotonic()<until:time.sleep(.005)
                    owner_checks.append(current())
                    if not release.wait(4):raise RuntimeError('fixture stalled')
                    return DesktopDecision('action','verified' if submitted else 'none','click 30 25','')
                return DesktopDecision('done','none','','fictional new observation')
            return ask
        cap._ask_factory=factory
        wrapper=object.__new__(OfficialNativeDesktopCapability)
        wrapper._active=(first,object(),lambda *_:True);wrapper.app=self.app;wrapper.native=cap
        wrapper._factory_lock=threading.Lock()
        def run():
            try:results.append(cap.run(self.app,first,stop,progress=lambda stage:True))
            except BaseException as exc:errors.append(exc)
        thread=threading.Thread(target=run)
        thread.start()
        try:
            self.assertTrue(entered.wait(4));self.assertTrue(cap.permission_active())
            self.assertFalse(wrapper.interrupt_task(object(),first))
            self.assertTrue(wrapper.interrupt_task(self.app,first))
            self.assertFalse(stop.is_set())
            self.assertTrue(delegation.current(self.app,first))
            # An authenticated full permission stop outranks the task latch.
            if whole_stop:
                stop.set()
                time.sleep(.08)
        finally:
            release.set()
            thread.join(8)
        self.assertFalse(thread.is_alive());self.assertFalse(errors);self.assertEqual(len(results),1)
        r=results[0]
        self.assertEqual(owner_checks,[False])
        self.assertEqual(r.receipts,('submitted',) if submitted else ())
        self.assertFalse(wrapper.interrupt_task(self.app,first)) # no old latch after unbind
        if whole_stop:
            self.assertFalse(r.permission_retained);self.assertFalse(cap.permission_active())
            return
        self.assertEqual(r.status,'unverified');self.assertEqual(r.admission_reason,'task_change_requested')
        self.assertTrue(r.task_released and r.permission_retained and not r.uncertain_input)
        self.assertTrue(cap.permission_active());self.assertEqual(workers,[1])
        with delegation._db(self.app) as (db,_,__):
            old=db.execute('SELECT state,goal_verified FROM visual_input_receipt WHERE task_id=?',(first.task_id,)).fetchall()
            held=db.execute('SELECT task_id,revision,run FROM visual_input_hold').fetchall()
            self.assertEqual(old,[('submitted',0)] if submitted else [])
            self.assertEqual(len(held),1 if submitted else 0)
        evidence=dict(cleanup_known=True,uncertain_input=False,permission_retained=True,readback_changed=r.readback_changed,model_done=False)
        self.assertTrue(task_history.finish_capability(self.app,ticket,'unknown',evidence))
        self.assertTrue(delegation.retire_physical_unknown(self.app,first))
        recovery=task_history.visual_recovery_candidate(self.app,'fictional')
        self.assertIsNotNone(recovery);self.assertTrue(cap.recovery_available(recovery))
        self.assertIs(recovery.no_submit,not submitted)
        with delegation._db(self.app) as (db,_,__):epoch=db.execute('SELECT epoch FROM chat_epoch WHERE k=1').fetchone()[0]
        def create(goal):return delegation.start_recovered_visual(self.app,'fictional',goal,source='text',
            expected_stamp=first.project_stamp,expected_chat_epoch=epoch,recovery=recovery,
            release_current=lambda:cap.recovery_available(recovery),can_tick=None,user_text=goal,permit_same_no_submit=True)
        if submitted:
            with self.assertRaises(ValueError):create(first.goal)
        second=create('fictional distinct new goal')
        next_ticket=task_history.begin_capability(self.app,second,'visual','b'*24);self.assertIsNotNone(next_ticket)
        r2=cap.run(self.app,second,threading.Event(),progress=lambda stage:True)
        self.assertEqual(r2.status,'observed');self.assertTrue(r2.permission_retained);self.assertEqual(r2.receipts,())
        self.assertEqual(workers,[1]);self.assertEqual(confirmation,[1])
        self.assertEqual(task_history.capability_receipt(self.app,ticket)['status'],'unknown')
        with delegation._db(self.app) as (db,_,__):self.assertEqual(db.execute('SELECT task_id,revision,run FROM visual_input_hold').fetchall(),held)
        self.assertEqual(calls,[(first.task_id,False),(first.task_id,True),(second.task_id,False)] if submitted else [(first.task_id,False),(second.task_id,False)])

    def test_active_provider_new_user_task_interrupt_retains_same_actual_grant(self):
        self.run_case(submitted=False)

    def test_known_previous_submitted_unknown_keeps_hold_and_new_distinct_task(self):
        self.run_case(submitted=True)

    def test_whole_stop_overrides_exact_task_only_interrupt(self):
        self.run_case(submitted=False,whole_stop=True)
