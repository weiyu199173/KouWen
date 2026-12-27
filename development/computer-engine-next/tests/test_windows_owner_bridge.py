import asyncio,unittest
from computer_engine.platform.windows_owner import WindowsGuiOwner,WindowsOwnerMicrophone
from computer_engine.runtime.ingress import OwnerComputerRoute
from types import SimpleNamespace
class Fake:
    def __init__(self):self.sent=[];self.events=[];self.allow=True;self.stopped=0;self.destroyed=0;self.done=True
    def start(self,cfg):self.cfg=cfg;return 7
    def send(self,h,event):self.sent.append(event);return True
    def poll(self,h):return self.events.pop(0) if self.events else None
    def begin_stop(self,h):self.stopped+=1;return True
    def finished(self,h):return self.done
    def destroy(self,h):self.destroyed+=1
    def microphone_allowed(self):return self.allow
class Pump:
    def __init__(self,ingress,**_):self.started=0;self.stopped=0
    def start(self):self.started+=1
    async def stop(self):self.stopped+=1
class OwnerTest(unittest.IsolatedAsyncioTestCase):
    async def test_single_owner_typed_speech_and_recipient_flow(self):
        f=Fake();o=WindowsGuiOwner(f);o.start(brain_url='ws://127.0.0.1:8765/v1/session',mode='guide')
        self.assertFalse(o.consent_reply(1,True));f.events.append({'type':'consent_request','id':1,'question':'actual recipients'});o.poll();self.assertFalse(o.consent_reply(2,True));self.assertTrue(o.consent_reply(1,True));self.assertFalse(o.consent_reply(1,True))
        r=OwnerComputerRoute(o.send)
        with self.assertRaises(RuntimeError):await r.submit_text('too early')
        f.events.append({'type':'ready','session':'one'});o.poll()
        await r.submit_text('first');await r.speech_start(SimpleNamespace(id='u'));await r.transcript(SimpleNamespace(id='u',revision=2,text='second',final=True),correction_of=1)
        self.assertEqual([e['event']['type'] for e in f.sent if e['kind']=='input'],['text','speech_start','transcript']);self.assertEqual(f.sent[-1]['event']['correction_of'],'1');await o.close();self.assertEqual(f.destroyed,1)
        with self.assertRaises(RuntimeError):await r.submit_text('late')
    async def test_explicit_mic_and_stop(self):
        f=Fake();o=WindowsGuiOwner(f);o.start(brain_url='loopback',mode='guide');m=WindowsOwnerMicrophone(o,object(),pump_factory=Pump)
        with self.assertRaises(RuntimeError):m.enable_microphone()
        f.events.append({'type':'ready','session':'one'});o.poll();f.allow=False
        with self.assertRaises(RuntimeError):m.enable_microphone()
        f.allow=True;m.enable_microphone();m.enable_microphone();self.assertEqual(m.pump.started,1)
        await m.stop_owner();self.assertGreaterEqual(f.stopped,1);self.assertEqual(m.pump.stopped,1);self.assertEqual(f.destroyed,1)
    async def test_disconnect_closes_only_existing_microphone(self):
        f=Fake();o=WindowsGuiOwner(f);o.start(brain_url='loopback',mode='guide');m=WindowsOwnerMicrophone(o,object(),pump_factory=Pump)
        f.events.append({'type':'ready','session':'one'});o.poll();m.enable_microphone()
        f.events.append(False);o.poll();await asyncio.sleep(0);await asyncio.sleep(0)
        self.assertEqual(m.pump.stopped,1);self.assertFalse(m.enabled);await o.close()
    async def test_confirmation_only_presented_id(self):
        f=Fake();o=WindowsGuiOwner(f);o.start(brain_url='loopback',mode='guide');f.events.append({'type':'ready','session':'one'});o.poll()
        self.assertFalse(o.confirmation_reply('r',True));f.events.append({'type':'confirmation_request','id':'r','summary':'original','countdown_s':30});o.poll()
        self.assertFalse(o.confirmation_reply('other',True));self.assertTrue(o.confirmation_reply('r',False));self.assertFalse(o.confirmation_reply('r',True));self.assertEqual(f.sent[-1]['event'],{'type':'confirmation','id':'r','approved':False});await o.close()
    async def test_close_reports_pending_until_actual_native_worker_exit(self):
        f=Fake();f.done=False;seen=[];o=WindowsGuiOwner(f,on_event=seen.append)
        o.start(brain_url='loopback',mode='guide')
        f.events.append({'type':'ready','session':'one'});o.poll()
        self.assertFalse(await o.close(timeout=.01));self.assertTrue(o.closed)
        self.assertEqual(o.handle,7);self.assertEqual(f.destroyed,0)
        f.events.append({'type':'ready','session':'late'});self.assertIsNone(o.poll());self.assertFalse(o.ready)
        self.assertGreaterEqual(f.stopped,1)
        with self.assertRaises(RuntimeError):o.start(brain_url='loopback',mode='guide')
        f.events.extend([{'type':'guide_target','frame_seq':1,'x':30,'y':40,'label':None},
                         {'type':'error','message':'Windows could not confirm releasing held input'},False])
        f.done=True
        self.assertTrue(await o.close(timeout=1));self.assertIsNone(o.handle);self.assertEqual(f.destroyed,1)
        self.assertEqual([e['type'] for e in seen],['ready','error'])
        o.start(brain_url='loopback',mode='guide');self.assertTrue(await o.close())
    async def test_no_implicit_drive(self):
        f=Fake();o=WindowsGuiOwner(f)
        with self.assertRaises(ValueError):o.start(brain_url='loopback',mode='drive')
        self.assertIsNone(o.handle)
if __name__=='__main__':unittest.main()
