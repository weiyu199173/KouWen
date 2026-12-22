"""Real Watch, two SQLite stores, and a synthetic wall clock (no device interaction)."""
from contextlib import contextmanager
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from desktop.observation_ledger import prepare_summary, purge, read_report
from desktop.observation_resume import pet_resume, read_resume
from desktop.screen_watch import PERIOD, Watch

START = 1767247200  # 14:00:00 +08 on 2026-01-01
P = PERIOD


class DelayedLocalSummaryTest(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.watch = Watch(root, "lab", "run", "QUAKE", START, 4*P, (31.2, 103.5), 50, 3)
        self.path = self.watch.agent.path

    def ctl(self, task, action, offset, revision):
        return self.watch.scheduler.control(run_id="run", task_id=task["taskId"],
            action=action, expected_revision=revision, now=START+offset,
            operation_id=f"{task['kind']}-{action}-{revision}")

    def step(self, offset, grab=None):
        return self.watch.step(grab, lambda: START+offset)

    def markers(self):
        with self.watch.agent._db() as db:
            return db.execute("SELECT segment,revision,prepared FROM observation_summary_checkpoint "
                              "WHERE run='run' ORDER BY segment").fetchall()

    def status(self):
        return read_resume(self.path, "lab", "run", now=START)["segments"]

    def test_elapsed_schedule_rebuilds_ledger_only_not_old_outputs(self):
        self.ctl(self.watch.monitor, "pause", 0, 1)
        outs = self.step(3*P+9)
        self.assertEqual([r["segment"] for r in outs], [3])  # no old record-program writes
        self.assertEqual([tuple(r) for r in self.markers()],
                         [(i, 0, START+3*P+9) for i in (1, 2, 3)])
        self.assertEqual([r["status"] for r in self.status()],
                         ["verified_local"]*3+["not_started"])
        for i in (1, 2, 3):
            report = read_report(self.path, "lab", "run", i)
            self.assertEqual((report["known"], report["total"], report["coverage"]), (0, None, "unknown"))
        text = pet_resume(self.path, "lab", "run")["text"]
        for word in ("事后", "按生成时的账本", "不代表当时"):
            self.assertIn(word, text)
        before = [tuple(r) for r in self.markers()]
        self.assertEqual(self.step(3*P+10), [])
        self.assertEqual(before, [tuple(r) for r in self.markers()])

    def test_pause_is_not_active_delay_and_no_crash_receipts_are_reinvented(self):
        self.ctl(self.watch.monitor, "pause", 0, 1)
        self.ctl(self.watch.summary, "pause", 10, 1)
        self.ctl(self.watch.summary, "resume", P+15, 2)  # first deadline skipped by user
        self.assertEqual([r["segment"] for r in self.step(3*P+4)], [3])
        self.assertEqual([r[0] for r in self.markers()], [2, 3])
        self.assertEqual(self.status()[0]["status"], "unknown")
        # The missing marker for an earlier tick cannot be recreated by a later active tick.
        with self.watch.agent._db() as db:
            db.execute("DELETE FROM observation_summary_checkpoint WHERE run='run' AND segment=3")
        self.assertEqual([r["segment"] for r in self.step(4*P)], [4])
        self.assertEqual([r[0] for r in self.markers()], [2, 4])

    def test_preserves_existing_marker_and_does_not_extend_final_grace(self):
        self.ctl(self.watch.monitor, "pause", 0, 1)
        with self.watch.agent._db() as db:
            db.execute("BEGIN IMMEDIATE")
            prepare_summary(db, self.watch.scope, 1, START+P+30)
        self.assertEqual([r["segment"] for r in self.step(3*P)], [3])
        self.assertEqual([tuple(r) for r in self.markers()], [
            (1, 0, START+P+30), (2, 0, START+3*P), (3, 0, START+3*P)])
        self.assertEqual(self.step(4*P+60), [])
        self.assertEqual([r[0] for r in self.markers()], [1, 2, 3])

    def test_stop_between_current_and_first_late_projection(self):
        self.ctl(self.watch.monitor, "pause", 0, 1)
        original = self.watch.scheduler.current_result
        @contextmanager
        def stop_after_projection(result, *, now):
            with original(result, now=now) as current:
                yield current
            if result["kind"] == "summary" and current:
                self.ctl(self.watch.summary, "stop", 3*P+3, 1)
        with patch.object(self.watch.scheduler, "current_result", stop_after_projection):
            self.assertEqual([r["segment"] for r in self.step(3*P+3)], [3])
        self.assertEqual([r[0] for r in self.markers()], [3])

    def test_busy_ledger_does_not_lose_current_report_or_forge_late_markers(self):
        self.ctl(self.watch.monitor, "pause", 0, 1)
        original = self.watch.scheduler.current_result
        @contextmanager
        def occupy_after_normal(result, *, now):
            with original(result, now=now) as current:
                yield current
            if not self.markers() or getattr(self, "_held", None):
                return
            self._held = self.enterContext(self.watch.agent._db())
            self._held.execute("BEGIN IMMEDIATE")
        with patch.object(self.watch.scheduler, "current_result", occupy_after_normal):
            self.assertEqual([r["segment"] for r in self.step(3*P+3)], [3])
        self.assertEqual([r[0] for r in self.markers()], [3])

    def test_expiry_during_local_rebuild_rolls_back_only_that_marker(self):
        self.ctl(self.watch.monitor, "pause", 0, 1)
        now = [START+4*P+1]
        def expire_after_prepare(db, scope, segment, prepared, **flags):
            report = prepare_summary(db, scope, segment, prepared, **flags)
            if segment == 1:
                now[0] = START+4*P+60
            return report
        with patch("desktop.screen_watch.prepare_summary", side_effect=expire_after_prepare):
            self.assertEqual([r["segment"] for r in self.watch.step(None, lambda: now[0])], [4])
        self.assertEqual([r[0] for r in self.markers()], [4])

    def test_elapsed_processing_budget_drops_uncommitted_late_marker(self):
        self.ctl(self.watch.monitor, "pause", 0, 1)
        elapsed = [10.0]
        def costly_projection(db, scope, segment, prepared, **flags):
            report = prepare_summary(db, scope, segment, prepared, **flags)
            if segment == 1:
                elapsed[0] += .21
            return report
        with patch("desktop.screen_watch.time.monotonic", side_effect=lambda: elapsed[0]), \
             patch("desktop.screen_watch.prepare_summary", side_effect=costly_projection):
            self.assertEqual([r["segment"] for r in self.step(3*P)], [3])
        self.assertEqual([r[0] for r in self.markers()], [3])

    @unittest.skipUnless(shutil.which("tesseract"), "requires local Tesseract with eng")
    def test_delayed_frame_uses_actual_ocr_and_current_revision_not_asof_deadline(self):
        from PIL import Image, ImageDraw, ImageFont
        font = ImageFont.truetype("DejaVuSansMono.ttf", 30)
        def frame(rev, mag):
            img = Image.new("RGB", (1250, 135), "white")
            text = f"QUAKE\n12345 {rev} 2026-01-01 14:00:01 31.2356 103.5621 {mag} 12.0"
            ImageDraw.Draw(img).multiline_text((15, 10), text, font=font, fill="black", spacing=14)
            return img
        self.assertEqual(self.step(3, lambda: frame(1, "3.2"))[0]["candidatesAdded"], 1)
        results = self.step(2*P+3, lambda: frame(2, "4.0"))
        self.assertEqual([r["segment"] for r in results if "segment" in r], [2])
        report = read_report(self.path, "lab", "run", 1)
        self.assertEqual((report["known"], report["bands"], report["total"]), (1,[0,0,1,0],None))
        self.assertEqual(tuple(self.markers()[0]), (1,2,START+2*P+3))
        self.assertIn("事后", pet_resume(self.path, "lab", "run")["text"])
        self.step(2*P+6, lambda: frame(3, "7.0"))
        self.assertEqual(tuple(self.markers()[0]), (1,2,START+2*P+3))
        self.assertEqual(self.status()[0]["evidence"], "durable-historical-projection")
        self.assertEqual(read_report(self.path, "lab", "run", 1)["bands"], [0,0,0,1])
        self.assertEqual(self.status()[0]["lateCandidateBands"], [0,0,1,0])
        reopened = pet_resume(self.path, "lab", "run")["text"]
        self.assertIn("补生成时识别候选 1 条", reopened)
        self.assertIn("0 / 0 / 1 / 0；并非全球总数", reopened)
        self.assertNotIn("lateCandidateBands", self.status()[1])

    def test_late_counts_must_match_exact_marker_and_are_removed_on_purge(self):
        self.ctl(self.watch.monitor, "pause", 0, 1)
        self.step(3*P)
        self.assertEqual(self.status()[0]["lateCandidateBands"], [0,0,0,0])
        with self.watch.agent._db() as db:
            db.execute("UPDATE observation_late_counts SET revision=revision+1 WHERE segment=1")
        self.assertNotIn("lateCandidateBands", self.status()[0])
        with self.watch.agent._db() as db:
            db.execute("BEGIN IMMEDIATE")
            purge(db, self.watch.scope, "run")
        with self.watch.agent._db() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM observation_late_counts").fetchone()[0], 0)
