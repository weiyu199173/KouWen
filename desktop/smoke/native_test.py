"""Portable validation of evidence rules only, not native app certification."""
import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from desktop import host
from desktop.smoke import native
from desktop.native.qa_platform import EvidenceMissing,classify,exact_integer
from desktop.smoke.native import NativeState,receipt,verify_partial_display,verify_stop,verify_success

class NativeQA(unittest.TestCase):
    def test_minimum_platform_distinction(self):
        for name,arch,v,prod,wanted in (
            ("Darwin","arm64","14.7.8","","macos14-arm64"),
            ("Darwin","x86_64","14.8","","macos14-x86_64"),
            ("Windows","amd64","10.0.19045","Core","windows10-Core-x64"),
            ("Windows","x86_64","10.0.19045","Professional","windows10-Professional-x64"),
            ("Windows","amd64","10.0.19045","CoreCountrySpecific","windows10-CoreCountrySpecific-x64"),
            ("Windows","amd64","10.0.19045","CoreSingleLanguage","windows10-CoreSingleLanguage-x64"),
            ("Windows","amd64","10.0.26100","CoreCountrySpecific","windows11-CoreCountrySpecific-x64"),
            ("Windows","amd64","10.0.17763","Professional","windows10-Professional-x64"),
            ("Windows","amd64","10.0.26100","Core","windows11-Core-x64"),
        ):
            self.assertEqual(classify(name,arch,v,interactive=True,ordinary=True,product=prod),wanted)
    def test_no_server_or_emulated_or_new_macos_as_minimum(self):
        for name,arch,v,prod,active,ordinary in (
            ("Linux","x86_64","6.8","",True,True),
            ("Darwin","arm64","15.8","",True,True),
            ("Darwin","arm64","14.7.8","",False,True),
            ("Darwin","arm64","14.7.8","",True,False),
            ("Windows","amd64","10.0.20348","ServerStandard",True,True),
            ("Windows","arm64","10.0.26100","Professional",True,True),
            ("Windows","amd64","10.0.17134","Professional",True,True),
            ("Windows","amd64","10.0.17134","CoreCountrySpecific",True,True),
            ("Windows","amd64","10.0.19045","CoreCountrySpecific",False,True),
            ("Windows","amd64","10.0.19045","",True,True),
        ):
            with self.assertRaises(EvidenceMissing):
                classify(name,arch,v,interactive=active,ordinary=ordinary,product=prod)
    def test_display_requires_whole_value(self):
        for good in ("８８８","Display is 888","显示为：888"):
            self.assertEqual(exact_integer(good),888)
        for bad in ("37*24=888","888 and 29","history 888","Display is 888\n37×24","about 888",None):
            with self.assertRaises(EvidenceMissing):exact_integer(bad)
    def test_observer_connects_only_to_own_valid_loopback(self):
        token=b"x"*43
        ready=NativeState(b"http://127.0.0.1:43210/#"+token+b"\n")
        self.assertEqual(ready.port,43210)
        for line in (b"http://10.0.0.10:43210/#"+token,b"http://127.0.0.1:77777/#"+token,
            b"http://127.0.0.1:43210/#"+token+b"app", b"https://127.0.0.1:43210/#"+token):
            with self.assertRaises(EvidenceMissing):NativeState(line)
    def test_verified_result_requires_evidence_and_expected_full_count(self):
        good={"taskId":"a","status":"verified","evidence":"native-calculator-display","result":888,
              "submittedCount":7,"stopRequested":False,"lastNativeStage":"invoked"}
        verify_success(good)
        for extra in ({"evidence":"expression-only"},{"result":"888"},{"submittedCount":0},
                      {"stopRequested":True},{"lastNativeStage":"target"},{"status":"unverified"}):
            with self.assertRaises(EvidenceMissing):verify_success({**good,**extra})
        self.assertTrue(receipt({"receipt":good},"a","verified"))
        self.assertFalse(receipt({"receipt":good},"b","verified"))
    def test_stop_gate_never_accepts_cancellation_or_finished_race(self):
        good={"status":"stopped","stopRequested":True,"stopConfirmed":True,"submittedCount":3}
        verify_stop(good)
        for extra in ({"status":"verified"},{"status":"not-started"},{"result":645498},{"evidence":"native-calculator-display"},
                      {"stopRequested":False},{"stopConfirmed":False},{"submittedCount":0},{"submittedCount":1},{"submittedCount":9}):
            with self.assertRaises(EvidenceMissing):verify_stop({**good,**extra})
    def test_partial_display_requires_proved_digit_from_matching_step(self):
        for n, value in ((2, 9), (3, 98), (5, 987), (6, 6), (8, 654)):
            verify_partial_display({"submittedCount": n}, SimpleNamespace(value=value))
        for n, value in ((1, 9), (2, 0), (2, 98), (3, True), (8, 645498), (9, 654)):
            with self.subTest(n=n, value=value), self.assertRaises(EvidenceMissing):
                verify_partial_display({"submittedCount": n}, SimpleNamespace(value=value))
        with self.assertRaises(EvidenceMissing):
            verify_partial_display({"submittedCount": 2}, None)

    @unittest.skipUnless(sys.platform.startswith("linux"),"safe on Linux development host only")
    def test_linux_runner_refuses_before_creating_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            output=Path(tmp)/"result.json"
            proc=subprocess.run([sys.executable, "-X", "utf8", "-Bm", "desktop.smoke.native",
                                 "--shell-only", "--confirm-interactive", "--output", str(output)],
                                capture_output=True, timeout=4)
            self.assertEqual(proc.returncode,2)
            self.assertFalse(output.exists())
            self.assertIn(b"Linux",proc.stderr)
    @unittest.skipUnless(sys.platform.startswith("linux"), "real Linux refusal")
    def test_preflight_real_linux_reports_no_loader_or_shell(self):
        proc = subprocess.run([sys.executable, "-X", "utf8", "-Bm", "desktop.smoke.native", "--preflight"],
                              capture_output=True, timeout=4)
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(json.loads(proc.stdout), {"scope": "native-loader-preflight", "platform": None,
                                                   "loader": "not-checked", "outcome": "platform-not-ready"})

    def test_legacy_arguments_do_not_downgrade_or_start_a_process(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "result.json"
            argv = ["native", "--confirm-interactive", "--output", str(output)]
            with (patch.object(sys, "argv", argv),
                  patch.object(native, "platform_facts") as facts,
                  patch.object(native.subprocess, "Popen") as spawn,
                  contextlib.redirect_stderr(io.StringIO()) as err):
                with self.assertRaisesRegex(SystemExit, "^2$"):
                    native.run()
            self.assertIn("未接通原生计算器执行", err.getvalue())
            self.assertFalse(output.exists())
            facts.assert_not_called()
            spawn.assert_not_called()

    def test_preflight_only_loads_existing_launcher_requirements(self):
        prepared_runner = Mock()
        for failure in (None, RuntimeError("sensitive-path")):
            with (patch.object(sys, "argv", ["native", "--preflight"]),
                  patch.object(native, "platform_facts", return_value={"cell": "fixture"}),
                  patch.object(host, "_prepare_native", return_value=prepared_runner, side_effect=failure) as load,
                  patch.object(native.subprocess, "Popen") as spawn,
                  patch.object(native.tempfile, "mkdtemp") as profile,
                  patch.object(native, "read_native") as observer,
                  contextlib.redirect_stdout(io.StringIO()) as out,
                  contextlib.redirect_stderr(io.StringIO()) as err):
                self.assertEqual(native.run(), 0 if failure is None else 1)
            report = json.loads(out.getvalue())
            self.assertEqual(report["scope"], "native-loader-preflight")
            self.assertEqual(report["loader"], "prepared" if failure is None else "unavailable")
            self.assertNotIn("sensitive-path", out.getvalue() + err.getvalue())
            load.assert_called_once_with()
            for forbidden in (prepared_runner, spawn, profile, observer):
                forbidden.assert_not_called()

    def test_shell_fixture_reports_process_only_and_rejects_non_idle(self):
        class FixtureView:
            def __init__(self, _line):
                pass
            def state(self):
                return state

        for phase in ("idle", "acting"):
            with self.subTest(phase=phase), tempfile.TemporaryDirectory() as tmp:
                state = {"phase": phase, "taskId": None, "receipt": None}
                output = Path(tmp) / "result.json"
                child = Mock(stdout=io.BytesIO(b"synthetic ready"), wait=Mock(return_value=0),
                             poll=Mock(return_value=0))
                argv = ["native", "--shell-only", "--confirm-interactive", "--output", str(output)]
                with (patch.object(sys, "argv", argv),
                      patch.object(native, "platform_facts", return_value={"cell": "fixture"}),
                      patch.object(native, "check_profile_files", return_value={}),
                      patch.object(native, "NativeState", FixtureView),
                      patch.object(native.subprocess, "Popen", return_value=child) as spawn,
                      patch.object(native, "read_native") as observer,
                      patch.object(native, "qualify") as legacy,
                      contextlib.redirect_stdout(io.StringIO()),
                      contextlib.redirect_stderr(io.StringIO())):
                    self.assertEqual(native.run(), 0 if phase == "idle" else 1)
                args = spawn.call_args.args[0]
                self.assertEqual(args[3:8], ["-m", "desktop.host", "--native", "--print-local-url", "--profile"])
                self.assertEqual(len(args), 9)
                self.assertFalse(Path(args[-1]).exists())
                observer.assert_not_called()
                legacy.assert_not_called()
                report = json.loads(output.read_text(encoding="utf-8"))
                self.assertEqual(report["scope"], "native-shell-process-not-release")
                self.assertEqual(report["outcome"], "shell-process-pass" if phase == "idle" else "not-observed")
                self.assertEqual(report["checks"], ["isolated-profile-idle-observed", "clean-app-exit"]
                                 if phase == "idle" else [])
                self.assertIn("visible-window", report["notVerified"])
                self.assertIn("native-input", report["notVerified"])
                self.assertIn("input-release", report["notVerified"])
                self.assertIn("installation", report["notVerified"])
                child.terminate.assert_not_called()
                child.kill.assert_not_called()

    def test_host_has_no_executor_injection_argument(self):
        p=subprocess.run([sys.executable,"-Bm","desktop.host","--executor","fake"],capture_output=True,timeout=4)
        self.assertEqual(p.returncode,2)
        self.assertIn(b"--executor",p.stderr)

if __name__=="__main__":unittest.main()
