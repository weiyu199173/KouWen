"""Independent, offline probes for the existing 1.7 authorization boundaries.

Real delegation state in a temporary directory; only a generated 8x6 PNG.
No production process, socket, desktop device, microphone or external provider.
"""
from dataclasses import replace
import io
from types import SimpleNamespace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image

from desktop.assistant import Assistant, delegation
from desktop.assistant.dsh import DshGateway
from desktop.control.loop import Frame
from desktop.control.readback import TargetScope
from desktop.dsh_visual import VisualModel


class AuthorizationBoundaries(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(TemporaryDirectory())
        self.app = Assistant(Path(temp) / "state.sqlite3")
        self.task = delegation.start(self.app, "fictional-A", "check fictional heading")
        # Never inherit environment configuration that can select an external runtime.
        self.enterContext(patch.dict("os.environ", {}, clear=True))
        self.start = self.enterContext(patch.object(
            DshGateway, "_start", side_effect=AssertionError("must not start any runtime")))
        self.addCleanup(self.start.assert_not_called)
        self.addCleanup(self.app._dsh_live_creator.close)
        self.model = VisualModel("offline-fixture", lambda: not delegation.current(self.app, self.task),
                                 task=self.task, owner_check=lambda: delegation.responsive(self.app, self.task))
        b = io.BytesIO()
        Image.new("RGB", (8, 6), "white").save(b, format="PNG")
        self.frame = Frame(b.getvalue(), 8, 6, 42, 100.0, target_scope=TargetScope(12, 1, 8, 6, 44))

    def test_stale_or_wrong_clock_at_entry_never_reaches_wire(self):
        with patch("desktop.dsh_visual.time", SimpleNamespace(monotonic=lambda: 130.0)), \
                patch.object(self.model, "_exchange") as exchange:
            for frame in (self.frame, replace(self.frame, captured=130.01),
                          replace(self.frame, captured=129.99, clock_domain="elsewhere")):
                with self.subTest(frame_time=frame.captured):
                    with self.assertRaises(ValueError):
                        self.model(self.task.goal, frame, ())
            exchange.assert_not_called()

    def test_revise_during_visual_reply_retires_it_without_replaying(self):
        later = []
        def fake_exchange(_owner, _nonce, _content, admit, **scope):
            self.assertTrue(admit())
            self.assertEqual((scope["task_id"], scope["revision"]), (self.task.task_id, 1))
            later.append(delegation.revise(self.app, self.task, "new fictional heading"))
            self.assertFalse(scope["current"]())
            return '{"action":"wait","evidence":"old","expected":"old"}'
        with patch("desktop.dsh_visual.time", SimpleNamespace(monotonic=lambda: 101.0)), \
                patch.object(self.model, "_exchange", side_effect=fake_exchange) as exchange:
            with self.assertRaises(ValueError):
                self.model(self.task.goal, self.frame, ())
            with self.assertRaises(ValueError):
                self.model(self.task.goal, self.frame, ())
            exchange.assert_called_once()
        self.assertTrue(delegation.current(self.app, later[0]))
        self.assertEqual(later[0].revision, 2)

    def test_late_valid_reply_does_not_extend_frame_validity(self):
        clock = [129.99]
        def fake_exchange(_owner, _nonce, _content, admit, **scope):
            self.assertTrue(admit())
            clock[0] = 130.0
            self.assertFalse(scope["current"]())
            return '{"action":"wait","evidence":"old","expected":"old"}'
        with patch("desktop.dsh_visual.time", SimpleNamespace(monotonic=lambda: clock[0])), \
                patch.object(self.model, "_exchange", side_effect=fake_exchange) as exchange:
            with self.assertRaises(ValueError):
                self.model(self.task.goal, self.frame, ())
            exchange.assert_called_once()
        self.assertTrue(delegation.current(self.app, self.task))  # Frame expiry is NOT task expiry.

    def test_stale_text_scope_never_starts_worker_or_calls_admit(self):
        # Use the real IPC boundary with an already-revoked revision, not just the UI.
        self.assertTrue(delegation.revoke(self.app, self.task))
        gateway = DshGateway("offline-fixture")
        with self.assertRaises(RuntimeError):
            gateway.ask(self.app, "f" * 24, "old fictional goal", lambda: self.fail("late admission"),
                        task_id=self.task.task_id, revision=self.task.revision,
                        current=lambda: delegation.current(self.app, self.task))


if __name__ == "__main__":
    unittest.main()
