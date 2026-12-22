"""Offline provider routing, malformed replies, image transfer and no-input probe."""
import base64
from contextlib import redirect_stderr, redirect_stdout
import importlib.util
import io
import json
import os
import sys
import time
import unittest
from unittest.mock import Mock, patch

from desktop.control.cli import main
from desktop.control.loop import Frame, run
from desktop.control.model import ProviderError, VisionModel
from desktop.qa import deepseek_probe

FRAME = Frame(b"fictional", 900, 600, 1, 10)
WAIT = dict(action="wait", evidence="uncertain", expected="change")


def response(action=WAIT, **updates):
    message = dict(role="assistant", content=json.dumps(action), reasoning_content="private")
    choice = dict(message=message, finish_reason="stop")
    choice.update(updates)
    return json.dumps(dict(choices=[choice], usage=dict(prompt_tokens=70, completion_tokens=20,
                      total_tokens=90, extra="private"))).encode()


class ProviderTests(unittest.TestCase):
    def setUp(self):
        self.https = self.enterContext(patch("desktop.control.model.HTTPSConnection"))
        self.conn = self.https.return_value
        self.reply = self.conn.getresponse.return_value
        self.reply.status = 200
        self.reply.headers.get_all.side_effect = lambda name, default: {
            "Content-Type": ["application/json"],
            "Transfer-Encoding": ["chunked"],
        }.get(name, default)
        self.reply.chunked = True
        self.reply.read.return_value = response()

    def test_official_formats_and_usage(self):
        for effort in (None, "none", "low", "high", "max"):
            model = VisionModel(provider="deepseek", token="fake-key", effort=effort)
            self.assertEqual(json.loads(model("goal", FRAME, ())), WAIT)
            self.https.assert_called_with("api.deepseek.com", timeout=20)
            method, path, raw, headers = self.conn.request.call_args.args
            self.assertEqual((method,path), ("POST","/chat/completions"))
            self.assertEqual(headers["Authorization"],"Bearer fake-key")
            request = json.loads(raw)
            self.assertEqual(request["model"],"deepseek-flash")
            self.assertEqual(request["reasoning_effort"],effort or "none")
            self.assertEqual(request["response_format"],dict(type="json_object"))
            text, block = request["messages"][1]["content"]
            self.assertEqual(json.loads(text["text"])["width"],900)
            self.assertEqual(block["image_url"]["detail"],"original")
            self.assertEqual(base64.b64decode(block["image_url"]["url"].split(",")[1]),FRAME.png)
            self.assertNotIn("private",str(model.metrics))
            self.assertEqual(model.metrics["total_tokens"],90)
        VisionModel("other", token="fake-openai")("goal", FRAME, ())
        self.https.assert_called_with("api.openai.com",timeout=20)
        self.assertEqual(self.conn.request.call_args.args[1], "/v1/chat/completions")

    def test_no_retry_or_provider_fallback(self):
        for status in (302,401,402,429,500):
            self.reply.status = status
            self.conn.reset_mock()
            with self.assertRaises(ProviderError) as caught:
                VisionModel(provider="deepseek",token="secret")("goal",FRAME,())
            self.assertEqual(caught.exception.status,status)
            self.conn.request.assert_called_once()
            self.conn.close.assert_called_once()
            self.reply.read.assert_not_called()

    def test_no_input_on_truncated_or_invalid_response(self):
        for data in (response(finish_reason="length"), response(message=dict(role="assistant",
                     content="{}", tool_calls=[{}])), b"{}", b"x"*65537, response(dict(WAIT, x=10))):
            screen = Mock()
            screen.capture.return_value = FRAME
            self.reply.read.return_value = data
            with self.assertRaises((KeyError, ValueError)):
                run("goal", screen, VisionModel(provider="deepseek",token="fake"),
                    lambda _:True, lambda:False, clock=lambda:11)
            screen.apply.assert_not_called()

    @unittest.skipUnless(importlib.util.find_spec("PIL"), "optional Pillow")
    def test_probe_reports_only_per_sample_relation_without_affecting_score(self):
        left = dict(WAIT, action="click", x=160, y=216)
        right = dict(WAIT, action="click", x=1600, y=432)
        ask = dict(WAIT, action="ask")
        absent = object()
        other = "fictional-model-release"
        opaque = "sk-FICTIONAL-DO-NOT-LOG"
        for fields, expected, left_answer, rc in (
                (["deepseek-flash", other, absent], ["match", "different", "unknown"], left, 0),
                ([opaque, "", None], ["different", "unknown", "unknown"], left, 0),
                (["bad\\nfield", {"private": other}, "x"*81], ["unknown"]*3, left, 0),
                (["deepseek-flash"]*3, ["match"]*3, dict(left, x=480), 1)):
            with self.subTest(expected=expected, rc=rc):
                replies = []
                for action, field in zip((left_answer, right, ask), fields):
                    reply = json.loads(response(action))
                    if field is not absent:
                        reply["model"] = field
                    replies.append(json.dumps(reply).encode())
                self.reply.read.side_effect = replies
                self.conn.reset_mock()
                with (patch.dict(os.environ, {"DEEPSEEK_API_KEY": "fixture-token"}, clear=True),
                      redirect_stdout(io.StringIO()) as output):
                    self.assertEqual(deepseek_probe.main(["--send-synthetic"]), rc)
                self.assertEqual(self.conn.request.call_count, 3)
                report = output.getvalue()
                for private in (other, opaque, "fixture-token", "bad", "private", "base64,"):
                    self.assertNotIn(private, report)
                rows = [json.loads(line) for line in report.splitlines()[1:]]
                self.assertEqual([row["requestedModel"] for row in rows], ["deepseek-flash"]*3)
                self.assertEqual([row["reportedModelRelation"] for row in rows], expected)
                for call in self.conn.request.call_args_list:
                    request = json.loads(call.args[2])
                    self.assertEqual(request["model"], "deepseek-flash")
                    self.assertNotIn("reportedModelRelation", call.args[2].decode())

    def test_failed_call_does_not_reuse_previous_reply_model_evidence(self):
        model = VisionModel(provider="deepseek", token="fixture-token")
        envelope = dict(json.loads(response()), model="deepseek-flash")
        self.reply.read.return_value = json.dumps(envelope).encode()
        model("synthetic", FRAME, ())
        self.assertEqual(model.reported_model_relation, "match")
        self.reply.status = 503
        with self.assertRaises(ProviderError):
            model("synthetic", FRAME, ())
        self.assertEqual(model.reported_model_relation, "unknown")

    @unittest.skipUnless(sys.platform == "linux", "Linux CLI")
    def test_cli_isolates_credentials_before_capture(self):
        with patch.dict(os.environ, {"DISPLAY":":999","OPENAI_API_KEY":"fake-openai"},clear=True), \
                patch("desktop.control.cli.X11") as screen, redirect_stderr(io.StringIO()):
            for args in (["--provider","deepseek"], ["--model","deepseek-flash"],
                         ["--provider","deepseek","--local-port","8000"]):
                with self.assertRaises(SystemExit) as failed:
                    main(["--send-screen",*args])
                self.assertEqual(failed.exception.code,2)
            screen.assert_not_called()
            self.https.assert_not_called()
            os.environ["DEEPSEEK_API_KEY"] = "fake-deepseek"
            screen.return_value.capture.return_value = Frame(b"png",900,600,1,time.monotonic())
            with patch("builtins.input",return_value="goal"), patch("time.sleep"), \
                    redirect_stdout(io.StringIO()) as output:
                main(["--provider","deepseek","--steps","1","--send-screen"])
            self.assertEqual(self.conn.request.call_args.args[3]["Authorization"], "Bearer fake-deepseek")
            self.assertNotIn("fake-", output.getvalue())
            screen.return_value.apply.assert_not_called()

    @unittest.skipUnless(importlib.util.find_spec("PIL"), "optional Pillow")
    def test_probe_scores_shift_absence_and_wrong_coordinate(self):
        left = dict(WAIT, action="click",x=160,y=216)
        right = dict(WAIT, action="click",x=1600,y=432)
        ask = dict(WAIT, action="ask")
        for answers, expected in [([left,right,ask],True), ([left,left,ask],False), ([left,right,left],False)]:
            self.reply.read.side_effect = [response(a) for a in answers]
            with redirect_stdout(io.StringIO()) as output:
                self.assertEqual(deepseek_probe.measure(VisionModel(provider="deepseek",token="secret")),expected)
            self.assertNotIn("private",output.getvalue())
            self.assertEqual(len(output.getvalue().splitlines()),3)
