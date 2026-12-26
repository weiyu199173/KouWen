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
