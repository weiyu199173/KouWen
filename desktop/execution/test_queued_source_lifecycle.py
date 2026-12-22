"""Controlled source lifecycle: synthetic reader + real child; Chromium is opt-in."""
import os
import unittest
from contextlib import ExitStack
from threading import Event, Thread, get_ident
from weakref import WeakSet
from pathlib import Path
from time import monotonic

from .pointing_ipc_fixture import Delivery, OwnedCounterFixture
from .pointing_probe import Hit, OwnedPointer
from .test_pointing_ipc_fixture import Reader, progress
from .workflow_browser import OwnedFixtureBrowser


class SourceEvents(unittest.TestCase):
    def _queued(self, counter):
        ticket = counter.prepare()
        self.assertIsNotNone(ticket)
        queued = counter.queue(ticket)
        self.assertIsNotNone(queued)
        return ticket, queued

    def _interrupt(self, counter, ticket, queued, interrupt):
        with counter.receiver(queued) as trial:
            progress(trial, "before_commit")
            self.assertIs(trial.prechecked, True)
            interrupt()
            self.assertLess(monotonic(), ticket.deadline, "source change, not expiry")
            trial.advance()
            trial.pause("before_receipt")
            self.assertLess(monotonic(), ticket.deadline, "verify within original lease")
            self.assertEqual(counter.audit_count, 0)
            trial.advance()
            self.assertIs(trial.outcome(), Delivery.REJECTED)
        self.assertIsNone(counter.prepare(), "invalid source ends its delivery grant")

    def test_queued_source_rechecked_automatically(self):
        for case in ("owner-closed", "pointer-reset", "replacement"):
            with self.subTest(case=case), OwnedCounterFixture() as counter:
                a = Reader()
                self.assertTrue(counter.grant(a, observe=True, share=True))
                ticket, queued = self._queued(counter)
                def change():
                    if case == "owner-closed":
                        a.instance = None
                    elif case == "pointer-reset":
                        a.hit = None
                    else:
                        a.hit = Hit("owned-new", "different", 8, (0,0,30,20))
                self._interrupt(counter, ticket, queued, change)
                b = Reader()
                b.instance = "qa-second-document"
                self.assertTrue(counter.grant(b, observe=True, share=True))
                _, fresh = self._queued(counter)
                with counter.receiver(fresh) as trial:
                    progress(trial, "before_receipt")
                    trial.advance()
                    self.assertIs(trial.outcome(), Delivery.COMMITTED)
                self.assertEqual(counter.audit_count, 1)

    def test_real_owner_close_callback_precedes_final_witness(self):
        # No browser binary: use the real owned object's close/revocation
        # implementation, without calling Chromium launch or claiming OS proof.
        owner = OwnedFixtureBrowser.__new__(OwnedFixtureBrowser)
        owner._thread, owner._closed, owner._bad = get_ident(), False, False
        owner._observed, owner._loss_listeners, owner._stack = {}, WeakSet(), ExitStack()
        a = Reader()
        a.watch_owner_loss = owner._watch_loss
        with OwnedCounterFixture() as counter:
            self.assertTrue(counter.grant(a, observe=True, share=True))
            ticket, job = self._queued(counter)
            with counter.receiver(job) as trial:
                trial.pause("queued")
                owner.close()
                self.assertLess(monotonic(), ticket.deadline)
                trial.advance()
                trial.pause("prechecked")
                self.assertIs(trial.prechecked, False)  # independent DB observation
                trial.advance()
                trial.pause("before_commit")
                trial.advance()
                trial.pause("before_receipt")
                trial.advance()
                self.assertIs(trial.outcome(), Delivery.REJECTED)
            self.assertEqual(counter.audit_count, 0)
            self.assertIsNone(counter.prepare())

    def test_late_source_callback_cannot_revoke_replacement(self):
        a = Reader()
        callbacks = []
        def watch(fn):
            callbacks.append(fn)
            return True
        a.watch_owner_loss = watch
        with OwnedCounterFixture() as counter:
            self.assertTrue(counter.grant(a, observe=True, share=True))
            _, stale = self._queued(counter)
            _, fresh = self._queued(counter)
            callbacks[0]()  # Old queued token under the same grant.
            with counter.receiver(fresh) as trial:
                progress(trial,"before_receipt")
                trial.advance()
                self.assertIs(trial.outcome(), Delivery.COMMITTED)
            with counter.receiver(stale) as trial:
                progress(trial,"before_receipt")
                trial.advance()
                self.assertIs(trial.outcome(), Delivery.REJECTED)
            self.assertEqual(counter.audit_count, 1)

    def test_revoke_after_precheck_during_final_read(self):
        with OwnedCounterFixture() as counter:
            a = Reader()
            self.assertTrue(counter.grant(a, observe=True, share=True))
            ticket, job = self._queued(counter)
            with counter.receiver(job) as trial:
                progress(trial, "before_commit")
                entered, revoked = Event(), Event()
                def read():
                    entered.set()
                    if not revoked.wait(1):
                        raise AssertionError("owner read unexpectedly blocked revocation")
                    return a.hit
                def stop():
                    if entered.wait(1):
                        counter.revoke_delivery()
                        revoked.set()
                a.read=read
                t=Thread(target=stop)
                t.start()
                try:
                    trial.advance()
                    self.assertTrue(revoked.is_set())
                    self.assertLess(monotonic(), ticket.deadline)
                finally:
                    revoked.set()
                    t.join(2)
                trial.pause("before_receipt")
                trial.advance()
                self.assertIs(trial.outcome(), Delivery.REJECTED)
            self.assertEqual(counter.audit_count, 0)

    @unittest.skipUnless(os.environ.get("XK_CHROMIUM"), "requires trusted Chromium executable")
    def test_owned_document_event_after_queue(self):
        for event in ("scroll", "move-and-return", "layout", "close"):
            with self.subTest(event=event), OwnedFixtureBrowser(
                "atlas", chromium=Path(os.environ["XK_CHROMIUM"])
            ) as browser, OwnedCounterFixture() as counter:
                reader = OwnedPointer(browser)
                page = browser._page
                page.set_viewport_size({"width":800, "height":360})
                self.assertTrue(counter.grant(reader, observe=True, share=True))
                rows = page.locator("tbody tr")
                rows.first.hover()
                page.evaluate("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
                box = rows.first.bounding_box()
                page.mouse.move(box["x"]+40, box["y"]+12)
                ticket, queued = self._queued(counter)
                def change():
                    if event == "scroll":
                        before = page.evaluate("scrollY")
                        page.evaluate("window.scrollBy(0,scrollY>0?-20:20)")
                        page.evaluate("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
                        self.assertNotEqual(page.evaluate("scrollY"), before)
                    elif event == "move-and-return":
                        page.mouse.move(box["x"]+44, box["y"]+13)
                        page.mouse.move(box["x"]+40, box["y"]+12)
                    elif event == "layout":
                        page.evaluate("""() => { const r=document.querySelector('tbody tr');
                            r.replaceWith(r.cloneNode(true)); }""")
                    else:
                        page.close()
                self._interrupt(counter, ticket, queued, change)
