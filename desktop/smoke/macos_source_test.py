"""Linux-only contract evidence for the optional Mac source; no WindowServer."""
import json
import os
from pathlib import Path
import sys
from dataclasses import replace
from hashlib import sha256
import threading
import unittest
from unittest.mock import patch

from . import macos_source as m
from ..execution.workflow_browser import _DATA, _FIXTURES


class FixtureTests(unittest.TestCase):
    def test_packets_remain_canonical_with_only_document_nonce_and_inert_scratch(self):
        for dataset,(name,digest,keys) in _DATA.items():
            raw=(_FIXTURES/name).read_bytes()
            self.assertEqual(sha256(raw).hexdigest(),digest)
            after=m.fixture_bytes(dataset,"aa"*18).replace(
                f'<meta name="xk-fixture-instance" content="{"aa"*18}">'.encode(),b"").replace(
                b"<section inert ",b"<section ")
            self.assertEqual(raw,after)

    @unittest.skipIf(sys.platform=="darwin","never create AppKit window during contract tests")
    def test_linux_refuses_to_create_an_appkit_surface(self):
        with self.assertRaises(RuntimeError):
            m.run("atlas","atlas-lake")


class LifetimeTests(unittest.TestCase):
    def setUp(self):
        self.w,self.view,self.app,self.nav=object(),object(),object(),object()
        self.tick=[20.]
        self.f=m.SourceLifetime(self.w,self.view,self.app,"atlas","atlas-lake",
                                same=lambda l,r:l is r,clock=lambda:self.tick[0])
        self.surface=m.Surface(self.view,self.w,self.w,self.app,self.app,m._URL,True,True)

    def value(self, **overrides):
        return json.dumps({"docNonce":self.f.nonce,"docFocus":True,"tags":["目标","测段号","曝光"],
                           "vals":["镜湖","ST-047","12.50 秒"],**overrides},ensure_ascii=True)

    def installed(self):
        self.assertTrue(self.f.bind_navigation(self.nav))
        self.assertTrue(self.f.allow_navigation(self.view,m._URL,True))
        self.assertTrue(self.f.allow_resource(self.view,m._URL,"GET"))
        ticket=self.f.finish_navigation(self.nav,self.surface)
        self.assertIsNotNone(ticket)
        self.assertTrue(self.f.installed(ticket,"true",self.surface))

    def test_visible_exact_wk_fixture_can_give_read_only_evidence_and_no_action(self):
        self.installed()
        q=self.f.begin_read(self.surface)
        report=self.f.finish_read(q,self.value(),self.surface)
        self.assertEqual(report,{"dataset":"atlas","row":"atlas-lake",
            "record":"目标：镜湖\n测段号：ST-047\n曝光：12.50 秒","source":"owned-macos-wkwebview",
            "appkitKeyForegroundObserved":True,"effectAuthority":False})
        self.assertNotIn("nativeGeneration",report)
        self.assertNotIn("activeInputDesktopVerified",report)

    def test_one_transport_route_and_exact_navigation_object(self):
        self.assertTrue(self.f.bind_navigation(self.nav))
        self.assertTrue(self.f.allow_navigation(self.view,m._URL,True))
        for view,url,method in ((self.view,m._URL,"POST"),(self.view,m._URL+"/","GET"),
                                (self.view,"file:///never-read","GET"),(object(),m._URL,"GET")):
            self.assertFalse(self.f.allow_resource(view,url,method))
        self.assertTrue(self.f.allow_resource(self.view,m._URL,"GET"))
        self.assertIsNone(self.f.finish_navigation(object(),self.surface))
        self.assertEqual(self.f.phase,"lost")
        self.assertIsNone(self.f.finish_navigation(self.nav,self.surface))

    def test_no_subframes_and_exact_url_reload_revokes_this_lifetime(self):
        self.installed()
        ticket=self.f.begin_read(self.surface)
        self.assertFalse(self.f.allow_navigation(self.view,m._URL,True))
        self.assertIsNone(self.f.finish_read(ticket,self.value(),self.surface))
        self.assertFalse(self.f.allow_navigation(self.view,m._URL,False))
        self.assertFalse(self.f.allow_resource(self.view,m._URL,"GET"))

    def test_install_late_boundary_and_old_ticket_never_ready(self):
        self.assertTrue(self.f.bind_navigation(self.nav))
        self.assertTrue(self.f.allow_navigation(self.view,m._URL,True))
        self.assertTrue(self.f.allow_resource(self.view,m._URL,"GET"))
        old=self.f.finish_navigation(self.nav,self.surface)
        self.tick[0]+=m._LIMIT
        self.assertFalse(self.f.installed(old,"true",self.surface))
        self.assertIsNone(self.f.begin_read(self.surface))

    def test_native_key_window_and_frontmost_app_required_separately(self):
        for changed in (dict(key_window=object()),dict(front_app=object()),dict(running_app=object()),
                        dict(view_window=object()),dict(view=object()),dict(active=False),dict(visible=False),
                        dict(url=m._URL+"#replaced")):
            with self.subTest(changed=list(changed)):
                self.setUp()
                self.installed()
                self.assertIsNone(self.f.begin_read(replace(self.surface,**changed)))
                self.assertIsNone(self.f.begin_read(self.surface))

    def test_cutting_native_focus_or_replacing_view_during_read_discards_valid_dom_value(self):
        for changed in (dict(key_window=object()),dict(front_app=object()),dict(view=object()),
                        dict(view_window=object()),dict(url=m._URL+"#replaced")):
            with self.subTest(changed=list(changed)):
                self.setUp()
                self.installed()
                q=self.f.begin_read(self.surface)
                self.assertIsNone(self.f.finish_read(q,self.value(),replace(self.surface,**changed)))
                self.assertIsNone(self.f.begin_read(self.surface))

    def test_close_loss_event_even_if_original_key_window_returns(self):
        self.installed()
        q=self.f.begin_read(self.surface)
        self.f.lose()
        self.assertEqual(self.f.phase,"lost")
        self.assertIsNone(self.f.finish_read(q,self.value(),self.surface))
        self.assertIsNone(self.f.begin_read(self.surface))

    def test_callback_at_deadline_or_mismatched_nonce_rejected(self):
        self.installed()
        q=self.f.begin_read(self.surface)
        self.tick[0]+=m._LIMIT
        self.assertIsNone(self.f.finish_read(q,self.value(),self.surface))
        self.setUp()
        self.installed()
        q=self.f.begin_read(self.surface)
        self.assertIsNone(self.f.finish_read(q,self.value(docNonce="from earlier window"),self.surface))

    def test_dom_focus_or_changed_row_cannot_emit_positive_observation(self):
        for invalid in ({"docFocus":False},{"vals":["星桥","ST-047","12.50 秒"]},
                        {"tags":["目标","测段号","error"]},{"extra":"would leak"}):
            with self.subTest(changed=invalid):
                self.setUp()
                self.installed()
                q=self.f.begin_read(self.surface)
                self.assertIsNone(self.f.finish_read(q,self.value(**invalid),self.surface))
        self.setUp()
        self.installed()
        q=self.f.begin_read(self.surface)
        self.assertIsNotNone(self.f.finish_read(q,self.value(),self.surface))
        fresh=self.f.begin_read(self.surface)
        self.assertIsNone(self.f.finish_read(q,self.value(),self.surface))  # stale ticket can't replace fresh
        self.assertIsNotNone(self.f.finish_read(fresh,self.value(),self.surface))
        changed=self.f.begin_read(self.surface)
        self.assertIsNone(self.f.finish_read(changed,self.value(vals=["镜湖","ST-047","12.05 秒"]),self.surface))

    def test_worker_not_allowed_to_sample_appkit_state(self):
        self.installed()
        out=[]
        worker=threading.Thread(target=lambda:out.append(self.f.begin_read(self.surface)))
        worker.start(); worker.join(1)
        self.assertEqual(out,[None])
        self.assertIsNotNone(self.f.begin_read(self.surface))


