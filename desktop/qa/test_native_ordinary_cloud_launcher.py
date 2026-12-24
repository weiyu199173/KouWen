"""New independent direct audio launcher contract (no actual native/API calls)."""
import io
import json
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
