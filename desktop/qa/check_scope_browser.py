"""Optional real Chromium test. Synthetic display, temporary profile and loopback SDK only."""
from contextlib import contextmanager
import shutil
import time
import unittest

from playwright.sync_api import sync_playwright, expect
from desktop.dsh_visual import test_pet_scope


@contextmanager
def step_diagnostics(host, counters):
    """Emit only lifecycle state and synthetic counts on a failed assertion."""
    try:
        yield
    except Exception as error:
        with host.lock:
            attempt = host._pet_preview.attempt
            scope = getattr(attempt, 'scope', None)
            phase = getattr(scope, 'phase', None)
            outcome = getattr(scope, 'outcome', None)
            pending = getattr(scope, 'request_id', None) is not None
        error.add_note(f"phase={phase} outcome={outcome} presence_pending={pending} "
                       f"synthetic_counts={counters()}")
        raise


class BrowserScope(unittest.TestCase):
    setup_app = test_pet_scope.PetScope.setup_app
    def setUp(self):
        if self._testMethodName == 'test_uncommissioned':
            self.modes = frozenset()
        elif self._testMethodName == 'test_local_only_ceiling':
            self.modes = frozenset({'local'})
        test_pet_scope.PetScope.setUp(self)

    def counters(self):
        paths = [p for p, _ in self.api.seen]
        return (self.io.grab.call_count, paths.count('/v1/files'),
                paths.count('/v1/messages'), self.io.send.call_count)

    def delay_reply(self, page, delayed_ack, miss_challenge, cancel_pending):
        origin, get = self.server.origin, page.locator
        detail = get("#dsh-scope-detail")
        # The Host decides; only delay delivery of its actual successful
        # response to the private page. Do not invent scope, confirm a
        # challenge or replace the clock.
        receipts, held, events = [], [], []
        def delay_command(route):
            kind = route.request.post_data_json['kind']
            events.append(kind)
            if kind != delayed_ack:
                route.continue_()
                return
            response = route.fetch()
            self.assertEqual(response.status, 200)
            self.assertTrue(response.json()['ok'])
            receipts.append(kind)
            if cancel_pending:
                held.append((route,response))
                return
            scope = self.host._pet_preview.attempt.scope
            until = time.monotonic() + 2
            while time.monotonic() < until and scope.request_id is None:
                time.sleep(.005)
            self.assertIsNotNone(scope.request_id)
            before = self.counters()
            # Less than 1.25s unless deliberately testing actual expiry.
            # The old unconditional extra 340ms turns a valid ACK into a loss.
            time.sleep(1.4 if miss_challenge else 1.)
            self.assertEqual(self.counters(), before)
            route.fulfill(response=response)
        page.route(origin + '/api/command', delay_command)

        def check_interrupted_ack():
            if cancel_pending:
                until = time.monotonic() + 2
                while not held and time.monotonic() < until:
                    page.wait_for_timeout(10)
                self.assertEqual(len(held),1)
                get("#dsh-preview-cancel").click()
                expect(get("#dsh-preview-detail")).to_contain_text("已取消")
                self.assertTrue(self.host._pet_preview.attempt.stop.is_set())
                counts = self.counters()
                tail = len(events)
                route,response = held.pop()
                route.fulfill(response=response)
                # The stale success must not make a single new private read or
                # send any presence reply, even after two normal poll periods.
                page.wait_for_timeout(750)
                self.assertFalse(set(events[tail:]) & {'dsh_scope_read','dsh_scope_presence'})
                self.assertEqual(self.counters(), counts)
                self.assertEqual(receipts, [delayed_ack])
            elif miss_challenge:
                expect(detail).to_contain_text("本机核对页失联，许可已停", timeout=6000)
                for mode in ('local', 'send', 'input', 'grant', 'accept', 'decline'):
                    expect(page.locator('#dsh-scope-' + mode)).to_be_hidden()
                expect(page.locator('#dsh-preview-cancel')).to_be_visible()
                expect(page.locator('#detail')).to_contain_text("核对页失联，本次许可已停")
                self.assertEqual(receipts, [delayed_ack])
                self.assertTrue(self.host._pet_preview.attempt.scope.stop.is_set())
            else:
                return False
            if delayed_ack == 'dsh_scope_grant':
                self.assertEqual(self.counters(), (0, 0, 0, 0))
            else:
                # Before the step, one existing Files and Messages arrived.
                # A late acknowledgement cannot erase those or post an input.
                self.assertEqual(self.counters()[1:], (1, 1, 0))
            return True

        return check_interrupted_ack, receipts

    def delay_final_witness(self, stale_write):
        from threading import local
        from unittest.mock import patch
        from desktop.dsh_visual.__main__ import _FrameSendCheck
        from desktop.dsh_visual.scope_relay import VisualRelay

        # Mark only the relay's final write thread and the chosen path.
        # Hold a real successful frame response for >50ms before use;
        # neither clocks, freshness policy, credentials nor input change.
        where, observations = local(), []
        original_check, original_ask = VisualRelay.check, _FrameSendCheck.ask_again
        def check(relay, stage, path):
            where.delay = stage == 'write' and path == stale_write
            try:
                return original_check(relay, stage, path)
            finally:
                where.delay = False
        def ask(gate):
            allowed = original_ask(gate)
            if allowed and getattr(where, 'delay', False):
                time.sleep(.08)
                observations.append(stale_write)
            return allowed
        self.enterContext(patch.object(VisualRelay, 'check', check))
        self.enterContext(patch.object(_FrameSendCheck, 'ask_again', ask))
        return observations

    def run_scope(self, mode, decision="decline", *, delayed_ack=None, miss_challenge=False, cancel_pending=False, stale_write=None):
        chrome = shutil.which("chromium")
        self.assertIsNotNone(chrome)
        driver = self.enterContext(sync_playwright())
        browser = driver.chromium.launch(executable_path=chrome, headless=True)
        self.addCleanup(browser.close)
        page = browser.new_page(viewport={"width": 600, "height": 800})
        page.set_default_timeout(10000)
        origin = self.server.origin
        page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(origin + "/")
                   else route.abort())
        page.goto(origin + "/#" + self.server.token)
        get = page.locator
        get("#summon").click()
        get("#pet-keyboard").click()
        get("#message").fill("DSH 虚构任务核对")
        get("#send").click()
        get("#keyboard-detail").click()
        get("#dsh-preview-prepare").click()
        get("#dsh-preview-start").click()
        if mode is None:
            expect(get("#dsh-preview-detail")).to_contain_text("当前环境未开放")
            expect(get("#dsh-scope")).to_be_hidden()
            get("#dsh-preview-cancel").click()
            expect(get("#dsh-preview-prepare")).to_be_visible()
            self.io.grab.assert_not_called()
            self.io.send.assert_not_called()
            self.assertEqual(self.api.seen, [])
            return
        if getattr(self, 'modes', None) == frozenset({'local'}):
            expect(get("#dsh-scope-local")).to_be_visible()
            expect(get("#dsh-scope-send")).to_be_hidden()
            expect(get("#dsh-scope-input")).to_be_hidden()
        get("#dsh-scope-" + mode).click()
        grant = get("#dsh-scope-grant")
        expect(grant).to_be_visible()
        detail = get("#dsh-scope-detail")
        expect(detail).to_contain_text("虚构任务核对")
        expect(detail).to_contain_text("整个已绑定显示器")
        self.assertEqual(self.api.seen, [])
        self.io.grab.assert_not_called()
        self.io.send.assert_not_called()
        if decision == "lost":
            events = []
            def lose_reply(route):
                kind = route.request.post_data_json['kind']
                events.append(kind)
                if kind == 'dsh_scope_grant':
                    response = route.fetch()
                    self.assertEqual(response.status, 200)
                    route.fulfill(status=503, body="")
                else:
                    route.continue_()
            page.route(origin + '/api/command', lose_reply)
            grant.click()
            expect(get("#dsh-preview-detail")).to_contain_text("已取消")
            self.assertEqual(events.count('dsh_scope_grant'), 1)
            self.assertEqual(events.count('dsh_preview_cancel'), 1)
            self.assertTrue(self.host._pet_preview.attempt.scope.stop.is_set())
            self.io.grab.assert_not_called()
            self.io.send.assert_not_called()
            self.assertEqual(self.api.seen, [])
            return
        if delayed_ack:
            check_interrupted_ack, receipts = self.delay_reply(page, delayed_ack, miss_challenge, cancel_pending)
        if stale_write:
            observations = self.delay_final_witness(stale_write)
        grant.click()
        if stale_write:
            expect(detail).to_contain_text("本轮已结束", timeout=12000)
            self.assertEqual(observations, [stale_write])
            self.assertEqual(self.host._pet_preview.attempt.scope.outcome, 'stopped')
            self.assertEqual(self.counters(), (1, int(stale_write == '/v1/messages'), 0, 0))
            return
        if delayed_ack == 'dsh_scope_grant' and check_interrupted_ack():
            return
        if mode == "local":
            expect(get("#dsh-scope-image")).to_be_visible()
            expect(get("#detail")).to_contain_text("看屏简报：已在本机取得一张画面，未外发、未输入。")
            self.assertEqual(self.api.seen, [])
            self.assertEqual(self.io.grab.call_count, 1)
        else:
            if mode == "input":
                decline = get("#dsh-scope-decline")
                with step_diagnostics(self.host, self.counters):
                    expect(decline).to_be_visible(timeout=12000)
                self.io.send.assert_not_called()
                if decision == "close":
                    attempt = self.host._pet_preview.attempt
                    page.close()
                    self.assertTrue(attempt.scope.stop.wait(5))
                    self.io.send.assert_not_called()
                    self.assertEqual(len(self.api.seen), 2)
                    return
                get("#dsh-scope-" + decision).click()
                if delayed_ack == 'dsh_scope_step' and check_interrupted_ack():
                    return
            with step_diagnostics(self.host, self.counters):
                expect(detail).to_contain_text("本轮已结束", timeout=12000)
            self.assertEqual([p for p, _ in self.api.seen], ["/v1/files", "/v1/messages"])
        get("#dsh-preview-cancel").click()
        expect(get("#dsh-scope-image")).to_be_hidden()
        expect(get("#dsh-preview-detail")).to_contain_text("已取消")
        self.assertEqual(self.io.send.call_count, int(decision == "accept"))

        if delayed_ack:
            self.assertEqual(receipts, [delayed_ack])

    def test_delayed_confirmed_grant(self):
        self.run_scope('send', delayed_ack='dsh_scope_grant')

    def test_delayed_confirmed_step(self):
        self.run_scope('input', 'accept', delayed_ack='dsh_scope_step')

    def test_late_grant_cannot_revive_page(self):
        self.run_scope('send', delayed_ack='dsh_scope_grant', miss_challenge=True)

    def test_late_step_cannot_revive_page(self):
        self.run_scope('input', 'accept', delayed_ack='dsh_scope_step', miss_challenge=True)

    def test_cancel_before_grant_reply(self):
        self.run_scope('input', delayed_ack='dsh_scope_grant', cancel_pending=True)

    def test_cancel_before_step_reply(self):
        self.run_scope('input', 'accept', delayed_ack='dsh_scope_step', cancel_pending=True)

    def test_expired_files_witness_stops_before_first_send(self):
        self.run_scope('send', stale_write='/v1/files')

    def test_expired_messages_witness_preserves_received_file(self):
        self.run_scope('send', stale_write='/v1/messages')

    def test_uncommissioned(self):
        self.run_scope(None)

    def test_lost_grant_reply(self):
        self.run_scope("input", "lost")

    def test_close_before_input(self):
        self.run_scope("input", "close")

    def test_one_approved_step(self):
        self.run_scope("input", "accept")

    def test_local_only_ceiling(self):
        self.run_scope("local")

    def test_local(self):
        self.run_scope("local")

    def test_send(self):
        self.run_scope("send")

    def test_decline(self):
        self.run_scope("input")


