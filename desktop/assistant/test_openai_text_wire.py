"""Published envelope adapted into synthetic, entirely in-memory tests."""
from dataclasses import FrozenInstanceError, replace
import json
import unittest

from .external_text_policy import SessionTextConsent, TextMode
from .openai_text_wire import (
    AuditedTextProfile, MAX_COMPLETION_TOKENS, MAX_REPLY_BYTES, MAX_REPLY_CHARS,
    MAX_RESPONSE_BYTES, TextWireError, decode_reply, encode_request,
)

PROFILE = AuditedTextProfile.OPENAI_6_2_SOL
SESSION = "aabbccddeeff1234" * 2


def _fixture():
    # OpenAI Chat Completions published HTTP example, with synthetic ID,
    # timestamp, wording and counts. Do not call the endpoint.
    return {
        "id": "chatcmpl-wireFixture01",
        "object": "chat.completion",
        "created": 1_760_000_000,
        "model": "gpt-6.2-sol",
        "choices": [{"index": 0, "message": {"role": "assistant", "content": "  正常的合成回音。\n",
                                             "refusal": None, "annotations": []},
                     "logprobs": None, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 19, "completion_tokens": 11, "total_tokens": 30,
                  "prompt_tokens_details": {"cached_tokens": 0, "audio_tokens": 0},
                  "completion_tokens_details": {"reasoning_tokens": 0, "audio_tokens": 0,
                                                "accepted_prediction_tokens": 0,
                                                "rejected_prediction_tokens": 0}},
        "service_tier": "default",
    }


def _bytes(result):
    return json.dumps(result, ensure_ascii=True, separators=(",", ":")).encode("utf-8")


def _reply(raw, *, status_code=200, content_type="application/json", profile=PROFILE):
    return decode_reply(raw, profile, status_code=status_code, content_type=content_type)


class OpenAITextWireTests(unittest.TestCase):
    def setUp(self):
        self.consent = SessionTextConsent(SESSION)
        self.consent.configure(TextMode.EXTERNAL_TEXT,"openai_text")

    def _approved(self, text="合成输入不可出现在诊断文本"):
        return self.consent.accept(self.consent.prepare(text).ref)

    def test_fixed_one_user_turn_no_history_artifacts_keys_or_advanced_parameters(self):
        exact = "  合成字与符号🚀\n第二行\t"
        accepted = self._approved(exact)
        request = encode_request(accepted,PROFILE)
        self.assertEqual((request.origin,request.path),("https://api.openai.com","/v1/chat/completions"))
        wire = json.loads(request.body)
        self.assertEqual(wire, {
            "model":"gpt-6.2-sol", "messages":[{"role":"user","content":exact}],
            "stream":False, "n":1, "max_completion_tokens":256, "store":False,
            "service_tier":"default",
        })
        self.assertIn(exact.splitlines()[0].encode("utf-8"),request.body)
        self.assertNotIn(SESSION.encode("ascii"),request.body)
        self.assertNotIn("合成字",repr(request))
        self.assertFalse(hasattr(request,"headers"))
        for key, value in (("stream",True), ("model","replacement"), ("max_completion_tokens",9000),
                           ("tools",[]), ("messages",[]), ("url","https://bad.invalid"), ("api_key","fixture-only")):
            with self.subTest(key=key), self.assertRaises(TypeError):
                encode_request(accepted,PROFILE,**{key:value})
        with self.assertRaises(FrozenInstanceError):
            request.body = b"modified"

    def test_preview_mock_malformed_record_and_override_are_rejected(self):
        preview = self.consent.prepare("未被同意的合成输入")
        with self.assertRaises(TextWireError):
            encode_request(preview,PROFILE)
        self.assertTrue(self.consent.decline(preview.ref))
        live = self._approved()
        for profile in (None,"gpt-6.2-sol","https://bad.invalid/","hermes"):
            with self.subTest(profile=profile), self.assertRaises(TextWireError):
                encode_request(live,profile)
        for malformed in (replace(live,text="甲\x00乙"),replace(live,text="\ud800"),replace(live,text="x"*1001),
                          replace(live,text=["不是文字"]),replace(live,provider=None),
                          replace(live,ref=True),replace(live,ref=replace(live.ref,generation=True))):
            with self.assertRaises(TextWireError):
                encode_request(malformed,PROFILE)
        self.consent.configure(TextMode.MOCK)
        mock = self.consent.accept_mock(self.consent.prepare_mock("本机模拟","a"*24).ref)
        with self.assertRaises(TextWireError):
            encode_request(mock,PROFILE)

    def test_codec_is_not_a_claim_or_a_retry(self):
        accepted = self._approved()
        # Encoding is deterministic and consumes nothing. Future transport must
        # claim the exact accepted instance under the Host lock separately.
        equal_copy = replace(accepted)
        self.assertIsNot(equal_copy,accepted)
        self.assertEqual(encode_request(accepted,PROFILE),encode_request(equal_copy,PROFILE))
        self.assertFalse(self.consent.claim_live_dispatch(equal_copy))
        self.assertFalse(self.consent.claim_live_completion(accepted))
        self.assertTrue(self.consent.claim_live_dispatch(accepted))
        self.assertFalse(self.consent.claim_live_dispatch(accepted))
        self.assertEqual(_reply(_bytes(_fixture())),"正常的合成回音。")
        self.assertTrue(self.consent.claim_live_completion(accepted))
        self.assertFalse(self.consent.claim_live_completion(accepted))
        self.assertFalse(self.consent.claim_live_dispatch(accepted))

    def test_documented_shape_with_optional_known_details_and_minimal_form(self):
        baseline = _fixture()
        self.assertEqual(_reply(_bytes(baseline)),"正常的合成回音。")
        for field in ("usage","service_tier"):
            baseline.pop(field)
        choice = baseline["choices"][0]
        choice.pop("logprobs")
        choice["message"].pop("refusal")
        choice["message"].pop("annotations")
        self.assertEqual(_reply(_bytes(baseline)),"正常的合成回音。")

    def test_reject_http_errors_and_non_json_metadata_even_for_valid_body(self):
        body = _bytes(_fixture())
        for status in (None,True,200.0,"200",201,301,302,307,400,401,403,429,500):
            with self.subTest(status=status), self.assertRaises(TextWireError):
                _reply(body,status_code=status)
        for header in (None,"application/jsonp","text/html","text/event-stream","application/problem+json",
                       "application/json; charset=UTF-16","application/json, application/json",
                       "application/json\n","application/json; q=1",
                       "application/json; charset=UTF-8; charset=UTF-8", " "*81):
            with self.subTest(header=header), self.assertRaises(TextWireError):
                _reply(body,content_type=header)
        self.assertEqual(_reply(body,content_type=' Application/JSON ; charset="UTF-8" '),"正常的合成回音。")

    def test_reject_duplicate_keys_at_every_level_including_escaped_key(self):
        body = _bytes(_fixture())
        variants = [
            body.replace(b'"object":"chat.completion"', b'"object":"shadow","object":"chat.completion"'),
            body.replace(b'"index":0', b'"index":1,"index":0'),
            body.replace(b'"role":"assistant"', b'"role":"user","ro\\u006ce":"assistant"'),
            body.replace(b'"audio_tokens":0',b'"audio_tokens":2,"audio_tokens":0',1),
        ]
        for raw in variants:
            with self.subTest(raw=raw[:95]), self.assertRaises(TextWireError):
                _reply(raw)

    def test_strict_utf8_json_finite_integers_and_bounded_recursion(self):
        body = _bytes(_fixture())
        for invalid in (None, "", b"", bytearray(body), b"\xef\xbb\xbf"+body, b"\xff", b"\xc0\xaf",
                        body.decode("utf-8").encode("utf-16"), body[:-1], body+b"{}", b"true",
                        b"["*2000+b"0"+b"]"*2000, b'{"id":"\xed\xa0\x80"}', b'{"id":"\x00"}'):
            with self.subTest(kind=type(invalid).__name__), self.assertRaises(TextWireError):
                _reply(invalid)
        for number in (b"NaN", b"Infinity", b"-Infinity", b"1e400", b"3.0", b"01", b"9"*19):
            with self.subTest(number=number), self.assertRaises(TextWireError):
                _reply(body.replace(b"1760000000",number))

    def test_reject_response_wrong_id_model_envelope_and_multiple_or_missing_choice(self):
        cases = [
            ("id",""), ("id","chatcmpl-a\n"), ("id","chatcmpl-"+"a"*101),
            ("model","gpt-6.2-sol-other"), ("created",True), ("created",-1),
            ("object","chat.completion.chunk"), ("metadata",None), ("system_fingerprint","fp-old"),
            ("moderation",None), ("service_tier","priority"), ("error",{"message":"不应呈现原始错误"}),
            ("choices",[]), ("choices",[_fixture()["choices"][0]]*2),
        ]
        for field, value in cases:
            with self.subTest(field=field,value=value):
                data = _fixture()
                data[field] = value
                with self.assertRaises(TextWireError):
                    _reply(_bytes(data))
        with self.assertRaises(TextWireError):
            _reply(_bytes({"error":{"message":"原始服务器细节"}}))

    def test_reject_partial_tool_refusal_non_text_and_unknown_structured_fields(self):
        message_extras = [("tool_calls",[]), ("tool_calls",None), ("function_call",None),
                          ("audio",None), ("annotations",[{"type":"url_citation"}]), ("refusal","拒绝"),
                          ("reasoning_content","模型推理"), ("screen",{}), ("action",None),
                          ("content",[{"type":"text","text":"即使字也不是这个格式"}]), ("content",None),
                          ("role","tool"), ("role","user")]
        choice_extras = [("finish_reason","length"), ("finish_reason","tool_calls"),
                         ("finish_reason","function_call"), ("finish_reason","content_filter"),
                         ("finish_reason",None), ("index",False), ("index",1),
                         ("logprobs",{}), ("delta",{"content":"只是一段"})]
        for target, variants in (("message",message_extras), ("choice",choice_extras)):
            for field, value in variants:
                with self.subTest(target=target,field=field,value=value):
                    data = _fixture()
                    node = data["choices"][0]
                    if target == "message":
                        node = node["message"]
                    node[field] = value
                    with self.assertRaises(TextWireError):
                        _reply(_bytes(data))

    def test_usage_bounds_and_schema_reject_unexpected_modalities_and_counts(self):
        cases = [
            ("prompt_tokens",False), ("completion_tokens",MAX_COMPLETION_TOKENS+1), ("total_tokens",99),
            ("tool_tokens",0), ("completion_tokens_details",{"audio_tokens":1}),
            ("completion_tokens_details",{"accepted_prediction_tokens":1}),
            ("prompt_tokens_details",{"image_tokens":1}), ("prompt_tokens_details",{"cached_tokens":True}),
            ("prompt_tokens_details",{"unknown":0}), ("prompt_tokens_details",[]),
        ]
        for key,value in cases:
            with self.subTest(key=key,value=value):
                data = _fixture()
                data["usage"][key] = value
                with self.assertRaises(TextWireError):
                    _reply(_bytes(data))

    def test_structured_looking_characters_remain_literal_string(self):
        text = '<tool_call>{"app":"计算器"}</tool_call>\n[普通文本](https://example.invalid)\n<script>字符串</script>'
        data = _fixture()
        data["choices"][0]["message"]["content"] = "  "+text+"\t"
        rendered = _reply(_bytes(data))
        self.assertIs(type(rendered),str)
        self.assertEqual(rendered,text)

    def test_body_and_reply_limits_normalize_whitespace_without_dropping_clauses(self):
        body = _bytes(_fixture())
        at_limit = body.ljust(MAX_RESPONSE_BYTES,b" ")
        self.assertEqual(_reply(at_limit),"正常的合成回音。")
        with self.assertRaises(TextWireError):
            _reply(at_limit+b" ")
        for text in ("x"*MAX_REPLY_CHARS, "🚀"*(MAX_REPLY_BYTES//4), "\t一个\n两个\t"):
            data = _fixture()
            data["choices"][0]["message"]["content"] = text
            self.assertEqual(_reply(_bytes(data)),text.strip())
        for text in ("", " \t\n", "x"*(MAX_REPLY_CHARS+1), "🚀"*(MAX_REPLY_BYTES//4+1),
                     "字\x7f", "字\x00", "字\r行", "字\u202e", "字\u2028", "字\udfff"):
            data = _fixture()
            data["choices"][0]["message"]["content"] = text
            with self.assertRaises(TextWireError):
                _reply(_bytes(data))

    def test_invalid_data_does_not_appear_in_error_or_its_context(self):
        private = "SYNTHETIC_MUST_NOT_LEAK"
        with self.assertRaises(TextWireError) as parsed_error:
            _reply(b'{"'+private.encode()+b'"":1}')
        self.assertNotIn(private,str(parsed_error.exception))
        self.assertIsNone(parsed_error.exception.__context__)
        rejected = _fixture()
        rejected["choices"][0]["message"]["refusal"] = private
        with self.assertRaises(TextWireError) as rejected_error:
            _reply(_bytes(rejected))
        self.assertEqual(str(parsed_error.exception),str(rejected_error.exception))


if __name__ == "__main__":
    unittest.main()
