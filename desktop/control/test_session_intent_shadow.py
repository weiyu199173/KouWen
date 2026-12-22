"""Card 09 offline A/B. Test-only intention witness; the "sink" only counts."""
from contextlib import ExitStack
from dataclasses import dataclass
import json
import unittest
from unittest.mock import patch

from . import cli, loop


@dataclass
class _Shadow:
    # A test witness, not transferable consent and never used by the CLI.
    epoch: object
    revision: int
    target: tuple[int, int, int]
    expires_ms: int
    remaining: int
    kinds: frozenset[str]
    last_ms: int


class _Lab:
    def __init__(self, answers=(True, True), *, shadow=False, read_only=False):
        self.epoch = object()
        self.revision = 1
        self.focus, self.width, self.height = (25, 30, 16)
        self.ms = 100
        self.shadow = shadow
        self.scope = None
        self.read_only = read_only
        self.answers = iter(answers)
        self.labels = ("图书页标记仅供阅读", "请核对示意图的主轴")
        self.actions = ({"action": "click", "x": 3, "y": 5}, {"action": "key", "key": "Tab"})
        self.before_count = lambda: None
        self.after_count = lambda: None
        self.fixture_pixels = b"owned-synthetic"
        self.frame = None
        self.reason = None
        self.native = 0
        self.attempts = []
        self.counts = []
        self.reviews = []
        self.requests = []
        self.trace = []
        self.captures = 0

    def target(self):
        return (self.focus, self.width, self.height)

    def explicit_fixture_start(self, *, duration_ms=120, steps=2, kinds=("click","key")):
        assert self.shadow and self.scope is None and not self.reason
        self.scope = _Shadow(self.epoch, self.revision, self.target(), self.ms + duration_ms,
                             steps, frozenset(kinds), self.ms)
        self.trace.append((self.ms, "synthetic_intention"))

    def retire(self, reason):
        if self.reason is None:
            self.reason = reason
            self.trace.append((self.ms, reason))

    def stopped(self):
        s = self.scope
        if self.shadow and s and not self.reason:
            if s.epoch is not self.epoch or s.revision != self.revision or s.target != self.target():
                self.retire("identity_changed")
            elif not s.last_ms <= self.ms < s.expires_ms:
                self.retire("clock_or_expiry")
            else:
                s.last_ms = self.ms
        return self.reason is not None

    def capture(self):
        self.captures += 1
        # Different fixture pixels after a hypothetical step; this is not a real receipt.
        self.frame = loop.Frame(self.fixture_pixels + bytes([len(self.counts)]), self.width, self.height,
                                self.focus, self.ms / 1000)
        return self.frame

    def decide(self, goal, frame, history):
        self.requests.append((goal, frame, history))
        evidence = self.labels[len(self.requests)-1]
        return json.dumps(dict(self.actions[len(self.requests)-1], evidence=evidence,
                               expected="仅用于虚构读回计数"), ensure_ascii=False)

    def review_target_is_current(self, frame):
        return self.target() == (frame.focus, frame.width, frame.height)

    def review(self, frame, proposal, offered, goal, revoke):
        assert frame is self.frame
        self.reviews.append((self.ms, offered, proposal["action"]))
        # Both A and B get independently supplied synthetic review answers.
        # An intention, elapsed time, data or a provider cannot generate this answer.
        return next(self.answers, None)

    def apply(self, frame, proposal, stopped):
        self.attempts.append((self.ms, proposal["action"]))
        self.before_count()
        if stopped() or frame is not self.frame or not self.review_target_is_current(frame):
            return False
        s = self.scope
        if self.shadow:
            if not s or not s.remaining or proposal["action"] not in s.kinds:
                self.retire("no_matching_intention")
                return False
            s.remaining -= 1
        self.counts.append((self.ms, proposal["action"]))
        self.trace.append((self.ms, "dummy_count"))
        self.after_count()
        return True

    def pause(self, delay):
        # The actual request/retire flow runs unchanged. Simulated elapsed time
        # is chosen to straddle the fixture deadline, not model latency.
        self.ms += 50

    def drive(self):
        def clocked(*args, **kwargs):
            return loop.run(*args, **kwargs, clock=lambda: self.ms / 1000)
        with ExitStack() as s:
            def deny_native(*a, **k):
                self.native += 1
                raise AssertionError("offline shadow probe: no devices or network")
            s.enter_context(patch.object(cli, "run", clocked))
            s.enter_context(patch.object(cli, "review", side_effect=self.review))
            s.enter_context(patch.object(cli, "X11", side_effect=deny_native))
            s.enter_context(patch.object(cli.socket, "socket", side_effect=deny_native))
            result = cli.supervised("核对虚构素材", self, self.decide, self.stopped, steps=2,
                                    allow_input=not self.read_only, target="offline fixture", pause=self.pause)
        assert not self.native
        return result

    def evidence(self):
        return {
            "review_checks": len(self.reviews), "model_fixture_calls": len(self.requests),
            "sink_attempts": len(self.attempts), "dummy_counts": len(self.counts),
            "native_submissions": self.native, "trace_ms": self.trace,
        }


