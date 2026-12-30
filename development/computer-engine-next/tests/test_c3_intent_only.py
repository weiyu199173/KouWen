"""Actual original pinned provider, with synthetic strict SSE, no device/key."""
import asyncio,json,os,time,unittest
from unittest.mock import patch
import httpx
from freefall.config import Config
from freefall.providers import _http
from computer_engine.runtime.direct_first_provider import BASE_URL,ENDPOINT,KEY_SLOT,NAME,describe_direct_first,reserve_direct_first
from computer_engine.runtime.c3_intent_only import IntentOnlyAttempt,parse_intent
from computer_engine.runtime.multi_target_route import ExecutionTarget,TargetSet
from computer_engine.runtime.unified_route import Binding

class IntentOnlyTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ,{KEY_SLOT:"synthetic-intent"},clear=True))
        cfg=Config(provider=NAME,key_envs={"deepseek":[KEY_SLOT]},base_urls={"deepseek":BASE_URL},max_tokens=600)
        self.current=True;self.calls=[]
        self.cfg=cfg
        self.env=TargetSet(Binding("synthetic-profile","candidate",1,"utterance",1,2,3,4,"request",NAME,time.monotonic_ns()+10**10,"an exact user final",source="voice"),(
            ExecutionTarget("new","candidate",1,frozenset({("C","new")})),
            ExecutionTarget("t1","old-task",2,frozenset({("C","continue"),("C","revise")}),prior_revision=1,native_task_id=7,context="old goal",context_allowed=True)))
    def attempt(self):
        p=reserve_direct_first(self.cfg,describe_direct_first(self.cfg),owner_current=lambda:self.current)
        return IntentOnlyAttempt(self.env,p,current=lambda:self.current,max_tokens=600)
    async def run_mock(self,raw,*,truncated=False,revoke=False):
        a=self.attempt();before=len(self.calls)
        async def respond(req):
            self.calls.append(req.url.path)
            self.assertEqual(str(req.url),ENDPOINT)
            self.assertEqual(req.headers["authorization"],"Bearer synthetic-intent")
            v=json.loads(await req.aread());self.assertEqual(v["model"],"deepseek-flash")
            self.assertNotIn("image_url",json.dumps(v));self.assertNotIn("synthetic-profile",json.dumps(v))
            content=v["messages"][1]["content"]
            if type(content) is list:content=content[-1]["text"]
            data=json.loads(content);self.assertEqual(data["utterance"],self.env.request.final_text)
            self.assertNotIn("old-task",json.dumps(data));self.assertNotIn("native_task_id",json.dumps(data))
            chunks=[{"object":"chat.completion.chunk","id":"fixture","model":"deepseek-flash","choices":[{"index":0,"delta":{"role":"assistant","content":piece},"finish_reason":None}]} for piece in (raw[:11],raw[11:])]
            chunks.append({"object":"chat.completion.chunk","id":"fixture","model":"deepseek-flash","choices":[{"index":0,"delta":{},"finish_reason":"stop"}]})
            body="".join("data: "+json.dumps(x)+"\n\n" for x in (chunks[:-1] if truncated else chunks))
            if not truncated:body+="data: [DONE]\n\n"
            if revoke:self.current=False
            return httpx.Response(200,headers={"content-type":"text/event-stream"},content=body)
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            with patch.object(_http,"client",return_value=client):
                result=await a.run();self.assertIsNone(await a.run())
        self.assertEqual(len(self.calls),before+1)
        return result
    async def test_text_answer_no_image_exact_once(self):
        q=await self.run_mock('{"v":2,"route":"A","disposition":"ready"}\nAnswer')
        self.assertEqual((q.route,q.answer),("A","Answer"));self.assertIs(q.envelope,self.env)
    async def test_new_goal_no_coordinates_and_correct_revision(self):
        for alias,relation in (("new","new"),("t1","continue"),("t1","revise")):
            q=await self.run_mock(json.dumps(dict(v=2,route="C",target=alias,relation=relation,goal="complete goal")))
            self.assertEqual((q.alias,q.relation,q.goal),(alias,relation,"complete goal"));self.assertIs(q.envelope,self.env)
            self.assertFalse(hasattr(q,"proposal"));self.assertFalse(hasattr(q,"claim"))
    async def test_control_is_intent_not_claim(self):
        q=await self.run_mock('{"v":2,"route":"A","disposition":"pause"}\nI understand')
        self.assertEqual(q.disposition,"pause");self.assertFalse(hasattr(q,"claim"))
    async def test_unsupported_syntax_does_not_authorize(self):
        for s in ('{"v":2,"route":"C","target":"new","relation":"new","goal":"goal","proposal":"click 1 1"}',
                  '{"v":2,"route":"C","target":"new","relation":"revise","goal":"goal"}',
                  '{"v":2,"route":"C","target":"t9","relation":"continue","goal":"goal"}',
                  '{"v":2,"route":"D","target":"new","relation":"new","goal":"goal"}',
                  '{"v":2,"route":"C","target":"new","relation":"new","goal":"goal"}\nclick 1 1',
                  '{"v":2,"route":"C","route":"A","disposition":"ready"}\nAnswer'):
            self.assertIsNone(await self.run_mock(s))
    async def test_partial_terminal_and_revoked_authority(self):
        s='{"v":2,"route":"A","disposition":"ready"}\nAnswer'
        self.assertIsNone(await self.run_mock(s,truncated=True))
        self.assertIsNone(await self.run_mock(s,revoke=True))
