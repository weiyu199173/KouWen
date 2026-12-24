"""New independent direct audio launcher contract (no actual native/API calls)."""
import io
import json
import time
import sys
from types import ModuleType
from types import SimpleNamespace
import unittest
from contextlib import redirect_stdout,redirect_stderr
from unittest.mock import patch

from desktop.qa import native_ordinary_cloud_dsh as launcher


class OrdinaryLauncher(unittest.TestCase):
    def test_check_assets_never_calls_native_or_provider_and_loads_no_local_asr(self):
        with (patch("desktop.qa.native_continuous_local_recognition.memory_root",return_value="/synthetic-tmpfs"),
              patch("desktop.qa.native_continuous_dsh._check_runtime") as runtime,
              patch.object(launcher,"_check_direct_gate") as gate,
              patch("resource.setrlimit"),
              patch.object(launcher,"_run_preview",side_effect=AssertionError("must never launch")),
              redirect_stdout(io.StringIO()) as out):
            self.assertEqual(launcher.main(["--check-assets"]),0)
        self.assertEqual(runtime.call_count,1);self.assertEqual(gate.call_count,1)
        r=json.loads(out.getvalue())
        self.assertEqual((r["local_asr"],r["local_kws"],r["window"],r["mic"],r["api"]),(0,0,0,0,0))

    def test_no_default_or_old_text_flags_and_unavailable_gate_no_launch(self):
        for args in ([],["--confirmed-live-preview"],["--confirmed-live-multi-root-preview"],
                     ["--check-assets","--confirmed-ordinary-raw-audio-preview"]):
            with redirect_stderr(io.StringIO()),self.assertRaises(SystemExit):
                launcher.main(args)
        with (patch("desktop.qa.native_continuous_local_recognition.memory_root",return_value="/synthetic-tmpfs"),
              patch("desktop.qa.native_continuous_dsh._check_runtime"),
              patch.object(launcher,"_check_direct_gate",side_effect=ValueError),
              patch("resource.setrlimit"),
              patch.object(launcher,"_run_preview",side_effect=AssertionError("must not launch")),
              redirect_stdout(io.StringIO())):
            self.assertEqual(launcher.main(["--confirmed-ordinary-raw-audio-preview"]),2)

    def test_long_is_a_distinct_explicit_native_choice_not_old_default(self):
        with (patch("desktop.qa.native_continuous_local_recognition.memory_root",return_value="/synthetic"),
              patch("desktop.qa.native_continuous_dsh._check_runtime"),patch("resource.setrlimit"),
              patch.object(launcher,"_check_direct_gate"),patch.object(launcher,"_run_preview",return_value=2) as preview):
            self.assertEqual(launcher.main(["--confirmed-ordinary-raw-audio-preview"]),2)
            preview.assert_called_once_with(None,"/synthetic",profile="short");preview.reset_mock()
            self.assertEqual(launcher.main(["--confirmed-ordinary-long-raw-audio-preview"]),2)
            preview.assert_called_once_with(None,"/synthetic",profile="long")
        with redirect_stderr(io.StringIO()),self.assertRaises(SystemExit):
            launcher.main(["--confirmed-ordinary-raw-audio-preview","--confirmed-ordinary-long-raw-audio-preview"])

    def test_original_native_backend_prepared_before_gi_import_or_risk_dialog(self):
        order=[]
        class Repository(ModuleType):
            def __getattr__(self,name):
                if name in ("Gtk","GLib"):
                    order.append("import_"+name)
                    if "prepare_native" not in order:raise RuntimeError("must prepare Gtk3/X11 first")
                    return object()
                raise AttributeError(name)
        def prepare():
            order.append("prepare_native");return object()
        def cancel(_,**kw):
            order.append("risk_cancel");return None
        gi=ModuleType("gi");gi.__path__=[]
        with (patch.dict(sys.modules,{"gi":gi,"gi.repository":Repository("gi.repository")}),
              patch("desktop.host._prepare_native",side_effect=prepare),
              patch("desktop.assistant.ordinary_audio_consent.present_native_audio_approval",side_effect=cancel),
              redirect_stdout(io.StringIO())):
            self.assertEqual(launcher._run_preview(None,"/synthetic"),2)
        self.assertEqual(order,["prepare_native","import_Gtk","import_GLib","risk_cancel"])

    def test_only_absolute_display_timer_no_source_retire_early_close_or_restart(self):
        timers=[];removed=[];quit_called=[]
        Gtk=SimpleNamespace(main_quit=lambda:quit_called.append(True))
        context=SimpleNamespace(find_source_by_id=lambda ident:ident==77)
        GLib=SimpleNamespace(timeout_add=lambda delay,callback:timers.append((delay,callback)) or 77,
                           MainContext=SimpleNamespace(default=lambda:context),source_remove=lambda i:removed.append(i))
        server=object();deadline=time.monotonic()+149
        self.assertEqual(launcher._run_window(lambda x:("returned",x),server,deadline,Gtk,GLib),("returned",server))
        self.assertEqual(len(timers),1);self.assertGreater(timers[0][0],148000)
        self.assertLessEqual(timers[0][0],149000)
        self.assertEqual(removed,[77]);self.assertEqual(quit_called,[])
        # Only the GUI timer exists: no mic/source/Host call or periodic
        # early shutdown callback. The independent Capture remains capped.
        self.assertFalse(timers[0][1]());self.assertEqual(quit_called,[True])

    def test_fixed_diagnostics_do_not_emit_unapproved_source_fields(self):
        raw=dict(validFrames=123,voicedFrames=50,quietFrames=73,onsets=1,segments=0,
                 incompleteReason="too_long",retireReason="withdrawn",readerStage="discarding",
                 directLaneRetireKind="incomplete_after_prefix",directPrefixPublished=True,
                 directPrefixTaken=True,directFinalPublished=False,directFinalTaken=False,
                 ordinaryCaptureBound=False,sourceElapsedMs=7981,
                 maxConsecutiveQuiet=True,decodeStarted=-1,decodeAccepted=2**40,
                 captureFailureKind="synthetic unknown secret",extra="secret text",
                 raw_audio=b"private",absoluteTime=1234567890)
        result=launcher._ordinary_source_diagnostic(SimpleNamespace(diagnostic_view=lambda:raw))
        self.assertEqual(result["validFrames"],123);self.assertEqual(result["incompleteReason"],"too_long")
        self.assertEqual(result["directLaneRetireKind"],"incomplete_after_prefix")
        self.assertEqual(result["sourceElapsedMs"],7981)
        self.assertTrue(result["directPrefixPublished"]);self.assertFalse(result["directFinalTaken"])
        for key in ("maxConsecutiveQuiet","decodeStarted","decodeAccepted","captureFailureKind"):
            self.assertIsNone(result[key])
        for key in ("extra","raw_audio","absoluteTime"):self.assertNotIn(key,result)
        self.assertNotIn("secret",repr(result))
        unknown=launcher._ordinary_source_diagnostic(SimpleNamespace(diagnostic_view=lambda:None))
        self.assertTrue(all(v is None for v in unknown.values()))

    def test_success_needs_actual_complete_reply_and_every_known_local_release(self):
        r=dict(native_returned=True,source_opened=True,source_joined=True,release_known=True,
               worker_groups_inactive=True,audio_worker_joined=True,host_accepted_turns=1,
               host_accepted_replies=1,host_failed_replies=0,
               real_model_wire=dict(search_attempted=0,messages_attempted=1,messages_validated=1,completed_text=1),
               audio=dict(source_proof_bound=True,complete_handed_to_original_host=True,audio_worker_exited=True,
                          audio_worker_failure=None,asr=dict(drained=True,validated=1)))
        self.assertTrue(launcher._success(r))
        for name in ("native_returned","source_opened","source_joined","release_known",
                     "worker_groups_inactive","audio_worker_joined","host_accepted_replies"):
            m=dict(r);m[name]=False if name!="host_accepted_replies" else 0
            self.assertFalse(launcher._success(m))
        m=dict(r);m["audio"]={**r["audio"],"asr":None};self.assertFalse(launcher._success(m))
        m=dict(r);m["real_model_wire"]={**r["real_model_wire"],"messages_validated":0}
        self.assertFalse(launcher._success(m))
