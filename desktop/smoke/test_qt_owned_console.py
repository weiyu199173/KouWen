"""Only fixed, owned surfaces, a synthetic console reader, and the real QA entry."""
from contextlib import redirect_stderr
from io import StringIO
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from ..native import qa_preflight as preflight
from . import qt_source as qa
from .test_qt_candidate_preview import Source, host


class OwnedConsoleRegression(TestCase):
    def test_cli_blocked_console_cannot_initialize_gui_or_model(self):
        denied = Mock(return_value=None)
        with (patch.dict(qa.os.environ, {}, clear=True),
              patch.object(qa.sys, "platform", "win32"),
              patch.object(qa.sys, "getwindowsversion", lambda: SimpleNamespace(build=22631), create=True),
              patch.object(preflight,"bind_owned_preview_console",denied,create=True),
              patch.object(qa,"_runtime",side_effect=ImportError("trap: no Qt initialized")) as runtime,
              redirect_stderr(StringIO()) as error):
            self.assertEqual(qa.main(["--confirm-source-only","--two-window-preview",
                                      "--voice-model-dir","not-read"]),2)
            denied.assert_called_once_with()
            runtime.assert_not_called()
            self.assertNotIn("not-read",error.getvalue())

    def test_bound_a_cannot_produce_fresh_proof_after_console_loss(self):
        core=host()
        a,b=Source(core,"a"*36,"atlas-A"),Source(core,"b"*36,"seeds-B")
        self.assertIsNot(a.widget,b.widget)
        self.assertEqual(a.widget.title,b.widget.title)
        gate=Mock(return_value=True)
        a.diagnostic._console_current=b.diagnostic._console_current=gate
        self.assertTrue(a.finish(a.start("atlas","atlas-lake")))
        first=core.snapshot()
        self.assertEqual(first["orderPreview"]["candidateId"],"QA-ATLAS-01")

        gate.return_value=False
        # Still the same HWND evidence from the synthetic foreground witness;
        # console eligibility alone changed, independently of Qt focus events.
        self.assertIsNone(a.diagnostic.before_dom())
        self.assertIsNone(core.snapshot()["orderPreviewScope"])
        self.assertIsNone(b.diagnostic.before_dom())
        self.assertIsNone(b.bound,"an unarmed B cannot bind while the console is blocked")

        gate.return_value=True
        self.assertIsNone(a.diagnostic.before_dom(),"a dead A lifetime cannot be revived")
        self.assertTrue(b.finish(b.start("seeds","seeds-salt")))
        fresh=core.snapshot()
        self.assertGreater(fresh["orderPreviewScope"],first["orderPreviewScope"])
        self.assertEqual(fresh["orderPreview"]["candidateId"],"QA-SEEDS-01")
        self.assertIsNone(fresh["taskId"])
        self.assertIsNone(fresh["receipt"])

    def test_poll_retires_only_bound_owner_and_late_a_cannot_revoke_b(self):
        core=host()
        a,b=Source(core,"a"*36,"atlas-A"),Source(core,"b"*36,"seeds-B")
        gate=Mock(return_value=True)
        a.diagnostic._console_current=b.diagnostic._console_current=gate
        voice=Mock()
        owner_a,owner_b=object(),object()
        self.assertTrue(a.finish(a.start("atlas","atlas-lake")))
        qa._poll_owned_preview_console(a.diagnostic,voice,owner_a)
        voice.stop.assert_not_called()
        sheet_a=core.snapshot()
        self.assertEqual(sheet_a["orderPreview"]["candidateId"],"QA-ATLAS-01")
        pending=a.start("atlas","atlas-bridge")
        self.assertIsNotNone(pending[1])

        gate.side_effect=OSError("synthetic current-console probe unavailable")
        before=gate.call_count
        qa._poll_owned_preview_console(b.diagnostic,voice,owner_b)
        self.assertEqual(gate.call_count,before,"idle B acquires neither eligibility nor ownership")
        voice.stop.assert_not_called()
        qa._poll_owned_preview_console(a.diagnostic,voice,owner_a)
        voice.stop.assert_called_once_with(owner_a)
        self.assertIsNone(core.snapshot()["orderPreviewScope"])
        self.assertFalse(a.bridge.source_live())

        gate.side_effect=None
        gate.return_value=True
        self.assertIsNone(core.snapshot()["orderPreviewScope"],"restored console does not auto-admit evidence")
        self.assertTrue(b.finish(b.start("seeds","seeds-salt")))
        fresh=core.snapshot()
        self.assertFalse(a.finish(pending))
        self.assertEqual(core.snapshot()["orderPreviewScope"],fresh["orderPreviewScope"])
        self.assertEqual(core.snapshot()["orderPreview"]["candidateId"],"QA-SEEDS-01")

    def test_read_completion_and_voice_start_resample_after_a_change(self):
        core=host()
        a=Source(core,"a"*36,"atlas-A")
        gate=Mock(return_value=True)
        a.diagnostic._console_current=gate
        pending=a.start("atlas","atlas-lake")
        self.assertIsNotNone(pending[1])
        gate.return_value=False
        self.assertFalse(a.finish(pending),"DOM success is not a fresh local-console witness")
        self.assertIsNone(core.snapshot()["orderPreviewScope"])
        voice=Mock()
        fresh=Source(core,"b"*36,"seeds-B")
        fresh.diagnostic._console_current=gate
        self.assertIsNone(qa._begin_owned_voice(voice,object(),fresh.bridge,fresh.diagnostic,lambda: True))
        voice.start.assert_not_called()

    def test_initial_gate_checks_client_token_console_and_reuses_only_existing_probe(self):
        facts={"os":"Windows","architecture":"amd64","version":"10.0.22631","product":"Professional"}
        probe=Mock()
        probe.ordinary_primary_token.return_value=True
        probe.active_console_input.return_value=True
        identity=Mock(return_value=facts.copy())
        windows=Mock(return_value=probe)
        options={"_platform":"win32","_identity":identity,"_windows":windows,"_environment":{}}
        check=preflight.bind_owned_preview_console(**options)
        self.assertTrue(check())
        probe.active_console_input.return_value=False  # e.g. RDP replacement, WTS not Active
        self.assertFalse(check())
        windows.assert_called_once_with()
        self.assertIsNone(preflight.bind_owned_preview_console(**options))

        probe.ordinary_primary_token.return_value=False
        probe.active_console_input.reset_mock()
        self.assertIsNone(preflight.bind_owned_preview_console(**options))
        probe.active_console_input.assert_not_called()

        for override in ({"QT_QPA_PLATFORM":"offscreen"},{"QT_PLUGIN_PATH":"not-read"},
                         {"QTWEBENGINE_REMOTE_DEBUGGING":"not-used"}):
            with self.subTest(override=override):
                windows.reset_mock()
                identity.reset_mock()
                self.assertIsNone(preflight.bind_owned_preview_console(**{**options,"_environment":override}))
                windows.assert_not_called()
                identity.assert_not_called()
        for mismatched in ({"product":"server-or-unknown"},{"architecture":"unsupported-or-emulated"}):
            with self.subTest(mismatched=mismatched):
                windows.reset_mock()
                identity.return_value={**facts,**mismatched}
                self.assertIsNone(preflight.bind_owned_preview_console(**options))
                windows.assert_not_called()

    def test_console_disappears_after_app_before_source_and_model_creation(self):
        current=Mock(return_value=False)
        app=Mock()
        app.platformName.return_value="windows"
        module=SimpleNamespace(QApplication=Mock(return_value=app))
        with (patch.dict(qa.os.environ, {}, clear=True),
              patch.object(preflight,"bind_owned_preview_console",return_value=current),
              patch.object(qa,"_runtime",return_value=(None,module,"scheme-target",None)),
              patch.object(qa,"_register_scheme"),patch.object(qa,"_create_window") as window,
              patch("desktop.smoke.qt_voice_qa.OwnedVoiceQA") as voice,
              redirect_stderr(StringIO()) as error):
            self.assertEqual(qa.main(["--confirm-source-only","--two-window-preview",
                                      "--voice-model-dir","not-read"]),2)
            current.assert_called_once_with()
            window.assert_not_called()
            voice.assert_not_called()
            app.exec.assert_not_called()
            self.assertNotIn("not-read",error.getvalue())
