"""Loopback Host exercises independent review offers and optional real X11 input."""
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import unittest

from desktop.assistant import Assistant
from desktop.execution.linux_owned_draft import execute_owned_x11_draft
from desktop.grounding.vision_local import local_pixel_provider
from desktop.host import Host
from desktop.qa.private_fixture_x11 import without_desktop_session
from desktop.test_monitor_status import http_host


def wait_state(call, ready):
    deadline = time.monotonic()+15
    while time.monotonic() < deadline:
        state = call()
        if ready(state):
            return state
        time.sleep(.03)
    raise AssertionError("state did not settle")


@unittest.skipUnless(importlib.util.find_spec("PIL"), "optional local pixel provider needs Pillow")
class ForegroundReview(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.host = Host(Assistant(Path(folder)/"state.sqlite3"),
                         vision_provider=local_pixel_provider(),
                         owned_x11_draft_executor=execute_owned_x11_draft)
        self.call = self.enterContext(http_host(self.host))

    def text(self, text):
        return self.call({"kind":"text", "text":text})

    def test_pixels_never_approve_another_task(self):
        self.text("排队算 5+6")
        for sample, candidate in [("left","left"), ("right","right"), ("empty",None)]:
            self.call({"kind":"vision_prepare", "sample":sample})
            review = self.call()["visionReview"]
            self.assertIn("本机固定像素", review["destination"])
            confirm = {"kind":"vision_confirm", "offerId":review["offerId"]}
            self.call(confirm)
            state = wait_state(self.call, lambda s: not s["visionReview"]["busy"])
            decision = state["visionReview"]["decision"]
            self.assertEqual(decision["candidate"], candidate)
            self.assertEqual(decision["kind"], "candidate" if candidate else "wait")
            self.assertIsNone(state["taskId"])
            self.assertFalse(state["receiptCurrent"])
            self.call(confirm, expected=409)
        self.text("审阅下一项计算")
        state = self.call()
        self.assertEqual(state["phase"], "awaiting_approval")
        self.assertNotIn("decision", state["visionReview"])
        self.call({"kind":"approve","taskId":review["offerId"]}, expected=409)
        self.call({"kind":"deny","taskId":state["taskId"]})

    @unittest.skipUnless(os.environ.get("XK_TEST_OWNED_X11_DRAFT") == "1" and shutil.which("xvfb-run"),
                         "opt in to private X11 trial")
    def test_real_draft_and_queued_proposal(self):
        run = subprocess.run(["xvfb-run", "-a", "-s", "-screen 0 1400x650x24 -nolisten tcp",
                              sys.executable, "-c",
                              "from desktop.qa.test_linux_foreground_review import run_draft; run_draft()"],
                             env=without_desktop_session(), capture_output=True, text=True, timeout=45)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("verified", run.stdout)


def run_draft():
    with TemporaryDirectory() as folder:
        host = Host(Assistant(Path(folder)/"state.sqlite3"), vision_provider=local_pixel_provider(),
                    owned_x11_draft_executor=execute_owned_x11_draft)
        with http_host(host) as call:
            call({"kind":"vision_prepare", "sample":"right"})
            token = call()["visionReview"]["offerId"]
            call({"kind":"text","text":"在自有 X11 测试窗写草稿：314159"})
            state = call()
            assert state["taskReview"]["operation"] == "owned_x11_draft"
            call({"kind":"vision_confirm","offerId":token}, expected=409)
            call({"kind":"text","text":"紧急排队算 2+3"})
            call({"kind":"approve","taskId":state["taskId"]})
            done = wait_state(call, lambda s: s["phase"] in ("done","error"))
            assert done["receipt"]["evidence"] == "owned-x11-pixel-readback", done["phase"]
            assert done["receipt"]["submittedCount"] == 1
            call({"kind":"text","text":"审阅下一项计算"})
            other = call()
            assert other["taskId"] != state["taskId"] and other["phase"] == "awaiting_approval"
            call({"kind":"approve","taskId":state["taskId"]}, expected=409)
            call({"kind":"deny","taskId":other["taskId"]})
            print("verified")
