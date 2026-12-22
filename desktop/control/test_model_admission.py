"""Exercise the real HTTP body parser with in-memory transport and no socket."""
from http.client import BadStatusLine, HTTPResponse
from io import BytesIO
import json
import socket
import unittest
from unittest.mock import Mock, patch

from desktop.control.loop import Frame, run
from desktop.control.model import MAX_RESPONSE_BYTES, ProviderError, VisionModel


RAW_CONTENT = ' {"action":"wait","evidence":"合成测试","expected":"继续观察"} '
FRAME = Frame(b"synthetic-only", 320, 180, 2, 20)
FIXTURE_VALUE = "private-placeholder-not-a-real-secret"


def reply(**fields):
    message = dict(role="assistant", content=RAW_CONTENT, reasoning_content=FIXTURE_VALUE)
    choice = dict(finish_reason="stop", message=message)
    body = dict(object="chat.completion", choices=[choice],
                usage=dict(prompt_tokens=10, completion_tokens=5, total_tokens=15))
    body.update(fields)
    return body


def http(body, headers=None, status=200):
    headers = [("Content-Type", "application/json; charset=utf-8"),
               ("Content-Length", str(len(body)))] if headers is None else headers
    raw = (f"HTTP/1.1 {status} Fixture\r\n" +
           "".join(f"{key}: {value}\r\n" for key, value in headers) + "\r\n").encode() + body

    class InMemoryWire:
        def makefile(self, _mode):
            return BytesIO(raw)

    response = HTTPResponse(InMemoryWire())
    response.begin()
    return response


class ModelAdmissionTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(socket, "socket", side_effect=AssertionError("offline testing only")))
        self.https = self.enterContext(patch("desktop.control.model.HTTPSConnection"))
        self.conn = self.https.return_value
        self.model = VisionModel(provider="deepseek", token="synthetic-placeholder")

    def check(self, response):
        self.conn.getresponse.return_value = response
        return self.model("synthetic test", FRAME, ())

    def deny_without_proposal(self, response):
        self.conn.getresponse.return_value = response
        self.conn.reset_mock()
        screen = Mock()
        screen.capture.return_value = FRAME
        confirmation = Mock(return_value=True)
        try:
            with self.assertRaisesRegex(ValueError, "^incomplete or invalid model response$"):
                run("synthetic test", screen, self.model, confirmation, lambda:False, clock=lambda:21)
        finally:
            response.close()
        self.assertEqual(self.model.metrics,{})
        confirmation.assert_not_called()
        screen.apply.assert_not_called()
        self.conn.request.assert_called_once()
        self.conn.close.assert_called_once()

    def test_complete_framed_unicode_and_usage_preserve_content(self):
        payload=json.dumps(reply(),ensure_ascii=False).encode()
        self.assertEqual(self.check(http(payload)),RAW_CONTENT)
        self.assertEqual(self.model.metrics["total_tokens"],15)
        self.assertNotIn(FIXTURE_VALUE,str(self.model.metrics))

    def test_eof_below_declared_length_can_never_get_a_proposal(self):
        body=json.dumps(reply()).encode()
        headers=[("Content-Type","application/json"),("Content-Length",str(len(body)+2))]
        self.deny_without_proposal(http(body,headers))

    def test_cloud_requires_unambiguous_framing_and_json_type(self):
        body=json.dumps(reply()).encode()
        ctype=("Content-Type","application/json")
        length=("Content-Length",str(len(body)))
        for headers in ([ctype],
                        [ctype,length,length],
                        [ctype,("Content-Length",str(MAX_RESPONSE_BYTES+1))],
                        [ctype,length,("Transfer-Encoding","chunked")],
                        [ctype,length,("Content-Encoding","gzip")],
                        [ctype,("Content-Length","00000000100")],
                        [length],
                        [("Content-Type","text/event-stream"),length]):
            with self.subTest(headers=headers):
                self.deny_without_proposal(http(body,headers))

    def test_real_decoder_requires_terminating_chunk(self):
        body=json.dumps(reply()).encode()
        headers=[("Content-Type","application/json"),("Transfer-Encoding","chunked")]
        chunk=f"{len(body):x}\r\n".encode()+body+b"\r\n"
        self.deny_without_proposal(http(chunk,headers))
        self.assertEqual(self.check(http(chunk+b"0\r\n\r\n",headers)),RAW_CONTENT)

    def test_invalid_outer_or_content_does_not_publish_metrics(self):
        body=json.dumps(reply()).encode()
        for blob in (
            body.replace(b'"choices":',b'"choices":[],"choices":',1),
            json.dumps(reply(error={"message":FIXTURE_VALUE})).encode(),
            json.dumps(reply(object="chat.completion.chunk")).encode(),
            json.dumps(reply(choices=[])).encode(),
            json.dumps(reply(choices=[{"message":{"role":"assistant","content":RAW_CONTENT},
                                        "finish_reason":"length"}])).encode(),
            b"[]", b"\xff",
        ):
            with self.subTest(blob=blob[:25]):
                self.deny_without_proposal(http(blob))

        for extra in (dict(content=[]),dict(content=" "),dict(content="x"*4097),
                      dict(refusal="不可用"),dict(audio={}),dict(function_call={}),
                      dict(tool_calls={}),dict(tool_calls=[{}])):
            doc=reply()
            doc["choices"][0]["message"].update(extra)
            with self.subTest(extra=list(extra)):
                self.deny_without_proposal(http(json.dumps(doc).encode()))

    def test_non_200_remains_status_only_without_reading_any_body(self):
        response=Mock(status=429)
        with self.assertRaisesRegex(ProviderError,"^HTTP 429$"):
            self.check(response)
        response.read.assert_not_called()
        self.assertEqual(self.model.metrics,{})

    def test_transport_exceptions_keep_raw_status_and_keys_out_of_output(self):
        self.conn.getresponse.side_effect=BadStatusLine(FIXTURE_VALUE)
        with self.assertRaisesRegex(OSError,"^model transport failed$") as cm:
            self.model("synthetic",FRAME,())
        self.assertTrue(cm.exception.__suppress_context__)
        self.assertNotIn(FIXTURE_VALUE,str(cm.exception))
        self.conn.getresponse.side_effect=TimeoutError(FIXTURE_VALUE)
        with self.assertRaisesRegex(TimeoutError,"^model request timed out$"):
            self.model("synthetic",FRAME,())

    def test_local_close_delimited_compatibility_does_not_weaken_declared_length(self):
        local=VisionModel("fixture",local_port=9000)
        body=json.dumps(reply()).encode()
        with patch("desktop.control.model.HTTPConnection") as connection:
            connection.return_value.getresponse.return_value=http(body,[])
            self.assertEqual(local("goal",FRAME,()),RAW_CONTENT)
            connection.return_value.getresponse.return_value=http(body,[("Content-Length",str(len(body)+2))])
            with self.assertRaisesRegex(ValueError,"^incomplete or invalid model response$"):
                local("goal",FRAME,())
