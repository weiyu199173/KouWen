from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import os
from pathlib import Path
from threading import Event
import unittest

from .pointing_probe import Hit, LocalDeliveryProbe, OwnedPointer
from .workflow_browser import OwnedFixtureBrowser


class Reader:
    hit = Hit("row", "v1", 1, (0,0,100,100))

    def arm(self):
        return True

    def read(self):
        return self.hit


class GateTests(unittest.TestCase):
    def setUp(self):
        self.now = 0
        self.g = LocalDeliveryProbe(lambda: self.now)
        self.r = Reader()

    def grant(self):
        self.assertTrue(self.g.grant(self.r, observe=True, share=True))

    def test_both_permissions_expiry_and_single_use(self):
        for observe, share in [(False, True), (True, False), (True, 1)]:
            self.assertFalse(self.g.grant(self.r, observe=observe, share=share))
            self.assertIsNone(self.g.prepare())
        self.grant()
        ticket = self.g.prepare()
        self.now = 0.4
        self.assertFalse(self.g.deliver(ticket))
        for key, value in [('revision','new'), ('sample',3), ('row','other')]:
            ticket = self.g.prepare()
            self.r.hit = replace(self.r.hit, **{key:value})
            self.assertFalse(self.g.deliver(ticket))
        ticket = self.g.prepare()
        self.assertTrue(self.g.deliver(ticket))
        self.assertFalse(self.g.deliver(ticket))
        self.g.revoke()
        self.assertEqual(self.g.count, 1)

    def test_expired_grant_and_newer_request_supersede_old_ticket(self):
        self.grant()
        self.now = 29.95
        old, current = self.g.prepare(), self.g.prepare()
        self.assertFalse(self.g.deliver(old))
        self.now = 30
        self.assertFalse(self.g.deliver(current))
        self.assertIsNone(self.g.prepare())
        self.assertEqual(self.g.count, 0)

    def test_revoke_before_or_during_read_then_regrant(self):
        self.grant()
        stale = self.g.prepare()
        self.g.revoke()
        self.grant()
        self.assertFalse(self.g.deliver(stale))
        for stage in ('prepare', 'deliver'):
            self.r = Reader()
            self.grant()
            ticket = self.g.prepare()
            entered, release = Event(), Event()
            def slow():
                entered.set()
                if not release.wait(3):
                    raise TimeoutError
                return Reader.hit
            self.r.read = slow
            with ThreadPoolExecutor(1) as pool:
                job = pool.submit(self.g.prepare) if stage=='prepare' else pool.submit(self.g.deliver,ticket)
                self.assertTrue(entered.wait(2))
                self.g.revoke()
                self.r = Reader()
                self.grant()
                release.set()
                self.assertFalse(job.result(timeout=2))
        self.assertEqual(self.g.count,0)
        self.assertTrue(self.g.deliver(self.g.prepare()))
        self.assertEqual(self.g.count,1)


