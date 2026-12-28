"""Candidate sequence with actual Freefall ring/parser; no device/model I/O."""
import hashlib, json, unittest
from dataclasses import replace
from freefall.capture.ring import FrameRing
from freefall.commands import LineParser
from freefall.providers.base import StreamTiming
from freefall.types import Frame
from computer_engine.runtime.frame_contract import FrameIdentity, FrameMapping, FrameMailbox
from computer_engine.runtime.unified_route import Authority, Binding
from computer_engine.runtime.computer_sequence import ComputerSequence

class ProviderStub:
    name = "fixture:vision"
    strict_action_stream = True
    def __init__(self):
        self.timing=StreamTiming(request_start=1,headers_at=2,first_token_at=3)
    def finish(self):
        self.timing.done_at=4
        self.timing.terminal_event=True
        self.timing.complete_body=True;self.timing.full_completion_verified=True

class SequenceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.ring=FrameRing(8); self.now=20
        self.mapping=FrameMapping("display",1,320,180,320,180,(0,0,320,180))
        self.frame,self.identity=self.push(10,10.0,b"initial")
        self.box=FrameMailbox(self.identity.epoch)
        self.assertTrue(self.box.publish(self.identity,received_ns=self.now,now_clock_ref="host"))
        self.b=Binding("profile","task",1,"utt",0,1,1,1,"r1",ProviderStub.name,
                       1000,"scroll down",frame_identity=self.identity)
        self.a=Authority(self.b,model_allowed=True,image_allowed=True,computer_allowed=True,
                         input_allowed=True,accepted_relation="new")
        self.target=True;self.scope=True;self.readback_allowed=True
        self.sequence=ComputerSequence(ring=self.ring,mailbox=self.box,authority=lambda:self.a,
             now_ns=lambda:self.now,clock_ref="host",max_age_ns=100,
             target_current=lambda *_:self.target,scope_current=lambda *_:self.scope,
             verify_receipt=lambda b,r,c,f,i:r==(b.request_id,c,i.frame_seq,i.content_sha256),
             readback_current=lambda *_:self.readback_allowed)
    def push(self,captured_ns,client_at,pixels):
        f=self.ring.push(Frame(pixels,320,180,0.0,
             meta={"meta_received":True,"captured":client_at,"client_ts":client_at+0.01}))
        return f,FrameIdentity(1,1,"screen","native","host",f.seq,captured_ns,self.mapping,
                               hashlib.sha256(f.jpeg).hexdigest())
    def publish(self,ns,at,data):
        f,i=self.push(ns,at,data)
        self.assertTrue(self.box.publish(i,received_ns=self.now,now_clock_ref="host"))
        return f,i
    def prepare(self,b,relation,*,proposal="scroll 100 50 0 200",space="pixels"):
        t,jpeg=self.sequence.begin(b)
        p=ProviderStub()
        t.feed(p,json.dumps({"v":1,"route":"C","relation":relation,"goal":"scroll down",
                             "proposal":proposal})+"\n")
        p.finish()
        self.assertIsNotNone(t.finish(p,exhausted=True))
        source,gate=self.sequence.prepare(t,space=space)
        self.assertIsNone(self.sequence.prepare(t,space="pixels"))
        return t,jpeg,source,gate
    async def admit(self,source,gate,frame):
        chunks=[x async for x in source.stream([],images=[frame],max_tokens=30)]
        self.assertEqual(chunks,["scroll 100 50 0 200\n"])
        parser=LineParser(width=frame.width,height=frame.height,space="pixels")
        command=parser.feed(chunks[0])[0]
        verdict=await gate.assess(command,frame=frame)
        return gate.in_order_verdict(command,verdict)
    def readback(self,t,frame,ident,*,receipt=None,reply=None):
        if receipt is None:receipt=(t.binding.request_id,"cmd1",ident.frame_seq,ident.content_sha256)
        if reply is None:reply={"cmd_id":"cmd1","ok":True,"at":10.5}
        return self.sequence.readback(t,receipt,command_id="cmd1",native_reply=reply,
                              observed_frame=frame,observed_identity=ident)
    def next(self,i,**changes):
        b=replace(self.b,request_id="r2",frame_identity=i,**changes)
        self.a=replace(self.a,binding=b,accepted_relation="continue")
        return b
    async def test_verified_frame_directly_next_step_same_task_new_final(self):
        turn,jpeg,src,gate=self.prepare(self.b,"new")
        self.assertIs(jpeg,self.frame.jpeg)
        self.now=25
        beat,_=self.publish(23,10.2,b"heartbeat")
        self.assertIsNot(beat,self.frame)
        self.assertIs(src.original_for_owner(),self.frame) # actual source, not renamed newest
        self.assertEqual((await self.admit(src,gate,self.frame)).action,"allow")
        self.assertTrue(src.admitted)
        self.now=36
        f,i=self.publish(30,11.0,b"readback")
        self.now=55 # actual capture predates verifier completion
        self.assertTrue(self.readback(turn,f,i))
        b=self.next(i,utterance_id="u2",source_epoch=2,final_text="scroll further")
        next_turn,next_jpeg,next_src,next_gate=self.prepare(b,"continue")
        self.assertIs(next_jpeg,f.jpeg)
        self.assertIs(next_src.original_for_owner(),f)
        self.assertEqual(self.ring.seq,3) # no post-verification new capture
        self.assertEqual((await self.admit(next_src,next_gate,f)).action,"allow")
        self.assertEqual(next_turn.binding.task_id,turn.binding.task_id)
        self.assertEqual(next_turn.binding.revision,turn.binding.revision)
        self.assertNotEqual(next_turn.binding.utterance_id,turn.binding.utterance_id)
    async def test_real_normalized_coordinate_space_not_pixels(self):
        turn,jpeg,src,gate=self.prepare(self.b,"new",proposal="click 500 500",space="norm1000")
        chunks=[x async for x in src.stream([],images=[self.frame],max_tokens=30)]
        self.assertEqual(chunks,["click 500 500\n"])
        cmd=LineParser(width=320,height=180,space="norm1000").feed(chunks[0])[0]
        self.assertEqual((cmd.args["x"],cmd.args["y"]),(160,90))
        self.assertEqual(cmd.as_written,"click 500 500")
        verdict=await gate.assess(cmd,frame=self.frame)
        self.assertEqual(gate.in_order_verdict(cmd,verdict).action,"allow")

    async def test_wrong_frame_never_renamed_by_provider(self):
        turn,jpeg,src,gate=self.prepare(self.b,"new")
        self.now=25
        new,_=self.publish(23,10.2,b"heartbeat")
        self.assertEqual([x async for x in src.stream([],images=[new],max_tokens=30)],[])
        self.assertFalse(src.admitted)
    async def test_unknown_effect_blocks_next_and_stop_retires(self):
        turn,jpeg,src,gate=self.prepare(self.b,"new")
        self.assertEqual((await self.admit(src,gate,self.frame)).action,"allow")
        self.now=36
        f,i=self.publish(30,11.0,b"readback")
        self.assertFalse(self.readback(turn,f,i,receipt=("posted-only",)))
        b=self.next(i)
        self.assertIsNone(self.sequence.begin(b))
        self.a=replace(self.a,binding=self.b,accepted_relation="new")
        self.assertFalse(self.readback(turn,f,i,reply={"cmd_id":"unknown","ok":True,"at":10.5}))
        self.sequence.stop()
        self.assertFalse(self.readback(turn,f,i))
        self.assertIsNone(src.original_for_owner())
        self.a=replace(self.a,binding=b,accepted_relation="continue")
        self.assertIsNone(self.sequence.begin(b))
    async def test_scope_or_target_changed_at_last_candidate_gate(self):
        for kind in ("target","scope","stop","revoke"):
            with self.subTest(kind=kind):
                self.setUp()
                turn,jpeg,src,gate=self.prepare(self.b,"new")
                chunks=[x async for x in src.stream([],images=[self.frame],max_tokens=30)]
                cmd=LineParser(width=320,height=180).feed(chunks[0])[0]
                v=await gate.assess(cmd,frame=self.frame)
                if kind=="target":self.target=False
                if kind=="scope":self.scope=False
                if kind=="stop":self.sequence.stop()
                if kind=="revoke":self.a=replace(self.a,input_allowed=False)
                final=gate.in_order_verdict(cmd,v)
                self.assertEqual(final.action,"deny")
                self.assertFalse(src.admitted)
    async def test_revision_mismatch_and_old_request_rejected(self):
        turn,jpeg,src,gate=self.prepare(self.b,"new")
        self.assertEqual((await self.admit(src,gate,self.frame)).action,"allow")
        self.now=36
        f,i=self.publish(30,11.0,b"readback")
        self.assertTrue(self.readback(turn,f,i))
        b=self.next(i,revision=2)
        self.assertIsNone(self.sequence.begin(b))
        b=replace(self.b,frame_identity=i)
        self.a=replace(self.a,binding=b,accepted_relation="continue")
        self.assertIsNone(self.sequence.begin(b))

if __name__=="__main__":unittest.main()
