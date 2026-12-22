"""Arithmetic/state checks only. Never launches the Windows fixture."""
from contextlib import redirect_stdout, redirect_stderr
import io
import json
import unittest
from unittest.mock import patch

from .probe import Experiment, PMV2, Window, contains, decode_mouse, main, rows_for


class Api:
    def __init__(self):
        self.front = 1
        self.current_process = 70
        self.reads = []
        self.dpi = {1: 96, 2: 96}
        self.position = {1: (-300, 100), 2: (210, 110)}
        self.pm = True

    def foreground(self):
        return self.front

    @staticmethod
    def visible(handle):
        return True

    @staticmethod
    def iconic(handle):
        return False

    def window_thread_process(self, handle, pid):
        self.reads.append(handle)
        assert handle in (1, 2), "not an owned window"
        pid._obj.value = self.current_process
        return 60

    def in_per_monitor_v2(self):
        return self.pm

    @staticmethod
    def window_dpi(handle):
        return PMV2.value

    @staticmethod
    def same_dpi(a, b):
        return a == b.value

    def get_dpi(self, handle):
        return self.dpi[handle]

    @staticmethod
    def client(handle, p):
        p._obj.right, p._obj.bottom = 440, 270
        return True

    def outer(self, handle, p):
        x,y = self.position[handle]
        rect = p._obj
        rect.left,rect.top,rect.right,rect.bottom = x-8,y-30,x+450,y+280
        return True

    def screen(self, handle, p):
        x,y = self.position[handle]
        p._obj.x += x
        p._obj.y += y
        return True


class ArithmeticTests(unittest.TestCase):
    def test_signed_xy_and_edges(self):
        self.assertEqual(decode_mouse((0xFFF7<<16)|0xFFDC),(-36,-9))
        self.assertTrue(contains((20,82,420,124),(20,82)))
        self.assertFalse(contains((20,82,420,124),(420,123)))
        self.assertFalse(contains((20,82,420,124),(20,124)))

    def test_dpi_supported_and_client_clipping(self):
        self.assertEqual(rows_for((440,270),96),((20,82,420,124),(20,140,420,182)))
        self.assertEqual(rows_for((550,338),120),((25,103,525,155),(25,175,525,228)))
        self.assertEqual(rows_for((440,135),96),((20,82,420,124),))
        with self.assertRaises(ValueError):
            rows_for((440,270),144)

    def test_disabled_default_and_non_windows(self):
        with patch("sys.platform", "linux"), redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as exc:
                main([])
            self.assertEqual(exc.exception.code, 2)
            self.assertEqual(main(["--qa-owned-windows","--ack-isolated-session","--expect-dpi","96"]),2)


class LogicTests(unittest.TestCase):
    def setUp(self):
        s = Experiment.__new__(Experiment)
        s.api, s.expect_dpi, s.thread, s.process = Api(),96,60,70
        self.a, self.b = Window(1,"A",2),Window(2,"B",3)
        s.by_handle = {1:self.a,2:self.b}
        s.epoch, s.input_seq, s.receipts = 7,0,0
        s.dpis, s.run_id, s.last = set(),"contract-test",None
        s.armed = self.a,7,0
        self.s = s

    def invoke(self, win, coords):
        seq = io.StringIO()
        with patch("experiments.g04_win32_owned.probe.monotonic_ns",return_value=20_000_000), redirect_stdout(seq):
            self.s.propose(win,coords)
        values = [json.loads(line) for line in seq.getvalue().splitlines()]
        self.assertTrue(all(v in (1,2) for v in self.s.api.reads))
        return values

    def test_valid_native_logic_still_no_preview(self):
        [sample] = self.invoke(self.a,(40,100))
        self.assertEqual(sample["synthetic_row"],"QA-813")
        self.assertEqual(sample["screen_point"],[-260,200])
        self.assertEqual((sample["dpi"], sample["generation"], sample["epoch"]),(96,2,7))
        self.assertFalse(sample["preview_available"])
        self.assertFalse(sample["actions_enabled"])
        self.assertEqual(sample["visual_occlusion"],"unknown")

    def test_other_owned_frame_overlap_strips_row(self):
        self.s.api.position[2] = (-275, 120)
        [sample] = self.invoke(self.a,(40,100))
        self.assertTrue(sample["sibling_frame_intersects_point"])
        self.assertIsNone(sample["synthetic_row"])
        self.assertFalse(sample["preview_available"])

    def test_unknown_or_foreign_foreground_fails_without_window_read(self):
        self.s.api.front = 1000
        [result] = self.invoke(self.a,(40,100))
        self.assertEqual(result["event"],"revoked")
        self.assertEqual(self.s.api.reads,[])
        self.assertIsNone(self.s.armed)

    def test_dpi_and_process_validation(self):
        for kind in ("dpi","mismatch","process","virtualized"):
            with self.subTest(kind=kind):
                self.setUp()
                if kind == "dpi":
                    self.s.api.dpi[1] = 144
                elif kind == "mismatch":
                    self.s.api.dpi[1] = 120
                elif kind == "process":
                    self.s.api.current_process = 33
                else:
                    self.s.api.pm = False
                [result] = self.invoke(self.a,(40,100))
                self.assertEqual(result["event"],"revoked")

    def test_revoked_epoch_and_reused_handle_do_not_rebind(self):
        with redirect_stdout(io.StringIO()):
            self.s.revoke("manual")
        self.assertEqual(self.invoke(self.a,(40,100)),[])
        self.s.armed = self.a,self.s.epoch,0
        self.s.by_handle[1] = Window(1,"A",4)
        [result] = self.invoke(self.a,(40,100))
        self.assertEqual(result["event"],"revoked")

    def test_125_native_math_keeps_windows_separate(self):
        self.s.expect_dpi = 120
        self.s.api.dpi = {1:120,2:120}
        self.s.api.front = 2
        self.s.armed = self.b,7,0
        [sample] = self.invoke(self.b,(40,110))
        self.assertEqual((sample["synthetic_row"],sample["dpi"],sample["slot"]),("QA-318",120,"B"))
        self.assertEqual(sample["screen_point"],[250,220])


if __name__ == "__main__":
    unittest.main()
