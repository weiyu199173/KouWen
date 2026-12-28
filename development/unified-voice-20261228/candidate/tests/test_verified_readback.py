"""FrameLease with the existing Freefall ring; in-memory native receipts only."""
import hashlib
import unittest
from dataclasses import replace
from freefall.capture.ring import FrameRing
from freefall.types import Frame
from computer_engine.runtime.frame_contract import FrameIdentity, FrameMapping, FrameMailbox
from computer_engine.runtime.unified_route import Binding, Authority
from computer_engine.runtime.frame_lease import FrameLease
from computer_engine.runtime.verified_readback import VerifiedReadback

class LeaseTests(unittest.TestCase):
    def setUp(self):
        self.ring = FrameRing(size=8)
        self.now = 20
        self.map = FrameMapping("display", 1, 320, 180, 320, 180, (0,0,320,180))
        self.frame, self.identity = self.publish_raw(10,10.0,b"first-frame")
        self.box = FrameMailbox(self.identity.epoch)
        self.assertTrue(self.box.publish(self.identity,received_ns=self.now,now_clock_ref="host"))
        self.b = Binding("profile","task",1,"utt",0,1,1,1,"r1","fixture",
                         200,"scroll down",frame_identity=self.identity)
        self.a = Authority(self.b,model_allowed=True,image_allowed=True,
                           computer_allowed=True,input_allowed=True,accepted_relation="new")
        self.target = True
        self.calls = []
    def publish_raw(self,captured_ns,client_time,pixels,*,meta=True,mapping=None):
        mapping=mapping or self.map
        metadata={"meta_received":True,"captured":client_time,"client_ts":client_time+0.01} if meta else {}
        frame=self.ring.push(Frame(pixels,mapping.frame_width,mapping.frame_height,0.0,meta=metadata))
        ident=FrameIdentity(1,1,"screen","native","host",frame.seq,captured_ns,mapping,
                            hashlib.sha256(pixels).hexdigest())
        return frame,ident
    def publish(self,captured_ns,client_time,pixels,**kw):
        f,i=self.publish_raw(captured_ns,client_time,pixels,**kw)
        self.assertTrue(self.box.publish(i,received_ns=self.now,now_clock_ref="host"))
        return f,i
    def lease(self,b=None,*,readback=None,witness=None):
        def target(old,latest):
            self.calls.append((old,latest))
            return self.target
        return FrameLease(b or self.b,ring=self.ring,mailbox=self.box,
                    authority=lambda:self.a,now_ns=lambda:self.now,clock_ref="host",
                    max_age_ns=60,target_current=witness or target,readback=readback)
    def evidence(self,frame,identity,*,reply=None,verified=True,authority=True):
        return VerifiedReadback.attest(self.b,ring=self.ring,command_id="cmd1",
                 native_reply={"cmd_id":"cmd1","ok":True,"at":10.5} if reply is None else reply,
                 observed_frame=frame,observed_identity=identity,
                 effect_current=lambda *_:verified,authority_current=lambda *_:authority)
    def next_binding(self,identity,**change):
        b=replace(self.b,request_id="r2",frame_identity=identity,**change)
        self.a=replace(self.a,binding=b,accepted_relation="continue")
        return b
    def test_model_only_requires_no_computer_input_grant(self):
        self.a=replace(self.a,input_allowed=False,computer_allowed=False)
        l=self.lease();self.assertIs(l.take(),self.frame.jpeg)
        self.assertIs(l.original_for_model(),self.frame)
        self.assertIsNone(l.original_for_owner())
        self.a=replace(self.a,image_allowed=False)
        self.assertIsNone(l.original_for_model())

    def test_initial_take_one_and_retained_heartbeat(self):
        lease=self.lease()
        self.assertIs(lease.take(),self.frame.jpeg)
        self.assertIsNone(lease.take())
        self.now=25
        current, ident=self.publish(23,11.0,b"heartbeat")
        self.assertIsNot(current,self.frame)
        self.assertIs(lease.original_for_owner(),self.frame)
        self.assertEqual(self.calls[-1],(self.identity,ident))
    def test_readback_reused_without_wait_after_verifier(self):
        self.now=36
        f,i=self.publish(30,11.0,b"verified")
        self.now=45 # independently verified later than actual capture
        evidence=self.evidence(f,i)
        self.assertIsNotNone(evidence)
        b=self.next_binding(i)
        lease=self.lease(b,readback=evidence)
        self.assertIs(self.ring.newest(),f)
        self.assertIs(lease.take(),f.jpeg)
        self.assertIs(lease.original_for_owner(),f)
        self.assertEqual(self.ring.seq,2)
    def test_readback_same_context_new_utterance(self):
        self.now=36
        f,i=self.publish(30,11.0,b"verified")
        ev=self.evidence(f,i);self.assertIsNotNone(ev)
        b=self.next_binding(i,utterance_id="u2",source_epoch=2,final_text="scroll more")
        self.assertIs(self.lease(b,readback=ev).take(),f.jpeg)
    def test_readback_wrong_revision_and_task_rejected(self):
        self.now=36
        f,i=self.publish(30,11.0,b"verified")
        ev=self.evidence(f,i)
        for change in ({"task_id":"other"},{"revision":2},{"authority_epoch":2},
                       {"profile_ref":"other"},{"project_ref":"other"}):
            with self.subTest(change=change):
                b=self.next_binding(i,**change)
                self.assertIsNone(self.lease(b,readback=ev).take())
    def test_readback_retained_with_heartbeat_and_latest_no_wait(self):
        self.now=36
        f,i=self.publish(30,11.0,b"verified")
        ev=self.evidence(f,i)
        self.now=44
        f2,i2=self.publish(40,11.1,b"same target heartbeat")
        b=self.next_binding(i)
        self.assertIs(self.lease(b,readback=ev).take(),f.jpeg)
        b=self.next_binding(i2)
        self.assertIs(self.lease(b,readback=ev).take(),f2.jpeg)
    def test_old_or_unknown_or_preinput_readback_rejected(self):
        self.now=36
        f,i=self.publish(30,10.4,b"before input")
        self.assertIsNone(self.evidence(f,i))
        self.assertIsNone(self.evidence(self.frame,self.identity))
        self.now=40
        f,i=self.publish(38,11.0,b"after input")
        for reply in ({}, {"ok":True,"at":10.5,"cmd_id":"wrong"},
                      {"ok":False,"at":10.5,"cmd_id":"cmd1"},
                      {"ok":True,"at":False,"cmd_id":"cmd1"},
                      {"ok":True,"cmd_id":"cmd1"}):
            self.assertIsNone(self.evidence(f,i,reply=reply))
        self.assertIsNone(self.evidence(f,i,verified=False))
        self.assertIsNone(self.evidence(f,i,authority=False))
    def test_stale_target_refuses_after_model(self):
        lease=self.lease();self.assertIsNotNone(lease.take())
        self.now=25
        self.publish(23,11.0,b"changed")
        self.target=False
        self.assertIsNone(lease.original_for_owner())
    def test_age_revoke_stop_and_scope(self):
        for variant in ("age","input","image","stop","owner","scope","digest"):
            with self.subTest(variant=variant):
                self.setUp()
                l=self.lease();self.assertIsNotNone(l.take())
                if variant=="age":self.now=100
                if variant=="input":self.a=replace(self.a,input_allowed=False)
                if variant=="image":self.a=replace(self.a,image_allowed=False)
                if variant=="stop":l.cancel()
                if variant=="owner":self.a=replace(self.a,binding=replace(self.b,authority_epoch=2))
                if variant=="scope":self.box.retire()
                if variant=="digest":self.frame.jpeg=b"mutated"
                self.assertIsNone(l.original_for_owner())
    def test_scope_mapping_change_and_ring_eviction(self):
        l=self.lease();self.assertIsNotNone(l.take())
        self.now=30
        self.publish(29,11.0,b"resize",mapping=replace(self.map,layout_revision=2,region=(10,0,320,180)))
        self.assertIsNone(l.original_for_owner())
        self.setUp();l=self.lease();self.assertIsNotNone(l.take())
        for j in range(8):
            self.now+=1
            self.publish(self.now,11.0+j,b"heartbeat"+bytes([j]))
        self.assertIsNone(l.original_for_owner())
    def test_missing_metadata_and_during_witness_change(self):
        l=self.lease();self.assertIsNotNone(l.take())
        self.now=30
        self.publish_raw(29,11.0,b"unaccepted",meta=False)
        self.assertIsNone(l.original_for_owner())
        self.setUp()
        def witness(*args):
            self.now=21; self.publish(21,11.0,b"late")
            return True
        self.assertIsNone(self.lease(witness=witness).take())
    def test_stop_during_witness(self):
        lease=None
        def witness(*args):
            lease.cancel()
            return True
        lease=self.lease(witness=witness)
        self.assertIsNone(lease.take())
        self.assertIsNone(lease.original_for_owner())
    def test_same_readback_request_replay(self):
        self.now=36
        f,i=self.publish(30,11.0,b"verified")
        ev=self.evidence(f,i)
        b=replace(self.b,frame_identity=i)
        self.a=replace(self.a,binding=b)
        self.assertIsNone(self.lease(b,readback=ev).take())

if __name__ == "__main__":
    unittest.main()
