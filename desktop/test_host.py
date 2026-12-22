import json
import sqlite3
import threading
import unittest
import urllib.error
import urllib.request
import tempfile
import time
from pathlib import Path
from contextlib import contextmanager
from datetime import datetime, timedelta
from unittest.mock import Mock
from unittest.mock import patch

from desktop.assistant import Assistant, ChatEndpoint
from desktop.assistant.external_text_policy import TextMode
from desktop.host import Host, MockTextFixture, make_server, serve_native

def spin(fn):
    for _ in range(200):
        if fn():
            return
        time.sleep(.01)
    raise AssertionError("timed out")

class HostTest(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.db = Path(t.name)/"state.sqlite3"
        self.assistant = Assistant(self.db)

    def test_help_distinguishes_configured_observation_from_active_capture(self):
        for enabled in (False, True):
            host = Host(self.assistant, timeline=enabled, enable_draft=enabled)
            self.assertTrue(host.command({"kind":"text", "text":"你能做什么"}))
            help_text = host.snapshot()["detail"]
            self.assertEqual("选择窗口" in help_text, enabled)
            self.assertEqual("未保存草稿入口已开启" in help_text, enabled)
            self.assertIsNone(host.task)
            if enabled:
                self.assertEqual(host.timeline.snapshot()["events"], [])

    def test_first_use_help_is_local_read_only_and_mic_stays_off_without_config(self):
        host=Host(self.assistant,lambda *_a,**_k:self.fail("no native execution"))
        first=host.snapshot()
        self.assertIn("你能做什么",first["detail"])
        self.assertFalse(first["voice"]["available"])
        self.assertIn("麦克风未开启",first["voice"]["hint"])
        with patch.object(self.assistant,"handle",side_effect=AssertionError("help is not a chat turn")):
            self.assertTrue(host.command({"kind":"text","text":"你能做什么？"}))
            view=host.snapshot()
            self.assertIn("查看提醒",view["detail"])
            self.assertIn("未配置自由对话模型",view["detail"])
            self.assertIn("真实外部模型未接入",view["detail"])
            self.assertIn("未接入语音播报",view["detail"])
            self.assertIsNone(view["replySource"])
            self.assertIsNone(view["taskId"])
            self.assertIsNone(view["receipt"])
        self.assertTrue(host.command({"kind":"text","text":"你好"}))
        spin(lambda:host.snapshot()["phase"]=="done")
        current=host.snapshot()
        self.assertIn("你能做什么",current["detail"])
        self.assertTrue(host.command({"kind":"voice"}))
        self.assertEqual(host.snapshot(),current)
        self.assertFalse(current["voice"]["active"])
        self.assertIn("直接用文字",current["voice"]["hint"])
        with self.assistant._db() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM recent").fetchone()[0],0)

    def test_legacy_mic_configuration_check_preserves_a_current_receipt_and_pending_stop(self):
        # Complete a first-party synthetic task, then inspect mic configuration.
        fake = Mock(return_value={"status":"verified","result":7,"evidence":"native-calculator-display"})
        host = Host(self.assistant, executor=fake)
        self.assertTrue(host.command({"kind":"text","text":"算 3+4"}))
        self.assertTrue(host.approve(host.snapshot()["taskId"]))
        spin(lambda: host.snapshot()["phase"] == "done")
        confirmed = host.snapshot()
        self.assertTrue(confirmed["receiptCurrent"])
        self.assertEqual(confirmed["receipt"]["status"], "verified")
        self.assertTrue(host.command({"kind":"voice"}))
        self.assertEqual(host.snapshot(), confirmed)
        self.assertFalse(host.command({"kind":"voice", "enabled":True}))

        self.assertTrue(host.command({"kind":"text","text":"算 1+2"}))
        pending = host.snapshot()
        self.assertTrue(host.command({"kind":"voice"}))
        self.assertEqual(host.snapshot(), pending)
        self.assertTrue(host.command({"kind":"stop","taskId":pending["taskId"]}))
        self.assertEqual(host.snapshot()["receipt"]["status"], "not-started")
        self.assertEqual(fake.call_count, 1)  # Only the first, manually approved task.

    def test_legacy_mic_configuration_check_does_not_revoke_or_open_any_voice_session(self):
        host = Host(self.assistant)
        # Verify separation at the actual Host dispatch seam; there is no device.
        dictation = host._dictation_panel = Mock()
        self.assertTrue(host.command({"kind":"voice"}))
        dictation.revoke.assert_not_called()
        voice = host.voice = Mock()
        self.assertFalse(host.command({"kind":"voice"}))
        self.assertFalse(host.command({"kind":"voice", "enabled":True}))
        self.assertEqual(voice.mock_calls, [])
        dictation.revoke.assert_not_called()

    def test_cleared_history_does_not_project_an_inflight_chat_as_completed(self):
        # Use the real Assistant schema and epoch checks with only in-memory rows.
        memory = sqlite3.connect(":memory:", check_same_thread=False)
        self.addCleanup(memory.close)
        with self.assistant._db() as original:
            original.backup(memory)
        db_lock = threading.Lock()

        @contextmanager
        def local_db():
            with db_lock, memory:
                yield memory

        entered, release = threading.Event(), threading.Event()
        normal_text = "普通的合成答复"
        stale_text = "本轮旧答复不得恢复"

        def complete(messages, *, cloud_consent):
            self.assertFalse(cloud_consent)
            if messages[-1]["content"] == "第一条合成问题":
                return normal_text
            entered.set()
            if not release.wait(3):
                raise RuntimeError("合成模型等待超时")
            return stale_text

        model = Mock(cloud=False)
        model.complete.side_effect = complete
        touch_os = Mock(side_effect=AssertionError("chat must not execute a native task"))
        host = Host(self.assistant, touch_os)
        with patch.object(self.assistant, "_db", local_db), patch.object(self.assistant, "local_model", model):
            self.assertTrue(host.command({"kind": "text", "text": "第一条合成问题"}))
            spin(lambda: host.snapshot()["phase"] != "thinking")
            state = host.snapshot()
            self.assertEqual((state["phase"], state["detail"]), ("done", normal_text))
            with local_db() as db:
                self.assertIn(("assistant", normal_text), db.execute("SELECT role, body FROM recent").fetchall())

            self.assertTrue(host.command({"kind": "text", "text": "仍在处理的合成问题"}))
            try:
                self.assertTrue(entered.wait(2))
                self.assertEqual(host.snapshot()["phase"], "thinking")
                # Change the same local profile from another entry while this panel waits.
                self.assertEqual(self.assistant.handle("清除最近对话")["kind"], "forgotten")
            finally:
                release.set()
                spin(lambda: host.snapshot()["phase"] != "thinking")

            state = host.snapshot()
            self.assertEqual(state["phase"], "error")
            self.assertIn("先前的答复已丢弃", state["detail"])
            self.assertNotIn(stale_text, json.dumps(state, ensure_ascii=False))
            self.assertIsNone(state["taskId"])
            self.assertIsNone(state["receipt"])
            self.assertFalse(state["receiptCurrent"])
            with local_db() as db:
                self.assertEqual(db.execute("SELECT role, body FROM recent").fetchall(), [])

            self.assertTrue(host.command({"kind": "text", "text": "你好"}))
            spin(lambda: host.snapshot()["phase"] != "thinking")
            state = host.snapshot()
            self.assertEqual(state["phase"], "done")
            self.assertIn("我在", state["detail"])
            self.assertEqual(model.complete.call_count, 2)
            touch_os.assert_not_called()

    def test_help_changes_with_optional_settings_without_confirming_a_preview(self):
        from desktop.assistant.hermes_text_fixture import HermesTextFixture
        exchange=Mock(side_effect=AssertionError("help cannot send to provider"))
        core=Host(self.assistant,external_mock=HermesTextFixture(exchange))
        core.configure_voice(self.db.parent/"not-loaded-synthetic-voice-config")
        self.assertTrue(core.command({"kind":"text","text":"功能说明"}))
        s=core.snapshot()
        self.assertFalse(s["voice"]["active"])
        self.assertIn("才会尝试打开麦克风",s["detail"])
        self.assertIn("Hermes 文字会话替身",s["detail"])
        self.assertIn("不会连接真实外部模型",s["detail"])
        self.assertTrue(core.command({"kind":"external_request","text":"合成的待确认内容"}))
        pending=core.snapshot()["externalApproval"]
        self.assertFalse(core.command({"kind":"text","text":"我能做什么"}))
        self.assertEqual(core.snapshot()["externalApproval"],pending)
        self.assertTrue(core.command({"kind":"external_decline","requestId":pending["requestId"]}))
        self.assertTrue(core.command({"kind":"text","text":"我能做什么"}))
        exchange.assert_not_called()

    def test_macos_menu_presence_bit_is_read_only_and_never_materializes_reminder_rows(self):
        from desktop.native.macos_overlay import InAppReminderHint, reminder_menu_state
        from sqlite3 import OperationalError

        past=datetime.now().astimezone()-timedelta(minutes=10)
        entry=self.assistant.handle("五分钟后提醒我合成测试正文",now=past)
        host=Host(self.assistant,lambda:None)
        with patch.object(self.assistant,"due",side_effect=AssertionError("should not fetch rows or bodies")):
            self.assertIs(host.has_due_reminder(),True)
            now,jobs=[1.0],[]
            hint=InAppReminderHint(host.has_due_reminder,clock=lambda:now[0],start=jobs.append)
            self.assertIsNone(hint.poll())
            jobs.pop()()
            self.assertEqual(reminder_menu_state(False,hint.poll(),False),
                             ("◉ 虚空叩问 · 到点提醒","到点提醒（界面暂不可用）",False))
        restarted=Host(Assistant(self.db),lambda:None)
        self.assertIs(restarted.has_due_reminder(),True)
        self.assertEqual(restarted.snapshot()["reminder"]["id"],entry["id"])
        self.assertTrue(restarted.command({"kind":"ack_reminder","reminderId":entry["id"],"displayedAt":entry["at"]}))
        self.assertIs(restarted.has_due_reminder(),False)
        self.db.unlink()  # this is only the temporary QA DB created above
        with self.assertRaises(OperationalError):
            restarted.has_due_reminder()
        self.assertFalse(self.db.exists())

    def test_native_background_notice_never_acknowledges_sqlite_queue(self):
        from desktop.native.reminder_tray import ReminderTray

        past = datetime.now().astimezone() - timedelta(minutes=10)
        first = self.assistant.handle("五分钟后提醒我测试内容甲", now=past)["id"]
        second = self.assistant.handle("五分钟后提醒我测试内容乙", now=past)["id"]
        future = self.assistant.handle("五分钟后提醒我将来事项")
        tray = Mock()
        worker = ReminderTray(tray, lambda: True)
        host = Host(self.assistant, lambda: None)
        self.assertNotIn("dueReminderOccurrences", host.snapshot())
        self.assertFalse(host.command({"kind":"ack_reminder", "reminderId":future["id"], "displayedAt":future["at"]}))
        worker.poll(host.snapshot(native=True)["dueReminderOccurrences"], now=0)
        tray.showMessage.assert_called_once_with("虚空叩问", "有到点提醒，点击打开虚空叩问查看。")
        restarted = Host(Assistant(self.db), lambda: None)
        self.assertEqual(tuple(rid for rid, _ in restarted.snapshot(native=True)["dueReminderOccurrences"]),
                         (first, second))
        self.assertTrue(restarted.command({"kind":"ack_reminder", "reminderId":first,
                                            "displayedAt":restarted.snapshot()["reminder"]["at"]}))
        self.assertEqual(restarted.snapshot()["reminder"]["id"], second)
        self.assertIn("将来事项", self.assistant.handle("查看提醒")["text"])

    def test_snoozed_reminder_notifies_at_new_time_without_replaying_old_occurrence(self):
        from desktop.native.reminder_tray import ReminderTray
        from desktop.assistant.test_host_reminder_dedup import NOW, DUE_AT

        entry = self.assistant.handle("明早九点提醒我核对星图", now=NOW)
        clock = [DUE_AT]
        tray = Mock()
        worker = ReminderTray(tray, lambda: True)
        host = Host(self.assistant, lambda: None)
        field = "dueReminderOccurrences"
        with patch("desktop.assistant.session._now", side_effect=lambda now: now or clock[0]):
            old = host.snapshot(native=True)[field]
            self.assertEqual(old, ((entry["id"], int(DUE_AT.timestamp())),))
            self.assertNotIn(field, host.snapshot())
            worker.poll(old, now=0)
            self.assertEqual(tray.showMessage.call_count, 1)
            receipt = host.snooze_displayed_reminder(
                {"kind": "snooze_due_reminder", "reminderId": old[0][0], "displayedAt": old[0][1]}
            )
            self.assertIsNotNone(receipt)
            clock[0] = DUE_AT + timedelta(seconds=299)
            self.assertEqual(host.snapshot(native=True)[field], ())
            worker.poll((), now=299)
            worker.poll(old, now=300)
            self.assertEqual(tray.showMessage.call_count, 1)
            clock[0] += timedelta(seconds=1)
            new = host.snapshot(native=True)[field]
            self.assertEqual(new, ((entry["id"], receipt["at"]),))
            worker.poll(new, now=301)
            worker.poll(new + old, now=309)
            self.assertEqual(tray.showMessage.call_count, 2)
            self.assertEqual(tray.showMessage.call_args.args,
                             ("虚空叩问", "有到点提醒，点击打开虚空叩问查看。"))
            self.assertEqual(host.snapshot()["reminder"]["id"], entry["id"])
            old_ack = {"kind":"ack_reminder","reminderId":entry["id"],"displayedAt":old[0][1]}
            new_ack = {**old_ack, "displayedAt":new[0][1]}
            for payload in (old_ack, {"kind":"ack_reminder","reminderId":entry["id"]},
                            {**new_ack,"displayedAt":True}, {**new_ack,"displayedAt":1<<54},
                            {**new_ack,"extra":True}):
                self.assertFalse(host.command(payload))
                self.assertEqual(host.snapshot()["reminder"]["at"], new[0][1])
            self.assertTrue(host.command(new_ack))
            self.assertFalse(host.command(new_ack))
            self.assertIsNone(host.snapshot()["reminder"])

    def test_approval_required_and_results_from_driver_only(self):
        calls = []
        def driver(*args, **kw):
            calls.append(args)
            return {"status":"verified","result":888,"evidence":"native-calculator-display"}
        host = Host(self.assistant, driver)
        self.assertTrue(host.command({"kind":"text","text":"打开计算器，算 37×24"}))
        tid = host.snapshot()["taskId"]
        self.assertFalse(host.approve("stale"))
        self.assertEqual(calls,[])
        self.assertTrue(host.approve(tid))
        spin(lambda: host.snapshot()["phase"] == "done")
        self.assertEqual(calls,[(37,"*",24)])
        self.assertFalse(host.approve(tid))
        self.assertIn("888", Assistant(self.db).handle("上次结果")["text"])

    def test_calculator_cleanup_failure_keeps_attempt_count_and_no_verified_result(self):
        from desktop.execution import calculator
        from desktop.execution.test_calculator import Keys

        for stopped in (False, True):
            with self.subTest(stopped=stopped):
                entered, release = threading.Event(), threading.Event()
                class FakeDevice(Keys):
                    def close(self):
                        self.events.append("release")
                        entered.set()
                        if not release.wait(2):
                            raise RuntimeError("fixture timeout")
                        raise RuntimeError("fixture diagnostic - do not display")
                driver=FakeDevice()
                def execute(a,b,c,*,approved,cancelled,on_event):
                    return calculator._run(a,b,c,approved,cancelled,on_event,lambda:driver)
                host=Host(self.assistant,executor=execute,timeline=True)
                self.assertTrue(host.command({"kind":"text","text":"算 7+8"}))
                tid=host.snapshot()["taskId"]
                self.assertTrue(host.command({"kind":"approve","taskId":tid}))
                try:
                    self.assertTrue(entered.wait(1))
                    if stopped:
                        self.assertTrue(host.command({"kind":"stop","taskId":tid}))
                        self.assertEqual(host.snapshot()["phase"],"stopping")
                    self.assertIsNone(host.snapshot()["receipt"])
                finally:
                    release.set()
                spin(lambda:host.snapshot()["taskId"] is None)
                view=host.snapshot()
                result=view["receipt"]
                self.assertEqual((view["phase"],result["status"]),("error","unverified"))
                self.assertEqual(result["attemptedKeyCount"],5)
                self.assertEqual(result["submittedCount"],5)
                self.assertIs(result["stopRequested"],stopped)
                self.assertIs(result["stopConfirmed"],False)
                self.assertIs(result["releaseConfirmed"],False)
                self.assertIs(result["displayMatchedBeforeRelease"],True)
                self.assertNotIn("result",result)
                self.assertNotIn("evidence",result)
                self.assertIn("尝试提交 5 次按键",view["detail"])
                self.assertIn("接口释放未确认",view["detail"])
                self.assertNotIn("fixture diagnostic",view["detail"])
                self.assertEqual(driver.events,["open","clear","7","+","8","=","release"])
                self.assertFalse(host.command({"kind":"approve","taskId":tid}))

    def test_denial_has_no_effect(self):
        host = Host(self.assistant, lambda *_a, **_kw: self.fail())
        host.command({"kind":"text","text":"算1+2"})
        self.assertTrue(host.stop(host.snapshot()["taskId"], deny=True))
        self.assertIsNone(host.snapshot()["taskId"])
        self.assertEqual(host.snapshot()["phase"],"paused")

    def test_await_stop_ack(self):
        entered, exit_now = threading.Event(), threading.Event()
        def driver(*_a, **kw):
            entered.set()
            self.assertTrue(exit_now.wait(3))
            self.assertTrue(kw["cancelled"]())
            return {"status":"stopped"}
        host = Host(self.assistant, driver)
        host.command({"kind":"text","text":"算1+2"})
        tid = host.snapshot()["taskId"]
        host.approve(tid)
        self.assertTrue(entered.wait(2))
        self.assertTrue(host.stop(tid))
        self.assertEqual(host.snapshot()["phase"],"stopping")
        self.assertFalse(host.command({"kind":"text","text":"算1+3"}))
        exit_now.set()
        spin(lambda: host.snapshot()["phase"] == "paused")

    def test_native_target_is_scoped_separate_and_clears_on_stop(self):
        entered, leaving = threading.Event(), threading.Event()
        def driver(*_a, **kw):
            try:
                emit = kw["on_event"]
                emit({"stage":"target","control":"1","screen_x":-120.5,"screen_y":221.0,"space":"windows-uia-screen"})
                entered.set()
                leaving.wait(3)
                emit({"stage":"invoked","control":"1"})
                return {"status":"stopped"}
            finally:
                entered.set()
        host = Host(self.assistant, driver)
        host.command({"kind":"text","text":"算1+2"})
        tid = host.snapshot()["taskId"]
        host.approve(tid)
        try:
            self.assertTrue(entered.wait(2))
            self.assertEqual(host.pointer()["screen_x"], -120.5)
            self.assertEqual(host.pointer()["taskId"], tid)
            self.assertNotIn("screen_x", host.snapshot())
            self.assertTrue(host.stop_current())
            self.assertEqual(host.snapshot()["phase"], "stopping")
            self.assertIsNone(host.pointer())
        finally:
            leaving.set()
        spin(lambda: host.snapshot()["phase"] == "paused")
        receipt = host.snapshot()["receipt"]
        self.assertEqual((receipt["taskId"], receipt["status"]), (tid, "stopped"))
        self.assertTrue(receipt["stopRequested"])
        self.assertTrue(receipt["stopConfirmed"])

    def test_close_revokes_unstarted_task_and_stops_admission(self):
        host = Host(self.assistant, lambda *_a, **_kw: self.fail())
        host.command({"kind":"text","text":"算1+2"})
        tid = host.snapshot()["taskId"]
        self.assertIsNone(host.begin_shutdown())
        self.assertFalse(host.approve(tid))
        self.assertFalse(host.command({"kind":"text","text":"算3+4"}))
        self.assertEqual(host.snapshot()["receipt"], {"taskId": tid,"status":"not-started"})

    def test_unbacked_verified_is_unverified(self):
        host = Host(self.assistant, lambda *_a, **_kw: {"status":"verified","result":888})
        host.command({"kind":"text","text":"算37×24"})
        host.approve(host.snapshot()["taskId"])
        spin(lambda: host.snapshot()["phase"] == "error")
        self.assertEqual(host.snapshot()["receipt"]["status"],"unverified")
        self.assertNotIn("888",self.assistant.handle("上次结果")["text"])

    def test_editor_scope_approval_and_receipt_do_not_store_draft(self):
        text = "合成草稿： 明天核对日程 🎯  " + chr(10)
        calls = []
        def editor(arg, **kw):
            calls.append(arg)
            return {"status":"verified","evidence":"native-editor-readback","app":"Notepad",
                    "sent":True, "openSubmitted":True, "launched":True, "stopRequested":False, "stopConfirmed":False,
                    "length":len(arg.encode("utf-16-le"))//2,"submittedCount":1,"freshEmptyVerified":True}
        h = Host(self.assistant, lambda *a, **k:self.fail("routed to calculator"), draft_executor=editor,enable_draft=True)
        self.assertTrue(h.command({"kind":"text","text":"在系统编辑器写未保存草稿："+text}))
        q = h.snapshot()
        self.assertEqual(q["phase"], "awaiting_approval")
        self.assertIn(text, q["detail"])
        self.assertIn("恢复数据",q["detail"])
        self.assertFalse(h.approve("stale"))
        self.assertEqual(calls,[])
        self.assertTrue(h.approve(q["taskId"]))
        spin(lambda:h.snapshot()["phase"]=="done")
        self.assertEqual(calls,[text])
        receipt=h.snapshot()["receipt"]
        self.assertEqual((receipt["status"],receipt["taskKind"]),("verified","editor_draft"))
        self.assertEqual(receipt["evidence"],"native-editor-readback")
        self.assertNotIn("合成草稿",str(h.snapshot()))
        self.assertNotIn("合成草稿",self.db.read_bytes().decode(errors="ignore"))

    def test_editor_opt_in_required(self):
        h = Host(self.assistant, draft_executor=lambda *a,**k:self.fail("not opted in"))
        self.assertTrue(h.command({"kind":"text","text":"在系统编辑器写未保存草稿：你好"}))
        self.assertEqual(h.snapshot()["phase"],"error")
        self.assertIsNone(h.snapshot()["taskId"])
        self.assertIn("未启用",h.snapshot()["detail"])

    def test_editor_decline_and_unverified_write(self):
        calls=[]
        def edit(text, **kw):
            calls.append(text)
            return {"status":"verified","app":"TextEdit","length":len(text),"submittedCount":1}
        h=Host(self.assistant,draft_executor=edit,enable_draft=True)
        h.command({"kind":"text","text":"在系统编辑器写未保存草稿：你好"})
        self.assertTrue(h.stop(h.snapshot()["taskId"],deny=True))
        self.assertEqual(calls,[])
        self.assertNotIn("你好",str(h.snapshot()))
        h.command({"kind":"text","text":"在系统编辑器写未保存草稿：你好"})
        self.assertTrue(h.approve(h.snapshot()["taskId"]))
        spin(lambda:h.snapshot()["phase"]=="error")
        self.assertEqual(h.snapshot()["receipt"]["status"],"unverified")

    def test_unverified_result_not_recorded(self):
        host = Host(self.assistant, lambda *_a, **_kw: {"status":"unverified","result":888})
        host.command({"kind":"text","text":"算37×24"})
        host.approve(host.snapshot()["taskId"])
        spin(lambda: host.snapshot()["phase"] == "error")
        self.assertNotIn("888",self.assistant.handle("上次结果")["text"])

    def test_native_runner_uses_current_state_and_holds_for_stop_receipt(self):
        stage = threading.Event()
        def driver(*_a, **kw):
            stage.set()
            spin(kw["cancelled"])
            return {"status":"stopped", "submitted":["clear"]}
        host = Host(self.assistant, driver)
        def gui(server):
            self.assertIs(server.core, host)
            req = urllib.request.Request(server.origin+"/api/state", headers={"X-Xukong-Key":server.token})
            with urllib.request.urlopen(req, timeout=2) as r:
                self.assertEqual(json.load(r)["phase"],"idle")
            host.command({"kind":"text","text":"算1+1"})
            self.assertTrue(host.approve(host.snapshot()["taskId"]))
            self.assertTrue(stage.wait(2))
            return 7
        with make_server(host) as server:
            self.assertEqual(serve_native(server,gui),7)
        s=host.snapshot()
        self.assertEqual(s["phase"], "paused")
        self.assertTrue(s["receipt"]["stopConfirmed"])

    def test_loopback_access_gate(self):
        host = Host(self.assistant)
        s = make_server(host)
        self.addCleanup(s.server_close)
        th = threading.Thread(target=s.serve_forever, daemon=True)
        th.start()
        self.addCleanup(s.shutdown)
        def http(path, kind=None, origin=None, key=None, host_header=None):
            h = {}
            if key:
                h["X-Xukong-Key"] = key
            if origin:
                h["Origin"] = origin
            if host_header:
                h["Host"] = host_header
            if kind is not None:
                h["Content-Type"] = "application/json"
            req=urllib.request.Request(s.origin+path,headers=h,data=json.dumps(kind).encode() if kind is not None else None)
            try:
                with urllib.request.urlopen(req,timeout=3) as r: return r.status
            except urllib.error.HTTPError as e: return e.code
        self.assertEqual(http("/"), 200)
        self.assertEqual(http("/api/state"),404)
        self.assertEqual(http("/api/state",key=s.token,host_header="test.invalid"),404)
        self.assertEqual(http("/api/state",key=s.token),200)
        c={"kind":"text","text":"算1+2"}
        self.assertEqual(http("/api/command",c,origin="https://test.invalid",key=s.token),404)
        self.assertEqual(http("/api/command",c,origin=s.origin,key=s.token),200)
        self.assertEqual(host.snapshot()["phase"],"awaiting_approval")


class ExternalMockTest(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.assistant=Assistant(Path(t.name)/"state.sqlite3")
        self.assistant.handle("记住：私有合成哨兵")
        self.assistant.record_result("已核对合成哨兵")
        self.model=Mock()
        self.host=Host(self.assistant, executor=Mock(), draft_executor=Mock(),
                       external_mock=MockTextFixture(self.model.complete), enable_draft=True)
        self.addCleanup(self.host.begin_shutdown)

    def stage(self,text="这次模拟文字"):
        self.assertTrue(self.host.command({"kind":"external_request","text":text}))
        s=self.host.snapshot()
        self.assertEqual(s["phase"],"awaiting_approval")
        self.assertIsNone(s["taskId"])
        self.assertEqual(s["externalApproval"]["text"],text.strip())
        self.assertEqual(s["externalApproval"]["destination"],"本机模拟服务")
        return s["externalApproval"]["requestId"]

    def send(self,kind,rid):
        return self.host.command({"kind":kind,"requestId":rid})

    def test_no_implicit_external_and_unavailable_fail_closed(self):
        default=Host(self.assistant)
        self.assertFalse(default.snapshot()["externalAvailable"])
        self.assertFalse(default.command({"kind":"external_request","text":"这条不发"}))
        self.assertIsNone(default.snapshot()["externalApproval"])
        self.assertTrue(self.host.command({"kind":"text","text":"普通聊天仍不是外发授权"}))
        spin(lambda:self.host.snapshot()["phase"]=="error")
        self.model.complete.assert_not_called()
        self.assertIsNone(self.host.snapshot()["replySource"])

    def test_arbitrary_injection_and_bound_live_endpoint_are_refused(self):
        endpoint=ChatEndpoint("https://fixture-not-to-be-contacted.invalid/v1/chat/completions",
                              "not-used",cloud=True)
        looks_like_endpoint=Mock()
        for candidate in (endpoint, looks_like_endpoint):
            h=Host(self.assistant,external_mock=candidate)
            self.assertFalse(h.snapshot()["externalAvailable"])
            self.assertFalse(h.command({"kind":"external_request","text":"不能发送"}))
        looks_like_endpoint.complete.assert_not_called()
        with self.assertRaises(TypeError):
            MockTextFixture(endpoint.complete)

    def test_host_fails_closed_if_gate_is_not_mock(self):
        self.host._external_consent.configure(TextMode.EXTERNAL_TEXT,"openai_text")
        live_preview=self.host._external_consent.prepare("绝不能投影到模拟界面")
        self.assertIsNotNone(live_preview)
        state=self.host.snapshot()
        self.assertFalse(state["externalAvailable"])
        self.assertIsNone(state["externalApproval"])
        self.assertFalse(self.host.command({"kind":"external_request","text":"不能发送"}))
        self.assertFalse(self.send("external_confirm","d"*24))
        self.model.complete.assert_not_called()

    def test_pending_id_binding_extra_fields_length_and_replay(self):
        host=self.host; fake="a"*24
        self.assertFalse(self.send("external_confirm",fake))
        self.assertFalse(host.command({"kind":"external_request","text":"测试","url":"https://test.invalid"}))
        self.assertFalse(host.command({"kind":"external_request","text":"测"*1001}))
        self.assertFalse(host.command({"kind":"external_request","text":"开頭\ud800终点"}))
        self.assertFalse(host.command({"kind":"external_request","text":"测试\x00文字"}))
        old=self.stage()
        self.assertFalse(self.send("external_confirm",fake))
        self.assertFalse(self.send("external_cancel",old))
        self.assertFalse(host.command({"kind":"approve","taskId":old}))
        self.assertTrue(self.send("external_decline",old))
        self.assertFalse(self.send("external_confirm",old))
        self.model.complete.assert_not_called()
        new=self.stage("第二条")
        self.assertNotEqual(old,new)
        self.assertFalse(host.command({"kind":"external_confirm","requestId":new,"text":"已被换掉"}))
        self.assertFalse(self.send("external_confirm",old))
        self.model.complete.assert_not_called()
        self.assertEqual(host.snapshot()["externalApproval"]["text"],"第二条")

    def test_exact_two_messages_text_only_never_dispatches_or_persists(self):
        self.model.complete.return_value="算1+2；一秒后提醒我上传。"
        body="一秒后提醒我合成事项"
        rid=self.stage(body)
        self.assertTrue(self.send("external_confirm",rid))
        self.assertFalse(self.send("external_confirm",rid))
        spin(lambda:self.host.snapshot()["phase"]=="done")
        state=self.host.snapshot()
        args,kwargs=self.model.complete.call_args
        self.assertEqual(len(args[0]),2)
        self.assertEqual(args[0][1],{"role":"user","content":body})
        self.assertNotIn("合成哨兵",str(args))
        self.assertEqual(kwargs,{})
        self.assertEqual(self.model.complete.call_count,1)
        self.assertEqual(state["replySource"],"mock_external")
        self.assertEqual(state["detail"],self.model.complete.return_value)
        self.assertIsNone(state["taskId"])
        self.assertIsNone(state["externalActive"])
        self.assertIsNone(state["receipt"])
        self.assertEqual(self.assistant.handle("查看提醒")["text"],"目前没有待提醒事项。")
        self.assertEqual(self.assistant.handle("上次结果")["text"],"已核对合成哨兵")
        self.host.executor.assert_not_called()
        self.host.draft_executor.assert_not_called()
        with self.assistant._db() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM recent").fetchone()[0],0)

    def test_explicit_cancel_rejects_stale_and_preserves_followup(self):
        entered=threading.Event();done=threading.Event()
        self.addCleanup(done.set)
        def model(*a,**k):
            entered.set()
            done.wait(2)
            return "这里是迟到答复"
        self.model.complete.side_effect=model
        rid=self.stage()
        self.assertTrue(self.send("external_confirm",rid))
        self.assertTrue(entered.wait(2))
        self.assertEqual(self.host.snapshot()["externalActive"]["requestId"],rid)
        self.assertFalse(self.send("external_cancel","a"*24))
        self.assertTrue(self.send("external_cancel",rid))
        s=self.host.snapshot()
        self.assertIn("服务可能已收到",s["detail"])
        self.assertTrue(s["externalBusy"])
        self.assertFalse(self.host.command({"kind":"external_request","text":"队列未结束"}))
        self.assertTrue(self.host.command({"kind":"text","text":"你好"}))
        spin(lambda:self.host.snapshot()["phase"]=="done")
        known=self.host.snapshot()["detail"]
        done.set()
        spin(lambda:not self.host.snapshot()["externalBusy"])
        self.assertEqual(self.host.snapshot()["detail"],known)
        self.assertIsNone(self.host.snapshot()["replySource"])
        self.model.complete.assert_called_once()

    def test_timeout_response_is_ignored_without_retry(self):
        finish=threading.Event()
        self.addCleanup(finish.set)
        def release(*a,**k):
            finish.wait(2)
            return "迟到的模拟答复"
        self.model.complete.side_effect=release
        rid=self.stage()
        with patch("desktop.host.EXTERNAL_MOCK_BUDGET_S",.03):
            self.assertTrue(self.send("external_confirm",rid))
        spin(lambda:self.host.snapshot()["phase"]=="error")
        self.assertIn("超时",self.host.snapshot()["detail"])
        self.assertTrue(self.host.snapshot()["externalBusy"])
        finish.set()
        spin(lambda:not self.host.snapshot()["externalBusy"])
        self.assertIn("超时",self.host.snapshot()["detail"])
        self.assertIsNone(self.host.snapshot()["replySource"])
        self.model.complete.assert_called_once()

    def test_exception_and_non_text_response_fail_closed(self):
        for problem in (RuntimeError("秘密错误"), {"tool_calls":[]}, "开始\u202e隐藏", "  ", "测"*4001):
            self.model.complete.side_effect = problem if isinstance(problem,Exception) else None
            self.model.complete.return_value = problem
            rid=self.stage()
            self.assertTrue(self.send("external_confirm",rid))
            spin(lambda:self.host.snapshot()["phase"]=="error")
            self.assertIn("未切换服务",self.host.snapshot()["detail"])
            self.assertNotIn("秘密",self.host.snapshot()["detail"])
            self.assertIsNone(self.host.snapshot()["replySource"])
        self.assertEqual(self.model.complete.call_count,5)
        self.host.executor.assert_not_called()

    def test_same_loopback_host_command_route_requires_origin_and_id(self):
        self.model.complete.return_value = "合成模拟接口答复"
        with make_server(self.host) as server:
            thread=threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            try:
                def post(body,origin):
                    req=urllib.request.Request(server.origin+"/api/command",
                        data=json.dumps(body).encode(),
                        headers={"X-Xukong-Key":server.token,"Origin":origin,"Content-Type":"application/json"})
                    try:
                        with urllib.request.urlopen(req,timeout=2) as rsp:
                            return rsp.status
                    except urllib.error.HTTPError as e:
                        with e:
                            return e.code
                staged={"kind":"external_request","text":"合成测试"}
                self.assertEqual(post(staged,"https://fixture.invalid"),404)
                self.assertIsNone(self.host.snapshot()["externalApproval"])
                self.assertEqual(post(staged,server.origin),200)
                rid=self.host.snapshot()["externalApproval"]["requestId"]
                self.assertEqual(post({"kind":"external_confirm","requestId":"a"*24},server.origin),409)
                self.model.complete.assert_not_called()
                self.assertEqual(post({"kind":"external_confirm","requestId":rid},server.origin),200)
                spin(lambda:self.host.snapshot()["phase"]=="done")
                req=urllib.request.Request(server.origin+"/api/state",headers={"X-Xukong-Key":server.token})
                with urllib.request.urlopen(req,timeout=2) as rsp:
                    state=json.load(rsp)
                self.assertEqual(state["replySource"],"mock_external")
                self.assertEqual(state["detail"],"合成模拟接口答复")
                self.assertIsNone(state["receipt"])
                self.assertEqual(post({"kind":"external_confirm","requestId":rid},server.origin),409)
                self.model.complete.assert_called_once()
            finally:
                server.shutdown()
                thread.join(timeout=2)

    def test_native_stop_and_shutdown_never_auto_confirm(self):
        first=self.stage()
        self.assertTrue(self.host.stop_current())
        self.assertEqual(self.host.snapshot()["phase"],"paused")
        self.assertFalse(self.send("external_confirm",first))
        second=self.stage()
        self.host.begin_shutdown()
        self.assertFalse(self.host.snapshot()["externalAvailable"])
        self.assertIsNone(self.host.snapshot()["externalApproval"])
        self.assertFalse(self.send("external_confirm",second))
        self.model.complete.assert_not_called()


if __name__ == "__main__":
    unittest.main()
