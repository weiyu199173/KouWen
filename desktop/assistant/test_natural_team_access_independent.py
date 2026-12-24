"""Independent narrow local contract for the new fake-only Team capability.

Uses only two owned local listening fixtures (never serves an HTTP request),
stdlib, the actual capability and private gateway guards. The unknown group
test represents the existing guard's unconfirmed predecessor state; it does
not simulate successful process cleanup. No real model, device, GUI or SDK.
Run only against the exact reviewed implementation; absent source is failure.
"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import threading
import time
import unittest
from unittest.mock import patch

from desktop.assistant.natural_team_fixture import NaturalTeamFixtureAccess
from desktop.assistant.dsh import DshGateway


ROOT = "a" * 32
FOREIGN_ROOT = "b" * 32
REQ1 = "c" * 24
REQ2 = "d" * 24
REQ3 = "e" * 24


class IndependentTeamCapability(unittest.TestCase):
    def setUp(self):
        self.receivers = tuple(
            ThreadingHTTPServer(("127.0.0.1", 0), BaseHTTPRequestHandler)
            for _ in range(2)
        )
        for server in self.receivers:
            self.addCleanup(server.server_close)
        self.access = self.make()

    def make(self, **overrides):
        args = {"receivers": self.receivers, "deadline": time.monotonic() + 60}
        args.update(overrides)
        return NaturalTeamFixtureAccess(**args)

    def bind(self, revision=1, request_id=REQ1, turn=1, *, root=ROOT, current=None):
        return self.access.bind(scope=(root, revision), request_id=request_id,
                                turn=turn, current=current or (lambda: True))

    def counters(self, turns, received):
        report = self.access.report()
        self.assertEqual(report["boundTurns"], turns)
        self.assertEqual(report["reservedStreams"], 10 * turns)
        self.assertEqual(report["reservedChildren"], turns)
        self.assertEqual(report["reservedTasks"], turns)
        self.assertEqual(report["received"], received)

    def test_owned_exact_receivers_and_bounded_clock_only(self):
        first, second = self.receivers
        unbound = ThreadingHTTPServer(("127.0.0.1", second.server_port),
                                      BaseHTTPRequestHandler, bind_and_activate=False)
        self.addCleanup(unbound.server_close)
        for bad in ((first,), (first, first), (first, object()),
                    (first, unbound), [first, second]):
            with self.subTest(bad=type(bad)):
                with self.assertRaises(ValueError):
                    self.make(receivers=bad)
        for deadline in (time.monotonic() - 1, time.monotonic() + 181):
            with self.assertRaises(ValueError):
                self.make(deadline=deadline)
        self.counters(0, 0)

    def test_bound_but_not_admitted_current_exact_receiver_only(self):
        a, b = self.receivers
        ticket = self.bind()
        self.counters(1, 0)
        self.assertTrue(self.access.has_turn_budget())
        self.assertEqual(self.access.launch_config(),
                         {"fixturePort": a.server_port, "streamBudget": 10})
        self.assertFalse(self.access.attempt(a))
        self.assertFalse(self.access.attempt(b))
        self.assertFalse(self.access.admit(object()))
        self.assertTrue(self.access.admit(ticket))
        self.assertFalse(self.access.admit(ticket))
        wrong = ThreadingHTTPServer(("127.0.0.1", 0), BaseHTTPRequestHandler)
        self.addCleanup(wrong.server_close)
        for receiver in (b, wrong, object(), a.server_port):
            self.assertFalse(self.access.attempt(receiver))
        for _ in range(10):
            self.assertTrue(self.access.attempt(a))
        self.assertFalse(self.access.attempt(a))
        self.counters(1, 10)

    def test_two_same_root_revisions_reserve_twenty_without_refund_or_stale_effect(self):
        a, b = self.receivers
        old = self.bind()
        self.assertTrue(self.access.admit(old))
        for _ in range(3):
            self.assertTrue(self.access.attempt(a))
        with self.assertRaises(ValueError):
            self.bind(2, REQ2, 2)  # active prior revision is not retired
        self.counters(1, 3)
        self.access.revoke((FOREIGN_ROOT, 1), request_id=REQ1)
        self.assertTrue(self.access.attempt(a))
        self.access.revoke((ROOT, 1), request_id=REQ2)
        self.assertTrue(self.access.attempt(a))
        self.access.revoke((ROOT, 1), request_id=REQ1)
        self.assertFalse(self.access.attempt(a))
        self.assertFalse(self.access.admit(old))
        for args in ((2, REQ1, 2, ROOT), (2, REQ2, 1, ROOT),
                     (3, REQ2, 2, ROOT), (1, REQ2, 2, FOREIGN_ROOT)):
            revision, request_id, turn, root = args
            with self.assertRaises(ValueError):
                self.bind(revision, request_id, turn, root=root)
        self.counters(1, 5)
        current = self.bind(2, REQ2, 2)
        self.assertEqual(self.access.launch_config(),
                         {"fixturePort": b.server_port, "streamBudget": 10})
        self.assertTrue(self.access.admit(current))
        self.assertFalse(self.access.has_turn_budget())
        # Late retire/finish of the old exact ticket cannot retire the successor.
        self.access.revoke((ROOT, 1), request_id=REQ1)
        self.access.finish(old)
        self.assertFalse(self.access.attempt(a))
        for _ in range(10):
            self.assertTrue(self.access.attempt(b))
        self.assertFalse(self.access.attempt(b))
        self.counters(2, 15)  # unused old 5 are not usable by new round
        self.access.finish(current)
        self.assertFalse(self.access.attempt(b))
        with self.assertRaises(ValueError):
            self.bind(3, REQ3, 3)
        with self.assertRaises(ValueError):
            self.bind(1, REQ3, 3, root=FOREIGN_ROOT)
        self.counters(2, 15)

    def test_currentness_and_thread_scoped_config_are_not_page_permissions(self):
        a, _ = self.receivers
        live = [True]
        ticket = self.bind(current=lambda: live[0])
        other = []
        def wrong_thread():
            try:
                self.access.launch_config()
            except ValueError:
                other.append(False)
            else:
                other.append(True)
        thread = threading.Thread(target=wrong_thread, daemon=True)
        thread.start(); thread.join(1)
        self.assertEqual(other, [False])
        self.assertTrue(self.access.admit(ticket))
        live[0] = False
        self.assertFalse(self.access.attempt(a))
        self.access.close()
        self.assertFalse(self.access.has_turn_budget())
        with self.assertRaises(ValueError):
            self.bind(2, REQ2, 2)
        self.counters(1, 0)

    def test_revoke_in_flight_current_check_cannot_admit_late_wire(self):
        a, _ = self.receivers
        checking = threading.Event()
        unblock = threading.Event()
        revoked = threading.Event()
        block = [False]
        checks = [0]
        def current():
            if block[0]:
                checks[0] += 1
                if checks[0] == 2:  # post-reservation currentness recheck
                    checking.set()
                    unblock.wait(2)
            return True
        ticket = self.bind(current=current)
        self.assertTrue(self.access.admit(ticket))
        block[0] = True
        sent = []
        attempt = threading.Thread(target=lambda: sent.append(self.access.attempt(a)), daemon=True)
        attempt.start()
        try:
            self.assertTrue(checking.wait(1))
            seen = []
            observer = threading.Thread(target=lambda: seen.append(self.access.report()["received"]), daemon=True)
            observer.start(); observer.join(1)
            self.assertEqual(len(seen), 1, "report must not hold caller callback under lock")
            before_revoke = seen[0]
            self.assertEqual(before_revoke, 1)
            def revoke():
                self.access.revoke((ROOT, 1), request_id=REQ1)
                revoked.set()
            stop = threading.Thread(target=revoke, daemon=True)
            stop.start()
            self.assertTrue(revoked.wait(1), "revoke must not wait for caller callback")
        finally:
            unblock.set()
            attempt.join(2)
        self.assertEqual(sent, [False])
        after = self.access.report()["received"]
        self.assertEqual(after, 1)  # no refund after exact reservation
        self.counters(1, after)

    def test_closed_receiver_has_no_owned_launch_configuration(self):
        a, _ = self.receivers
        ticket = self.bind()
        self.assertTrue(self.access.admit(ticket))
        a.server_close()
        with self.assertRaises(ValueError):
            self.access.launch_config()
        self.assertFalse(self.access.attempt(a))
        self.counters(1, 0)

    def test_gateway_high_level_explicit_fake_only_and_mutually_exclusive(self):
        for key, overrides in (
            ("fictional-not-the-reserved-key", {}),
            ("offline-fixture", {"native_text_only": False}),
            ("offline-fixture", {"team_fixture": True}),
            ("offline-fixture", {"team_consent": object()}),
            ("offline-fixture", {"natural_access": object()}),
            ("offline-fixture", {"fixture_port": self.receivers[0].server_port}),
            ("offline-fixture", {"natural_team_access": object()}),
        ):
            args = {"native_text_only": True, "natural_team_access": self.access}
            args.update(overrides)
            with self.assertRaises(ValueError):
                DshGateway(key, **args)
        g = DshGateway("offline-fixture", native_text_only=True,
                       natural_team_access=self.access)
        self.assertTrue(g.is_natural_team_fixture)
        self.assertTrue(g.is_team_mode)
        self.assertEqual(g.team_source, "dsh_voice_team_fixture")
        self.assertTrue(g.natural_shutdown_confirmed(timeout=0))

    def test_unknown_predecessor_group_cannot_spawn_or_admit_successor(self):
        old = self.bind()
        self.assertTrue(self.access.admit(old))
        self.access.revoke((ROOT, 1), request_id=REQ1)
        self.access.finish(old)
        g = DshGateway("offline-fixture", native_text_only=True,
                       natural_team_access=self.access)
        # The original group observer has returned, but did NOT prove complete
        # worker-group reap. Its entry remains in _draining.
        unproved = threading.Event(); unproved.set()
        g._draining[object()] = unproved
        self.assertFalse(g.natural_shutdown_confirmed(timeout=0))
        with patch.object(g, "_start") as start:
            admitted = []
            with self.assertRaisesRegex(RuntimeError, "Previous worker exit unconfirmed"):
                g.ask("fixture-owner", REQ2, '{"原始目标（仅供理解，不再执行）":"虚构原始","当前有效目标":"虚构改口"}',
                      lambda: admitted.append(True) or True,
                      task_id=ROOT, revision=2, team_turn=2, current=lambda: True,
                      on_team_progress=lambda _: None)
            start.assert_not_called()
            self.assertEqual(admitted, [])
        self.assertFalse(g.natural_shutdown_confirmed(timeout=0))
        report = self.access.report()
        self.assertEqual(report["received"], 0)
        self.counters(2, 0)  # successor reservation is retained despite zero wire
        self.assertFalse(self.access.has_turn_budget())
        with self.assertRaises(ValueError):
            self.bind(3, REQ3, 3)


if __name__ == "__main__":
    unittest.main()
