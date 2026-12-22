"""QA only: one candidate chord on a private synthetic keyboard, no X11 connection.

Never imports Xlib, never creates a product action, never touches another
process. Qt, if selected explicitly, runs on an offscreen platform only.
"""
from contextlib import ExitStack
from io import BytesIO
import json
import os
import time
import unittest
from unittest.mock import Mock, patch

from desktop.control import cli
from desktop.control.loop import Frame, proposal
from desktop.control.test_revision import ALLOW, Windows


SHIFT, TAB = "Shift_L", "Tab"


def private_chord(frame, current, approve, stopped, held, attempt):
    """Reference trace under exclusive ownership of the test's synthetic keys.

    Not sufficient to send a chord on a shared desktop: the private fixture
    has no hardware input. An attempted press/release is not a semantic receipt.
    """
    def ready():
        return (not stopped() and current() is frame and frame.focus not in (0, 1)
                and 0 <= time.monotonic() - frame.captured < 30)

    if not ready() or held() is not False:
        return "not_attempted"
    if approve() is not True or not ready() or held() is not False or stopped():
        return "not_attempted"
    attempted = []
    complete = False
    failed = False
    release_interrupt = None
    try:
        # Private event source. Stop is rechecked between the two presses.
        for key in (SHIFT, TAB):
            if not ready():
                break
            attempted.append(key)  # a raised press call can still have reached its destination
            attempt("press", key)
        else:
            complete = True
    except Exception:
        failed = True
    finally:
        for key in reversed(attempted):
            try:
                attempt("release", key)
            except KeyboardInterrupt as exc:
                release_interrupt = exc
            except Exception:
                failed = True  # still unwind the remaining owned attempts
        if release_interrupt is not None:
            raise release_interrupt
    if not attempted:
        return "not_attempted"
    return "submitted" if complete and not failed else "unknown"


