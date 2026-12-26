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
