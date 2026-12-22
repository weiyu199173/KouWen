"""Defensive final state publication, using only fictional local profile data."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
from types import SimpleNamespace
from time import time
import unittest
from unittest.mock import Mock, patch

from desktop.assistant import Assistant
from desktop.host import Host
from desktop.observation_ledger import observe, purge, read_report
from desktop.screen_watch import Watch
from desktop.test_monitor_status import http_host, settled


class ObservationRefreshPublicationTest(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(TemporaryDirectory()))
        self.start=int(time())-12
        self.watch=self.make_run("first","424242")
        self.other=self.make_run("other","676767")
        self.profile=Assistant(self.watch.agent.path)
        self.host=Host(self.profile)

    def make_run(self, run, event):
        watch=Watch(self.root,"lab",run,"QUAKE",self.start,300,(0.,0.),50.,3)
        with watch.agent._db() as db:
            db.execute("BEGIN IMMEDIATE")
            observe(db,watch.scope,event,1,self.start+1,3,0,0,10,self.start+3)
        return watch

    def delete(self, watch):
        with self.profile._db() as db:
            db.execute("BEGIN IMMEDIATE")
            purge(db,watch.scope,watch.scope.run_id)

    def show(self, request):
        self.assertTrue(request({"kind":"text","text":"查看观察简报 lab first 1"})["ok"])
        self.assertIn("424242",settled(request)["detail"])

    def while_building_state(self,request,change):
        waiting,go=Event(),Event()
        old_due=self.profile.due
        def slow_reminders(*args,**kwargs):
            if not waiting.is_set():
                waiting.set()
                self.assertTrue(go.wait(3))
            return old_due(*args,**kwargs)
        values=[]
        def get():
            try: values.append(request())
            except Exception as exc: values.append(exc)
        with patch.object(self.profile,"due",side_effect=slow_reminders):
            thread=Thread(target=get,daemon=True)
            thread.start()
            try:
                self.assertTrue(waiting.wait(2))
                change()
            finally:
                go.set()
                thread.join(4)
        self.assertFalse(thread.is_alive())
        self.assertNotIsInstance(values[0],Exception)
        return values[0]

    def test_pending_http_response_retires_a_run_deleted_after_early_read(self):
        with http_host(self.host) as request:
            self.show(request)
            state=self.while_building_state(request,lambda:self.delete(self.watch))
            self.assertNotIn("424242",state["detail"])
            self.assertIsNone(state["replySource"])
            self.assertFalse(state["receiptCurrent"])
            self.assertNotIn("424242",request()["detail"])

    def test_new_dialogue_clear_transition_retires_the_pending_display_not_the_separate_ledger(self):
        with http_host(self.host) as request:
            self.show(request)
            def clean():
                self.assertTrue(request({"kind":"text","text":"清除最近对话"})["ok"])
                self.assertIn("已清除最近对话",settled(request)["detail"])
            state=self.while_building_state(request,clean)
            self.assertNotIn("424242",state["detail"])
            self.assertIsNone(state["replySource"])
            self.assertEqual(read_report(self.profile.path,"lab","first",1)["known"],1)
            self.show(request)  # The explicitly retained ledger is a separate scope.

    def test_unrelated_run_removal_does_not_retire_the_active_display(self):
        with http_host(self.host) as request:
            self.show(request)
            state=self.while_building_state(request,lambda:self.delete(self.other))
            self.assertIn("424242",state["detail"])
            self.assertNotIn("676767",state["detail"])
            self.assertEqual(state["replySource"],"observation_summary")

    def test_cross_profile_denial_does_not_return_mixed_auxiliary_payloads(self):
        separate=Assistant(self.root/"separate"/"state.sqlite3")
        with self.profile._db() as db:
            db.execute("INSERT INTO reminders(at,body) VALUES(?,?)",(self.start,"prior-profile-reminder"))
        with http_host(self.host) as request:
            self.show(request)
            self.assertTrue(self.host._store_voice_draft("prior-profile-voice"))
            from desktop.timeline import Timeline
            self.host.timeline=Timeline()
            self.host._order_preview=Mock()
            self.host._order_preview.projection.return_value=(
                {"origin":"prior-profile-scope"},{"text":"prior-profile-preview"})
            old_pending=SimpleNamespace(request_id="opaque-test-offer",text="prior-profile-external-preview")
            def replace_profile():
                with self.host.lock:
                    self.host.assistant=separate
            with patch.object(self.host,"_mock_preview_locked", return_value=old_pending):
                denied=self.while_building_state(request,replace_profile)
        self.assertIsNone(denied["voiceDraft"])  # explicit clearing, not old detached payload
        self.assertIsNone(denied["reminder"])
        self.assertIsNone(denied["receipt"])
        self.assertNotIn("prior-profile",repr(denied))
        self.assertNotIn("orderPreview",denied)
        self.assertNotIn("externalApproval",denied)
        self.assertEqual(denied["phase"],"error")
