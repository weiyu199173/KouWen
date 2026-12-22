"""Actual Host command + linked visual driver boundaries with fictional data.

Voice publication is a synthetic permit, model replies and device are stubs;
no external service, microphone, desktop or physical input is used.
"""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import Mock

from PIL import Image
from desktop.assistant import Assistant, delegation, visual_progress
from desktop.control.loop import run
from desktop.dsh_visual.__main__ import Stop
from desktop.dsh_visual.native import ForegroundScreen, Surface
from desktop.host import Host
from desktop.voice.controller import _DraftPermit, _DraftPublication

CLICK = json.dumps(dict(action="click", x=100, y=100, evidence="fictional", expected="fictional"))


class Gateway:
    def __init__(self):
        self.calls = []

    def reset(self):
        pass

    def reset_task(self, *args):
        pass

    def ask(self, owner, request_id, text, admit, *, task_id, revision, current):
        if not current() or not admit() or not current():
            raise RuntimeError("retired")
        self.calls.append((task_id, revision, text))
        return "fictional advice"


class UnifiedFlow(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.app = Assistant(self.root / "state.sqlite3")
        self.peer = Assistant(self.app.path)
        self.gateway = Gateway()
        self.host = Host(self.app, dsh=self.gateway, dsh_project_name="fictional")
        self.addCleanup(self.host.begin_shutdown)
        self.backend = Mock()
        self.surface = Surface(42, 800, 600, 1, 123)
        self.backend.surface.return_value = self.surface
        self.backend.grab.return_value = Image.new("RGB", (800, 600))
        self.backend.ready.return_value = True
        self.screen = ForegroundScreen(self.backend)
        self.assertTrue(self.host.command(dict(kind="text", text="DSH first fictional goal")))
        self.task = self.wait_task(1)

    def wait_task(self, revision):
        until = time.monotonic() + 3
        while time.monotonic() < until:
            state = self.host.snapshot()
            task = delegation.latest(self.peer, "fictional")
            if state["phase"] == "done" and task and task.revision == revision:
                self.assertEqual(state["dshTask"]["taskId"], task.task_id)
                self.assertEqual(state["dshTask"]["revision"], revision)
                self.assertEqual(self.gateway.calls[-1][:2], (task.task_id, revision))
                return task
            time.sleep(.01)
        self.fail("host did not finish scoped fictional turn")

    def linked(self):
        record, revoked, self.screen.effect_gate = visual_progress.begin_linked(self.peer, self.task)
        stop = Stop()
        stop.revoked = revoked
        return record, stop

    def revise(self, text="second fictional goal"):
        self.assertTrue(self.host.command(dict(kind="dsh_revise", taskId=self.task.task_id,
                                               revision=self.task.revision, text=text)))

    def test_invited_speech_pauses_visual_before_final_then_confirms_same_task(self):
        record, stop = self.linked()
        self.assertTrue(record("waiting_model", live=True))
        self.assertIn(f"DSH 委托 {self.task.task_id[:8]} · 修订 1", visual_progress.read(self.app, self.app.path, project=self.task.project))
        # VAD callback arrives before final decode; no new model request is sent.
        witness = self.host._bind_dsh_onset(lambda: True)
        self.assertIsNotNone(witness)
        self.assertTrue(stop.is_set())
        self.assertEqual(len(self.gateway.calls), 1)
        self.assertFalse(self.screen.apply(self.screen.capture(), json.loads(CLICK), stop.is_set))
        self.backend.send.assert_not_called()
        permit = _DraftPermit(lambda: True, _DraftPublication(object()), witness, True)
        self.assertTrue(self.host._store_passive_voice_draft("corrected fictional goal", permit))
        draft = self.host._voice_draft
        self.assertEqual(draft["dshTask"], {"taskId": self.task.task_id, "revision": 1})
        self.assertTrue(self.host.command(dict(kind="take_voice_draft", draftId=draft["id"])))
        self.assertEqual(len(self.gateway.calls), 1)  # taking is not sending
        self.assertTrue(self.host.command(dict(kind="dsh_revise", taskId=self.task.task_id,
                                               revision=1, text=draft["text"], voiceDraftId=draft["id"])))
        changed = self.wait_task(2)
        self.assertEqual(changed.task_id, self.task.task_id)
        self.assertEqual(changed.source, "voice")
        self.assertEqual(changed.original_goal, self.task.goal)
        self.assertTrue(stop.is_set())
        self.assertFalse(record("user_verified"))
        brief=visual_progress.read(self.app, self.app.path, project=self.task.project)
        self.assertIn("修订 1", brief)
        self.assertNotIn("当时用户对照画面核实了目标", brief)
        self.assertFalse(self.host.command(dict(kind="dsh_stop", taskId=self.task.task_id, revision=1)))
        self.assertTrue(delegation.current(self.peer, changed))
        self.assertFalse(self.host._store_passive_voice_draft("late old final", permit))

    def test_other_project_cannot_read_or_stop_linked_run(self):
        record, stop = self.linked()
        self.assertTrue(record("waiting_model", live=True))
        other = Host(Assistant(self.app.path), dsh_project_name="other")
        self.addCleanup(other.begin_shutdown)
        self.assertTrue(other.command(dict(kind="text", text="查看看屏进度")))
        until=time.monotonic()+3
        while other.snapshot().get("phase") == "thinking" and time.monotonic()<until:
            time.sleep(.01)
        self.assertNotIn(self.task.task_id[:8], other.snapshot()["detail"])
        self.assertIn("没有", other.snapshot()["detail"])
        self.assertTrue(other.command(dict(kind="text", text="停止 DSH 看屏 1")))
        self.assertEqual(other.snapshot()["phase"], "error")
        self.assertFalse(stop.is_set())

    def test_correction_while_waiting_model_retires_proposal(self):
        record, stop = self.linked()
        def decide(*args):
            self.revise()
            return CLICK
        self.assertEqual(run(self.task.goal, self.screen, decide, lambda _: True, stop.is_set,
                             steps=1, pause=lambda _: None), "stopped")
        self.backend.send.assert_not_called()
        changed = self.wait_task(2)
        self.assertEqual(changed.task_id, self.task.task_id)
        self.assertFalse(record("user_verified"))

    def test_correction_during_approval_blocks_old_input(self):
        record, stop = self.linked()
        def confirm(_):
            self.revise()
            return True
        self.assertEqual(run(self.task.goal, self.screen, lambda *args: CLICK, confirm, stop.is_set,
                             steps=1, pause=lambda _: None), "stopped")
        self.backend.send.assert_not_called()
        self.wait_task(2)
        self.assertFalse(record("user_verified"))

    def test_stop_in_driver_does_not_repeat_or_claim_success(self):
        record, stop = self.linked()
        def submitted(*args):
            # Driver has crossed its first commit boundary. DB writer may be
            # busy; the local revision latch still vetoes every later effect.
            self.host.command(dict(kind="dsh_stop", taskId=self.task.task_id, revision=1))
            self.backend.grab.return_value = Image.new("RGB", (800, 600), "blue")
        self.backend.send.side_effect = submitted
        status = run(self.task.goal, self.screen, lambda *args: CLICK, lambda _: True, stop.is_set,
                     steps=2, pause=lambda _: None)
        self.assertEqual(status, "stopped")
        self.backend.send.assert_called_once()
        self.assertFalse(record("user_verified"))
        self.assertFalse(delegation.current(self.peer, self.task))
        self.assertFalse(self.host.command(dict(kind="dsh_revise", taskId=self.task.task_id,
                                                revision=1, text="late correction")))


if __name__ == "__main__":
    unittest.main()
