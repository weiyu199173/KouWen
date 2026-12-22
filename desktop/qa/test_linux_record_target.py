"""Regression cases for the private fixture save fence; never an ordinary desktop."""
import os
import shutil
import subprocess
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from desktop.qa.linux_record_target import (
    RecordRouteLost, bind_launched_record, guarded_record_save, record_input_focus,
    record_top_levels,
)

ANCHORS = ((35, 235, 485, 295), (45, 310, 1235, 374), (45, 395, 265, 455))
CENTERS = ((260, 265), (640, 342), (155, 425))


class RecordSaveRouteTests(unittest.TestCase):
    def setUp(self):
        self.root = Mock(id=100)
        self.recorder = Mock(id=200)
        self.bulletin = Mock(id=300)
        self.entry = Mock(id=201)
        self.other_entry = Mock(id=202)
        self.entry.query_tree.return_value = SimpleNamespace(parent=self.recorder)
        self.other_entry.query_tree.return_value = SimpleNamespace(parent=self.recorder)
        self.recorder.query_tree.return_value = SimpleNamespace(parent=self.root)
        self.bulletin.query_tree.return_value = SimpleNamespace(parent=self.root)
        self.root.query_tree.return_value = SimpleNamespace(children=(self.bulletin,))
        self.server = Mock()
        self.server.screen.return_value = SimpleNamespace(root=self.root)
        self.server.get_input_focus.return_value = SimpleNamespace(focus=self.entry)
        self.hits = dict.fromkeys(CENTERS, self.recorder)
        self.root.translate_coords.side_effect = self.hit
        self.click = Mock()

    def hit(self, root, x, y):
        self.assertIs(root, self.root)
        return SimpleNamespace(same_screen=True, child=self.hits[(x, y)])

    def save(self, *, live=True):
        return guarded_record_save(self.server, 200, 201, ANCHORS,
                                   still_running=lambda: live, click=self.click)

    def reject_save(self, *, live=True):
        with self.assertRaisesRegex(RecordRouteLost, "no SAVE input"):
            self.save(live=live)
        self.click.assert_not_called()

    def test_binds_new_window_and_requires_its_entry_focus(self):
        before = record_top_levels(self.server)
        self.assertEqual(before, {300})
        self.assertEqual(bind_launched_record(self.server, before, ANCHORS), 200)
        self.assertEqual(record_input_focus(self.server, 200), 201)
        self.save()
        self.click.assert_called_once_with()

    def test_does_not_bind_existing_or_split_target(self):
        with self.assertRaises(RecordRouteLost):
            bind_launched_record(self.server, {200, 300}, ANCHORS)
        self.hits[CENTERS[-1]] = self.bulletin
        with self.assertRaises(RecordRouteLost):
            bind_launched_record(self.server, {300}, ANCHORS)

    def test_covering_different_root_child_blocks_even_if_entry_keeps_focus(self):
        for point in CENTERS:
            with self.subTest(point=point):
                self.hits[point] = self.bulletin
                self.reject_save()
                self.hits[point] = self.recorder

    def test_focus_change_on_same_or_different_window_blocks(self):
        for focus in (self.other_entry, self.bulletin, self.root, 0, 1):
            with self.subTest(focus=focus):
                self.server.get_input_focus.return_value = SimpleNamespace(focus=focus)
                self.reject_save()

    def test_x_server_error_absent_hit_or_process_exit_blocks(self):
        self.reject_save(live=False)
        self.hits[CENTERS[1]] = 0
        self.reject_save()
        self.root.translate_coords.side_effect = OSError("window disappeared")
        self.reject_save()

    def test_click_failure_is_not_misreported_as_precheck_rejection(self):
        self.click.side_effect = OSError("ack lost")
        with self.assertRaisesRegex(OSError, "ack lost"):
            self.save()
        self.click.assert_called_once_with()


@unittest.skipUnless(os.environ.get("XK_TEST_SAVE_ROUTE_X11") == "1" and
                     shutil.which("xvfb-run"), "opt in with private Xvfb and Linux trial dependencies")
class NativeSaveRouteTests(unittest.TestCase):
    def test_focus_move_and_duplicate_save_cover_make_no_submit_call(self):
        script = """
import sys
import tkinter as tk
from unittest.mock import patch
from Xlib import X
from desktop.qa import linux_record_target as routing
from desktop.qa import screen_watch_trial
from desktop.qa.linux_record_trial import _isolated_trial

def single_row(root, profile, on_result):
    root.withdraw()
    on_result({"segment": 1, "known": 6, "bands": [1, 2, 2, 1]})

actual = routing.guarded_record_save
checked = []
def interrupt_save(server, owner, focus, boxes, *, still_running, click):
    assert routing.record_input_focus(server, owner) == focus
    popup = tk.Toplevel()
    mode = sys.argv[1]
    popup.overrideredirect(mode == "cover")
    popup.geometry("220x60+45+395" if mode == "cover" else "220x60+1070+535")
    label = tk.Label(popup, text="SAVE", font=("DejaVu Sans Mono", -30), bg="white")
    label.pack(fill="both", expand=True)
    popup.lift()
    popup.update()
    if mode == "focus":
        popup.focus_force()
        popup.update()
        assert getattr(server.get_input_focus().focus, "id", None) != focus
    else:
        server.create_resource_object("window", focus).set_input_focus(X.RevertToParent, X.CurrentTime)
        server.sync()
        assert routing.record_input_focus(server, owner) == focus
    checked.append(mode)
    def do_not_click():
        raise AssertionError("save would have been sent")
    try:
        actual(server, owner, focus, boxes, still_running=still_running, click=do_not_click)
    finally:
        popup.destroy()
with patch.object(screen_watch_trial, "trial", single_row), \\
     patch.object(routing, "guarded_record_save", interrupt_save):
    try:
        _isolated_trial()
    except routing.RecordRouteLost as exc:
        assert checked == [sys.argv[1]], str(exc)
        print("blocked before save input:", checked[0])
    else:
        raise AssertionError("wrong window did not block")
"""
        for mode in ("cover", "focus"):
            with self.subTest(mode=mode):
                p = subprocess.run(["xvfb-run", "-a", "-s", "-screen 0 1400x650x24 -nolisten tcp",
                                    sys.executable, "-c", script, mode], check=False,
                                   capture_output=True, text=True, timeout=40)
                self.assertEqual(p.returncode, 0, p.stderr)
                self.assertIn("blocked before save input: " + mode, p.stdout)