class NativeSessionBrowser(unittest.TestCase):
    def test_native_session_uses_identity_only(self):
        self._one_session(cancel=False)

    def test_native_session_revoke_has_live_separate_receipts_and_no_new_effect(self):
        self._one_session(cancel=True)

    def _one_session(self, *, cancel):
        from contextlib import nullcontext
        from unittest.mock import Mock, patch
        from desktop.dsh_visual.native import ForegroundScreen, Surface
        from desktop.dsh_visual.pet_scope import Platform
        from desktop.host import serve_native
        from desktop.qa.native_scope_session import session

        device = Mock()
        device.surface.return_value = Surface(43, 640, 480, 1, 12, 99)
        device.grab.side_effect = device.send.side_effect = AssertionError('real device')
        def runner(server):
            with sync_playwright() as driver:
                browser = driver.chromium.launch(executable_path=shutil.which('chromium'), headless=True)
                page = browser.new_page(viewport={'width': 600, 'height': 800})
                page.set_default_timeout(14000)
                page.route('**/*', lambda route: route.continue_()
                           if route.request.url.startswith(server.origin + '/') else route.abort())
                page.goto(server.origin + '/#' + server.token)
                get = page.locator
                get('#summon').click()
                get('#pet-keyboard').click()
                get('#message').fill('DSH 虚构窗口')
                for name in ('send','keyboard-detail','dsh-preview-prepare','dsh-preview-start','dsh-scope-input'):
                    get('#' + name).click()
                expect(get('#dsh-scope-detail')).to_contain_text('隔离验收-合成图及模拟输入')
                get('#dsh-scope-grant').click()
                with step_diagnostics(server.core, counts.snapshot):
                    expect(get('#dsh-scope-accept')).to_be_visible()
                    self.assertEqual(counts.snapshot(), dict(synthetic_frames=1, files=1,
                                     messages=1, other_posts=0, simulated_steps=0))
                    if cancel:
                        get('#dsh-preview-cancel').click()
                        expect(get('#dsh-preview-detail')).to_contain_text('已取消')
                        # Keep pet, SDK, collector and fixture receiver alive past the
                        # 1.25 s challenge/340 ms poll; no extra actions from the observer.
                        page.wait_for_timeout(2100)
                    else:
                        get('#dsh-scope-accept').click()
                        expect(get('#dsh-scope-detail')).to_contain_text('本轮已结束', timeout=14000)
                browser.close()

        with patch.object(Platform, 'open', side_effect=lambda platform: ForegroundScreen(device)), \
                patch.object(Platform, 'screen_lease', side_effect=nullcontext), \
                session() as (server, counts):
            serve_native(server, runner)
        totals = counts.snapshot()
        self.assertEqual((totals['files'], totals['messages'], totals['other_posts'],
                          totals['simulated_steps']), (1, 1, 0, int(not cancel)))
        if cancel:
            mark = counts.report()['boundaries']['accepted_cancel']
            self.assertGreaterEqual(mark['observed_after_ms'], 2000)
            self.assertEqual(mark['before'], mark['after'])
            self.assertEqual(mark['after'], mark['later'])
            self.assertEqual(mark['later'], totals)
        self.assertGreater(totals['synthetic_frames'], 0)
        device.grab.assert_not_called()
        device.send.assert_not_called()


if __name__ == "__main__":
    unittest.main()
