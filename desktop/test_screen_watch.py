"""Integration with real scheduling, profile, ledger and pet command, no device access."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from desktop.observation_ledger import cover, read_report
from desktop.screen_watch import Watch, recognize

START = 1767247200
ROW = "QUAKE\n12345 1 2026-01-01 14:32:17 31.2356 103.5621 3.2 12.0"


class ScreenWatchTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.w = Watch(Path(tmp.name), "lab", "run", "QUAKE", START, 14400, (31.2, 103.5), 50, 3)
        self.grab = Mock()
        self.grab.return_value.tobytes.return_value = b"frame"
        patcher = patch("desktop.screen_watch.recognize", return_value=ROW)
        self.ocr = patcher.start()
        self.addCleanup(patcher.stop)

    def step(self, seconds):
        return self.w.step(self.grab, lambda: START + seconds)

    def control(self, action, seconds, rev=1):
        self.w.scheduler.control(run_id="run", task_id=self.w.monitor["taskId"], operation_id=action,
                                 action=action, expected_revision=rev, now=START+seconds)

    def test_screen_to_pet_with_revision_duplicate_and_final_boundary(self):
        first = self.step(2000)[0]
        self.assertEqual(first["nearbyCandidates"][0]["depthKm"], 12)
        self.assertEqual(self.step(2003)[0]["candidatesAdded"], 0)
        self.ocr.assert_called_once()
        self.grab.return_value.tobytes.return_value = b"revised"
        self.ocr.return_value = ROW.replace("12345 1", "12345 2").replace(" 3.2 ", " 4.0 ")
        self.assertEqual(self.step(2006)[0]["candidatesAdded"], 1)
        report = self.step(7200)[-1]
        self.assertEqual(report["bands"], [0, 0, 1, 0])
        self.assertIsNone(report["total"])
        message = self.w.agent.handle("查看观察简报 lab run 1", allow_cloud=False)["text"]
        for phrase in ("屏幕识别待核", "总数未知", "12345"):
            self.assertIn(phrase, message)
        self.assertNotIn("已核对", message)
        self.grab.reset_mock()
        self.assertEqual(self.step(14400)[0]["segment"], 2)
        self.assertEqual(self.step(14401), [])
        self.grab.assert_not_called()

    def test_multiple_rows_survive_one_sample_but_a_subinterval_flash_is_not_observed(self):
        self.step(2001)
        self.grab.return_value.tobytes.return_value = b"two rows"
        self.ocr.return_value = ROW + "\n" + ROW.splitlines()[1].replace("12345", "12346")
        self.assertEqual(self.step(2002), [])
        self.grab.assert_called_once()
        self.assertEqual(self.step(2004)[0]["candidatesAdded"], 1)
        self.assertEqual(self.step(7200)[-1]["known"], 2)

    def test_ambiguous_frames_and_missing_coverage(self):
        for i, text in enumerate(("OTHER"+ROW, ROW+"\npartial", ROW.replace("31.2356","91.2356"),
                                  ROW.replace("14:32", "15:32"), ROW.replace("12.0", "12"))):
            self.ocr.return_value = text
            self.assertEqual(self.step(2000+i*3)[0]["state"], "sources_unavailable")
        with self.assertRaises(ValueError), self.w.agent._db() as db:
            db.execute("BEGIN IMMEDIATE")
            cover(db, self.w.scope, "claim", START, START+7200, "observed", START+7200)
        self.assertEqual(self.step(7200)[-1]["known"], 0)

    def test_independent_pause_resume_stop(self):
        self.step(2000)
        self.control("pause", 2001)
        self.grab.reset_mock()
        self.assertEqual(self.step(7200)[0]["known"], 1)
        self.control("resume", 7201, 2)
        self.step(7201)
        self.grab.assert_not_called()
        self.assertEqual(self.step(7202)[0]["candidatesAdded"], 0)
        self.assertEqual(self.ocr.call_count, 2)
        self.control("stop", 7203, 3)
        self.step(7300)
        self.grab.assert_called_once()

    def test_stop_during_ocr(self):
        def stop(image, **kwargs):
            self.control("stop", 2001)
            return ROW
        self.ocr.side_effect = stop
        self.assertEqual(self.step(2000), [])
        self.assertEqual(read_report(self.w.agent.path, "lab", "run", 1)["known"], 0)

    def test_pause_after_tick_fences_pending_write(self):
        tick = self.w.scheduler.tick
        def pause(**args):
            result = tick(**args)
            self.control("pause", 2000)
            return result
        with patch.object(self.w.scheduler, "tick", pause):
            self.assertEqual(self.step(2000), [])
        self.assertEqual(read_report(self.w.agent.path, "lab", "run", 1)["known"], 0)

    def test_expiry_during_capture_drops_frame(self):
        self.assertEqual(self.step(7200)[-1]["segment"], 1)
        self.assertEqual(self.w.step(self.grab, iter([START+14399, START+14400]).__next__), [])
        self.assertEqual(read_report(self.w.agent.path, "lab", "run", 2)["known"], 0)

    def test_returned_frame_is_not_processed_after_stop_during_grab(self):
        def stop_before_frame_returns():
            self.control("stop", 2000)
            return self.grab.return_value
        self.assertEqual(self.w.step(stop_before_frame_returns, lambda: START+2000), [])
        self.ocr.assert_not_called()
        self.grab.return_value.tobytes.assert_not_called()
        self.assertEqual(read_report(self.w.agent.path, "lab", "run", 1)["known"], 0)

    def test_grab_started_under_previous_revision_is_not_reused_after_resume(self):
        def change_revision():
            self.control("pause", 2000)
            self.control("resume", 2000, 2)
            return self.grab.return_value
        self.assertEqual(self.w.step(change_revision, lambda: START+2000), [])
        self.ocr.assert_not_called()
        self.assertIsNone(self.w.previous)
        self.assertEqual(self.step(2001)[0]["candidatesAdded"], 1)

    def test_expiry_before_grab_returns_never_decodes_that_frame(self):
        self.assertEqual(self.step(7200)[-1]["segment"], 1)
        self.ocr.reset_mock()
        self.grab.return_value.tobytes.reset_mock()
        times = iter([START+14399, START+14400])
        self.assertEqual(self.w.step(self.grab, times.__next__), [])
        self.ocr.assert_not_called()
        self.grab.return_value.tobytes.assert_not_called()
        self.assertEqual(self.step(14400)[0]["segment"], 2)

    def test_stop_during_grab_keeps_already_due_summary_and_previously_seen_event(self):
        self.assertEqual(self.step(2000)[0]["candidatesAdded"], 1)
        self.ocr.reset_mock()
        self.grab.return_value.tobytes.reset_mock()

        def stop_before_return():
            self.control("stop", 7200)
            return self.grab.return_value

        reports = self.w.step(stop_before_return, lambda: START+7200)
        self.assertEqual([(r["segment"], r["known"]) for r in reports], [(1, 1)])
        self.ocr.assert_not_called()
        self.grab.return_value.tobytes.assert_not_called()
        self.assertEqual(self.step(7201), [])

    def test_stop_during_bitmap_copy_never_starts_ocr_and_keeps_summary(self):
        def copy_pixels():
            self.control("stop", 7200)
            return b"frame"

        self.grab.return_value.tobytes.side_effect = copy_pixels
        self.assertEqual([(r["segment"], r["known"]) for r in self.step(7200)], [(1, 0)])
        self.ocr.assert_not_called()
        self.assertIsNone(self.w.previous)

    def test_stop_during_png_preparation_never_starts_tesseract(self):
        self.grab.return_value.convert.return_value.save.side_effect = lambda *a, **k: self.control("stop", 7200)
        with patch("desktop.screen_watch.recognize", new=recognize), patch("desktop.screen_watch.subprocess.run") as run:
            self.assertEqual([(r["segment"], r["known"]) for r in self.step(7200)], [(1, 0)])
            run.assert_not_called()

    def test_stop_after_launch_check_can_allow_ocr_but_never_publishes_its_result(self):
        def start_process(*args, **kwargs):
            self.control("stop", 7200)
            return SimpleNamespace(stdout=ROW.encode())

        with patch("desktop.screen_watch.recognize", new=recognize), patch("desktop.screen_watch.subprocess.run",
                                                                        side_effect=start_process) as run:
            self.assertEqual([(r["segment"], r["known"]) for r in self.step(7200)], [(1, 0)])
            run.assert_called_once()
        evidence = self.w.scheduler.history(self.w.summary["taskId"])[-1]["evidence"]
        self.assertEqual(evidence, [{"sourceId": "QUAKE", "status": "needs_fresh_evidence"}])

    def test_stop_between_last_read_and_tick_cannot_publish_evidence_to_either_lane(self):
        tick = self.w.scheduler.tick

        def stop_before_tick(**args):
            self.control("stop", 7200)
            return tick(**args)

        with patch.object(self.w.scheduler, "tick", stop_before_tick):
            self.assertEqual([(r["segment"], r["known"]) for r in self.step(7200)], [(1, 0)])
        self.ocr.assert_called_once()
        self.assertEqual(self.w.scheduler.history(self.w.monitor["taskId"]), [])
        evidence = self.w.scheduler.history(self.w.summary["taskId"])[-1]["evidence"]
        self.assertEqual(evidence, [{"sourceId": "QUAKE", "status": "needs_fresh_evidence"}])

    def test_later_pause_resume_keeps_summary_and_does_not_consume_new_monitor_slot(self):
        tick = self.w.scheduler.tick
        now = START+7200

        def controls_advance_clock(**args):
            nonlocal now
            if args.get("monitor_fence"):
                self.control("pause", 7201)
                self.control("resume", 7201, 2)
                now = START+7202
            return tick(**args)

        with patch.object(self.w.scheduler, "tick", controls_advance_clock):
            reports = self.w.step(self.grab, lambda: now)
        self.assertEqual([(r["segment"], r["known"]) for r in reports], [(1, 0)])
        self.assertEqual(self.w.scheduler.history(self.w.monitor["taskId"]), [])
        self.assertEqual(self.step(7202)[0]["candidatesAdded"], 1)
