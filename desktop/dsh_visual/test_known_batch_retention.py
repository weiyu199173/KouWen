"""Real inherited-pipe worker and original SQLite; fictional takeovers only."""
import sqlite3,threading,unittest
from desktop.assistant import delegation,task_history,visual_progress
from .test_full_desktop import NativeDesktopTest as _Base
from .full_desktop import DesktopDecision

class KnownBatchRetention(unittest.TestCase):
    setUp=_Base.setUp
    construct=_Base.construct

    def test_submitted_batch_then_actual_takeover_retains_grant_without_replay(self):
        cap,workers,confirm,policy,*_=self.construct()
        cap._track_lease=True
        active=threading.Event();calls=[]
        policy.task_interrupted=active.is_set
        policy.task_interruption_reason=lambda:'desktop_activity'
        policy.begin_task=lambda:(active.clear() or True)
        first=delegation.start(self.app,'fictional','fictional old effect')
        ticket=task_history.begin_capability(self.app,first,'visual','a'*24)
        self.assertIsNotNone(ticket)
        def ask_factory(app,task,stop,current):
            def ask(png,facts,history):
                calls.append((task.task_id,facts['after_action']))
                if task is first and not facts['after_action']:return DesktopDecision('action','none','click 25 20','')
                if task is first:active.set();return DesktopDecision('done','verified','','fictional stale answer')
                return DesktopDecision('done','none','','fictional current observation')
            return ask
        cap._ask_factory=ask_factory
        result=cap.run(self.app,first,threading.Event(),progress=lambda stage:True)
        self.assertEqual(result.receipts,('submitted',));self.assertEqual(result.status,'unverified')
        self.assertTrue(result.task_released);self.assertFalse(result.uncertain_input)
        self.assertTrue(result.permission_retained);self.assertTrue(cap.permission_active());self.assertFalse(self.guard.absent())
        with delegation._db(self.app) as (db,_,__):
            self.assertFalse(visual_progress.no_submit_checkpoint_in(self.app,db,first))
            self.assertEqual(db.execute('SELECT state,goal_verified FROM visual_input_receipt WHERE task_id=?',(first.task_id,)).fetchall(),[('submitted',0)])
            original_hold=db.execute('SELECT task_id,revision,run FROM visual_input_hold').fetchall();self.assertEqual(len(original_hold),1)
            self.assertTrue(visual_progress.known_submitted_checkpoint_in(self.app,db,first,submitted_count=1))
            self.assertFalse(visual_progress.known_submitted_checkpoint_in(self.app,db,first,submitted_count=2))
        # Contradictory durable input receipt or lost task hold is not an
        # acknowledged physical batch; temporary fixture changes roll back.
        for statement in ("UPDATE visual_input_receipt SET state='intent' WHERE task_id=?",
                "UPDATE visual_input_receipt SET state='unknown' WHERE task_id=?",
                "DELETE FROM visual_input_hold WHERE task_id=?"):
            with sqlite3.connect(self.app.path) as db:
                db.execute("BEGIN IMMEDIATE");db.execute(statement,(first.task_id,))
                self.assertFalse(visual_progress.known_submitted_checkpoint_in(self.app,db,first));db.rollback()
        evidence=dict(cleanup_known=True,uncertain_input=False,permission_retained=True,readback_changed=result.readback_changed,model_done=False)
        self.assertTrue(task_history.finish_capability(self.app,ticket,'unknown',evidence))
        self.assertTrue(delegation.retire_physical_unknown(self.app,first))
        recovery=task_history.visual_recovery_candidate(self.app,'fictional')
        self.assertIsNotNone(recovery);self.assertFalse(recovery.no_submit);self.assertTrue(cap.recovery_available(recovery))
        with delegation._db(self.app) as (db,_,__):epoch=db.execute('SELECT epoch FROM chat_epoch WHERE k=1').fetchone()[0]
        def create(text):return delegation.start_recovered_visual(self.app,'fictional',text,source='text',expected_stamp=first.project_stamp,
            expected_chat_epoch=epoch,recovery=recovery,release_current=lambda:cap.recovery_available(recovery),can_tick=None,user_text=text,permit_same_no_submit=True)
        with self.assertRaises(ValueError):create(first.goal)
        next_task=create('fictional independent observation')
        later=task_history.begin_capability(self.app,next_task,'visual','b'*24);self.assertIsNotNone(later)
        r=cap.run(self.app,next_task,threading.Event(),progress=lambda stage:True)
        self.assertEqual(r.status,'observed');self.assertTrue(r.permission_retained);self.assertEqual(r.receipts,())
        self.assertEqual(workers, [1]);self.assertEqual(confirm,[1]);self.assertEqual(policy.approvals,1)
        self.assertEqual(task_history.capability_receipt(self.app,ticket)['status'],'unknown')
        with delegation._db(self.app) as (db,_,__):self.assertEqual(db.execute('SELECT task_id,revision,run FROM visual_input_hold').fetchall(),original_hold)
        self.assertEqual(calls,[(first.task_id,False),(first.task_id,True),(next_task.task_id,False)])
