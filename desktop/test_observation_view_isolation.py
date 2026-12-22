"""Ordinary concurrent local read/delete/rebuild behavior, no device or network service."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
from time import monotonic, sleep, time
import unittest
from unittest.mock import patch

from desktop.assistant import Assistant
from desktop.host import Host
from desktop.observation_ledger import observe, purge
from desktop.screen_watch import Watch
from desktop.test_monitor_status import http_host, settled


class ObservationIsolationTest(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(TemporaryDirectory()))
        self.start=int(time())-10
        self.first=self.make_watch(self.root,"first","424242")
        self.other=self.make_watch(self.root,"other","979797")
        self.profile=Assistant(self.first.agent.path)
        self.calls=[]
        def fake_action(*inputs,**kw):
            self.calls.append((inputs,kw["approved"]))
            return {"status":"verified","result":7,"evidence":"native-calculator-display"}
        self.host=Host(self.profile,executor=fake_action)

    def make_watch(self,path,run,event):
        watch=Watch(path,"lab",run,"QUAKE",self.start,300,(0.,0.),50.,3)
        with watch.agent._db() as db:
            db.execute("BEGIN IMMEDIATE")
            observe(db,watch.scope,event,1,self.start+1,3,0,0,10,self.start+3)
        return watch

    def delete(self,watch):
        with watch.agent._db() as db:
            db.execute("BEGIN IMMEDIATE")
            purge(db,watch.scope,watch.scope.run_id)

    def query(self,request,which,*,project="lab",expected=200):
        return request({"kind":"text","text":f"查看观察简报 {project} {which} 1"},expected=expected)

    def assert_hidden(self,state,event):
        self.assertNotIn(event,state["detail"])
        self.assertFalse(state["receiptCurrent"])
        self.assertIsNone(state["taskId"])

    def test_wrong_run_and_project_do_not_reuse_a_same_users_report(self):
        with http_host(self.host) as request:
            self.assertTrue(self.query(request,"first")["ok"])
            self.assertIn("424242",settled(request)["detail"])
            self.assertTrue(self.query(request,"missing")["ok"])
            self.assert_hidden(settled(request),"424242")
            self.assertTrue(self.query(request,"other",project="wrong")["ok"])
            self.assert_hidden(settled(request),"979797")
            self.assertTrue(self.query(request,"other")["ok"])
            out=settled(request)
            self.assert_hidden(out,"424242")
            self.assertIn("979797",out["detail"])

    def test_same_user_clean_rebuild_only_displays_new_private_archive(self):
        with http_host(self.host) as request:
            self.assertTrue(self.query(request,"first")["ok"])
            self.assertIn("424242",settled(request)["detail"])
            self.delete(self.first)
            self.assert_hidden(request(),"424242")
            rebuilt=self.make_watch(self.root/"clean","first","313131")
            rebuilt.agent.path.replace(self.profile.path)
            self.assert_hidden(request(),"424242")
            self.assertTrue(self.query(request,"first")["ok"])
            out=settled(request)
            self.assert_hidden(out,"424242")
            self.assertIn("313131",out["detail"])

    def test_same_user_existing_paths_and_run_ids_do_not_make_an_old_response_current(self):
        from desktop.observation_ledger import pet_report
        waiting,release=Event(),Event()
        def delayed(*args,**kw):
            report=pet_report(*args,**kw)
            self.assertIn("424242",report["text"])
            waiting.set()
            self.assertTrue(release.wait(3))
            return report
        with http_host(self.host) as request:
            fresh=self.make_watch(self.root/"fresh","first","313131")
            with patch("desktop.observation_ledger.pet_report", side_effect=delayed):
                self.assertTrue(self.query(request,"first")["ok"])
                try:
                    self.assertTrue(waiting.wait(2))
                    fresh.agent.path.replace(self.profile.path)
                finally:
                    release.set()
                self.assert_hidden(settled(request),"424242")
            self.assertTrue(self.query(request,"first")["ok"])
            self.assertIn("313131",settled(request)["detail"])

    def test_same_user_concurrent_views_cannot_transfer_deleted_runs_to_other_active_run(self):
        from desktop.observation_ledger import pet_report
        loaded,go=Event(),Event()
        other_host=Host(self.profile)
        def delayed(*args,**kw):
            report=pet_report(*args,**kw)
            if args[2]=="first":
                loaded.set()
                self.assertTrue(go.wait(3))
            return report
        with (http_host(self.host) as request, http_host(other_host) as second,
              patch("desktop.observation_ledger.pet_report",side_effect=delayed)):
            self.assertTrue(self.query(request,"first")["ok"])
            try:
                self.assertTrue(loaded.wait(2))
                self.assertFalse(self.query(request,"other",expected=409)["ok"])
                self.assertTrue(self.query(second,"other")["ok"])
                self.assertIn("979797",settled(second)["detail"])
                self.delete(self.first)
            finally:
                go.set()
            self.assert_hidden(settled(request),"424242")
            self.assertIn("979797",second()["detail"])

    def test_wal_view_hides_snapshot_and_active_short_task_still_verifies(self):
        with http_host(self.host) as request:
            self.assertTrue(self.query(request,"first")["ok"])
            self.assertIn("424242",settled(request)["detail"])
            with self.profile._db() as db:
                self.assertEqual(db.execute("PRAGMA journal_mode=WAL").fetchone(),("wal",))
            self.assert_hidden(request(),"424242")
            self.assertTrue(self.query(request,"first")["ok"])
            self.assert_hidden(settled(request),"424242")
            self.assertTrue(request({"kind":"text","text":"算 3+4"})["ok"])
            pending=request()
            self.assertEqual(pending["phase"],"awaiting_approval")
            self.assertTrue(request({"kind":"approve","taskId":pending["taskId"]})["ok"])
            end=monotonic()+3
            while (out:=request())["phase"]=="acting" and monotonic()<end:
                sleep(.005)
            self.assertEqual((out["phase"],out["receipt"]["status"]),("done","verified"))
            self.assertEqual(self.calls,[((3,"+",4),True)])

    def test_exclusive_profile_lease_must_not_stick_poll_after_safe_view_is_hidden(self):
        with self.profile._db() as db:
            db.execute("INSERT INTO reminders(at,body) VALUES(?,?)",(self.start,"fictional pending reminder"))
        with http_host(self.host) as request:
            self.assertTrue(self.query(request,"first")["ok"])
            self.assertIn("424242",settled(request)["detail"])
            self.assertEqual(request()["reminder"]["text"],"fictional pending reminder")
            with self.profile._db() as db:
                db.execute("BEGIN EXCLUSIVE")
                got=[]
                def poll():
                    try: got.append(request())
                    except Exception as exc: got.append(exc)
                poller=Thread(target=poll,daemon=True)
                poller.start()
                poller.join(timeout=.8)
                # Releasing the fixture lock always lets the test finish.
                blocked=poller.is_alive()
            poller.join(timeout=4)
            self.assertFalse(blocked,"snapshot ancillary reminder lookup waited under a held ledger lock")
            self.assertNotIsInstance(got[0],Exception)
            self.assert_hidden(got[0],"424242")
            self.assertEqual(request()["reminder"]["text"],"fictional pending reminder")
            self.assert_hidden(request(),"424242")
