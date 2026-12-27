import asyncio,sys,unittest
from computer_engine.runtime.native_owner_process import NativeOwnerProcess
from computer_engine.runtime.native_control import MAX_CONTROL
from computer_engine.runtime.ingress import Ingress,OwnerComputerRoute
from computer_engine.speech.pipeline import SpeechStart,Transcript
CHILD=r'''
import json,sys
def read():return json.loads(sys.stdin.buffer.readline())
def write(kind,**data):
 sys.stdout.buffer.write(json.dumps(dict(type=kind,**data),ensure_ascii=False).encode('utf-8')+b'\n');sys.stdout.buffer.flush()
a=read();assert a['kind']=='open' and a['selection']['mode']=='guide';write('ready',session='fixture-owner')
a=read();assert a['event']=={'type':'speech_start','id':'u'}
a=read();assert a['event']['type']=='transcript' and a['event']['text']=='打开浏览器'
a=read();assert a['event']=={'type':'text','text':'第二件事'}
write('task',data={'task_id':1,'state':'done','title':'fixture'})
a=read();assert a['kind']=='stop';write('stopped')
'''
class Test(unittest.IsolatedAsyncioTestCase):
 async def test_real_inherited_pipes_keep_dsh_separate_and_observe_child_exit(self):
  p=await asyncio.create_subprocess_exec(sys.executable,'-I','-B','-c',CHILD,stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.PIPE,env={},limit=MAX_CONTROL+1)
  n=NativeOwnerProcess(p);self.addAsyncCleanup(n.close)
  await n.owner.start(brain_url='ws://127.0.0.1:8765/v1/session',mode='guide')
  self.assertEqual((await n.owner.poll())['session'],'fixture-owner')
  normal=[]
  async def ns(*a):normal.append(a)
  async def no(*a):pass
  r=Ingress(OwnerComputerRoute(n.owner.send),ns,no,no)
  await r.submit_text('weather');self.assertEqual(normal,[('weather',None,None)])
  r.select('computer');await r.speech_start(SpeechStart('u',0));await r.transcript(Transcript('u',1,'打开浏览器',True,0));await r.submit_text('第二件事')
  self.assertEqual((await n.owner.poll())['data']['state'],'done')
  self.assertEqual(await n.close(),0);self.assertEqual((await n.owner.poll())['type'],'stopped');self.assertTrue(n.owner.stopped_observed)
  self.assertEqual(normal,[('weather',None,None)])

