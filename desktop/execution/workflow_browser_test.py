"""Live Chromium DOM tests in isolated Linux profile; not a native-desktop pass.

Set XK_CHROMIUM to a trusted absolute Chromium executable. No fake Page or
fixture substitution stands in for actual Chromium in these tests; use of direct
Page.evaluate belongs to this test harness only for negative DOM interventions.
"""
import http.client
import os
from pathlib import Path
import unittest

from .workflow import BrowserScope
from .workflow_browser import OwnedFixtureBrowser


EXPECTED={
    "atlas": {
        "atlas-lake":"目标：镜湖\n测段号：ST-047\n曝光：12.50 秒",
        "atlas-bridge":"目标：星桥\n测段号：ST-074\n曝光：12.05 秒",
    },
    "seeds": {
        "seeds-salt":"名称：海盐盒\n库位：R-013\n备用袋：70 袋",
        "seeds-moss":"名称：青苔盒\n库位：R-031\n备用袋：07 袋",
    },
}


@unittest.skipUnless(os.environ.get("XK_CHROMIUM"),"requires trusted real Chromium executable")
class OwnedBrowserTests(unittest.TestCase):
    def open(self, dataset, **kw):
        b=OwnedFixtureBrowser(dataset,chromium=Path(os.environ["XK_CHROMIUM"]),**kw)
        self.addCleanup(b.close)
        return b

    def test_reads_four_actual_dom_records_without_oracle(self):
        for dataset, records in EXPECTED.items():
            with self.subTest(dataset=dataset):
                b=self.open(dataset)
                for row,wanted in records.items():
                    p=b.read_dom(b.scope,row)
                    self.assertIsNotNone(p)
                    self.assertEqual(p.body,wanted)
                    self.assertEqual(b.read_dom(b.scope,row),p)
                self.assertEqual(b._srv.served,1)
                self.assertEqual(b._context.pages,[b._page])
                b.close()

    def test_foreground_is_not_implied_by_headless_or_fake_positive_probe(self):
        calls=[]
        b=self.open("atlas",native_foreground=lambda scope:calls.append(scope) or True)
        self.assertIsNotNone(b.read_dom(b.scope,"atlas-lake"))
        self.assertIsNone(b.read(b.scope,"atlas-lake"))
        self.assertEqual(calls,[])

    def test_scope_mismatch_and_unknown_row_stay_closed(self):
        b=self.open("atlas")
        self.assertIsNone(b.read_dom(BrowserScope(b.scope.port,"another-window"),"atlas-lake"))
        self.assertIsNone(b.read_dom(BrowserScope(b.scope.port+1,"other-port"),"atlas-lake"))
        self.assertIsNone(b.read_dom(b.scope,"seeds-moss"))
        self.assertIsNone(b.read_dom(b.scope,"tbody tr"))
        self.assertIsNotNone(b.read_dom(b.scope,"atlas-lake"))

    def test_reopening_same_text_has_new_revision(self):
        b=self.open("atlas")
        p=b.read_dom(b.scope,"atlas-lake")
        prior=b.scope
        b.close()
        c=self.open("atlas")
        q=c.read_dom(c.scope,"atlas-lake")
        self.assertNotEqual(prior.window,c.scope.window)
        self.assertEqual(p.body,q.body)
        self.assertNotEqual(p.revision,q.revision)
        self.assertIsNone(c.read_dom(prior,"atlas-lake"))

    def test_same_url_reload_never_reuses_document_lease(self):
        b=self.open("seeds")
        self.assertIsNotNone(b.read_dom(b.scope,"seeds-salt"))
        try: b._page.reload(wait_until="commit",timeout=3000)
        except Exception: pass
        self.assertTrue(b._bad)
        self.assertIsNone(b.read_dom(b.scope,"seeds-salt"))
        self.assertEqual(b._srv.served,1)

    def test_leave_and_attempt_return_cannot_rearm(self):
        b=self.open("atlas")
        self.assertIsNotNone(b.read_dom(b.scope,"atlas-lake"))
        b._page.goto("about:blank",wait_until="commit",timeout=3000)
        self.assertTrue(b._bad)
        try: b._page.goto(b.scope.url,wait_until="commit",timeout=3000)
        except Exception: pass
        self.assertIsNone(b.read_dom(b.scope,"atlas-lake"))
        self.assertEqual(b._srv.served,1)

    def test_same_title_same_url_text_replacement_revokes(self):
        b=self.open("atlas")
        self.assertIsNotNone(b.read_dom(b.scope,"atlas-lake"))
        title=b._page.title()
        b._page.evaluate("document.querySelector('tbody td').replaceChildren('ST-999')")
        self.assertEqual(b._page.title(),title)
        self.assertEqual(b._page.url,b.scope.url)
        self.assertIsNone(b.read_dom(b.scope,"atlas-lake"))
        b._page.evaluate("document.querySelector('tbody td').replaceChildren('ST-047')")
        self.assertIsNone(b.read_dom(b.scope,"atlas-lake"))

    def test_hidden_duplicate_revokes_even_after_it_is_removed(self):
        b=self.open("atlas")
        self.assertIsNotNone(b.read_dom(b.scope,"atlas-lake"))
        b._page.evaluate("""() => {const n=document.querySelector('tbody tr').cloneNode(true);
                            n.hidden=true;document.querySelector('tbody').append(n)}""")
        self.assertIsNone(b.read_dom(b.scope,"atlas-lake"))
        b._page.evaluate("document.querySelector('tr[hidden]').remove()")
        self.assertIsNone(b.read_dom(b.scope,"atlas-lake"))

    def test_record_moved_to_cross_container_revokes(self):
        b=self.open("seeds")
        self.assertIsNotNone(b.read_dom(b.scope,"seeds-moss"))
        b._page.evaluate("document.querySelector('main').append(document.querySelector('article'))")
        self.assertIsNone(b.read_dom(b.scope,"seeds-moss"))

    def test_duplicate_tab_exact_url_rejects_new_and_original(self):
        b=self.open("seeds")
        self.assertIsNotNone(b.read_dom(b.scope,"seeds-moss"))
        second=b._context.new_page()
        try: second.goto(b.scope.url,wait_until="commit",timeout=3000)
        except Exception: pass
        self.assertTrue(b._bad)
        second.close()
        self.assertIsNone(b.read_dom(b.scope,"seeds-moss"))
        self.assertEqual(b._srv.served,1)

    def test_wrong_path_aborts_before_dispatched_to_server(self):
        b=self.open("atlas")
        self.assertIsNotNone(b.read_dom(b.scope,"atlas-lake"))
        try: b._page.goto(b.scope.url+"?same-table",wait_until="commit",timeout=3000)
        except Exception: pass
        self.assertIsNone(b.read_dom(b.scope,"atlas-lake"))
        self.assertEqual((b._srv.served,b._srv.denied),(1,0))

    def test_no_fresh_request_authority_from_existing_listener(self):
        b=self.open("seeds")
        c=http.client.HTTPConnection("127.0.0.1",b.scope.port,timeout=1)
        try:
            c.request("GET","/qa/records")
            reply=c.getresponse()
            self.assertEqual(reply.status,404)
            self.assertEqual(reply.read(),b"")
        finally: c.close()
        self.assertEqual((b._srv.served,b._srv.denied),(1,1))
        self.assertIsNotNone(b.read_dom(b.scope,"seeds-moss"))


if __name__=="__main__": unittest.main()

