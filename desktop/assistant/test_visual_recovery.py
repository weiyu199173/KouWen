"""Real original SQLite/task/liveness/private marker, fictional goals only.
No physical screen, worker/model or provider. Native factory is never called
by recovery; a new original OS consent would still precede actual input.
"""
import sqlite3,tempfile,unittest
from pathlib import Path
from desktop.assistant import Assistant,delegation,task_history
from desktop.dsh_visual.full_desktop import NativeDesktopCapability
from desktop.native.linux_qa_pointer_release import QAPointerRelease

class KnownReleaseRecovery(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory()));self.root.chmod(0o700)
        self.app=Assistant(self.root/'state.sqlite3')
        self.project='fictional'
        self.guard=QAPointerRelease(self.root)
        self.opens=[]
        def no_open(*a):self.opens.append(1);raise AssertionError('no native work in recovery')
        self.cap=NativeDesktopCapability(self.app,worker_factory=no_open,policy_factory=no_open,confirm_once=no_open,
            ask_factory=no_open,review_action=no_open,configured=lambda:True,release_guard=self.guard)
        self.addCleanup(lambda:getattr(self.app,'_dsh_live_creator',None) and self.app._dsh_live_creator.close())
    def old(self,evidence=None,retire=True):
        self.task=delegation.start(self.app,self.project,'fictional old effect')
        self.ticket=task_history.begin_capability(self.app,self.task,'visual','b'*24)
        self.assertIsNotNone(self.ticket)
        if evidence is None:evidence=dict(cleanup_known=True,uncertain_input=False)
        self.assertTrue(task_history.finish_capability(self.app,self.ticket,'unknown',evidence))
        if retire:self.assertTrue(delegation.retire_physical_unknown(self.app,self.task))
        self.old_receipt=task_history.capability_receipt(self.app,self.ticket)
        with delegation._db(self.app) as (db,_,__):self.epoch=db.execute('SELECT epoch FROM chat_epoch WHERE k=1').fetchone()[0]
        self.candidate=task_history.visual_recovery_candidate(self.app,self.project)
    def create(self,goal='fictional new effect',user_text='fictional explicit new request',recovery=None,release=None):
        return delegation.start_recovered_visual(self.app,self.project,goal,source='text',
            expected_stamp=self.task.project_stamp,expected_chat_epoch=self.epoch,
            recovery=self.candidate if recovery is None else recovery, release_current=self.cap.recovery_available if release is None else release,
            can_tick=None,user_text=user_text)
    def test_actual_old_path_fenced_fresh_known_release_retires_only_old_task(self):
        self.old()
        self.assertEqual(task_history.visual_fence(self.app,self.project),(self.task.task_id,self.task.revision,self.project,self.task.project_stamp))
        self.assertTrue(self.cap.recovery_available());self.assertIsNotNone(self.candidate)
        with self.assertRaises(ValueError):delegation.start(self.app,self.project,'fictional new effect',expected_predecessor=self.task,expected_chat_epoch=self.epoch)
        for goal,user in [('fictional old effect','fictional different request'),('fictional new effect',' FICTIOnAL OLD EFFECT! ')]:
            with self.assertRaises(ValueError):self.create(goal,user)
        new=self.create()
        self.assertNotEqual(new.task_id,self.task.task_id);self.assertTrue(delegation.current(self.app,new))
        self.assertFalse(delegation.current(self.app,self.task));self.assertTrue(delegation._marked(self.task,'stop'))
        self.assertIsNone(task_history.visual_fence(self.app,self.project))
        self.assertEqual(task_history.capability_receipt(self.app,self.ticket),self.old_receipt)
        self.assertEqual(self.old_receipt['status'],'unknown')
        self.assertTrue(task_history.retired_visual_goal(self.app,self.project,'fictional old effect','fictional request'))
        self.assertFalse(task_history.retired_visual_goal(self.app,self.project,'fictional different task','fictional request'))
        with self.assertRaises(ValueError):self.create('fictional another effect')
        self.assertEqual(self.opens,[])
    def test_unknown_or_retained_release_cannot_recover(self):
        for evidence in (dict(cleanup_known=False,uncertain_input=False),dict(cleanup_known=True,uncertain_input=True),
                        dict(cleanup_known=True,uncertain_input=False,permission_retained=True),{}):
            self.old(evidence)
            self.assertIsNone(self.candidate)
            with self.assertRaises(ValueError):self.create()
            self.assertEqual(task_history.capability_receipt(self.app,self.ticket),self.old_receipt)
        self.assertEqual(self.opens,[])
    def test_live_old_owner_and_current_unknown_seat_are_refused(self):
        self.old(retire=False);self.assertIsNone(self.candidate)
        self.assertTrue(delegation.retire_physical_unknown(self.app,self.task))
        self.candidate=task_history.visual_recovery_candidate(self.app,self.project)
        self.assertIsNotNone(self.candidate)
        identity=self.guard.create()
        try:
            self.assertFalse(self.cap.recovery_available())
            with self.assertRaises(ValueError):self.create()
            self.assertTrue(self.guard.current(identity));self.assertEqual(task_history.capability_receipt(self.app,self.ticket),self.old_receipt)
        finally:self.assertTrue(self.guard.clear_owned(identity))
    def test_epoch_and_changed_receipt_and_release_before_cas_are_refused(self):
        self.old();self.assertIsNotNone(self.candidate)
        values=iter([True,False])
        with self.assertRaises(ValueError):self.create(release=lambda:next(values))
        self.assertEqual(task_history.capability_receipt(self.app,self.ticket),self.old_receipt)
        # A stale candidate may not be consumed after the exact original row/epoch changed.
        with delegation._db(self.app,write=True) as (db,_,__):
            db.execute("UPDATE observed_capability_receipt SET evidence=? WHERE request_id=?",('{"cleanup_known":true,"uncertain_input":false,"model_done":true}',self.ticket.request_id))
        with self.assertRaises(ValueError):self.create()
        self.candidate=task_history.visual_recovery_candidate(self.app,self.project)
        self.assertTrue(task_history.forget(self.app,self.project))
        with self.assertRaises(ValueError):self.create()
        self.assertEqual(self.opens,[])
