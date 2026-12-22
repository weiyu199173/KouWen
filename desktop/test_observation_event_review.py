"""Same local SQLite and production Host, exclusively fictional data."""
import http.client
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic, sleep
import unittest
from unittest.mock import Mock

from desktop.assistant import Assistant
from desktop.host import Host, make_server
from desktop.observation_ledger import Scope, observe, pet_report, read_report, register, retract


class ReviewTest(unittest.TestCase):
    def setUp(self):
        folder=self.enterContext(TemporaryDirectory())
        self.profile=Assistant(Path(folder)/"state.sqlite3")
        self.scope=Scope("lab","watch","screen","synthetic")
        self.t=1800000000
        self.write(register,self.scope,self.t,self.t+14400,31,103,30)

    def write(self, fn, *args):
        with self.profile._db() as db:
            db.execute("BEGIN IMMEDIATE")
            return fn(db,*args)

    def event(self,event,revision,offset,magnitude,*,reviewed=None,lon=122.654321):
        return self.write(observe,self.scope,event,revision,self.t+offset,magnitude,0,lon,11.345678,
                          self.t+(reviewed if reviewed is not None else offset))

    def text(self,segment=1):
        return pet_report(self.profile.path,"lab","watch",segment)["text"]

    def test_actual_host_brief_names_moved_out_record_and_fields_when_no_nearby_id(self):
        self.event("MOVED",1,7199,3.9)
        first=read_report(self.profile.path,"lab","watch",1)
        self.assertEqual((first["known"],first["nearby"]),(1,[]))
        self.assertNotIn("MOVED",self.text())
        self.event("MOVED",2,7200,4.1,reviewed=7250)
        before=self.profile.path.read_bytes()
        # Plain CLI/watch brief shape and observation counts have not changed.
        second=read_report(self.profile.path,"lab","watch",2)
        self.assertEqual((second["known"],second["nearby"],second["total"]),(1,[],None))
        self.assertNotIn("reviewItems",second)
        local=Mock(cloud=False)
        self.profile.local_model=local
        native=Mock(side_effect=AssertionError("read-only summary must not call an executor"))
        host=Host(self.profile,executor=native)
        with make_server(host) as server:
            worker=Thread(target=server.serve_forever,kwargs={"poll_interval":.01})
            worker.start()

            def req(payload=None):
                c=http.client.HTTPConnection("127.0.0.1",server.server_port,timeout=2)
                h={"X-Xukong-Key":server.token,"Origin":server.origin,"Content-Type":"application/json"}
                try:
                    if payload is None:
                        c.request("GET","/api/state",headers=h)
                    else:
                        c.request("POST","/api/command",json.dumps(payload,ensure_ascii=False).encode(),h)
                    r=c.getresponse()
                    self.assertEqual(r.status,200)
                    return json.loads(r.read())
                finally:
                    c.close()

            try:
                self.assertTrue(req({"kind":"text","text":"查看观察简报 lab watch 1"})["ok"])
                until=monotonic()+2
                while (state:=req())["phase"]=="thinking" and monotonic()<until:
                    sleep(.005)
            finally:
                server.shutdown()
                worker.join()
        self.assertIsNone(state["taskId"])
        self.assertIsNone(state["receipt"])
        self.assertIs(state["receiptCurrent"],False)
        self.assertIn("MOVED（第 2 版）：当前发生时间移出本段，对照第 1 版",state["detail"])
        self.assertIn("发生时间、震级；分档 1 至不足 4 → 4 至不足 7",state["detail"])
        self.assertIn("总数未知，已核对 0",state["detail"])
        self.assertIn("MOVED（第 2 版）：当前发生时间移入本段",self.text(2))
        self.assertNotIn("122.654321",state["detail"])
        self.assertNotIn("11.345678",state["detail"])
        self.assertEqual(self.profile.path.read_bytes(),before)
        native.assert_not_called()
        self.assertEqual(local.mock_calls,[])

    def test_retains_relevant_old_anchor_even_after_another_outside_revision(self):
        self.event("OUT",1,7199,3.9)
        self.event("OUT",2,7200,4.1)
        self.event("OUT",3,7201,4.2)
        self.assertIn("OUT（第 3 版）：当前发生时间移出本段，对照第 1 版",self.text())
        self.assertNotIn("已核对 1",self.text())

    def test_conflicting_versions_and_retraction_do_not_expose_guessed_old_values(self):
        self.event("AMBIG",1,200,3.5)
        self.event("AMBIG",2,7200,7.1)
        self.event("AMBIG",2,7201,1.2)
        old, new=self.text(1),self.text(2)
        for detail in (old,new):
            self.assertIn("AMBIG（第 2 版）：同版记录有冲突，当前值待核",detail)
            self.assertNotIn("→",detail)
            self.assertIn("总数未知",detail)
        self.event("FIXED",1,400,3.2)
        self.event("FIXED",1,401,7.8)
        self.event("FIXED",2,7200,2.1)
        self.assertIn("较旧第 1 版证据有歧义，不补旧值",self.text())
        self.assertNotIn("→",self.text())
        self.write(retract,self.scope,"FIXED",3,self.t+8000)
        self.assertIn("FIXED（第 3 版）：新版本已撤回，本段旧记录需复核",self.text())
        self.assertNotIn("→",self.text())

    def test_limit_late_records_replays_and_no_cross_project_values(self):
        self.event("ONTIME",1,400,2)
        for i in range(9):
            self.event(f"LATE{i}",1,390+i,2,reviewed=7300+i)
        self.assertFalse(self.event("LATE8",1,398,2,reviewed=7400))
        first=self.text()
        self.assertEqual(first.count("请留意迟到记录"),6)
        self.assertIn("LATE8（第 1 版）",first)
        self.assertNotIn("LATE0",first)
        self.assertNotIn("ONTIME",first)
        self.assertNotIn("LATE8",pet_report(self.profile.path,"other","watch",1)["text"])
        self.assertNotIn("LATE8",self.text(2))

    def test_same_identifier_in_another_run_cannot_be_a_review_clue(self):
        self.event("SAME",1,320,3.0)
        other=Scope("lab","other-run","screen","synthetic")
        self.write(register,other,self.t,self.t+14400,31,103,30)
        self.write(observe,other,"SAME",1,self.t+320,3.0,0,0,5,self.t+320)
        self.write(observe,other,"SAME",2,self.t+7200,7.3,0,0,5,self.t+7300)
        self.assertNotIn("SAME",self.text())
        self.assertIn("SAME（第 2 版）：当前发生时间移出本段",
                      pet_report(self.profile.path,"lab","other-run",1)["text"])
