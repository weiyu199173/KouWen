"""Production native CLI + original Host; replace graphical runner/audio hardware.

Only assigned public sample audio or synthetic PCM. Never touch a real device
or network model. Native signal hooks are exercised without a real display.
"""
from contextlib import ExitStack, closing, redirect_stderr
from http.client import HTTPConnection
import io
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Event, Lock, Thread
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from desktop import host
from desktop.native.linux_overlay import bind_voice_lifecycle
from desktop.voice import mic, local_asr
from desktop.voice.controller import SILENT_END, Utterances
from desktop.voice.test_controller import wait
from desktop.voice.test_mic import PortAudio

LOUD, QUIET = b"\x00\x04"*480, bytes(960)


class Signals:
    def __init__(self):self.handlers={}
    def connect(self, name, callback):self.handlers.setdefault(name,[]).append(callback)
    def emit(self, name, *args):return [f(self,*args) for f in self.handlers[name]]


class NativeVoice(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(TemporaryDirectory()))
        self.driver = PortAudio()
        self.stderr=io.StringIO()

    def request(self, server, kind=None, *, expected=200, auth=True, **fields):
        headers={"Origin":server.origin,"Content-Type":"application/json"}
        if auth:headers["X-Xukong-Key"]=server.token
        with closing(HTTPConnection("127.0.0.1",server.server_port,timeout=4)) as client:
            if kind is None:
                client.request("GET","/api/state",headers=headers)
            else:
                client.request("POST","/api/command",json.dumps({"kind":kind,**fields}),headers)
            response=client.getresponse()
            self.assertEqual(response.status,expected)
            return json.load(response)

    def launch(self, runner, *, model_dir=None, extra=(), stub_model=False):
        argv=["desktop.host","--native","--profile",str(self.tmp/"profile")]
        if model_dir is not None:argv.extend(["--voice-model-dir",str(model_dir)])
        argv.extend(extra)
        def only_scripted_driver(module):
            self.assertEqual(module,"sounddevice")
            return self.driver
        audio_loader=Mock(side_effect=only_scripted_driver)
        with ExitStack() as stack:
            stack.enter_context(patch.object(sys,"platform","linux"))
            stack.enter_context(patch.object(sys,"argv",argv))
            stack.enter_context(patch.dict(os.environ,{"PATH":os.defpath},clear=True))
            stack.enter_context(patch.object(mic.Capture,"_active",Lock()))
            stack.enter_context(patch.object(mic,"importlib",SimpleNamespace(import_module=audio_loader)))
            stack.enter_context(redirect_stderr(self.stderr))
            prepare=stack.enter_context(patch.object(host,"_prepare_native",return_value=runner))
            gateway=stack.enter_context(patch("desktop.assistant.dsh.DshGateway",side_effect=AssertionError("no DSH")))
            for kind in ("ChatEndpoint","HermesGateway"):
                stack.enter_context(patch.object(host,kind,side_effect=AssertionError("no other model")))
            if stub_model:
                stack.enter_context(patch.object(local_asr.LocalASR,"validate",return_value=None))
            host.main()
            prepare.assert_called_once_with()
            gateway.assert_not_called()
        return audio_loader

    def state(self,server):
        out=self.request(server)
        self.assertIsNone(server.core.dsh)
        self.assertIsNone(server.core.hermes)
        self.assertIsNone(server.core.assistant.local_model)
        self.assertIsNone(server.core.timeline)
        self.assertIs(out["externalAvailable"],False)
        return out

    def toggle(self,server, enabled, *, expected=200, revision=None, auth=True):
        if revision is None:revision=self.state(server)["voice"].get("captureRevision",0)
        return self.request(server,"voice_capture",enabled=enabled,captureRevision=revision,expected=expected,auth=auth)

    def await_stage(self,server,stage):
        wait(lambda:server.core.voice.view()["stage"]==stage)
        return self.state(server)["voice"]

    def feed(self, server, frames, base):
        voice=server.core.voice
        for i,pcm in enumerate(frames):
            cap=voice._capture
            self.assertIsNotNone(cap)
            self.driver.feed(pcm,adc=base+i*.03)
            wait(lambda:not cap._queue)

    def test_default_native_remains_off_config_and_no_device(self):
        def runner(server):
            s=self.state(server)
            self.assertIsNone(server.core.voice)
            self.assertIs(s["voice"]["available"],False)
            self.toggle(server,True,expected=409)
        loader=self.launch(runner)
        loader.assert_not_called()
        self.assertEqual(self.driver.names(),[])

    def test_local_voice_cannot_be_combined_with_model_visual_or_link_export(self):
        extras=[["--dsh"],["--dsh-team"],["--dsh","--dsh-team"],["--dsh-project","fictional"],["--hermes"],["--timeline"],
                ["--local-model","dummy","--local-endpoint","http://127.0.0.1:1"],
                ["--managed-engine","dummy","--managed-model","dummy"],["--monitor-stop"],
                ["--plan-preview-fixture"],["--vision-pixel-review"],["--print-local-url"]]
        argv=["desktop.host","--native","--voice-model-dir","not-loaded","--profile",str(self.tmp/"must-not-exist")]
        for extra in extras:
            with (self.subTest(extra=extra),patch.object(sys,"platform","linux"),
                  patch.object(sys,"argv",argv+extra),patch.object(host,"_prepare_native") as prepare,
                  redirect_stderr(io.StringIO()),self.assertRaises(SystemExit)):
                host.main()
            prepare.assert_not_called()
            self.assertFalse((self.tmp/"must-not-exist").exists())
        with (patch.object(sys,"platform","linux"),patch.object(sys,"argv",argv),
              patch.object(host,"_prepare_native") as prepare,
              redirect_stderr(io.StringIO()),self.assertRaises(SystemExit)):
            host.main(scope_access=object())
        prepare.assert_not_called()

    def test_team_cannot_prepare_its_consent_with_voice_only_modifiers(self):
        from desktop.assistant.team_consent import TeamCloudConsent
        base=["desktop.host","--native","--dsh","--dsh-team","--profile",str(self.tmp/"must-not-exist")]
        for flags in (["--voice-partials"],["--wake-model-dir","dummy"]):
            with (self.subTest(flags=flags),patch.object(sys,"platform","linux"),
                  patch.object(sys,"argv",base+flags),patch.object(host,"_prepare_native") as prepare,
                  patch.object(TeamCloudConsent,"from_terminal") as confirm,
                  redirect_stderr(io.StringIO()),self.assertRaises(SystemExit)):
                host.main()
            prepare.assert_not_called()
            confirm.assert_not_called()
            self.assertFalse((self.tmp/"must-not-exist").exists())

    def test_missing_model_validates_only_after_explicit_request_and_before_device(self):
        def runner(server):
            before=self.state(server)
            self.assertEqual((before["voice"]["stage"],before["voice"]["captureRevision"]),("off",0))
            self.assertEqual(self.driver.names(),[])
            self.toggle(server,True,expected=404,auth=False)
            self.toggle(server,True)
            off=self.await_stage(server,"error")
            self.assertIn("本机中文转写模型或识别组件未就绪",off["hint"])
            self.assertNotIn("fixture-missing",off["hint"])
            self.assertIsNone(self.state(server)["voiceDraft"])
            self.assertEqual(self.driver.names(),[])
        loader=self.launch(runner,model_dir=self.tmp/"fixture-missing")
        loader.assert_not_called()

    def test_native_lifecycle_hooks_are_direct_revocation_not_device_or_web_authority(self):
        def runner(server):
            window,view=Signals(),Signals()
            mute=bind_voice_lifecycle(server.core,window,view,"STARTED")
            self.assertTrue(callable(mute))
            events=[lambda:window.emit("unmap-event",None),
                    lambda:view.emit("load-changed","STARTED"),
                    lambda:view.emit("load-failed",None,"fictional",None),
                    lambda:view.emit("web-process-terminated",None),
                    mute]
            for lose in events:
                self.driver.closed=False
                self.toggle(server,True)
                state=self.await_stage(server,"wake")
                self.assertTrue(state["active"])
                view.emit("load-changed","FINISHED")
                self.assertTrue(server.core.voice.view()["active"])
                # Direct host/native call; no JS or loopback mute dependencies.
                lose()
                self.await_stage(server,"off")
                self.assertTrue(self.driver.closed)
                self.assertIsNone(self.state(server)["voiceDraft"])
                self.toggle(server,True,revision=state["captureRevision"],expected=409)
            self.assertEqual(self.driver.names().count("open"),len(events))
            self.assertEqual(self.driver.names().count("close"),len(events))
        self.launch(runner,model_dir=self.tmp/"fixture",stub_model=True)
        window,view=Signals(),Signals()
        self.assertIsNone(bind_voice_lifecycle(SimpleNamespace(voice=None),window,view,"STARTED"))
        self.assertEqual((window.handlers,view.handlers),({},{}))

    def test_native_mute_during_decode_drops_late_draft(self):
        entered,release=Event(),Event()
        def runner(server):
            voice=server.core.voice
            def decode(_):
                if not entered.is_set():
                    entered.set()
                    if not release.wait(4):raise AssertionError("fixture decoder never released")
                return "你好虚空"
            voice._decode=decode
            window,view=Signals(),Signals()
            bind_voice_lifecycle(server.core,window,view,"STARTED")
            self.toggle(server,True)
            self.await_stage(server,"wake")
            try:
                self.feed(server,[LOUD]*20+[QUIET]*SILENT_END,28)
                self.assertTrue(entered.wait(2))
                view.emit("web-process-terminated",None)
                now=self.state(server)["voice"]
                self.assertEqual(now["stage"],"releasing")
                self.toggle(server,True,expected=409)
            finally:release.set()
            self.await_stage(server,"off")
            self.assertIsNone(self.state(server)["voiceDraft"])
            self.assertTrue(self.driver.closed)
        self.launch(runner,model_dir=self.tmp/"fixture",stub_model=True)

    def test_native_failed_close_marks_unknown_and_blocks_reopen(self):
        self.driver.fail_close=True
        def runner(server):
            self.toggle(server,True)
            current=self.await_stage(server,"wake")
            self.toggle(server,False,revision=current["captureRevision"])
            unknown=self.await_stage(server,"release_unknown")
            self.assertIs(unknown["active"],True)
            self.assertIn("未确认麦克风硬件已释放",unknown["hint"])
            self.toggle(server,True,expected=409)
            self.assertEqual(self.driver.names().count("open"),1)
            self.assertEqual(self.driver.names().count("close"),1)
        self.launch(runner,model_dir=self.tmp/"fixture",stub_model=True)
        self.assertIn(host._VOICE_SHUTDOWN_UNKNOWN,self.stderr.getvalue())

    def test_normal_native_exit_itself_mutes_and_gets_release_receipt(self):
        def runner(server):
            self.toggle(server,True)
            self.await_stage(server,"wake")
            # Runner returns as the real native window does; no page command.
        self.launch(runner,model_dir=self.tmp/"fixture",stub_model=True)
        self.assertEqual(self.driver.names().count("open"),1)
        self.assertEqual(self.driver.names().count("close"),1)
        self.assertNotIn(host._VOICE_SHUTDOWN_UNKNOWN,self.stderr.getvalue())

    @unittest.skipUnless(os.environ.get("XK_POINT_ASR_MODEL"),"fixed public ASR assets not provided")
    def test_real_public_final_through_native_cli_draft_never_sent(self):
        from desktop.qa.native_local_voice_loopback import PublicAudioDriver,public_frames,source_loop
        root=Path(os.environ["XK_POINT_ASR_MODEL"])
        frames=public_frames(root)  # launcher itself verifies the pinned sample and format
        self.driver=PublicAudioDriver()
        segments=Utterances(followup=True)
        expected_pcm=[s for c in frames if (s:=segments.feed(c)) is not None]
        self.assertEqual(len(expected_pcm),1)
        evidence={"partialObserved":False,"draftObserved":False,"taskObserved":False,"fixtureError":False}
        stopped=Event()
        def runner(server):
            voice=server.core.voice
            # Scripted wake is explicitly only a fixture; all actual draft
            # recognition, local model validation and Capture remain original.
            decode=voice._decode
            wake=Event()
            def local_final(pcm):
                if not wake.is_set():
                    wake.set()
                    return "你好虚空"
                return decode(pcm)
            voice._decode=local_final
            self.assertEqual(self.driver.names(),[])
            self.assertIsNone(self.state(server)["voiceDraft"])
            source=Thread(target=source_loop,args=(server.core,self.driver,frames,stopped,evidence))
            source.start()
            try:
                self.toggle(server,True)
                deadline=time.monotonic()+15
                while not evidence["draftObserved"] and not evidence["fixtureError"] and time.monotonic()<deadline:
                    time.sleep(.03)
                self.assertFalse(evidence["fixtureError"])
                self.assertTrue(evidence["partialObserved"])
                self.assertTrue(evidence["draftObserved"])
                draft=self.state(server)["voiceDraft"]
                self.assertEqual(draft["text"],decode(expected_pcm[0]))
                self.assertTrue(draft["text"])
                self.assertIsNone(self.state(server)["taskId"])
                self.request(server,"take_voice_draft",draftId=draft["id"])
                self.assertIsNone(self.state(server)["voiceDraft"])
                self.request(server,"take_voice_draft",draftId=draft["id"],expected=409)
                self.assertIsNone(self.state(server)["taskId"])
                self.toggle(server,False)
                self.await_stage(server,"off")
                self.assertTrue(self.driver.closed)
            finally:
                stopped.set();source.join(2)
                self.assertFalse(source.is_alive())
            self.assertFalse(evidence["taskObserved"])
        self.launch(runner,model_dir=root,extra=["--voice-partials"])
