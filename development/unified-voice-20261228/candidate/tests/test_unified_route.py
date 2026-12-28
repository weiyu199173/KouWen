import json, unittest
from dataclasses import replace
from freefall.providers.base import StreamTiming
from computer_engine.runtime.frame_contract import FrameIdentity, FrameMapping
from computer_engine.runtime.unified_route import Binding, Authority, DecisionTurn

class Provider:
    name='deepseek:deepseek-flash'
    strict_action_stream=True
    def __init__(self): self.timing=StreamTiming(request_start=1,headers_at=2,first_token_at=3)
    def finish(self,**kw):
        self.timing.done_at=4; self.timing.terminal_event=True
        self.timing.complete_body=True;self.timing.full_completion_verified=True
        for k,v in kw.items():setattr(self.timing,k,v)

def frame():
    return FrameIdentity(owner_generation=5,capture_epoch=7,scope_ref='scope-a',
       source_ref='screen-a',clock_ref='clock-a',frame_seq=9,captured_ns=10,
       mapping=FrameMapping('display-a',1,1920,1080,960,540,(0.,0.,1920.,1080.)),
       content_sha256='ab'*32)
def binding(**kw):
    fields=dict(profile_ref="profile",task_id="task",revision=1,utterance_id="utterance",
         utterance_revision=2,source_epoch=3,authority_epoch=4,owner_generation=5,
         request_id="request",provider_name=Provider.name,deadline_ns=1000,
         final_text="打开浏览器收藏网页",project_ref="project")
    fields.update(kw);return Binding(**fields)
def enc(r,**kw):return json.dumps(dict(v=1,route=r,**kw),ensure_ascii=False)+"\n"
A=enc('A',disposition='ready')+'你好。'
C=enc('C',relation='new',goal='打开浏览器',proposal='click 500 500')
D=enc('D',relation='continue',goal='继续分析')
def auth(b,**kw):
    f=dict(model_allowed=True,image_allowed=True,computer_allowed=True,input_allowed=True,dsh_allowed=True,dsh_create_allowed=True)
    f.update(kw);return Authority(b,**f)
def finish(s,b=None,**terminal):
    p=Provider();t=DecisionTurn(b or binding());t.feed(p,s);p.finish(**terminal);return t,t.finish(p,exhausted=True)

class RouteTests(unittest.TestCase):
    def test_a_every_split(self):
        b=binding(dsh_session_ref='old-session')
        for i in range(len(A)+1):
            p=Provider();t=DecisionTurn(b)
            self.assertEqual(t.feed(p,A[:i])+t.feed(p,A[i:]),'你好。')
            self.assertIsNone(t.claim(auth(b),now_ns=1))
            p.finish();self.assertEqual(t.finish(p,exhausted=True).answer,'你好。')
            self.assertIsNone(t.claim(auth(b),now_ns=2).dsh_session_ref)
            self.assertIsNone(t.claim(auth(b),now_ns=3))
    def test_c_witness_reentrant_no_duplicate(self):
        b=binding(frame_identity=frame());t,d=finish(C,b)
        self.assertEqual(d.proposal,'click 500 500')
        # Intentionally reenter the parser property from the owner callback.
        claim=t.claim(auth(b,accepted_relation='new'),now_ns=1,
                      frame_current=lambda f:f==b.frame_identity and t.route_hint=='C')
        self.assertEqual(claim.origin,'model')
        self.assertIsNone(t.claim(auth(b,accepted_relation='new'),now_ns=1,frame_current=lambda _:True))
    def test_c_denials(self):
        for field in ['image_allowed','computer_allowed','input_allowed']:
            b=binding(frame_identity=frame());t,_=finish(C,b)
            self.assertIsNone(t.claim(auth(b,accepted_relation='new',**{field:False}),now_ns=1,frame_current=lambda _:True))
            self.assertIsNone(t.claim(auth(b,accepted_relation='new'),now_ns=1,frame_current=lambda _:True))
        b=binding();t,_=finish(C,b)
        self.assertIsNone(t.claim(auth(b,accepted_relation='new'),now_ns=1,frame_current=lambda _:True))
        b=binding(frame_identity=frame());t,_=finish(C,b)
        self.assertIsNone(t.claim(auth(b,accepted_relation='new'),now_ns=1,frame_current=lambda _:False))
    def test_d_preserves_session(self):
        b=binding(dsh_session_ref='session-one');t,_=finish(D,b)
        self.assertEqual(t.claim(auth(b,accepted_relation='continue'),now_ns=1).dsh_session_ref,'session-one')
        b=binding();t,_=finish(D,b)
        self.assertIsNone(t.claim(auth(b,accepted_relation='continue'),now_ns=1))
        t,_=finish(enc('D',relation='new',goal='new'),b)
        self.assertIsNone(t.claim(auth(b,accepted_relation='new',dsh_create_allowed=False),now_ns=1))
    def test_stale_and_unknown(self):
        b=binding(dsh_session_ref='session-one')
        for k,v in [('revision',2),('authority_epoch',9),('source_epoch',9),('request_id','other'),('dsh_session_ref','other')]:
            t,_=finish(D,b)
            self.assertIsNone(t.claim(auth(replace(b,**{k:v}),accepted_relation='continue'),now_ns=1))
        t,_=finish(A,b);self.assertIsNone(t.claim(auth(b),now_ns=1000))
        for kw in [dict(terminal_event=False),dict(truncated=True),dict(cut_reason='bad'),dict(done_at=None),dict(done_at=2),dict(complete_body=False),dict(full_completion_verified=False)]:
            t,d=finish(A,b,**kw);self.assertIsNone(d);self.assertIsNone(t.claim(auth(b),now_ns=1))
    def test_malformed_and_extra_action(self):
        for s in ['```json\n'+A,'{"v":1,"route":"A","route":"A","disposition":"ready"}\ntext',
            enc('D',relation='new',goal='x',session='fake'), C+D, C.rstrip('\n'),enc('C',relation='new',goal='x',proposal='click 1 2\nclick 2 3'),
            enc('A',disposition='ready')+'x'*16385,enc('A',disposition='ready'),enc('X',goal='x')]:
            t,d=finish(s);self.assertIsNone(d);self.assertIsNone(t.claim(auth(t.binding),now_ns=1))
    def test_provider_identity(self):
        p=Provider();q=Provider();t=DecisionTurn(binding())
        t.feed(p,A[:4]);t.feed(q,A[4:]);q.finish();self.assertIsNone(t.finish(q,exhausted=True))
        p=Provider();t=DecisionTurn(binding());t.feed(p,A);p.timing=StreamTiming(request_start=1,headers_at=2,first_token_at=3)
        p.finish();self.assertIsNone(t.finish(p,exhausted=True))

if __name__=='__main__':unittest.main()
