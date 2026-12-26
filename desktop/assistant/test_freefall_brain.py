"""Actual official Freefall Hub, original fake/local providers; no device."""
import io,json,socket,time,unittest
from unittest.mock import patch
from PIL import Image
import importlib.util
if importlib.util.find_spec("freefall") is None:
    raise unittest.SkipTest("exact original Freefall runtime not installed")

from freefall.config import Config
from .freefall_brain import FreefallOwnedBrain,FreefallUnavailable,FreefallRetired

DISPLAY=[dict(id=1,width_pt=128,height_pt=96,scale=1,origin=[0,0])]
def jpeg(color):
    b=io.BytesIO();Image.new('RGB',(128,96),color).save(b,'JPEG');return b.getvalue()

class OriginalFreefallBrainTest(unittest.TestCase):
    def setUp(self):
        self.external=[];old=socket.socket.connect;oldex=socket.socket.connect_ex
        def permit(sock,addr,fn):
            if sock.family==socket.AF_INET and addr[0]=='127.0.0.1' or sock.family==socket.AF_UNIX:return fn(sock,addr)
            self.external.append('nonlocal');raise AssertionError('external unavailable in offline test')
        p=patch.object(socket.socket,'connect',lambda sock,addr:permit(sock,addr,old));p.start();self.addCleanup(p.stop)
        p=patch.object(socket.socket,'connect_ex',lambda sock,addr:permit(sock,addr,oldex));p.start();self.addCleanup(p.stop)
        self.live=True;self.brain=FreefallOwnedBrain(Config(provider='fake:demo',decider='local',stt='off'))
        self.addCleanup(self.brain.close);self.s=self.brain.new_session(lambda:self.live)
        self.ordinal=0

    def frame(self):
        self.ordinal+=1
        return self.s.observe(jpeg('white' if self.ordinal%2 else 'black'),128,96,self.ordinal,
                              captured=self.s.current_ts(time.monotonic_ns()))

    def until_done(self,text):
        self.s.task(text);commands=[];ids=set();end=time.monotonic()+20
        while time.monotonic()<end:
            e=self.s.next_event(.2)
            if e is None:continue
            d=e['data']
            if e['type']=='computer.commands':
                for cmd in d['cmds']:
                    self.assertNotIn(cmd['cmd_id'],ids);ids.add(cmd['cmd_id'])
                    self.assertIsNotNone(self.s.source_ordinal(cmd['frame_seq']))
                    commands.append(cmd['line'])
                    self.s.command_result(cmd['cmd_id'],'dry_run');self.frame()
            elif e['type']=='confirm.request':self.s.confirm(d['confirm_id'],False)
            elif e['type']=='task.updated' and d['state']=='done':
                return commands,self.s.task_outcome(d['task_id'])
            elif e['type']=='error':self.fail('original Brain emitted '+str(d.get('code')))
        self.fail('original task did not finish')

    def test_original_streamed_fake_then_instant_same_authenticated_session(self):
        created=self.s.start(DISPLAY);self.assertEqual(created['provider'],'fake:demo')
        self.frame()
        commands,first=self.until_done('show me a fictional demonstration')
        self.assertTrue(any(x.startswith('click ') for x in commands));self.assertTrue(any(x.startswith('type ') for x in commands))
        self.assertEqual(first['outcome'],'completed')
        commands,second=self.until_done('scroll down')
        self.assertTrue(any(x.startswith('scroll ') for x in commands));self.assertNotEqual(first['task_id'],second['task_id'])
        self.assertEqual(second['outcome'],'completed');self.assertEqual(self.external,[])
        self.assertIsNone(self.s.task_outcome(1))

    def test_real_owner_gate_foreign_frame_and_stop(self):
        from websockets.sync.client import connect
        from websockets.exceptions import ConnectionClosed
        with self.assertRaises(FreefallUnavailable):self.s.start(DISPLAY,mode='drive')
        with connect(f'ws://127.0.0.1:{self.brain._port}/v1/session',proxy=None) as bad:
            bad.send(json.dumps({'type':'session.create','data':{'mode':'dry-run','modes':['dry-run']}}))
            with self.assertRaises(ConnectionClosed):bad.recv(timeout=2)
        self.s.start(DISPLAY);self.frame()
        with self.assertRaises(FreefallUnavailable):self.s.observe(jpeg('white'),128,96,self.ordinal,captured=self.s.current_ts(time.monotonic_ns()))
        self.s.task('show me a fictional demonstration')
        end=time.monotonic()+5;task=None
        while time.monotonic()<end:
            e=self.s.next_event(.2)
            if e and e['type']=='task.updated':task=e['data']['task_id'];break
        self.assertIsNotNone(task)
        self.live=False
        with self.assertRaises(FreefallRetired):self.s.task('scroll down')
        self.s.stop(scope='user-input')
        end=time.monotonic()+5
        while time.monotonic()<end:
            status=self.s.task_outcome(task)
            if status and status['outcome']=='stopped':break
            time.sleep(.025)
        else:self.fail('actual original stop did not settle')
        self.assertEqual(self.external,[])

    def test_original_partial_final_updates_same_active_brain_not_second_task(self):
        import concurrent.futures,os
        self.enterContext(patch.dict(os.environ,{'FREEFALL_FAKE_TTFT_MS':'3000'},clear=False))
        self.s.start(DISPLAY);self.frame()
        partial="Show the fictional editing panel"
        full="Show the fictional editing panel, then explain its formatting area"
        self.s.task(partial,spoken=True,partial_voice=True)
        end=time.monotonic()+10;tid=None
        while time.monotonic()<end:
            e=self.s.next_event(.2)
            if e and e['type']=='task.updated' and e['data']['state']=='active':
                tid=e['data']['task_id'];break
        self.assertIsNotNone(tid)
        self.assertTrue(self.s.complete_partial_voice(full))
        self.assertFalse(self.s.complete_partial_voice("different duplicate final"))
        while time.monotonic()<end and not self.s._partial_final_delivered:self.s.next_event(.1)
        self.assertTrue(self.s._partial_final_delivered)
        f=concurrent.futures.Future()
        def read():
            s=next((s for s in self.brain._hub.sessions if s.id==self.s.session_id),None)
            b=s.planning if s is not None else None
            f.set_result((s.current,b.task,len(s.tasks.list()),tuple(b.transcript),b.task_from_partial) if b is not None else None)
        self.brain._loop.call_soon_threadsafe(read)
        actual=f.result(2)
        self.assertIsNotNone(actual)
        self.assertEqual(actual[:3],(tid,full,1));self.assertIn(full,actual[3]);self.assertFalse(actual[4])
        self.assertTrue(self.s.request_stop());self.assertFalse(self.s.complete_partial_voice("late final"))
        self.assertEqual(self.external,[])

    def _native_feature_session(self,caps=(),**start):
        self.s.close()
        allowed=[]
        def feature(event,data):allowed.append((event,data));return event!='answer.insert'
        self.s=self.brain.new_session(lambda:self.live,feature_current=feature)
        created=self.s.start(DISPLAY,capabilities=caps,**start)
        return created,allowed

    def _original_session(self):
        # Inspect actual original in-memory fictional Session on its own loop.
        import concurrent.futures
        f=concurrent.futures.Future()
        def read():
            f.set_result(next((s for s in self.brain._hub.sessions if s.id==self.s.session_id),None))
        self.brain._loop.call_soon_threadsafe(read);return f.result(2)

    def test_original_private_background_routines_and_memory_protocol(self):
        created,allowed=self._native_feature_session(('ax.query','ax.elements','routines','say.stream'),mode='background',capture='app',target_app='Fictional private app')
        self.assertTrue(created['routines']);self.assertIn(('capture.app','Fictional private app'),allowed)
        self.s.send_native_feature('memory.set',{'text':'One fictional preference'})
        self.s.send_native_feature('routines.set',{'routines':[]})
        with self.assertRaises(FreefallUnavailable):self.s.send_native_feature('memory.set',{'text':'fictional','unofficial':True})
        with self.assertRaises(FreefallUnavailable):self.s.send_native_feature('answer.insert',{'text':'fictional denied'})
        end=time.monotonic()+2
        while time.monotonic()<end:
            upstream=self._original_session()
            if upstream and upstream.memory=='One fictional preference':break
            time.sleep(.02)
        else:self.fail('no original memory event')
        self.assertEqual(upstream.target_app,'Fictional private app');self.assertEqual(upstream.mode,'background')
        self.assertEqual(upstream.capabilities,{'ax.query','ax.elements','routines','say.stream'})
        self.assertEqual(self.external,[])

    def test_original_live_and_voice_wire_owned_optional_capabilities(self):
        import asyncio
        created,allowed=self._native_feature_session(('live','voice.out'))
        self.s.send_native_feature('live.start',{'provider':'fake:fixture','speak':False})
        end=time.monotonic()+5
        while time.monotonic()<end:
            e=self.s.next_event(.2)
            if e and e['type']=='live.state' and e['data'].get('on') is True:break
            if e and e['type']=='error':self.fail('original Live refused synthetic fixture')
        else:self.fail('original Live never opened')
        # Original actual Brain uses its media writer with fixture PCM, no player.
        original=self._original_session();payload=b'\0\0'*8
        asyncio.run_coroutine_threadsafe(original.emit_media(3,payload),self.brain._loop).result(2)
        end=time.monotonic()+3
        while time.monotonic()<end:
            e=self.s.next_event(.2)
            if e and e['type']=='media.voice_out':
                self.assertEqual(e['data']['pcm'],payload);break
        else:self.fail('original voice wire never arrived')
        self.s.audio_frame(b'\0\0'*16,0) # fictional silence, no microphone
        self.s.send_native_feature('live.stop',{})
        end=time.monotonic()+4
        while time.monotonic()<end:
            e=self.s.next_event(.2)
            if e and e['type']=='live.state' and e['data'].get('on') is False:break
        else:self.fail('original Live stop did not settle')
        self.assertIn(('audio_in',None),allowed);self.assertIn(('voice.out',None),allowed)
        self.assertEqual(self.external,[])

    def test_independent_stop_thread_retires_exact_original_task_no_duplicate(self):
        import threading
        self.s.start(DISPLAY);self.frame();self.s.task('show me a fictional demonstration')
        end=time.monotonic()+5;task=None
        while time.monotonic()<end:
            e=self.s.next_event(.2)
            if e and e['type']=='task.updated' and e['data']['state']=='active':task=e['data']['task_id'];break
        self.assertIsNotNone(task);out=[]
        worker=threading.Thread(target=lambda:out.extend([self.s.request_stop(),self.s.request_stop()]))
        worker.start();worker.join(.5);self.assertFalse(worker.is_alive());self.assertEqual(out,[True,False])
        with self.assertRaises(FreefallRetired):self.s.task('scroll down')
        self.s.stop() # owning actor clears its bookkeeping, does not send again
        end=time.monotonic()+5
        while time.monotonic()<end:
            status=self.s.task_outcome(task)
            if status and status['outcome']=='stopped':break
            time.sleep(.025)
        else:self.fail('original Stop did not settle')
        self.assertEqual(self.external,[])
