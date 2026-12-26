"""Actual local journal/worker pipe with fictional frames and input effects.

The original Session (not the old business foreground row) supplies scope
current and the fresh local Host owner response. No real device or API.
"""
from dataclasses import replace
import sqlite3
import threading
import unittest
from desktop.assistant import delegation,task_history,visual_progress
from . import test_full_desktop as fixture


class NativeSessionOwnerTest(unittest.TestCase):
    setUp=fixture.NativeDesktopTest.setUp
    construct=fixture.NativeDesktopTest.construct
    def binding(self,text='actual original scope',project='fictional',*,current=None,confirm=None):
        t=delegation.start_native_session(self.app,project,text,source='text',
            expected_stamp=None,expected_chat_epoch=0,owner_current=current or (lambda:True),
            owner_confirm=confirm or (lambda:True))
        self.addCleanup(lambda:delegation.retire_native_session(self.app,t))
        return t
    def ticket(self,t,request):
        ticket=task_history.begin_capability(self.app,t,'visual',request)
        self.assertIsNotNone(ticket)
        return ticket
    def finish(self,t,ticket,result,*,withdrawn=False):
        status='unknown' if result.uncertain_input or not result.task_released else 'needs_user_verification'
        self.assertTrue(task_history.finish_capability(self.app,ticket,status,{
            'cleanup_known':result.task_released,'uncertain_input':result.uncertain_input,
            'permission_retained':result.permission_retained,'readback_changed':result.readback_changed,
            'model_done':result.model_done},withdrawn=withdrawn))
        self.assertTrue(delegation.retire_native_session(self.app,t))
    def test_two_actual_worker_segments_same_grant_no_business_row(self):
        cap,workers,confirm,policy,calls,actions=self.construct()
        cap._track_lease=True
        ids=[]
        for n in range(2):
            t=self.binding('different original task '+str(n))
            ids.append(t.task_id);ticket=self.ticket(t,str(n+1)*24)
            result=cap.run(self.app,t,threading.Event(),progress=lambda _:True)
            self.assertEqual(result.receipts,('submitted',),(result,cap.setup_diagnostic()))
            self.assertTrue(result.task_released and result.permission_retained and result.readback_changed)
            self.finish(t,ticket,result)
            self.assertFalse(self.guard.absent())
        self.assertNotEqual(*ids)
        self.assertEqual(workers,[1]);self.assertEqual(confirm,[1]);self.assertEqual(policy.approvals,1)
        cap.close();self.assertTrue(cap.join(5));self.assertTrue(self.guard.absent())
        with sqlite3.connect(self.app.path) as db:
            self.assertIsNone(db.execute("SELECT name FROM sqlite_master WHERE name='dsh_delegation'").fetchone())
            self.assertEqual(db.execute("SELECT task_id,state FROM visual_input_receipt ORDER BY serial").fetchall(),
                [(ids[0],'submitted'),(ids[1],'submitted')])
            self.assertEqual(db.execute("SELECT state FROM observed_visual_lease").fetchall(),[('released',),('released',)])
    def test_existing_business_row_is_not_an_authority_or_cas_for_native(self):
        old=delegation.start(self.app,'fictional','old unrelated business task')
        with sqlite3.connect(self.app.path) as db:before=db.execute("SELECT * FROM dsh_delegation").fetchall()
        t=self.binding('actual new original input')
        self.assertTrue(t.native_only and delegation.current(self.app,t))
        self.assertFalse(delegation.current(self.app,replace(t)))
        self.assertFalse(delegation.text_current(self.app,t));self.assertFalse(delegation.pause(self.app,t))
        with self.assertRaises(ValueError):delegation.revise(self.app,t,'pretend ordinary correction')
        self.assertTrue(delegation.revoke(self.app,t))
        self.assertFalse(delegation.current(self.app,t))
        with delegation._db(self.app) as (db,_,__):
            self.assertTrue(delegation.native_revoked_in(self.app,db,t))
        with sqlite3.connect(self.app.path) as db:self.assertEqual(db.execute("SELECT * FROM dsh_delegation").fetchall(),before)
        self.assertTrue(delegation.retire_native_session(self.app,t))
        self.assertEqual(delegation.latest(self.app,'fictional'),old)
    def test_fresh_final_owner_veto_stops_actual_journal_before_input(self):
        owner_ok=[True];final_ok=[True];t=self.binding(current=lambda:owner_ok[0],confirm=lambda:final_ok[0])
        self.ticket(t,'a'*24);record,revoked,fence=visual_progress.begin_linked(self.app,t)
        self.assertTrue(record('reviewing',live=True))
        finish=fence.reserve();self.assertIsNotNone(finish)
        final_ok[0]=False
        with fence() as allowed:
            self.assertTrue(allowed)
            self.assertFalse(finish.owner_confirm())
        finish('not_sent')
        owner_ok[0]=False
        self.assertTrue(revoked())
        with fence() as allowed:self.assertFalse(allowed)
        with sqlite3.connect(self.app.path) as db:
            self.assertEqual(db.execute("SELECT state FROM visual_input_receipt").fetchall(),[('not_sent',)])
            self.assertEqual(db.execute("SELECT * FROM visual_input_hold").fetchall(),[])
    def test_unknown_physical_batch_and_hold_remain_after_native_owner_ends(self):
        cap,workers,confirm,policy,calls,actions=self.construct(unknown=True)
        cap._track_lease=True
        t=self.binding('first physical operation');ticket=self.ticket(t,'b'*24)
        result=cap.run(self.app,t,threading.Event(),progress=lambda _:True)
        self.assertEqual(result.receipts,('unknown',))
        self.assertTrue(result.uncertain_input);self.assertFalse(result.task_released)
        self.finish(t,ticket,result)
        self.assertFalse(self.guard.absent());self.assertFalse(cap.available())
        t2=self.binding('new scope after unknown');self.ticket(t2,'c'*24)
        again=cap.run(self.app,t2,threading.Event(),progress=lambda _:True)
        self.assertEqual(again.receipts,());self.assertEqual(workers,[1])
        with sqlite3.connect(self.app.path) as db:
            self.assertEqual(db.execute("SELECT task_id,state FROM visual_input_receipt").fetchall(),[(t.task_id,'unknown')])
            self.assertEqual(db.execute("SELECT task_id FROM visual_input_hold").fetchall(),[(t.task_id,)])
    def test_withdrawn_receipt_only_for_exact_stopped_native_owner(self):
        t=self.binding('stop current native scope');ticket=self.ticket(t,'d'*24)
        self.assertTrue(delegation.revoke(self.app,t))
        # Same physical scope only. This is a local veto, not physical release.
        self.assertFalse(delegation.current(self.app,t))
        self.assertTrue(task_history.finish_capability(self.app,ticket,'unknown',{
            'cleanup_known':False,'uncertain_input':True,'permission_retained':False},withdrawn=True))
        self.assertTrue(delegation.retire_native_session(self.app,t))
        with sqlite3.connect(self.app.path) as db:
            self.assertEqual(db.execute("SELECT status FROM observed_capability_receipt").fetchall(),[('unknown',)])
            self.assertIsNone(db.execute("SELECT name FROM sqlite_master WHERE name='dsh_delegation'").fetchone())
