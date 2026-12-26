"""Actual private protocol-2 host gate, fictional native peer and Shell metadata."""
import hashlib
import sqlite3
import threading
import time
import unittest
from desktop.assistant import delegation
from .desktop_policy import GnomeDesktopProtection
from .freefall_native import NativeFreefallWorker
from . import test_full_desktop as native

class TargetScopeTest(unittest.TestCase):
    setUp=native.NativeDesktopTest.setUp

    def run_peer(self,changed=False,future=False):
        cap,workers,confirm,fixture,_,actions=native.NativeDesktopTest.construct(self)
        fixture.start=fixture.start//1000*1000
        peer=self.root/'fictional-native-peer'
        src=peer.read_text().replace("'ready_for_open','protocol':1","'ready_for_open','protocol':2")
        # Send a genuinely NEW native sequence at the write gate after the
        # reviewed candidate. Same source/target is the Rust-side assertion;
        # this private synthetic peer tests the actual host half independently.
        src=src.replace("emit(dict(kind='write_gate',pts_ns=pts,ordinal=ordinal,**base));ack=receive()",
            """assert r['regions']==[[2,0,50,40]]
  latest=time.monotonic_ns()+FUTURE
  emit(dict(kind='write_gate',pts_ns=latest,ordinal=ordinal+1,review_pts_ns=pts,review_ordinal=ordinal,**base));ack=receive()""".replace('FUTURE','1000000000' if future else '0'))
        src=src.replace("ack['pts_ns']==pts and ack['ordinal']==ordinal","ack['pts_ns']==latest and ack['ordinal']==ordinal+1")
        src=src.replace("if not ack['allow']:emit(dict(kind='action_not_confirmed',**base));continue","""if not ack['allow']:
   assert ack['policy_sampled_ns']==0 and ack['owner_deadline_ns']==0;emit(dict(kind='action_not_confirmed',**base));continue
  assert ack['owner_deadline_ns']>ack['policy_sampled_ns']>=latest and not FUTURE""".replace('FUTURE','True' if future else 'False'))
        peer.write_text(src);digest=hashlib.sha256(peer.read_bytes()).hexdigest()
        cap._factory=lambda:(workers.append(1) or NativeFreefallWorker(peer,digest))
        p=object.__new__(GnomeDesktopProtection)
        p.sample=fixture.sample;p.withdrawn=fixture.withdrawn;p.close=fixture.close
        p.shell_consent_available=lambda:False;p.authorize_once=fixture.authorize_once
        p.begin_task=lambda:True;p.task_interrupted=lambda:False;p.begin_wait=lambda:True;p.end_wait=lambda:None
        calls=[]
        def state():
            calls.append(1);us=time.monotonic_ns()//1000
            return dict(phase='active',epoch=2 if changed else 1,sampled_us=us,epoch_started_us=fixture.start//1000,
                        monitor=[0,0,50,40],masks=[[0,0,5,5]],focus=2,focus_masked=False,
                        focus_rect=[5,5,45,35],shell_overview=False),us*1000-1,time.monotonic_ns()
        p._state=state
        cap._policy_factory=lambda:p
        task=delegation.start(self.app,'fictional','fictional native target scope')
        r=cap.run(self.app,task,threading.Event(),progress=lambda _:True)
        with sqlite3.connect(self.app.path) as db:
            submitted=db.execute("SELECT count(*) FROM visual_input_receipt WHERE task_id=? AND state='submitted'",(task.task_id,)).fetchone()[0]
        return r,submitted,calls,cap
    def test_current_same_scope_new_candidate_goes_through_original_durable_gate(self):
        r,submitted,calls,cap=self.run_peer()
        self.assertEqual(r.receipts,('submitted',),(r,cap.setup_diagnostic()))
        self.assertEqual(submitted,1);self.assertTrue(calls);self.assertTrue(r.readback_changed and r.task_released)
    def test_changed_actual_scope_or_unissued_future_frame_never_submits(self):
        for changed,future in ((True,False),(False,True)):
            with self.subTest(changed=changed,future=future):
                r,submitted,calls,cap=self.run_peer(changed,future)
                self.assertEqual(submitted,0,(r,cap.setup_diagnostic()))
                self.assertNotIn('submitted',r.receipts)
                cap.close();cap.join(3)
