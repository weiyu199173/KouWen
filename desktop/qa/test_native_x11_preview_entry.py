"""Explicit experimental X11 shell startup, no actual desktop/process/API."""
import asyncio,hashlib,os,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import AsyncMock,patch
from contextlib import redirect_stderr
from io import StringIO

from computer_engine.runtime.x11_display_preflight import X11DisplayChoice
from desktop.assistant.direct_native_launcher import InstalledDirectSelection
from desktop.qa.native_official_companion_text import main,_verified_x11_preview_selection
from desktop.qa import native_direct_entry

class X11Preview(unittest.TestCase):
    def setUp(self):
        t=Path(self.enterContext(tempfile.TemporaryDirectory()))
        p=t/"python";n=t/"owner";p.write_bytes(b"synthetic installed python");n.write_bytes(b"synthetic installed owner")
        engine=t/"engine";engine.mkdir(mode=0o700)
        self.profile=t/"profile.sqlite3";self.profile.touch()
        self.dsh=t/"dsh";self.dsh.mkdir(mode=0o700)
        self.runtime=t/"runtime";self.runtime.mkdir(mode=0o700)
        self.choice=X11DisplayChoice(2,1920,1080,1.,(1920,0),"Synthetic selected monitor","c"*64)
        self.config=InstalledDirectSelection(p,hashlib.sha256(p.read_bytes()).hexdigest(),
            n,hashlib.sha256(n.read_bytes()).hexdigest(),engine,8765,"actual-workspace","/actual/workspace","agent-default",
            display=2,target_signature=self.choice.target_signature,target_label=self.choice.label)
        self.argv=["preview","--confirmed-native-continuous-preview","--assistant-profile",str(self.profile),
                   "--appimage","/synthetic.AppImage","--official-dsh-home",str(self.dsh),"--existing-official-app-normally-exited"]
        self.env={"DISPLAY":":1","XDG_SESSION_TYPE":"x11","XDG_RUNTIME_DIR":str(self.runtime),
                  "XDG_DATA_HOME":str(t),"HOME":str(t),"PATH":"/usr/bin"}
    def test_actual_preflight_exact_choice_not_just_id_or_env(self):
        with patch("computer_engine.runtime.x11_display_preflight.preflight_x11_displays",new_callable=AsyncMock) as pick:
            pick.return_value=(self.choice,)
            self.assertTrue(_verified_x11_preview_selection(self.config,self.env))
            self.assertFalse(_verified_x11_preview_selection(self.config,{**self.env,"WAYLAND_DISPLAY":"wayland-0"}))
            pick.return_value=(X11DisplayChoice(2,1920,1080,1.,(1920,0),self.choice.label,"d"*64),)
            self.assertFalse(_verified_x11_preview_selection(self.config,self.env))
            self.assertEqual(pick.await_count,2)
    def test_unconfirmed_pure_x11_fails_before_profile_or_official_app(self):
        with patch.object(sys,"argv",self.argv),patch.dict(os.environ,self.env,clear=True), \
             patch("desktop.qa.native_official_companion_text._image") as image, \
             patch("desktop.qa.native_official_companion_text.Assistant") as profile, \
             patch("desktop.qa.native_official_companion_text.subprocess.Popen") as launch,redirect_stderr(StringIO()):
            self.assertEqual(main(native_first_owner_factory=lambda *_:None),2)
            image.assert_not_called();profile.assert_not_called();launch.assert_not_called()
    def test_actual_shell_launch_parameter_explicit_x11_and_default_wayland(self):
        for cfg,env,flag in ((self.config,self.env,"x11"),
                             (None,{**self.env,"XDG_SESSION_TYPE":"wayland","WAYLAND_DISPLAY":"wayland-0"},"wayland")):
            with self.subTest(ozone=flag),patch.object(sys,"argv",self.argv),patch.dict(os.environ,env,clear=True), \
                 patch("computer_engine.runtime.x11_display_preflight.preflight_x11_displays",new_callable=AsyncMock,return_value=(self.choice,)), \
                 patch("desktop.qa.native_official_companion_text._image",return_value=True), \
                 patch("desktop.qa.native_official_companion_text._check_web_assets"), \
                 patch("desktop.qa.native_official_companion_text._prepare_native",return_value=object()), \
                 patch("desktop.qa.native_official_companion_text.Assistant"), \
                 patch("desktop.qa.native_official_companion_text.subprocess.run"), \
                 patch("desktop.qa.native_official_companion_text.subprocess.Popen",side_effect=OSError("synthetic no actual launch")) as launch,redirect_stderr(StringIO()):
                self.assertEqual(main(native_first_owner_factory=lambda *_:None,native_x11_selection=cfg),2)
                self.assertEqual(launch.call_args.args[0],["/synthetic.AppImage","--ozone-platform="+flag])
                self.assertEqual(list(self.runtime.iterdir()),[])
    def test_trusted_cli_only_forwards_explicit_verified_x11_config(self):
        cfg=self.config
        argv=[self.argv[0],"--native-brain-python",str(cfg.python),"--native-brain-python-sha256",cfg.python_sha256,
              "--native-owner-executable",str(cfg.native),"--native-owner-executable-sha256",cfg.native_sha256,
              "--native-engine-home",str(cfg.runtime_home),"--native-brain-port",str(cfg.port),
              "--native-official-workspace-id",cfg.workspace_id,"--native-official-workspace-path",cfg.workspace_path,
              "--native-official-agent-preset",cfg.agent_preset,"--native-display",str(cfg.display),
              "--native-display-signature",cfg.target_signature,"--native-x11-preview",*self.argv[1:]]
        with patch.object(sys,"argv",argv),patch.dict(os.environ,self.env,clear=True), \
             patch("computer_engine.runtime.x11_display_preflight.preflight_x11_displays",new_callable=AsyncMock,return_value=(self.choice,)), \
             patch("desktop.qa.native_official_companion_text.main",return_value=0) as companion:
            self.assertEqual(native_direct_entry.main(),0)
            selected=companion.call_args.kwargs["native_x11_selection"]
            self.assertEqual(selected.target_signature,self.choice.target_signature)
            self.assertEqual(selected.display,self.choice.id)
            self.assertNotIn("native_startup_metrics",companion.call_args.kwargs)
        with patch.object(sys,"argv",[*argv,"--local-aggregate-timings"]),patch.dict(os.environ,self.env,clear=True), \
             patch("computer_engine.runtime.x11_display_preflight.preflight_x11_displays",new_callable=AsyncMock,return_value=(self.choice,)), \
             patch("desktop.qa.native_official_companion_text.main",return_value=0) as companion:
            self.assertEqual(native_direct_entry.main(),0)
            m=companion.call_args.kwargs["native_startup_metrics"].snapshot()
            self.assertEqual(m["counts"]["configVerified"],1)
            self.assertEqual(m["durations"]["directConfigValidation"]["n"],1)
            self.assertEqual(m["counts"]["officialSpawned"],0)
        argv.remove("--native-display-signature");argv.remove(cfg.target_signature)
        with patch.object(sys,"argv",argv),patch.dict(os.environ,self.env,clear=True), \
             patch("desktop.qa.native_official_companion_text.main") as companion,redirect_stderr(StringIO()):
            self.assertEqual(native_direct_entry.main(),2);companion.assert_not_called()
