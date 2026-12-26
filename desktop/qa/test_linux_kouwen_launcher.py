"""Synthetic local files/commands only. No app launch or system policy edits."""
import json,os,subprocess,sys,tempfile,unittest
from pathlib import Path
from . import linux_kouwen_launcher as L

def formal():
    return ("--appimage","/verified/app.AppImage","--official-desktop-version","0.4.0-rc.1",
        "--official-dsh-home","/existing/dsh","--confirmed-ordinary","--existing-official-app-normally-exited",
        "--confirmed-independent-root","--existing-memory-state","/existing/notes.sqlite3",
        "--enable-computer-control","--original-freefall-source","/verified/a85","--original-freefall-deps","/verified/deps",
        "--desktop-worker","/verified/worker","--desktop-worker-sha256","a"*64,"--remember-desktop-permission",
        "--original-freefall-desktop-policy","portal-original",
        "--enable-ordinary-voice","--ordinary-preset","default")

class LinuxKouWenLauncher(unittest.TestCase):
    def test_actual_generated_wrapper_desktop_entry_no_new_command(self):
        with tempfile.TemporaryDirectory(prefix="kw launcher ") as d:
            home=Path(d)
            args=formal()
            specs=L.render(sys.executable,home,args,home)
            script=specs[0][1].decode();entry=specs[1][1].decode()
            self.assertIn("desktop.qa.native_official_companion_text --desktop-entry-launch",script)
            self.assertIn("--confirmed-ordinary --existing-official-app-normally-exited",script)
            self.assertIn("--remember-desktop-permission",script)
            self.assertIn("--original-freefall-desktop-policy portal-original",script)
            self.assertIn('Exec="'+str(specs[0][0])+'"',entry)
            self.assertEqual(specs[1][0].name,L.APP_ID+".desktop")
            self.assertNotIn("deepseek-harness-kouwen.desktop",entry)
            self.assertNotIn("sudo",script);self.assertNotIn("--no-sandbox",script)
            subprocess.run(["/bin/sh","-n"],input=script,text=True,check=True)
    def test_actual_generation_idempotent_never_overwrites_or_follows_symlink(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);checkout=root/"repo"
            (checkout/"desktop/qa").mkdir(parents=True)
            (checkout/"desktop/qa/native_official_companion_text.py").write_text("# synthetic fixed module\n")
            result=L.create_user_entry(sys.executable,checkout,formal(),home=root)
            self.assertEqual(result,{"launcher_ready":True,"desktop_entry_ready":True})
            wrapper,entry=L.paths(root);old=entry.read_bytes()
            self.assertEqual(wrapper.stat().st_mode&0o777,0o700)
            self.assertEqual(entry.stat().st_mode&0o777,0o644)
            L.create_user_entry(sys.executable,checkout,formal(),home=root)
            wrapper.write_text("different approved script")
            with self.assertRaises(FileExistsError):L.create_user_entry(sys.executable,checkout,formal(),home=root)
            self.assertEqual(wrapper.read_text(),"different approved script");self.assertEqual(entry.read_bytes(),old)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);other=root/"other";other.mkdir();home=root/"home";home.mkdir()
            (home/".local").symlink_to(other)
            with self.assertRaises(PermissionError):
                L.create_user_entry(sys.executable,Path(__file__).resolve().parents[2],formal(),home=home)
            self.assertEqual(list(other.iterdir()),[])
    def test_no_automatic_submit_one_time_recovery_or_legacy_entry(self):
        for extra in (("--submit-once",),("--confirmed-legacy-visual-release","a:1:b"),("--confirmed-one-official-voice-preview",),
                      ("--allow-manual-visual-key",),("--no-sandbox",)):
            with self.subTest(extra=extra), self.assertRaises(ValueError):L.render(sys.executable,"/checked",formal()+extra)
        with self.assertRaises(ValueError):
            L.render(sys.executable,"/checked",tuple(x for x in formal() if x!="--existing-official-app-normally-exited"))
    def test_full_screen_view_must_be_explicit_and_old_protected_view_remains(self):
        args=formal();i=args.index("--original-freefall-desktop-policy")
        self.assertEqual(L._parse_formal(args)[args[i]],"portal-original")
        self.assertEqual(L._parse_formal(args[:i+1]+("gnome-protected",)+args[i+2:])[args[i]],"gnome-protected")
        with self.assertRaises(ValueError):L._parse_formal(args[:i]+args[i+2:])
        with self.assertRaises(ValueError):L._parse_formal(args[:i+1]+("invented",)+args[i+2:])
        # Actual formal launcher's missing-scope refusal occurs before any
        # source inspection, user app, model, or physical device opens.
        proc=subprocess.run([sys.executable,"-B","-m",L.LAUNCH_MODULE,*args[:i],*args[i+2:]],capture_output=True,text=True,timeout=6)
        self.assertEqual(proc.returncode,2);self.assertIn("portal-original",proc.stdout+proc.stderr)

    def test_original_namespace_probe_has_strict_no_sandbox_fallback(self):
        calls=[]
        def run(args,**opts):
            calls.append((args,opts));raise subprocess.CalledProcessError(1,args)
        self.assertEqual(L.user_namespace_probe(run=run),"failed")
        self.assertEqual(calls[0][0],["unshare","-Ur","true"])
        self.assertEqual(calls[0][1]["timeout"],5)
        self.assertTrue(calls[0][1]["check"])
        self.assertEqual(L.user_namespace_probe(run=lambda *_a,**_k:None),"ready")
        def missing(*a,**kw):raise FileNotFoundError
        self.assertEqual(L.user_namespace_probe(run=missing),"missing")
        def timeout(*a,**kw):raise subprocess.TimeoutExpired(a,kw["timeout"])
        self.assertEqual(L.user_namespace_probe(run=timeout),"timeout")
    def test_ubuntu_app_specific_help_requires_actual_failure_and_real_scope(self):
        ubuntu=lambda p:'ID=ubuntu\n' if p=="/etc/os-release" else "1\n"
        other=lambda p:'ID=fedora\n' if p=="/etc/os-release" else "1\n"
        active=L.DesktopIdentity(True,True,True,False)
        good=L.namespace_failure_message("failed",read=ubuntu,identity=lambda:active)
        self.assertIn("应用专属配置",good);self.assertIn(L.UBUNTU_GUIDE,good)
        for result in (
            L.namespace_failure_message("missing",read=ubuntu,identity=lambda:active),
            L.namespace_failure_message("timeout",read=ubuntu,identity=lambda:active),
            L.namespace_failure_message("failed",read=other,identity=lambda:active),
            L.namespace_failure_message("failed",read=ubuntu,identity=L.DesktopIdentity)):
            self.assertNotIn("应用专属配置",result)
        self.assertFalse(L._SCOPE.fullmatch("app-gnome-ai.freefall.app-1.scope"))
        self.assertFalse(L._SCOPE.fullmatch("app-gnome-deepseek-harness-kouwen-2.scope"))
        self.assertTrue(L._SCOPE.fullmatch("app-gnome-"+L.APP_ID+"-1234.scope"))
    def test_real_non_gui_check_outputs_only_fixed_bools(self):
        proc=subprocess.run([sys.executable,"-B","-m","desktop.qa.linux_kouwen_launcher","--check"],capture_output=True,text=True,timeout=10)
        self.assertIn(proc.returncode,(0,2))
        data=json.loads(proc.stdout)
        self.assertEqual(set(data),{"kouwen_app_scope","cgroup_match","desktop_entry","own_apparmor_profile"})
        self.assertTrue(all(type(v) is bool for v in data.values()))
