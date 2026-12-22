"""Opt-in Qt offscreen receipt exercise. Never connect to a desktop or a model.

The fixtures alone know their local widgets. QTest sends normal Qt key events
to an in-process owned field; it is NOT X11, hardware, a native IME or a
product adapter. The independent scorer reads only a rendered image.
"""
from contextlib import ExitStack
from io import BytesIO
import os
from shutil import which
import subprocess
import time
import unittest
from unittest.mock import patch

from desktop.control import cli
from desktop.control.loop import Frame, InputOutcomeUnknown
from desktop.control.test_revision import ALLOW, STOP, Windows
from desktop.control.test_short_text import response


@unittest.skipUnless(os.environ.get("QT_QPA_PLATFORM") == "offscreen",
                     "set QT_QPA_PLATFORM=offscreen to run private widget fixtures")
class TextWidgets(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            from PyQt5 import QtWidgets as W, QtCore as C, QtGui as G, QtTest as T
        except ImportError as exc:
            raise unittest.SkipTest("Qt5 offscreen test dependency unavailable") from exc
        if not which("tesseract"):
            raise unittest.SkipTest("tesseract with eng data required for independent pixel scoring")
        # A pre-existing application must never point at a real display.
        existing = W.QApplication.instance()
        if existing is not None and existing.platformName() != "offscreen":
            raise unittest.SkipTest("not an isolated offscreen Qt context")
        cls.app = existing or W.QApplication(["owned-qa", "-platform", "offscreen"])
        assert cls.app.platformName() == "offscreen"
        cls.W, cls.C, cls.G, cls.T = W, C, G, T
        cls.old_blink = cls.app.cursorFlashTime()
        cls.app.setCursorFlashTime(0)

    @classmethod
    def tearDownClass(cls):
        cls.app.setCursorFlashTime(cls.old_blink)

    def open_surface(self, kind, guard=None):
        W, C, G = self.W, self.C, self.G
        parent = W.QWidget()
        parent.setFixedSize(620, 245)
        layout = W.QVBoxLayout(parent)
        if kind == "specimen":
            layout.addWidget(W.QLabel("Specimen rack"))
            layout.addWidget(W.QLabel("Label for this bottle"))
            field = W.QLineEdit()
            layout.addWidget(field)
            layout.addStretch()
        else:
            layout.addWidget(W.QLabel("Rehearsal notebook"))
            layout.addWidget(W.QLabel("Working draft"))
            field = W.QPlainTextEdit()
            layout.addWidget(field)
        field.setFont(G.QFont("DejaVu Sans Mono", 26))
        field.setStyleSheet("color: black; background: white; border: 0px; padding: 8px;")
        parent.show()
        parent.activateWindow()
        field.setFocus()
        self.app.processEvents()
        self.addCleanup(parent.close)
        self.assertIs(self.app.focusWidget(), field)
        if guard == "hidden":
            field.hide()
        elif guard == "masked":
            field.setEchoMode(W.QLineEdit.Password)
        elif guard == "readonly":
            field.setReadOnly(True)
        self.app.processEvents()
        # The oracle gets only this crop and a PNG. The actuator never receives
        # the expected words, crop coordinates or OCR output.
        origin = field.mapTo(parent, C.QPoint(0, 0))
        crop = (origin.x()+7, origin.y()+6, origin.x()+field.width()-7,
                origin.y()+min(field.height()-5, 72))
        test = self

        class OwnedField:
            def __init__(self):
                self.frames, self.keys, self.applied = [], [], []
                self.frame = None
                self.after_char = lambda: None
                self.disable = False

            def render(self):
                raw = C.QByteArray()
                buffer = C.QBuffer(raw)
                buffer.open(C.QIODevice.WriteOnly)
                assert parent.grab().save(buffer, "PNG")
                return bytes(raw)

            def capture(self):
                self.frame = Frame(self.render(), parent.width(), parent.height(),
                                   id(parent), time.monotonic())
                self.frames.append(self.frame)
                return self.frame

            def usable(self):
                # These identities are built and owned by the test; no search
                # or inferences about the active window or other processes.
                return (not self.disable and field.isVisible() and field.isEnabled()
                        and not field.isReadOnly() and test.app.focusWidget() is field
                        and (not isinstance(field, W.QLineEdit) or field.echoMode() == W.QLineEdit.Normal))

            def review_target_is_current(self, frame):
                return self.frame is frame and self.usable()

            def supports_visible_text(self, frame, literal):
                return self.review_target_is_current(frame) and literal.isascii()

            def apply(self, frame, choice, stopped):
                literal = choice["text"]
                if (not self.supports_visible_text(frame, literal) or stopped()
                        or frame.png != self.render()):
                    return False
                self.frame = None
                self.applied.append((frame, dict(choice), stopped))
                for char in literal:
                    if stopped() or not self.usable():
                        if self.keys:
                            raise InputOutcomeUnknown("interrupted after partial widget delivery")
                        return False
                    test.T.QTest.keyClicks(field, char)
                    self.keys.append(char)
                    self.after_char()
                return True

            def capture_for_review(self, before, active):
                if before.focus != id(parent) or not active() or not self.usable():
                    return None
                return self.capture()

        return OwnedField(), crop

    def drive(self, screen, text, plans, allow=True):
        ui = Windows(plans, screen)
        calls = []

        def decide(goal, frame, history):
            calls.append((frame, history))
            return response(text)

        with ExitStack() as stack:
            ui.patch(stack)
            stack.enter_context(patch.object(cli.time, "sleep"))
            outcome = cli.supervised("draft only", screen, decide, lambda: False, steps=4,
                                     allow_input=allow, target="offline fixture", pause=lambda _: None)
        self.assertEqual(next(ui.plans, None), None)
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][1], ())
        return outcome, ui

    def read_pixel_text(self, frame, crop):
        from PIL import Image, ImageOps
        image = Image.open(BytesIO(frame.png)).convert("L").crop(crop)
        image = ImageOps.expand(image, 16, fill=255)
        out = BytesIO()
        image.save(out, "PNG")
        result = subprocess.run(["tesseract", "stdin", "stdout", "--psm", "7", "-l", "eng"],
                                input=out.getvalue(), capture_output=True, timeout=8, check=True)
        return result.stdout.decode("utf-8").removesuffix("\n")

    def test_two_unrelated_surfaces_have_exact_new_pixels_not_merely_changed(self):
        for kind, text in (("specimen", "Moon 47"), ("notebook", "Soft Echo")):
            with self.subTest(kind=kind):
                screen, crop = self.open_surface(kind)
                result, ui = self.drive(screen, text, [[ALLOW], ["关闭"]])
                self.assertEqual(result, "unverified")  # OCR never grants authority or success
                self.assertIn("拟输入原文：" + text, ui.seen[0][1])
                self.assertNotIn(ALLOW, ui.seen[1][0])
                self.assertEqual(len(screen.frames), 2)
                self.assertEqual(len(screen.applied), 1)
                self.assertEqual("".join(screen.keys), text)
                got = self.read_pixel_text(screen.frames[-1], crop)
                self.assertEqual(got, text)
                self.assertNotEqual(self.read_pixel_text(screen.frames[0], crop), text)

    def test_mixed_unsupported_input_and_preview_and_decline_make_no_partial_edit(self):
        for kind in ("specimen", "notebook"):
            for text, plans, allow, expected in (
                    ("ABC看书", [], True, "text_input_unavailable"),
                    ("Moon 47", [[STOP]], True, "stopped"),
                    ("Soft Echo", [[STOP]], False, "stopped")):
                with self.subTest(kind=kind, text=text, allow=allow):
                    screen, _ = self.open_surface(kind)
                    result, ui = self.drive(screen, text, plans, allow)
                    self.assertEqual(result, expected)
                    self.assertFalse(screen.keys or screen.applied)
                    self.assertEqual(screen.render(), screen.frames[0].png)
                    if not allow:
                        self.assertNotIn(ALLOW, ui.seen[0][0])

    def test_hidden_masked_and_readonly_prepared_targets_offer_no_input(self):
        for guard in ("masked", "readonly", "hidden"):
            with self.subTest(guard=guard):
                screen, _ = self.open_surface("specimen", guard)
                result, ui = self.drive(screen, "Moon 47", [])
                self.assertEqual(result, "text_input_unavailable")
                self.assertFalse(screen.keys or screen.applied or ui.seen)

    def test_target_lost_mid_text_never_sends_suffix_or_replays(self):
        screen, _ = self.open_surface("specimen")
        screen.after_char = lambda: setattr(screen, "disable", True)
        result, _ = self.drive(screen, "Moon 47", [[ALLOW]])
        self.assertEqual(result, "input_outcome_unknown")
        self.assertEqual(screen.keys, ["M"])
        self.assertEqual(len(screen.applied), 1)
        self.assertEqual(len(screen.frames), 1)