class ChordTrace(unittest.TestCase):
    def setUp(self):
        self.frame = Frame(b"private test", 80, 60, 42, time.monotonic())
        self.current = Mock(return_value=self.frame)
        self.approve = Mock(return_value=True)
        self.stop = Mock(return_value=False)
        self.held = Mock(return_value=False)
        self.events = []
        self.keys = set()

    def event(self, operation, key):
        self.events.append((operation, key))
        if operation == "press":
            self.keys.add(key)
        else:
            self.keys.remove(key)

    def apply(self, event=None):
        return private_chord(self.frame, self.current, self.approve, self.stop, self.held,
                             event or self.event)

    def test_production_protocol_does_not_advertise_or_accept_the_reference_chord(self):
        for malformed in (dict(action="key", key="Shift+Tab"),
                          dict(action="key", key="Tab", modifier="Shift"),
                          dict(action="chord", key="Tab", modifier="Shift")):
            with self.subTest(malformed=malformed), self.assertRaises(ValueError):
                proposal(json.dumps(dict(**malformed, evidence="fixture", expected="previous focus")),
                         self.frame)
        original = dict(action="key", key="Tab", evidence="fixture", expected="next focus")
        self.assertEqual(proposal(json.dumps(original), self.frame), original)

    def test_held_user_key_stop_and_ambiguous_state_never_press_or_release(self):
        for held, stopped in ((True, False), (None, False), (False, True)):
            with self.subTest(held=held, stop=stopped):
                self.held.return_value, self.stop.return_value = held, stopped
                self.assertEqual(self.apply(), "not_attempted")
                self.assertFalse(self.events)
                self.approve.assert_not_called()
        self.held.side_effect = [False, True]
        self.stop.return_value = False
        self.assertEqual(self.apply(), "not_attempted")
        self.assertFalse(self.events)

    def test_late_approval_cannot_resurrect_a_replaced_frame_even_if_pixels_equal(self):
        stale = Frame(self.frame.png, self.frame.width, self.frame.height,
                      self.frame.focus, self.frame.captured)
        self.current.side_effect = [self.frame, stale]
        self.assertTrue(self.frame.matches(stale))
        self.assertEqual(self.apply(), "not_attempted")
        self.assertFalse(self.events)

    def test_stop_inside_per_step_confirmation_never_presses_anything(self):
        def stop_before_dispatch():
            self.stop.return_value = True
            return True

        self.approve.side_effect = stop_before_dispatch
        self.assertEqual(self.apply(), "not_attempted")
        self.assertFalse(self.events)

    def test_late_user_stop_between_presses_releases_only_shift_in_private_trace(self):
        def stop_after_shift(op, key):
            self.event(op, key)
            if op == "press":
                self.stop.return_value = True

        self.assertEqual(self.apply(stop_after_shift), "unknown")
        self.assertEqual(self.events, [("press", SHIFT), ("release", SHIFT)])
        self.assertFalse(self.keys)
        self.approve.assert_called_once_with()

    def test_focus_lost_after_only_modifier_is_unknown_and_no_tab_sent(self):
        def switch_view(op, key):
            self.event(op, key)
            if op == "press":
                self.current.return_value = Frame(b"other", 80, 60, 43, time.monotonic())
        self.assertEqual(self.apply(switch_view), "unknown")
        self.assertEqual(self.events, [("press", SHIFT), ("release", SHIFT)])

    def test_press_or_release_delivery_failure_is_unknown_no_retry_or_extra_release(self):
        for failure in (("press", TAB), ("release", TAB)):
            with self.subTest(failure=failure):
                self.events.clear()

                def lost_receipt(op, key):
                    self.event(op, key)
                    if (op, key) == failure:
                        raise OSError("synthetic delivery acknowledgement missing")

                self.assertEqual(self.apply(lost_receipt), "unknown")
                self.assertEqual(self.events, [("press", SHIFT), ("press", TAB),
                                               ("release", TAB), ("release", SHIFT)])
                self.assertFalse(self.keys)

    def test_interrupt_after_press_or_during_release_always_unwinds_private_attempts(self):
        for stop_at in (("press", TAB), ("release", TAB)):
            with self.subTest(stop_at=stop_at):
                self.events.clear()
                def interrupt(op, key):
                    self.event(op, key)
                    if (op, key) == stop_at:
                        raise KeyboardInterrupt
                with self.assertRaises(KeyboardInterrupt):
                    self.apply(interrupt)
                self.assertEqual(self.events[-2:], [("release", TAB), ("release", SHIFT)])
                self.assertFalse(self.keys)

    def test_shared_logical_key_state_does_not_identify_ownership(self):
        # An observation-equivalence counterexample, not a claim about having
        # run a native X server. The bit-vector interface has no source field.
        def observation(state):
            logical_down = any(state)
            return (False, logical_down)  # idle preflight then Shift considered down

        private_after = (True, False)  # own, human
        shared_after = (True, True)    # a person also pressed after the idle check
        self.assertEqual(observation(private_after), observation(shared_after))
        self.assertNotEqual(private_after[1], shared_after[1])


