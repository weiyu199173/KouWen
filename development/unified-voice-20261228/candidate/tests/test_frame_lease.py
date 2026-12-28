from dataclasses import replace
from hashlib import sha256
from threading import Event, Thread
import unittest

from freefall.capture.ring import FrameRing
from freefall.types import Frame
from computer_engine.runtime.frame_contract import FrameMailbox
from computer_engine.runtime.frame_lease import FrameLease
from test_unified_route import auth, binding, frame


class LeaseTests(unittest.TestCase):
    def setUp(self):
        self.ring = FrameRing()
        self.f = self.ring.push(Frame(b"fixture", 960, 540, 0,meta={"meta_received":True,"captured":10.0,"client_ts":10.01}))
        i = replace(frame(), frame_seq=self.f.seq,
                    content_sha256=sha256(self.f.jpeg).hexdigest())
        self.box = FrameMailbox(i.epoch)
        self.assertTrue(self.box.publish(i, received_ns=11, now_clock_ref=i.clock_ref))
        b = binding(frame_identity=i)
        self.a = auth(b)
        self.now = 12
        self.target = lambda: True
        self.lease = FrameLease(b, ring=self.ring, mailbox=self.box, authority=lambda: self.a,
                                now_ns=lambda: self.now, clock_ref=i.clock_ref, max_age_ns=50,
                                target_current=lambda *_: self.target())

    def test_one_use(self):
        self.assertIs(self.lease.take(), self.f.jpeg)
        self.assertIsNone(self.lease.take())

    def test_expired_during_check(self):
        def wait():
            self.now = 61
            return True
        self.target = wait
        self.assertIsNone(self.lease.take())

    def test_revoke_during_check(self):
        def revoke():
            self.a = replace(self.a, image_allowed=False)
            return True
        self.target = revoke
        self.assertIsNone(self.lease.take())

    def test_replaced_frame(self):
        self.ring.push(replace(self.f))
        self.assertIsNone(self.lease.take())

    def test_wrong_content(self):
        self.f.jpeg = b"wrong"
        self.assertIsNone(self.lease.take())

    def test_stop_while_witness_waits(self):
        entered, release = Event(), Event()
        result = []
        def witness():
            entered.set()
            return release.wait(3)
        self.target = witness
        worker = Thread(target=lambda: result.append(self.lease.take()))
        worker.start()
        try:
            self.assertTrue(entered.wait(1))
            self.lease.cancel()
            self.assertTrue(worker.is_alive())
            self.assertIsNone(self.lease.take())
        finally:
            release.set()
            worker.join(4)
        self.assertEqual(result, [None])
