"""Actual native inherited-pipe + original local command adapter recovery.

The mocked protocol peer supplies only original command IDs and terminal
events. Its click commands still run through the real native receipt/worker
gate. No actual desktop, outside model or user data is involved.
"""
import sqlite3,threading,time,unittest
import importlib.util
if importlib.util.find_spec("freefall") is None:
    raise unittest.SkipTest("original runtime not installed")
from desktop.assistant import delegation
from .test_full_desktop import NativeDesktopTest as native_fixture
from .freefall_brain_client import FreefallDesktopAsk

class _OriginalProtocolPeer:
    def __init__(self,fail_after_refusal=False):
        self.clock_origin_ns=time.monotonic_ns();self.capabilities=()
        self.seq=0;self.mode='drive';self.sent=0;self.events=['active'];self.results=[]
        self.closed=False;self.fail_after_refusal=fail_after_refusal
    def start(self,*args,**kw):self.mode=kw['mode'];return {'provider':'synthetic-original'}
    def observe(self,*args,**kw):self.seq+=1;return self.seq
    def task(self,*args,**kw):pass
    def parse_line(self,line,width,height):
        from freefall.commands import parse_line
        return parse_line(line,width=width,height=height)
    def next_event(self,timeout=.15):
        if self.events:
            event=self.events.pop(0)
            if event=='active':return {'type':'task.updated','data':{'task_id':1,'state':'active'}}
            if event=='done':return {'type':'task.updated','data':{'task_id':1,'state':'done'}}
            if event=='rest':return {'type':'computer.label.updated','data':{'label':'Listening'}}
            if event=='error':return {'type':'error','data':{'code':'stuck','message':'private hypothetical text must never surface'}}
            if event=='command':
                self.sent+=1
                return {'type':'computer.commands','data':{'cmds':[{'cmd_id':f'command-{self.sent}','mode':self.mode,'frame_seq':self.seq,'line':'click 30 25'}]}}
        elif self.sent==0:
            self.events.append('command')
            return self.next_event(timeout)
        return None
    def command_result(self,cmd,state,**kw):
        self.results.append((cmd,state,self.seq))
        if state=='not_sent':self.events.append('error' if self.fail_after_refusal else 'command')
        elif state=='submitted':self.events.extend(('done','rest'))
        return True
    def confirm(self,*args,**kw):raise AssertionError('no additional confirmation')
    def task_outcome(self,tid):return {'task_id':tid,'state':'done','outcome':'completed','origin':'user'}
    def stop(self,*args,**kw):pass
    def request_stop(self,*args,**kw):return True
    def close(self):self.closed=True

class OriginalNativeRefusalFlow(unittest.TestCase):
    setUp=native_fixture.setUp
    construct=native_fixture.construct

    def scenario(self,fail=False):
        cap,count,conf,policy,calls,actions=self.construct()
        prior=policy.admit;reviews=[]
        def review(old,new,cmd,post):
            reviews.append((new.pts_ns,new.ordinal))
            if len(reviews)<=2:return False
            return prior(old,new,cmd,post)
        policy.admit=review
        policy.review_reason=lambda:'policy_epoch_changed'
        peer=_OriginalProtocolPeer(fail)
        def factory(app,task,stop,current):
            return FreefallDesktopAsk(peer,task,stop,current,recipient_current=lambda created,live:live())
        cap._ask_factory=factory
        task=delegation.start(self.app,'fictional','fictional current target')
        r=cap.run(self.app,task,threading.Event(),progress=lambda _:True)
        with sqlite3.connect(self.app.path) as db:
            rows=db.execute("SELECT state FROM visual_input_receipt WHERE task_id=?",(task.task_id,)).fetchall()
        return r,cap.result_diagnostic(),peer,reviews,actions,rows

    def test_original_known_prewrite_refusal_continues_new_native_command_ids(self):
        r,diag,peer,reviews,actions,rows=self.scenario()
        self.assertEqual(r.receipts,('not_sent','not_sent','submitted'),(r,diag,peer.results))
        self.assertEqual(r.status,'needs_user_verification')
        self.assertEqual([v[:2] for v in peer.results],[('command-1','not_sent'),('command-2','not_sent'),('command-3','submitted')])
        self.assertEqual(len(actions),1)
        self.assertEqual([x for x in rows if x==('submitted',)],[('submitted',)])
        self.assertEqual(diag['native_refusal'],'policy_epoch_changed')
        self.assertTrue(diag['submitted'])
        self.assertEqual(diag['provider_failure'],'none')
        self.assertEqual(sorted(set(v[0] for v in reviews)),[v[0] for v in reviews])
        self.assertTrue(r.task_released and r.permission_retained)

    def test_known_native_denial_and_later_original_brain_failure_are_both_preserved(self):
        r,diag,peer,reviews,actions,rows=self.scenario(True)
        self.assertEqual(r.receipts,('not_sent',),(r,diag,peer.results))
        self.assertFalse(actions or [x for x in rows if x==('submitted',)])
        self.assertEqual(diag['native_effect'],'not_sent')
        self.assertEqual(diag['native_refusal'],'policy_epoch_changed')
        self.assertEqual(diag['provider_failure'],'original_brain_stuck')
        self.assertEqual(r.admission_reason,'original_brain_stuck')
        self.assertFalse(diag['submitted'])
        self.assertTrue(r.task_released and r.permission_retained)
        self.assertNotIn('private hypothetical text',repr(diag))
