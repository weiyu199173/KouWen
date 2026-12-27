"""Original session action wire with fictional ACKs and new synthetic frames.
No OS input, actual window, network or provider. This extends the owner-lane
fixture with a click, not merely an answer. Original test_firstrun.py:336-375.
"""
import asyncio,json,unittest
from unittest.mock import patch
from PIL import Image
from freefall import server
from freefall.server import session as sm
from freefall.server.session import HEADER
from freefall.providers.fake import FakeProvider
from freefall.config import Config
from freefall.capture import encode_jpeg
from computer_engine.runtime.session import ComputerSession
from computer_engine.runtime.ingress import OwnerComputerRoute
from tests.test_owner_runtime_e2e import FakeSocket,evt,TOKEN,proof_fields,until

class ActionSocket(FakeSocket):
    def __init__(self, first):
        super().__init__(first); self.observed=[]; self.seq=1
    async def send(self,raw):
        e=json.loads(raw)
        if e['type']=='computer.commands':
            for c in e['data']['cmds']:
                if c['line'].startswith('click '):
                    self.observed.append(c)
                    self.seq+=1
                    await self.incoming.put(HEADER.pack(1,self.seq/10,self.seq)+encode_jpeg(Image.new('RGB',(120,80),'green')))
        await super().send(raw)

class RecordingModel(FakeProvider):
    def __init__(self,*a,**kw):
        super().__init__(*a,**kw); self.frames=[]
    async def stream(self,*a,images=(),**kw):
        self.frames.append(images[-1].seq if images else None)
        async for chunk in super().stream(*a,images=images,**kw):yield chunk

class NativeOwnerActionContract(unittest.IsolatedAsyncioTestCase):
    async def test_original_dry_run_click_and_ack_new_frame(self):
        cfg=Config(provider='fake:scripted',decider='fake',stt='fake',log_sessions=False,app_notes=False)
        hub=server.Hub(cfg,owner_token=TOKEN,session_factory=ComputerSession)
        ws=ActionSocket(evt('session.create',modes=['dry-run'],mode='dry-run',platform='linux',app_notes=False,**proof_fields()))
        model=RecordingModel('scripted',script=['click 60 30\n','done "fixture changed"\n'])
        with patch.object(sm,'get_provider',lambda *a:model,create=True):
            task=asyncio.create_task(hub.websocket(ws))
            try:
                await until(lambda:bool(hub.sessions))
                s=next(iter(hub.sessions));self.assertTrue(s.owner)
                await ws.incoming.put(HEADER.pack(1,.1,1)+encode_jpeg(Image.new('RGB',(120,80),'blue')))
                await until(lambda:s.ring.seq==1)
                async def send(k,d):await ws.incoming.put(evt(k,**d))
                await OwnerComputerRoute(send).submit_text('Select the fixture color panel')
                await until(lambda:any(e['type']=='task.updated' and e['data'].get('state')=='done' for e in ws.events))
                self.assertEqual(len(ws.observed),1)
                self.assertEqual(ws.observed[0]['mode'],'dry-run')
                self.assertEqual(ws.observed[0]['frame_seq'],1)
                self.assertEqual(s.ring.newest().seq,2)
                self.assertTrue(s.ring.newest().changed)
                self.assertEqual(len(model.calls),2)
                self.assertEqual(model.frames,[1,2])
            finally:
                await ws.incoming.put(None)
                async with asyncio.timeout(10):await task
        self.assertFalse(hub.sessions)

    async def test_hold_during_first_plan_replans_only_on_new_frame(self):
        """Original tests/test_hold_while_planning.py:94-146, same actual session path."""
        cfg=Config(provider='fake:scripted',decider='fake',stt='fake',log_sessions=False,app_notes=False)
        hub=server.Hub(cfg,owner_token=TOKEN,session_factory=ComputerSession)
        ws=ActionSocket(evt('session.create',modes=['dry-run'],mode='dry-run',platform='linux',app_notes=False,**proof_fields()))
        class PausingModel(RecordingModel):
            async def stream(self,*a,images=(),**kw):
                if not self.calls:
                    s=next(iter(hub.sessions))
                    await ws.incoming.put(evt('client.state',held=[],frames_held='fixture frame temporarily unavailable'))
                    await until(lambda:s.frames_held is not None)
                    await ws.incoming.put(evt('client.state',held=[]))
                    await until(lambda:s.frames_held is None)
                    ws.seq=2
                    await ws.incoming.put(HEADER.pack(1,.2,2)+encode_jpeg(Image.new('RGB',(120,80),'red')))
                    await until(lambda:s.ring.seq==2)
                async for chunk in super().stream(*a,images=images,**kw):yield chunk
        model=PausingModel('scripted',script=['click 10 10\n','click 20 20\ndone "fixture changed"\n'])
        with patch.object(sm,'get_provider',lambda *a:model,create=True):
            task=asyncio.create_task(hub.websocket(ws))
            try:
                await until(lambda:bool(hub.sessions))
                s=next(iter(hub.sessions))
                await ws.incoming.put(HEADER.pack(1,.1,1)+encode_jpeg(Image.new('RGB',(120,80),'blue')))
                await until(lambda:s.ring.seq==1)
                async def send(k,d):await ws.incoming.put(evt(k,**d))
                await OwnerComputerRoute(send).submit_text('Select the fixture color panel')
                await until(lambda:any(e['type']=='task.updated' and e['data'].get('state')=='done' for e in ws.events))
                self.assertEqual([c['line'] for c in ws.observed],['click 20 20'])
                self.assertEqual([c['frame_seq'] for c in ws.observed],[2])
                self.assertEqual(model.frames,[1,2])
                self.assertEqual(s.ring.newest().seq,3)
            finally:
                await ws.incoming.put(None)
                async with asyncio.timeout(10):await task
        self.assertFalse(hub.sessions)
