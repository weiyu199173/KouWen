"""Linux headless coexistence: real Host loopback and SQLite; fabricated input, accelerated wall clock."""
from datetime import datetime
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Event, Thread
import time
import unittest
from unittest.mock import patch

from desktop.assistant import Assistant
from desktop.host import Host
from desktop.observation_ledger import read_report
from desktop.screen_watch import PERIOD, Watch, ZONE
from desktop.test_monitor_status import http_host, settled


class FixtureFrame:
    size = (1, 1)
    mode = "L"

    def __init__(self, revision):
        self.revision = revision

    def tobytes(self):
        return bytes([self.revision])


@unittest.skipUnless(sys.platform == "linux", "Linux watch coexistence")
class HostWatchCoexistenceTests(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(TemporaryDirectory()))
        self.start = int(time.time()) - PERIOD - 10
        self.watch = Watch(folder, "lab", "coexist", "fiction", self.start, 4 * PERIOD,
                           (31.2, 103.5), 30., 3)
        self.profile = Assistant(self.watch.agent.path)
        self.monitor_id = self.watch.monitor["taskId"]
        self.summary_id = self.watch.summary["taskId"]
        self.calls = []
        self.entered = Event()
        self.release = Event()

    def confirm(self, call, expression):
        review_id = call({"kind": "text", "text": "算 " + expression})["reviewTaskId"]
        self.assertTrue(call({"kind": "approve", "taskId": review_id})["ok"])
        return review_id

    def step(self, offset, revision):
        date = datetime.fromtimestamp(self.start + 1, ZONE).strftime("%Y-%m-%d %H:%M:%S")

        def recognize(image, *, may_start):
            if not may_start():
                return None
            return f"fiction\n123 {image.revision} {date} 31.21 103.51 3.2 10.0"

        with patch("desktop.screen_watch.recognize", side_effect=recognize):
            return self.watch.step(lambda: FixtureFrame(revision), lambda: self.start + offset)

    def calculator(self, left, op, right, *, approved, cancelled, on_event):
        self.calls.append((left, op, right, approved))
        if left == 3:
            self.entered.set()
            if not self.release.wait(4):
                raise AssertionError("test did not release the foreground substitute")
            if cancelled():
                return {"status": "unverified", "submitted": ["fiction"]}
        return {"status": "verified", "result": left + right, "submitted": ["fiction"],
                "evidence": "native-calculator-display"}

    def join_host(self, host):
        self.release.set()
        if host._worker is not None:
            host._worker.join(5)
            self.assertFalse(host._worker.is_alive())

    def test_foreground_stop_only_stops_foreground_while_summary_can_finish(self):
        host = Host(self.profile, executor=self.calculator)
        self.addCleanup(self.join_host, host)
        with http_host(host) as call:
            active = self.confirm(call, "3+4")
            self.assertTrue(self.entered.wait(2))
            before = self.step(PERIOD, 1)
            self.assertEqual(call()["phase"], "acting")
            self.assertEqual((before[0]["state"], before[1]["segment"]), ("sources_visible", 1))
            for task in (self.monitor_id, self.summary_id):
                self.assertFalse(call({"kind": "approve", "taskId": task}, expected=409)["ok"])
            self.assertTrue(host.stop_current())
            self.assertEqual(call()["phase"], "stopping")
            after = self.step(2 * PERIOD, 2)
            self.assertEqual((after[0]["state"], after[1]["segment"]), ("sources_visible", 2))
            self.assertEqual(read_report(self.profile.path, "lab", "coexist", 1)["known"], 1)
            self.assertEqual(read_report(self.profile.path, "lab", "coexist", 2)["known"], 0)
            lanes = self.watch.scheduler.snapshot(now=self.start + 2 * PERIOD)
            self.assertEqual({(lane["kind"], lane["status"], lane["taskRevision"], lane["authority"])
                              for lane in lanes}, {("monitor", "active", 1, "none"),
                                                    ("summary", "active", 1, "none")})
            self.assertFalse(call({"kind": "text", "text": "算 1+2"}, expected=409)["ok"])
            self.assertEqual(self.calls, [(3, "+", 4, True)])
            self.join_host(host)
            self.assertEqual(call()["receipt"]["status"], "unverified")
            second = self.confirm(call, "1+2")
            self.assertNotEqual(active, second)
            self.join_host(host)
            self.assertEqual(self.calls, [(3, "+", 4, True), (1, "+", 2, True)])

    def test_watch_ledger_write_does_not_hide_foreground_stop_until_archiving_finishes(self):
        draft_calls = []
        host = Host(self.profile, executor=self.calculator, enable_draft=True,
                    draft_executor=lambda *args, **kwargs: draft_calls.append(args))
        self.addCleanup(self.join_host, host)
        writer_entered, release_writer = Event(), Event()
        archive_entered, stop_replied = Event(), Event()
        watch_outcome, stopping = [], []
        write_events = self.watch._project_events
        archive = self.profile.record_result

        def held_monitor_transaction(db, events, reviewed):
            writer_entered.set()
            if not release_writer.wait(4):
                raise AssertionError("test did not release the monitor writer")
            return write_events(db, events, reviewed)

        def mark_archive(body, **keywords):
            archive_entered.set()
            return archive(body, **keywords)

        with (patch.object(self.watch, "_project_events", held_monitor_transaction),
              patch.object(self.profile, "record_result", mark_archive), http_host(host) as call):
            first = self.confirm(call, "3+4")
            self.assertTrue(self.entered.wait(2))

            def watch_step():
                try:
                    watch_outcome.extend(self.step(PERIOD, 1))
                except Exception as exc:
                    watch_outcome.append(exc)

            def stop_once():
                try:
                    reply = call({"kind": "stop", "taskId": first})
                    state = call()
                    stopping.append((reply, state["phase"], state["taskId"]))
                    self.assertIsNone(state["receipt"])
                    self.assertIn("不能撤销此前操作", state["detail"])
                except Exception as exc:
                    stopping.append(exc)
                finally:
                    stop_replied.set()

            observer = Thread(target=watch_step, daemon=True)
            observer.start()
            request = Thread(target=stop_once, daemon=True)
            replied_before_writer_release = False
            try:
                self.assertTrue(writer_entered.wait(2))
                self.release.set()
                self.assertTrue(archive_entered.wait(2))
                request.start()
                replied_before_writer_release = stop_replied.wait(.75)
                if replied_before_writer_release and stopping and not isinstance(stopping[0], Exception):
                    self.assertFalse(call({"kind": "text", "text": "算 1+2"}, expected=409)["ok"])
                    self.assertFalse(call({"kind": "text", "text": "在系统编辑器写未保存草稿：虚构"},
                                          expected=409)["ok"])
                    self.assertFalse(call({"kind": "approve", "taskId": self.monitor_id}, expected=409)["ok"])
                    self.assertEqual(draft_calls, [])
            finally:
                release_writer.set()
                observer.join(5)
                if request.ident is not None:
                    request.join(5)
                self.join_host(host)
            self.assertFalse(observer.is_alive() or request.is_alive())
            self.assertTrue(replied_before_writer_release,
                            "foreground Stop and state wait behind an independent monitor ledger writer")
            self.assertEqual(stopping, [({"ok": True}, "stopping", first)])
            result = call()
            self.assertIn("停止请求晚于已完成操作", result["detail"])
            self.assertEqual((result["receipt"]["status"], result["receipt"]["stopRequested"],
                              result["receipt"]["stopConfirmed"]), ("verified", True, False))
            self.assertEqual((watch_outcome[0]["state"], watch_outcome[1]["segment"]),
                             ("sources_visible", 1))
            self.assertEqual(read_report(self.profile.path, "lab", "coexist", 1)["known"], 1)
            self.assertEqual(self.calls, [(3, "+", 4, True)])

    def test_clear_from_same_profile_during_archiving_never_restores_result(self):
        other = Assistant(self.profile.path)
        archive_entered, release_archive = Event(), Event()
        archive = self.profile.record_result
        host = Host(self.profile, executor=self.calculator)
        self.profile.record_result("fictional prior readback A")
        self.addCleanup(self.join_host, host)

        def archive_after_clear(body, **keywords):
            archive_entered.set()
            if not release_archive.wait(4):
                raise AssertionError("test did not release archive")
            return archive(body, **keywords)

        with patch.object(self.profile, "record_result", archive_after_clear), http_host(host) as call:
            self.confirm(call, "1+2")
            try:
                self.assertTrue(archive_entered.wait(2))
                self.assertEqual(other.handle("忘掉上次结果")["kind"], "forgotten")
                self.assertIn("还没有", other.handle("上次结果")["text"])
            finally:
                release_archive.set()
                self.join_host(host)
            self.assertEqual(call()["receipt"]["status"], "verified")
            self.assertIn("未能保存结果", call()["detail"])
            self.assertTrue(call({"kind": "text", "text": "上次结果"})["ok"])
            hint = settled(call)["detail"]
            self.assertIn("还没有", hint)
            self.assertNotIn("fictional prior", hint)
            self.assertNotIn("1 + 2", hint)
            self.assertEqual(self.calls, [(1, "+", 2, True)])
