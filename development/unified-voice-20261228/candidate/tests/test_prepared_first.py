"""Use the pinned upstream Brain fixture, including its DryRunBackend."""
import asyncio
import unittest
from dataclasses import replace
from hashlib import sha256

from test_brain import make, FakeDecider
from test_unified_route import frame, binding, auth, finish, enc
from computer_engine.runtime.prepared_first import PreparedFirst, ScopedFirstGate
from computer_engine.runtime.frame_contract import FrameMailbox
from computer_engine.runtime.frame_lease import FrameLease


class PreparedTests(unittest.TestCase):
    def setup_turn(self, proposal="click 10 10", risk=0):
        self.brain, self.planner, self.backend, _ = make(
            [], decider=FakeDecider({"risk": risk}), max_turns=1)
        f = self.brain.ring.latest(1)[0]
        f.meta.update(meta_received=True, captured=10.0, client_ts=10.01)
        ident = replace(frame(), frame_seq=f.seq, content_sha256=sha256(f.jpeg).hexdigest(),
                        mapping=replace(frame().mapping, source_width=f.width,
                                        source_height=f.height, frame_width=f.width,
                                        frame_height=f.height))
        b = binding(frame_identity=ident)
        turn, _ = finish(enc("C", relation="new", goal="test", proposal=proposal), b)
        self.current = auth(b, accepted_relation="new")
        self.now = 12
        self.witness = lambda i: i == ident
        self.box = FrameMailbox(ident.epoch)
        self.assertTrue(self.box.publish(ident, received_ns=11, now_clock_ref=ident.clock_ref))
        self.lease = FrameLease(b, ring=self.brain.ring, mailbox=self.box,
            authority=lambda: self.current, now_ns=lambda: self.now,
            clock_ref=ident.clock_ref,max_age_ns=50,target_current=lambda *_: True)
        self.assertIs(self.lease.take(), f.jpeg)
        self.stream = PreparedFirst(turn, lease=self.lease, authority=lambda: self.current,
                                    witness=lambda i: self.witness(i), now_ns=lambda: self.now,
                                    space=self.brain.space)
        self.brain.provider = self.stream

    def run_turn(self):
        result = asyncio.run(self.brain.run("test"))
        self.assertEqual(self.planner.calls, [])
        return result

    def test_click_once(self):
        self.setup_turn()
        result = self.run_turn()
        self.assertEqual([t.command for t in result.timings], ["click 10 10"])
        self.assertEqual([e.kind for e in self.backend.posted].count("mouse_down"), 1)
        async def replay():
            return [x async for x in self.stream.stream([], images=self.brain.ring.latest(1), max_tokens=1)]
        self.assertEqual(asyncio.run(replay()), [])

    def test_original_gate_denies(self):
        self.setup_turn('type "delete everything"', risk=4)
        self.brain.cfg.dry_run = False  # original live policy, still DryRunBackend
        self.brain.gate.live = True
        self.assertEqual(self.run_turn().timings[0].extra["verdict"], "deny")
        self.assertFalse(self.backend.posted)

    def test_recheck(self):
        for case in ("cancel", "expire", "revoke", "frame"):
            with self.subTest(case=case):
                self.setup_turn()
                seen = []
                def changed(i):
                    seen.append(i)
                    if case == "cancel":
                        self.stream.cancel()
                    elif case == "expire":
                        self.now = 1000
                    elif case == "revoke":
                        self.current = replace(self.current, input_allowed=False)
                    else:
                        self.brain.ring.push(replace(self.brain.ring.latest(1)[0], jpeg=b"changed"))
                    return True
                self.witness = changed
                self.run_turn()
                self.assertFalse(self.backend.posted)
                self.assertEqual(seen, [self.current.binding.frame_identity])

    def test_scoped_c_without_risk_or_prompt(self):
        from unittest.mock import AsyncMock
        self.setup_turn('type "demo"', risk=4)
        gate = ScopedFirstGate(self.stream, scope_current=lambda b, c: b == self.current.binding)
        gate.confirm = AsyncMock()
        gate.risk = AsyncMock()
        self.brain.gate = gate
        self.brain.cfg.dry_run = False
        result = self.run_turn()
        self.assertEqual(result.timings[0].extra["verdict"], "allow")
        self.assertTrue(self.backend.posted)
        gate.confirm.assert_not_called()
        gate.risk.assert_not_called()

    def test_scope_lost_before_dispatch(self):
        for grants in ([False], [True, False]):
            with self.subTest(grants=grants):
                self.setup_turn()
                allowed = iter(grants)
                self.brain.gate = ScopedFirstGate(
                    self.stream, scope_current=lambda b, c: next(allowed, False))
                self.assertEqual(self.run_turn().timings[0].extra["verdict"], "deny")
                self.assertFalse(self.backend.posted)

    def test_scoped_click_and_stop(self):
        from unittest.mock import AsyncMock
        for stop in (False, True):
            with self.subTest(stop=stop):
                self.setup_turn(risk=4)
                calls = []
                def scope(binding, command):
                    calls.append(command.verb)
                    if stop and len(calls) == 2:
                        self.stream.cancel()
                    return True
                gate = ScopedFirstGate(self.stream, scope_current=scope)
                gate.risk = AsyncMock()
                gate.confirm = AsyncMock()
                self.brain.gate = gate
                self.run_turn()
                self.assertEqual(calls, ["click", "click"])
                self.assertEqual(bool(self.backend.posted), not stop)
                gate.risk.assert_not_called()
                gate.confirm.assert_not_called()
