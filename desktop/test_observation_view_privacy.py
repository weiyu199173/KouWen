"""Serialise desktop reporting with scoped local deletion, without capturing a device."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import time
import unittest
from unittest.mock import patch

from desktop.assistant import Assistant
from desktop.host import Host
from desktop.observation_ledger import observe, purge
from desktop.screen_watch import Watch
from desktop.test_monitor_status import http_host, settled


class ObservationViewPrivacyTests(unittest.TestCase):
    def setUp(self):
        self.start=int(time.time())-5
        root=Path(self.enterContext(TemporaryDirectory()))
        self.watch=Watch(root,"lab","run","QUAKE",self.start,300,(0.,0.),50.,3)
        self.profile=Assistant(self.watch.agent.path)
        with self.profile._db() as db:
            db.execute("BEGIN IMMEDIATE")
            observe(db,self.watch.scope,"424242",1,self.start+1,3,0,0,10,self.start+3)
        self.host=Host(self.profile)

    def delete(self):
        with self.profile._db() as db:
            db.execute("BEGIN IMMEDIATE")
            purge(db,self.watch.scope,"run")

    def query(self,request):
        self.assertTrue(request({"kind":"text","text":"查看观察简报 lab run 1"})["ok"])

    def assert_hidden(self,state):
        self.assertNotIn("424242",state["detail"])
        self.assertNotEqual(state["replySource"],"observation_summary")
        self.assertFalse(state["receiptCurrent"])

    def test_deletion_after_read_before_publish_discards_old_report(self):
        from desktop.observation_ledger import pet_report
        rendered,release=Event(),Event()
        def pending(*args,**kwargs):
            report=pet_report(*args,**kwargs)
            self.assertIn("424242",report["text"])
            rendered.set()
            self.assertTrue(release.wait(2))
            return report
        with http_host(self.host) as request,patch("desktop.observation_ledger.pet_report",side_effect=pending):
            self.query(request)
            try:
                self.assertTrue(rendered.wait(2))
                self.delete()
            finally:
                release.set()
            self.assert_hidden(settled(request))

    def test_poll_after_deletion_hides_previous_summary_and_restart_agrees(self):
        with http_host(self.host) as request:
            self.query(request)
            self.assertIn("424242",settled(request)["detail"])
            self.delete()
            self.assert_hidden(request())
            self.assert_hidden(request())
        with http_host(Host(Assistant(self.profile.path))) as request:
            self.query(request)
            self.assert_hidden(settled(request))

    def test_resume_snapshot_also_retires_after_deletion(self):
        with http_host(self.host) as request:
            self.assertTrue(request({"kind":"text","text":"查看观察续办 lab run"})["ok"])
            self.assertEqual(settled(request)["replySource"],"observation_resume")
            self.delete()
            self.assertIsNone(request()["replySource"])
