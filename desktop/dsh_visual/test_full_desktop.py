"""Actual original task owner, SQLite receipt and private Python pipe client.
All visual/device data below are fictional test peer bytes. No real compositor,
D-Bus, device, provider API, user data, process or desktop is used.
"""
import hashlib,io,os,sqlite3,tempfile,threading,time,unittest
from pathlib import Path
from PIL import Image
from desktop.assistant import Assistant,delegation
from desktop.native.linux_qa_pointer_release import QAPointerRelease
from .desktop_policy import DesktopPolicySample,protect_frame,admit_frame,_idle_event_interval,_new_idle_event
from .freefall_native import NativeFrame,NativeFreefallWorker
from .full_desktop import NativeDesktopCapability,DesktopDecision

# Fixture peer only, never in released native executable or launcher. Its
# dynamically requested actions and independently timed fictional frames
# exercise the actual inherited-pipe client and original durable admission.
PEER=r'''#!/usr/bin/python3
import sys,time,json
out=sys.stdout.buffer
n=0;color=20;task=None;unknown=UNKNOWN

def emit(msg,rgb=None):
 out.write(json.dumps(msg,separators=(',',':')).encode()+b'\n')
 if rgb is not None:out.write(rgb)
 out.flush()
def receive():return json.loads(sys.stdin.buffer.readline())
def frame(kind,q):
 global n
 n+=1;pts=time.monotonic_ns();r=bytes([color,100,120])*2000
 # Fixed protected top-left region in fictional RGB fixture, not a fixed task.
 emit(dict(kind=kind,id=q['id'],task=q['task'],revision=q['revision'],serial=17,pts_ns=pts,ordinal=n,width=50,height=40,geometry=[0,0,50,40],bytes=len(r)),r);return pts,n
emit({'kind':'ready_for_open','protocol':1})
opened=False
while True:
 q=receive();kind=q['kind'];ident=q.get('id')
 if kind=='stop':emit(dict(kind='closed',opened=opened,input_known=not unknown,stream_joined=True,portal_closed=True));break
 if kind=='open':opened=True;emit(dict(kind='opened',id=ident));continue
 base=dict(id=ident,task=q['task'],revision=q['revision'])
 if kind=='bind':task=q['task'];emit(dict(kind='bound',**base))
 elif kind=='unbind':task=None;emit(dict(kind='unbound',**base))
 elif kind=='observe':frame('observation',q)
 elif kind=='act':
  pts,ordinal=frame('review',q);r=receive()
  if r['kind']=='stop':emit(dict(kind='closed',opened=True,input_known=True,stream_joined=True,portal_closed=True));break
  assert r['kind']=='review' and r['pts_ns']==pts and r['ordinal']==ordinal
  if not r['allow']:emit(dict(kind='action_not_confirmed',**base));continue
  emit(dict(kind='write_gate',pts_ns=pts,ordinal=ordinal,**base));ack=receive()
  if ack['kind']=='stop':emit(dict(kind='closed',opened=True,input_known=True,stream_joined=True,portal_closed=True));break
  assert ack['kind']=='write_gate' and ack['pts_ns']==pts and ack['ordinal']==ordinal
  if not ack['allow']:emit(dict(kind='action_not_confirmed',**base));continue
  if unknown:emit(dict(kind='effect',state='unknown',**base));emit(dict(kind='action_not_confirmed',**base));continue
  color=(color+45)%255;emit(dict(kind='effect',state='submitted',**base));emit(dict(kind='submitted',after_pts_ns=time.monotonic_ns(),**base))
 else:raise RuntimeError('bad request')
'''

class FixturePolicy:
    def __init__(self):self.start=time.monotonic_ns();self.closed=False;self.approvals=0
    def authorize_once(self,current):self.approvals+=1;return current()
    def withdrawn(self):return self.closed
    def sample(self):return DesktopPolicySample(1,time.monotonic_ns(),self.start,(0,0,50,40),((0,0,5,5),),2,False,(5,5,45,35))
    def protect(self,f,pre,post):return protect_frame(f,pre,post)
    def admit(self,a,b,command,prior):return admit_frame(a,b,command,prior,self.sample())
    def close(self):self.closed=True;return True

