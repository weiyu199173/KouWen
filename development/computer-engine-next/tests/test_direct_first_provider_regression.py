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
    def provider(self):
        return reserve_direct_first(self.config,self.receiver,owner_current=lambda:self.current)
    async def stream(self,*,cut=False):
        p=self.provider();self.assertIsNotNone(p);self.assertTrue(p.strict_action_stream)
        async def respond(req):
            self.calls.append(req.url.path)
            self.assertEqual(str(req.url),ENDPOINT)
            self.assertEqual(req.headers["authorization"],"Bearer synthetic-explicit-only")
            facts=json.loads(await req.aread())
            self.assertEqual(facts["model"],"deepseek-flash")
            self.assertEqual(facts["thinking"],{"type":"disabled"})
            self.assertEqual(facts["max_tokens"],512)
            blocks=facts["messages"][1]["content"]
            self.assertEqual(len(blocks),2)
            url=blocks[0]["image_url"]["url"]
            self.assertEqual(url,"data:image/jpeg;base64,"+base64.b64encode(self.jpeg).decode())
            self.assertEqual(blocks[1],{"type":"text","text":"synthetic final"})
            chunks=[{"object":"chat.completion.chunk","id":"fixture","model":"deepseek-flash",
                     "choices":[{"index":0,"delta":{"role":"assistant","content":"synthetic answer"},"finish_reason":None}]},
                    {"object":"chat.completion.chunk","id":"fixture","model":"deepseek-flash",
                     "choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}]
            body="".join("data: "+json.dumps(x)+"\n\n" for x in (chunks[:1] if cut else chunks))
            if not cut:body+="data: [DONE]\n\n"
            return httpx.Response(200,headers={"content-type":"text/event-stream"},content=body)
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            with patch.object(_http,"client",return_value=client):
                stream=p.stream([Message("system","contract"),Message("user","synthetic final")],
                    images=[self.frame],max_tokens=512,full_completion=True)
                if cut:
                    with self.assertRaises(ProviderError):[v async for v in stream]
                    self.assertFalse(p.timing.full_completion_verified)
                else:
                    self.assertEqual([v async for v in stream],["synthetic answer"])
                    self.assertTrue(p.timing.full_completion_verified)
        self.assertEqual(self.calls,["/chat/completions"])
    async def test_exact_one_inline_jpeg_and_strict_complete(self):await self.stream()
    async def test_truncated_response_unknown(self):await self.stream(cut=True)
    async def test_explicit_slot_no_dsh_fallback_or_proxy_endpoint(self):
        self.assertIsNotNone(self.receiver)
        self.config.key_envs["deepseek"]=["DEEPSEEK_API_KEY"]
        self.assertIsNone(describe_direct_first(self.config));self.assertIsNone(self.provider())
        self.config.key_envs["deepseek"]=[KEY_SLOT];self.config.base_urls["deepseek"]="https://example.invalid"
        self.assertIsNone(describe_direct_first(self.config));self.assertIsNone(self.provider())
        self.config.base_urls["deepseek"]=BASE_URL;self.current=False
        self.assertIsNone(self.provider());self.assertEqual(self.calls,[])
