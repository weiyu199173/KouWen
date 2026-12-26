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
        self.assertIn("没有发送键鼠输入",self.h.detail)
        self.assertIn("桌面授权",self.h.detail)
        # Settled local Task is not a successful user goal.
        self.command("did you perform the fictional operation",dict(kind="reply",message="fictional response"))
        self.assertEqual(self.m.inputs[-1]["payload"]["task"]["state"],"not_admitted")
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
        self.assertIn("输入资源已确认释放",self.h.detail)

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
        self.assertIn("没有发送键鼠输入",self.h.detail)
        self.assertIn("仍开启",self.h.detail)
        self.assertEqual(task_history.capability_receipt(self.app,w.ticket)["evidence"]["no_input_submitted"],True)

    def test_unverified_missing_linked_checkpoint_is_not_zero_input_evidence(self):
        w=self.stale(outcome="unverified",receipts=(),durable="none")
        self.assertEqual(w.status,"unknown")
        self.assertNotIn("没有发送键鼠输入",self.h.detail)