@unittest.skipUnless(os.environ.get("XK_CHROMIUM"),"opt-in real Linux DOM test, not AppKit evidence")
class SharedDomScriptTests(unittest.TestCase):
    def test_exact_candidate_js_wrappers_read_actual_pinned_fixture_and_deny_mutation(self):
        from playwright.sync_api import sync_playwright
        # Fixed in-process interception, not a network server or macOS
        # substitute. Verify the exact candidate JS/nonce against real DOM.
        target="http://127.0.0.1:38943/qa/records"
        exe=Path(os.environ["XK_CHROMIUM"])
        self.assertTrue(exe.is_absolute() and exe.is_file())
        cases=(("atlas","atlas-lake",["镜湖","ST-047","12.50 秒"]),
               ("atlas","atlas-bridge",["星桥","ST-074","12.05 秒"]),
               ("seeds","seeds-salt",["海盐盒","R-013","70 袋"]),
               ("seeds","seeds-moss",["青苔盒","R-031","07 袋"]))
        with sync_playwright() as playwright:
            chrome=playwright.chromium.launch(executable_path=str(exe),headless=True,chromium_sandbox=True)
            try:
                with patch.object(m,"_URL",target):
                    for dataset,row,expected in cases:
                        with self.subTest(row=row):
                            scope=m.SourceLifetime(object(),object(),object(),dataset,row,same=lambda a,b:a is b)
                            context=chrome.new_context(service_workers="block")
                            payload=m.fixture_bytes(dataset,scope.nonce)
                            try:
                                context.route("**/*",lambda route:route.fulfill(body=payload,content_type="text/html;charset=utf-8")
                                    if route.request.url==target and route.request.is_navigation_request() else route.abort())
                                page=context.new_page()
                                page.goto(target,wait_until="load")
                                self.assertEqual(page.evaluate(scope.install_script()),"true")
                                read=json.loads(page.evaluate(scope.record_script()))
                                self.assertEqual(read["docNonce"],scope.nonce)
                                self.assertEqual(read["vals"],expected)
                                # Real rendering cannot prove native foreground.
                                self.assertIs(type(read["docFocus"]),bool)
                                page.evaluate("document.querySelector('meta[name=xk-fixture-instance]').content='replaced'")
                                stale=json.loads(page.evaluate(scope.record_script()))
                                self.assertTrue(stale is None or stale.get("revoked") is True)
                            finally:
                                context.close()
            finally:
                chrome.close()


if __name__=="__main__":
    unittest.main()
