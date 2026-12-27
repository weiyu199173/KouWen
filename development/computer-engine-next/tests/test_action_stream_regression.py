"""Fictional MockTransport; no provider API or computer action."""
import asyncio,httpx,json,unittest
from unittest.mock import patch
from freefall.providers import base,_http,openai_compatible as compat
from freefall.commands import LineParser
def ev(text,reason=None):
 choice={"delta":{"content":text}}
 if reason:choice["finish_reason"]=reason
 return "data: "+json.dumps({"choices":[choice]})+"\n\n"
async def run(body,strict=True):
 transport=httpx.MockTransport(lambda _:httpx.Response(200,text=body))
 async with httpx.AsyncClient(transport=transport) as client:
  with patch.object(_http,"client",lambda base_url:client):
   p=compat.OpenAICompatibleProvider("test",None,"https://example.invalid");p.strict_action_stream=strict
   parser=LineParser(width=1000,height=1000);valid=[]
   async for delta in p.stream([base.Message("user","fixture")]):valid.extend(parser.feed(delta))
   if not p.timing.truncated:valid.extend(parser.flush())
   return p.timing,[(getattr(x,"verb","rejected"),getattr(x,"args",{}).get("y")) for x in valid]
class StreamContract(unittest.IsolatedAsyncioTestCase):
 async def test_normal_done(self):
  t,a=await run(ev("click 640 300")+"data: [DONE]\n\n");self.assertFalse(t.truncated);self.assertEqual(a,[("click",300)])
 async def test_finish_reason_only(self):
  t,a=await run(ev("click 640 300","stop"));self.assertFalse(t.truncated);self.assertEqual(a,[("click",300)])
 async def test_eof_tail(self):
  t,a=await run(ev("click 640 3"));self.assertTrue(t.truncated);self.assertEqual(a,[])
 async def test_length(self):
  t,a=await run(ev("click 640 3","length")+"data: [DONE]\n\n");self.assertTrue(t.truncated);self.assertEqual(a,[])
 async def test_bad_midline(self):
  t,a=await run(ev("click 640 ")+"data: malformed\n\n"+ev("3\n")+"data: [DONE]\n\n");self.assertTrue(t.truncated);self.assertEqual(a,[])
 async def test_finished_line_before_bad(self):
  t,a=await run(ev("click 10 20\nclick 640 ")+"data: malformed\n\n"+ev("3\n")+"data: [DONE]\n\n");self.assertTrue(t.truncated);self.assertEqual(a,[("click",20)])
 async def test_bad_usage_after_terminal(self):
  t,a=await run(ev("click 640 300","stop")+"data: malformed\n\n");self.assertFalse(t.truncated);self.assertEqual(a,[("click",300)])
 async def test_text_after_terminal_ignored(self):
  t,a=await run(ev("click 640 300","stop")+ev("\nclick 640 3\n")+"data: [DONE]\n\n");self.assertFalse(t.truncated);self.assertEqual(a,[("click",300)])
 async def test_generic_compat_unchanged(self):
  t,a=await run("data: not-json\n"+ev("click 640 300"),False);self.assertFalse(t.truncated);self.assertEqual(a,[("click",300)])
