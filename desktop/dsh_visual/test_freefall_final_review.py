"""Original model witness to actual write-review frame, fictional pixels only."""
import io
import threading
import time
import unittest
from PIL import Image
from . import test_freefall_frame_mapping as mapping
from .desktop_policy import GnomeDesktopProtection,DesktopPolicySample,_pixel_rect
from .freefall_brain_client import _Witness
from .freefall_native import NativeFrame

class FinalReviewTest(unittest.TestCase):
    setUp=mapping.MappingTest.setUp
    row=mapping.MappingTest.row
    observation=mapping.MappingTest.observation
    event=mapping.MappingTest.event
    accept=mapping.MappingTest.accept
    def _frames(self,masks=()):
        old=self.observation(1);middle=self.observation(2)
        policy=DesktopPolicySample(1,time.monotonic_ns(),self.session.clock_origin_ns,self.geometry,masks,1,False,self.geometry)
        old_img=Image.new('RGB',(68,50),(80,100,120))
        from PIL import ImageDraw
        for raw in masks:
            x,y,w,h=raw;ImageDraw.Draw(old_img).rectangle((x,y,x+w-1,y+h-1),fill=(0,0,0))
        out=io.BytesIO();old_img.save(out,format='PNG')
        old=_Witness(1,1,old.pts_ns,self.geometry,68,50,out.getvalue(),policy)
        mid_img=Image.new('RGB',(68,50),(220,10,5));out=io.BytesIO();mid_img.save(out,format='PNG')
        middle=_Witness(1,2,middle.pts_ns,self.geometry,68,50,out.getvalue(),policy)
        self.ask._frames[1]=old;self.ask._frames[2]=middle
        self.policy=object.__new__(GnomeDesktopProtection)
        self.policy._stopped=threading.Event()
        self.policy.sample=lambda:DesktopPolicySample(1,time.monotonic_ns(),self.session.clock_origin_ns,self.geometry,masks,1,False,self.geometry)
        if hasattr(self.ask,'attach_native_review'):self.ask.attach_native_review(self.policy)
        self.middle=middle
        self.raw_middle=NativeFrame(1,2,middle.pts_ns,self.geometry,68,50,mid_img.tobytes())
        desired=self.accept(self.row(1),middle)
        # Baseline truly refuses the intermediate frame (not a missing API).
        self.assertIsNotNone(desired,"premature refusal before actual final target review")
        self.assertEqual(desired.kind,'action')
        return desired.command
    def _candidate(self,rgb,*,serial=1):
        return NativeFrame(serial,3,time.monotonic_ns(),self.geometry,68,50,rgb)
    def test_original_witness_is_same_at_actual_write_review_despite_intermediate_change(self):
        cmd=self._frames()
        final=self._candidate(self.rgb)
        self.assertTrue(self.ask.native_review(self.raw_middle,final,cmd,self.middle.policy,self.policy))
        # A changed pixel area unrelated to the target never controls the
        # final target-local decision. Same actual scope/epoch remains.
        other=Image.new('RGB',(68,50),(80,100,120));from PIL import ImageDraw
        ImageDraw.Draw(other).rectangle((0,0,10,49),fill=(255,255,255))
        self.assertTrue(self.ask.native_review(self.raw_middle,self._candidate(other.tobytes()),cmd,self.middle.policy,self.policy))
    def test_actual_latest_changed_target_or_epoch_does_not_gain_write(self):
        cmd=self._frames()
        different=Image.new('RGB',(68,50),(220,10,5)).tobytes()
        self.assertFalse(self.ask.native_review(self.raw_middle,self._candidate(different),cmd,self.middle.policy,self.policy))
        self.assertEqual(self.policy.review_reason(),'review_target_changed')
        self.policy.sample=lambda:DesktopPolicySample(2,time.monotonic_ns(),time.monotonic_ns()-1000000,self.geometry,(),1,False,self.geometry)
        self.assertFalse(self.ask.native_review(self.raw_middle,self._candidate(self.rgb),cmd,self.middle.policy,self.policy))
        self.assertEqual(self.policy.review_reason(),'policy_epoch_changed')
    def test_latest_frame_is_redacted_before_comparing_to_original_protected_witness(self):
        # Mask far left of click but inside its local comparison region.
        cmd=self._frames(((12,3,23,43),))
        raw=Image.new('RGB',(68,50),(80,100,120));from PIL import ImageDraw
        ImageDraw.Draw(raw).rectangle((12,3,34,45),fill=(255,255,255))
        self.assertTrue(self.ask.native_review(self.raw_middle,self._candidate(raw.tobytes()),cmd,self.middle.policy,self.policy))
        # Actual owner/source mismatch still vetoes and must never use old ID.
        self.assertFalse(self.ask.native_review(self.raw_middle,self._candidate(raw.tobytes(),serial=2),cmd,self.middle.policy,self.policy))

