"""Tests for fixed Qt source view; set XK_QT_SOURCE_REAL=1 for real Qt."""
from hashlib import sha256
import json
import os
import subprocess
import sys
import threading
import unittest
from unittest.mock import patch

from . import qt_source as q


class LeaseTests(unittest.TestCase):
    def test_one_exact_local_read_without_any_network_and_no_reuse(self):
        gate = q._Lease()
        self.assertTrue(gate.allow_navigation(q._URL, True))
        self.assertFalse(gate.allow_request("file:///tmp/not-accessed", b"GET", False))
        self.assertTrue(gate.allow_request(q._URL, b"GET", True))
        self.assertTrue(gate.serve(q._URL, b"GET"))
        self.assertTrue(gate.consumed)
        self.assertFalse(gate.allow_navigation(q._URL, True))
        self.assertFalse(gate.consumed)

    def test_deny_bad_scheme_method_subframe_and_order(self):
        for url in ("file:///tmp/not-accessed", "https://only.invalid/", q._URL + "#same-title", q._URL + "?x=y"):
            with self.subTest(url=url):
                gate = q._Lease()
                self.assertFalse(gate.allow_navigation(url, True))
                self.assertFalse(gate.serve(q._URL, b"GET"))
        gate = q._Lease()
        self.assertFalse(gate.allow_navigation(q._URL, False))
        self.assertFalse(gate.allow_navigation(q._URL, True))
        gate = q._Lease()
        self.assertTrue(gate.allow_navigation(q._URL, True))
        self.assertFalse(gate.allow_request(q._URL, b"POST", True))
        self.assertFalse(gate.allow_request(q._URL, b"GET", True))
        self.assertFalse(q._Lease().serve(q._URL, b"GET"))

    def test_packet_is_exactly_pinned_with_only_nonce_and_inert_scratch(self):
        for dataset, (filename, digest, _) in q._DATA.items():
            raw = (q._FIXTURES / filename).read_bytes()
            self.assertEqual(sha256(raw).hexdigest(), digest)
            self.assertEqual(q._packet(dataset, "abcd").replace(b'<meta name="xk-fixture-instance" content="abcd">', b'')
              .replace(b'section inert aria-labelledby', b'section aria-labelledby'), raw)
        with patch.object(q, "_DATA", {"atlas":("atlas-session.html","wrong-sha",{})}):
            with self.assertRaises(RuntimeError):
                q._packet("atlas", "abcd")

    def test_projection_refuses_unexpected_shape_types_and_rows(self):
        good = {"tags":["目标","测段号","曝光"],"vals":["镜湖","ST-047","12.50 秒"],"docFocus":True}
        self.assertEqual(q._projection(json.dumps(good),"atlas","atlas-lake"), ("目标：镜湖\n测段号：ST-047\n曝光：12.50 秒", True))
        for bad in ({**good,"extra":"token"},{**good,"docFocus":1},{**good,"tags":["目标","测段号","别名"]},
                    {**good,"vals":["星桥","ST-047","12.50 秒"]},{**good,"vals":["镜湖","ST-047\nnew","12.50 秒"]}):
            self.assertIsNone(q._projection(json.dumps(bad),"atlas","atlas-lake"))
        for broken in ("", "{", "x"*4097, good, "null"):
            self.assertIsNone(q._projection(broken,"atlas","atlas-lake"))

    def test_remote_debug_and_sandbox_override_stop_before_qt(self):
        for variable in q._UNSAFE_ENV:
            with self.subTest(variable=variable), patch.dict(os.environ,{variable:"present"}), patch.object(q,"_runtime") as qt:
                with self.assertRaises(SystemExit):
                    q.main(["--confirm-source-only","--dataset","atlas"])
                qt.assert_not_called()


