"""Complete first-decision SSE on the prepared provider, without a real network.

Run in the existing isolated prepare_engine tree. This verifies response
framing, not configured credentials, screen, DSH pairing, or model semantics.
"""
import asyncio
import json
import unittest
from unittest.mock import patch

import httpx
from freefall.providers import _http
from freefall.providers.base import ProviderError
from freefall.providers.openai_compatible import OpenAICompatibleProvider
from freefall.types import Message

FIXTURE_URL = "https://first-completion.invalid"
REPLY = '{"v":1,"route":"C","relation":"new","goal":"fixture","proposal":"click 500 500"}\n'
DONE = b"data: [DONE]\n\n"
USAGE = {"prompt_tokens": 19, "completion_tokens": 8, "total_tokens": 27}

def choice(text=None, reason=None, *, index=0, **extra):
    d = {"content": text} if text is not None else {}
    d.update(extra)
    return {"index": index, "delta": d, "finish_reason": reason}

def event(*choices, **extra):
    return b"data: " + json.dumps({"object": "chat.completion.chunk",
                                  "choices": list(choices), **extra},
                                 ensure_ascii=False).encode("utf-8") + b"\n\n"

STOP = event(choice(reason="stop"), usage=USAGE)

class Bytes(httpx.AsyncByteStream):
    def __init__(self, parts, *, stall=False):
        self.parts = parts
        self.stall = stall
        self.waiting = asyncio.Event()
        self.closed = False

    async def __aiter__(self):
        for part in self.parts:
            yield part
        if self.stall:
            self.waiting.set()
            await asyncio.Event().wait()

    async def aclose(self):
        self.closed = True

class CompleteProviderTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.no_network = patch.object(httpx.AsyncHTTPTransport, "handle_async_request",
                                      side_effect=AssertionError("external HTTP forbidden"))
        self.no_network.start()

    async def asyncTearDown(self):
        self.no_network.stop()

    def fixture(self, parts, *, stall=False, status=200, mime="text/event-stream"):
        stream = Bytes(parts, stall=stall)
        requests = []
        async def handle(request):
            self.assertEqual(str(request.url), FIXTURE_URL + "/chat/completions")
            self.assertEqual(request.method, "POST")
            self.assertNotIn("authorization", request.headers)
            requests.append(request)
            return httpx.Response(status, headers={"content-type": mime}, stream=stream)
        c = httpx.AsyncClient(transport=httpx.MockTransport(handle))
        self.addAsyncCleanup(c.aclose)
        p = OpenAICompatibleProvider("fixture", None, FIXTURE_URL)
        p.strict_action_stream = True
        return p, stream, requests, c

    async def consume(self, p, client, **opts):
        with patch.object(_http, "client", return_value=client):
            return "".join([delta async for delta in p.stream([Message("user", "fixture")],
                                                               max_tokens=64, **opts)])

    async def test_complete_stream_and_optional_usage(self):
        for tail in ([STOP,DONE], [event(choice(reason="stop")),event(usage=USAGE),DONE]):
            p,s,requests,client=self.fixture([event(choice(role="assistant")),
                                              event(choice(REPLY[:20])),
                                              event(choice(REPLY[20:])),*tail])
            self.assertEqual(await self.consume(p,client,full_completion=True),REPLY)
            self.assertTrue(p.timing.full_completion_verified)
            self.assertTrue(p.timing.complete_body)
            self.assertTrue(s.closed)
            self.assertEqual(len(requests),1)

    async def test_network_byte_fragmentation(self):
        raw=event(choice(REPLY+"中文"))+STOP+DONE
        p,s,requests,client=self.fixture([bytes([x]) for x in raw])
        self.assertEqual(await self.consume(p,client,full_completion=True),REPLY+"中文")
        self.assertTrue(p.timing.full_completion_verified)
        self.assertEqual(len(requests),1)

    async def test_malformed_or_ambiguous_responses_never_verify(self):
        data=event(choice(REPLY))
        invalid={
            "done_without_stop":[data,DONE],
            "stop_without_done":[data,STOP],
            "post_stop_content":[data,STOP,event(choice("unexpected")),DONE],
            "multiple_choices":[event(choice(REPLY[:20]),choice(REPLY[20:],index=1)),STOP,DONE],
            "bad_index":[event(choice(REPLY,index=2)),STOP,DONE],
            "tool_calls":[event(choice(REPLY,tool_calls=[{"id":"simulated"}])),STOP,DONE],
            "refusal":[event(choice(REPLY,refusal="unavailable")),STOP,DONE],
            "reasoning":[event(choice(REPLY,reasoning_content="unexpected")),STOP,DONE],
            "length":[data,event(choice(reason="length")),DONE],
            "malformed_after_stop":[data,STOP,b"data: {-\n\n",DONE],
            "non_object":[data,b"data: []\n\n",STOP,DONE],
            "duplicate_key":[data,b'data: {"choices":[],"choices":[]}\n\n',STOP,DONE],
            "nonfinite":[data,b'data: {"choices":[],"usage":{"x":NaN}}\n\n',STOP,DONE],
            "trailing_after_done":[data,STOP,DONE,event(choice("unexpected"))],
            "repeated_done":[data,STOP,DONE,DONE],
            "repeated_stop":[data,STOP,STOP,DONE],
            "usage_before_stop":[data,event(usage=USAGE),STOP,DONE],
            "duplicate_usage_tail":[data,STOP,event(usage=USAGE),event(usage=USAGE),DONE],
            "changed_id":[event(choice(REPLY[:20]),id="first"),event(choice(REPLY[20:]),id="other"),STOP,DONE],
            "changed_model":[event(choice(REPLY[:20]),model="first"),event(choice(REPLY[20:]),model="other"),STOP,DONE],
            "top_level_tool":[event(choice(REPLY),server_tool_calls=[{"id":"synthetic"}]),STOP,DONE],
        }
        for name,parts in invalid.items():
            with self.subTest(name=name):
                p,s,requests,client=self.fixture(parts)
                with self.assertRaises(ProviderError):
                    await self.consume(p,client,full_completion=True)
                self.assertFalse(p.timing.full_completion_verified)
                self.assertTrue(s.closed)
                self.assertEqual(len(requests),1)

    async def test_done_without_transport_end_remains_cancelable(self):
        p,s,requests,client=self.fixture([event(choice(REPLY)),STOP,DONE],stall=True)
        task=asyncio.create_task(self.consume(p,client,full_completion=True))
        await asyncio.wait_for(s.waiting.wait(),0.5)
        self.assertFalse(task.done())
        self.assertFalse(p.timing.full_completion_verified)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await asyncio.wait_for(task,0.5)
        self.assertTrue(s.closed)
        self.assertFalse(p.timing.full_completion_verified)
        self.assertEqual(len(requests),1)

    async def test_legacy_unchanged_and_nonstrict_rejected(self):
        p,s,requests,client=self.fixture([event(choice(REPLY)),DONE])
        self.assertEqual(await self.consume(p,client),REPLY)
        self.assertTrue(p.timing.terminal_event)
        self.assertFalse(p.timing.full_completion_verified)
        p,s,requests,client=self.fixture([event(choice(REPLY)),STOP,DONE])
        p.strict_action_stream=False
        with self.assertRaises(ValueError):
            await self.consume(p,client,full_completion=True)
        self.assertEqual(requests,[])

    async def test_wrong_transport_rejected(self):
        for opts in ({"status":204},{"mime":"application/json"}):
            p,s,requests,client=self.fixture([event(choice(REPLY)),STOP,DONE],**opts)
            with self.assertRaises(ProviderError):
                await self.consume(p,client,full_completion=True)
            self.assertTrue(s.closed)
            self.assertFalse(p.timing.full_completion_verified)

if __name__ == "__main__":
    unittest.main()
