"""Owner-thread/guard regressions plus optional live headless Chromium.

Tests with fake native foreground are contract tests, never desktop evidence.
"""
import os
from pathlib import Path
import threading
import time
import unittest

from .workflow import BrowserScope
from .workflow_browser import DomProof
from .workflow_guard import Loss,Stage
from .workflow_source_owner import BrowserSourceOwner,NativeForeground


class Lab:
    scope=BrowserScope(45670,"owned-fake-browser")

    def __init__(self):
        self.created=None
        self.ids=[]
        self.closed=False
        self.close_mode=None
        self.close_calls=0
        self.row="atlas-lake"
        self.text="目标：镜湖\n测段号：ST-047\n曝光：12.50 秒"
        self.revision="same-bound-document"
        self.epoch=5
        self.active=True
        self.bound="fake-native-process-window-generation"
        self.hook=None
        self.event=None
        self.sample_calls=0

    def new(self,event):
        self.created=threading.get_ident()
        self.event=event
        return self

    def read_dom(self,scope,row):
        if scope!=self.scope or row!=self.row:raise AssertionError("incorrect scope")
        self.ids.append(threading.get_ident())
        if self.hook is not None:self.hook()
        return DomProof(row,self.revision,self.text,True)

    def native(self,scope):
        self.sample_calls+=1
        return NativeForeground(scope.window,self.bound,self.epoch,self.active)

    def close(self):
        if threading.get_ident()!=self.created:raise AssertionError("foreign browser teardown")
        self.close_calls+=1
        if self.close_mode=="raise":raise RuntimeError("owned cleanup failed")
        if self.close_mode=="unconfirmed":return False
        self.closed=True


