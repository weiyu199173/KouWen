"""Original v1 transport and protected local command mapping, no devices or API."""
import io
import json
import threading
import time
import unittest
from collections import deque
from types import SimpleNamespace

from PIL import Image
from freefall.config import Config
from desktop.assistant.freefall_brain import FreefallOwnedBrain,FreefallSession,FreefallUnavailable
from .desktop_policy import DesktopPolicySample
from .freefall_brain_client import FreefallDesktopAsk,_Witness
from .freefall_native import NativeFrame,NativeUnavailable

class Wire:
    def __init__(self):self.sent=[];self.events=deque()
    def send(self,data):self.sent.append(data)
    def recv(self,timeout=None):
        if not self.events:raise TimeoutError()
        return self.events.popleft()
    def emit(self,kind,data,who='owned-session'):
        self.events.append(json.dumps(dict(type=kind,id='fixture-event',session=who,ts=1,data=data)))
    def replies(self):
        return [json.loads(x) for x in self.sent if isinstance(x,str) and json.loads(x)['type']=='computer.command.results']
    def close(self):pass

class MappingTest(unittest.TestCase):
    def setUp(self):
        self.brain=FreefallOwnedBrain(Config(provider='fake:fixture',decider='local',stt='off',log_sessions=False))
        self.session=FreefallSession(self.brain,lambda:True)
        self.wire=Wire();self.session.socket=self.wire;self.session.session_id='owned-session';self.session.mode='drive'
        self.addCleanup(self.session.close)
        self.ask=FreefallDesktopAsk(self.session,SimpleNamespace(goal='fictional desktop task'),threading.Event(),lambda:True,recipient_current=lambda *_:True)
        im=Image.new('RGB',(68,50),(80,100,120));self.rgb=im.tobytes()
        out=io.BytesIO();im.save(out,format='JPEG');self.jpeg=out.getvalue()
        out=io.BytesIO();im.save(out,format='PNG');self.png=out.getvalue()
        self.geometry=(0,0,68,50)
    def row(self,seq,cmd_id='c_000000000001'):
        return dict(cmd_id=cmd_id,line='click 40 30',seq=seq,frame_seq=seq,mode='drive')
    def observation(self,num):
        pts=time.monotonic_ns()
        self.session.observe(self.jpeg,68,50,num,captured=self.session.current_ts(pts))
        policy=DesktopPolicySample(1,time.monotonic_ns(),self.session.clock_origin_ns,self.geometry,(),1,False,self.geometry)
        return _Witness(1,num,pts,self.geometry,68,50,self.png,policy)
    def event(self,row,who='owned-session'):
        self.wire.emit('computer.commands',{'cmds':[row]},who)
        return self.session.next_event()
    def accept(self,row,witness):
        event=self.event(row);self.ask._commands.extend(event['data']['cmds'])
        return self.ask._next_command(witness,'none',())
    def negative(self):
        replies=self.wire.replies();self.assertEqual(len(replies),1)
        row=replies[0]['data']['results'][0]
        self.assertEqual((row['ok'],row.get('error')),(False,'no_frame_mapping'))
        self.assertNotIn('observed',row);self.assertFalse(self.session._pending)
        self.assertIsNone(self.ask._pending)
    def test_old_issued_frame_after_transport_ring_eviction_gets_original_negative_receipt(self):
        first=self.observation(1)
        for i in range(2,34):latest=self.observation(i)
        self.assertIsNone(self.session.source_ordinal(1))
        row=self.row(1);event=self.event(row)
        self.assertIn(row['cmd_id'],self.session._receipt_only)
        with self.assertRaises(FreefallUnavailable):
            self.session.command_result(row['cmd_id'],'submitted',at=self.session._now())
        self.assertEqual(self.wire.replies(),[])
        self.ask._commands.extend(event['data']['cmds'])
        self.assertIsNone(self.ask._next_command(latest,'none',()))
        self.negative();self.assertEqual(self.session._receipt_only,set())
        # Exact new original command mapped to current frame still works;
        # no old action was remapped or posted.
        self.ask._frames[33]=latest
        d=self.accept(self.row(33,'c_000000000002'),latest)
        self.assertEqual(d.kind,'action');self.assertEqual(d.command,'click 40 30')
    def test_adapter_ring_eviction_while_session_mapping_retained_is_also_negative(self):
        first=self.observation(1);latest=self.observation(2)
        self.assertEqual(self.session.source_ordinal(1),1)
        self.ask._frames[2]=latest
        self.assertIsNone(self.accept(self.row(1),latest));self.negative()
    def test_foreign_unissued_future_invalid_and_duplicate_never_gain_receipt_authority(self):
        latest=self.observation(1)
        for i,seq in enumerate((0,-1,True,2)):
            with self.assertRaises(FreefallUnavailable):self.event(self.row(seq,'c_invalid_'+str(i)))
        with self.assertRaises(FreefallUnavailable):self.event(self.row(1),'other-session')
        self.assertEqual(self.wire.replies(),[])
        actual=self.row(1);self.event(actual)
        with self.assertRaises(FreefallUnavailable):self.event(actual)
        self.assertIn(actual['cmd_id'],self.session._pending)
        self.assertEqual(self.wire.replies(),[])

    def test_actual_structured_original_fault_is_fixed_reason_without_wire_text(self):
        self.ask._started=True;self.ask._processed=1
        pts=time.monotonic_ns();policy=DesktopPolicySample(1,time.monotonic_ns(),self.session.clock_origin_ns,self.geometry,(),1,False,self.geometry)
        frame=NativeFrame(1,1,pts,self.geometry,68,50,self.rgb)
        self.ask.native_observation(frame,policy)
        self.wire.emit('error',{'code':'task','message':'PRIVATE_FIXTURE_SHOULD_NEVER_LEAK'})
        with self.assertRaises(NativeUnavailable) as err:
            self.ask(self.png,dict(width=68,height=50,ordinal=1,after_action=False),())
        self.assertEqual(self.ask.failure_reason(err.exception),'original_brain_task')
        self.assertNotIn('PRIVATE_FIXTURE',str(err.exception))
        pts=time.monotonic_ns();policy=DesktopPolicySample(1,time.monotonic_ns(),self.session.clock_origin_ns,self.geometry,(),1,False,self.geometry)
        self.ask.native_observation(NativeFrame(1,2,pts,self.geometry,68,50,self.rgb),policy)
        self.wire.emit('error',{'code':'PRIVATE_CODE_FIXTURE','message':'PRIVATE_FIXTURE_SHOULD_NEVER_LEAK'})
        with self.assertRaises(NativeUnavailable) as err:
            self.ask(self.png,dict(width=68,height=50,ordinal=2,after_action=False),())
        self.assertEqual(self.ask.failure_reason(err.exception),'original_brain_error')

    def test_actual_fixed_official_stream_marker_only_no_private_wire_message(self):
        from .freefall_brain_client import original_brain_failure
        prefix='Model call failed (deepseek:deepseek-flash): HTTP '
        src=' from 127.0.0.1: kouwen_freefall:'
        for code,msg,expected in (
            ('error',prefix+'403'+src+'official_authorization_unconfirmed','provider_authorization_unconfirmed'),
            ('error',prefix+'429'+src+'upstream_http_429','original_provider_http_429'),
            ('error',prefix+'503'+src+'upstream_sse_unconfirmed','original_provider_sse_unconfirmed'),
            ('error',prefix+'413'+src+'body_limit','original_provider_body_limit'),
            ('error',prefix+'403'+src+'official_authorization_unconfirmed PRIVATE','original_brain_error'),
            ('error',prefix+'403'+src+'upstream_http_429','original_brain_error'),
            ('error',prefix+'403'+src+'private_user_message','original_brain_error'),
            ('task',prefix+'403'+src+'official_authorization_unconfirmed','original_brain_task'),
        ):
            self.assertEqual(original_brain_failure(dict(code=code,message=msg)),expected)
        self.ask._started=True;self.ask._processed=1
        pts=time.monotonic_ns();policy=DesktopPolicySample(1,time.monotonic_ns(),self.session.clock_origin_ns,self.geometry,(),1,False,self.geometry)
        frame=NativeFrame(1,1,pts,self.geometry,68,50,self.rgb)
        self.ask.native_observation(frame,policy)
        self.wire.emit('error',{'code':'error','message':prefix+'403'+src+'official_authorization_unconfirmed'})
        with self.assertRaises(NativeUnavailable) as err:
            self.ask(self.png,dict(width=68,height=50,ordinal=1,after_action=False),())
        self.assertEqual(self.ask.failure_reason(err.exception),'provider_authorization_unconfirmed')
