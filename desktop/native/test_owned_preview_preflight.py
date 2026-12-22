"""Pre-GUI checks on real application CLI and disk; native facts are synthetic."""
import hashlib
import importlib.metadata
import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from . import qa_preflight as p
from ..smoke import qt_source, qt_voice_qa
from ..voice import local_asr


def platform(build="10.0.26100", product="Professional", arch="amd64"):
    return {"os":"Windows","architecture":arch,"version":build,"product":product}


def probe(ordinary=True, console=True):
    return SimpleNamespace(ordinary_primary_token=lambda:ordinary, active_console_input=lambda:console)


_QT = {"pyside":"6.8.3","qt":"6.8.3","webengine":"6.8.3","chromium":"122.0.6261.171",
       "applicationPlatform":"not-started"}


def inspect(model=None, **overrides):
    return p.owned_preview_preflight(model, **{
        "_platform":"win32","_os_name":lambda:"Windows","_identity":platform,"_windows":probe,
        "_qt":lambda:_QT,"_environment":{}, **overrides,
    })


class OwnedPreviewPreflight(TestCase):
    def test_win11_and_win10_client_are_readable_without_uia_or_model(self):
        skip_model=Mock(side_effect=AssertionError("no model opt-in"))
        for build in ("10.0.17763","10.0.19045","10.0.26100"):
            with self.subTest(build=build):
                result=inspect(_identity=lambda:platform(build),_inspect_assets=skip_model)
                self.assertTrue(result["prerequisitesObserved"])
                self.assertFalse(result["voice"]["requested"])
                self.assertIsNone(result["voice"]["fixedFileHashes"])
                self.assertTrue(result["checks"]["supportedWindowsClient"])
                for name in ("nativeForegroundObserved","guiInitialized","microphoneChecked",
                             "recognizerInitialized","nativeWritesEnabled"):
                    self.assertIs(result[name],False)
        skip_model.assert_not_called()
        legacy_probe=Mock(side_effect=AssertionError("Win11 is not legacy Win10 editor QA"))
        legacy=p.engineering_preflight(_platform="win32",_os_name=lambda:"Windows",_identity=platform,
             _windows=legacy_probe,_qt=lambda:_QT,_loaded={},_environment={})
        self.assertFalse(legacy["checks"]["supportedWindows10Client"])
        self.assertIn("trusted-comtypes-not-preloaded",legacy["missing"])
        legacy_probe.assert_not_called()

    def test_untrusted_server_arch_or_local_session_never_visits_model_or_qt(self):
        no=Mock(side_effect=AssertionError("would touch a forbidden device, module or asset directory"))
        cases = (
            {"_identity":lambda:platform("10.0.20348","server-or-unknown"),"_windows":no},
            {"_identity":lambda:platform(arch="unsupported-or-emulated"),"_windows":no},
            {"_identity":lambda:platform("10.0.26100","EnterpriseEval"),"_windows":no},
            {"_windows":lambda:probe(console=False)},
            {"_windows":lambda:probe(ordinary=False)},
            {"_platform":"linux","_os_name":lambda:"Linux","_identity":no,"_windows":no},
        )
        for case in cases:
            with self.subTest(case=case):
                result=inspect("do-not-read-path", _qt=no, _inspect_assets=no, **case)
                self.assertFalse(result["prerequisitesObserved"])
                self.assertTrue(result["voice"]["requested"])
                self.assertIsNone(result["voice"]["localModelDirectory"])
                self.assertIsNone(result["voice"]["fixedFileHashes"])
                self.assertEqual(result["qtApplicationPlatform"],"not-checked")
                self.assertNotIn("do-not-read-path",json.dumps(result))
        no.assert_not_called()

    def test_non_native_qt_or_overrides_cannot_qualify(self):
        for key,value in (("QT_QPA_PLATFORM","offscreen"),("QT_PLUGIN_PATH","private-qtdir"),
                          ("QTWEBENGINE_DISABLE_SANDBOX","1")):
            with self.subTest(key=key):
                no_qt=Mock(side_effect=AssertionError("must not read untrusted Qt"))
                result=inspect(_environment={key:value},_qt=no_qt)
                self.assertFalse(result["prerequisitesObserved"])
                self.assertFalse(result["checks"]["qtPlatformNotBlocked"])
                self.assertNotIn("private-qtdir",json.dumps(result))
                no_qt.assert_not_called()
        live=inspect(_qt=lambda:{**_QT,"applicationPlatform":"windows"})
        self.assertFalse(live["prerequisitesObserved"])
        self.assertIn("preview-preflight-requires-no-live-qt-application",live["missing"])

    def test_bytes_not_metadata_determine_model_hashes_and_nothing_loads(self):
        files={"tokens.txt":b"synthetic-tokens", "model.int8.onnx":b"not a usable recognizer model"}
        digests={name:(len(data),hashlib.sha256(data).hexdigest()) for name,data in files.items()}
        def metadata(name):
            return local_asr.ENGINE_VERSION if name=="sherpa-onnx" else "synthetic"
        with TemporaryDirectory(prefix="fixture-private-qadir-") as directory, \
             patch.object(local_asr,"MODEL_FILES",digests), \
             patch.object(importlib.metadata,"version",side_effect=metadata), \
             patch.object(local_asr.LocalASR,"_load",side_effect=AssertionError("load forbidden")) as load:
            root=Path(directory)
            for name,data in files.items():
                (root/name).write_bytes(data)
            eligible=inspect(root)
            self.assertEqual(eligible["voice"],{"requested":True,"localModelDirectory":True,
                                                 "fixedFileHashes":True,"asrPackageMetadata":True})
            self.assertTrue(eligible["prerequisitesObserved"])
            self.assertNotIn(directory,json.dumps(eligible))
            from importlib.metadata import PackageNotFoundError
            with patch.object(importlib.metadata,"version",side_effect=PackageNotFoundError("fixture")):
                missing_engine=inspect(root)
                self.assertTrue(missing_engine["voice"]["fixedFileHashes"])
                self.assertFalse(missing_engine["voice"]["asrPackageMetadata"])
                self.assertFalse(missing_engine["prerequisitesObserved"])
            with patch.object(p,"_known_resident_path",side_effect=lambda x: x.name!="model.int8.onnx"), \
                 patch.object(local_asr,"_local_file", wraps=local_asr._local_file) as read:
                marked=inspect(root)
                self.assertFalse(marked["voice"]["fixedFileHashes"])
                read.assert_not_called() # refusal before opening even the first file
            (root/"model.int8.onnx").write_bytes(b"A"*len(files["model.int8.onnx"]))
            corrupt=inspect(root)
            self.assertIs(corrupt["voice"]["fixedFileHashes"],False)
            self.assertTrue(corrupt["voice"]["asrPackageMetadata"])
            self.assertFalse(corrupt["prerequisitesObserved"])
            self.assertNotIn(directory,json.dumps(corrupt))
            load.assert_not_called()

    def test_nt_offline_or_reparse_marker_is_denied_based_on_lstat(self):
        self.assertTrue(p._known_resident_path(SimpleNamespace(lstat=lambda:object())))
        for attr in (0x400,0x1000,0x40000,0x400000):
            path=SimpleNamespace(lstat=lambda:SimpleNamespace(st_file_attributes=attr|32))
            self.assertFalse(p._known_resident_path(path))

    def test_real_cli_wrapper_returns_status_without_building_host_or_opening_gui_and_voice(self):
        from ..host import Host
        argv=["--confirm-source-only","--two-window-preview","--preflight","--voice-model-dir","private-x"]
        report=inspect("do-not-echo",_inspect_assets=lambda _: (True,True,True))
        for ready in (True,False):
            with self.subTest(ready=ready), \
                 patch.object(qt_source,"_runtime",side_effect=AssertionError("GUI forbidden")) as gui, \
                 patch.object(Host,"__init__",side_effect=AssertionError("Host launch forbidden")) as host, \
                 patch.object(qt_voice_qa.OwnedVoiceQA,"__init__",side_effect=AssertionError("audio forbidden")) as voice, \
                 patch.object(p,"owned_preview_preflight",return_value={**report,"prerequisitesObserved":ready}) as f, \
                 redirect_stdout(io.StringIO()) as out:
                self.assertEqual(qt_source.main(argv),0 if ready else 2)
                f.assert_called_once_with(Path("private-x"))
                self.assertNotIn("private-x",out.getvalue())
                self.assertFalse(json.loads(out.getvalue())["microphoneChecked"])
                for forbidden in (gui,host,voice):
                    forbidden.assert_not_called()
        with redirect_stderr(io.StringIO()), patch.object(p,"owned_preview_preflight") as f:
            with self.assertRaises(SystemExit):
                qt_source.main(argv+["--guarded-notepad"])
            f.assert_not_called()
