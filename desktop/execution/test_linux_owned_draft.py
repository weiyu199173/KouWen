"""Contract tests for the owned draft only; native smoke requires explicit private Xvfb."""
import os
import shutil
import subprocess
import sys
import threading
import types
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch, call

from desktop.execution import linux_owned_draft as draft
from desktop.execution.calculator import Unverified


class FakeFixture:
    def __init__(self, *, before="", reply="314159", release=True, fault=None, after_read=None):
        self.before, self.reply, self.release = before, reply, release
        self.fault, self.after_read = fault, after_read
        self.calls = []
        self.wrote = False

    def open(self, check, mark_open):
        check()
        mark_open()
        self.calls.append("open")

    def read(self, check):
        check()
        self.calls.append("read")
        if self.wrote and self.after_read is not None:
            self.after_read()
        return self.reply if self.wrote else self.before

    def write(self, text, check, mark):
        check()
        if self.fault == "before":
            raise Unverified()
        mark()
        self.calls.append("write")
        self.wrote = True
        if self.fault == "after":
            raise OSError("private window details")

    def close(self):
        self.calls.append("close")
        return self.release


class OwnedDraftContract(unittest.TestCase):
    def test_deny_invalid_and_busy_cannot_open_the_fixture(self):
        factory = Mock()
        self.assertEqual(draft._run("314159", 1, lambda:False, Mock(), factory)["status"], "denied")
        for text in ("123", "1234\n", "１２３４", "12.34", "1"*13):
            self.assertEqual(draft._run(text, True, lambda:False, Mock(), factory)["status"], "invalid")
        draft._LOCK.acquire()
        try:
            self.assertEqual(draft._run("314159", True, lambda:False, Mock(), factory)["status"], "busy")
        finally:
            draft._LOCK.release()
        factory.assert_not_called()

    def test_verified_requires_one_write_new_exact_readback_and_release(self):
        child = FakeFixture()
        events = []
        r = draft._run("314159", True, lambda:False, events.append, lambda:child)
        self.assertEqual(child.calls, ["open", "read", "write", "read", "close"])
        self.assertEqual([i["stage"] for i in events], ["opened", "target", "invoked", "readback"])
        self.assertEqual((r["status"], r["evidence"], r["length"], r["submittedCount"]),
                         ("verified", draft.EVIDENCE, 6, 1))
        self.assertTrue(r["releaseConfirmed"])
        self.assertTrue(r["openSubmitted"])
        self.assertNotIn("314159", str(r))

    def test_preexisting_content_or_bad_route_never_dispatches(self):
        for child in (FakeFixture(before="314159"), FakeFixture(fault="before")):
            r = draft._run("314159", True, lambda:False, Mock(), lambda:child)
            self.assertEqual((r["status"], r["submittedCount"]), ("unverified", 0))
            self.assertNotIn("write", child.calls)

    def test_timeout_mismatch_and_failed_release_do_not_get_verified_or_retried(self):
        for child in (FakeFixture(reply="314158"), FakeFixture(reply=""), FakeFixture(fault="after"),
                      FakeFixture(release=False)):
            r = draft._run("314159", True, lambda:False, Mock(), lambda:child)
            self.assertEqual((r["status"], r["submittedCount"]), ("unverified", 1))
            self.assertNotIn("evidence", r)
            self.assertEqual(child.calls.count("write"), 1)
            self.assertNotIn("private window details", str(r))

    def test_stop_before_dispatch_and_late_readback_after_stop(self):
        stop = threading.Event()
        child = FakeFixture()
        def on_event(e):
            if e["stage"] == "target":
                stop.set()
        r = draft._run("314159", True, stop.is_set, on_event, lambda:child)
        self.assertEqual((r["status"], r["submittedCount"]), ("stopped", 0))
        self.assertTrue(r["stopConfirmed"])
        stop.clear()
        child = FakeFixture(after_read=stop.set)
        events = []
        r = draft._run("314159", True, stop.is_set, events.append, lambda:child)
        self.assertEqual((r["status"], r["submittedCount"]), ("stopped", 1))
        self.assertTrue(r["stopConfirmed"])
        self.assertNotIn("evidence", r)
        self.assertNotIn("readback", [e["stage"] for e in events])

    def test_fixture_guard_rejects_wrong_owner_move_crop_and_focus(self):
        child = draft._PrivateDraft()
        child.child, child.root, child.server = Mock(), Mock(id=100), Mock()
        child.child.poll.return_value = None
        child.window, child.focus = 200, 201
        window = Mock()
        child.server.create_resource_object.return_value = window
        geometry = SimpleNamespace(root=child.root, border_width=0, width=1250, height=180)
        window.get_geometry.return_value = geometry
        point = SimpleNamespace(x=15, y=230, same_screen=True, child=SimpleNamespace(id=200))
        child.root.translate_coords.return_value = point
        child._focus_id = Mock(return_value=201)
        child._guard(lambda:None)
        for obj, attr, changed in ((point.child, "id", 300), (point, "x", 27),
                                   (geometry, "width", 1200), (point, "same_screen", False)):
            old = getattr(obj, attr)
            setattr(obj, attr, changed)
            with self.assertRaises(Unverified):
                child._guard(lambda:None)
            setattr(obj, attr, old)
        child._focus_id.return_value = 202
        with self.assertRaises(Unverified):
            child._guard(lambda:None)

    def test_private_x11_per_key_gate_emits_no_event_on_focus_loss_and_pairs_release(self):
        child = draft._PrivateDraft()
        child.server = Mock()
        child.server.keysym_to_keycode.side_effect = lambda x: x
        child.X = types.SimpleNamespace(KeyPress=2, KeyRelease=3)
        child.xtest = Mock()
        child._guard = Mock(side_effect=Unverified)
        lib = types.ModuleType("Xlib")
        lib.XK = types.SimpleNamespace(string_to_keysym=ord)
        mark = Mock()
        with patch.dict(sys.modules, {"Xlib":lib}):
            with self.assertRaises(Unverified):
                child.write("314159", lambda:None, mark)
            self.assertFalse(child.xtest.fake_input.called)
            self.assertFalse(mark.called)
            self.assertEqual(child.server.grab_server.call_count, child.server.ungrab_server.call_count)
            child._guard.side_effect = None
            child.write("1234", lambda:None, mark)
        mark.assert_called_once_with()
        self.assertEqual(child.xtest.fake_input.call_args_list, [
            call(child.server, phase, ord(key)) for key in "1234" for phase in (2,3)])
        self.assertEqual(child.server.grab_server.call_count, child.server.ungrab_server.call_count)

    def test_uncertain_private_release_cannot_confirm_cleanup(self):
        child = draft._PrivateDraft()
        child.server, child.xtest = Mock(), Mock()
        child.xtest.fake_input.side_effect = (None, OSError("release state unknown"))
        with self.assertRaises(OSError):
            child._send_pair(2, 3, 57)
        self.assertFalse(child.close())


@unittest.skipUnless(os.environ.get("XK_TEST_OWNED_X11_DRAFT") == "1" and shutil.which("xvfb-run"),
                     "requires configured private Xvfb, Xlib, Tk and Tesseract")
class NativeOwnedDraft(unittest.TestCase):
    def test_two_distinct_rows_are_independently_read_back_and_fixture_released(self):
        script = """
from desktop.execution.linux_owned_draft import execute_owned_x11_draft
for text in ("314159", "628047"):
    r = execute_owned_x11_draft(text, approved=True)
    assert r["status"] == "verified", r
    assert r["submittedCount"] == 1 and r["releaseConfirmed"] is True, r
"""
        child = subprocess.run(["xvfb-run", "-a", "-s", "-screen 0 1400x650x24 -nolisten tcp",
                                sys.executable, "-B", "-c", script], timeout=80,
                               capture_output=True, text=True)
        self.assertEqual(child.returncode, 0, child.stderr)
