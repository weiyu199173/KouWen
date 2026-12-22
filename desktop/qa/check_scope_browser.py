"""Optional real Chromium test. Synthetic display, temporary profile and loopback SDK only."""
import shutil
import unittest

from playwright.sync_api import sync_playwright, expect
from desktop.dsh_visual import test_pet_scope


class BrowserScope(unittest.TestCase):
    setup_app = test_pet_scope.PetScope.setup_app
    setUp = test_pet_scope.PetScope.setUp

    def run_scope(self, mode, decision="decline"):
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
        get("#dsh-scope-" + mode).click()
        grant = get("#dsh-scope-grant")
        expect(grant).to_be_visible()
        detail = get("#dsh-scope-detail")
        expect(detail).to_contain_text("虚构任务核对")
        expect(detail).to_contain_text("整个已绑定显示器")
        self.assertEqual(self.api.seen, [])
        self.io.grab.assert_not_called()
        self.io.send.assert_not_called()
        grant.click()
        if mode == "local":
            expect(get("#dsh-scope-image")).to_be_visible()
            self.assertEqual(self.api.seen, [])
            self.assertEqual(self.io.grab.call_count, 1)
        else:
            if mode == "input":
                decline = get("#dsh-scope-decline")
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
            expect(detail).to_contain_text("本轮已结束", timeout=12000)
            self.assertEqual([p for p, _ in self.api.seen], ["/v1/files", "/v1/messages"])
        get("#dsh-preview-cancel").click()
        expect(get("#dsh-scope-image")).to_be_hidden()
        expect(get("#dsh-preview-detail")).to_contain_text("已取消")
        self.assertEqual(self.io.send.call_count, int(decision == "accept"))

    def test_uncommissioned(self):
        self.host._pet_preview._platform = None
        self.run_scope(None)

    def test_close_before_input(self):
        self.run_scope("input", "close")

    def test_one_approved_step(self):
        self.run_scope("input", "accept")

    def test_local(self):
        self.run_scope("local")

    def test_send(self):
        self.run_scope("send")

    def test_decline(self):
        self.run_scope("input")


if __name__ == "__main__":
    unittest.main()
