"""Headless integration: synthetic action and pixels; real Host, SQLite, OCR, and scheduler."""
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
from time import monotonic
import unittest
from unittest.mock import patch
import shutil
from desktop.assistant import Assistant
from desktop.host import Host
from desktop.observation_ledger import read_report
from desktop.observation_resume import read_resume
from desktop.screen_watch import Watch, PERIOD

START = 1767247200  # 14:00 +08
P = PERIOD


def frame(rev, mag, occur="14:00:01"):
    from PIL import Image, ImageDraw, ImageFont
    picture = Image.new("RGB", (1250,135), "white")
    font = ImageFont.truetype("DejaVuSansMono.ttf", 30)
    text = f"QUAKE\n12345 {rev} 2026-01-01 {occur} 31.2356 103.5621 {mag} 12.0"
    ImageDraw.Draw(picture).multiline_text((15,10),text,font=font,fill="black",spacing=14)
    return picture


@unittest.skipUnless(shutil.which("tesseract"), "requires Tesseract and its English data")
class WatchProfileContentionTest(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.watch = Watch(root, "lab", "run", "QUAKE", START, 4*P, (31.2,103.5), 50, 3)
        self.profile = Assistant(self.watch.agent.path)
        self.calls = []
        self.release = Event()
        self.entered = Event()
        self.writing = Event()
        def executor(a, op, b, **args):
            self.calls.append((a, op, b, args["approved"]))
            self.entered.set()
            assert self.release.wait(6)
            return {"status": "verified", "result": 7, "evidence": "native-calculator-display"}
        self.host = Host(self.profile, executor=executor)
        self.addCleanup(self.finish_short)

    def ctl(self, lane, offset, rev=1):
        item = getattr(self.watch,lane)
        return self.watch.scheduler.control(run_id="run", task_id=item["taskId"],
             operation_id=f"{lane}-stop", action="stop", expected_revision=rev, now=START+offset)

    def step(self, sec, f):
        return self.watch.step(f, lambda: START+sec)

    def start_short(self):
        self.assertTrue(self.host.command({"kind":"text","text":"算 3+4"}))
        self.assertTrue(self.host.approve(self.host.snapshot()["taskId"]))
        self.assertTrue(self.entered.wait(3), "Host action never started")
        self.assertEqual(self.host.snapshot()["phase"],"acting")

    def finish_short(self):
        self.release.set()
        if self.host._worker is not None:
            self.host._worker.join(7)
            self.assertFalse(self.host._worker.is_alive())

    def test_actual_host_result_write_does_not_block_scheduler_stop(self):
        self.start_short()
        original = self.profile.record_result
        resume_write = Event()
        try:
            def locked_write(body, **keywords):
                # Real private profile transaction representing a slow short-task
                # completion; the actual record_result runs after its release.
                with self.profile._db() as db:
                    db.execute("BEGIN IMMEDIATE")
                    self.writing.set()
                    assert resume_write.wait(6)
                return original(body, **keywords)
            with patch.object(self.profile, "record_result", locked_write):
                self.release.set()
                self.assertTrue(self.writing.wait(3), "no independent profile write")
                dispatch = Event()
                old_db = self.watch.agent._db
                @contextmanager
                def database():
                    with old_db() as db:
                        if self.writing.is_set():
                            dispatch.set()
                        yield db
                outcome=[]
                def watch_worker():
                    try: outcome.append(self.step(P, lambda: frame(1,"3.2")))
                    except Exception as exc: outcome.append(exc)
                with patch.object(self.watch.agent, "_db", database):
                    worker=Thread(target=watch_worker, daemon=True)
                    worker.start()
                    self.assertTrue(dispatch.wait(4), "watch never reached SQLite")
                    try:
                        before = monotonic()
                        receipt = self.ctl("monitor",P+1)
                        self.assertEqual(receipt["controlOutcome"],"applied")
                        # Regression is SQLite's 1s timeout, with no Stop
                        # receipt at all. Timing is supporting evidence only.
                        self.assertLess(monotonic()-before, .9)
                    finally:
                        resume_write.set()
                        worker.join(7)
                        self.assertFalse(worker.is_alive())
                self.host._worker.join(7)
            self.assertTrue(all(not isinstance(x,Exception) for x in outcome),outcome)
            self.assertEqual([(r["segment"],r["known"]) for r in outcome[0]],[(1,0)])
            self.assertEqual(read_report(self.profile.path,"lab","run",1)["known"],0)
            self.assertIsNone(self.watch.previous)
        finally:
            resume_write.set()


    def test_profile_reader_blocks_commit_but_not_control_or_later_fresh_sample(self):
        # A held SHARED profile lock lets BEGIN IMMEDIATE proceed on the
        # observation connection, but prevents SQLite COMMIT from upgrading.
        with self.profile._db() as db:
            db.execute("BEGIN")
            db.execute("SELECT * FROM observation_runs").fetchall()
            before = monotonic()
            self.assertEqual(self.step(P, lambda: frame(1,"3.2")), [])
            self.assertLess(monotonic()-before, 2)
            self.assertIsNone(self.watch.previous)
        # No scheduler or ledger mark is reclassified as completeness. A new
        # sample of the same visible pixels can be recognized under fresh scope.
        self.assertEqual(read_resume(self.profile.path,"lab","run")["segments"][0]["status"], "unknown")
        self.assertEqual(read_report(self.profile.path,"lab","run",1)["known"],0)
        self.assertEqual(self.step(P+3, lambda: frame(1,"3.2"))[0]["candidatesAdded"],1)
        self.assertEqual(read_report(self.profile.path,"lab","run",1)["known"],1)
        self.assertEqual(read_resume(self.profile.path,"lab","run")["segments"][0]["status"], "unknown")