@unittest.skipUnless(os.environ.get("QT_QPA_PLATFORM") == "offscreen", "explicit Qt offscreen only")
class OwnedWidgets(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            from PyQt5 import QtCore, QtGui, QtWidgets
        except ImportError as exc:
            raise unittest.SkipTest("Qt5 offscreen dependency unavailable") from exc
        existing = QtWidgets.QApplication.instance()
        if existing is not None and existing.platformName() != "offscreen":
            raise unittest.SkipTest("not a privately owned Qt offscreen environment")
        cls.app = existing or QtWidgets.QApplication(["offline-navigation", "-platform", "offscreen"])
        assert cls.app.platformName() == "offscreen"
        cls.C, cls.G, cls.W = QtCore, QtGui, QtWidgets

    def fixture(self, kind):
        W, C = self.W, self.C
        root = W.QWidget()
        root.setFixedSize(490, 200)
        layout = W.QVBoxLayout(root)
        boxes, widgets = [], []
        layout.addWidget(W.QLabel("Specimen labels" if kind == "specimens" else "Music rehearsal"))
        row = W.QHBoxLayout() if kind == "specimens" else W.QVBoxLayout()
        layout.addLayout(row)
        for idx, title in enumerate(("Name", "Date", "Location") if kind == "specimens"
                                    else ("Practice", "Mark cue", "Leave")):
            section = W.QWidget(root)
            box = W.QVBoxLayout(section)
            marker = W.QLabel(section)
            marker.setFixedHeight(12)
            field = W.QLineEdit(title, section) if kind == "specimens" else W.QPushButton(title, section)

            def display(focused, marker=marker):
                marker.setStyleSheet("background: " + ("#156646" if focused else "#d48d40") + ";")

            on_focus, on_blur = field.focusInEvent, field.focusOutEvent
            def focus_in(event, orig=on_focus, paint=display):
                orig(event)
                paint(True)

            def focus_out(event, orig=on_blur, paint=display):
                orig(event)
                paint(False)

            field.focusInEvent, field.focusOutEvent = focus_in, focus_out
            display(False)
            box.addWidget(marker)
            box.addWidget(field)
            row.addWidget(section)
            widgets.append(field)
            boxes.append(marker)
        for a, b in zip(widgets, widgets[1:]):
            root.setTabOrder(a, b)
        root.show()
        root.activateWindow()
        widgets[-1].setFocus()
        self.app.processEvents()
        self.addCleanup(root.close)
        self.assertIs(self.app.focusWidget(), widgets[-1])
        probes = [mark.mapTo(root, C.QPoint(mark.width()//2, 5)) for mark in boxes]
        return root, probes

    def capture(self, widget):
        buf = self.C.QByteArray()
        qbuf = self.C.QBuffer(buf)
        qbuf.open(self.C.QIODevice.WriteOnly)
        image = widget.grab()
        self.assertTrue(image.save(qbuf, "PNG"))
        return Frame(bytes(buf), image.width(), image.height(), id(widget), time.monotonic())

    def read_focus(self, frame, pixels):
        from PIL import Image
        with Image.open(BytesIO(frame.png)) as shot:
            color = shot.convert("RGB")
            return [i for i, point in enumerate(pixels)
                    if color.getpixel((point.x(), point.y())) == (21, 102, 70)]

    def test_fresh_rendered_pixels_confirm_previous_focus_on_two_unrelated_owned_widgets(self):
        C, G = self.C, self.G
        for kind in ("specimens", "rehearsal"):
            with self.subTest(kind=kind):
                root, pixels = self.fixture(kind)
                before = self.capture(root)
                self.assertEqual(self.read_focus(before, pixels), [2])
                pending = set()
                events = []
                # Exercise the existing review widgets/callback only. This
                # direct synthetic choice never passes production proposal().
                windows = Windows([[ALLOW]], None)
                choice = dict(action="key", key="Shift+Tab", evidence="QA only",
                              expected="Focus moves to the previous owned widget")
                approvals = Mock(side_effect=lambda: cli.review(before, choice, True))

                def send_qt(operation, name):
                    events.append((operation, name))
                    if operation == "press":
                        pending.add(name)
                    else:
                        pending.remove(name)
                    event = G.QKeyEvent(C.QEvent.KeyPress if operation == "press" else C.QEvent.KeyRelease,
                                        C.Qt.Key_Shift if name == SHIFT else C.Qt.Key_Tab,
                                        C.Qt.ShiftModifier if SHIFT in pending else C.Qt.NoModifier)
                    widget = self.app.focusWidget()
                    assert widget is not None and root.isAncestorOf(widget)
                    # Qt actions are real widget events, not explicit calls to setFocus.
                    self.app.sendEvent(widget, event)
                    self.app.processEvents()

                with ExitStack() as stack:
                    windows.patch(stack)
                    stack.enter_context(patch.object(cli.time, "sleep"))
                    outcome = private_chord(before, lambda: before, approvals, lambda: False,
                                            lambda: bool(pending), send_qt)
                self.assertEqual(outcome, "submitted")
                self.assertIn("模型提议  key  Shift+Tab", windows.seen[0][1])
                self.assertFalse(pending)
                self.assertEqual(events, [("press", SHIFT), ("press", TAB),
                                          ("release", TAB), ("release", SHIFT)])
                approvals.assert_called_once_with()
                self.assertEqual(self.read_focus(self.capture(root), pixels), [1])
