"""Original Hub and Session plan path; all pixels, model, and acknowledgements fictional."""
import asyncio,json,types,unittest
from unittest.mock import patch
from PIL import Image
from freefall import server
from freefall.server import session as sm
from freefall.server.session import HEADER
from freefall.providers.fake import FakeProvider
from freefall.config import Config
from freefall.capture import encode_jpeg
from computer_engine.runtime.session import ComputerSession
from computer_engine.runtime.ingress import Ingress,OwnerComputerRoute
def evt(kind,**data):return json.dumps({'type':kind,'data':data})
TOKEN='fictional-test-owner-token-0123456789abcdef'
NONCE='a'*64
def proof_fields():return {'owner_nonce':NONCE,'owner_proof':server.owner_proof(TOKEN,server.OWNER_APP_ROLE,NONCE)}
class FakeSocket:
 def __init__(self,first):
  self.request=types.SimpleNamespace(path='/v1/session');self.first=first;self.incoming=asyncio.Queue();self.events=[]
  self.closed=None;self.connected=asyncio.Event()
 async def recv(self):return self.first
 async def close(self,code,reason):self.closed=(code,reason)
 async def send(self,raw):
  e=json.loads(raw);self.events.append(e);self.connected.set()
  if e['type']=='computer.commands':
   await self.incoming.put(evt('computer.command.results',results=[dict(cmd_id=x['cmd_id'],at=1,ok=True) for x in e['data']['cmds']]))
 def __aiter__(self):return self
 async def __anext__(self):
  item=await self.incoming.get()
  if item is None:raise StopAsyncIteration
  return item
async def until(fn):
 async with asyncio.timeout(10):
  while not fn():await asyncio.sleep(.005)
class EndToEnd(unittest.IsolatedAsyncioTestCase):
 async def test_owner_route_actual_native_plan_and_reply(self):
  cfg=Config(provider='fake:scripted',decider='fake',stt='fake',log_sessions=False,app_notes=False)
  hub=server.Hub(cfg,owner_token=TOKEN,session_factory=ComputerSession)
  ws=FakeSocket(evt('session.create',modes=['dry-run'],mode='dry-run',platform='linux',app_notes=False,**proof_fields()))
  model=FakeProvider('scripted',script='say "fixture reply"\ndone "answered"\n')
  seen=[]
  def provider(spec,config):
   seen.append(spec);return model
  with patch.object(sm,'get_provider',provider,create=True):
   task=asyncio.create_task(hub.websocket(ws))
   await until(lambda:bool(hub.sessions))
   s=next(iter(hub.sessions))
   self.assertIsInstance(s,ComputerSession);self.assertTrue(s.owner)
   self.assertEqual(ws.events[0]['data']['provider'],'fake:scripted')
   await ws.incoming.put(HEADER.pack(1,.1,1)+encode_jpeg(Image.new('RGB',(120,80),'blue')))
   await until(lambda:s.ring.seq==1)
   normal=[]
   async def send(k,d):await ws.incoming.put(evt(k,**d))
   async def ns(*a):normal.append(a)
   async def no(*a):pass
   r=Ingress(OwnerComputerRoute(send),ns,no,no);r.select('computer')
   await r.speech_start(types.SimpleNamespace(id='one'))
   await r.transcript(types.SimpleNamespace(id='one',revision=1,text='What is',final=False))
   await r.speech_end(types.SimpleNamespace(id='one'))
   await r.transcript(types.SimpleNamespace(id='one',revision=2,text='What is shown?',final=True))
   await until(lambda: bool(model.calls))
   await until(lambda:s.job is None or s.job.done())
   self.assertTrue(any(e['type']=='say' and 'fixture reply' in str(e['data']) for e in ws.events))
   self.assertEqual(len(model.calls),1);self.assertEqual(len(seen),1)
   await r.transcript(types.SimpleNamespace(id='one',revision=2,text='What is shown?',final=True))
   r.select('normal');await r.submit_text('weather')
   self.assertEqual(normal,[('weather',None,None)])
   await ws.incoming.put(None)
   async with asyncio.timeout(10):await task
   self.assertFalse(hub.sessions)
 async def test_stranger_never_starts(self):
  h=server.Hub(Config(provider='fake',decider='fake',log_sessions=False,app_notes=False),owner_token=TOKEN,session_factory=ComputerSession)
  ws=FakeSocket(evt('session.create',modes=['dry-run']))
  await h.websocket(ws)
  self.assertEqual(ws.closed[0],1008);self.assertFalse(h.sessions);self.assertEqual(ws.events,[])
