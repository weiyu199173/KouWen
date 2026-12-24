"""Independent original Host + actual locked SDK, fake-only two-round Team.

All speech/wake marks below are explicit synthetic trusted source witnesses,
not sound, ASR or acoustic observations. The already accepted TeamReceiver
supplies fixed local model choices; the actual SDK executes its official
internal Team tools. No real model, microphone, screen, desktop input, user
profile or UI. A missing SDK is a failure to obtain this evidence, not a
substitute fake worker or silent success.
"""
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import time
import unittest

from desktop.assistant import Assistant, delegation
from desktop.assistant.continuous_voice import ContinuousFixtureSession
from desktop.assistant.test_dsh import SDK
from desktop.host import Host
from desktop.qa.test_natural_voice_team_gateway import GatewayVoiceTeam
from desktop.voice.continuous import OrderedSpeechMark
from desktop.voice.kws_policy import AcousticWake, decide_wake
from desktop.voice.mic import SequenceScope


FIRST = "为虚构展览写一份文字审阅提纲"
SECOND = "改成虚构儿童读书会的简短计划"
THIRD = "虚构第三条超额目标"
PEER = "另一独立本机文字任务，不属于语音委托"


class IndependentOriginalVoiceTeam(unittest.TestCase):
    def make(self, modes):
        self.assertTrue(SDK.is_dir() and shutil.which("node"),
                        "locked official SDK absent; this actual Host/SDK evidence is not available")
        # Reuse the existing actual two owned loopback receiver fixture;
        # no new model script, no mocked worker, no provider key.
        GatewayVoiceTeam.setup_fixture(self, modes)
        folder = Path(self.enterContext(TemporaryDirectory(prefix="kw-voice-team-host-qa-")))
        self.app = Assistant(folder / "fictional.sqlite3")
        self.host = Host(self.app, dsh=self.g, dsh_text_only=True)
        self.addCleanup(self.host.begin_shutdown)
        self.source = object()
        self.scope = SequenceScope(object(), 0, 44100)
        self.latest = 0
        self.opened = True
        self.starts = []
        self.stops = 0
        self.standbys = 0

        def stop():
            self.opened = False
            self.stops += 1
            return True

        def standby(source):
            if source is not self.source or not self.opened:
                return False
            self.standbys += 1
            return True

        def idle(source, confirm):
            if source is not self.source or not self.opened or confirm() is not True:
                return False
            self.standbys += 1
            return True

        self.session = ContinuousFixtureSession(
            self.host, mode="chat", authorized=True, decide=None, natural_team=True,
            evidence="ordered_pcm", kws_ready=True, local_only=False,
            local_acoustic_attention=False,
            allows=lambda mode, kind, text, task: mode == "chat" and kind == "chat",
            source_current=lambda source, ordinal: self.opened and source is self.source
            and (ordinal is None or ordinal == self.latest),
            ordered_scope_current=lambda source, scope: self.opened and source is self.source
            and scope is self.scope,
            start_source=lambda ends: self.starts.append(ends) or True,
            stop_source=stop, join_source=lambda timeout: True,
            release_known=lambda: not self.opened,
            standby_source=standby, idle_seconds=1., idle_standby_source=idle,
        )
        self.addCleanup(lambda: (self.session.withdraw(), self.session.join(3)))
        self.assertTrue(self.host.command(dict(kind="voice_capture", enabled=True, captureRevision=1)))
        self.assertTrue(self.session.on_open(self.source, self.starts[0]))
        self.capture_revision = self.session.capture_view()["captureRevision"]
        self.assertEqual(len(self.starts), 1)
        self.assertFalse(self.session.view()["controlAuthorized"])
        self.assertEqual(self.session.view()["scope"], "native_dsh_team_fixture")
        self.assertTrue(self.host.snapshot().get("dshNaturalTeamFixture") is True)
        self.assertFalse(self.host._pet_preview.enabled)
        self.assertNotIn("sounddevice", sys.modules)
        self.assertFalse(self.host.command(dict(kind="text", text="DSH 不得从网页绕过语音")))
        self.assertFalse(self.host.command(dict(kind="dshTeamTurn", revision=1)))

    def wait(self, predicate, seconds=12):
        until = time.monotonic() + seconds
        while time.monotonic() < until:
            result = predicate()
            if result:
                return result
            time.sleep(.025)
        self.fail(str(dict(status=self.session.view()["status"],
                           wire=self.access.report(),
                           requests=[len(s.calls) for s in self.servers],
                           errors=[s.errors for s in self.servers])))

    def marks(self):
        self.latest += 1
        n = self.latest
        start = OrderedSpeechMark(self.scope, n * 20)
        end = OrderedSpeechMark(self.scope, n * 20 + 8)
        self.assertTrue(self.session.on_onset(self.source, n, start))
        return n, start, end

    def wake(self, text=None):
        self.assertFalse(self.session.view()["awake"])
        n, start, end = self.marks()
        txt = "你好，叩问" + ("，" + text if text else "")
        wake = decide_wake(txt, AcousticWake("你好叩问", .1, .6, 1.0))
        self.assertEqual(wake.source, "agreement")
        self.assertTrue(self.session.on_wake(self.source, n, start, end, wake))
        self.assertEqual(self.session.capture_view()["captureRevision"], self.capture_revision)
        return n, start, end

    def observation(self, task, *, done=False):
        state = self.host.snapshot()
        tree = state.get("dshTeamTurn")
        if (not tree or tree.get("source") != "dsh_voice_team_fixture"
                or (tree.get("taskId"), tree.get("revision")) != (task.task_id, task.revision)):
            return None
        if done and (tree["status"] != "fixture-complete" or state.get("replySource") != "dsh_text_reply"):
            return None
        return state

    def held(self):
        self.wake(FIRST)
        first = self.servers[0]
        self.assertTrue(first.held.wait(12), "actual official child did not request the held model stream")
        task = self.wait(lambda: self.host._dsh_task)
        self.assertEqual(task.source, "voice")
        view = self.wait(lambda: (s if (s := self.observation(task)) and
            any(t["status"] == "in_progress" for t in s["dshTeamTurn"]["teamTasks"]) else None))
        tree = view["dshTeamTurn"]
        self.assertEqual((len(tree["children"]), len(tree["teamTasks"])), (1, 1))
        self.assertEqual(tree["teamTasks"][0]["ownerId"], "child-1")
        self.assertEqual(tree["teamTasks"][0]["teamTaskRevision"], 2)
        self.assertNotEqual(tree["events"][-1]["stage"], "root_complete")
        self.assertEqual(self.host._dsh_task, task)
        self.assertIsNone(self.host._voice_draft)
        self.assertTrue(self.session.view()["awake"])
        return task, view

    def local_same_source(self):
        current = self.session.view()
        self.assertTrue(current["listening"])
        self.assertFalse(current["controlAuthorized"])
        self.assertEqual(self.session.capture_view()["captureRevision"], self.capture_revision)
        self.assertEqual((len(self.starts), self.stops), (1, 0))

    def stop_exact(self, task):
        return self.host.command(dict(kind="dsh_stop", taskId=task.task_id, revision=task.revision))

    def standby_and_no_more_wire(self, text):
        before = self.access.report().copy()
        counts = [len(s.calls) for s in self.servers]
        rejected = self.session.view()["teamRejectedTurns"]
        self.wake(text)
        self.wait(lambda: self.session.view()["teamRejectedTurns"] == rejected + 1)
        self.wait(lambda: not self.session.view()["awake"] and self.session.view()["status"]
                  in ("standby", "batch_exhausted", "stopped"), seconds=4)
        self.local_same_source()
        self.assertTrue(self.session.view()["teamBatchExhausted"])
        self.assertEqual(self.access.report(), before)
        self.assertEqual([len(s.calls) for s in self.servers], counts)

    def close_source(self):
        self.assertTrue(self.host.command(dict(kind="voice_capture", enabled=False,
                                               captureRevision=self.capture_revision)))
        self.assertTrue(self.session.shutdown_confirmed(3))
        self.assertEqual((len(self.starts), self.stops), (1, 1))
        self.host.begin_shutdown()
        self.assertTrue(self.g.natural_shutdown_confirmed(3))
        self.assertNotIn("sounddevice", sys.modules)

    def test_actual_held_child_same_root_revised_child_and_third_zero_wire(self):
        self.make(("hold", "team"))
        first, second = self.servers
        a, sa = self.held()
        old_worker = self.g._process
        old_turn = sa["dshTeamTurn"]["turn"]
        old_source_turn = self.session._turn
        # An actual admitted child is not ended by ordinary speech silence.
        time.sleep(1.15)
        self.assertTrue(self.session.view()["awake"])
        self.assertIs(self.host._dsh_task, a)
        self.assertFalse(self.host.command(dict(kind="dsh_stop", taskId="f" * 32, revision=a.revision)))
        n, start, end = self.marks()
        self.assertTrue(old_source_turn.veto.is_set())
        self.assertFalse(self.session.on_final(self.source, n - 1, start, end, "旧迟到语段"))
        self.assertTrue(self.session.on_final(self.source, n, start, end, SECOND))
        b = self.wait(lambda: self.host._dsh_task if self.host._dsh_task is not None
                      and self.host._dsh_task.revision == 2 else None)
        self.assertEqual((b.task_id, b.revision, b.original_goal, b.goal, b.source),
                         (a.task_id, 2, FIRST, SECOND, "voice"))
        self.assertFalse(delegation.current(self.app, a))
        self.assertFalse(self.access.attempt(first))
        self.assertFalse(self.stop_exact(a))
        sb = self.wait(lambda: self.observation(b, done=True))
        tree = sb["dshTeamTurn"]
        self.assertGreater(tree["turn"], old_turn)
        self.assertEqual((tree["children"][0]["id"], tree["children"][0]["state"]),
                         ("child-1", "settled"))
        self.assertEqual((tree["teamTasks"][0]["teamTaskId"], tree["teamTasks"][0]["status"],
                          tree["teamTasks"][0]["teamTaskRevision"], tree["teamTasks"][0]["ownerId"]),
                         ("task-1", "completed", 3, "child-1"))
        self.assertEqual(tree["events"][-2]["stage"], "root_review")
        self.assertEqual(tree["events"][-1]["stage"], "root_complete")
        self.assertIn("GATEWAY_ROOT_REVIEW_COMPLETE", sb["detail"])
        self.assertIsInstance(old_worker.returncode, int)
        payload = json.loads(second.calls[0][2])[0]["content"][0]["text"]
        self.assertTrue(payload.startswith("用户目标\n"))
        self.assertEqual(json.loads(payload.split("\n", 1)[1]),
                         {"原始目标（仅供理解，不再执行）": FIRST, "当前有效目标": SECOND})
        # Release the first model stream LATE, after the replacement is done.
        count_a = len(first.calls)
        first.release.set()
        self.wait(lambda: not self.session.view()["awake"] and self.session.view()["status"] == "standby")
        self.local_same_source()
        self.assertEqual(self.host._dsh_task, b)
        self.assertEqual(self.observation(b, done=True)["dshTeamTurn"], tree)
        self.assertEqual(len(first.calls), count_a)
        report = self.access.report()
        self.assertEqual((report["boundTurns"], report["reservedStreams"],
                          report["reservedChildren"], report["reservedTasks"]), (2, 20, 2, 2))
        self.assertEqual(report["received"], sum(len(s.calls) for s in self.servers))
        self.assertLessEqual(report["received"], 20)
        self.assertEqual([s.errors for s in self.servers], [0, 0])
        self.standby_and_no_more_wire(THIRD)
        self.assertIs(self.host._dsh_task, b)
        self.assertEqual(self.observation(b, done=True)["dshTeamTurn"], tree)
        self.close_source()

    def test_actual_stop_retains_attention_but_no_new_root_and_no_peer_revocation(self):
        self.make(("hold", "direct"))
        first, second = self.servers
        a, sa = self.held()
        counts = [len(s.calls) for s in self.servers]
        self.assertTrue(self.stop_exact(a))
        self.wait(lambda: not self.session.view()["awake"])
        self.assertIsNone(self.host._dsh_task)
        self.assertFalse(delegation.current(self.app, a))
        self.local_same_source()
        self.assertEqual(self.session.capture_view()["stage"], "wake")
        first.release.set()
        self.assertTrue(self.g.natural_shutdown_confirmed(3))
        self.assertFalse(self.access.attempt(first))
        self.assertEqual(self.access.report()["boundTurns"], 1)
        self.assertEqual(self.access.report()["reservedStreams"], 10)
        self.assertEqual(len(second.calls), 0)
        # Voice capability/attention remains, but this fake one-root batch
        # is closed to any fresh root after a confirmed task Stop.
        self.standby_and_no_more_wire("虚构停止后重新提问")
        self.assertIsNone(self.host._dsh_task)
        self.assertEqual([len(s.calls) for s in self.servers], counts)
        # A distinct Assistant instance genuinely owns a separate text
        # delegation in the SAME synthetic profile. The old voice task
        # cannot stop it, nor may its source-close retire that peer owner.
        peer = Assistant(self.app.path)
        foreign = delegation.start(peer, None, PEER, source="text")
        self.addCleanup(lambda: delegation.revoke(peer, foreign))
        self.assertTrue(delegation.current(peer, foreign))
        self.assertFalse(self.stop_exact(a))
        self.assertFalse(self.stop_exact(foreign))
        self.session.task_stopped(foreign, True)
        self.local_same_source()
        self.close_source()
        self.assertTrue(delegation.current(peer, foreign))
        self.assertEqual([s.errors for s in self.servers], [0, 0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
