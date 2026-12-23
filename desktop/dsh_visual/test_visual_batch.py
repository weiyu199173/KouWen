"""One real-route batch boundary; pure synthetic evidence, never network."""
from dataclasses import replace
from concurrent.futures import ThreadPoolExecutor
import io
from threading import Event
from types import SimpleNamespace
import unittest
from PIL import Image
from desktop.control.loop import Frame
from desktop.dsh_visual.native import Surface
from desktop.dsh_visual.scope_relay import DeepSeekReceiver,Destination,BOTH
from desktop.dsh_visual.visual_batch import VisualBatch, GOAL, CONFIRMATION, FILES, MESSAGES


class VisualBatchTest(unittest.TestCase):
    def setUp(self):
        self.time=100.
        self.app=object()
        self.task=SimpleNamespace(task_id='a'*32,revision=1,goal=GOAL,original_goal=GOAL)
        self.surface=Surface(42,10,10,1,5,7)
        self.batch=VisualBatch(GOAL,CONFIRMATION,expected_surface=self.surface,
                               voice_check=lambda app,task:app is self.app and task is self.task,
                               clock=lambda:self.time,button=(0,0,4,4),marker=(6,6,2,2),before=(255,255,255),after=(0,128,0))
        self.provider=SimpleNamespace(real_batch_only=True,owned_window_only=True,point_then_input=False,
                                      destination=SimpleNamespace(batch=self.batch))
        self.scope=SimpleNamespace(mode='input',provider=self.provider,surface=self.surface,used=False,
                                   stop=Event(),active_until=190.,page_until=190.)
        self.attempt=SimpleNamespace(task=self.task,app=self.app,scope=self.scope,stop=Event())

    def bound(self):
        self.assertTrue(self.batch.bind(self.attempt,self.scope))
        self.scope.used=True
        self.assertFalse(self.batch.bind(self.attempt,self.scope))

    def frame(self,color='white'):
        data=io.BytesIO();Image.new('RGB',(10,10),color).save(data,'PNG')
        return Frame(data.getvalue(),10,10,self.surface.focus,self.time,target_scope=self.surface.witness())

    def complete(self,token,status=200):
        self.assertTrue(self.batch.wire_attempt(token,FILES))
        self.assertTrue(self.batch.wire_reply(token,FILES,status))
        self.assertTrue(self.batch.wire_attempt(token,MESSAGES))
        self.assertTrue(self.batch.wire_reply(token,MESSAGES,200))

    def test_exact_voice_scope_and_two_actual_request_slots_one_click(self):
        self.bound()
        f=self.frame();one=self.batch.begin_turn(self.task,f)
        self.assertIsNotNone(one)
        self.assertFalse(self.batch.wire_attempt(one,MESSAGES))
        # Two simultaneous tries cannot both acquire one Files slot.
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(lambda _:self.batch.wire_attempt(one,FILES),range(2))),[False,True])
        self.assertTrue(self.batch.wire_reply(one,FILES,200))
        self.assertTrue(self.batch.wire_attempt(one,MESSAGES))
        self.assertTrue(self.batch.wire_reply(one,MESSAGES,200))
        self.time+=1
        self.assertIsNone(self.batch.begin_turn(self.task,self.frame('red'))) # no click receipt
        self.assertFalse(self.batch.reserve_input(self.scope,f,{'action':'key'}))
        self.assertFalse(self.batch.proposal_allowed(self.scope,f,{'action':'done'}))
        self.assertFalse(self.batch.proposal_allowed(self.scope,f,{'action':'click','x':7,'y':7}))
        self.assertTrue(self.batch.proposal_allowed(self.scope,f,{'action':'click','x':1,'y':1}))
        self.assertTrue(self.batch.reserve_input(self.scope,f,{'action':'click','x':1,'y':1}))
        self.assertFalse(self.batch.reserve_input(self.scope,f,{'action':'click','x':1,'y':1}))
        self.assertTrue(self.batch.input_submitted(self.scope))
        self.assertIsNone(self.batch.begin_turn(self.task,self.frame('green'))) # same time
        self.time+=1
        self.assertIsNone(self.batch.begin_turn(self.task,self.frame())) # original pixels
        self.assertIsNone(self.batch.begin_turn(self.task,self.frame('red'))) # wrong marker
        two=self.batch.begin_turn(self.task,self.frame('green'))
        self.assertIsNotNone(two);self.complete(two,status=404)
        self.assertTrue(self.batch.proposal_allowed(self.scope,self.frame('green'),{'action':'done'}))
        self.assertIsNone(self.batch.begin_turn(self.task,self.frame('red')))
        self.assertFalse(self.batch.reserve_input(self.scope,self.frame('green'),{'action':'click','x':1,'y':1}))
        self.assertEqual(self.batch.report(),dict(model_decisions=2,files_attempted=2,messages_attempted=2,
            files_replies=2,messages_replies=2,input_attempted=True,input_submitted=True,retired=False))

    def test_unapproved_local_voice_and_target_never_bind(self):
        self.scope.surface=replace(self.surface,generation=99)
        self.assertFalse(self.batch.bind(self.attempt,self.scope));self.scope.surface=self.surface
        self.attempt.app=object();self.assertFalse(self.batch.bind(self.attempt,self.scope))
        self.assertIsNone(self.batch.begin_turn(self.task,self.frame()))
        self.assertEqual(self.batch.report()['files_attempted'],0)

    def test_expiry_stop_unknown_no_budget_refund(self):
        self.bound();first=self.batch.begin_turn(self.task,self.frame())
        self.assertTrue(self.batch.wire_attempt(first,FILES))
        self.assertFalse(self.batch.wire_attempt(first,FILES))
        self.assertFalse(self.batch.wire_reply(first,FILES,307))
        self.batch.revoke()
        self.assertFalse(self.batch.wire_attempt(first,MESSAGES))
        self.assertIsNone(self.batch.begin_turn(self.task,self.frame()))
        self.assertEqual(self.batch.report()['files_attempted'],1)
        self.assertEqual(self.batch.report()['files_replies'],0)
        self.assertEqual(self.batch.report()['messages_attempted'],0)

    def test_queued_write_after_stop_or_scope_switch_refused(self):
        self.bound();first=self.batch.begin_turn(self.task,self.frame())
        self.scope.stop.set()
        self.assertFalse(self.batch.wire_attempt(first,FILES));self.assertIsNone(self.batch.begin_turn(self.task,self.frame()))
        self.assertEqual(self.batch.report()['files_attempted'],0)

    def test_direct_relay_reflects_no_credential_in_split_text(self):
        self.bound();f=self.frame();first=self.batch.begin_turn(self.task,f)
        receiver=DeepSeekReceiver('synthetic-secret-not-a-real-key',batch=self.batch)
        # Only test reflection filter; no upstream() or network call.
        destination=Destination(443,BOTH,(10,10),'a'*64,'b'*64,'synthetic',__import__('time').monotonic()+5,('mock',1))
        relay=receiver.relay(destination,lambda *_:True,token=first)
        secret=b'data: {"delta":{"text":"synthetic-secret-"}}\n\ndata: {"delta":{"text":"not-a-real-key"}}\n'
        self.assertFalse(relay.wire_reply(MESSAGES,200,secret))
        self.assertNotIn('synthetic-secret',repr(receiver))
        relay.wire_failed();self.assertTrue(self.batch.report()['retired'])

