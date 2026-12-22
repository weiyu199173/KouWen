"""Headless watch timing regressions with real OCR/SQLite, not a device/lockscreen test."""
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from desktop.observation_ledger import read_history, read_report
import desktop.screen_watch as screen_watch

START = 1767247200


def frame(event, rev=1):
    from PIL import Image, ImageDraw, ImageFont
    pic = Image.new("RGB", (1250, 135), "white")
    font = ImageFont.truetype("DejaVuSansMono.ttf", 30)
    text = f"QUAKE\n{event} {rev} 2026-01-01 14:00:01 31.2356 103.5621 3.2 12.0"
    ImageDraw.Draw(pic).multiline_text((15, 10), text, font=font, fill="black", spacing=14)
    return pic


@unittest.skipUnless(shutil.which("tesseract"), "requires local Tesseract and eng data")
class CaptureClockWitnessTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.watch = screen_watch.Watch(root, "lab", "run", "QUAKE", START, 14400, (31.2,103.5), 50, 3)
        self.wall = START+3
        self.elapsed = 10.0
        self.enterContext(patch("desktop.screen_watch._capture_elapsed", lambda: self.elapsed, create=True))

    def step(self, fn):
        return self.watch.step(fn, lambda: self.wall)

    def advance(self, wall, elapsed):
        self.wall += wall
        self.elapsed += elapsed

    def history(self, event):
        return read_history(self.watch.agent.path, "lab", "run", event)["versions"]

    def monitor_history(self):
        return self.watch.scheduler.history(self.watch.monitor["taskId"])

    def test_capture_spanning_suspend_cannot_admit_old_pixels(self):
        first = self.step(lambda: frame("12345"))
        self.assertEqual(first[0]["candidatesAdded"],1)
        self.advance(3, 3)
        old = frame("12346")
        def suspended_then_returns():
            self.advance(35, 35)  # virtual suspend: CLOCK_BOOTTIME and wall both progressed
            return old
        with patch("desktop.screen_watch.recognize", wraps=screen_watch.recognize) as ocr:
            self.assertEqual(self.step(suspended_then_returns), [])
        ocr.assert_not_called()
        self.assertEqual(self.history("12346"),[])
        self.assertEqual(len(self.monitor_history()),1)
        self.assertIsNone(self.watch.previous)
        fresh = self.step(lambda: frame("12347"))
        self.assertEqual(fresh[0]["candidatesAdded"],1)
        self.assertEqual(fresh[0]["at"],self.wall)
        report = read_report(self.watch.agent.path,"lab","run",1)
        self.assertEqual((report["known"],report["total"],report["coverage"]), (2,None,"unknown"))

    def test_clock_steps_after_real_ocr_never_backdate_the_admission(self):
        recognize = screen_watch.recognize
        def discontinuity(image, **flags):
            result = recognize(image, **flags)
            self.advance(90, .15)  # virtual wall adjustment, not an OCR slowdown
            return result
        with patch("desktop.screen_watch.recognize", side_effect=discontinuity):
            self.assertEqual(self.step(lambda: frame("12348")),[])
        self.assertEqual(self.history("12348"),[])
        self.assertEqual(self.monitor_history(),[])
        accepted = self.step(lambda: frame("12348"))
        self.assertEqual(accepted[0]["candidatesAdded"],1)
        self.assertEqual(self.history("12348")[0]["versionReviewed"], self.wall)

    def test_normal_wall_rounding_near_a_second_boundary_is_allowed(self):
        def read_on_next_wall_second():
            self.advance(1, .1)
            return frame("12349")
        self.assertEqual(self.step(read_on_next_wall_second)[0]["candidatesAdded"],1)
        self.assertEqual(len(self.history("12349")),1)

    def test_crossed_deadline_projects_existing_ledger_only(self):
        self.assertEqual(self.step(lambda: frame("12350"))[0]["candidatesAdded"],1)
        self.advance(7196, 7196)
        def stale():
            self.advance(40, 40)
            return frame("12351")
        replies = self.step(stale)
        reports = [r for r in replies if "segment" in r]
        self.assertEqual([(r["segment"],r["known"],r["total"]) for r in reports],[(1,1,None)])
        self.assertEqual(self.history("12351"),[])
        self.assertEqual(self.monitor_history()[0]["evaluatedAt"],START+3)

    def test_already_due_summary_keeps_old_facts_when_capture_clock_later_fails(self):
        self.assertEqual(self.step(lambda: frame("12352"))[0]["candidatesAdded"],1)
        self.advance(7197,7197)
        def invalid_after_snapshot():
            self.advance(45, .2)
            return frame("12353")
        with patch("desktop.screen_watch.recognize", wraps=screen_watch.recognize) as ocr:
            replies = self.step(invalid_after_snapshot)
        ocr.assert_not_called()
        self.assertEqual([(r["segment"],r["known"],r["total"]) for r in replies],[(1,1,None)])
        self.assertEqual(self.history("12353"),[])
        evidence = self.watch.scheduler.history(self.watch.summary["taskId"])[-1]["evidence"]
        self.assertEqual(evidence,[{"sourceId":"QUAKE","status":"needs_fresh_evidence"}])

    def test_rollback_cannot_advance_either_cursor_until_current_clock(self):
        self.assertEqual(self.step(lambda: frame("12354"))[0]["candidatesAdded"],1)
        self.advance(7197,7197)
        def rollback_inside_capture():
            self.advance(-10,.2)
            return frame("12355")
        before = tuple(self.monitor_history())
        self.assertEqual(self.step(rollback_inside_capture),[])
        self.assertEqual(tuple(self.monitor_history()),before)
        self.assertEqual(self.watch.scheduler.history(self.watch.summary["taskId"]),[])
        self.assertEqual(self.history("12355"),[])
        self.advance(10, .2)
        recovered = self.step(lambda: frame("12356"))
        self.assertEqual([(r["segment"],r["known"]) for r in recovered if "segment" in r],[(1,2)])

    def test_wall_only_jump_cannot_make_a_new_summary_due(self):
        self.assertEqual(self.step(lambda: frame("12357"))[0]["candidatesAdded"],1)
        self.advance(7196,7196)
        def jumps_without_elapsed():
            self.advance(50,.1)
            return frame("12358")
        self.assertEqual(self.step(jumps_without_elapsed),[])
        self.assertEqual(self.watch.scheduler.history(self.watch.summary["taskId"]),[])
        self.assertEqual(self.history("12358"),[])
