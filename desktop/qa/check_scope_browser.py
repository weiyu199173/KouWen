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

    def run_scope(self, mode, decision="decline", *, delayed_ack=None, miss_challenge=False):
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
        get("#message").fill("DSH 虚构任务核对")
        get("#send").click()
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
            # Delay only delivery to the private page. The real Host must have
            # accepted the gesture and issued its own question. Do not invent
            # an acceptance, answer a presence request or replace the clock.
            receipts = []
            def delay_command(route):
                kind = route.request.post_data_json['kind']
                if kind != delayed_ack:
                    route.continue_()
                    return
                response = route.fetch()
                self.assertEqual(response.status, 200)
                self.assertTrue(response.json()['ok'])
                receipts.append(kind)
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
        grant.click()
        if miss_challenge:
            expect(detail).to_contain_text("本机核对页失联，许可已停", timeout=6000)
            self.assertEqual(receipts, [delayed_ack])
            self.io.grab.assert_not_called()
            self.assertEqual(self.api.seen, [])
            self.io.send.assert_not_called()
            return
        if mode == "local":
            expect(get("#dsh-scope-image")).to_be_visible()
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
                get('#message').fill('DSH 虚构窗口')
                for name in ('send','dsh-preview-prepare','dsh-preview-start','dsh-scope-input'):
                    get('#' + name).click()
                expect(get('#dsh-scope-detail')).to_contain_text('隔离验收-合成图及模拟输入')
                get('#dsh-scope-grant').click()
                with step_diagnostics(server.core, lambda: (counts['synthetic_frames'], 'n/a',
                                                            counts['simulated_steps'])):
                    get('#dsh-scope-accept').click()
                expect(get('#dsh-scope-detail')).to_contain_text('本轮已结束', timeout=14000)
                browser.close()

        with patch.object(Platform, 'open', side_effect=lambda platform: ForegroundScreen(device)), \
                patch.object(Platform, 'screen_lease', side_effect=nullcontext), \
                session() as (server, counts):
            serve_native(server, runner)
        self.assertEqual(counts['simulated_steps'], 1)
        self.assertEqual(counts['loopback_requests'], 2)
        self.assertGreater(counts['synthetic_frames'], 0)
        device.grab.assert_not_called()
        device.send.assert_not_called()


if __name__ == "__main__":
    unittest.main()