class NativeDiagnosticTests(unittest.TestCase):
    def _setup(self):
        widget, supplied = object(), []

        class Witness:
            lost = False
            owner_ok = True
            active = True
            generation = "fresh"
            scope = None
            samples = 0
            notice = None

            def matches_widget(self, received):
                return received is widget and self.owner_ok

            def sample(self, scope):
                self.samples += 1
                self._check_scope(scope)
                if self.lost:
                    return None
                return q.NativeForeground(scope.window, self.generation, 1, self.active)

            def _check_scope(self, scope):
                if scope is not self.scope:
                    raise AssertionError("wrong Qt fixture scope was sampled")

            def invalidate(self):
                self.lost = True
                self.notice(None)

        w = Witness()
        def bind(received, scope, notice):
            supplied.append(received)
            w.scope, w.notice = scope, notice
            return w
        return q._NativeDiagnostic(widget, "0" * 36, bind), w, widget, supplied

    def test_synchronous_bracket_requires_same_widget_nonce_and_native_generation(self):
        d, w, widget, seen = self._setup()
        before = d.before_dom()
        self.assertEqual(seen, [widget])
        self.assertEqual(before.browser_window, "qt-" + "0" * 36)
        self.assertFalse(hasattr(w.scope, "url"))
        self.assertEqual(d.after_dom(before, True), "observed-read-only")
        self.assertEqual(w.samples,2)

    def test_native_unavailable_does_not_prevent_independent_dom_read(self):
        def unavailable(*_):
            raise OSError("test fixture native provider unavailable")
        d = q._NativeDiagnostic(object(), "0"*36, unavailable)
        self.assertIsNone(d.before_dom())
        self.assertEqual(d.after_dom(None,True),"unavailable")

    def test_no_authority_after_generation_surface_document_focus_or_notification_loss(self):
        for change in ("generation","wrong-widget","document-focus","lost-event"):
            with self.subTest(change=change):
                d, w, _, seen = self._setup()
                before = d.before_dom()
                if change=="generation":
                    w.generation="replacement"
                elif change=="wrong-widget":
                    w.owner_ok=False
                elif change=="lost-event":
                    w.notice(None)
                self.assertEqual(d.after_dom(before,change!="document-focus"),"lost-or-unconfirmed")
                w.owner_ok=True
                self.assertIsNone(d.before_dom())
                self.assertEqual(len(seen),1)


@unittest.skipUnless(os.environ.get("XK_QT_SOURCE_REAL")=="1", "opt-in actual installed Qt WebEngine renderer")
class RealQtSource(unittest.TestCase):
    @staticmethod
    def _run(*args):
        env = {**os.environ, "QT_QPA_PLATFORM":"offscreen"}
        return subprocess.run([sys.executable,*args], env=env, text=True, capture_output=True, timeout=14)

    def test_four_exact_source_proofs_and_no_authority_from_real_cli(self):
        expected = (
            ("atlas","atlas-lake","目标：镜湖\n测段号：ST-047\n曝光：12.50 秒"),
            ("atlas","atlas-bridge","目标：星桥\n测段号：ST-074\n曝光：12.05 秒"),
            ("seeds","seeds-salt","名称：海盐盒\n库位：R-013\n备用袋：70 袋"),
            ("seeds","seeds-moss","名称：青苔盒\n库位：R-031\n备用袋：07 袋"),
        )
        for dataset,row,body in expected:
            with self.subTest(row=row):
                real = self._run("-m","desktop.smoke.qt_source","--confirm-source-only","--dataset",dataset,"--row",row,"--once")
                self.assertEqual(real.returncode,0,real.stderr)
                self.assertEqual(json.loads(real.stdout),{"dataset":dataset, "row":row, "record":body,
                    "source":"owned-qt-fixture-dom", "nativeForeground":False,
                    "activeInputDesktopVerified":False, "effectAuthority":False})

    def test_guarded_notepad_mode_offscreen_once_stays_read_only(self):
        r=self._run("-m","desktop.smoke.qt_source","--confirm-source-only","--dataset","atlas","--guarded-notepad","--once")
        self.assertEqual(r.returncode,0,r.stderr)
        receipt=json.loads(r.stdout)
        self.assertIn("ST-047",receipt["record"])
        self.assertIs(receipt["effectAuthority"],False)
        self.assertIs(receipt["nativeForeground"],False)

    def test_real_qt_callbacks_drive_exact_synthetic_editor_only_after_local_ui_approval(self):
        test=self._run("-m","desktop.smoke.qt_source_test","engineering-stub")
        self.assertEqual(test.returncode,0,test.stdout+test.stderr)
        self.assertEqual(test.stdout.strip(),"engineering-stub-not-native")

    def test_real_qt_corrections_revoke_preview_click_or_pending_dom_reply(self):
        for variant in ("preview-change","queued-change"):
            with self.subTest(variant=variant):
                test=self._run("-m","desktop.smoke.qt_source_test",variant)
                self.assertEqual(test.returncode,0,test.stdout+test.stderr)
                self.assertEqual(test.stdout.strip(),variant+"-not-native")

    def test_real_qt_correction_during_submission_stops_without_queuing_other_record(self):
        test=self._run("-m","desktop.smoke.qt_source_test","busy-change")
        self.assertEqual(test.returncode,0,test.stdout+test.stderr)
        self.assertEqual(test.stdout.strip(),"busy-change-not-native")

    def test_real_qt_install_reply_after_logical_monotonic_deadline_denies(self):
        test=self._run("-m","desktop.smoke.qt_source_test","late-install")
        self.assertEqual(test.returncode,0,test.stdout+test.stderr)
        self.assertEqual(test.stdout.strip(),"late-install-rejected")

    def test_real_offscreen_opt_in_preserves_dom_without_native_authority(self):
        for dataset,row in (("atlas","atlas-lake"), ("seeds","seeds-salt")):
            with self.subTest(dataset=dataset):
                real = self._run("-m","desktop.smoke.qt_source","--confirm-source-only","--dataset",dataset,
                                 "--row",row,"--once","--observe-native-foreground")
                self.assertEqual(real.returncode,0,real.stderr)
                doc = json.loads(real.stdout)
                self.assertEqual((doc["dataset"],doc["row"]),(dataset,row))
                self.assertIn(doc["nativeObservation"], ("unavailable","lost-or-unconfirmed"))
                self.assertIs(doc["nativeForeground"],False)
                self.assertIs(doc["activeInputDesktopVerified"],False)
                self.assertIs(doc["effectAuthority"],False)

    def test_real_qt_view_binds_only_its_own_widget_and_keeps_stub_loss_read_only(self):
        test = self._run("-m","desktop.smoke.qt_source_test","native-fixture-stub")
        self.assertEqual(test.returncode,0,test.stdout+test.stderr)
        self.assertEqual(test.stdout.strip(),"native-stub-read-only")

    def test_real_same_surface_mutation_stale_nonce_and_same_url_reload_revoked_before_read(self):
        for kind in ("mutation","nonce","reload"):
            with self.subTest(kind=kind):
                test = self._run("-m","desktop.smoke.qt_source_test",kind)
                self.assertEqual(test.returncode,0,test.stdout+test.stderr)
                self.assertEqual(test.stdout.strip(),"rejected")

    def test_real_dedicated_window_is_text_only_under_synthetic_inputs(self):
        test=self._run("-m","desktop.smoke.qt_source_test","profile")
        self.assertEqual(test.returncode,0,test.stdout+test.stderr)
        self.assertEqual(test.stdout.strip(),"profile-isolated")


