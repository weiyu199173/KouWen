"""Actual fixed startup-journal parser and explicit own launch opt-in."""
from contextlib import redirect_stdout,redirect_stderr
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import json,os,unittest
from unittest.mock import patch
from desktop.qa import official_startup_status as status
from desktop.qa import native_official_companion_text as launcher

class StartupJournalTest(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(TemporaryDirectory())).resolve()
        self.journal=status.create_journal(self.root,"a"*32)
        self.file=self.journal/"1234567890123-aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa.jsonl"
        self.pid=42
        self.enterContext(patch.object(status,"_writer_current",side_effect=lambda p,l:p==self.pid and l==self.pid))
    def rows(self,*events):
        lines=[]
        for i,event in enumerate(events):
            r=dict(schemaVersion=1,sequence=i,time="2026-12-26T09:00:00.000Z",pid=self.pid,version="0.4.0-alpha.1")
            r.update({"event":event} if isinstance(event,str) else event)
            lines.append(json.dumps(r,separators=(",",":")))
        self.file.write_text("\n".join(lines)+"\n");self.file.chmod(0o600)
    def test_fixed_stage_does_not_confuse_update_error_with_backend(self):
        self.assertEqual(status.startup_stage(self.journal,self.pid),"not_observed")
        self.rows("started",{"event":"state","phase":"error","errorCode":"ETIMEDOUT","failedOperation":"check"})
        self.assertEqual(status.startup_stage(self.journal,self.pid),"starting")
        self.rows("started","workspace-ready")
        self.assertEqual(status.startup_stage(self.journal,self.pid),"workspace_ready")
        self.rows("started","workspace-failed")
        self.assertEqual(status.startup_stage(self.journal,self.pid),"workspace_failed")
        self.rows("started","workspace-ready","quit-requested")
        self.assertEqual(status.startup_stage(self.journal,self.pid),"quit_requested")
    def test_foreign_writer_unknown_text_duplicate_incomplete_or_nonprivate_denied(self):
        self.rows("started","workspace-ready")
        self.assertEqual(status.startup_stage(self.journal,43),"unconfirmed")
        self.rows("started",{"event":"workspace-failed","message":"private example"})
        self.assertEqual(status.startup_stage(self.journal,self.pid),"unconfirmed")
        self.rows("started",{"event":"workspace-ready","sequence":9})
        self.assertEqual(status.startup_stage(self.journal,self.pid),"unconfirmed")
        self.rows("started");self.file.write_bytes(self.file.read_bytes()[:-1])
        self.assertEqual(status.startup_stage(self.journal,self.pid),"unconfirmed")
        self.rows("started");self.file.chmod(0o644)
        self.assertEqual(status.startup_stage(self.journal,self.pid),"unconfirmed")
        self.file.unlink();self.file.symlink_to(self.root/"fiction")
        self.assertEqual(status.startup_stage(self.journal,self.pid),"unconfirmed")
    def test_offline_argument_refused_before_assets_or_directory_creation(self):
        with patch("sys.argv",["launcher","--verify-local-assets","--appimage",str(self.root/"no"),"--official-startup-journal"]),\
             patch.object(launcher,"_image_issue",side_effect=AssertionError("offline must reject")),\
             redirect_stdout(StringIO()),redirect_stderr(StringIO()):
            self.assertEqual(launcher.main(),2)
    def test_actual_launcher_optional_fixed_status_no_voice_consent_or_app(self):
        # Explicit synthetic launcher boundaries: no App, provider, devices
        # or actual profile. The exact original CLI and optional private
        # journal path/reading/report are real.
        home=self.root/"profile";home.mkdir()
        runtime=self.root/"runtime";runtime.mkdir(mode=0o700)
        data=self.root/"data";data.mkdir()
        img=self.root/"fiction.AppImage"
        expected=["--appimage",str(img),"--official-dsh-home",str(home),
                  "--existing-official-app-normally-exited","--confirmed-one-official-voice-preview"]
        for opt in (False,True):
            out=StringIO()
            env={"HOME":str(self.root),"XDG_RUNTIME_DIR":str(runtime),"XDG_DATA_HOME":str(data),"WAYLAND_DISPLAY":"fictional"}
            def launch(args,*,env,**kw):
                key="DSH_DESKTOP_UPDATE_JOURNAL_DIR";self.assertEqual(key in env,opt)
                if opt:
                    # The official fixed schema, deliberately synthetic.
                    p=Path(env[key]);self.assertEqual(p.parent,runtime)
                    (p/self.file.name).write_text(json.dumps(dict(schemaVersion=1,sequence=0,time="2026-12-26T09:00:00.000Z",pid=self.pid,version="0.4.0-alpha.1",event="started"))+"\n")
                    (p/self.file.name).chmod(0o600)
                self.assertNotIn("DSH_DESKTOP_DIAGNOSTIC_FILE",env)
                return SimpleNamespace(pid=self.pid)
            with patch("sys.argv",["launcher",*expected,* (["--official-startup-journal"] if opt else [])]),\
                 patch.dict(os.environ,env,clear=True),patch.object(launcher,"_image_issue",return_value=None),\
                 patch.object(launcher,"_check_web_assets"),patch.object(launcher,"_prepare_paired_native",return_value=object()),\
                 patch.object(launcher.subprocess,"run"),patch.object(launcher.subprocess,"Popen",side_effect=launch),\
                 patch.object(launcher,"capture_desktop_profile",return_value=None),\
                 patch.object(launcher.OfficialDesktopLink,"wait_voice_provider",return_value=None),\
                 redirect_stdout(out),redirect_stderr(StringIO()):
                self.assertEqual(launcher.main(),2)
            result=json.loads(out.getvalue())
            self.assertIsNone(result["officialVoiceProviderReady"]);self.assertEqual(result["realProvider"],0)
            self.assertEqual("officialStartupStage" in result,opt)
            if opt:self.assertEqual(result["officialStartupStage"],"starting")

if __name__=="__main__":unittest.main()
