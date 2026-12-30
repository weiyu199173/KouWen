"""Opt-in v2 immutable targets; no device, network, Session or model."""
from dataclasses import replace
import json,unittest
from freefall.providers.base import StreamTiming
from computer_engine.runtime.frame_contract import FrameIdentity,FrameMapping
from computer_engine.runtime.unified_route import Binding,DecisionTurn
from computer_engine.runtime.multi_target_route import (
    ExecutionTarget,TargetSet,TargetAuthority,TargetGrant,MultiTargetDecisionTurn,decision_turn)

class Provider:
    # Fictional event source with actual timing type, no real HTTP.
    name="deepseek:deepseek-flash"
    strict_action_stream=True
    def __init__(self):self.timing=StreamTiming(request_start=1,headers_at=2,first_token_at=3)
    def complete(self,valid=True):
        self.timing.done_at=4;self.timing.terminal_event=True
        self.timing.complete_body=valid;self.timing.full_completion_verified=valid

def binding(frame=None):
    return Binding("profile","fresh-request-task",1,"utterance",1,7,2,3,"request-id",
                   Provider.name,100,"complete user utterance",project_ref="project",frame_identity=frame)

def frame():
    return FrameIdentity(owner_generation=3,capture_epoch=5,scope_ref="display-scope",
        source_ref="capture",clock_ref="local",frame_seq=11,captured_ns=10,
        mapping=FrameMapping("display",1,1920,1080,960,540,(0.,0.,1920.,1080.)),
        content_sha256="a"*64)

def targets(b=None):
    return TargetSet(b or binding(),(
        ExecutionTarget("new","fresh-request-task",1,frozenset({("D","new")})),
        ExecutionTarget("t1","actual-dsh-task",5,frozenset({("D","continue"),("D","revise")}),4,
                        dsh_session_ref="session-"+"1"*32,context="当前任务一",context_allowed=True),
        ExecutionTarget("t2","actual-computer-task",9,frozenset({("C","continue"),("C","revise")}),8,
                        native_task_id=11,context="已核验原窗口",context_allowed=True),
        ExecutionTarget("t3","another-dsh-task",2,frozenset({("D","continue"),("D","revise")}),1,
                        dsh_session_ref="session-"+"2"*32)
    ))

def header(route,target=None,relation=None,**extra):
    v=dict(v=2,route=route)
    if route=="A":v["disposition"]="ready"
    else:
        v.update(target=target,relation=relation,goal="actual requested goal")
        if route=="C":v["proposal"]="click 200 200"
    v.update(extra);return json.dumps(v,ensure_ascii=False,separators=(",",":"))+"\n"

def receive(envelope,raw,*,valid=True,exhausted=True):
    t=MultiTargetDecisionTurn(envelope);p=Provider()
    # Deliberately split the first header and body at arbitrary character
    # offsets; one actual provider/timing witness for entire stream.
    mid=len(raw)//2;t.feed(p,raw[:mid]);t.feed(p,raw[mid:]);p.complete(valid)
    return t,t.finish(p,exhausted=exhausted)

def grant(env,alias,route,relation,**extra):
    return TargetAuthority(env,True,True,(TargetGrant(env.target(alias),route,relation,**extra),))

