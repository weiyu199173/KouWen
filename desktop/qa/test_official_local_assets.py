"""The actual P7 launcher checks local assets without a task or installation.

A tiny executable with a test-local digest substitutes for the 411 MB
official AppImage; the checked Three archive is the actual pinned artifact.
No live official runtime, profile, model, device, GUI or network.
"""
from contextlib import ExitStack, redirect_stdout, redirect_stderr
from hashlib import sha512
from io import StringIO
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from desktop.qa import native_official_companion_text as launcher
from desktop.pet import three_renderer


class OfficialAssetCheck(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.image=self.root/"fiction.AppImage"
        self.contents=b"fictional executable bytes; never executed"
        self.image.write_bytes(self.contents)
        self.image.chmod(0o700)
        self.enterContext(patch.object(launcher,"SIZE",len(self.contents)))
        self.enterContext(patch.object(launcher,"SHA",sha512(self.contents).hexdigest()))

    def offline(self, args):
        out,err=StringIO(),StringIO()
        with ExitStack() as stack:
            stack.enter_context(patch("sys.argv",["launcher",*args]))
            for name in ("subprocess.Popen","subprocess.run","_prepare_native","capture_desktop_profile","Assistant","OfficialDesktopLink",
                         "make_server","serve_native","tempfile.TemporaryDirectory","secrets.token_hex"):
                stack.enter_context(patch("desktop.qa.native_official_companion_text."+name,side_effect=AssertionError("offline check attempted "+name)))
            stack.enter_context(patch.object(Path,"mkdir",side_effect=AssertionError("offline check attempted directory creation")))
            stack.enter_context(redirect_stdout(out));stack.enter_context(redirect_stderr(err))
            result=launcher.main()
        self.assertNotIn(str(self.root),out.getvalue()+err.getvalue())
        self.assertFalse((self.root/"kouwen").exists())
        return result,out.getvalue(),err.getvalue()

    def base(self):
        return ["--verify-local-assets","--appimage",str(self.image)]

    def test_actual_offline_original_webp_and_explicit_failure_messages(self):
        status,out,err=self.offline(self.base())
        self.assertEqual((status,err),(0,""))
        self.assertIn("本地资产核验通过",out);self.assertIn("原 WebP",out)
        self.assertIn("尚未验证插件安装",out);self.assertIn("未启动应用或任务",out)
        self.assertIn("desktop/qa/README.md",out)
        with patch("desktop.host.WEB",self.root):
            status,out,err=self.offline(self.base())
        self.assertEqual((status,out),(2,""));self.assertIn("界面资源缺少",err)
        self.image.chmod(0o600)
        status,out,err=self.offline(self.base())
        self.assertEqual((status,out),(2,""));self.assertIn("尚不可执行",err)
        self.image.chmod(0o700);self.image.write_bytes(b"x"*len(self.contents))
        status,out,err=self.offline(self.base())
        self.assertEqual((status,out),(2,""));self.assertIn("SHA512",err)
        self.image.unlink()
        status,out,err=self.offline(self.base())
        self.assertEqual((status,out),(2,""));self.assertIn("不存在",err)

    def test_check_only_refuses_launch_profile_task_and_mixed_visual_options(self):
        for opt in (["--official-dsh-home",str(self.root/"not-a-profile")],
                    ["--submit-once"],["--existing-official-app-normally-exited"],
                    ["--orb-quality","high"],["--three-archive","/nonexistent"],
                    ["--orb-renderer","three"]):
            with self.subTest(opt=opt[0]),patch.object(launcher,"_image_issue",side_effect=AssertionError("invalid options reached asset read")):
                status,out,err=self.offline(self.base()+opt)
                self.assertEqual((status,out),(2,""));self.assertIn("未启动",err)
        # Real pairing still needs all original explicit launch declarations.
        with patch.object(launcher,"_image_issue",side_effect=AssertionError("missing real launch scope reached asset read")):
            status,out,err=self.offline(["--confirmed-one-official-text-preview","--appimage",str(self.image)])
        self.assertEqual((status,out),(2,""));self.assertIn("--official-dsh-home",err)

    def test_explicit_alpha2_offline_lock_and_no_pairing(self):
        option=["--official-desktop-version",launcher.CANDIDATE_OFFICIAL_VERSION]
        # The original alpha.1 fixture digest must not pass the alpha.2 lock,
        # even though the original default verifier still accepts it.
        status,out,err=self.offline(self.base()+option)
        self.assertEqual((status,out),(2,""));self.assertIn("0.4.0-alpha.2",err)
        with patch.object(launcher,"ALPHA2_SIZE",len(self.contents)),patch.object(
                launcher,"ALPHA2_SHA",sha512(self.contents).hexdigest()):
            code,out,err=self.offline(self.base()+option)
            self.assertEqual((code,err),(0,""))
            self.assertIn("0.4.0-alpha.2",out);self.assertIn("配对仍关闭",out)
        # Closed even before a supplied live profile/path or tool is inspected.
        for mode in ("--confirmed-one-official-text-preview","--confirmed-one-official-voice-preview"):
            with patch.object(launcher,"_image_issue",side_effect=AssertionError("candidate pairing reached assets")):
                code,out,err=self.offline([mode,"--appimage",str(self.image),*option])
            self.assertEqual((code,out),(2,""));self.assertIn("尚未批准实际配对",err)
        code,out,err=self.offline(self.base())
        self.assertEqual((code,err),(0,""));self.assertIn("0.4.0-alpha.1",out)

    def test_rc1_explicit_asset_lock_keeps_older_artifacts_separate(self):
        option=["--official-desktop-version",launcher.RC1_OFFICIAL_VERSION]
        status,out,err=self.offline(self.base()+option)
        self.assertEqual((status,out),(2,""));self.assertIn("0.4.0-rc.1",err)
        with patch.object(launcher,"RC1_SIZE",len(self.contents)),patch.object(
                launcher,"RC1_SHA",sha512(self.contents).hexdigest()):
            code,out,err=self.offline(self.base()+option)
            self.assertEqual((code,err),(0,""))
            self.assertIn("0.4.0-rc.1",out);self.assertIn("仅完成官方原始资产核验",out)
            self.assertIsNone(launcher._image_issue(self.image,launcher.RC1_OFFICIAL_VERSION))
            self.assertEqual(launcher._image_issue(self.image,launcher.CANDIDATE_OFFICIAL_VERSION),"version")

    @unittest.skipUnless(sys.platform=="linux","The actual paired preview is Linux only")
    def test_actual_paired_launch_reports_existing_admission_blockers_without_starting(self):
        # Same actual CLI entry and prior asset gate; only fictional local
        # directories. The two host preparations are isolated failure
        # substitutes, never a genuine GUI, provider or namespace launch.
        profile=self.root/"configured-profile";profile.mkdir()
        runtime=self.root/"runtime";runtime.mkdir(mode=0o700)
        data=self.root/"data"
        work=data/"kouwen"/"desktop-text-workspace"
        old=work/"preserve.txt"
        env={"HOME":str(self.root),"XDG_DATA_HOME":str(data),
             "XDG_RUNTIME_DIR":str(runtime),"WAYLAND_DISPLAY":"fictional-display"}
        args=["--confirmed-one-official-text-preview","--appimage",str(self.image),
              "--official-dsh-home",str(profile),"--existing-official-app-normally-exited"]

        def refused(argv,environment,hint,*,namespace=None,native=None):
            out,err=StringIO(),StringIO()
            forbidden=AssertionError("preparation crossed the tested gate")
            with ExitStack() as stack:
                stack.enter_context(patch("sys.argv",["launcher",*argv]))
                stack.enter_context(patch.dict(os.environ,environment,clear=True))
                run=stack.enter_context(patch.object(launcher.subprocess,"run",side_effect=namespace if namespace is not None else forbidden))
                prep=stack.enter_context(patch.object(launcher,"_prepare_native",side_effect=native if native is not None else forbidden))
                for name in ("subprocess.Popen","capture_desktop_profile","Assistant","OfficialDesktopLink","make_server","serve_native"):
                    stack.enter_context(patch("desktop.qa.native_official_companion_text."+name,
                        side_effect=AssertionError("refused launch reached "+name)))
                stack.enter_context(redirect_stdout(out));stack.enter_context(redirect_stderr(err))
                self.assertEqual(launcher.main(),2)
            self.assertEqual(out.getvalue(),"")
            self.assertIn(hint,err.getvalue())
            self.assertIn("未启动官方应用或本次任务",err.getvalue())
            self.assertNotIn(str(self.root),err.getvalue())
            self.assertNotIn("fictional private error",err.getvalue())
            self.assertEqual(list(runtime.glob("kouwen-dsh-*")),[])
            return run.call_count,prep.call_count

        bad_profile=list(args);bad_profile[bad_profile.index(str(profile))]=str(self.root/"absent-profile")
        with self.subTest(gate="profile"):
            self.assertEqual(refused(bad_profile,env,"同一个已配置的官方目录"),(0,0))
        with self.subTest(gate="runtime"):
            self.assertEqual(refused(args,{**env,"XDG_RUNTIME_DIR":str(self.root/"absent-runtime")},"XDG_RUNTIME_DIR"),(0,0))
        with self.subTest(gate="display"):
            self.assertEqual(refused(args,{**env,"WAYLAND_DISPLAY":""},"Wayland"),(0,0))
        work.mkdir(parents=True,mode=0o700);old.write_text("fictional preserve")
        with self.subTest(gate="workspace"):
            self.assertEqual(refused(args,env,"专用空工作区"),(0,0))
        self.assertEqual(old.read_text(),"fictional preserve")
        old.unlink() # only this fictional test file
        # Actual creation failure at the same gate, not a new auto-cleanup.
        wrong_data=self.root/"not-a-directory";wrong_data.write_text("fictional preserve")
        with self.subTest(gate="workspace-create"):
            self.assertEqual(refused(args,{**env,"XDG_DATA_HOME":str(wrong_data)},"专用空工作区"),(0,0))
        self.assertEqual(wrong_data.read_text(),"fictional preserve")
        original_mkdir=Path.mkdir
        def deny_new_pair(path,*a,**kw):
            if path.parent==runtime and path.name.startswith("kouwen-dsh-"):
                raise PermissionError("fictional private error")
            return original_mkdir(path,*a,**kw)
        with self.subTest(gate="pair-create"),patch.object(Path,"mkdir",deny_new_pair):
            self.assertEqual(refused(args,env,"私有配对目录"),(0,0))
        with self.subTest(gate="namespace"):
            self.assertEqual(refused(args,env,"用户命名空间",
                namespace=subprocess.CalledProcessError(1,["fictional private error"])),(1,0))
        with self.subTest(gate="native"):
            self.assertEqual(refused(args,env,"原生浮球依赖",
                namespace=lambda *a,**k:None,native=RuntimeError("fictional private error")),(1,1))

    def test_artifact_check_refuses_noncanonical_and_nonregular_before_read(self):
        sym=self.root/"alias";sym.symlink_to(self.image)
        fifo=self.root/"pipe";os.mkfifo(fifo)
        with patch.object(launcher.os,"open",side_effect=AssertionError("invalid path opened")):
            for path in (Path("relative"),self.root,sym,fifo):
                with self.subTest(path=path.name):
                    self.assertEqual(launcher._image_issue(path),"path")
        self.assertEqual(launcher._image_issue(self.image),None)

    @unittest.skipUnless(os.environ.get("KOUWEN_THREE_QA_ARCHIVE"),"Official local archive not supplied")
    def test_actual_locked_three_asset_check_high_balanced_and_empty_resource(self):
        archive=Path(os.environ["KOUWEN_THREE_QA_ARCHIVE"])
        args=self.base()+["--orb-renderer","three","--three-archive",str(archive)]
        for extra,hint in (([],"Three 平衡"),(["--orb-quality","high"],"Three 高画质")):
            code,out,err=self.offline(args+extra)
            self.assertEqual((code,err),(0,""));self.assertIn(hint,out)
            self.assertIn("尚未验证插件安装",out)
        corrupted=self.root/"bad.tgz";corrupted.write_bytes(b"not the official archive")
        code,out,err=self.offline(self.base()+["--orb-renderer","three","--three-archive",str(corrupted)])
        self.assertEqual((code,out),(2,""));self.assertIn("r180",err)
        # Same exact prepare function used by the real launcher: an empty
        # additional local renderer script must not be counted as complete.
        original_read=Path.read_bytes
        def read_bytes(path):
            if path==three_renderer.WEB/"three-orb-preview.mjs":return b""
            return original_read(path)
        with patch.object(Path,"read_bytes",read_bytes):
            code,out,err=self.offline(args+["--orb-quality","high"])
        self.assertEqual((code,out),(2,""));self.assertIn("渲染资源",err)

    def test_real_module_cli_missing_asset_needs_no_desktop_or_profile(self):
        # Actual user entry through Python -m, not a duplicate checker.
        env={"PATH":os.environ.get("PATH","/usr/bin:/bin"),"HOME":str(self.root/"nonexistent-home"),
             "PYTHONDONTWRITEBYTECODE":"1"}
        args=[sys.executable,"-B","-m","desktop.qa.native_official_companion_text","--verify-local-assets",
            "--appimage",str(self.root/"missing.AppImage")]
        done=subprocess.run(args,env=env,capture_output=True,text=True,timeout=8)
        self.assertEqual(done.returncode,2);self.assertEqual(done.stdout,"")
        self.assertIn("AppImage 不存在",done.stderr);self.assertNotIn(str(self.root),done.stderr)
        self.assertFalse((self.root/"nonexistent-home").exists())


if __name__=="__main__":unittest.main()
