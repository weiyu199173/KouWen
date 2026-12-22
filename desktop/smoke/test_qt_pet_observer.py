"""Real Host projection, stand-in witnesses and Qt objects, no GUI or sockets."""
from contextlib import redirect_stderr
from io import StringIO
import json
import sys
from types import SimpleNamespace
from unittest import TestCase, main
from unittest.mock import Mock, patch

from .. import host as host_module
from ..native import qa_preflight
from . import qt_pet_observer as pet, qt_source as qa
from .test_qt_candidate_preview import Source, host


ARGS = ["--confirm-source-only", "--two-window-preview"]


def take(core):
    mime, data = pet.respond(pet._STATE, b"GET", core.snapshot)
    assert mime == b"application/json"
    return json.loads(data)


def snapshots(core):
    a = Source(core, "a"*36, "private-witness-a")
    b = Source(core, "b"*36, "private-witness-b")
    initial = take(core)
    assert a.finish(a.start("atlas", "atlas-lake"))
    visible_a = take(core)
    old = a.start("atlas", "atlas-bridge")
    assert old[1] is not None
    rechecking_a = take(core)
    assert qa._stop_owned_preview_scope(core, visible_a["scope"], None) == {}
    withdrawn = take(core)
    assert b.finish(b.start("seeds", "seeds-salt"))
    assert not a.finish(old)
    assert qa._stop_owned_preview_scope(core, visible_a["scope"], None) is None
    visible_b = take(core)
    snap = core.snapshot()
    assert not snap["taskId"] and not snap["receipt"] and core.voice is None and core._worker is None
    return dict(initial=initial, a=visible_a, rechecking=rechecking_a, withdrawn=withdrawn, b=visible_b)


