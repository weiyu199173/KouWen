import asyncio,unittest
from computer_engine.runtime.app_binding import AppComputerBinding
from computer_engine.speech.pipeline import SpeechStart,SpeechEnd,Transcript,Cancel

class Proc:
    def __init__(self,observe):
        self.owner=self;self.observe=observe;self.events=asyncio.Queue()
        self.sent=[];self.exited=asyncio.Event();self.closed=0
    async def send(self,k,d):self.sent.append((k,d))
    async def poll(self):
        e=await self.events.get()
        if e is not False:self.observe(e)
        return e
    async def close(self):
        self.closed+=1
        await self.events.put(False);self.exited.set();return 0
    async def wait_exit(self):await self.exited.wait();return 0

class AppBindingTest(unittest.IsolatedAsyncioTestCase):
    async def test_one_owner_and_ordinary_lane(self):
        p=[];normal=[];stop=[]
        async def launch(cb):
            p.append(Proc(cb));return p[-1]
        async def submit(*a):normal.append(a)
        async def cancel(*a):stop.append(a)
        b=AppComputerBinding(launch,submit,cancel,lambda *a:None)
        self.assertTrue(await b.enter())
        self.assertFalse(await b.text('not ready'))
        self.assertFalse(await b.enter())
        await p[0].events.put({'type':'ready','session':'native'})
        await asyncio.sleep(0)
        r=b.capture_route()
        self.assertTrue(await b.speech(SpeechStart('u',1),r))
        self.assertTrue(await b.speech(SpeechEnd('u',2),r))
        self.assertTrue(await b.speech(Transcript('u',1,'打开浏览器',True,2),r))
        self.assertTrue(await b.task_stop(Cancel(None,'task','user',3),r))
        self.assertTrue(await b.text('继续'))
        self.assertEqual(p[0].closed,0)
        self.assertEqual(len(p),1)
        self.assertEqual([k for k,d in p[0].sent],['kouwen.speech.start','kouwen.speech.end','kouwen.speech.transcript','kouwen.speech.cancel','input.text.append'])
        await b.exit();await b._poll
        self.assertFalse(await b.speech(Transcript('u',2,'迟到',True,4),r))
        self.assertTrue(await b.text('天气'))
        self.assertEqual(normal,[('天气',None,None)])
        self.assertEqual(stop,[])
    async def test_cancel_while_launch_waits_and_late_ready(self):
        wait=asyncio.Event();seen=[];procs=[]
        async def launch(cb):
            await wait.wait();procs.append(Proc(cb));return procs[-1]
        async def noop(*a):pass
        b=AppComputerBinding(launch,noop,noop,lambda *a:seen.append(a))
        opening=asyncio.create_task(b.enter());await asyncio.sleep(0)
        await b.exit();self.assertFalse(await b.enter())
        wait.set();self.assertFalse(await opening);await b._poll
        self.assertEqual(procs[0].closed,1)
        self.assertEqual(b.phase,'normal')
        self.assertEqual(seen,[])