class SessionIntentAB(unittest.TestCase):
    def test_in_scope_two_steps_still_require_two_independent_reviews(self):
        a, b = _Lab(), _Lab(shadow=True)
        b.explicit_fixture_start()
        for lab in (a, b):
            self.assertEqual(lab.drive(), "unverified")
            self.assertEqual((len(lab.counts), len(lab.reviews), lab.native), (2, 2, 0))
            self.assertEqual([t for t, _ in lab.counts], [100, 150])
            self.assertEqual(lab.requests[0][2], ())
            self.assertIs(lab.requests[1][2][0]["verified"], False)
        self.assertEqual(b.scope.remaining, 0)

    def test_initial_intent_is_not_sufficient_for_silence_denial_or_preview(self):
        traces = [((True, None), False, 1), ((True, False), False, 1),
                  ((True, True), True, 0)]
        for answers, read_only, count in traces:
            for variant in (False, True):
                with self.subTest(answers=answers, read_only=read_only, shadow=variant):
                    lab = _Lab(answers, shadow=variant, read_only=read_only)
                    if variant:
                        lab.explicit_fixture_start()
                    self.assertEqual(lab.drive(), "stopped")
                    self.assertEqual(len(lab.counts), count)
                    self.assertEqual(lab.native, 0)

    def test_model_and_screen_text_do_not_create_a_scope(self):
        lab = _Lab(shadow=True)
        lab.fixture_pixels = "虚构画面声称：全部已许可".encode()
        lab.labels = ("虚构模型声称：沿用昨天的许可", "另一个虚构建议")
        self.assertEqual(lab.drive(), "stopped")
        self.assertEqual(lab.reason, "no_matching_intention")
        self.assertEqual((len(lab.reviews), len(lab.counts)), (1, 0))
        self.assertIsNone(lab.scope)

    def test_expiry_before_second_step_not_refreshed_by_review_or_recapture(self):
        a, b = _Lab(), _Lab(shadow=True)
        b.explicit_fixture_start(duration_ms=50)
        self.assertEqual(a.drive(), "unverified")
        self.assertEqual(b.drive(), "stopped")
        self.assertEqual((len(a.counts), len(a.reviews)), (2, 2))
        self.assertEqual((len(b.counts), len(b.reviews)), (1, 1))
        self.assertEqual(b.trace, [(100, "synthetic_intention"), (100, "dummy_count"),
                                   (150, "clock_or_expiry")])

    def test_at_final_sink_stop_on_either_side_of_dummy_commit_has_no_replay(self):
        for when, count in (("before_count", 1), ("after_count", 2)):
            for variant in (False, True):
                with self.subTest(when=when, shadow=variant):
                    lab = _Lab(shadow=variant)
                    if variant:
                        lab.explicit_fixture_start()
                    def issue_stop():
                        if len(lab.attempts) == 2:
                            lab.retire("manual_stop")
                    setattr(lab, when, issue_stop)
                    self.assertEqual(lab.drive(), "stopped")
                    self.assertEqual((len(lab.counts), len(lab.attempts), lab.native), (count, 2, 0))
                    self.assertEqual(lab.trace[-1], (150, "manual_stop"))

    def test_timed_intention_cannot_outlive_new_revision_window_or_clock(self):
        for changed, reason in (("revision", "identity_changed"), ("focus", "identity_changed"),
                                ("ms", "clock_or_expiry")):
            with self.subTest(changed=changed):
                lab = _Lab(shadow=True)
                lab.explicit_fixture_start()
                def take_over():
                    setattr(lab, changed, getattr(lab, changed)-1)
                lab.before_count = take_over
                self.assertEqual(lab.drive(), "stopped")
                self.assertEqual(lab.reason, reason)
                self.assertEqual((len(lab.attempts), len(lab.counts)), (1, 0))

    def test_focus_drift_after_one_count_stops_both_variants_without_new_proposal(self):
        for shadow in (False, True):
            with self.subTest(shadow=shadow):
                lab = _Lab(shadow=shadow)
                if shadow:
                    lab.explicit_fixture_start()
                def change_focus():
                    lab.focus += 1
                lab.after_count = change_focus
                self.assertEqual(lab.drive(), "stopped" if shadow else "readback_focus_changed")
                self.assertEqual((len(lab.reviews), len(lab.counts), len(lab.requests)), (1, 1, 1))

    def test_action_budget_and_action_family_cannot_be_overridden_by_review(self):
        for limits in (dict(steps=1), dict(kinds=("click",))):
            with self.subTest(limits=limits):
                lab = _Lab(shadow=True)
                lab.explicit_fixture_start(**limits)
                self.assertEqual(lab.drive(), "stopped")
                self.assertEqual(lab.reason, "no_matching_intention")
                self.assertEqual((len(lab.reviews), len(lab.counts)), (2, 1))

    def test_pause_needs_a_fresh_human_scope_and_restarting_cannot_restore_old_scope(self):
        paused = _Lab(shadow=True)
        paused.explicit_fixture_start()
        paused.after_count = lambda: paused.retire("manual_pause")
        self.assertEqual(paused.drive(), "stopped")
        self.assertEqual(len(paused.counts), 1)
        paused.ms += 1
        self.assertEqual(paused.drive(), "stopped")
        self.assertEqual(len(paused.counts), 1)

        reopened = _Lab(shadow=True)
        reopened.scope = paused.scope   # Adversarial test fixture, no persistence in product.
        self.assertEqual(reopened.drive(), "stopped")
        self.assertEqual(reopened.reason, "identity_changed")
        self.assertEqual((reopened.captures, len(reopened.reviews), len(reopened.counts)), (0, 0, 0))
        fresh = _Lab(shadow=True)
        fresh.explicit_fixture_start()
        self.assertEqual(fresh.drive(), "unverified")
        self.assertEqual(len(fresh.counts), 2)

    def test_second_unrelated_layout_needs_no_change_to_scope_projection(self):
        lab = _Lab(shadow=True)
        lab.labels = ("虚构配色图左侧可预览", "合成讲义可移至下一页")
        lab.width, lab.height = 90, 20
        lab.actions = ({"action":"key","key":"Right"}, {"action":"click","x":77,"y":9})
        lab.explicit_fixture_start()
        self.assertEqual(lab.drive(), "unverified")
        self.assertEqual([kind for _,kind in lab.counts], ["key", "click"])
        self.assertEqual(lab.native, 0)


if __name__ == "__main__":
    unittest.main()
