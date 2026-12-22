"""Linux contract checks; intentionally no substitute for AppKit device tests."""
import json
import unittest
from threading import Event
from time import monotonic

from desktop.native.macos_overlay import (ax_to_viewport, corner_frame, hits, local_origin, local_page,
    run, validated_layout, InAppReminderHint, reminder_menu_state)
from sys import platform


class TestMacOverlay(unittest.TestCase):
    def test_loopback_exact(self):
        origin = "http://127.0.0.1:56789"
        token = "M" * 43
        self.assertTrue(local_page(origin + "/#" + token, origin))
        self.assertTrue(local_page(origin + "/", origin))
        for evil in ["file:///tmp/x", origin + "/?x=4", origin + "/api/state", origin + ".evil/",
                     origin + "//", origin + "/#fake", origin + "@evil.net/",
                     "https://127.0.0.1:56789/", origin + "/#where/"]:
            self.assertFalse(local_page(evil, origin))
        for invalid in ["http://localhost:80", "http://127.0.0.1:0", "http://127.0.0.1:65536",
                        "http://127.0.0.1:80/", " https://127.0.0.1:98"]:
            self.assertFalse(local_origin(invalid))

    def test_layout_clickable_geometry(self):
        row = {"w": 500, "h": 400, "scale": 1, "areas": [[100,100,200,200,50],[15,15,45,45,2]]}
        w,h,areas = validated_layout(json.dumps(row))
        self.assertEqual((w,h),(500,400))
        self.assertTrue(hits(150, 150, areas))
        self.assertTrue(hits(30, 30, areas))
        self.assertFalse(hits(100, 100, areas))
        self.assertFalse(hits(290, 10, areas))
        self.assertFalse(hits(200, 150, areas))
        for override in [{"w": True}, {"h": float("inf")}, {"scale": 1.2}, {"areas": 4},
                         {"areas": [[0,0,600,20,0]]}, {"areas": [[0,0,10,10,10]]},
                         {"areas": [[float("nan"),0,10,10,0]]}, {"areas": [[]]*4}]:
            self.assertIsNone(validated_layout(json.dumps(row | override)))

    def test_bounded_frame(self):
        self.assertEqual(corner_frame((0, 70, 1440, 820)), (1056, 78, 376, 494))
        left, bottom, w, h = corner_frame((-500, -150, 290, 200))
        self.assertEqual((left,bottom,w,h),(-492,-142,274,184))

    def test_geometry(self):
        visible = (0, 80, 1440, 794)
        self.assertEqual(ax_to_viewport(321, 101, 0, 900, visible), (321, 75))
        self.assertIsNone(ax_to_viewport(22, 0, 0, 900, visible))  # menu area outside viewport
        self.assertIsNone(ax_to_viewport(33, 870, 0, 900, visible))  # dock region
        self.assertIsNone(ax_to_viewport(-50, 111, 0, 900, visible)) # secondary monitor
        self.assertEqual(ax_to_viewport(-1200, 220, 0, 900, (-1440, 100, 1440, 700)), (240,120))
        self.assertIsNone(ax_to_viewport(None, 50, 0, 900, visible))
        self.assertIsNone(ax_to_viewport(60000, 50, 0, 900, visible))

    @unittest.skipIf(platform == "darwin", "AppKit load needs an actual GUI session")
    def test_no_fake_linux_native(self):
        with self.assertRaisesRegex(RuntimeError, "macOS"):
            run(None)


class ReminderMenuTest(unittest.TestCase):
    def test_presents_only_local_generic_state_keeps_microphone_visible(self):
        title,label,enabled = reminder_menu_state(True,True,True)
        self.assertEqual((title,label,enabled),("◉ 虚空叩问 · 麦克风 · 到点提醒","查看到点提醒",True))
        title,label,enabled = reminder_menu_state(True,True,False)
        self.assertIn("麦克风",title)
        self.assertIn("到点提醒",title)
        self.assertEqual(label,"到点提醒（界面暂不可用）")
        self.assertFalse(enabled)
        self.assertEqual(reminder_menu_state(False,None,True),
                         ("◉ 虚空叩问","查看应用内提醒（状态暂不可读）",True))
        self.assertEqual(reminder_menu_state(False,False,True),("◉ 虚空叩问","查看应用内提醒",True))

    def test_no_db_access_on_status_tick_and_never_accepts_private_values(self):
        now,calls,jobs = [1.0],[],[]
        values=iter((True,"不应展示的提醒正文",False))
        def reader():
            calls.append(True)
            return next(values)
        hint=InAppReminderHint(reader,clock=lambda:now[0],start=jobs.append)
        self.assertIsNone(hint.poll())
        self.assertEqual(calls,[])
        hint.poll()
        self.assertEqual(len(jobs),1)
        jobs.pop()()
        self.assertIs(hint.poll(),True)
        now[0]=2.0
        self.assertIs(hint.poll(),True)
        jobs.pop()()
        self.assertIsNone(hint.poll())
        now[0]=3.0
        hint.poll()
        jobs.pop()()
        self.assertIs(hint.poll(),False)
        self.assertEqual(len(calls),3)

    def test_stalled_query_is_not_delivery_and_no_secondary_workers_or_late_results(self):
        now,jobs,reads=[1.0],[],[]
        def reader():
            reads.append(True)
            return True
        hint=InAppReminderHint(reader,clock=lambda:now[0],start=jobs.append)
        hint.poll(); jobs.pop()()
        self.assertIs(hint.poll(),True)
        now[0]=2.0
        self.assertIs(hint.poll(),True)
        now[0]=5.0  # the in-flight getter would already have been too old
        self.assertIsNone(hint.poll())
        self.assertEqual(len(jobs),1)
        jobs.pop(0)()
        self.assertIsNone(hint.poll())
        self.assertEqual(len(jobs),1)
        hint.close()
        jobs.pop(0)()
        self.assertIsNone(hint.poll())
        self.assertEqual(jobs,[])
        self.assertEqual(len(reads),2)  # scheduled late work doesn't read after close

    def test_blocked_real_probe_thread_does_not_wait_in_the_status_method(self):
        entered,release,finished=Event(),Event(),Event()
        def blocked_read():
            entered.set()
            try:
                return release.wait(2)
            finally:
                finished.set()
        hint=InAppReminderHint(blocked_read)
        try:
            self.assertIsNone(hint.poll())
            self.assertTrue(entered.wait(1))
            started=monotonic()
            self.assertIsNone(hint.poll())
            hint.close()
            self.assertLess(monotonic()-started,.5)
        finally:
            release.set()
        self.assertTrue(finished.wait(1))
        self.assertIsNone(hint.poll())

    def test_storage_errors_are_unknown_and_do_not_disable_later_reads(self):
        now,jobs=[1.0],[]
        def reader():
            if now[0]==1.0:
                raise OSError("local DB unavailable; no private diagnostic should leak")
            return True
        hint=InAppReminderHint(reader,clock=lambda:now[0],start=jobs.append)
        hint.poll(); jobs.pop()()
        self.assertIsNone(hint.poll())
        now[0]=2.0
        self.assertIsNone(hint.poll()); jobs.pop()()
        self.assertIs(hint.poll(),True)


if __name__ == "__main__":
    unittest.main()
