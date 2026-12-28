"""Use the pinned upstream Brain fixture, including its DryRunBackend."""
import asyncio
import unittest
from dataclasses import replace
from hashlib import sha256

from test_brain import make, FakeDecider
from test_unified_route import frame, binding, auth, finish, enc
from computer_engine.runtime.prepared_first import PreparedFirst


class PreparedTests(unittest.TestCase):
    def setup_turn(self, proposal="click 10 10", risk=0):
        self.brain, self.planner, self.backend, _ = make(
            [], decider=FakeDecider({"risk": risk}), max_turns=1)
        f = self.brain.ring.latest(1)[0]
        ident = replace(frame(), frame_seq=f.seq, content_sha256=sha256(f.jpeg).hexdigest(),
                        mapping=replace(frame().mapping, source_width=f.width,
                                        source_height=f.height, frame_width=f.width,
                                        frame_height=f.height))
        b = binding(frame_identity=ident)
        turn, _ = finish(enc("C", relation="new", goal="test", proposal=proposal), b)
        self.current = auth(b, accepted_relation="new")
        self.now = 1
        self.witness = lambda i: i == ident
        self.stream = PreparedFirst(turn, ring=self.brain.ring, authority=lambda: self.current,
                                    witness=lambda i: self.witness(i), now_ns=lambda: self.now)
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