def _negative(kind):
    # This entry belongs only to the test module: no live user/browser/app or
    # non-fixture URL; JS here deliberately changes an in-memory QA cell.
    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = q._FLAGS
    C,W,E,V = q._runtime()
    q._register_scheme(E)
    app = W.QApplication(["Synthetic read check"])
    receipts, bind_calls = [], []
    def bind(widget, scope, _notice):
        bind_calls.append((widget, widget.windowHandle(), scope))
        raise OSError("Win32 not used by this Linux Qt integration test")
    if kind in ("engineering-stub","preview-change","queued-change","busy-change"):
        return _engineering_stub(C,W,E,V,app,variant=kind)
    clock_values=iter((10.0,12.5))
    window = q._create_window((C,W,E,V),"atlas","atlas-lake",emit=receipts.append,
                              observe_native=kind=="native-fixture-stub",_bind_native=bind,
                              once=kind=="late-install",
                              _clock=(lambda:next(clock_values)) if kind=="late-install" else q.time.monotonic)
    profile, _, _, page, view = window._qa_refs
    read = window.findChild(W.QPushButton, "xk-qa-read")
    deadline = C.QTimer()
    deadline.setSingleShot(True)
    deadline.timeout.connect(lambda: app.exit(4))
    deadline.start(5000)

    def after():
        if receipts or read.isEnabled():
            app.exit(5)
        else:
            print("rejected")
            app.exit(0)

    def mounted():
        if not read.isEnabled():
            C.QTimer.singleShot(25,mounted)
            return
        if kind == "profile":
            attribute = E.QWebEngineSettings.WebAttribute
            assert profile.isOffTheRecord() and profile != E.QWebEngineProfile.defaultProfile()
            assert not profile.settings().testAttribute(attribute.JavascriptEnabled)
            assert not profile.settings().testAttribute(attribute.LocalContentCanAccessFileUrls)
            print("profile-isolated")
            app.exit(0)
        elif kind == "native-fixture-stub":
            read.click()
            def observed():
                assert len(receipts)==1 and len(bind_calls)==1
                expected, handle, scope = bind_calls[0]
                assert expected is window and view.window() is window and view.page() is page
                assert handle is window.identity[0] and type(scope) is q.QtFixtureScope
                verify = json.loads(receipts[0])
                assert verify["record"]=="目标：镜湖\n测段号：ST-047\n曝光：12.50 秒"
                assert verify["nativeObservation"]=="unavailable"
                assert all(verify[key] is False for key in
                           ("nativeForeground","activeInputDesktopVerified","effectAuthority"))
                print("native-stub-read-only")
                app.exit(0)
            C.QTimer.singleShot(350,observed)
        elif kind in ("mutation","nonce"):
            world = E.QWebEngineScript.ScriptWorldId.ApplicationWorld.value
            def pressed(_):
                read.click()
                C.QTimer.singleShot(350,after)
            script = ("document.querySelector('tbody td').textContent = 'TEST-MUTATION';" if kind=="mutation"
                      else "document.querySelector('meta[name=xk-fixture-instance]').content = 'stale';")
            page.runJavaScript(script,world,pressed)
        else:
            page.loadFinished.connect(lambda _:C.QTimer.singleShot(0,after))
            view.reload()

    if kind!="late-install":
        C.QTimer.singleShot(0,mounted)
    code = app.exec()
    if kind=="late-install" and code==3 and not receipts and not read.isEnabled():
        print("late-install-rejected")
        code=0
    view.deleteLater()
    C.QCoreApplication.sendPostedEvents(None, C.QEvent.Type.DeferredDelete.value)
    window.close()
    window.deleteLater()
    C.QCoreApplication.sendPostedEvents(None, C.QEvent.Type.DeferredDelete.value)
    return code