@unittest.skipUnless(os.environ.get("XK_CHROMIUM"), "requires trusted real Chromium executable")
class PointerTests(unittest.TestCase):
    def open(self, dataset):
        b = OwnedFixtureBrowser(dataset, chromium=Path(os.environ["XK_CHROMIUM"]))
        self.addCleanup(b.close)
        return b

    def test_fresh_pointer_required_for_new_grant_and_changed_row(self):
        for dataset, selector, expected in [('atlas','tbody tr','atlas-lake'),('seeds','article','seeds-moss')]:
            with self.subTest(dataset=dataset):
                b = self.open(dataset)
                r, g = OwnedPointer(b), LocalDeliveryProbe()
                p = b._page
                rows = p.locator(selector)
                self.assertTrue(g.grant(r, observe=True, share=True))
                rows.first.hover()
                self.assertEqual(r.read().row,expected)
                ticket = g.prepare()
                self.assertIsNotNone(ticket)
                rows.last.hover()
                self.assertFalse(g.deliver(ticket))
                self.assertNotEqual(r.read().row,expected)
                stale = g.prepare()
                g.revoke()
                self.assertTrue(g.grant(r, observe=True, share=True))
                self.assertFalse(g.deliver(stale))
                self.assertIsNone(g.prepare())
                rows.first.hover()
                self.assertTrue(g.deliver(g.prepare()))
                ticket = g.prepare()
                p.evaluate("document.body.append(document.createElement('div'))")
                self.assertFalse(g.deliver(ticket))
                self.assertIsNone(g.prepare())
                self.assertEqual(g.count,1)
                b.close()

    def test_same_title_reopen_and_scroll_do_not_preserve_ticket(self):
        a = self.open("atlas")
        title = a._page.title()
        ra = OwnedPointer(a)
        g = LocalDeliveryProbe()
        self.assertTrue(g.grant(ra, observe=True, share=True))
        a._page.locator("tbody tr").first.hover()
        old = g.prepare()
        self.assertIsNotNone(old)
        ra.stop_observing()
        self.assertIsNone(ra.read())
        a.close()
        b = self.open("atlas")
        self.assertEqual(title, b._page.title())
        rb = OwnedPointer(b)
        self.assertTrue(g.grant(rb, observe=True, share=True))
        self.assertFalse(g.deliver(old))
        b._page.set_viewport_size({"width": 800, "height": 360})
        b._page.evaluate("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
        box = b._page.locator("tbody tr").first.bounding_box()
        b._page.mouse.move(box["x"]+40, box["y"]+15)
        ticket = g.prepare()
        self.assertIsNotNone(ticket)
        b._page.evaluate("window.scrollBy(0, 20)")
        b._page.evaluate("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
        self.assertGreater(b._page.evaluate("scrollY"), 0)
        self.assertFalse(g.deliver(ticket))
        self.assertIsNone(rb.read())
        b._page.mouse.move(box["x"]+50, box["y"]-5)
        self.assertTrue(g.deliver(g.prepare()))
        rb.stop_observing()
        self.assertEqual(g.count, 1)

    def test_real_dom_to_counter_revocation_and_new_observation(self):
        from .pointing_ipc_fixture import Delivery, OwnedCounterFixture
        from .test_pointing_ipc_fixture import progress

        browser = self.open("atlas")
        reader = OwnedPointer(browser)
        rows = browser._page.locator("tbody tr")
        with OwnedCounterFixture() as counter:
            self.assertTrue(counter.grant(reader, observe=True, share=True))
            rows.first.hover()
            stale = counter.prepare()
            self.assertIsNotNone(stale)
            rows.last.hover()
            self.assertIsNone(counter.queue(stale))
            queued = counter.queue(counter.prepare())
            self.assertIsNotNone(queued)
            with counter.receiver(queued) as trial:
                progress(trial, "before_commit")
                self.assertTrue(trial.prechecked)
                counter.revoke_delivery()
                trial.advance()
                trial.pause("before_receipt")
                trial.advance()
                self.assertIs(trial.outcome(), Delivery.REJECTED)
            self.assertEqual(counter.audit_count, 0)
            self.assertTrue(counter.grant(reader, observe=True, share=True))
            self.assertIsNone(counter.prepare())
            rows.first.hover()
            fresh = counter.queue(counter.prepare())
            self.assertIsNotNone(fresh)
            with counter.receiver(fresh) as trial:
                progress(trial, "before_receipt")
                trial.advance()
                self.assertIs(trial.outcome(), Delivery.COMMITTED)
            self.assertEqual(counter.audit_count, 1)
            reader.stop_observing()

    def test_reload_cannot_revive_document(self):
        b = self.open('atlas')
        g = LocalDeliveryProbe()
        self.assertTrue(g.grant(OwnedPointer(b),observe=True,share=True))
        b._page.locator('tbody tr').first.hover()
        ticket = g.prepare()
        self.assertIsNotNone(ticket)
        try:
            b._page.reload(timeout=2000)
        except Exception:
            pass  # The one-document route rejects reload.
        self.assertFalse(g.deliver(ticket))
        self.assertEqual(g.count,0)
