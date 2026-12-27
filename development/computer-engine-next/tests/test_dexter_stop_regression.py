import asyncio,unittest,msgpack
from io import BytesIO
from PIL import Image
from freefall.point.dexter import DexterPointer,PointResult
from freefall.point.wire import Rect,ServerConfig,pack
from freefall.point.gestures import Lane
from freefall.types import Frame
from freefall.capture.ring import FrameRing
async def run(interrupt):
 buf=BytesIO();img=Image.new('RGB',(100,100),'black');img.save(buf,'JPEG')
 ring=FrameRing();frame=Frame(buf.getvalue(),100,100,0,seq=1);ring.push(frame,seq=1)
 stop=False;released=asyncio.Event();first=asyncio.Event();second=asyncio.Event();lines=[]
 class WS:
  def __init__(self):self.q=asyncio.Queue();self.n=0
  async def send(self,d):
   r=msgpack.unpackb(d,raw=False)
   if r['type']=='obs' and r['request'] and self.n<3:
    self.n+=1;fid=r['frame_id'];x=.2*self.n
    if self.n==3 and interrupt:return
    await self.q.put(pack('actions',session_id='s1',rows=[[x,x,1,0,0],[x,x,0,0,0]],first_frame_id=fid+1,read_frame_id=fid,inference_ms=1,step_status='complete' if self.n==3 else None))
  async def recv(self):
   d=await self.q.get()
   if self.n==2:second.set()
   return d
 ws=WS()
 async def dispatch(line):
  lines.append(line)
  if len(lines)==1:first.set();await released.wait()
  return True
 async def stopper():
  nonlocal stop
  await first.wait();await second.wait();stop=interrupt
  await asyncio.sleep(.05);released.set()
 p=DexterPointer('ws://127.0.0.1:8770/ws',max_seconds=2);p._stop_after_press=False
 cfg=ServerConfig(30,1,1,1,True,.5,0,.5,1,'play_steps',None)
 result=PointResult('timeout');lane=Lane(Rect(0,0,100,100),cursor=(50,50))
 t=asyncio.create_task(stopper());await p._play(ws,'s1',cfg,'fixture',ring,frame,img,lane,dispatch,lambda:stop,result);await t
 return result.status,lines
class Test(unittest.IsolatedAsyncioTestCase):
 async def test_explicit_stop_retires_pending_pointer_actions(self):
  self.assertEqual(await run(True),('stopped',['click 20 20']))
 async def test_normal_completion_drains_expected_actions(self):
  self.assertEqual(await run(False),('done',['click 20 20','click 40 40']))
