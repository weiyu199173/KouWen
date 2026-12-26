"""Actual original Root Host and SQLite visual journal; fictional worker results.
No device, provider, real screen, input or user data.
"""
from desktop.assistant import delegation,task_history,visual_progress
from desktop.assistant.test_independent_root_host import RootCapabilityHost
from desktop.dsh_visual.full_desktop import DesktopVisualResult


class KnownNoSubmitRoot(RootCapabilityHost):
    def stale(self,*,durable="no_write",retained=True,receipts=("not_sent",),outcome="stale_review"):
        self.root=self.h._independent_root;self.original=self.root.visual.run
        self.root.visual.permission_state=lambda:dict(permission_active=retained,operation_active=False,stop_pending=False)
        def visual(app,task,stop,*,progress):
            assert delegation.current(app,task)
            assert progress("reviewing")
            if durable!="none":
                record,revoked,gate=visual_progress.begin_linked(app,task)
                assert record("reviewing",live=True)
                if durable in ("submitted","not_sent"):
                    finish=gate.reserve();assert callable(finish);finish(durable)
                assert record(outcome)
            return DesktopVisualResult(task.task_id,task.revision,outcome,True,retained,False,receipts)
        self.root.visual.run=visual
        self.command("fictional current desktop operation",dict(kind="visual",goal="fictional initial goal"))
        self.old=self.root.work
        return self.old

    def test_known_zero_native_submission_is_not_an_unknown_effect_or_completed_goal(self):
        w=self.stale()
        self.assertEqual(w.status,"not_admitted")
        self.assertTrue(w.released)
        self.assertTrue(delegation.current(self.app,w.task))
        self.assertIsNone(task_history.visual_fence(self.app,w.task.project))
        evidence=task_history.capability_receipt(self.app,w.ticket)
        self.assertEqual(evidence["status"],"not_admitted")
        self.assertEqual(evidence["evidence"]["no_input_submitted"],True)
        self.assertIn("没有执行电脑操作",self.h.detail)
        self.assertIn("桌面共享",self.h.detail)
        # Settled local Task is not a successful user goal.
        self.command("did you perform the fictional operation",dict(kind="reply",message="fictional response"))
        self.assertIsNone(self.m.inputs[-1]["payload"]["task"])
        self.assertEqual(self.m.inputs[-1]["payload"]["previousVisual"],{"goal":w.task.goal,"state":"not_admitted"})
        self.root.visual.run=self.original
        self.command("fictional independently requested new operation",dict(kind="visual",goal="fictional distinct goal"))
        self.assertEqual(self.root.work.status,"needs_user_verification")
        self.assertNotEqual(self.root.work.task.task_id,w.task.task_id)
        self.assertEqual(self.visual_calls,[self.root.work.task])
        self.assertEqual(task_history.capability_receipt(self.app,w.ticket),evidence)

    def test_all_exact_refusals_and_not_sent_receipt_are_known_no_submit(self):
        w=self.stale(durable="not_sent",retained=False,receipts=("not_sent","not_sent"))
        self.assertEqual(w.status,"not_admitted")
        self.assertEqual(task_history.capability_receipt(self.app,w.ticket)["evidence"]["no_input_submitted"],True)
        self.assertIn("没有执行电脑操作",self.h.detail)

    def test_actual_prior_submission_cannot_be_reclassified_by_a_refusal(self):
        w=self.stale(durable="submitted",retained=True,receipts=("submitted","not_sent"))
        self.assertEqual(w.status,"unknown")
        self.assertFalse(delegation.current(self.app,w.task))
        self.assertEqual(task_history.capability_receipt(self.app,w.ticket)["status"],"unknown")
        self.assertIn("此前有键鼠输入已提交",self.h.detail)
        self.assertNotIn("没有发送键鼠输入",self.h.detail)

    def test_missing_original_durable_proof_never_borrows_not_sent_claim(self):
        w=self.stale(durable="none")
        self.assertEqual(w.status,"unknown")
        self.assertEqual(task_history.capability_receipt(self.app,w.ticket)["status"],"unknown")
        self.assertNotIn("没有发送键鼠输入",self.h.detail)

    def test_contradictory_durable_submission_cannot_be_erased_by_not_sent_result(self):
        w=self.stale(durable="submitted",receipts=("not_sent",))
        self.assertEqual(w.status,"unknown")
        self.assertEqual(task_history.capability_receipt(self.app,w.ticket)["status"],"unknown")
        self.assertNotIn("没有发送键鼠输入",self.h.detail)

    def test_known_no_submit_does_not_block_explicitly_requested_new_dsh_task(self):
        w=self.stale()
        self.assertEqual(w.status,"not_admitted")
        self.command("use DSH for fictional distinct work",dict(kind="independent",goal="fictional distinct DSH goal"))
        self.assertEqual(len(self.peers),1)
        self.assertFalse(delegation.current(self.app,w.task))
        self.assertEqual(task_history.capability_receipt(self.app,w.ticket)["status"],"not_admitted")

    def test_unverified_before_input_keeps_truthful_root_reply_and_no_fence(self):
        w=self.stale(outcome="unverified",receipts=())
        self.assertEqual(w.status,"not_admitted")
        self.assertTrue(w.released)
        self.assertIsNone(task_history.visual_fence(self.app,w.task.project))
        self.assertIn("没有执行电脑操作",self.h.detail)
        self.assertIn("仍开启",self.h.detail)
        self.assertEqual(task_history.capability_receipt(self.app,w.ticket)["evidence"]["no_input_submitted"],True)

    def test_unverified_missing_linked_checkpoint_is_not_zero_input_evidence(self):
        w=self.stale(outcome="unverified",receipts=(),durable="none")
        self.assertEqual(w.status,"unknown")
        self.assertNotIn("没有发送键鼠输入",self.h.detail)

    def test_exact_old_submitted_same_new_request_is_only_read_only_when_actual_capability_supports_it(self):
        import sqlite3
        w=self.stale(durable="submitted",retained=False,receipts=("submitted",))
        self.assertEqual(w.status,"unknown")
        original=task_history.capability_receipt(self.app,w.ticket)
        self.root.visual.recovery_available=lambda:True
        self.root._observation_only_supported=lambda:True  # fictional exact capability contract
        seen=[]
        def observe(app,task,stop,*,progress):
            current=self.root.work
            self.assertIs(current.proposal.observe_only,True);self.assertIs(current.proposal.app_launch,False)
            self.assertIs(current.proposal.existing_focus_only,False)
            self.assertFalse(self.root.authorize_native_app_launch(app,task,current.job.intent,current.proposal))
            for command in ("click 5 5","press super",'type "fictional"', 'open "fiction.desktop"'):
                self.assertFalse(self.root.review_native_action(app,task,command,None,lambda:True))
            record,revoked,gate=visual_progress.begin_linked(app,task)
            self.assertTrue(record("unverified"))
            seen.append(task)
            return DesktopVisualResult(task.task_id,task.revision,"observed",True,False,False,(),False,True,"fictional current observed state")
        self.root.visual.run=observe
        self.command("fictional current desktop operation",dict(kind="visual",goal="fictional initial goal"))
        self.assertEqual(len(seen),1);self.assertNotEqual(seen[0].task_id,w.task.task_id)
        self.assertEqual(self.root.work.status,"completed")
        self.assertEqual(task_history.capability_receipt(self.app,w.ticket),original)
        with sqlite3.connect(self.app.path) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM visual_input_receipt WHERE state='submitted' AND goal_verified=0").fetchone(),(1,))
            self.assertEqual(db.execute("SELECT COUNT(*) FROM visual_input_hold WHERE task_id=?",(w.task.task_id,)).fetchone(),(1,))
            self.assertEqual(db.execute("SELECT no_submit_confirmed FROM observed_visual_retirement WHERE task_id=?",(w.task.task_id,)).fetchone(),(0,))
        self.assertTrue(task_history.retired_visual_goal(self.app,w.task.project,w.task.goal,w.task.original_goal))
        # Without the actual restricted implementation the SAME previously
        # submitted objective still cannot be authorized as another input.
        self.root._observation_only_supported=lambda:False
        self.command("fictional current desktop operation",dict(kind="visual",goal="fictional initial goal"))
        self.assertEqual(len(seen),1)
        self.assertEqual(self.h.snapshot(native=True)["independentRootDiagnostic"],"visual_replay_denied")
        self.assertEqual(task_history.capability_receipt(self.app,w.ticket),original)

    def test_same_old_app_is_narrowed_to_existing_focus_only_never_generic_input(self):
        import time,sqlite3
        from desktop.dsh_visual.desktop_policy import DesktopPolicySample
        w=self.stale(durable="submitted",retained=False,receipts=("submitted",))
        self.assertEqual(w.status,"unknown")
        original=task_history.capability_receipt(self.app,w.ticket)
        self.root.visual.recovery_available=lambda:True
        self.root.visual.app_launch_available=lambda:True
        self.root.visual.permission_state=lambda:dict(permission_active=True,operation_active=True,stop_pending=False)
        self.root._observation_only_supported=lambda:True
        self.root._existing_focus_only_supported=lambda:True  # fictional exact v6 contract
        seen=[]
        def focus(app,task,stop,*,progress):
            current=self.root.work
            self.assertIs(current.proposal.existing_focus_only,True)
            self.assertIs(current.proposal.observe_only,False);self.assertIs(current.proposal.app_launch,True)
            self.assertTrue(self.root.authorize_native_app_launch(app,task,current.job.intent,current.proposal))
            now=time.monotonic_ns();p=DesktopPolicySample(1,now,now-1,(0,0,100,100),(),1,False,(0,0,100,100))
            for command in ("click 5 5","press super",'type "fictional"','open "/arbitrary/path"'):
                self.assertFalse(self.root.review_native_action(app,task,command,p,lambda:True))
            self.assertTrue(self.root.review_native_action(app,task,'open "fiction.desktop"',p,lambda:True))
            # This is only the Root authorization gate. C's actual v6
            # existing-only activation must then prove the current target;
            # no simulated result here is a device submission.
            record,revoked,gate=visual_progress.begin_linked(app,task)
            self.assertTrue(record("unverified"));seen.append(task)
            return DesktopVisualResult(task.task_id,task.revision,"observed",True,False,False,(),False,True)
        self.root.visual.run=focus
        self.command("fictional current desktop operation",dict(kind="visual",goal="fictional initial goal",appLaunch=True))
        self.assertEqual(len(seen),1);self.assertNotEqual(seen[0].task_id,w.task.task_id)
        self.assertEqual(task_history.capability_receipt(self.app,w.ticket),original)
        with sqlite3.connect(self.app.path) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM visual_input_receipt WHERE state='submitted' AND goal_verified=0").fetchone(),(1,))
            self.assertEqual(db.execute("SELECT COUNT(*) FROM visual_input_hold WHERE task_id=?",(w.task.task_id,)).fetchone(),(1,))
