import ast,asyncio,unittest
from pathlib import Path
from types import SimpleNamespace as S
from freefall.capture.ring import FrameRing
from freefall.types import Frame
from freefall.decide.local import LocalDecider
from computer_engine.runtime.submitted_open import record_gio,previous_gio,verify_instant_gio
from computer_engine.runtime.patch_gio_open import patch_tree
from computer_engine.runtime.prepare_engine import once

OBS={'via':'gio-submitted','open':'app','opened_app':'Browser','registered_id':'demo.browser.desktop','submission_only':True}
class Brain:
    def __init__(self,p=.9,decider=None):
        self.ring=FrameRing();self.cfg=S(app_response_timeout_s=.005,done_threshold=.5)
        self.executor=S(s=S(owner=True,platform='linux'));self.killswitch=S(stopped=False)
        self.decider=decider or S(name='fixture-vision');self.p=p;self.calls=[]
        self.old=self.push(1,1);self.ack=S(posted_t=2,posted_client_t=20)
        record_gio(self.executor,S(verb='open',args={'text':'browser'}),self.old,self.ack,OBS)
    def push(self,seq,captured):
        f=Frame(b'fixture',1,1,float(seq)+4,changed=False,meta={'captured':captured,'meta_received':True})
        return self.ring.push(f,seq=seq)
    def _frames_held_now(self):return False
    async def _decide(self,q,*,text,images):
        self.calls.append((q[0].name,text,images[0]))
        return [S(probability=self.p,backend='fixture')]

class Test(unittest.IsolatedAsyncioTestCase):
    async def test_new_frame_plus_actual_verdict(self):
        b=Brain();f=b.push(2,21)
        self.assertIsNone(await verify_instant_gio(b))
        self.assertEqual(b.calls[0][0],'step_done')
        self.assertIs(b.calls[0][2],f)
        self.assertIsNotNone(previous_gio(b.executor,'DEMO.BROWSER.DESKTOP'))
        self.assertIsNotNone(previous_gio(b.executor,'Browser'))
    async def test_old_frame_or_unrelated_or_missing_verdict(self):
        b=Brain();b.push(2,19)
        self.assertIsNotNone(await verify_instant_gio(b));self.assertEqual(b.calls,[])
        for p in (0.1,None,float('nan'),True):
            b=Brain(p);b.push(2,21)
            self.assertIsNotNone(await verify_instant_gio(b))
            self.assertEqual(len(b.calls),1)
    async def test_real_local_decider_is_not_visual(self):
        b=Brain(decider=LocalDecider());b.push(2,21)
        self.assertIsNotNone(await verify_instant_gio(b));self.assertEqual(b.calls,[])
    async def test_no_receipt_for_previous_platform_or_unverified_owner(self):
        b=Brain()
        for owner,platform in [(False,'linux'),(True,'windows'),(True,'macos')]:
            sink=S(s=S(owner=owner,platform=platform))
            record_gio(sink,S(verb='open',args={'text':'browser'}),b.old,b.ack,OBS)
            self.assertIsNone(previous_gio(sink,'browser'))
    async def test_exact_stage_patch_original_retry_and_no_frame_guard(self):
        root=Path(__file__).resolve().parents[1]/'upstream/freefall/src'
        writes={}
        class Mem:
            def __init__(self,p):self.p=p
            def __truediv__(self,k):return Mem(self.p/k)
            def read_text(self):return writes.get(self.p,self.p.read_text())
            def write_text(self,s):writes[self.p]=s
        original=(root/'freefall/server/session.py').read_text()
        self.assertIn('if not_front and self.mode == "drive":',original)
        patch_tree(Mem(root),once)
        self.assertEqual(len(writes),3)
        for s in writes.values():ast.parse(s)
        staged=writes[root/'freefall/server/session.py']
        self.assertIn('not_front = await verify_instant_gio(b)',staged)
        self.assertIn('if not_front and self.mode == "drive" and not gio_submitted:',staged)
        self.assertIn('await self.instant_in_front(opened, self.opened_kind)',staged)
        loop=writes[root/'freefall/brain/loop.py']
        self.assertEqual(loop.count('if not await fresh_gio_frame(self):'),2)
        self.assertIn('submitted := previous_gio(self.executor, text)',loop)
