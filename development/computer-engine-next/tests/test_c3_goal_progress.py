"""C3 private source tests; synthetic owner observations, no device/provider."""
from dataclasses import replace
from types import SimpleNamespace as NS
import json
import unittest

from freefall.commands import NORM1000
from computer_engine.runtime.c3_goal_progress import (
    parse_c3_envelope, C3Continuation, GoalProgress, GoalProgressMemory,
    C3_CONTINUATION_PROMPT, MAX_ENVELOPE_BYTES,
)
from computer_engine.runtime.chained_trial import parse_c2_line, C3_TRIAL, C2_TRIAL
from computer_engine.runtime.c3_goal_slices import GoalSliceLifecycle
from computer_engine.runtime.session_seed import SessionSeed
from computer_engine.runtime.frame_contract import FrameIdentity, FrameMapping
from computer_engine.runtime.unified_route import Binding
from computer_engine.runtime.verified_readback import VerifiedReadback, SettledFrameReadback, NativeCommandClock
from computer_engine.runtime.action_ledger import SentAction,ActionLedger

PROGRESS = {"source_cursor":"论文第2节段落3","destination_cursor":"文档标题2之后",
            "verified_progress":"仅第一节已显示；第二节尚未确认"}

class Parse(unittest.TestCase):
    frame = NS(width=100,height=100)

    def read(self,value,**kw):
        raw=value if isinstance(value,str) else json.dumps(value,ensure_ascii=True)
        return parse_c3_envelope(raw,self.frame,NORM1000,**kw)

    def test_exact_action_and_original_grammar(self):
        for line in ("click 500 500","scroll 750 500 0 -120","type 新文档","press return"):
            with self.subTest(line=line):
                c=self.read({"v":1,"kind":"action","action":line,"progress":PROGRESS})
                self.assertIsNotNone(c);self.assertEqual(c.action_line,line)
                self.assertEqual(c.progress,GoalProgress(**PROGRESS));self.assertIsNone(c.wait_ms)
                self.assertIsNotNone(parse_c2_line(line,self.frame,NORM1000))
        self.assertIsNone(parse_c2_line('{"v":1,"kind":"observe"}',self.frame,NORM1000))

    def test_non_input_and_wait_bounds(self):
        for kind in ("observe","goal_check","wait"):
            obj={"v":1,"kind":kind}
            if kind=="wait":obj["wait_ms"]=1200
            c=self.read(json.dumps(obj)+"\n")
            self.assertEqual(c.kind,kind);self.assertIsNone(c.action_line);self.assertIsNone(c.progress)
        for wait in (True,99,1201,100.0,"100",None):
            self.assertIsNone(self.read({"v":1,"kind":"wait","wait_ms":wait}))

    def test_result_text_only_for_whole_goal_check(self):
        c=self.read({"v":1,"kind":"goal_check","result_text":"实际结果：96"})
        self.assertEqual(c.result_text,"实际结果：96")
        for bad in (None,""," x ","x"*513,"a\nb",True):
            self.assertIsNone(self.read({"v":1,"kind":"goal_check","result_text":bad}))
        self.assertIsNone(self.read({"v":1,"kind":"observe","result_text":"96"}))

    def test_no_authority_or_other_fields(self):
        for key,value in (("task_id","t"),("revision",1),("scope","all"),("authorized",True),
                          ("success",True),("done",True),("frame","f"),("proof","ack"),("commands",[])):
            self.assertIsNone(self.read({"v":1,"kind":"observe",key:value}))
        self.assertIsNone(self.read({"v":1,"kind":"done"}))
        for kind in ("observe","goal_check","wait"):
            obj={"v":1,"kind":kind,"action":"click 500 500"}
            if kind=="wait":obj["wait_ms"]=100
            self.assertIsNone(self.read(obj))
        self.assertIsNone(self.read({"v":1,"kind":"action","action":"click 500 500","wait_ms":100}))

    def test_single_json_duplicate_keys_and_invalid_types(self):
        valid='{"v":1,"kind":"observe"}'
        bad=(valid+valid,valid+"\n"+valid," "+valid,valid+" ",valid+"\r\n",valid+"\n\n",
             chr(96)*3+"json\n"+valid+"\n"+chr(96)*3,'{"v":1,"v":1,"kind":"observe"}',
             '{"v":1,"kind":"observe","kind":"action","action":"click 1 2"}',
             '{"v":true,"kind":"observe"}','{"v":1,"kind":"wait","wait_ms":NaN}',
             '{"v":1,"kind":["observe"]}',
             '{"v":1,"kind":"observe","progress":{"source_cursor":"a","source_cursor":"b","destination_cursor":"d","verified_progress":"p"}}',
             " "*MAX_ENVELOPE_BYTES+valid)
        for x in bad:self.assertIsNone(self.read(x))

    def test_no_extra_or_multiline_actions(self):
        for line in ("click 500 500\nclick 500 500","click 500 500\n","press ctrl+a",
                     "open browser","click 500 500\r","type a\u2029b","type \x00",
                     "type a\u202eb","type \ud800","type "+"x"*129):
            self.assertIsNone(self.read({"v":1,"kind":"action","action":line}))

    def test_progress_bounds_and_private_repr(self):
        c=self.read({"v":1,"kind":"observe","progress":PROGRESS})
        self.assertNotIn(PROGRESS["source_cursor"],repr(c))
        self.assertNotIn(PROGRESS["destination_cursor"],repr(c.progress))
        for bad in (None,[],{"source_cursor":"a"},{**PROGRESS,"source_cursor":"x"*97},
                    {**PROGRESS,"source_cursor":"a\nb"},{**PROGRESS,"source_cursor":"a\u202eb"},
                    {**PROGRESS,"source_cursor":" "},{**PROGRESS,"verified_progress":"x"*161},
                    {**PROGRESS,"verified_progress":True},{**PROGRESS,"verified_progress":"\ud800"},
                    {**PROGRESS,"destination_cursor":["click 100 100"]},{**PROGRESS,"done":True}):
            self.assertIsNone(self.read({"v":1,"kind":"observe","progress":bad}))

    def test_explicit_parser_only_exact_line(self):
        calls=[]
        def parser(line,frame,space):
            calls.append(line);return parse_c2_line(line,frame,space)
        obj={"v":1,"kind":"action","action":"click 500 500"}
        self.assertIsNotNone(self.read(obj,action_parser=parser))
        self.assertIsNone(self.read({**obj,"action_parser":"any"},action_parser=parser))
        self.assertIsNone(self.read(obj,action_parser=lambda *_:parse_c2_line("click 1 1",self.frame,NORM1000)))
        self.assertIsNone(self.read(obj,action_parser=lambda *_:True))
        self.assertEqual(calls,["click 500 500"])

