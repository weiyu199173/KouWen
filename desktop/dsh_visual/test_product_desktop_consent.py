"""No real desktop; actual old pipe, journal and same approved fixture peer."""
import threading,time,unittest
from desktop.assistant import delegation
from .full_desktop import NativeDesktopCapability
from .freefall_native import NativeUnavailable
from .product_desktop_consent import ProductDesktopConsent
from .test_full_desktop import NativeDesktopTest as _Base

class ProductConsentTest(unittest.TestCase):
    setUp=_Base.setUp
    construct=_Base.construct

    def test_known_worker_close_retains_only_same_product_peer_and_new_os_open(self):
        cap,workers,confirm,policy,*_=self.construct()
        holder=ProductDesktopConsent(lambda:True)
        cap._product=holder;cap._product_generation=holder.generation()
        policy.retained_consent_current=lambda:policy.approvals==1 and not policy.closed
        # The actual owned inherited-pipe worker closes positively, but its
        # task unbind has a missing ACK (fictional forced failure before send).
        original=cap._factory
        def once():
            w=original()
            def fail():raise NativeUnavailable('fictional unbind missing')
            w.unbind=fail
            return w
        cap._factory=once
        first=delegation.start(self.app,'fictional','fictional known release')
        a=cap.run(self.app,first,threading.Event(),progress=lambda stage:True)
        self.assertTrue(a.task_released);self.assertFalse(a.permission_retained);self.assertTrue(self.guard.absent())
        self.assertTrue(holder.remembered());self.assertFalse(policy.closed);self.assertFalse(cap.permission_active())
        self.assertTrue(cap.reopen_available());self.assertEqual(confirm,[1])
        # Fresh original task/OS grant, same explicit old approved product
        # peer; no capture/open occurs until actual run. No duplicate consent.
        bcap=NativeDesktopCapability(self.app,worker_factory=original,policy_factory=lambda: self.fail('unexpected new product policy'),
            confirm_once=lambda *a:self.fail('unexpected repeat product prompt'),ask_factory=cap._ask_factory,
            review_action=cap._review,configured=lambda:True,release_guard=self.guard,product_consent=holder)
        self.addCleanup(lambda:(holder.revoke(),bcap.close(),bcap.join(4)))
        second=delegation.start(self.app,'fictional','fictional separate goal')
        stages=[];b=bcap.run(self.app,second,threading.Event(),progress=lambda stage:stages.append(stage) is None)
        self.assertTrue(b.permission_retained and b.task_released);self.assertEqual(workers,[1,1]);self.assertEqual(policy.approvals,1)
        self.assertFalse(holder.remembered());self.assertNotIn('confirming',stages);self.assertIn('os_consent',stages)
        holder.revoke();bcap.close();self.assertTrue(bcap.join(4));self.assertTrue(policy.closed);self.assertTrue(self.guard.absent())

    def test_unknown_worker_release_and_explicit_revocation_never_park(self):
        cap,_,_,policy,*_=self.construct(unknown=True)
        holder=ProductDesktopConsent(lambda:True);cap._product=holder;cap._product_generation=holder.generation()
        policy.retained_consent_current=lambda:policy.approvals==1 and not policy.closed
        task=delegation.start(self.app,'fictional','fictional uncertain input')
        r=cap.run(self.app,task,threading.Event(),progress=lambda stage:True)
        self.assertTrue(r.uncertain_input);self.assertFalse(holder.remembered());self.assertFalse(cap.reopen_available());self.assertTrue(policy.closed)

    def test_holder_revocation_owner_change_and_foreign_generation(self):
        class Policy:
            def __init__(self):self.closed=threading.Event();self.known=True
            def retained_consent_current(self):return not self.closed.is_set()
            def withdrawn(self):return self.closed.is_set()
            def close(self):self.closed.set();return self.known
        live=threading.Event();live.set();h=ProductDesktopConsent(live.is_set)
        p=Policy();old=h.generation();self.assertTrue(h.park(old,p));self.assertTrue(h.remembered())
        self.assertIsNone(h.checkout(old+1));h.revoke();self.assertTrue(p.closed.wait(2));self.assertFalse(h.remembered());self.assertFalse(h.park(old,p))
        for _ in range(100):
            if h.current(h.generation()):break
            time.sleep(.01)
        q=Policy();self.assertTrue(h.park(h.generation(),q));live.clear();self.assertTrue(q.closed.wait(2));self.assertFalse(h.remembered())
        self.assertIsNone(h.checkout(h.generation()))
