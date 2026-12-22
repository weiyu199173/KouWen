import itertools
import unittest

from desktop.grounding.order_turn import Evidence, OrderTurn, Speech
from desktop.grounding.order_turn_replay import (
    HELDOUT, MAIN_CASES, LastArrival, NoTerminalLatch, assess, common_events, load, replay,
)


def active():
    gate = OrderTurn("synthetic")
    gate.context("synthetic", 1, available=True)
    gate.begin("synthetic", 1, 1)
    return gate


class Replay(unittest.TestCase):
    def test_shared_suite(self):
        cases, _ = load(MAIN_CASES)
        self.assertEqual(len(cases), 14)
        for case in cases:
            with self.subTest(case=case["id"]):
                trail = replay(common_events(case["events"]), OrderTurn)
                self.assertTrue(assess(case, trail, "shared")["ok"], trail)

    def test_regression_includes_circle_this_item(self):
        cases, _ = load(HELDOUT)
        self.assertEqual(len(cases), 16)
        failed = {}
        for case in cases:
            trace = replay(case["events"], OrderTurn)
            if not assess(case, trace, "heldout")["ok"]:
                failed[case["id"]] = trace[-1]["reason"]
        self.assertEqual(failed, {})

    def test_failure_control_detects_stale_confirmation(self):
        cases, _ = load(MAIN_CASES)
        row = next(c for c in cases if c["id"] == "R07")
        inputs = common_events(row["events"])
        for method in (LastArrival, NoTerminalLatch):
            with self.subTest(method=method.__name__):
                outcome = assess(row, replay(inputs, method), "shared")
                self.assertFalse(outcome["ok"], outcome)
                self.assertEqual(outcome["cancel_replays"], 1, outcome)
                self.assertEqual(outcome["actual"]["target"], "A-017")

    def test_terminal_cancel_is_invariant_after_all_late_offer_permutations(self):
        late = [Speech("synthetic", 1, u, rev, final, "选这笔")
                for u, rev, final in [(1, 1, True), (1, 4, True), (1, 9, False), (2, 2, True)]]
        for perm in itertools.permutations(late):
            gate = active()
            gate.offer(Speech("synthetic", 1, 1, 2, True, "不用了"))
            for item in perm:
                e = Evidence(item.session, item.epoch, item.utterance, item.revision, 3, ("S-3",))
                decision = gate.offer(item, e)
                self.assertFalse(decision.accepted)
                self.assertEqual((decision.view.outcome, decision.view.target), ("cancel", None))

    def test_admissible_fresh_begin_can_recover(self):
        gate = active()
        gate.offer(Speech("synthetic", 1, 1, 3, True, "不用了"))
        self.assertTrue(gate.begin("synthetic", 1, 2).accepted)
        e = Evidence("synthetic", 1, 2, 1, 2, ("K-65",))
        item = Speech("synthetic", 1, 2, 1, True, "选这笔")
        self.assertEqual(gate.offer(item, e).view.target, "K-65")

    def test_same_number_partial_does_not_replace_but_final_can(self):
        gate = active()
        self.assertEqual(gate.offer(Speech("synthetic", 1, 1, 1, False, "这条")).view.outcome, "wait")
        self.assertEqual(gate.offer(Speech("synthetic", 1, 1, 1, False, "取消")).disposition, "stale_revision")
        self.assertEqual(gate.offer(Speech("synthetic", 1, 1, 1, True, "取消")).view.outcome, "cancel")

    def test_invalid_candidate_never_painted(self):
        for ids in (("A-12", "A-12"), ("人名",), ("A-12", "B-19"), (), ("A-12",)*9):
            with self.subTest(ids=ids):
                gate = active()
                item = Speech("synthetic", 1, 1, 1, True, "这条")
                ev = Evidence("synthetic", 1, 1, 1, 1, ids)
                self.assertEqual((gate.offer(item, ev).view.outcome, gate.view.target), ("clarify", None))

    def test_text_is_neither_retained_nor_returned(self):
        text = "虚构语料甲乙丙"
        gate = active()
        item = Speech("synthetic", 1, 1, 1, True, text)
        outcome = gate.offer(item)
        self.assertNotIn(text, repr(item))
        self.assertNotIn(text, repr(outcome))
        self.assertNotIn(text, repr(vars(gate)))

    def test_malformed_text_is_not_guessed(self):
        for words in ("这笔？", "这条有条件", "取消后给我看这笔", "算了，不过还是这个",
                      "这\u200b条", "报备不用了", "", "这"*257):
            with self.subTest(words=words):
                gate = active()
                ev = Evidence("synthetic", 1, 1, 1, 1, ("Q-123",))
                self.assertEqual(gate.offer(Speech("synthetic", 1, 1, 1, True, words), ev).view.outcome, "clarify")

    def test_bool_cannot_forge_revision_scope_or_observation_number(self):
        gate = active()
        self.assertFalse(gate.offer(Speech("synthetic", True, 1, 1, True, "取消")).accepted)
        self.assertFalse(gate.offer(Speech("synthetic", 1, True, 1, True, "取消")).accepted)
        self.assertFalse(gate.offer(Speech("synthetic", 1, 1, True, True, "取消")).accepted)
        ev = Evidence("synthetic", 1, 1, 1, True, ("Q-123",))
        self.assertEqual(gate.offer(Speech("synthetic", 1, 1, 1, True, "这条"), ev).view.outcome, "clarify")


if __name__ == "__main__":
    unittest.main()
