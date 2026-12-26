"""Real original SQLite, native private pipe/worker and marker with fictional
peer and desktop frames. Never an actual compositor/device/provider/API.
"""
import threading,unittest
from . import test_full_desktop as fixture
from .freefall_native import NativeRelease
from desktop.assistant import delegation,task_history

class RetainedLeaseRecovery(unittest.TestCase):
    setUp=fixture.NativeDesktopTest.setUp
    construct=fixture.NativeDesktopTest.construct

    def old(self):
        cap,count,conf,policy,calls,actions=self.construct()
        cap._track_lease=True # official production factory explicitly enables this
        cap._review=lambda *_:False  # actual original review veto, no input
        task=delegation.start(self.app,'fictional','fictional original action')
        ticket=task_history.begin_capability(self.app,task,'visual','a'*24)
        self.assertIsNotNone(ticket)
        r=cap.run(self.app,task,threading.Event(),progress=lambda *_:True)
        self.assertEqual(r.status,'stale_review');self.assertEqual(r.receipts,('not_sent',))
        self.assertTrue(r.task_released);self.assertTrue(r.permission_retained);self.assertFalse(r.uncertain_input)
        self.assertTrue(task_history.finish_capability(self.app,ticket,'unknown',dict(cleanup_known=True,uncertain_input=False,permission_retained=True)))
        self.assertTrue(delegation.retire_physical_unknown(self.app,task))
        self.assertTrue(cap.permission_active())
        recovery=task_history.visual_recovery_candidate(self.app,'fictional')
        self.assertIsNotNone(recovery);self.assertEqual(recovery.lease.state,'retained')
        self.assertEqual(recovery.task,task)
        with delegation._db(self.app) as (db,_,__):epoch=db.execute("SELECT epoch FROM chat_epoch WHERE k=1").fetchone()[0]
        return cap,count,conf,policy,task,ticket,recovery,epoch

    def next_task(self,cap,recovery,epoch):
        return delegation.start_recovered_visual(self.app,'fictional','fictional independently new action',
            source='text',expected_stamp=recovery.task.project_stamp,expected_chat_epoch=epoch,recovery=recovery,
            release_current=lambda:cap.recovery_available(recovery),can_tick=None,user_text='fictional independent user goal')

    def test_actual_retained_unbind_reuses_same_permission_only_for_new_task(self):
        cap,count,conf,policy,old,ticket,recovery,epoch=self.old()
        self.assertTrue(cap.recovery_available(recovery))
        fresh,*_=self.construct()
        self.assertFalse(fresh.recovery_available(recovery))
        self.assertFalse(fresh.recovery_available())
        with self.assertRaises(ValueError):self.next_task(fresh,recovery,epoch)
        new=self.next_task(cap,recovery,epoch)
        self.assertTrue(delegation.current(self.app,new));self.assertNotEqual(new.task_id,old.task_id)
        t=task_history.begin_capability(self.app,new,'visual','b'*24);self.assertIsNotNone(t)
        r=cap.run(self.app,new,threading.Event(),progress=lambda *_:True)
        self.assertTrue(r.task_released and r.permission_retained)
        self.assertEqual(count,[1]);self.assertEqual(conf,[1]) # no second OS/user permission
        self.assertTrue(task_history.finish_capability(self.app,t,'not_admitted',dict(cleanup_known=True,uncertain_input=False,permission_retained=True)))
        self.assertEqual(task_history.capability_receipt(self.app,ticket)['status'],'unknown')
        cap.close();self.assertTrue(cap.join(3));self.assertTrue(cap.reopen_available())
        self.assertTrue(self.guard.absent())

    def test_actual_close_records_release_without_upgrading_effect_or_replaying_old(self):
        cap,count,conf,policy,old,ticket,recovery,epoch=self.old()
        cap.close();self.assertTrue(cap.join(3));self.assertTrue(cap.reopen_available());self.assertTrue(self.guard.absent())
        self.assertEqual(task_history.capability_receipt(self.app,ticket)['status'],'unknown')
        released=task_history.visual_recovery_candidate(self.app,'fictional')
        self.assertEqual(released.lease.state,'released');self.assertEqual(released.lease.lease_id,recovery.lease.lease_id)
        fresh,*_=self.construct()
        self.assertTrue(fresh.recovery_available(released))
        with self.assertRaises(ValueError):self.next_task(fresh,recovery,epoch)
        new=self.next_task(fresh,released,epoch)
        self.assertTrue(delegation.current(self.app,new));self.assertFalse(delegation.current(self.app,old))
        self.assertTrue(delegation._marked(old,'stop'))

    def test_unknown_close_never_certifies_or_clears_marker(self):
        cap,_,_,_,old,ticket,recovery,epoch=self.old()
        close=cap._worker.close
        def unknown():
            close() # actual fictional peer drained, but deliberately no confirmed reply
            return NativeRelease(True,False,False,False)
        cap._worker.close=unknown
        cap.close();self.assertTrue(cap.join(3))
        self.assertFalse(self.guard.absent());self.assertFalse(cap.reopen_available())
        still=task_history.visual_recovery_candidate(self.app,'fictional')
        self.assertEqual(still.lease.state,'retained')
        self.assertFalse(cap.recovery_available(still))
        self.assertEqual(task_history.capability_receipt(self.app,ticket)['status'],'unknown')
        with self.assertRaises(ValueError):self.next_task(cap,still,epoch)

    def test_prejournal_legacy_explicit_release_review_not_native_receipt(self):
        cap,count,conf,policy,_,_=self.construct() # exact older untracked native path
        cap._review=lambda *_:False
        old=delegation.start(self.app,'fictional','fictional legacy old goal')
        ticket=task_history.begin_capability(self.app,old,'visual','d'*24)
        r=cap.run(self.app,old,threading.Event(),progress=lambda *_:True)
        self.assertEqual(r.status,'stale_review');self.assertTrue(r.permission_retained)
        self.assertTrue(task_history.finish_capability(self.app,ticket,'unknown',dict(cleanup_known=True,uncertain_input=False,permission_retained=True)))
        self.assertTrue(delegation.retire_physical_unknown(self.app,old))
        token=f"{old.task_id}:{old.revision}:{ticket.epoch}"
        self.assertIsNone(task_history.visual_recovery_candidate(self.app,'fictional'))
        # Current real seat still active: even an explicit old identity cannot
        # record review through a newly built (but denied) capability.
        fresh,*_=self.construct()
        self.assertFalse(task_history.record_legacy_visual_release_review(self.app,'fictional',token,fresh.recovery_available))
        cap.close();self.assertTrue(cap.join(3));self.assertTrue(self.guard.absent())
        self.assertIsNone(task_history.visual_recovery_candidate(self.app,'fictional')) # marker absent alone cannot recover
        self.assertFalse(task_history.record_legacy_visual_release_review(self.app,'fictional','a'*32+':1:'+ticket.epoch,fresh.recovery_available))
        self.assertTrue(task_history.record_legacy_visual_release_review(self.app,'fictional',token,fresh.recovery_available))
        checked=task_history.visual_recovery_candidate(self.app,'fictional')
        self.assertIsNotNone(checked);self.assertIsNone(checked.lease);self.assertIsNotNone(checked.legacy_review)
        self.assertEqual(task_history.capability_receipt(self.app,ticket)['status'],'unknown')
        with delegation._db(self.app) as (db,_,__):epoch=db.execute("SELECT epoch FROM chat_epoch WHERE k=1").fetchone()[0]
        new=self.next_task(fresh,checked,epoch)
        self.assertNotEqual(new.task_id,old.task_id)
        self.assertTrue(delegation.current(self.app,new));self.assertTrue(delegation._marked(old,'stop'))


    def test_preinput_provider_failure_unbinds_and_keeps_actual_live_grant(self):
        cap,count,conf,policy,calls,actions=self.construct()
        cap._track_lease=True
        original=cap._ask_factory
        def bad_provider(app,task,stop,current):
            def ask(*_):raise RuntimeError("fictional provider failure")
            return ask
        cap._ask_factory=bad_provider
        old=delegation.start(self.app,'fictional','fictional requested desktop work')
        ticket=task_history.begin_capability(self.app,old,'visual','e'*24)
        r=cap.run(self.app,old,threading.Event(),progress=lambda *_:True)
        self.assertEqual(r.status,'unverified')
        self.assertEqual(r.receipts,())
        self.assertTrue(r.task_released and r.permission_retained)
        self.assertFalse(r.uncertain_input)
        self.assertFalse(actions)
        self.assertTrue(cap.permission_active())
        self.assertFalse(self.guard.absent())
        self.assertIsNone(cap._worker._task)
        with delegation._db(self.app) as (db,_,__):
            self.assertEqual(db.execute("SELECT count(*) FROM visual_input_receipt").fetchone(),(0,))
            self.assertEqual(db.execute("SELECT count(*) FROM visual_input_hold").fetchone(),(0,))
        self.assertTrue(task_history.finish_capability(self.app,ticket,'not_admitted',dict(cleanup_known=True,uncertain_input=False,permission_retained=True,readback_changed=False,model_done=False,no_input_submitted=True)))
        cap._ask_factory=original
        new=delegation.start(self.app,'fictional','fictional newly requested desktop work')
        self.assertIsNotNone(task_history.begin_capability(self.app,new,'visual','f'*24))
        rr=cap.run(self.app,new,threading.Event(),progress=lambda *_:True)
        self.assertEqual(rr.receipts,('submitted',))
        self.assertTrue(rr.task_released and rr.permission_retained)
        self.assertEqual(count,[1]);self.assertEqual(conf,[1])
        cap.close();self.assertTrue(cap.join(3));self.assertTrue(self.guard.absent())

    def test_prior_native_input_then_provider_failure_does_not_reclassify_or_retain(self):
        cap,count,conf,policy,calls,actions=self.construct();cap._track_lease=True
        original=cap._ask_factory
        def after_actual_submission(app,task,stop,current):
            ask=original(app,task,stop,current)
            def wrapped(png,facts,history):
                if facts['after_action']:raise RuntimeError("fictional failed visual readback")
                return ask(png,facts,history)
            return wrapped
        cap._ask_factory=after_actual_submission
        task=delegation.start(self.app,'fictional','fictional uncertain completion');self.assertIsNotNone(task_history.begin_capability(self.app,task,'visual','a'*24))
        r=cap.run(self.app,task,threading.Event(),progress=lambda *_:True)
        self.assertEqual(r.status,'unverified');self.assertEqual(r.receipts,('submitted',))
        self.assertFalse(r.permission_retained);self.assertTrue(self.guard.absent())


    def test_actual_policy_task_activity_discards_old_decision_but_keeps_same_grant(self):
        from .desktop_policy import GnomeDesktopProtection
        cap,count,conf,policy,calls,actions=self.construct();cap._track_lease=True
        # Use the actual production task-activity distinction on the existing
        # fictional native policy peer (no compositor or physical input).
        actual=object.__new__(GnomeDesktopProtection)
        actual._activity=threading.Event();actual._activity_reason='none'
        actual._retirement_reason='none';actual._stopped=threading.Event()
        actual._lock=threading.RLock();actual._idle_armed=False;actual.sample=policy.sample
        policy.task_interrupted=actual.task_interrupted;policy.task_interruption_reason=actual.task_interruption_reason
        policy.retirement_reason=actual.retirement_reason;policy.begin_task=actual.begin_task
        policy.withdrawn=actual.withdrawn
        original=cap._ask_factory
        def user_activity(app,task,stop,current):
            def ask(*_):
                actual._interrupt_task('desktop_activity')
                return fixture.DesktopDecision('action','none','click 30 25','')
            return ask
        cap._ask_factory=user_activity
        task=delegation.start(self.app,'fictional','fictional task interrupted during cognition')
        ticket=task_history.begin_capability(self.app,task,'visual','b'*24)
        r=cap.run(self.app,task,threading.Event(),progress=lambda *_:True)
        self.assertEqual(r.status,'unverified');self.assertEqual(r.receipts,())
        self.assertEqual(r.admission_reason,'desktop_activity')
        self.assertTrue(r.task_released and r.permission_retained and cap.permission_active())
        self.assertFalse(actions);self.assertTrue(actual.task_interrupted())
        self.assertTrue(task_history.finish_capability(self.app,ticket,'not_admitted',dict(cleanup_known=True,uncertain_input=False,permission_retained=True,readback_changed=False,model_done=False,no_input_submitted=True)))
        cap._ask_factory=original
        new=delegation.start(self.app,'fictional','fictional fresh task after actual activity')
        self.assertIsNotNone(task_history.begin_capability(self.app,new,'visual','c'*24))
        next_result=cap.run(self.app,new,threading.Event(),progress=lambda *_:True)
        self.assertEqual(next_result.receipts,('submitted',));self.assertTrue(next_result.permission_retained)
        self.assertEqual(count,[1]);self.assertEqual(conf,[1]);self.assertFalse(actual.task_interrupted())
        # True Shell withdrawal is still a hard independent permission stop.
        actual._revoked()
        import time
        deadline=time.monotonic()+5
        while not self.guard.absent() and time.monotonic()<deadline:time.sleep(.02)
        self.assertTrue(cap.join(5))
        self.assertFalse(cap.permission_active())
        self.assertTrue(self.guard.absent())

    def test_exact_first_observation_unavailable_reply_can_unbind_without_an_input(self):
        import hashlib
        from .freefall_native import NativeFreefallWorker
        cap,count,conf,policy,calls,actions=self.construct();cap._track_lease=True
        peer=self.root/'fictional-observation-unavailable-peer'
        source=fixture.PEER.replace('UNKNOWN','False').replace("elif kind=='observe':frame('observation',q)","elif kind=='observe':\n  if n==0:n+=1;emit(dict(kind='observation_unavailable',**base))\n  else:frame('observation',q)")
        peer.write_text(source);peer.chmod(0o700)
        def factory():
            count.append(1);return NativeFreefallWorker(peer,hashlib.sha256(peer.read_bytes()).hexdigest())
        cap._factory=factory
        task=delegation.start(self.app,'fictional','fictional unavailable first observation')
        self.assertIsNotNone(task_history.begin_capability(self.app,task,'visual','d'*24))
        r=cap.run(self.app,task,threading.Event(),progress=lambda *_:True)
        self.assertEqual(r.status,'unverified');self.assertEqual(r.admission_reason,'native_capture')
        self.assertEqual(r.receipts,());self.assertFalse(calls);self.assertFalse(actions)
        self.assertTrue(r.task_released and r.permission_retained and cap.permission_active())
        self.assertIsNone(cap._worker._task);self.assertFalse(self.guard.absent())
