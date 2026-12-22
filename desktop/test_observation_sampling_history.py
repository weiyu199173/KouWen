"""Malformed and restored synthetic visual input; real OCR, Host, SQLite and pet text."""
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from time import monotonic, sleep
import unittest

from desktop.assistant import Assistant
from desktop.host import Host
from desktop.observation_ledger import purge, read_report
from desktop.screen_watch import Watch

START = 1767247200
P = 7200


def image(source, event):
    from PIL import Image, ImageDraw, ImageFont
    pic = Image.new("RGB", (1250, 135), "white")
    font = ImageFont.truetype("DejaVuSansMono.ttf", 30)
    text = f"{source}\n{event} 1 2026-01-01 14:00:01 31.2356 103.5621 3.2 12.0"
    ImageDraw.Draw(pic).multiline_text((15, 10), text, font=font,fill="black",spacing=14)
    return pic


@unittest.skipUnless(shutil.which("tesseract"), "requires local Tesseract and eng")
class ObservationSamplingHistoryTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.watch = Watch(self.root, "lab", "run", "QUAKE", START, 2*P, (31.2,103.5), 50, 3)
        self.profile = Assistant(self.watch.agent.path)

    def step(self, sec, pixels):
        reply = self.watch.step(lambda: pixels, lambda: START+sec)
        return next(x for x in reply if "state" in x)

    def test_short_task_shadow_then_recovery_survives_scheduler_history_rotation(self):
        stop, started = Event(), Event()
        calls = []
        def fake_executor(*args, **kw):
            calls.append((args,kw["approved"]))
            started.set()
            assert stop.wait(6)
            return {"status":"verified", "result":7, "evidence":"native-calculator-display"}
        host = Host(self.profile, executor=fake_executor)
        self.assertTrue(host.command({"kind":"text","text":"算 3+4"}))
        self.assertTrue(host.approve(host.snapshot()["taskId"]))
        self.assertTrue(started.wait(3))
        broken, fresh = image("OCCLUDED", "12345"), image("QUAKE", "12346")
        try:
            self.assertEqual(host.snapshot()["phase"],"acting")
            for sec in (3,6):
                self.assertEqual(self.step(sec,broken)["state"],"sources_unavailable")
            self.assertEqual(self.step(9,fresh)["candidatesAdded"],1)
            # Rotate the scheduler's real history more than one full capacity
            # while moving the synthetic watch clock into the second period.
            for sec in range(P-21, P+3*75, 3):
                self.assertEqual(self.step(sec,fresh)["state"],"sources_visible")
            self.assertEqual(len(self.watch.scheduler.history(self.watch.monitor["taskId"])),64)
            self.assertTrue(all(r["status"]=="sources_visible" for r in
                           self.watch.scheduler.history(self.watch.monitor["taskId"])))
            self.assertEqual(host.snapshot()["phase"],"acting")
        finally:
            stop.set()
            host._worker.join(6)
        self.assertFalse(host._worker.is_alive())
        self.assertEqual(host.snapshot()["phase"],"done")
        original_db = self.profile.path.read_bytes(), self.watch.path.read_bytes()
        for segment in (1,2):
            self.assertTrue(host.command({"kind":"text","text":f"查看观察简报 lab run {segment}"}))
            deadline=monotonic()+2
            while host.snapshot()["phase"]=="thinking" and monotonic()<deadline:
                sleep(.005)
            state=host.snapshot()
            self.assertEqual((state["phase"],state["replySource"]),("done","observation_summary"))
            self.assertIn("总数未知",state["detail"])
            self.assertFalse(state["receiptCurrent"])
            self.assertIsNone(state["taskId"])
            if segment==1:
                self.assertIn("记录到 2 次采样或识别不可用",state["detail"])
                self.assertIn("不能据此确定遮挡原因、连续时长或漏掉几条",state["detail"])
                self.assertIn("12346",state["detail"])
            else:
                self.assertNotIn("2 次采样",state["detail"])
                self.assertIn("没有可用的失败凭据，不代表没有漏采",state["detail"])
        self.assertEqual(calls,[((3,"+",4),True)])
        self.assertEqual(original_db, (self.profile.path.read_bytes(), self.watch.path.read_bytes()))
        report=read_report(self.profile.path,"lab","run",1)
        self.assertEqual(report["unavailableSamples"],dict(count=2,firstAt=START+3,lastAt=START+6))
        self.assertEqual((report["coverage"], report["total"], report["known"],report["coverageWitnesses"]),
                         ("unknown",None,1,[]))

    def test_exact_boundary_replay_and_deletion_do_not_move_diagnostics(self):
        broken=image("OCCLUDED","12347")
        self.assertEqual(self.step(P-3,broken)["state"],"sources_unavailable")
        self.assertEqual(self.step(P,broken)["state"],"sources_unavailable")
        self.assertEqual(self.watch.step(lambda: broken, lambda: START+P),[])
        rows = [read_report(self.profile.path,"lab","run",i)["unavailableSamples"] for i in (1,2)]
        self.assertEqual(rows, [dict(count=1,firstAt=t,lastAt=t) for t in (START+P-3,START+P)])
        with self.profile._db() as db:
            db.execute("BEGIN IMMEDIATE")
            from desktop.observation_ledger import note_unavailable_sample
            note_unavailable_sample(db,self.watch.scope,START+P)
        self.assertEqual(read_report(self.profile.path,"lab","run",2)["unavailableSamples"]["count"],1)
        self.assertRaises(ValueError,read_report,self.profile.path,"other","run",1)
        other = Watch(self.root, "lab", "different", "QUAKE", START, 2*P, (31.2,103.5), 50, 3)
        other.step(lambda:broken,lambda:START+3)
        with self.profile._db() as db:
            db.execute("BEGIN IMMEDIATE")
            purge(db,self.watch.scope,"run")
        self.assertRaises(ValueError,read_report,self.profile.path,"lab","run",1)
        with self.profile._db() as db:
            self.assertEqual(db.execute("SELECT run FROM observation_unavailable_samples").fetchall(),[("different",)])
        self.assertEqual(read_report(other.agent.path,"lab","different",1)["unavailableSamples"]["count"],1)

    def test_profile_writer_contention_leaves_diagnostic_unproven_and_does_not_block(self):
        broken=image("OCCLUDED","12348")
        with self.profile._db() as db:
            db.execute("BEGIN IMMEDIATE")
            before=monotonic()
            self.assertEqual(self.step(3,broken)["state"],"sources_unavailable")
            self.assertLess(monotonic()-before,2)
        report=read_report(self.profile.path,"lab","run",1)
        self.assertIsNone(report["unavailableSamples"])
        self.assertEqual((report["coverage"],report["total"]),("unknown",None))
        self.assertEqual(self.step(6,broken)["state"],"sources_unavailable")
        self.assertEqual(read_report(self.profile.path,"lab","run",1)["unavailableSamples"],
                         dict(count=1,firstAt=START+6,lastAt=START+6))