def _engineering_stub(C,W,E,V,app,*,variant):
    # This is live Qt and the real orchestration + lifecycle over a supplied
    # synthetic editor and foreground witness. No actual Win32 API is called.
    from ..execution.workflow_notepad_lifecycle import GuardedHiddenNotepad, _AttemptSlot, _NativeHidden
    from ..execution.workflow_notepad_lifecycle_test import Win,Observer,EDIT,ROOT
    win, slot, receipts = Win(),_AttemptSlot(),[]
    a="目标：镜湖\n测段号：ST-047\n曝光：12.50 秒"
    b="目标：星桥\n测段号：ST-074\n曝光：12.05 秒"
    expected=b if variant in ("preview-change","queued-change") else a
    owner, attempted_drafts = [], []
    submitted, release = threading.Event(), threading.Event()
    if variant=="busy-change":
        original = win.set_text
        def delayed_set(handle,body):
            result = original(handle,body)
            submitted.set()
            if not release.wait(2):
                return False
            return result
        win.set_text=delayed_set

    class Reader(Observer):
        def issue(self, attestation, *, approved, cancelled):
            assert approved and not cancelled()
            assert attestation.child is win.child and attestation.draft==expected
            self.issues.append(attestation)
            return self.token
    reader=Reader(win)
    class Witness:
        def __init__(self, widget, scope, loss):
            self.widget,self.scope,self.loss,self.lost=widget,scope,loss,False
        def matches_widget(self, widget):
            return self.widget is widget
        def sample(self, scope):
            assert self.scope is scope
            return None if self.lost else q.NativeForeground(scope.window,"synthetic-native",1,True)
        def invalidate(self):
            self.lost=True
            self.loss(q.Loss.SOURCE_LOST)

    def bind(widget, scope, loss):
        owner.append(widget)
        return Witness(widget,scope,loss)
    def factory(gate,fresh,body):
        attempted_drafts.append(body)
        assert body==expected
        life=GuardedHiddenNotepad.__new__(GuardedHiddenNotepad)
        life._setup(True,gate,fresh,reader,body,_NativeHidden(win),slot)
        return life
    source=q._create_window((C,W,E,V),"atlas","atlas-lake",engineering=True,
                            _editor_factory=factory,_bind_native=bind,emit=receipts.append)
    page, view=source._qa_refs[-2:]
    button=lambda n:source.findChild(W.QPushButton,"xk-qa-"+n)
    t=source._qa_turn
    stage="initial"
    def start_read():
        button("read").click()
        if variant=="queued-change":
            # Both signals are synchronous on the GUI thread. Chromium's
            # first callback cannot be delivered until this handler returns.
            button("switch").click()

    def drive():
        nonlocal stage
        status=t.view()
        if stage=="initial" and button("read").isEnabled():
            stage="first"
            assert win.effects==[]
            view.setFocus(C.Qt.FocusReason.OtherFocusReason)
            C.QTimer.singleShot(50,start_read)
        elif stage=="first" and variant=="preview-change" and status.phase=="preview":
            assert [json.loads(x)["record"] for x in receipts]==[a]
            old=button("approve")
            button("withdraw").click()
            assert not old.isEnabled()
            old.click()
            assert attempted_drafts==[]
            button("read").click()
            stage="second-a"
        elif stage=="second-a" and status.phase=="preview":
            assert [json.loads(x)["record"] for x in receipts]==[a,a]
            old=button("approve")
            button("switch").click()
            assert old is not button("approve") and not old.isEnabled()
            old.click()
            assert not button("approve").isEnabled() and win.effects==[]
            stage="second-b"
        elif (stage in ("first","second-b") and status.phase=="preview"
              and button("approve").isEnabled()):
            bodies=[json.loads(x)["record"] for x in receipts]
            assert bodies==({"preview-change":[a,a,b],"queued-change":[b]}.get(variant,[a]))
            assert win.effects==[] and owner==[source] and attempted_drafts==[]
            button("approve").click()
            stage="approved"
        elif stage=="approved" and status.phase=="awaiting-readiness" and button("ready").isEnabled():
            assert win.effects==[("launch-no-args",None)]
            button("ready").click()
            stage="ready"
        elif stage=="ready" and variant=="busy-change" and submitted.is_set():
            assert attempted_drafts==[a] and len(receipts)==1 and status.busy
            button("switch").click()
            assert t.view().loss is q.Loss.STOP_REQUESTED
            message=source.findChild(W.QLabel,"xk-qa-selection").text()
            assert "可能已提交" in message and "未改选" in message
            assert len(receipts)==1 and not button("approve").isEnabled()
            release.set()
            stage="stopping"
        elif stage=="stopping" and not status.busy:
            assert status.native.gate.submission_may_have_started
            assert win.effects==[("launch-no-args",None),("submit",EDIT)]
            assert reader.reads==[] and len(receipts)==1
            stage="choose-b-again"
            button("switch").click()
        elif stage=="choose-b-again" and len(receipts)==2:
            assert [json.loads(x)["record"] for x in receipts]==[a,b]
            assert not button("approve").isEnabled() and not button("show").isEnabled()
            assert attempted_drafts==[a] and win.effects==[("launch-no-args",None),("submit",EDIT)]
            assert "可能已提交" in source.findChild(W.QLabel,"xk-qa-selection").text()
            print(variant+"-not-native")
            app.exit(0)
            return
        elif stage=="ready" and status.phase=="verified-hidden" and button("show").isEnabled():
            assert win.effects==[("launch-no-args",None),("submit",EDIT)] and len(reader.reads)==1
            button("show").click()
            stage="show"
        elif stage=="show" and status.phase=="show-requested-not-confirmed":
            assert attempted_drafts==[expected]
            assert win.effects==[("launch-no-args",None),("submit",EDIT),("show-no-activate",ROOT)]
            assert all(json.loads(doc)["effectAuthority"] is False for doc in receipts)
            assert status.native.window_observation=="unknown"
            print(variant+"-not-native")
            app.exit(0)
            return
        C.QTimer.singleShot(15,drive)
    C.QTimer.singleShot(0,drive)
    C.QTimer.singleShot(5500,lambda:app.exit(7))
    code=app.exec()
    release.set()
    if code:
        print(t.view(), stage, owner, receipts, win.effects, file=sys.stderr)
    view.deleteLater()
    C.QCoreApplication.sendPostedEvents(None, C.QEvent.Type.DeferredDelete.value)
    source.close()
    source.deleteLater()
    C.QCoreApplication.sendPostedEvents(None, C.QEvent.Type.DeferredDelete.value)
    return code


if __name__ == "__main__":
    raise SystemExit(_negative(sys.argv[1])) if len(sys.argv)>1 else unittest.main()
