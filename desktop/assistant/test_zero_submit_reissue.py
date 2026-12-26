"""Actual original SQLite task/effect checkpoint/receipt ledger. Fictional
goals, no model, device, UI or network. No old unknown receipt is upgraded.
"""
import tempfile,unittest
from pathlib import Path
from desktop.assistant import Assistant,delegation,task_history,visual_progress
from desktop.native.linux_qa_pointer_release import QAPointerRelease
from desktop.dsh_visual.full_desktop import NativeDesktopCapability

class ZeroSubmitReissue(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory()));self.root.chmod(0o700)
        self.app=Assistant(self.root/'state.sqlite3');self.project='fictional'
        self.guard=QAPointerRelease(self.root)
        def deny(*_):raise AssertionError('no native grant in retirement')
        self.cap=NativeDesktopCapability(self.app,worker_factory=deny,policy_factory=deny,confirm_once=deny,
            ask_factory=deny,review_action=deny,configured=lambda:True,release_guard=self.guard)
        self.addCleanup(lambda:getattr(self.app,'_dsh_live_creator',None) and self.app._dsh_live_creator.close())
    def old(self,known=True,goal='fictional old goal',outcome='stale_review'):
        self.old_task=delegation.start(self.app,self.project,goal)
        self.ticket=task_history.begin_capability(self.app,self.old_task,'visual','a'*24)
        if known:
            rec,_,_=visual_progress.begin_linked(self.app,self.old_task)
            self.assertTrue(rec(outcome))
        self.assertTrue(task_history.finish_capability(self.app,self.ticket,'unknown',dict(cleanup_known=True,uncertain_input=False,permission_retained=False,readback_changed=False,model_done=False)))
        self.assertTrue(delegation.retire_physical_unknown(self.app,self.old_task))
        self.candidate=task_history.visual_recovery_candidate(self.app,self.project)
        self.assertIsNotNone(self.candidate)
        with delegation._db(self.app) as (db,_,__):self.epoch=db.execute('SELECT epoch FROM chat_epoch WHERE k=1').fetchone()[0]
        return self.old_task,self.ticket
    def create(self,goal,*,permit=False,user_text=None):
        return delegation.start_recovered_visual(self.app,self.project,goal,source='text',
            expected_stamp=self.old_task.project_stamp,expected_chat_epoch=self.epoch,recovery=self.candidate,
            release_current=lambda:self.cap.recovery_available(self.candidate),can_tick=None,
            user_text=goal if user_text is None else user_text,permit_same_no_submit=permit)
    def test_only_new_explicit_same_goal_after_exact_zero_submit(self):
        old,ticket=self.old()
        self.assertTrue(self.candidate.no_submit)
        with self.assertRaises(ValueError):self.create(old.goal)
        new=self.create(old.goal,permit=True)
        self.assertNotEqual(new.task_id,old.task_id);self.assertTrue(delegation.current(self.app,new))
        self.assertTrue(delegation._marked(old,'stop'));self.assertFalse(delegation.current(self.app,old))
        self.assertEqual(task_history.capability_receipt(self.app,ticket)['status'],'unknown')
        self.assertFalse(task_history.retired_visual_goal(self.app,self.project,old.goal,old.goal))
        with delegation._db(self.app) as (db,_,__):
            self.assertEqual(db.execute("SELECT no_submit_confirmed FROM observed_visual_retirement").fetchone(),(1,))
    def test_same_unknown_effect_and_prior_unknown_hash_never_replayed(self):
        old,ticket=self.old(False)
        self.assertFalse(self.candidate.no_submit)
        with self.assertRaises(ValueError):self.create(old.goal,permit=True)
        self.create('fictional different goal',permit=True)
        self.assertTrue(task_history.retired_visual_goal(self.app,self.project,old.goal,old.goal))
        self.old(True,goal=old.goal)
        self.assertTrue(self.candidate.no_submit)
        # Older unresolved outcome with same hash still blocks despite this
        # one exact zero-submit event.
        with self.assertRaises(ValueError):self.create(old.goal,permit=True)
        self.assertEqual(task_history.capability_receipt(self.app,ticket)['status'],'unknown')
    def test_legacy_retirement_hash_cannot_be_inferred_zero(self):
        old,_=self.old()
        with delegation._db(self.app,write=True) as (db,_,__):
            db.execute("""CREATE TABLE observed_visual_retirement(scope TEXT,epoch TEXT,task_id TEXT,revision INTEGER,
                       goal_hash TEXT,original_hash TEXT,successor_id TEXT,PRIMARY KEY(scope,epoch,task_id,revision))""")
            h=task_history._visual_goal_hash(old.goal)
            db.execute("INSERT INTO observed_visual_retirement VALUES(?,?,?,?,?,?,?)",
                (self.candidate.scope,self.candidate.epoch,'f'*32,1,h,h,'e'*32))
        self.assertTrue(task_history.retired_visual_goal(self.app,self.project,old.goal,old.goal))
        with self.assertRaises(ValueError):self.create(old.goal,permit=True)
        self.create('fictional genuinely separate goal')
        with delegation._db(self.app) as (db,_,__):
            self.assertEqual(db.execute("SELECT no_submit_confirmed FROM observed_visual_retirement WHERE task_id=?",('f'*32,)).fetchone(),(0,))
    def test_candidate_no_submit_revalidated_before_transaction(self):
        old,t=self.old()
        self.assertTrue(self.candidate.no_submit)
        with delegation._db(self.app,write=True) as (db,_,__):
            view=visual_progress._view(db)
            db.execute("INSERT INTO visual_input_hold VALUES(?,?,?)",(old.task_id,old.revision,view.run))
        with self.assertRaises(ValueError):self.create(old.goal,permit=True)
        self.assertEqual(task_history.capability_receipt(self.app,t)['status'],'unknown')


    def test_exact_unverified_zero_receipts_current_reissue(self):
        old,ticket=self.old(outcome='unverified')
        self.assertTrue(self.candidate.no_submit)
        self.assertIsNone(self.candidate.lease)
        self.assertIsNone(self.candidate.legacy_review)
        new=self.create(old.goal,permit=True)
        self.assertNotEqual(new.task_id,old.task_id)
        self.assertTrue(delegation.current(self.app,new))
        self.assertEqual(task_history.capability_receipt(self.app,ticket)['status'],'unknown')


    def test_existing_durable_legacy_review_can_prove_only_its_old_retired_hash(self):
        old=delegation.start(self.app,self.project,'fictional prior legacy goal')
        ticket=task_history.begin_capability(self.app,old,'visual','c'*24)
        rec,_,_=visual_progress.begin_linked(self.app,old);self.assertTrue(rec('stale_review'))
        self.assertTrue(task_history.finish_capability(self.app,ticket,'unknown',dict(cleanup_known=True,uncertain_input=False,permission_retained=True)))
        self.assertTrue(delegation.retire_physical_unknown(self.app,old))
        self.assertIsNone(task_history.visual_recovery_candidate(self.app,self.project))
        token=f"{old.task_id}:{old.revision}:{ticket.epoch}"
        self.assertTrue(task_history.record_legacy_visual_release_review(self.app,self.project,token,self.cap.recovery_available))
        self.old_task=old;self.candidate=task_history.visual_recovery_candidate(self.app,self.project)
        self.assertIsNotNone(self.candidate.legacy_review)
        with delegation._db(self.app) as (db,_,__):self.epoch=db.execute('SELECT epoch FROM chat_epoch WHERE k=1').fetchone()[0]
        self.create('fictional separate successor')
        # Shape of actual earlier installed retirement without no_submit
        # column, but with original genuine durable legacy review intact.
        with delegation._db(self.app,write=True) as (db,_,__):
            db.execute("ALTER TABLE observed_visual_retirement DROP COLUMN no_submit_confirmed")
        self.assertFalse(task_history.retired_visual_goal(self.app,self.project,old.goal,old.goal))
        self.assertEqual(task_history.capability_receipt(self.app,ticket)['status'],'unknown')
        with delegation._db(self.app,write=True) as (db,_,__):
            db.execute("UPDATE observed_visual_legacy_release_review SET evidence_hash=? WHERE task_id=?",('f'*64,old.task_id))
        self.assertTrue(task_history.retired_visual_goal(self.app,self.project,old.goal,old.goal))
