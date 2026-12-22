"""Production CLI + loopback HTTP. Negative setup requires no microphone or network."""
from contextlib import ExitStack, contextmanager, redirect_stdout
import http.client
from importlib.util import find_spec
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Event, Lock, Thread
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from desktop import host
from . import local_asr, mic
from .test_controller import wait


class LinuxVoiceAdmission(unittest.TestCase):
    @contextmanager
    def app(self, *, model=False, wake=False, decoder_stub=False):
        with TemporaryDirectory(prefix="voice-admission-") as tmp, ExitStack() as stack:
            directory = Path(tmp)
            argv = ["desktop.host", "--no-browser", "--profile", str(directory / "profile")]
            if model:
                argv += ["--voice-model-dir", str(directory / "private-missing-transcription")]
            if wake:
                argv += ["--wake-model-dir", str(directory / "private-missing-wake")]
            stack.enter_context(patch.object(sys, "argv", argv))
            stack.enter_context(redirect_stdout(StringIO()))  # Host CLI prints a test-session URL.
            stack.enter_context(patch.object(mic.Capture, "_active", Lock()))
            if decoder_stub:
                stack.enter_context(patch.object(local_asr.LocalASR, "validate", return_value=None))
            for kind in ("ChatEndpoint", "HermesGateway"):
                stack.enter_context(patch.object(host, kind, side_effect=AssertionError("model clients forbidden")))
            make = host.make_server
            ready, result, errors = Event(), [], []
            def server(core):
                actual = make(core)
                result.append(actual)
                ready.set()
                return actual
            def run():
                try:
                    host.main()
                except BaseException as exc:
                    errors.append(exc)
                    ready.set()
            stack.enter_context(patch.object(host, "make_server", server))
            worker = Thread(target=run, daemon=True)
            worker.start()
            self.assertTrue(ready.wait(3))
            self.assertFalse(errors)
            running = result[0]
            try:
                yield running
            finally:
                voice = running.core.mute_voice()
                if voice:
                    voice.join(2)
                    self.assertFalse(voice.is_alive())
                running.shutdown()
                worker.join(3)
                self.assertFalse(worker.is_alive())
                self.assertFalse(errors)

    def req(self, running, body=None, *, authorized=True):
        connection = http.client.HTTPConnection("127.0.0.1", running.server_port, timeout=2)
        try:
            headers = {"Origin": running.origin, "Content-Type": "application/json"}
            if authorized:
                headers["X-Xukong-Key"] = running.token
            if body is None:
                connection.request("GET", "/api/state", headers=headers)
            else:
                connection.request("POST", "/api/command", json.dumps(body), headers=headers)
            response = connection.getresponse()
            return response.status, json.loads(response.read())
        finally:
            connection.close()

    def issue(self, running, revision, *, authorized=True):
        return self.req(running, {"kind":"voice_capture","enabled":True,
                                  "captureRevision":revision}, authorized=authorized)[0]

    def after_failure(self, running, expected):
        wait(lambda: running.core.voice.view()["stage"] == "error")
        state = self.req(running)[1]
        self.assertIs(state["voice"]["active"], False)
        self.assertIn(expected, state["voice"]["hint"])
        self.assertNotIn("private-missing", state["voice"]["hint"])
        self.assertIsNone(state["voiceDraft"])
        self.assertIsNone(state["taskId"])
        self.assertIsNone(state["receipt"])
        self.assertIs(state["externalAvailable"], False)
        self.assertIsNone(running.core.assistant.local_model)
        self.assertIsNone(running.core.hermes)
        self.assertEqual(self.req(running, {"kind":"text","text":"你能做什么"})[0], 200)
        detail = self.req(running)[1]["detail"]
        self.assertIn("本机文字", detail)
        self.assertIn("未接入语音播报", detail)
        self.assertIn("真实外部模型未接入", detail)

    def test_no_model_configuration_is_idle_and_text_is_available(self):
        with self.app() as running, patch.object(mic.Capture, "_open") as open_device:
            before = self.req(running)[1]
            self.assertEqual(before["voice"], {"available":False,"active":False,"stage":"off",
                                               "hint":host.VOICE_NOT_CONFIGURED})
            self.assertEqual(self.issue(running, 0, authorized=False),404)
            self.assertEqual(self.issue(running, 0),409)
            self.assertEqual(self.req(running, {"kind":"text","text":"你能做什么"})[0],200)
            self.assertIn("未接入语音播报",self.req(running)[1]["detail"])
            open_device.assert_not_called()

    def test_real_missing_transcription_directory_stops_before_audio(self):
        with self.app(model=True) as running, patch.object(mic.Capture, "_open") as open_device, \
             patch.object(local_asr.LocalASR, "validate", autospec=True,
                          side_effect=local_asr.LocalASR.validate) as validate:
            self.assertEqual(self.issue(running, 0, authorized=False),404)
            before = self.req(running)[1]["voice"]
            self.assertEqual((before["stage"],before["captureRevision"]),("off",0))
            open_device.assert_not_called()
            validate.assert_not_called()
            self.assertEqual(self.issue(running, 0),200)  # acknowledges request, not hardware readiness
            self.after_failure(running, "本机中文转写模型或识别组件未就绪")
            validate.assert_called_once()
            open_device.assert_not_called()

    def test_real_missing_wake_directory_does_not_switch_recognizers(self):
        with self.app(model=True,wake=True) as running, patch.object(mic.Capture, "_open") as open_device, \
             patch.object(local_asr.LocalASR,"validate") as asr:
            self.assertEqual(self.issue(running, 0),200)
            self.after_failure(running, "本机唤醒模型或组件未就绪")
            open_device.assert_not_called()
            asr.assert_not_called()

    def test_no_default_device_does_not_open_other_endpoint(self):
        fake = SimpleNamespace(
            query_devices=Mock(side_effect=OSError("private-missing-internal-device")),
            RawInputStream=Mock(side_effect=AssertionError("do not open another device")),
        )
        with self.app(model=True,decoder_stub=True) as running, \
             patch.object(mic,"importlib",SimpleNamespace(import_module=Mock(return_value=fake))):
            self.assertEqual(self.issue(running, 0),200)
            self.after_failure(running, "未能开启本机默认麦克风")
            fake.query_devices.assert_called_once_with(kind="input")
            fake.RawInputStream.assert_not_called()
            self.assertFalse(mic.Capture._active.locked())

    @unittest.skipUnless(find_spec("sounddevice") is None,"native absence probe only; never query a real microphone")
    def test_actual_uninstalled_audio_package_after_stubbed_model_admission(self):
        with self.app(model=True,decoder_stub=True) as running:
            self.assertEqual(self.issue(running, 0),200)
            self.after_failure(running, "本机录音组件未安装或无法加载")
            self.assertFalse(mic.Capture._active.locked())
