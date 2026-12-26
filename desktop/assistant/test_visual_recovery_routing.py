"""Original Host, fictional native result and actual SQLite recovery routing.

No user device, screen, model request or outside service.
"""
from desktop.assistant import delegation,task_history
from desktop.assistant.test_independent_root_host import RootCapabilityHost
from desktop.dsh_visual.gnome_live import SelectedWindowResult


class VisualRecoveryRouting(RootCapabilityHost):
    def old_unknown(self,*,physical_released=True):
        root=self.h._independent_root
        self.new_visual=root.visual.run
        def old(app,task,stop,*,progress):
            assert delegation.current(app,task)
            return SelectedWindowResult(task.task_id,task.revision,"unknown",physical_released,not physical_released,())
        root.visual.run=old
        self.command("fictional old window goal",dict(kind="visual",goal="fictional old operation"))
        self.old=root.work
        self.assertEqual(self.old.status,"unknown")
        self.assertFalse(delegation.current(self.app,self.old.task))
        self.before=task_history.capability_receipt(self.app,self.old.ticket)
        self.assertEqual(self.before["status"],"unknown")
        root.visual.run=self.new_visual
        root.visual.recovery_available=lambda:True
        return root

    def test_released_old_result_is_not_missing_capability_and_new_task_is_fresh(self):
        root=self.old_unknown()
        self.command("fictional new independent desktop goal",dict(kind="visual",goal="fictional distinct operation"))
        self.assertEqual(self.m.inputs[-1]["payload"]["visualState"],"recoverable")
        self.assertTrue(self.m.inputs[-1]["payload"]["capabilities"]["visual"])
        fresh=root.work
        self.assertEqual(fresh.status,"needs_user_verification")
        self.assertEqual(self.visual_calls,[fresh.task])
        self.assertNotEqual(fresh.task.task_id,self.old.task.task_id)
        self.assertEqual(task_history.capability_receipt(self.app,self.old.ticket),self.before)
        self.assertFalse(delegation.current(self.app,self.old.task))
        self.assertEqual(self.peers,[])
        self.assertTrue(task_history.recovered_visual_successor(self.app,fresh.task))
        self.assertFalse(task_history.recovered_visual_successor(self.app,self.old.task))

    def test_unconfirmed_native_release_explains_and_cannot_start_another_task(self):
        root=self.old_unknown(physical_released=False)
        self.command("fictional new desktop goal",dict(kind="visual",goal="fictional different"))
        self.assertEqual(self.m.inputs[-1]["payload"]["visualState"],"blocked")
        self.assertFalse(self.m.inputs[-1]["payload"]["capabilities"]["visual"])
        self.assertIs(root.work,self.old)
        self.assertEqual(self.visual_calls,[])
        self.assertEqual(task_history.capability_receipt(self.app,self.old.ticket),self.before)
        self.assertEqual(self.peers,[])
        self.command("fictional public question",dict(kind="web_lookup",query="fictional public query"))
        self.assertEqual(len(self.web_calls),1)
        self.assertEqual(task_history.capability_receipt(self.app,self.old.ticket),self.before)

    def test_no_old_goal_replay_even_in_new_root_request(self):
        root=self.old_unknown()
        self.command("try old again",dict(kind="visual",goal=self.old.task.goal))
        self.assertEqual(self.h.phase,"error")
        self.assertIs(root.work,self.old)
        self.assertEqual(self.visual_calls,[])
        self.command("fictional distinct task",dict(kind="visual",goal="fictional different"))
        self.assertEqual(len(self.visual_calls),1)
        fresh=root.work
        self.command("try old again",dict(kind="visual",goal=self.old.task.goal))
        self.assertEqual(self.h.phase,"error")
        self.assertEqual(self.visual_calls,[fresh.task])
        self.assertEqual(task_history.capability_receipt(self.app,self.old.ticket),self.before)

    def test_new_original_host_recovers_historical_unknown_after_restart(self):
        from desktop.assistant import Assistant
        from desktop.qa.native_official_companion_text import CompanionHost
        old_root=self.old_unknown()
        old_host=self.h
        # Simulate application restart via a new actual Assistant/Host and
        # root owner reading the same private DB; no adoption of the old owner.
        old_root.close()
        app=Assistant(self.app.path)
        # A real new launcher creates a fresh private link and wire-lock
        # identity. Reuse of a prior Host's transport is deliberately denied
        # by the active-DSH admission guard; simulate the new process exactly.
        from desktop.assistant.official_ordinary_link import OfficialOrdinaryLink
        from unittest.mock import patch
        self.link.close()
        pair=self.root/"fictional-new-pair";pair.mkdir(mode=0o700)
        self.link=OfficialOrdinaryLink(pair,"b"*64,object(),fixture=True)
        self.addCleanup(self.link.close)
        self.enterContext(patch.object(self.link,"available",side_effect=lambda:self.connected))
        self.h=CompanionHost(app,dsh=self.link,dsh_text_only=True,plain_keyboard=True,dsh_project_name="fictional")
        self.addCleanup(self.h.begin_shutdown)
        old_app=self.app;self.app=app
        self.assertTrue(self.h.bind_independent_root(self.m,authorized=lambda:True,authorize_dsh=lambda *_:True,
            share_recent=True,share_task=True,visual=old_root.visual))
        root=self.h._independent_root
        self.assertEqual(root._historical_unknown,self.old.task)
        self.command("fictional new task after restart",dict(kind="visual",goal="fictional fresh desktop operation"))
        self.assertEqual(self.m.inputs[-1]["payload"]["visualState"],"recoverable")
        fresh=root.work
        self.assertEqual(fresh.status,"needs_user_verification")
        self.assertEqual(self.visual_calls,[fresh.task])
        self.assertNotEqual(fresh.task.task_id,self.old.task.task_id)
        self.assertIsNone(root._historical_unknown)
        self.assertEqual(task_history.capability_receipt(app,self.old.ticket),self.before)
        self.assertTrue(delegation.current(app,fresh.task));self.assertFalse(delegation.current(old_app,self.old.task))
        self.assertEqual(self.peers,[])

    def test_verified_historical_zero_submit_routes_new_same_goal_as_distinct_task(self):
        from desktop.assistant import visual_progress
        root=self.h._independent_root;new_visual=root.visual.run
        def old(app,task,stop,*,progress):
            record,revoked,gate=visual_progress.begin_linked(app,task)
            assert record("waiting_model",live=True)
            assert record("unverified")
            # Historical pre-fix Root outcome remains unknown, with actual
            # original linked zero-submit evidence in the archive.
            return SelectedWindowResult(task.task_id,task.revision,"unknown",True,False,())
        root.visual.run=old
        self.command("fictional explicit visual task",dict(kind="visual",goal="fictional operation"))
        predecessor=root.work;before=task_history.capability_receipt(self.app,predecessor.ticket)
        self.assertEqual(before["status"],"unknown");self.assertFalse(delegation.current(self.app,predecessor.task))
        root.visual.run=new_visual;root.visual.recovery_available=lambda:True
        self.command("fictional explicit visual task",dict(kind="visual",goal="fictional operation"))
        self.assertEqual(self.m.inputs[-1]["payload"]["visualState"],"recoverable_no_submit")
        self.assertNotEqual(root.work.task.task_id,predecessor.task.task_id)
        self.assertEqual(self.visual_calls,[root.work.task])
        self.assertEqual(task_history.capability_receipt(self.app,predecessor.ticket),before)