class ActualFinalReviewBoundary(unittest.TestCase):
    # Real NativeDesktopCapability, private process pipe and durable original
    # input journal. The peer's observations and provider wire are fictional.
    from .test_full_desktop import NativeDesktopTest as _NativeTest
    setUp=_NativeTest.setUp
    def test_actual_original_dispatch_worker_final_review_only(self):
        import hashlib,json,sqlite3
        from desktop.assistant import delegation
        from desktop.assistant.freefall_brain import FreefallOwnedBrain,FreefallSession
        from freefall.config import Config
        from .test_full_desktop import NativeDesktopTest
        from .test_freefall_frame_mapping import Wire
        from .freefall_brain_client import FreefallDesktopAsk
        from .freefall_native import NativeFreefallWorker
        cap,workers,confirm,fixture,_,actions=NativeDesktopTest.construct(self)
        # The original model saw an initial color; the intermediate observation
        # changes, but a distinct actual write-review frame restores the target.
        peer=self.root/'fictional-native-peer'
        raw=peer.read_text().replace("elif kind=='observe':frame('observation',q)",
            "elif kind=='observe':\n  if n==0:color=20\n  elif n==1:color=220\n  frame('observation',q)")
        raw=raw.replace("pts,ordinal=frame('review',q);r=receive()","color=20;pts,ordinal=frame('review',q);r=receive()")
        peer.write_text(raw)
        digest=hashlib.sha256(peer.read_bytes()).hexdigest()
        cap._factory=lambda:(workers.append(1) or NativeFreefallWorker(peer,digest))
        policy=object.__new__(GnomeDesktopProtection)
        policy.sample=fixture.sample;policy.withdrawn=fixture.withdrawn;policy.close=fixture.close
        policy.shell_consent_available=lambda:False;policy.authorize_once=fixture.authorize_once
        policy.begin_task=lambda:True;policy.task_interrupted=lambda:False
        policy.begin_wait=lambda:True;policy.end_wait=lambda:None
        policy._call=lambda name,*_:(0,) if name=='GetDrawingVersion' else None
        cap._policy_factory=lambda:policy
        brain=FreefallOwnedBrain(Config(provider='fake:fixture',decider='local',stt='off',log_sessions=False))
        class PipelineWire(Wire):
            def send(self,raw):
                super().send(raw)
                if type(raw) is not str:return
                q=json.loads(raw)
                if q['type']=='media.frame.meta' and q['data']['seq']==2:
                    self.emit('computer.commands',{'cmds':[dict(cmd_id='c_000000000001',line='click 30 25',seq=1,frame_seq=1,mode='drive')]})
                elif q['type']=='computer.command.results':
                    self.emit('task.updated',dict(task_id=1,state='done'))
                    self.emit('computer.label.updated',dict(label='Listening'))
        wire=PipelineWire()
        def bind(app,task,stop,current):
            session=FreefallSession(brain,current)
            session.socket=wire;session.session_id='owned-session';session.mode='drive'
            session.task_outcome=lambda tid:dict(task_id=tid,state='done',origin='user',outcome='completed')
            ask=FreefallDesktopAsk(session,task,stop,current,recipient_current=lambda *_:True)
            ask._started=True;ask._processed=1
            return ask
        cap._ask_factory=bind
        task=delegation.start(self.app,'fictional','fictional desktop task')
        result=cap.run(self.app,task,threading.Event(),progress=lambda _:True)
        self.assertEqual(result.receipts,('submitted',),(result,cap.setup_diagnostic()))
        self.assertEqual(actions,['click 30 25'])
        self.assertTrue(result.readback_changed and result.model_done)
        reply=wire.replies()[0]['data']['results'][0]
        self.assertTrue(reply['ok']);self.assertNotIn('observed',reply)
        with sqlite3.connect(self.app.path) as db:
            self.assertEqual(db.execute('SELECT state FROM visual_input_receipt WHERE task_id=?',(task.task_id,)).fetchall(),[('submitted',)])
        self.assertTrue(result.task_released and result.permission_retained)