class PetObserver(TestCase):
    def test_exact_in_process_route_only(self):
        sample = Mock(return_value={})
        self.assertEqual({key[len(pet._ORIGIN):].decode(): (file,mime.decode())
                          for key,(file,mime) in pet._ASSETS.items()}, host_module.ASSETS)
        for url, method in [
            (pet._STATE, b"POST"), (pet._STATE, b"HEAD"), (pet._STATE, b"OPTIONS"),
            (pet._STATE+b"?x=1", b"GET"), (pet._STATE+b"#x", b"GET"),
            (b"xk-qa-pet://other/candidate", b"GET"), (b"https://observer/candidate", b"GET"),
            (b"xk-qa-fixture:/records", b"GET"), (b"file:///somewhere", b"GET"),
            (pet._ORIGIN+b"/api/state", b"GET"), (pet._ORIGIN+b"/api/command", b"GET"),
            (pet._ORIGIN+b"/timeline", b"GET"), (pet._ORIGIN+b"/../host.py", b"GET"),
        ]:
            self.assertIsNone(pet.respond(url,method,sample), (url,method))
        sample.assert_not_called()
        mime, content = pet.respond(pet._HOME,b"GET",sample)
        self.assertEqual(mime,b"text/html")
        self.assertIn(b'id="order-preview"',content)
        self.assertEqual(content,(pet._WEB / "index.html").read_bytes())
        sample.assert_not_called()

    def test_rebuilds_only_sanitized_candidate_and_scope(self):
        current=dict(source="owned_qt_fixture",reason="confirmed_owned_read",candidateId="QA-ATLAS-01",
                     revision=2,remainingMs=900,handle="private",stage="private")
        state=dict(orderPreviewScope=3,orderPreview=current,
                   text="secret text",pointer=123,taskId="other",voice={"pcm":"fake"},
                   reminder={"text":"private"},replySource="private")
        self.assertEqual(pet.project(state),{"scope":3,"candidate":{"id":"QA-ATLAS-01","revision":2,"remainingMs":900}})
        self.assertEqual(pet.project({"orderPreviewScope":3}),{"scope":3,"candidate":None})
        for bad in ({"source":"builtin_order_demo"},{"reason":"unknown"},{"candidateId":"QA-ATLAS-01<script>"},
                    {"candidateId":["QA-ATLAS-01"]},{"revision":True},{"revision":2**53},
                    {"remainingMs":1201},{"remainingMs":0}):
            self.assertEqual(pet.project({**state,"orderPreview":{**current,**bad}}),pet.project(None))
        mime,data=pet.respond(pet._STATE,b"GET",Mock(side_effect=ValueError("private")))
        self.assertEqual(json.loads(data),pet.project(None))

    def test_real_host_revocation_rejects_old_ticket_and_stop(self):
        observed=snapshots(host())
        self.assertEqual(observed["initial"],pet.project(None))
        self.assertEqual(observed["a"]["candidate"]["id"],"QA-ATLAS-01")
        self.assertEqual(observed["rechecking"],{"scope":observed["a"]["scope"],"candidate":None})
        self.assertEqual(observed["withdrawn"],pet.project(None))
        self.assertEqual(observed["b"]["candidate"]["id"],"QA-SEEDS-01")
        self.assertGreater(observed["b"]["scope"],observed["a"]["scope"])
        self.assertGreater(observed["b"]["candidate"]["revision"],observed["a"]["candidate"]["revision"])

    def test_source_close_clears_a_observer_without_releasing_or_erasing_new_b(self):
        core=host()
        a=Source(core,"a"*36,"fixed-a")
        b=Source(core,"b"*36,"fixed-b")
        self.assertTrue(a.finish(a.start("atlas","atlas-lake")))
        old=a.start("atlas","atlas-bridge")
        self.assertIsNotNone(old[1])
        a.diagnostic.invalidate()
        self.assertEqual(take(core),pet.project(None))
        self.assertTrue(b.finish(b.start("seeds","seeds-salt")))
        shown=take(core)
        self.assertFalse(a.finish(old))
        a.diagnostic.invalidate()
        self.assertEqual(take(core)["candidate"]["id"],shown["candidate"]["id"])

    def test_explicit_cli_only_and_rejects_voice_and_label_only_evidence(self):
        with (patch.object(qa,"_runtime") as runtime,
              patch.object(qa_preflight,"bind_owned_preview_console",return_value=None),
              patch.object(pet,"register") as register, redirect_stderr(StringIO())):
            self.assertEqual(qa.main(ARGS+["--pet-observer"]),2)
            for invalid in (["--confirm-source-only","--dataset","atlas"],
                            ARGS+["--preflight"],ARGS+["--voice-model-dir","not-read"],
                            ARGS+["--evidence-json"]):
                with self.assertRaises(SystemExit):
                    qa.main(invalid+["--pet-observer"])
            runtime.assert_not_called()
            register.assert_not_called()

    def test_same_host_and_app_only_when_requested(self):
        for opt_in in (False,True):
            with self.subTest(opt_in=opt_in):
                sent,order=[],[]
                app=Mock()
                app.platformName.return_value="windows"
                app.exec.return_value=0
                coreqt=SimpleNamespace(QEvent=SimpleNamespace(Type=SimpleNamespace(
                    DeferredDelete=SimpleNamespace(value=1))),QCoreApplication=Mock())
                def create_app(_argv):
                    order.append("app")
                    return app
                qt=(coreqt,SimpleNamespace(QApplication=create_app),object(),object())
                def setup(selected_qt, dataset, _row, **opts):
                    self.assertIs(selected_qt,qt)
                    sent.append((dataset,opts["_preview_host"]))
                    return SimpleNamespace(_qa_refs=(Mock(),),close=lambda: order.append("source-close"),deleteLater=Mock())
                view,profile=Mock(),Mock()
                view.close.side_effect=lambda: order.append("pet-close")
                profile.deleteLater.side_effect=lambda: order.append("profile-delete")
                def observe(selected_qt,sample):
                    self.assertIs(selected_qt,qt)
                    self.assertEqual(len(sent),2)
                    self.assertIs(sample.__self__,sent[0][1])
                    self.assertIs(sent[0][1],sent[1][1])
                    self.assertEqual(pet.project(sample()),pet.project(None))
                    return view,profile
                with (patch.object(qa_preflight,"bind_owned_preview_console",return_value=lambda: True),
                      patch.object(qa,"_runtime",return_value=qt),patch.object(qa,"_register_scheme"),
                      patch.object(qa,"_create_window",side_effect=setup),
                      patch.object(pet,"register",side_effect=lambda _: order.append("register")) as register,
                      patch.object(pet,"open_observer",side_effect=observe) as observe,
                      patch.object(host_module,"make_server") as server,
                      patch.dict(qa.os.environ,{},clear=True)):
                    self.assertEqual(qa.main(ARGS+(["--pet-observer"] if opt_in else [])),0)
                    self.assertEqual(len(sent),2)
                    self.assertEqual(register.call_count,int(opt_in))
                    self.assertEqual(observe.call_count,int(opt_in))
                    self.assertEqual(view.deleteLater.call_count,int(opt_in))
                    server.assert_not_called()
                    self.assertEqual(order, (["register","app","pet-close","profile-delete"] if opt_in else ["app"])+["source-close"]*2)


if __name__ == "__main__":
    if sys.argv[1:] == ["--snapshots"]:
        print(json.dumps(snapshots(host()),separators=(",",":")))
    else:
        main()