class Contract(unittest.TestCase):
    def make(self,*,headless=False,probe=.20,heartbeat=.55,poll=.025,startup=1):
        self.lab=Lab()
        self.b=BrowserSourceOwner.__new__(BrowserSourceOwner)
        self.b._setup("atlas",self.lab.row,headless,self.lab.native,self.lab.new,
                      poll=poll,heartbeat=heartbeat,startup=startup,probe=probe)
        self.addCleanup(self.b.close)
        self.assertTrue(self.b.start())
        return self.b

    def pause_next(self):
        entered=threading.Event();release=threading.Event()
        self.addCleanup(release.set)
        def block():
            entered.set()
            release.wait(2)
        self.lab.hook=block
        return entered,release

    def until(self,predicate):
        end=time.monotonic()+1.5
        while time.monotonic()<end:
            if predicate():return
            time.sleep(.005)
        self.fail("expected source transition not observed")

    def test_fresh_serials_owner_thread_and_strict_grade(self):
        self.make()
        self.assertEqual(self.b.read_dom().body,self.lab.text)
        g=self.b.begin_gate()
        self.assertIsNotNone(g)
        a,b=self.b.checkpoint(),self.b.checkpoint()
        self.assertIsNotNone(a)
        self.assertGreater(b.serial,a.serial)
        self.assertEqual((a.binding,a.document,a.foreground),(b.binding,b.document,b.foreground))
        self.assertTrue(g.checkpoint(Stage.LAUNCH,a))
        self.assertTrue(g.checkpoint(Stage.SUBMIT,b))
        self.assertIsNone(self.b.begin_gate())
        self.assertNotEqual(self.lab.created,threading.get_ident())
        self.assertEqual(set(self.lab.ids),{self.lab.created})
        self.assertTrue(self.b.close())
        self.assertTrue(self.lab.closed)

    def test_headless_ignores_even_fake_favorable_native_provider(self):
        self.make(headless=True)
        self.assertIsNotNone(self.b.read_dom())
        self.assertIsNone(self.b.checkpoint())
        self.assertIsNone(self.b.begin_gate())
        self.assertEqual(self.lab.sample_calls,0)

    def test_leave_return_epoch_invalidates_before_next_permit(self):
        self.make()
        g=self.b.begin_gate()
        self.lab.epoch+=1  # genuine platform witness must count this independently
        self.assertIsNone(self.b.checkpoint())
        self.until(lambda:g.state().loss is not None)
        self.assertEqual(g.state().loss,Loss.SOURCE_LOST)
        self.assertFalse(g.checkpoint(Stage.LAUNCH,None))

    def test_change_in_document_revision_even_same_body_revokes(self):
        self.make()
        g=self.b.begin_gate()
        self.lab.revision="same-title-new-document"
        self.until(lambda:g.state().loss is not None)
        self.assertEqual(g.state().loss,Loss.SOURCE_LOST)
        self.assertIsNone(self.b.checkpoint())

    def test_foreground_must_survive_both_sides_of_dom_read(self):
        self.make()
        g=self.b.begin_gate()
        self.lab.hook=lambda:setattr(self.lab,"active",False)
        self.assertIsNone(self.b.checkpoint())
        self.until(lambda:g.state().loss is not None)
        self.assertEqual(g.state().loss,Loss.SOURCE_LOST)

    def test_event_latches_while_browser_and_editor_are_both_blocked(self):
        self.make(heartbeat=1.0)
        editor_can_return=threading.Event();editor_has_gate=threading.Event();status=[]
        self.addCleanup(editor_can_return.set)
        def editor_worker():
            g=self.b.begin_gate()
            status.append(g)
            editor_has_gate.set()
            editor_can_return.wait(2)
            status.append(g.checkpoint(Stage.LAUNCH,self.b.checkpoint()))
        editor=threading.Thread(target=editor_worker)
        editor.start()
        self.addCleanup(lambda:editor.join(2))
        self.assertTrue(editor_has_gate.wait(1))
        self.assertIsNotNone(status[0])
        entered,release=self.pause_next()
        self.assertTrue(entered.wait(1))
        self.b.latch_loss(Loss.SOURCE_LOST)
        self.assertTrue(editor.is_alive())
        self.assertEqual(status[0].state().loss,Loss.SOURCE_LOST)
        editor_can_return.set()
        editor.join(1)
        self.assertEqual(status[1:], [False])
        release.set()
        self.assertTrue(self.b.close())

    def test_gate_denies_before_owner_publishes_loss_or_wakes_waiters(self):
        self.make()
        gate=self.b.begin_gate()
        self.assertIsNotNone(gate)
        entered=threading.Event();release=threading.Event()
        real_latch=gate.latch_loss
        def delayed_latch(reason):
            entered.set()
            release.wait(2)
            real_latch(reason)
        gate.latch_loss=delayed_latch
        t=threading.Thread(target=lambda:self.b.latch_loss(Loss.SOURCE_LOST))
        t.start()
        try:
            self.assertTrue(entered.wait(1))
            # Only inspect raw fields for this controlled race test: the
            # public owner lock is intentionally held until the gate denies.
            self.assertIsNone(self.b._loss)
            self.assertFalse(self.b._dead.is_set())
            self.assertIsNone(gate.state().loss)
        finally:
            release.set();t.join(2)
        self.assertFalse(t.is_alive())
        self.assertEqual(gate.state().loss,Loss.SOURCE_LOST)
        self.assertEqual(self.b.loss,Loss.SOURCE_LOST)
        self.assertTrue(self.b._dead.is_set())

    def test_terminated_owner_is_not_confirmation_of_failed_teardown(self):
        for mode in ("raise","unconfirmed"):
            with self.subTest(mode=mode):
                self.make()
                self.lab.close_mode=mode
                self.assertFalse(self.b.close())
                self.assertFalse(self.b._worker.is_alive())
                self.assertFalse(self.lab.closed)
                self.assertFalse(self.b.close())
                self.assertEqual(self.lab.close_calls,1)

    def test_watchdog_latches_without_any_editor_probe(self):
        self.make(heartbeat=.12,poll=.02)
        g=self.b.begin_gate()
        entered,release=self.pause_next()
        self.assertTrue(entered.wait(1))
        self.until(lambda:g.state().loss is not None)
        self.assertEqual(g.state().loss,Loss.OBSERVATION_UNAVAILABLE)
        self.assertIsNone(self.b.checkpoint())
        release.set()
        self.assertTrue(self.b.close())

    def test_request_timeout_drops_late_value_and_never_rearms(self):
        self.make(heartbeat=1.0,probe=.12)
        g=self.b.begin_gate()
        entered,release=self.pause_next()
        self.assertTrue(entered.wait(1))
        before=time.monotonic()
        self.assertIsNone(self.b.checkpoint())
        self.assertLess(time.monotonic()-before,.40)
        self.assertEqual(g.state().loss,Loss.OBSERVATION_UNAVAILABLE)
        self.assertFalse(self.b.close())  # owner is still blocked; no kill
        release.set()
        self.assertTrue(self.b.close())
        self.assertIsNone(self.b.read_dom())
        self.assertIsNone(self.b.begin_gate())

    def test_one_request_inflight_no_command_queue_or_cached_value(self):
        self.make(probe=.40,heartbeat=1.0)
        entered,release=self.pause_next()
        self.assertTrue(entered.wait(1))
        result=[]
        t=threading.Thread(target=lambda:result.append(self.b.read_dom()))
        t.start()
        self.addCleanup(lambda:t.join(2))
        self.until(lambda:self.b._req is not None)
        self.assertIsNone(self.b.read_dom())
        release.set()
        t.join(1)
        self.assertEqual(len(result),1)
        self.assertIs(type(result[0]),DomProof)

    def test_browser_loss_wakes_pending_request_before_its_deadline(self):
        self.make(probe=.45,heartbeat=1.0)
        entered,release=self.pause_next()
        self.assertTrue(entered.wait(1))
        seen=[]
        q=threading.Thread(target=lambda:seen.append(self.b.read_dom()))
        q.start()
        self.addCleanup(lambda:q.join(2))
        self.until(lambda:self.b._req is not None)
        before=time.monotonic()
        self.lab.event(Loss.SOURCE_LOST)
        q.join(.20)
        self.assertFalse(q.is_alive())
        self.assertLess(time.monotonic()-before,.25)
        self.assertEqual(seen,[None])
        release.set()
        self.assertTrue(self.b.close())


@unittest.skipUnless(os.getenv("XK_CHROMIUM"),"known sandbox-capable Chromium executable required")
class RealLinuxDom(unittest.TestCase):
    def test_exact_record_from_two_canonical_fixture_shapes_no_native_authority(self):
        chromium=Path(os.environ["XK_CHROMIUM"])
        cases=(("atlas","atlas-bridge","目标：星桥\n测段号：ST-074\n曝光：12.05 秒"),
               ("seeds","seeds-moss","名称：青苔盒\n库位：R-031\n备用袋：07 袋"))
        for dataset,row,want in cases:
            with self.subTest(dataset=dataset),BrowserSourceOwner(dataset,row,chromium=chromium) as b:
                a=b.read_dom();c=b.read_dom()
                self.assertEqual(a.body,want)
                self.assertEqual(c.revision,a.revision)
                self.assertIsNone(b.checkpoint())
                self.assertIsNone(b.begin_gate())
                b.latch_loss(Loss.SOURCE_LOST)
                self.assertIsNone(b.read_dom())


if __name__=="__main__":unittest.main()

