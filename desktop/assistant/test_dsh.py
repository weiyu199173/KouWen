"""Pet API -> real Node SDK -> loopback Messages. No external service."""
import io
import json
import os


import subprocess
import sys
import time
import unittest
from contextlib import closing, redirect_stderr
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
from unittest.mock import patch

from desktop.assistant import Assistant
from desktop.assistant.dsh import DshGateway
from desktop.host import Host, main, make_server

SDK = Path(__file__).resolve().parents[2] / "packages/xk-agent/node_modules/@deepseek-ai/dsh"


class Messages(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_POST(self):
        raw = self.rfile.read(int(self.headers["Content-Length"]))
        if self.path.endswith("/files"):
            self.send_error(404)
            return
        body = json.loads(raw)
        self.server.calls.append(body)
        if self.server.hold:
            self.server.pending.set()
            self.server.release.wait(12)
        answer = getattr(self.server, "answer", lambda _: "合成回复甲")(body)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        try:
            for event in [
                dict(type="message_start", message=dict(id="msg_test", model="deepseek-flash",
                     usage=dict(input_tokens=3, output_tokens=0))),
                dict(type="content_block_start", index=0, content_block=dict(type="text", text="")),
                dict(type="content_block_delta", index=0, delta=dict(type="text_delta", text=answer)),
                dict(type="content_block_stop", index=0),
                dict(type="message_delta", delta=dict(stop_reason="end_turn"), usage=dict(output_tokens=3)),
                dict(type="message_stop"),
            ]:
                self.wfile.write(f"event: {event['type']}\ndata: {json.dumps(event)}\n\n".encode())
        except OSError:
            pass


class HeldLocalReply:
    """Hold synthetic replies at Host's DSH interface, without a provider."""
    def __init__(self):
        self.admitted = {goal: Event() for goal in ("甲", "乙")}
        self.release = {goal: Event() for goal in self.admitted}

    def ask(self, owner, request_id, goal, admit, **scope):
        if not admit():
            raise RuntimeError("withdrawn before send")
        self.admitted[goal].set()
        if not self.release[goal].wait(5):
            raise RuntimeError("fixture deadline")
        return "合成回复 " + goal

    def reset(self):
        # Model completion can still arrive after local cancellation.
        pass

_HISTORY_WORKER = """
import json
from pathlib import Path
import sys
import time

root = Path(sys.argv[1])
history = []
for line in sys.stdin:
    request = json.loads(line)
    history.append(request["goal"])
    if request["goal"] == "等待旧档案":
        (root / "worker-received").touch()
        deadline = time.monotonic() + 6
        while not (root / "worker-release").exists() and time.monotonic() < deadline:
            time.sleep(.01)
    print(json.dumps(dict({k:request[k] for k in ("id","taskId","revision") if k in request}, kind="suggestion", text=" / ".join(history))), flush=True)
"""


class HistoryWorkerGateway(DshGateway):
    """Use real local stdio and a test-only history worker with no provider."""
    def __init__(self, root):
        super().__init__("offline-fixture")
        self.root = root
        self.workers = []

    def _start(self):
        child = subprocess.Popen(
            [sys.executable, "-I", "-u", "-c", _HISTORY_WORKER, str(self.root)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        )
        self.workers.append(child)
        return child

# Test only: exercise the real Host and gateway at their stdio boundary, with
# a local child whose exit can be ordered precisely. No DSH or provider call.
_EXITING_WORKER = """
import json
import sys

for line in sys.stdin:
    turn = json.loads(line)
    if turn["goal"] == "在途退出":
        sys.exit(7)
    print(json.dumps(dict({k:turn[k] for k in ("id","taskId","revision") if k in turn}, kind="suggestion", text=turn["goal"])), flush=True)
    if turn["goal"] == "回复后退出":
        break
"""


class ExitingWorkerGateway(DshGateway):
    def __init__(self):
        super().__init__("offline-fixture")
        self.workers = []

    def _start(self):
        proc = subprocess.Popen([sys.executable, "-I", "-u", "-c", _EXITING_WORKER],
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.workers.append(proc)
        return proc


class PetDSH(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.profile = Assistant(self.root / "first.sqlite")

    def test_off_and_exclusive(self):
        host = Host(self.profile)
        self.assertTrue(host.command(dict(kind="text", text="DSH 问题")))
        self.assertEqual(host.snapshot()["phase"], "error")
        with self.assertRaises(ValueError):
            Host(self.profile, hermes=object(), dsh=object())
        with self.assertRaises(ValueError):
            DshGateway("not-a-fixture", fixture_port=1234)

    def serve(self, server):
        self.enterContext(server)
        Thread(target=server.serve_forever, args=(.01,), daemon=True).start()
        self.addCleanup(server.shutdown)
        return server

    def request(self, **command):
        s = self.pet
        with closing(HTTPConnection("127.0.0.1", s.server_port, timeout=3)) as client:
            headers = {"Origin": s.origin, "X-Xukong-Key": s.token, "Content-Type": "application/json"}
            if command:
                client.request("POST", "/api/command", json.dumps(command), headers)
            else:
                client.request("GET", "/api/state", headers=headers)
            response = client.getresponse()
            self.assertEqual(response.status, 200)
            return json.load(response)

    def finish(self):
        until = time.monotonic() + 15
        while time.monotonic() < until:
            state = self.request()
            if not state.get("replyRefreshPending") and state["phase"] not in ("thinking", "stopping"):
                return state
            time.sleep(.03)
        self.fail("DSH did not settle")

    def test_unconfigured_source_launch_still_uses_path(self):
        with (patch("desktop.assistant.dsh.shutil.which", return_value="/fixture/source-node") as lookup,
              patch("desktop.assistant.dsh.subprocess.Popen") as spawn):
            self.assertIs(DshGateway("offline-fixture")._start(), spawn.return_value)
            self.assertEqual(spawn.call_args.args[0][0], "/fixture/source-node")
            lookup.assert_called_once_with("node")

    def make_agent_fixture(self, directory):
        agent = directory / "packages" / "xk-agent"
        names = ("@deepseek-ai/dsh", "@deepseek-ai/dsh-sdk-client")
        agent.mkdir(parents=True)
        (agent / "package.json").write_text(json.dumps(
            {"dependencies": dict.fromkeys(names, "0.3.0-rc.4")}), encoding="utf-8")
        for name in names:
            module = agent / "node_modules" / name / "package.json"
            module.parent.mkdir(parents=True)
            module.write_text(json.dumps({"name": name, "version": "0.3.0-rc.4"}), encoding="utf-8")
        (agent / "desktop.patch.yml").write_text("[]\n", encoding="utf-8")
        # Real subprocess and stdio, with a test-only worker that never uses the network.
        (agent / "pet.ts").write_text(
            'import json, sys\n'
            'for line in sys.stdin:\n'
            '    r = json.loads(line)\n'
            '    print(json.dumps(dict({k:r[k] for k in ("id","taskId","revision") if k in r}, kind="suggestion", text=r["goal"])), flush=True)\n',
            encoding="utf-8")
        return agent

    @unittest.skipUnless(os.name == "posix", "fixture uses a symlink to the local test interpreter")
    def test_explicit_runtime_relocates_without_path_node(self):
        first = self.root / "first layout"
        self.make_agent_fixture(first)
        node = first / "runtime" / "bin" / "node"
        node.parent.mkdir(parents=True)
        node.symlink_to(sys.executable)
        second = self.root / "迁移 layout"
        for i, layout in enumerate((first, second)):
            with self.subTest(layout=i):
                if layout == second:
                    first.rename(second)
                agent = layout / "packages" / "xk-agent"
                with (patch("desktop.assistant.dsh._AGENT_PACKAGE", agent, create=True),
                      patch.dict(os.environ, {"PATH": str(self.root / "without-node")}),
                      patch("desktop.assistant.dsh.shutil.which") as path_lookup):
                    gateway = DshGateway("offline-fixture", runtime_root=str(layout / "runtime"))
                    host = Host(self.profile, dsh=gateway)
                    self.pet = self.serve(make_server(host))
                    self.addCleanup(host.begin_shutdown)
                    self.request(kind="text", text="DSH detached fixture")
                    result = self.finish()
                    self.assertEqual(result["replySource"], "dsh_text_reply", result["detail"])
                    self.assertIn("detached fixture", result["detail"])
                    self.assertFalse(result["receiptCurrent"])
                    path_lookup.assert_not_called()
                    worker = gateway._process
                    gateway.reset()
                    self.assertEqual(worker.wait(timeout=5), 0)

    @unittest.skipUnless(os.name == "posix", "fixture uses POSIX execute permissions")
    def test_explicit_runtime_refuses_nonexecutable_and_mismatched_sdk(self):
        agent = self.make_agent_fixture(self.root)
        root = self.root / "runtime"
        node = root / "bin" / "node"
        node.parent.mkdir(parents=True)
        node.write_text("not an executable\n", encoding="utf-8")
        with (patch("desktop.assistant.dsh._AGENT_PACKAGE", agent, create=True),
              patch("desktop.assistant.dsh.shutil.which") as path_lookup,
              patch("desktop.assistant.dsh.subprocess.Popen") as spawn):
            with self.assertRaisesRegex(ValueError, "绝对路径"):
                DshGateway("offline-fixture", runtime_root="relative")
            with self.assertRaisesRegex(ValueError, "缺少可执行 Node"):
                DshGateway("offline-fixture", runtime_root=str(root))
            node.chmod(0o700)  # Preflight does not run this placeholder.
            sdk_manifest = agent / "node_modules/@deepseek-ai/dsh-sdk-client/package.json"
            sdk_manifest.write_text('{"name":"@deepseek-ai/dsh-sdk-client","version":"0.3.0"}',
                                    encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "版本与应用不符"):
                DshGateway("offline-fixture", runtime_root=str(root))
            sdk_manifest.unlink()
            with self.assertRaisesRegex(ValueError, "不完整"):
                DshGateway("offline-fixture", runtime_root=str(root))
            path_lookup.assert_not_called()
            spawn.assert_not_called()

    def test_launcher_rejects_missing_selected_node_before_opening_profile(self):
        profile = self.root / "not created"
        launch = ["desktop.host", "--dsh", "--no-browser", "--profile", str(profile)]
        config = {"DEEPSEEK_API_KEY": "offline-fixture",
                  "XUKONG_DSH_NODE_ROOT": str(self.root / "missing")}
        errors = io.StringIO()
        with (patch.dict(os.environ, config, clear=True), patch.object(sys, "argv", launch),
              redirect_stderr(errors), patch("desktop.assistant.dsh.shutil.which") as path_lookup,
              patch("desktop.host.Assistant", side_effect=AssertionError("opened profile with invalid runtime"))):
            with self.assertRaises(SystemExit) as failure:
                main()
            self.assertEqual(failure.exception.code, 2)
            path_lookup.assert_not_called()
        self.assertIn("未使用系统 Node", errors.getvalue())
        self.assertNotIn(str(self.root), errors.getvalue())
        self.assertFalse(profile.exists())

    def start_held_dsh(self):
        gateway = HeldLocalReply()
        host = Host(self.profile, dsh=gateway)
        self.pet = self.serve(make_server(host))
        self.addCleanup(host.begin_shutdown)
        for release in gateway.release.values():
            self.addCleanup(release.set)
        self.request(kind="text", text="DSH 甲")
        self.assertTrue(gateway.admitted["甲"].wait(3))
        return gateway

    def delayed_snapshot(self):
        entered, release = Event(), Event()
        original_due = self.profile.due
        def delayed_due(*args, **kwargs):
            if not entered.is_set():
                entered.set()
                if not release.wait(5):
                    raise RuntimeError("fixture deadline")
            return original_due(*args, **kwargs)
        original = self.profile.due
        self.profile.due = delayed_due
        self.addCleanup(setattr, self.profile, "due", original)
        result = []
        thread = Thread(target=lambda: result.append(self.request()), daemon=True)
        thread.start()
        self.addCleanup(thread.join, 3)
        self.addCleanup(release.set)
        self.assertTrue(entered.wait(3))
        def finish():
            release.set()
            thread.join(3)
            self.assertFalse(thread.is_alive())
            self.assertEqual(len(result), 1)
            return result[0]
        return finish

    def test_delayed_pending_poll_cannot_restore_withdrawn_dsh_reply(self):
        gateway = self.start_held_dsh()
        first = self.request()
        delayed = self.delayed_snapshot()
        self.request(kind="stop", localReplyId=first["localReplyId"])
        snapshot = delayed()
        self.assertEqual(snapshot["phase"], "stopping")
        self.assertTrue(snapshot["localReplyDraining"])
        self.assertIsNone(snapshot["localReplyId"])
        gateway.release["甲"].set()
        self.assertEqual(self.finish()["replySource"], "local_chat_cancelled")

    def test_delayed_pending_poll_cannot_restore_previous_dsh_turn(self):
        gateway = self.start_held_dsh()
        first = self.request()
        delayed = self.delayed_snapshot()
        gateway.release["甲"].set()
        self.assertEqual(self.finish()["replySource"], "dsh_text_reply")
        self.request(kind="text", text="DSH 乙")
        self.assertTrue(gateway.admitted["乙"].wait(3))
        next_id = self.request()["localReplyId"]
        self.assertNotEqual(next_id, first["localReplyId"])
        snapshot = delayed()
        self.assertTrue(snapshot["replyRefreshPending"])
        self.assertNotEqual(snapshot["phase"], "thinking")
        self.assertIsNone(snapshot["localReplyId"])
        self.assertEqual(self.request()["localReplyId"], next_id)

    def start_with_local_history_worker(self):
        gateway = HistoryWorkerGateway(self.root)
        host = Host(self.profile, dsh=gateway)
        self.pet = self.serve(make_server(host))
        self.addCleanup(host.begin_shutdown)
        self.addCleanup((self.root / "worker-release").touch)
        return host, gateway

    def replace_profile_file(self):
        replacement = Assistant(self.root / "verified-replacement.sqlite")
        before = self.profile._file_id(self.profile.path)
        replacement.path.replace(self.profile.path)
        self.assertNotEqual(self.profile._file_id(self.profile.path), before)

    def test_same_path_replacement_hides_old_reply_and_requires_reopen(self):
        host, gateway = self.start_with_local_history_worker()
        for prompt in ("旧档案上下文", "追问"):
            self.request(kind="text", text="DSH " + prompt)
            self.assertIn("旧档案上下文", self.finish()["detail"])
        self.assertEqual(len(gateway.workers), 1)

        self.replace_profile_file()
        self.assertNotIn("旧档案上下文", self.request()["detail"])
        self.request(kind="text", text="DSH 不能继续在旧对象上发送")
        rejected = self.finish()
        self.assertEqual(rejected["phase"], "error")
        self.assertIn("本次未发送", rejected["detail"])
        self.assertEqual(len(gateway.workers), 1)
        self.assertEqual(gateway.workers[0].wait(timeout=5), 0)

        with host.lock:
            host.assistant = Assistant(self.profile.path)
        self.request(kind="text", text="DSH 重新打开后的新上下文")
        after = self.finish()
        self.assertEqual(after["replySource"], "dsh_text_reply")
        self.assertIn("重新打开后的新上下文", after["detail"])
        self.assertNotIn("旧档案上下文", after["detail"])
        self.assertNotIn("不能继续", after["detail"])
        self.assertFalse(after["receiptCurrent"])
        self.assertEqual(len(gateway.workers), 2)

    def test_same_path_replacement_with_request_in_flight_discards_reply(self):
        _, gateway = self.start_with_local_history_worker()
        self.request(kind="text", text="DSH 等待旧档案")
        received = self.root / "worker-received"
        until = time.monotonic() + 5
        while not received.exists() and time.monotonic() < until:
            time.sleep(.02)
        self.assertTrue(received.exists(), "local worker never received the synthetic request")
        self.replace_profile_file()
        (self.root / "worker-release").touch()
        after = self.finish()
        self.assertEqual(after["replySource"], "local_chat_cancelled")
        self.assertNotIn("等待旧档案", after["detail"])
        self.assertFalse(after["receiptCurrent"])
        self.assertEqual(len(gateway.workers), 1)

    def start_with_exiting_worker(self):
        gateway = ExitingWorkerGateway()
        host = Host(self.profile, dsh=gateway)
        self.pet = self.serve(make_server(host))
        self.addCleanup(host.begin_shutdown)
        return gateway

    def test_dead_idle_worker_is_replaced_for_next_explicit_turn(self):
        gateway = self.start_with_exiting_worker()
        self.request(kind="text", text="DSH 回复后退出")
        self.assertEqual(self.finish()["detail"], "DSH 文字建议 · 回复后退出")
        self.assertEqual(gateway.workers[0].wait(timeout=5), 0)

        self.request(kind="text", text="DSH 第二个问题")
        result = self.finish()
        self.assertEqual(result["replySource"], "dsh_text_reply")
        self.assertIn("本机 DSH 对话进程已重启，未接续之前的对话。", result["detail"])
        self.assertIn("第二个问题", result["detail"])
        self.assertEqual(len(gateway.workers), 2)
        self.assertFalse(result["receiptCurrent"])

        self.request(kind="text", text="DSH 第三个问题")
        self.assertEqual(self.finish()["detail"], "DSH 文字建议 · 第三个问题")
        self.assertEqual(len(gateway.workers), 2)

    def test_in_flight_exit_does_not_retry_the_failed_turn(self):
        gateway = self.start_with_exiting_worker()
        self.request(kind="text", text="DSH 在途退出")
        self.assertEqual(self.finish()["phase"], "error")
        self.assertEqual(len(gateway.workers), 1)
        self.assertEqual(gateway.workers[0].wait(timeout=5), 7)

        self.request(kind="text", text="DSH 另一条明确提问")
        self.assertEqual(self.finish()["detail"], "DSH 文字建议 · 另一条明确提问")
        self.assertEqual(len(gateway.workers), 2)

    @unittest.skipUnless(SDK.is_dir(), "install packages/xk-agent dependencies first")
    def test_scoped_official_worker_keeps_ids_local_and_retires_old_conversation(self):
        mock = self.serve(ThreadingHTTPServer(("127.0.0.1", 0), Messages))
        mock.calls, mock.hold = [], False
        gateway = DshGateway("offline-fixture", fixture_port=mock.server_port)
        self.addCleanup(gateway.reset)
        a, b = "a"*32, "b"*32
        turns = [(a, 1, "最早的虚构标记"), (a, 1, "同版本追问"), (a, 2, "改口后的新目标"), (b, 1, "另一个任务")]
        for n,(task,revision,goal) in enumerate(turns):
            nonce = f"{n+17:024x}"
            self.assertEqual(gateway.ask("owner", nonce, goal, lambda: True,
                             task_id=task, revision=revision, current=lambda: True), "合成回复甲")
            sent = json.dumps(mock.calls[-1], ensure_ascii=False)
            for private in (a, b, nonce, "taskId"):
                self.assertNotIn(private, sent)
            self.assertIn(goal, sent)
            self.assertFalse(mock.calls[-1].get("tools"))
            if n == 1:
                self.assertIn(turns[0][2], sent)
            elif n >= 2:
                for old in turns[:n]:
                    self.assertNotIn(old[2], sent)
        self.assertEqual(len(mock.calls), 4)

    @unittest.skipUnless(SDK.is_dir(), "install packages/xk-agent dependencies first")
    def test_closed_idle_official_worker_starts_fresh(self):
        mock = self.serve(ThreadingHTTPServer(("127.0.0.1", 0), Messages))
        mock.calls, mock.hold = [], False
        gateway = DshGateway("offline-fixture", fixture_port=mock.server_port)
        host = Host(self.profile, dsh=gateway)
        self.pet = self.serve(make_server(host))
        self.addCleanup(host.begin_shutdown)
        first, second = "旧会话虚构标记", "重启后新提问标记"

        self.request(kind="text", text="DSH " + first)
        self.assertEqual(self.finish()["replySource"], "dsh_text_reply")
        self.assertEqual(len(mock.calls), 1)
        self.assertIn(first, str(mock.calls[0]["messages"]))

        # Use only this gateway's idle, owned stdin; wait for exit before the
        # next explicit turn to separate known-dead recovery from in-flight errors.
        with gateway._guard:
            self.assertIsNone(gateway._active)
            worker = gateway._process
        self.assertIsNotNone(worker)
        self.assertIsNone(worker.poll())
        worker.stdin.close()
        self.assertEqual(worker.wait(timeout=5), 0)
        self.assertEqual(len(mock.calls), 1)

        self.request(kind="text", text="DSH " + second)
        result = self.finish()
        self.assertEqual(result["replySource"], "dsh_text_reply", result["detail"])
        self.assertIn("本机 DSH 对话进程已重启，未接续之前的对话。", result["detail"])
        self.assertFalse(result["receiptCurrent"])
        self.assertEqual(len(mock.calls), 2)
        new_history = str(mock.calls[-1]["messages"])
        self.assertIn(second, new_history)
        self.assertNotIn(first, new_history)
        self.assertNotIn("合成回复甲", new_history)
        self.assertTrue(all(not call.get("tools") for call in mock.calls))

    @unittest.skipUnless(SDK.is_dir(), "install packages/xk-agent dependencies first")
    def test_follow_up_reset_stop_and_profile_change(self):
        mock = self.serve(ThreadingHTTPServer(("127.0.0.1", 0), Messages))
        mock.calls, mock.hold = [], False
        mock.pending, mock.release = Event(), Event()
        self.addCleanup(mock.release.set)
        gateway = DshGateway("offline-fixture", fixture_port=mock.server_port)
        host = Host(self.profile, dsh=gateway)
        self.pet = self.serve(make_server(host))
        self.addCleanup(host.begin_shutdown)
        for goal in ["第一条虚构内容", "继续"]:
            self.request(kind="text", text="DSH " + goal)
            state = self.finish()
            self.assertEqual(state["replySource"], "dsh_text_reply", state["detail"])
            self.assertIn("合成回复甲", state["detail"])
            self.assertFalse(state["receiptCurrent"])
        self.assertEqual(len(mock.calls), 2)
        history = str(mock.calls[1]["messages"])
        for content in ("第一条虚构内容", "合成回复甲", "继续"):
            self.assertIn(content, history)
        self.request(kind="text", text="结束 DSH 会话。")
        mock.hold = True
        self.request(kind="text", text="DSH 撤回这句")
        self.assertTrue(mock.pending.wait(10))
        self.assertNotIn("第一条虚构内容", str(mock.calls[-1]))
        self.request(kind="stop", localReplyId=self.request()["localReplyId"])
        stopped = self.finish()
        self.assertEqual(stopped["replySource"], "local_chat_cancelled")
        self.assertNotIn("合成回复甲", stopped["detail"])
        mock.release.set()
        mock.hold = False
        self.request(kind="text", text="DSH 新的提问")
        self.assertEqual(self.finish()["replySource"], "dsh_text_reply")
        self.assertNotIn("撤回这句", str(mock.calls[-1]))
        mock.pending.clear()
        mock.release.clear()
        mock.hold = True
        self.request(kind="text", text="DSH 应丢弃")
        self.assertTrue(mock.pending.wait(10))
        with host.lock:
            host.assistant = Assistant(self.root / "other.sqlite")
        mock.release.set()
        self.assertEqual(self.finish()["replySource"], "local_chat_cancelled")
        self.request(kind="text", text="DSH 另一档案")
        self.assertEqual(self.finish()["replySource"], "dsh_text_reply")
        self.assertNotIn("新的提问", str(mock.calls[-1]))
        with host.lock:
            host.assistant = self.profile
        for _ in range(2):
            self.assertNotIn("合成回复甲", self.request()["detail"])
        self.assertEqual(len(mock.calls), 6)
        self.assertTrue(all(not r.get("tools") for r in mock.calls))

    def test_project_reopen_without_network(self):
        def ask(host, text):
            self.assertTrue(host.command(dict(kind="text", text=text)))
            return host.snapshot()["detail"]

        host = Host(self.profile, dsh_project_name="项目甲")
        self.assertIn("已保存", ask(host, "保存 DSH 进度 下一项是甲"))
        host.begin_shutdown()
        reopened = Assistant(self.profile.path)
        again = Host(reopened, dsh_project_name="项目甲")
        other = Host(reopened, dsh_project_name="项目乙")
        self.assertIn("下一项是甲", ask(again, "查看 DSH 进度"))
        self.assertNotIn("下一项是甲", ask(other, "查看 DSH 进度"))
        self.assertIn("未发送", ask(other, "DSH 续办 请继续"))
        self.assertIn("已保存", ask(again, "保存 DSH 进度 已改为乙"))
        self.assertIn("已改为乙", ask(again, "查看 DSH 进度"))
        self.assertIn("已清除", ask(again, "删除 DSH 进度"))
        self.assertNotIn("已改为乙", ask(again, "查看 DSH 进度"))
        with self.assertRaises(ValueError):
            Host(reopened, dsh_project_name="../other")

    @unittest.skipUnless(SDK.is_dir(), "install xk-agent dependencies")
    def test_explicit_project_resume(self):
        mock = self.serve(ThreadingHTTPServer(("127.0.0.1", 0), Messages))
        mock.calls, mock.hold = [], False
        saved = Host(self.profile, dsh_project_name="alpha")
        self.assertTrue(saved.command(dict(kind="text", text="保存 DSH 进度 甲的私有进度")))
        saved.begin_shutdown()
        host = Host(Assistant(self.profile.path), dsh_project_name="alpha",
                    dsh=DshGateway("offline-fixture", fixture_port=mock.server_port))
        self.pet = self.serve(make_server(host))
        self.addCleanup(host.begin_shutdown)
        self.request(kind="text", text="DSH 普通追问")
        self.assertEqual(self.finish()["replySource"], "dsh_text_reply")
        self.assertNotIn("甲的私有进度", str(mock.calls))
        self.request(kind="text", text="DSH 续办 继续计划")
        self.assertEqual(self.finish()["replySource"], "dsh_text_reply")
        self.assertIn("甲的私有进度", str(mock.calls[-1]))
        self.assertNotIn("普通追问", str(mock.calls[-1]))
        # A second process deletes the note after the first has resumed it.
        other = Host(Assistant(self.profile.path), dsh_project_name="alpha")
        self.assertTrue(other.command(dict(kind="text", text="删除 DSH 进度")))
        self.assertIsNone(self.request()["replySource"])
        other.begin_shutdown()
        self.request(kind="text", text="DSH 删除之后")
        self.assertEqual(self.finish()["replySource"], "dsh_text_reply")
        self.assertNotIn("甲的私有进度", str(mock.calls[-1]))
        self.assertEqual(len(mock.calls), 3)

    def reset_fixture(self, *, enabled=True):
        from unittest.mock import Mock
        local = Mock(cloud=False)
        local.complete.return_value = "普通本机回复"
        profile = Assistant(self.root / "synthetic.sqlite", local_model=local)
        history, calls = [], []
        gateway = Mock()

        def ask(owner, request_id, text, admit, **scope):
            if not admit():
                raise RuntimeError("not admitted")
            history.append(text)
            calls.append(tuple(history))
            return "合成文字建议"
        gateway.ask.side_effect = ask
        gateway.reset.side_effect = history.clear
        host = Host(profile, dsh=gateway if enabled else None)
        self.pet = self.serve(make_server(host))
        self.addCleanup(host.begin_shutdown)
        return profile, local, gateway, calls

    def test_explicit_end_routes_locally_before_next_project_text(self):
        profile, local, gateway, calls = self.reset_fixture()
        for number, end in enumerate(("结束 DSH 会话", "结束 DSH 会话。", "结束 DSH 会话."), 1):
            with self.subTest(end=end):
                self.request(kind="text", text=f"DSH 合成甲{number}")
                self.assertEqual(self.finish()["replySource"], "dsh_text_reply")
                self.request(kind="text", text=end)
                self.assertIn("已断开本机 DSH 会话", self.finish()["detail"])
                self.assertEqual(gateway.reset.call_count, number)
                self.request(kind="text", text=f"DSH 合成乙{number}")
                self.assertEqual(self.finish()["replySource"], "dsh_text_reply")
                self.assertEqual(calls[-1], (f"合成乙{number}",))
                self.assertEqual(len(calls), number * 2)
                local.complete.assert_not_called()
        with profile._db() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM recent").fetchone()[0], 0)

    def test_end_questions_are_local_but_never_reset_or_clear_context(self):
        _, local, gateway, calls = self.reset_fixture()
        self.request(kind="text", text="DSH 合成甲")
        self.assertEqual(self.finish()["replySource"], "dsh_text_reply")
        for end in ("结束 DSH 会话？", "结束 DSH 会话?"):
            self.request(kind="text", text=end)
            self.assertIn("未结束", self.finish()["detail"])
        local.complete.assert_not_called()
        self.request(kind="text", text="请解释「结束 DSH 会话。」的意思")
        self.assertIn("普通本机回复", self.finish()["detail"])
        self.assertEqual(local.complete.call_count, 1)
        self.request(kind="text", text="DSH 请解释「结束 DSH 会话。」的意思")
        self.assertEqual(self.finish()["replySource"], "dsh_text_reply")
        gateway.reset.assert_not_called()
        self.assertEqual(calls, [("合成甲",), ("合成甲", "请解释「结束 DSH 会话。」的意思")])

    def test_end_when_disabled_does_not_enter_local_chat(self):
        profile, local, _, calls = self.reset_fixture(enabled=False)
        for end in ("结束 DSH 会话", "结束 DSH 会话。", "结束 DSH 会话.", "结束 DSH 会话？"):
            self.request(kind="text", text=end)
            self.assertIn("未启用 DSH", self.finish()["detail"])
        local.complete.assert_not_called()
        self.assertEqual(calls, [])
        with profile._db() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM recent").fetchone()[0], 0)