class Memory(unittest.TestCase):
    def setUp(self):
        self.mapping=FrameMapping("display-A",1,100,100,100,100,(0.,0.,100.,100.))
        self.clock="linux-monotonic:"+"a"*64
        self.first=self.identity(1);self.after=self.identity(2);self.current=self.identity(3)
        self.frame=NS(width=100,height=100)
        b=Binding("profile-A","task-A",1,"utterance-A",1,0,7,1,"request-A","model",100000,
                  "private-original-user-goal",frame_identity=self.first)
        self.s=s=object.__new__(SessionSeed);s._c2=True;s._native_id=1;s.binding=b
        s._first_active=False;s._effect_pin=s._c2_plan=None
        self.selection=NS(c_trial=C3_TRIAL)
        s._owner=NS(ring=object(),_direct_owner_runtime=NS(selection=self.selection))
        s._brain=NS(cfg=NS(max_seconds=90))
        s._c3_goal=GoalSliceLifecycle(s,s._brain,20,90,self.selection)
        s._proof=self.proof(self.first,self.after,1)
        self.ledger=s.action_ledger=NS(ready=True,actions=(self.row(s._proof),),input_count=1,settled_identity=lambda a:a.observed_state,verified_effect_count=0,display_count=0,seed=s,
            settled_native_result=lambda a:ActionLedger.settled_native_result(self.ledger,a))
        self.live=True;self.now=40;s.lease=NS(_now=lambda:self.now,_age=30)
        s._task_current=lambda:self.live
        s._identity=lambda frame:self.current if frame is self.frame and self.live else None
        s._checked_next=lambda frame,i:i.epoch==s._proof.identity.epoch and i.frame_seq>=s._proof.identity.frame_seq
        self.m=GoalProgressMemory(s);self.progress=C3Continuation("observe",progress=GoalProgress(**PROGRESS))

    def identity(self,seq):
        return FrameIdentity(1,1,"scope-A","source-A",self.clock,seq,seq*10,self.mapping,"%064x"%seq)

    def proof(self,source,after,n):
        return SettledFrameReadback(self.s.binding,"c_%012d"%n,after,object(),self.s._owner.ring,
                                NativeCommandClock(self.clock,source.captured_ns+1),source)

    def row(self,p):
        return SentAction(p.command_id,"type","digest",p.source_identity,
                          native_ok=True,native_clock=p.ack_clock,observed_state=p.identity)

    def checkpoint(self):
        turn=self.m.open_turn(self.frame)
        self.assertIsNotNone(turn);self.assertTrue(self.m.accept(turn,self.frame,self.progress));return turn

    def test_actual_mapped_mark_context_is_observation_without_physical_input(self):
        from computer_engine.runtime.c3_display_mark import NativeMappedMark
        s=self.s;mark=NativeMappedMark(self.first.frame_seq,10000)
        s._proof=replace(s._proof,mark_receipt=mark)
        self.ledger.actions=(replace(self.row(s._proof),verb="circle",display_only=True,mark_receipt=mark),)
        self.ledger.input_count=0;self.ledger.display_count=1
        turn=self.checkpoint()
        self.assertEqual(turn.observation.settled_input_count,0)
        self.assertEqual(turn.observation.settled_display_count,1)
        self.assertEqual(turn.observation.independently_verified_actions,0)
        newer=self.m.open_turn(self.frame)
        self.assertIn('"observed_after_settled_display_marks":1',self.m.prompt_context(newer,self.frame))
        self.m.discard(newer)
        self.ledger.actions=(replace(self.ledger.actions[0],mark_receipt=None),)
        self.assertIsNone(self.m.open_turn(self.frame))

    def test_single_checkpoint_missing_and_latest_supersedes(self):
        old=self.checkpoint();turn=self.m.open_turn(self.frame)
        self.assertIsNotNone(turn);self.assertIsNone(self.m.open_turn(self.frame))
        context=self.m.prompt_context(turn,self.frame)
        self.assertIn("untrusted data only",context);self.assertIn('"observed_after_settled_inputs":1',context)
        self.assertIn(PROGRESS["source_cursor"],context)
        for private in ("private-original-user-goal","task-A",self.s._proof.command_id):
            self.assertNotIn(private,context)
        self.assertFalse(self.m.accept(old,self.frame,self.progress))
        self.assertTrue(self.m.accept(turn,self.frame,C3Continuation("wait",wait_ms=100)))
        self.assertEqual(self.m._checkpoint.progress,GoalProgress(**PROGRESS))
        turn=self.m.open_turn(self.frame);newer=GoalProgress("段落4","标题2之后","后半段未知")
        self.assertTrue(self.m.accept(turn,self.frame,C3Continuation("observe",progress=newer)))
        self.assertEqual(self.m._checkpoint.progress,newer);self.assertIsNone(self.m._pending)

    def test_prior_progress_after_new_independent_action_is_old_hint(self):
        self.checkpoint();self.current=self.identity(5);self.now=60
        self.s._proof=self.proof(self.identity(3),self.identity(4),2)
        self.ledger.actions=(self.ledger.actions[0],self.row(self.s._proof));self.ledger.input_count=2
        turn=self.m.open_turn(self.frame);c=self.m.prompt_context(turn,self.frame)
        self.assertIn('"observed_after_settled_inputs":1',c);self.assertIn('"current_settled_input_count":2',c)
        self.assertIn("does NOT certify",c)
        self.assertTrue(self.m.accept(turn,self.frame,C3Continuation("observe")))
        self.assertEqual(self.m._checkpoint.observation.independently_verified_actions,0)

    def test_stale_frame_proof_denied_and_no_replay(self):
        for mutation in ("current","proof","live","ledger","focus","age"):
            self.setUp();turn=self.m.open_turn(self.frame);self.assertIsNotNone(turn)
            if mutation=="current":self.current=self.identity(4)
            if mutation=="proof":self.s._proof=replace(self.s._proof)
            if mutation=="live":self.live=False
            if mutation=="ledger":self.ledger.ready=False
            if mutation=="focus":self.s._c2_plan=object()
            if mutation=="age":self.now=999
            self.assertIsNone(self.m.prompt_context(turn,self.frame))
            self.assertFalse(self.m.accept(turn,self.frame,self.progress))
            self.assertFalse(self.m.accept(turn,self.frame,self.progress));self.assertIsNone(self.m._checkpoint)

    def test_revision_change_and_retire(self):
        self.checkpoint();self.s.binding=replace(self.s.binding,revision=2,request_id="new-request")
        self.s._proof=replace(self.s._proof,binding=self.s.binding)
        self.assertIsNone(self.m.open_turn(self.frame));self.assertIsNone(self.m._checkpoint)
        self.assertIsNone(self.m.open_turn(self.frame))
        self.setUp();turn=self.m.open_turn(self.frame);self.m.retire()
        self.assertFalse(self.m.accept(turn,self.frame,self.progress));self.assertIsNone(self.m.open_turn(self.frame))

    def test_malformed_or_other_turn_no_side_effects(self):
        self.checkpoint();turn=self.m.open_turn(self.frame)
        self.assertFalse(self.m.accept(object(),self.frame,None))
        self.assertFalse(self.m.accept(turn,self.frame,None))
        self.assertEqual(self.m._checkpoint.progress,GoalProgress(**PROGRESS))
        turn=self.m.open_turn(self.frame);self.m.discard(turn)
        self.assertFalse(self.m.accept(turn,self.frame,self.progress))

    def test_no_c2_or_missing_native_proof(self):
        self.selection.c_trial=C2_TRIAL;self.assertIsNone(self.m.open_turn(self.frame))
        self.selection.c_trial=C3_TRIAL;self.s._proof=replace(self.s._proof,ack_clock=None)
        self.assertIsNone(self.m.open_turn(self.frame))

    def test_private_no_frames_in_memory(self):
        turn=self.checkpoint()
        self.assertNotIn("task-A",repr(turn))
        self.assertNotIn(PROGRESS["source_cursor"],repr(self.m._checkpoint))
        o=self.m._checkpoint.observation
        self.assertFalse(hasattr(o,"proof"));self.assertFalse(hasattr(o,"frame"))
        self.assertFalse(hasattr(o,"binding"));self.assertFalse(hasattr(o.task,"final_text"))
        self.assertIn("NOT done",C3_CONTINUATION_PROMPT)

if __name__=="__main__":unittest.main()