class NativeDesktopTest(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory()));self.root.chmod(0o700)
        self.app=Assistant(self.root/'state.sqlite3');self.guard=QAPointerRelease(self.root)
        self.addCleanup(lambda:getattr(self.app,'_dsh_live_creator',None) and self.app._dsh_live_creator.close())
    def construct(self,unknown=False,configured=lambda:True):
        p=self.root/'fictional-native-peer';p.write_text(PEER.replace('UNKNOWN',repr(unknown)));p.chmod(0o700)
        digest=hashlib.sha256(p.read_bytes()).hexdigest();count=[];policy=FixturePolicy();conf=[];calls=[];progress=[];actions=[]
        def factory():
            count.append(1);return NativeFreefallWorker(p,digest)
        def ask_factory(app,task,stop,current):
            # Dynamic, content-free fictional goals select separate commands,
            # not a production canned operation. This tests original Task
            # identity and repeated actual journal admission across steps.
            choices=['click 25 20','press ctrl+tab','type "中文"','scroll 25 20 0 120','drag 20 20 40 30'] if task.goal=='fictional multi-app' else ([f'click {10+i} 20' for i in range(15)] if task.goal=='fictional many actions' else ['click 30 25'])
            def ask(png,facts,history):
                self.assertTrue(current());calls.append((task.task_id,facts,history))
                with Image.open(io.BytesIO(png)) as im:self.assertEqual(im.getpixel((1,1)),(0,0,0))
                prior='none' if not facts['after_action'] else 'verified'
                if choices:return DesktopDecision('action',prior,choices.pop(0),'')
                return DesktopDecision('done',prior,'','fictional result')
            return ask
        def review(app,task,command,post,current):actions.append(command);return current()
        cap=NativeDesktopCapability(self.app,worker_factory=factory,policy_factory=lambda:policy,
            confirm_once=lambda *a:conf.append(1) is None,ask_factory=ask_factory,review_action=review,configured=configured,release_guard=self.guard)
        self.addCleanup(lambda:(cap.close(),cap.join(3)))
        return cap,count,conf,policy,calls,actions
    def test_actual_task_journal_multiple_actions_two_tasks_one_grant(self):
        cap,count,conf,policy,calls,actions=self.construct()
        first=delegation.start(self.app,'fictional','fictional multi-app');a=cap.run(self.app,first,threading.Event(),progress=lambda stage:True)
        self.assertEqual(a.status,'needs_user_verification');self.assertTrue(a.task_released and a.permission_retained and a.model_done and a.readback_changed);self.assertEqual(a.receipts,('submitted',)*5)
        self.assertFalse(self.guard.absent())
        second=delegation.start(self.app,'fictional','fictional other');b=cap.run(self.app,second,threading.Event(),progress=lambda stage:True)
        self.assertEqual(b.receipts,('submitted',));self.assertTrue(b.permission_retained and b.task_released)
        self.assertEqual(count,conf);self.assertEqual(count,[1]);self.assertEqual(policy.approvals,1)
        self.assertEqual(len(actions),6);self.assertEqual(len(calls),8)
        with sqlite3.connect(self.app.path) as db:
            self.assertEqual(db.execute("SELECT task_id,state,count(*) FROM visual_input_receipt GROUP BY task_id,state ORDER BY count(*) DESC").fetchall(),[(first.task_id,'submitted',5),(second.task_id,'submitted',1)])
        cap.close();self.assertTrue(cap.join(5));self.assertTrue(self.guard.absent())
    def test_v5_single_shell_consent_reuses_same_grant_without_gtk(self):
        cap,count,gtk,policy,calls,actions=self.construct()
        seen=[]
        policy.shell_consent_available=lambda:True
        def authorize(app,task,current):
            self.assertIs(app,self.app);self.assertTrue(current())
            self.assertTrue(delegation.current(app,task));seen.append(task)
            return policy.authorize_once(current)
        policy.authorize_task=authorize
        first=delegation.start(self.app,'fictional','fictional other')
        a=cap.run(self.app,first,threading.Event(),progress=lambda stage:True)
        self.assertTrue(a.permission_retained and a.task_released);self.assertEqual(a.receipts,('submitted',))
        second=delegation.start(self.app,'fictional','fictional next')
        b=cap.run(self.app,second,threading.Event(),progress=lambda stage:True)
        self.assertEqual(b.receipts,('submitted',));self.assertEqual(seen,[first])
        self.assertFalse(gtk);self.assertEqual(count,[1]);self.assertEqual(policy.approvals,1)
        self.assertEqual(cap.setup_diagnostic(),{'stage':'task_ended','reason':'none','protocol':2})
    def test_cancelled_v5_never_opens_worker_and_unknown_cleanup_stays_closed(self):
        for known in (True,False):
            with self.subTest(known=known):
                cap,count,gtk,policy,*_=self.construct()
                policy.shell_consent_available=lambda:True
                policy.authorize_task=lambda app,task,current:False
                policy.setup_reason=lambda:'policy_cancelled'
                closed=[]
                policy.close=lambda:(closed.append(1) is None and known)
                task=delegation.start(self.app,'fictional','fictional cancelled')
                r=cap.run(self.app,task,threading.Event(),progress=lambda stage:True)
                self.assertEqual(r.admission_reason,'policy_cancelled')
                self.assertEqual(r.task_released,known);self.assertEqual(cap.available(),known)
                self.assertEqual(closed,[1]);self.assertFalse(count or gtk or r.receipts)
                self.assertTrue(self.guard.absent())
    def test_v5_policy_contract_displays_code_before_request_and_honors_cancel(self):
        from .desktop_policy import GnomeDesktopProtection
        p=object.__new__(GnomeDesktopProtection);p._policy_version=2;p._request_state='none';p._setup_reason='none'
        p._stopped=threading.Event();p.excluded=();events=[]
        def show(code,modal):
            self.assertTrue(modal);self.assertRegex(code,r'^[0-9A-F]{6}$');events.append('show');return True
        p.show_code=show
        def rpc(name,sig,params,out):
            self.assertEqual((name,sig,out),('RequestDesktopPolicyV2','(sassb)','(b)'))
            self.assertEqual(params[2:],('fictional local goal',False));events.append('request');return (True,)
        p._call=rpc
        p._state=lambda:({'phase':'retired'},0,0)
        self.assertFalse(p.authorize_once(lambda:True,goal='fictional local goal'))
        self.assertEqual(events,['show','request']);self.assertEqual(p.setup_reason(),'policy_cancelled')
        self.assertFalse(p.authorize_once(lambda:True,goal='fictional local goal'))
        self.assertEqual(events,['show','request'])
    def test_user_policy_stop_after_completed_task_releases_retained_grant(self):
        cap,_,_,policy,_,_=self.construct();task=delegation.start(self.app,'fictional','fictional other');r=cap.run(self.app,task,threading.Event(),progress=lambda stage:True)
        self.assertTrue(r.permission_retained);self.assertTrue(cap.permission_state()['permission_active']);self.assertFalse(cap.permission_state()['operation_active'])
        policy.closed=True
        until=time.monotonic()+4
        while not self.guard.absent() and time.monotonic()<until:time.sleep(.03)
        self.assertTrue(self.guard.absent());self.assertFalse(cap.permission_active());self.assertFalse(cap.available())

    def test_idle_permission_retires_on_actual_original_profile_replacement(self):
        cap,*_=self.construct(configured=lambda:self.app._profile_file_current(self.app.path))
        task=delegation.start(self.app,'fictional','fictional other');r=cap.run(self.app,task,threading.Event(),progress=lambda stage:True)
        self.assertTrue(r.permission_retained);self.assertTrue(cap.permission_active());self.assertFalse(self.guard.absent())
        # Same bytes, different actual owner incarnation: no new visual task,
        # no old owner authority needed to stop and release the native grant.
        replacement=self.root/'fictional-replacement';replacement.write_bytes(self.app.path.read_bytes());os.replace(replacement,self.app.path)
        self.assertFalse(self.app._profile_file_current(self.app.path))
        until=time.monotonic()+4
        while not self.guard.absent() and time.monotonic()<until:time.sleep(.03)
        self.assertTrue(self.guard.absent());self.assertFalse(cap.permission_active());self.assertFalse(cap.available())

    def test_many_actual_original_receipts_reach_provider_without_cutoff(self):
        cap,created,confirmed,policy,calls,actions=self.construct();task=delegation.start(self.app,'fictional','fictional many actions')
        result=cap.run(self.app,task,threading.Event(),progress=lambda stage:True)
        self.assertEqual(result.receipts,('submitted',)*15);self.assertEqual(created,confirmed);self.assertEqual(len(actions),15)
        self.assertEqual(len(calls[-1][2]),15);self.assertEqual(calls[-1][2][-1]['command'],'click 24 20')
        with sqlite3.connect(self.app.path) as db:self.assertEqual(db.execute('SELECT count(*) FROM visual_input_receipt WHERE task_id=?',(task.task_id,)).fetchone(),(15,))

    def test_unknown_native_effect_keeps_original_receipt_and_seat_marker(self):
        cap,*_=self.construct(unknown=True);task=delegation.start(self.app,'fictional','fictional other');r=cap.run(self.app,task,threading.Event(),progress=lambda stage:True)
        self.assertTrue(r.uncertain_input);self.assertEqual(r.receipts,('unknown',));self.assertFalse(r.permission_retained);self.assertFalse(cap.available());self.assertFalse(self.guard.absent())
        with sqlite3.connect(self.app.path) as db:self.assertEqual(db.execute('SELECT state FROM visual_input_receipt WHERE task_id=?',(task.task_id,)).fetchall(),[('unknown',)])
    def test_idle_activity_interval_never_labels_overlapping_clock_as_takeover(self):
        before=_idle_event_interval(2_000_000_000,2_001_000_000,1000)
        same=_idle_event_interval(3_000_000_000,3_001_000_000,2000)
        new=_idle_event_interval(3_000_000_000,3_001_000_000,20)
        self.assertFalse(_new_idle_event(before,same));self.assertTrue(_new_idle_event(before,new))
        self.assertFalse(_new_idle_event(None,new))

    def _fresh_review_fixture(self, *, obstacle):
        cap,_,_,policy,calls,actions=self.construct()
        decisions=[];prompts=[];events=[]
        def ask_factory(app,task,stop,current):
            def ask(png,facts,history):
                self.assertTrue(current());prompts.append((facts['ordinal'],history))
                # New model decision after an explicitly refused operation.
                # It is deliberately a DIFFERENT target and never old replay.
                if len(prompts)==1:choice='click 25 20'
                elif len(prompts)==2:choice='click 30 25'
                else:return DesktopDecision('done','verified','','new observation verified')
                decisions.append(choice);return DesktopDecision('action','none',choice)
            return ask
        cap._ask_factory=ask_factory
        if obstacle=='policy_epoch':
            from .desktop_policy import GnomeDesktopProtection
            p=object.__new__(GnomeDesktopProtection)
            p._stopped=threading.Event();p._review_reason='none'
            epoch=[1,time.monotonic_ns()]
            def sample():return DesktopPolicySample(epoch[0],time.monotonic_ns(),epoch[1],(0,0,50,40),((0,0,5,5),),2,False,(5,5,45,35))
            p.sample=sample;policy.sample=sample;policy.admit=p.admit
            if hasattr(p,'review_reason'):policy.review_reason=p.review_reason
            def progress(stage):
                events.append(stage)
                if stage=='reviewing' and events.count(stage)==1:
                    epoch[:]=[2,time.monotonic_ns()]
                return True
        elif obstacle in ('native_frame','repeat_native'):
            # Actual original pipe client sees a native exact pre-write refusal
            # AFTER a positive local target review; no write_gate or ledger
            # request. Peer verifies next observe is newer than rejected review.
            peer=self.root/'fictional-native-peer'
            script=PEER.replace('UNKNOWN','False').replace('n=0;color=20','refused=0;barrier=0;n=0;color=20')
            script=script.replace("elif kind=='observe':frame('observation',q)","elif kind=='observe':\n  assert q['after_min_pts_ns']>=barrier;frame('observation',q)")
            condition='True' if obstacle=='repeat_native' else 'refused==0'
            script=script.replace("  emit(dict(kind='write_gate',pts_ns=pts,ordinal=ordinal,**base));ack=receive()",f"  if {condition}:\n   refused+=1;barrier=pts;emit(dict(kind='action_not_confirmed',**base));continue\n  emit(dict(kind='write_gate',pts_ns=pts,ordinal=ordinal,**base));ack=receive()")
            peer.write_text(script);digest=hashlib.sha256(peer.read_bytes()).hexdigest()
            cap._factory=lambda:NativeFreefallWorker(peer,digest)
            def progress(stage):events.append(stage);return True
        else:
            # A genuine root owner gate rejects; no re-ask or physical write.
            cap._review=lambda *a:False
            def progress(stage):events.append(stage);return True
        task=delegation.start(self.app,'fictional','fictional revised observation')
        r=cap.run(self.app,task,threading.Event(),progress=progress)
        with sqlite3.connect(self.app.path) as db:
            rows=db.execute("SELECT state FROM visual_input_receipt WHERE task_id=? ORDER BY step",(task.task_id,)).fetchall()
        return r,prompts,decisions,rows,cap.setup_diagnostic(),events
    def test_current_focus_refusal_gets_one_actual_reobservation_and_new_visible_pointer(self):
        from .desktop_policy import GnomeDesktopProtection
        cap,_,_,policy,*_=self.construct();p=object.__new__(GnomeDesktopProtection)
        p._stopped=threading.Event();p._review_reason='none'
        def sample():return DesktopPolicySample(1,time.monotonic_ns(),policy.start,(0,0,50,40),((0,0,5,5),),0,False,None)
        p.sample=sample;policy.sample=sample;policy.admit=p.admit;policy.review_reason=p.review_reason
        prompts=[];actual=[]
        def ask_factory(app,task,stop,current):
            def ask(png,facts,history):
                prompts.append((facts.copy(),history))
                if len(prompts)==1:return DesktopDecision('action','none','press super','')
                if len(prompts)==2:return DesktopDecision('action','none','click 30.5 25.5','')
                return DesktopDecision('done','verified','','fictional new view')
            return ask
        cap._ask_factory=ask_factory;cap._review=lambda a,t,c,p,current:(actual.append(c) is None and current())
        task=delegation.start(self.app,'fictional','fictional open visible app')
        r=cap.run(self.app,task,threading.Event(),progress=lambda stage:True)
        self.assertEqual(r.receipts,('not_sent','submitted'));self.assertEqual(actual,['click 30 26'])
        self.assertEqual([f['ordinal'] for f,h in prompts],[1,3,5])
        self.assertEqual(prompts[1][0]['review_refusal'],'keyboard_focus_unavailable')
        self.assertEqual(prompts[1][1],());self.assertEqual(prompts[2][1],({'state':'submitted','command':'click 30 26'},))
        self.assertTrue(r.model_done and r.readback_changed and r.task_released and r.permission_retained)
        with sqlite3.connect(self.app.path) as db:
            self.assertEqual(db.execute("SELECT state FROM visual_input_receipt WHERE task_id=?",(task.task_id,)).fetchall(),[('submitted',)])

    def test_repeating_same_protected_proposal_after_correction_stays_unsent(self):
        from .desktop_policy import GnomeDesktopProtection
        cap,_,_,policy,*_=self.construct();p=object.__new__(GnomeDesktopProtection)
        p._stopped=threading.Event();p._review_reason='none';p.sample=policy.sample;policy.admit=p.admit;policy.review_reason=p.review_reason
        prompts=[]
        def ask_factory(app,task,stop,current):
            def ask(png,facts,history):
                prompts.append(facts.copy())
                return DesktopDecision('action','none','click 1 2','')
            return ask
        cap._ask_factory=ask_factory
        task=delegation.start(self.app,'fictional','fictional protected point')
        r=cap.run(self.app,task,threading.Event(),progress=lambda stage:True)
        self.assertEqual(len(prompts),2);self.assertEqual(prompts[1]['review_refusal'],'pointer_protected_target')
        self.assertEqual(r.receipts,('not_sent',));self.assertEqual(r.admission_reason,'pointer_protected_target')
        self.assertTrue(r.task_released and r.permission_retained and not r.uncertain_input)
        with sqlite3.connect(self.app.path) as db:self.assertEqual(db.execute("SELECT count(*) FROM visual_input_receipt WHERE task_id=?",(task.task_id,)).fetchone(),(0,))

    def test_actual_policy_distinguishes_fixed_reasons_and_native_decimal_rounding(self):
        from .desktop_policy import review_frame_reason,canonical_pointer_command
        now=time.monotonic_ns()
        f=NativeFrame(17,1,now,(0,0,50,40),50,40,bytes([22,33,44])*2000)
        p=DesktopPolicySample(1,now,now-1,(0,0,50,40),((0,0,5,5),(20,15,3,3)),0,False,None)
        for command,reason in [('press super','keyboard_focus_unavailable'),('type "fictional"','keyboard_focus_unavailable'),
                ('click 2','pointer_syntax_invalid'),('click 50 20','pointer_outside_observation'),
                ('click 2 2','pointer_protected_target'),('drag 15 15 30 15','pointer_protected_drag'),
                ('open "fictional"','action_kind_unsupported'),('click 30.5 25.5','none')]:
            self.assertEqual(review_frame_reason(f,f,command,p,p),reason)
        masked=DesktopPolicySample(1,now,now-1,p.monitor,p.masks,2,True,(0,0,5,5))
        self.assertEqual(review_frame_reason(f,f,'press ctrl+tab',masked,masked),'keyboard_focus_protected')
        self.assertEqual(canonical_pointer_command('click 30.5 25.5'),'click 30 26')
        self.assertIsNone(canonical_pointer_command('click 1e2 2'))
        overview=DesktopPolicySample(1,now,now-1,p.monitor,p.masks,0,False,None,True)
        self.assertEqual(review_frame_reason(f,f,'type "fictional"',overview,overview),'keyboard_focus_unavailable')
        self.assertEqual(review_frame_reason(f,f,'press escape',overview,overview),'none')

    def test_actual_policy_epoch_refusal_discards_old_decision_and_observes_again(self):
        r,prompts,decisions,rows,diag,events=self._fresh_review_fixture(obstacle='policy_epoch')
        self.assertEqual(r.receipts,('not_sent','submitted'))
        self.assertEqual(r.status,'needs_user_verification')
        self.assertEqual([x[0] for x in prompts],[1,3,5])
        self.assertEqual(prompts[1][1],());self.assertEqual(prompts[2][1],({'state':'submitted','command':'click 30 25'},))
        self.assertEqual(rows,[('submitted',)]);self.assertEqual(decisions,['click 25 20','click 30 25'])
        self.assertTrue(r.task_released and r.permission_retained and r.readback_changed and r.model_done)
    def test_native_pre_write_refusal_requires_new_frame_and_distinct_proposal(self):
        r,prompts,decisions,rows,diag,events=self._fresh_review_fixture(obstacle='native_frame')
        self.assertEqual(r.receipts,('not_sent','submitted'))
        self.assertEqual([x[0] for x in prompts],[1,3,5])
        self.assertEqual(rows,[('submitted',)]);self.assertEqual(prompts[1][1],())
        self.assertEqual(decisions,['click 25 20','click 30 25'])
    def test_same_pre_write_obstacle_stops_without_input_or_third_model_call(self):
        r,prompts,decisions,rows,diag,events=self._fresh_review_fixture(obstacle='repeat_native')
        self.assertEqual(r.receipts,('not_sent','not_sent'));self.assertEqual(r.status,'stale_review')
        self.assertEqual(len(prompts),2);self.assertEqual(rows,[])
        self.assertTrue(r.task_released and r.permission_retained and not r.uncertain_input)
        self.assertEqual(r.admission_reason,'native_before_write_gate')
        self.assertEqual(diag,{'stage':'action_not_sent','reason':'native_before_write_gate','protocol':1})
    def test_root_review_denial_never_reobserves_or_exposes_target(self):
        r,prompts,decisions,rows,diag,events=self._fresh_review_fixture(obstacle='root')
        self.assertEqual(r.receipts,('not_sent',));self.assertEqual(r.status,'stale_review')
        self.assertEqual(len(prompts),1);self.assertEqual(rows,[])
        self.assertEqual(r.admission_reason,'root_review_denied')
        self.assertEqual(diag['reason'],'root_review_denied')
        self.assertNotIn('click',str(diag));self.assertNotIn('fictional',str(diag))

    def test_real_protection_epoch_and_mask_refuse_stale_or_protected_point(self):
        p=FixturePolicy();pre=p.sample();f=NativeFrame(17,1,pre.sampled_ns+1,(0,0,50,40),50,40,bytes([222,33,44])*2000);post=DesktopPolicySample(1,f.pts_ns+1,p.start,pre.monitor,pre.masks,pre.focus,pre.focus_masked,pre.focus_rect)
        png=protect_frame(f,pre,post);self.assertIsNotNone(png)
        im=Image.open(io.BytesIO(png));self.assertEqual(im.getpixel((2,2)),(0,0,0));self.assertEqual(im.getpixel((20,20)),(222,33,44))
        changed=DesktopPolicySample(2,post.sampled_ns+1,post.sampled_ns,post.monitor,post.masks,post.focus,False,post.focus_rect)
        self.assertIsNone(protect_frame(f,pre,changed));self.assertFalse(admit_frame(f,f,'click 2 2',post,post));self.assertTrue(admit_frame(f,f,'click 20 20',post,post))
