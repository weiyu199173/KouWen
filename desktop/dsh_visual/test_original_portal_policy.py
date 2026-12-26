"""Actual inherited native protocol-2 pipe, fictional frames and original Hub.

No real compositor, input, user data or external provider is used. Explicit
original Portal-only configuration must neither contact GNOME Shell nor ask
for a second product approval.
"""
import hashlib,io,threading,unittest
from PIL import Image
from desktop.assistant import delegation
from .freefall_native import NativeFreefallWorker
from .full_desktop import DesktopDecision,NativeDesktopCapability
from .original_portal_policy import OriginalPortalPolicy,PortalObservation
from .test_full_desktop import NativeDesktopTest,PEER


def portal_peer(*,unknown=False,denied=False):
    src=PEER.replace('UNKNOWN',repr(unknown)).replace("'ready_for_open','protocol':1","'ready_for_open','protocol':2")
    if denied:src=src.replace("if kind=='open':opened=True;emit(dict(kind='opened',id=ident));continue",
        "if kind=='open':emit(dict(kind='refused',id=ident));continue")
    src=src.replace("emit(dict(kind='write_gate',pts_ns=pts,ordinal=ordinal,**base));ack=receive()",
        """assert r['regions'] and all(len(box)==4 and box[0]<box[2] and box[1]<box[3] for box in r['regions'])
  if q['command'].startswith(('press ','type ')):assert r['regions']==[[0,0,50,40]]
  latest=time.monotonic_ns();n+=1
  emit(dict(kind='write_gate',pts_ns=latest,ordinal=n,review_pts_ns=pts,review_ordinal=ordinal,**base));ack=receive()""")
    src=src.replace("ack['pts_ns']==pts and ack['ordinal']==ordinal","ack['pts_ns']==latest and ack['ordinal']==n")
    src=src.replace("if not ack['allow']:emit(dict(kind='action_not_confirmed',**base));continue",
        """if not ack['allow']:emit(dict(kind='action_not_confirmed',**base));continue
  assert ack['owner_deadline_ns']>ack['policy_sampled_ns']>=latest""")
    return src


def construct(case,ask_factory,*,unknown=False,denied=False):
    p=case.root/'fictional-portal-only-worker';p.write_text(portal_peer(unknown=unknown,denied=denied));p.chmod(0o700)
    digest=hashlib.sha256(p.read_bytes()).hexdigest()
    workers=[];stages=[];reviews=[]
    def factory():
        w=NativeFreefallWorker(p,digest);workers.append(w);return w
    def own_review(a,t,command,witness,current):
        case.assertIs(type(witness),PortalObservation)
        case.assertTrue(witness.current())
        reviews.append(command);return current()
    def no_product(*_):case.fail('unexpected second product consent')
    cap=NativeDesktopCapability(case.app,worker_factory=factory,policy_factory=OriginalPortalPolicy,
        confirm_once=no_product,ask_factory=ask_factory,review_action=own_review,
        configured=lambda:True,release_guard=case.guard,original_portal_only=True)
    case.addCleanup(lambda:(cap.close(),cap.join(5)))
    return cap,workers,stages,reviews


class OriginalPortalPolicyTest(unittest.TestCase):
    setUp=NativeDesktopTest.setUp

    def test_actual_native_pointer_keyboard_one_grant_unmasked(self):
        pixels=[]
        def bind(app,task,stop,current):
            commands=['click 1 1','press ctrl+tab','type "test"'] if task.goal=='first real task' else ['scroll 25 20 0 120']
            def ask(png,facts,history):
                with Image.open(io.BytesIO(png)) as im:pixels.append(im.getpixel((1,1)))
                if commands:return DesktopDecision('action','verified' if facts['after_action'] else 'none',commands.pop(0))
                return DesktopDecision('done','verified','', 'fictional completion')
            return ask
        cap,workers,stages,reviews=construct(self,bind)
        from .test_original_portal_memory import native_owner,no_business_db
        with no_business_db(self):
            for goal,count in [('first real task',3),('second real task',1)]:
                with native_owner(self,goal) as task:
                    r=cap.run(self.app,task,threading.Event(),progress=lambda stage:stages.append(stage) is None)
                    self.assertEqual(r.receipts,('submitted',)*count,(r,cap.setup_diagnostic(),cap.result_diagnostic()))
                    self.assertTrue(r.permission_retained and r.task_released and r.readback_changed and r.model_done)
            cap.close();self.assertTrue(cap.join(5));self.assertTrue(self.guard.absent())
        self.assertEqual(len(workers),1);self.assertEqual(stages.count('os_consent'),1)
        self.assertNotIn('confirming',stages);self.assertEqual(pixels[0],(20,100,120))
        self.assertIn('click 1 1',reviews);self.assertIn('press ctrl+tab',reviews)

    def test_no_actual_portal_grant_no_observation_or_action(self):
        def bind(*_):self.fail('provider bound without OS grant')
        cap,workers,stages,reviews=construct(self,bind,denied=True)
        from .test_original_portal_memory import native_owner,no_business_db
        with no_business_db(self),native_owner(self,'denied') as task:
            r=cap.run(self.app,task,threading.Event(),progress=lambda stage:stages.append(stage) is None)
        self.assertFalse(r.receipts or reviews or r.permission_retained)
        self.assertEqual(stages,['os_consent'])

    def test_actual_unknown_effect_does_not_replay(self):
        def bind(app,task,stop,current):
            return lambda *_:DesktopDecision('action','none','click 2 2')
        cap,_,stages,reviews=construct(self,bind,unknown=True)
        from .test_original_portal_memory import native_owner,no_business_db
        with no_business_db(self),native_owner(self,'unknown native effect') as task:
            r=cap.run(self.app,task,threading.Event(),progress=lambda stage:True)
        self.assertEqual(r.receipts,('unknown',),cap.setup_diagnostic())
        self.assertTrue(r.uncertain_input);self.assertFalse(r.permission_retained)
        self.assertFalse(self.guard.absent())
        self.assertFalse(cap.available())

    def test_actual_original_brain_instant_with_protocol2_portal_witness(self):
        from .test_freefall_brain_client import OriginalNativeBrainTest
        from .freefall_brain_client import FreefallDesktopAsk
        brain=OriginalNativeBrainTest.setup_brain(self)
        sessions=[]
        def bind(app,task,stop,current):
            session=brain.new_session(current);sessions.append(session)
            return FreefallDesktopAsk(session,task,stop,current,recipient_current=lambda created,live:live() and created.get('provider')=='fake:demo')
        cap,workers,stages,reviews=construct(self,bind)
        from .test_original_portal_memory import native_owner,no_business_db
        with no_business_db(self,original_brain=True):
            for goal in ('scroll down','scroll up'):
                with native_owner(self,goal) as task:
                    r=cap.run(self.app,task,threading.Event(),progress=lambda stage:stages.append(stage) is None)
                    self.assertEqual(r.receipts,('submitted',),(r,cap.setup_diagnostic(),cap.result_diagnostic()))
                    self.assertTrue(r.permission_retained and r.task_released and r.readback_changed and r.model_done)
            cap.close();self.assertTrue(cap.join(5));self.assertTrue(self.guard.absent())
        self.assertEqual(len(workers),1);self.assertEqual(stages.count('os_consent'),1)
        self.assertTrue(all(s.closed for s in sessions));self.assertEqual(self.external,[])