class MultiTargetRouteTests(unittest.TestCase):
    def test_c3_voice_model_control_is_typed_and_no_streamed_chat_answer(self):
        from computer_engine.runtime.chained_trial import C3_TRIAL
        b=binding(frame())
        old=ExecutionTarget("t1","actual-computer-task",9,frozenset({("C","continue"),("C","revise")}),8,
                             native_task_id=11,context="原目标",context_allowed=True)
        new=ExecutionTarget("new",b.task_id,1,frozenset({("C","new")}))
        env=TargetSet(b,(new,old))
        raw='{"v":2,"route":"A","disposition":"pause"}\n收到'
        t=MultiTargetDecisionTurn(env,allow_c_object_end=True,scroll_trial=C3_TRIAL,allow_new_transition=True)
        p=Provider()
        self.assertEqual(t.feed(p,raw),"") # never display model as completion
        p.complete();proposal=t.finish(p,exhausted=True)
        self.assertEqual(proposal.decision.disposition,"pause")
        claim=t.claim(TargetAuthority(env,True,True),now_ns=50)
        self.assertIsNone(claim.execution)
        typed=TargetSet(replace(b,source="text"),(new,old))
        t=MultiTargetDecisionTurn(typed,allow_c_object_end=True,scroll_trial=C3_TRIAL,allow_new_transition=True)
        p=Provider();self.assertEqual(t.feed(p,raw),"");p.complete()
        self.assertEqual(t.finish(p,exhausted=True).decision.disposition,"pause")
        for badenv,kw in ((env,{}),
                          (TargetSet(b,(new,)),dict(allow_c_object_end=True,scroll_trial=C3_TRIAL))):
            t=MultiTargetDecisionTurn(badenv,**kw);p=Provider()
            t.feed(p,raw);p.complete()
            self.assertIsNone(t.finish(p,exhausted=True))
        t=DecisionTurn(b);p=Provider()
        t.feed(p,raw.replace('"v":2','"v":1'));p.complete()
        self.assertIsNone(t.finish(p,exhausted=True))

    def test_new_d_does_not_overwrite_selected_old_d_or_c(self):
        b=binding();m=targets(b);t,p=receive(m,header("D","new","new"))
        self.assertIsNotNone(p);self.assertIs(p.decision.binding,b)
        calls=[]
        claim=t.claim(grant(m,"new","D","new",dsh_allowed=True,dsh_create_allowed=True),now_ns=50,
                      target_current=lambda *x:calls.append(x) or True)
        self.assertIsNotNone(claim)
        self.assertIs(claim.request_binding,b)
        self.assertEqual((claim.execution.task_id,claim.execution.revision,claim.execution.dsh_session_ref),
                         (b.task_id,1,None))
        self.assertEqual(calls,[(m,m.target("new"),"new")])
        self.assertEqual(m.target("t1").dsh_session_ref,"session-"+"1"*32)
        self.assertIsNone(t.claim(grant(m,"new","D","new",dsh_allowed=True,dsh_create_allowed=True),now_ns=50,
                              target_current=lambda *_:True))

    def test_continue_revise_same_exact_session_and_next_revision_without_mutating_base(self):
        for relation in ("continue","revise"):
            b=binding();m=targets(b);t,p=receive(m,header("D","t1",relation))
            c=t.claim(grant(m,"t1","D",relation,dsh_allowed=True),now_ns=50,target_current=lambda *_:True)
            self.assertIsNotNone(c)
            self.assertIs(c.request_binding,b);self.assertEqual((b.task_id,b.revision),(m.target("new").task_id,1))
            self.assertEqual((c.execution.task_id,c.execution.revision,c.execution.prior_revision,c.execution.dsh_session_ref),
                             ("actual-dsh-task",5,4,"session-"+"1"*32))
        m=targets();t,_=receive(m,header("D","t3","continue"))
        c=t.claim(grant(m,"t3","D","continue",dsh_allowed=True),now_ns=50,target_current=lambda *_:True)
        self.assertEqual(c.execution.task_id,"another-dsh-task")

    def test_a_no_target_and_same_actual_complete_stream(self):
        m=targets();t,p=receive(m,header("A")+"ordinary answer")
        self.assertEqual(p.decision.answer,"ordinary answer")
        self.assertIs(p.decision.binding,m.request);self.assertIsNone(p.alias)
        c=t.claim(TargetAuthority(m,True,True),now_ns=50,
                  target_current=lambda *_:self.fail("A no execution target"))
        self.assertIsNone(c.execution)
        self.assertIs(c.request_binding,m.request)

    def test_model_cannot_invent_target_or_route_or_second_body(self):
        m=targets()
        for raw in (header("D","t8","new"),header("D","t1","new"),header("C","t1","continue"),
                    header("D","new","revise"),'{"v":2,"route":"A","disposition":"ready","target":"t1"}\nbody',
                    header("D","t1","continue",taskId="forged"),
                    '{"v":2,"route":"D","target":"t1","target":"t3","relation":"continue","goal":"x"}\n',
                    '{"v":1,"route":"A","disposition":"ready"}\nbody',
                    header("D","t1","continue")+'{"another":"body"}'):
            with self.subTest(raw=raw):
                t,p=receive(m,raw);self.assertIsNone(p);self.assertIsNotNone(t.failure)
        v1=decision_turn(1,m.request);p=Provider();v1.feed(p,header("D","t1","continue"));p.complete()
        self.assertIsNone(v1.finish(p,exhausted=True))
        self.assertIsInstance(decision_turn(1,m.request),DecisionTurn)
        self.assertIsInstance(decision_turn(2,m.request,targets=m),MultiTargetDecisionTurn)
        with self.assertRaises(ValueError):decision_turn(1,m.request,targets=m)
        with self.assertRaises(ValueError):decision_turn(2,replace(m.request),targets=m)

    def test_exact_target_grant_and_current_required_not_alias_boolean(self):
        m=targets()
        for authority,current in (
            (grant(m,"t3","D","continue",dsh_allowed=True),lambda *_:True),
            (grant(m,"t1","D","revise",dsh_allowed=True),lambda *_:True),
            (grant(m,"t1","D","continue",dsh_allowed=True),lambda *_:False),
            (grant(m,"t1","D","continue",dsh_allowed=True),lambda *_:1),
            (grant(m,"t1","D","continue"),lambda *_:True)):
            t,_=receive(m,header("D","t1","continue"))
            self.assertIsNone(t.claim(authority,now_ns=50,target_current=current))
            self.assertIsNone(t.claim(grant(m,"t1","D","continue",dsh_allowed=True),now_ns=50,
                                      target_current=lambda *_:True))
        t,_=receive(m,header("D","new","new"))
        self.assertIsNone(t.claim(grant(m,"new","D","new",dsh_allowed=True),now_ns=50,target_current=lambda *_:True))
        t,_=receive(m,header("D","t1","continue"))
        self.assertIsNone(t.claim(grant(m,"t1","D","continue",dsh_allowed=True),now_ns=100,target_current=lambda *_:True))

    def test_c_still_requires_exact_owner_and_actual_frame_and_input(self):
        b=binding(frame());m=targets(b)
        t,p=receive(m,header("C","t2","revise"));self.assertIs(p.decision.binding,b)
        auth=grant(m,"t2","C","revise",computer_allowed=True,input_allowed=True)
        seen=[]
        c=t.claim(auth,now_ns=50,target_current=lambda *x:seen.append(x) or True,
                  frame_current=lambda f:f is b.frame_identity)
        self.assertIsNotNone(c)
        self.assertIs(c.request_binding,b)
        self.assertEqual((c.execution.native_task_id,c.execution.revision),(11,9))
        self.assertEqual(seen,[(m,m.target("t2"),"revise")])
        for a,check in ((auth,lambda _:False),
                         (grant(m,"t2","C","revise",computer_allowed=True),lambda _:True),
                         (replace(auth,image_allowed=False),lambda _:True)):
            t,_=receive(m,header("C","t2","revise"));self.assertIsNone(t.claim(a,now_ns=50,
                         target_current=lambda *_:True,frame_current=check))
        no=targets();t,_=receive(no,header("C","t2","revise"))
        self.assertIsNone(t.claim(grant(no,"t2","C","revise",computer_allowed=True,input_allowed=True),
                       now_ns=50,target_current=lambda *_:True,frame_current=lambda _:True))

    def test_manifest_digest_and_model_privacy_and_ambiguous_owners(self):
        m=targets();ctx=json.dumps(m.model_context(),ensure_ascii=False)
        for private in ("actual-dsh-task","actual-computer-task","session-","fresh-request-task","profile"):
            self.assertNotIn(private,ctx)
        self.assertIn("当前任务一",ctx)
        changed=replace(m,targets=(m.targets[0],replace(m.targets[1],context="不同上下文"),*m.targets[2:]))
        self.assertNotEqual(m.target_set_hash,changed.target_set_hash)
        t,_=receive(m,header("D","t1","continue"))
        self.assertIsNone(t.claim(grant(changed,"t1","D","continue",dsh_allowed=True),
                                  now_ns=50,target_current=lambda *_:True))
        for extra in (replace(m.targets[1],alias="t3"),
                      replace(m.targets[1],alias="t9"),
                      replace(m.targets[1],alias="t9",task_id="different"),
                      replace(m.targets[2],alias="t9",task_id="different",native_task_id=12),
                      replace(m.targets[1],alias="t9",task_id="different",dsh_session_ref="session-"+"3"*32,
                              context="x"*3900)):
            with self.assertRaises(ValueError):replace(m,targets=(*m.targets,extra))

    def test_c1_object_end_only_for_exact_c_and_verified_stream(self):
        b=replace(binding(frame()),source="text")
        env=TargetSet(b,(ExecutionTarget("new",b.task_id,1,frozenset({("C","new")})),))
        raw=header("C","new","new").rstrip("\n")
        # The original general route contract is unchanged.
        t,p=receive(env,raw);self.assertIsNone(p)
        for suffix in (""," ","\n"):
            t=MultiTargetDecisionTurn(env,allow_c_object_end=True);p=Provider()
            for ch in raw+suffix:t.feed(p,ch)
            self.assertEqual(t.route_hint,"C")
            self.assertIsNone(t.claim(grant(env,"new","C","new",computer_allowed=True,input_allowed=True),
                now_ns=50,target_current=lambda *_:True,frame_current=lambda *_:True))
            p.complete();d=t.finish(p,exhausted=True)
            self.assertIsNotNone(d);self.assertIs(d.envelope,env)
            self.assertEqual(t.c_object_without_newline,suffix!="\n")
        for chunks,valid,exhausted in (
            ([raw," another command"],True,True),([raw,raw],True,True),
            ([raw[:-1]],True,True),([raw],False,True),([raw],True,False),
            ([raw.replace('"target":"new"','"target":"t1"')],True,True),
            ([raw.replace('"route":"C"','"route":"C","route":"C"')],True,True),
            ([header("A").rstrip("\n")],True,True),
            ([header("D","new","new").rstrip("\n")],True,True)):
            t=MultiTargetDecisionTurn(env,allow_c_object_end=True);p=Provider()
            for chunk in chunks:t.feed(p,chunk)
            p.complete(valid);self.assertIsNone(t.finish(p,exhausted=exhausted))
        with self.assertRaises(ValueError):
            MultiTargetDecisionTurn(targets(),allow_c_object_end=True)

    def test_requires_actual_complete_terminal_and_exact_provider_for_split_header(self):
        m=targets()
        for valid,exhausted in ((False,True),(True,False)):
            t,p=receive(m,header("A")+"text",valid=valid,exhausted=exhausted)
            self.assertIsNone(p)
        t=MultiTargetDecisionTurn(m);p=Provider();other=Provider()
        t.feed(p,'{"v":2,');t.feed(other,'"route":"A","disposition":"ready"}\ntext');other.complete()
        self.assertIsNone(t.finish(other,exhausted=True))
        t=MultiTargetDecisionTurn(m);p=Provider();t.feed(p,header("A")+"text")
        p.timing=StreamTiming(request_start=1,headers_at=2,first_token_at=3);p.complete()
        self.assertIsNone(t.finish(p,exhausted=True))
