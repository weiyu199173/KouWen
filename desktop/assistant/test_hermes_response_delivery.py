"""Exercise the real desktop Host and loopback HTTP adapter, not a Hermes model."""
import json
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from desktop.assistant import Assistant
from desktop.assistant.hermes_gateway import HermesGateway
from desktop.host import Host
from desktop.voice.test_controller import wait


class ResponseDeliveryTest(unittest.TestCase):
    def test_short_declared_body_retires_continuation_without_retry(self):
        # Complete-looking JSON is not a complete HTTP message when the final
        # two declared bytes haven't arrived. Use only fictional text.
        self._run(("length", "lost_tail", "length"), ("done", "error", "done"))

    def test_complete_messages_preserve_session_with_supported_framing(self):
        self._run(("length", "chunked", "close"), ("done", "done", "done"))

    def test_zero_length_answer_stays_unknown(self):
        self._run(("zero", "length"), ("error", "done"))

    def test_missing_final_chunk_does_not_commit_a_parsable_answer(self):
        self._run(("length", "lost_chunk_end", "chunked"), ("done", "error", "done"))

    def _run(self, framing, phases):
        requests = []

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                i = len(requests)
                requests.append((self.headers["X-Hermes-Session-Id"], request["messages"]))
                mode = framing[i]
                body = json.dumps({"choices": [{"finish_reason": "stop", "message": {
                    "role": "assistant", "content": "样例答复" + str(i)}}]}).encode() + b"\r\n"
                self.send_response(200)
                self.send_header("X-Hermes-Session-Id", requests[-1][0])
                if mode in ("length", "lost_tail"):
                    self.send_header("Content-Length", str(len(body)))
                elif mode == "zero":
                    self.send_header("Content-Length", "0")
                elif mode in ("chunked", "lost_chunk_end"):
                    self.send_header("Transfer-Encoding", "chunked")
                self.end_headers()
                if mode in ("chunked", "lost_chunk_end"):
                    self.wfile.write(b"%x\r\n" % len(body) + body + b"\r\n")
                    if mode == "chunked":
                        self.wfile.write(b"0\r\n\r\n")
                elif mode == "zero":
                    return
                else:
                    self.wfile.write(body[:-2] if mode == "lost_tail" else body)

        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server, TemporaryDirectory() as tmp:
            thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
            thread.start()
            try:
                gateway = HermesGateway("fixture", server.server_port)
                host = Host(Assistant(Path(tmp) / "data"), hermes=gateway)
                for i, phase in enumerate(phases):
                    text = "样例问题" + str(i)
                    self.assertTrue(host.command({"kind": "text", "text": "Hermes " + text}))
                    wait(lambda: host.phase != "thinking")
                    view = host.snapshot()
                    self.assertEqual(view["phase"], phase)
                    self.assertEqual(len(requests), i + 1)  # Never resubmits the failed turn.
                    sid, messages = requests[-1]
                    self.assertEqual(messages, [{"role": "user", "content": text}])
                    if not i or phases[i - 1] == "error":
                        self.assertRegex(sid, r"^xukong-[0-9a-f]{32}$")
                        if i:
                            self.assertNotEqual(sid, requests[0][0])
                    else:
                        self.assertEqual(sid, requests[i - 1][0])
                    self.assertIsNone(view["taskId"])
                    if phase == "error":
                        self.assertIsNone(gateway.session)
                        self.assertNotIn("样例答复", view["detail"])
                        self.assertIn("结果未知", view["detail"])
                    else:
                        self.assertEqual(gateway.session, sid)
                        self.assertEqual(view["detail"], "Hermes · 样例答复" + str(i))
            finally:
                server.shutdown()
                thread.join()
