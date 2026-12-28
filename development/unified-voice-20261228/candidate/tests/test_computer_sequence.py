import asyncio
from dataclasses import replace
from hashlib import sha256
import unittest

from test_brain import make
from test_unified_route import Provider, auth, binding, enc, frame
from computer_engine.runtime.computer_sequence import ComputerSequence
from computer_engine.runtime.frame_contract import FrameMailbox


class SequenceTests(unittest.TestCase):
    def setUp(self):
        self.brain, _, _, _ = make([], max_turns=1)
        self.ring = self.brain.ring
        self.box = FrameMailbox(frame().epoch)
        self.now = 30
        self.seq = ComputerSequence(
            ring=self.ring, mailbox=self.box, authority=lambda: self.a,
            now_ns=lambda: self.now, clock_ref="clock-a", max_age_ns=50,
            target_current=lambda *_: True, scope_current=lambda *_: True,
            verify_receipt=lambda b, r: r == (b.request_id, "verified"))
        self.publish("first", "new")

    def publish(self, request, relation):
        f = self.ring.newest()
        mapping = replace(frame().mapping, source_width=f.width, source_height=f.height,
                          frame_width=f.width, frame_height=f.height)
        identity = replace(frame(), frame_seq=f.seq, mapping=mapping, captured_ns=self.now - 1,
                           content_sha256=sha256(f.jpeg).hexdigest())
        self.assertTrue(self.box.publish(identity, received_ns=self.now, now_clock_ref="clock-a"))
        self.b = binding(frame_identity=identity, request_id=request)
        self.a = auth(self.b, accepted_relation=relation)

    def execute(self):
        turn, jpeg = self.seq.begin(self.b)
        self.assertIs(jpeg, self.ring.newest().jpeg)
        p = Provider()
        turn.feed(p, enc("C", relation=self.a.accepted_relation,
                         goal="test", proposal="click 10 10"))
        p.finish()
        self.assertIsNotNone(turn.finish(p, exhausted=True))
        brain, planner, backend, _ = make([], max_turns=1)
        brain.ring = self.ring
        brain.provider, brain.gate = self.seq.prepare(turn)
        self.assertIsNone(self.seq.prepare(turn))
        self.assertFalse(self.seq.readback(turn, (self.b.request_id, "verified")))
        asyncio.run(brain.run("test"))
        self.assertEqual(planner.calls, [])
        self.assertEqual(sum(e.kind == "mouse_down" for e in backend.posted), 1)
        return turn

    def test_verified_steps(self):
        first = self.execute()
        self.assertFalse(self.seq.readback(first, ("first", "posted")))
        self.assertIsNone(self.seq.begin(replace(self.b, request_id="second")))
        self.assertTrue(self.seq.readback(first, ("first", "verified")))
        self.assertIsNone(self.seq.begin(replace(self.b, request_id="second")))
        self.ring.push(replace(self.ring.newest(), jpeg=b"second frame"))
        self.publish("intermediate", "continue")
        self.assertIsNone(self.seq.begin(self.b))
        self.now += 5
        self.ring.push(replace(self.ring.newest(), jpeg=b"post-verification"))
        self.publish("second", "continue")
        for change in (dict(revision=2), dict(task_id="other"), dict(request_id="first")):
            altered = replace(self.b, **change)
            self.a = auth(altered, accepted_relation="continue")
            self.assertIsNone(self.seq.begin(altered))
        self.a = auth(self.b, accepted_relation="continue")
        second = self.execute()
        self.assertFalse(self.seq.readback(second, ("first", "verified")))
        self.assertTrue(self.seq.readback(second, ("second", "verified")))

    def test_stop(self):
        turn = self.execute()
        self.seq.stop()
        self.assertFalse(self.seq.readback(turn, ("first", "verified")))
        self.assertIsNone(self.seq.begin(self.b))
