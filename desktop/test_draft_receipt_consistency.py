"""A contradictory local editor receipt cannot become a verified fact after restart."""
import http.client
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

from desktop.assistant import Assistant
from desktop.execution import editor_draft
from desktop.execution.native_textedit import NativeTextEdit
from desktop.execution.test_native_textedit import FakeAX
from desktop.host import Host, make_server
from desktop.test_latest_result_unknown import run_task, settle, submit


class DraftProofTests(unittest.TestCase):
    def test_inconsistent_evidence_stays_unknown_on_disk(self):
        # The actual adapter always supplies each boolean below on a verified write.
        missing = object()
        variants = (
            ("submittedCount", 2), ("submittedCount", -1), ("submittedCount", True),
            ("submittedCount", "1"), ("submittedCount", 0), ("submittedCount", missing),
            ("sent", False), ("sent", 1), ("sent", missing),
            ("openSubmitted", False), ("launched", False), ("freshEmptyVerified", 1),
            ("stopRequested", True), ("stopConfirmed", True), ("stopConfirmed", missing),
            ("status", "unavailable"), ("status", "stopped"),
        )
        for field, value in variants:
            with self.subTest(field=field, value=value), TemporaryDirectory() as tmp:
                app = Assistant(Path(tmp) / "test.sqlite3")
                app.record_result("旧结果 41")
                calls = []

                def receipt(body, *, approved, cancelled, on_event):
                    self.assertTrue(approved)
                    self.assertFalse(cancelled())
                    calls.append(1)
                    # A previously observed stage does not independently prove termination.
                    on_event({"stage":"readback"})
                    result = dict(status="verified", evidence="native-editor-readback",
                                  app="Notepad", length=len(body.encode("utf-16-le"))//2,
                                  submittedCount=1, sent=True, launched=True, openSubmitted=True,
                                  freshEmptyVerified=True, stopRequested=False, stopConfirmed=False)
                    if value is missing:
                        del result[field]
                    else:
                        result[field] = value
                    return result

                host = Host(app, draft_executor=receipt, enable_draft=True)
                state = run_task(host, "在系统编辑器写未保存草稿：虚构编号 7🪐")
                self.assertEqual((state["phase"], state["receipt"]["status"]), ("error","unverified"))
                self.assertNotIn("evidence", state["receipt"])
                self.assertEqual(state["receipt"]["lastNativeStage"], "readback")
                if field in {"submittedCount","sent"}:
                    self.assertIsNone(state["receipt"]["submittedCount"])
                resumed = Host(Assistant(app.path), draft_executor=receipt, enable_draft=True)
                queried = submit(resumed, "上次结果")
                self.assertIn("仍未确认", queried["detail"])
                self.assertIn("不要重复执行", queried["detail"])
                self.assertNotIn("旧结果 41", queried["detail"])
                self.assertEqual(calls, [1])

    def test_http_one_approved_draft_never_verifies_a_save_during_readback(self):
        text = "虚构记录 A-017"
        private_marker = "file:///fixture/opaque-path.txt"
        for saved in (False, True):
            with self.subTest(saved=saved), TemporaryDirectory() as tmp:
                app = Assistant(Path(tmp) / "test.sqlite3")
                app.record_result("旧结果 41")
                ax = FakeAX()
                original = ax.attr

                def sample_then_observe_change(node, attr):
                    sample = original(node, attr)
                    if saved and (node, attr) == ("one", "AXValue"):
                        ax.values["window", "AXDocument"] = private_marker
                    return sample

                ax.attr = sample_then_observe_change
                with patch.object(editor_draft, "_native", return_value=("TextEdit", NativeTextEdit(ax))) as native:
                    host = Host(app, draft_executor=editor_draft.execute_draft, enable_draft=True, timeline=True)
                    with make_server(host) as server:
                        worker = Thread(target=server.serve_forever, kwargs={"poll_interval": .01}, daemon=True)
                        worker.start()

                        def request(payload=None):
                            c = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=2)
                            try:
                                headers = {"X-Xukong-Key": server.token, "Origin": server.origin,
                                           "Content-Type": "application/json"}
                                c.request("GET" if payload is None else "POST",
                                          "/api/state" if payload is None else "/api/command",
                                          json.dumps(payload) if payload is not None else None, headers)
                                r = c.getresponse()
                                return r.status, json.loads(r.read())
                            finally:
                                c.close()

                        try:
                            code, pending = request({"kind": "text", "text": "在系统编辑器写未保存草稿：" + text})
                            self.assertEqual(code, 200)
                            native.assert_not_called()
                            action = {"kind": "approve", "taskId": pending["reviewTaskId"]}
                            self.assertEqual(request(action)[0], 200)
                            settle(host)
                            code, view = request()
                            self.assertEqual(code, 200)
                            self.assertEqual(request(action)[0], 409)
                            self.assertEqual(request({"kind": "stop", "taskId": action["taskId"]})[0], 409)
                        finally:
                            server.shutdown()
                            worker.join(2)

                    native.assert_called_once_with()
                self.assertEqual(ax.writes, [("one", text)])
                self.assertEqual(ax.value_reads, ["one"])
                self.assertEqual(ax.presses, ["new"])
                self.assertEqual(ax.values["one", "AXValue"], text)
                self.assertEqual(ax.values["root", "AXFocusedUIElement"], "one")
                self.assertTrue(view["receiptCurrent"])
                receipt = view["receipt"]
                self.assertEqual(receipt["submittedCount"], 1)
                self.assertFalse(receipt["stopConfirmed"])
                self.assertNotIn(private_marker, json.dumps(view, ensure_ascii=False))
                reopened = submit(Host(Assistant(app.path)), "上次结果")
                self.assertNotIn("旧结果 41", reopened["detail"])
                self.assertNotIn(private_marker, reopened["detail"])
                if saved:
                    self.assertEqual((view["phase"], receipt["status"], view["taskReview"]["receipt"]),
                                     ("error", "unverified", "unknown"))
                    self.assertNotIn("evidence", receipt)
                    self.assertIn("不会自动重试", view["detail"])
                    self.assertIn("仍未确认", reopened["detail"])
                else:
                    self.assertEqual((view["phase"], receipt["status"], view["taskReview"]["receipt"]),
                                     ("done", "verified", "verified"))
                    self.assertEqual(receipt["evidence"], "native-editor-readback")
                    self.assertIn("已核对编辑器草稿", reopened["detail"])
