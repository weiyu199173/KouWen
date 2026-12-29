"""Original direct DeepSeek transport, exact synthetic JPEG and strict SSE.

No real network, account, microphone, desktop, key or input action.
"""
import base64,io,json,os,unittest
from unittest.mock import patch
import httpx
from PIL import Image
from freefall.config import Config
from freefall.providers.base import ProviderError
from freefall.types import Frame,Message
from freefall.providers import _http
from computer_engine.runtime.direct_first_provider import (
    BASE_URL,ENDPOINT,NAME,KEY_SLOT,DirectFirstReceiver,describe_direct_first,reserve_direct_first)

class DirectFirst(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.env=self.enterContext(patch.dict(os.environ,{KEY_SLOT:"synthetic-explicit-only",
            "DEEPSEEK_API_KEY":"synthetic-not-authorized"},clear=True))
        self.config=Config(provider=NAME,key_envs={"deepseek":[KEY_SLOT]},
                           base_urls={"deepseek":BASE_URL},max_tokens=512)
        self.current=True
        self.receiver=describe_direct_first(self.config)
        self.calls=[]
        f=io.BytesIO();Image.new("RGB",(24,16),(30,40,50)).save(f,"JPEG",quality=70)
        self.jpeg=f.getvalue();self.frame=Frame(self.jpeg,24,16,0.)
    def provider(self,*,effect_mode=False):
        return reserve_direct_first(self.config,self.receiver,owner_current=lambda:self.current,effect_mode=effect_mode)
    def instrument(self,p):
        from computer_engine.runtime.direct_timing import DirectTiming
        p._kouwen_timing=DirectTiming()
        return p._kouwen_timing
    async def stream(self,*,cut=False,effect_mode=False):
        p=self.provider(effect_mode=effect_mode);self.assertIsNotNone(p);self.assertTrue(p.strict_action_stream)
        metrics=self.instrument(p)
        async def respond(req):
            self.calls.append(req.url.path)
            self.assertEqual(str(req.url),ENDPOINT)
            self.assertEqual(req.headers["authorization"],"Bearer synthetic-explicit-only")
            facts=json.loads(await req.aread())
            self.assertEqual(facts["model"],"deepseek-flash")
            self.assertEqual(facts["thinking"],{"type":"disabled"})
            self.assertEqual(facts["max_tokens"],512)
            blocks=facts["messages"][1]["content"]
            self.assertEqual(len(blocks),3 if effect_mode else 2)
            url=blocks[0]["image_url"]["url"]
            self.assertEqual(url,"data:image/jpeg;base64,"+base64.b64encode(self.jpeg).decode())
            if effect_mode:
                self.assertEqual(blocks[1]["image_url"]["url"],"data:image/jpeg;base64,"+base64.b64encode(after.jpeg).decode())
            self.assertEqual(blocks[-1],{"type":"text","text":"synthetic final"})
            chunks=[{"object":"chat.completion.chunk","id":"fixture","model":"deepseek-flash",
                     "choices":[{"index":0,"delta":{"role":"assistant","content":"synthetic answer"},"finish_reason":None}]},
                    {"object":"chat.completion.chunk","id":"fixture","model":"deepseek-flash",
                     "choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}]
            body="".join("data: "+json.dumps(x)+"\n\n" for x in (chunks[:1] if cut else chunks))
            if not cut:body+="data: [DONE]\n\n"
            return httpx.Response(200,headers={"content-type":"text/event-stream"},content=body)
        f=io.BytesIO();Image.new("RGB",(24,16),(50,40,30)).save(f,"JPEG",quality=70)
        after=Frame(f.getvalue(),24,16,1.)
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            with patch.object(_http,"client",return_value=client):
                stream=p.stream([Message("system","contract"),Message("user","synthetic final")],
                    images=[self.frame,after] if effect_mode else [self.frame],max_tokens=512,full_completion=not effect_mode)
                if cut:
                    with self.assertRaises(ProviderError):[v async for v in stream]
                    self.assertFalse(p.timing.full_completion_verified)
                else:
                    self.assertEqual([v async for v in stream],["synthetic answer"])
                    self.assertTrue(p.timing.full_completion_verified)
        self.assertEqual(self.calls,["/chat/completions"])
        lane=metrics.snapshot()["lanes"]["verify" if effect_mode else "first"]
        expected={"postAttempt":1,"responseHeaders":1,"exhausted":int(not cut),"strictVerified":int(not cut)}
        if cut:expected["sseMissingEnd"]=1
        self.assertEqual(lane["counts"],expected)
        self.assertEqual(lane["samples"]["jpegBytes"]["p50"],len(self.frame.jpeg)+(len(after.jpeg) if effect_mode else 0))
    async def test_network_failure_counts_post_not_server_acceptance(self):
        p=self.provider();metric=self.instrument(p)
        async def disconnect(req):
            self.calls.append(req.url.path)
            raise httpx.ConnectError("synthetic disconnect",request=req)
        async with httpx.AsyncClient(transport=httpx.MockTransport(disconnect)) as client:
            with patch.object(_http,"client",return_value=client):
                with self.assertRaises((ProviderError,httpx.ConnectError)):
                    [v async for v in p.stream([Message("system","contract"),Message("user","input")],
                                                images=[self.frame],full_completion=True)]
        self.assertEqual(self.calls,["/chat/completions"])
        lane=metric.snapshot()["lanes"]["first"]
        self.assertEqual(lane["counts"],{"postAttempt":1,"responseHeaders":0,"exhausted":0,"strictVerified":0,"networkTransport":1})
        self.assertNotIn("sendToHeaders",lane["samples"])

    async def test_numeric_http_and_sse_failure_categories_are_not_response_content(self):
        from computer_engine.runtime.direct_timing import PREFIX,checked_summary
        private="synthetic private message must never be emitted"
        cases=[(status,"application/json",json.dumps({"error":{"message":private}}),count)
               for status,count in ((401,"http401"),(402,"http402"),(403,"http403"),(404,"http404"),
                                    (429,"http429"),(400,"httpOther4xx"),(500,"http5xx"),(503,"http5xx"))]
        cases.extend([
            (200,"application/json",private,"completeTransport"),
            (200,"text/event-stream","data: not-json "+private+"\n\n","sseMalformed"),
            (200,"text/event-stream","data: "+json.dumps({"choices":[{"index":1,"delta":{"content":private},"finish_reason":None}]})+"\n\n","sseChoiceRejected"),
            (200,"text/event-stream","data: "+json.dumps({"error":{"message":private}})+"\n\n","sseProviderError"),
            (200,"text/event-stream","data: "+json.dumps({"choices":[{"index":0,"delta":{"content":private},"finish_reason":None}]})+"\n\n","sseMissingEnd"),
        ])
        for status,mime,body,count in cases:
            with self.subTest(status=status,count=count):
                p=self.provider();metric=self.instrument(p);calls=[]
                async def respond(req):
                    calls.append(req.url.path)
                    return httpx.Response(status,headers={"content-type":mime},content=body)
                async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
                    with patch.object(_http,"client",return_value=client):
                        with self.assertRaises(ProviderError):
                            [v async for v in p.stream([Message("system","contract"),Message("user","synthetic")],
                                                        images=[self.frame],full_completion=True)]
                self.assertFalse(p.timing.full_completion_verified)
                self.assertEqual(calls,["/chat/completions"])
                summary=metric.snapshot();lane=summary["lanes"]["first"]
                self.assertEqual(lane["counts"],{"postAttempt":1,"responseHeaders":1,
                                  "exhausted":0,"strictVerified":0,count:1})
                raw=PREFIX+json.dumps(summary).encode()
                self.assertEqual(checked_summary(raw),summary)
                self.assertNotIn(private.encode(),raw)
                self.assertNotIn(KEY_SLOT.encode(),raw)
                summary["lanes"]["first"]["counts"][private]=1
                self.assertIsNone(checked_summary(PREFIX+json.dumps(summary).encode()))

    async def test_exact_one_inline_jpeg_and_strict_complete(self):await self.stream()
    async def test_truncated_response_unknown(self):await self.stream(cut=True)
    async def test_verified_effect_original_pair_one_request(self):await self.stream(effect_mode=True)
    async def test_effect_truncated_unknown(self):await self.stream(effect_mode=True,cut=True)
    async def test_effect_wire_limits_and_revocation(self):
        m=[Message("system","contract"),Message("user","synthetic final")]
        p=self.provider(effect_mode=True);first=self.provider()
        self.assertIsNotNone(p);self.assertIsNotNone(first)
        metrics=[self.instrument(x) for x in (p,first)]
        async def rejected(provider,messages=m,**kw):
            with self.assertRaises(ProviderError):[v async for v in provider.stream(messages,**kw)]
        with patch.object(_http,"client",side_effect=AssertionError("unexpected outbound request")):
            await rejected(p,images=[],full_completion=True)
            await rejected(p,images=[self.frame]*3,full_completion=True)
            await rejected(p,[Message("user","x")],images=[self.frame],full_completion=True)
            await rejected(p,images=[self.frame],tools=[object()],full_completion=True)
            await rejected(first,images=[self.frame]*2,full_completion=True)
            self.current=False
            await rejected(p,images=[self.frame],full_completion=True)
        for metric in metrics:
            for lane in ("first","verify","continuation"):
                self.assertEqual(sum(metric.snapshot()["lanes"][lane]["counts"].values()),0)
                self.assertFalse(metric.snapshot()["lanes"][lane]["samples"])
    async def test_explicit_slot_no_dsh_fallback_or_proxy_endpoint(self):
        self.assertIsNotNone(self.receiver)
        self.config.key_envs["deepseek"]=["DEEPSEEK_API_KEY"]
        self.assertIsNone(describe_direct_first(self.config));self.assertIsNone(self.provider())
        self.config.key_envs["deepseek"]=[KEY_SLOT];self.config.base_urls["deepseek"]="https://example.invalid"
        self.assertIsNone(describe_direct_first(self.config));self.assertIsNone(self.provider())
        self.config.base_urls["deepseek"]=BASE_URL;self.current=False
        self.assertIsNone(self.provider());self.assertEqual(self.calls,[])
