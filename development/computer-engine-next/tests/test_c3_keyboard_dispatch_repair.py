"""Original selected C3 no-focus keyboard gate/dispatcher and exact grammar."""
import asyncio,json,unittest
from unittest.mock import patch
from . import test_c3_key_nav as fixture
from computer_engine.runtime.c3_goal_progress import continuation_rejection_code
from computer_engine.runtime.chained_trial import parse_c3_line
from types import SimpleNamespace

class ClosedDiagnostic(unittest.TestCase):
    def test_rejection_labels_never_echo_model_data(self):
        f=SimpleNamespace(width=320,height=180)
        def parse(line,frame,space):return parse_c3_line(line,frame,space,window_keyboard=True)
        for raw,label in [('private text','c3RejectNonEnvelope'),('```json\n{}\n```','c3RejectWhitespaceOrMultiline'),
            ('{"v":2,"kind":"action","action":"type private data"}','c3RejectEnvelopeVersion'),
            ('{"v":1,"kind":"done"}','c3RejectEnvelopeKind'),('{"v":1,"kind":"action","action":"press control+v"}','c3RejectActionLine'),
            ('{"v":1,"kind":"observe","private":"private value"}','c3RejectEnvelopeFields'),('{"v":1,"v":1}','c3RejectInvalidJSON')]:
            self.assertEqual(continuation_rejection_code(raw,f,'norm1000',action_parser=parse),label)

class KeyboardPair(fixture.WindowKeyboardGoal):
    for _n in dir(fixture.WindowKeyboardGoal):
        if _n.startswith('test_'):locals()[_n]=None
    async def test_model_plan_admitted_then_exact_half_frame_race_at_gate_and_wire(self):
        from freefall.safety.gate import SafetyGate
        from freefall.server.dispatch import WireSink
        self.proposal='click 500 500';self.plans=['type synthetic scope hello','press return'];self.desired=3
        self.races=[];pending=[];assess=SafetyGate.assess;execute=WireSink.execute
        async def half(kind):
            self.races.append(kind)
            meta=await self.frame('yellow',self.at+.15,metadata=False)
            async def pair():
                await asyncio.sleep(.010);await self.s.receive(meta)
            pending.append(asyncio.create_task(pair()))
        async def gate(g,cmd,frame=None,*args,**kw):
            if cmd.verb=='type' and 'gate' not in self.races:await half('gate')
            return await assess(g,cmd,frame,*args,**kw)
        async def wire(w,cmd,frame):
            if cmd.verb=='press' and 'wire' not in self.races:await half('wire')
            return await execute(w,cmd,frame)
        with patch.object(SafetyGate,'assess',gate),patch.object(WireSink,'execute',wire):
            await self.start_c();await self.finish()
        await asyncio.gather(*pending)
        self.assertEqual(self.races,['gate','wire'])
        self.assertEqual([c['line'] for c in self.physical()],['click 160 90 left','type synthetic scope hello','press return'])
        self.assertEqual(self.states,['running','verified'])
        counts=self.s._direct_owner_runtime.metrics.snapshot()['lanes']
        self.assertEqual(counts['continuation']['counts']['c3KeyAdmittedType'],1)
        self.assertEqual(counts['continuation']['counts']['c3KeyAdmittedReturn'],1)
        self.assertEqual(counts['native']['counts']['c3KeyGateAllowed'],2)
        self.assertEqual(counts['native']['counts']['c3KeyPrePostAdmitted'],2)
        self.assertEqual(counts['native']['counts']['c3KeyMetadataReady'],2)
        self.assertEqual(counts['native']['counts']['ackTrue'],3)
        self.assertFalse(self.nav_rows)
        prompt=self.posts[1]['messages'][0]['content']
        self.assertIn("neither comes first by default",prompt)
        self.assertIn("Do not click a random center",prompt)
        self.assertTrue(prompt.startswith("You are KouWen's continuous desktop planner."))

    async def test_undelivered_pair_never_posts_key(self):
        from freefall.safety.gate import SafetyGate
        self.proposal='click 500 500';self.plans=['type synthetic scope hello'];self.desired=2
        assess=SafetyGate.assess;once=[]
        async def gate(g,cmd,frame=None,*args,**kw):
            if cmd.verb=='type' and not once:
                once.append(await self.frame('yellow',self.at+.15,metadata=False))
            return await assess(g,cmd,frame,*args,**kw)
        with patch.object(SafetyGate,'assess',gate):await self.start_c();await self.finish()
        self.assertEqual([c['line'].split()[0] for c in self.physical()],['click'])
        counts=self.s._direct_owner_runtime.metrics.snapshot()['lanes']['native']['counts']
        self.assertEqual(counts['c3KeyMetadataMiss'],1)
        self.assertEqual(counts['c3KeyGateScopeDenied'],1)
        self.assertNotIn('verified',self.states)
