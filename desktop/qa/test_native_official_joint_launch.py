"""Actual joint launcher offline/ready preflight; no official App/GUI or device."""
from contextlib import ExitStack,redirect_stdout,redirect_stderr
from hashlib import sha512
from io import StringIO
import json,sys,time,unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from desktop.assistant.official_desktop_link import OfficialDesktopLink,_mac,_json
from desktop.qa import native_official_joint_launch as joint
from desktop.qa import native_official_companion_text as p7

class JointLaunchTest(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(TemporaryDirectory())).resolve()
        self.image=self.root/"fiction.AppImage";self.image.write_bytes(b"fiction");self.image.chmod(0o700)
        self.enterContext(patch.object(p7,"SIZE",7))
        self.enterContext(patch.object(p7,"SHA",sha512(b"fiction").hexdigest()))
    def invoke(self,argv):
        out,err=StringIO(),StringIO()
        with ExitStack() as stack:
            stack.enter_context(patch.object(sys,"argv",["launcher",*argv]))
            for name in ("subprocess.Popen","capture_desktop_profile","private_roots","make_server","serve_native","OfficialDesktopLink"):
                stack.enter_context(patch("desktop.qa.native_official_joint_launch."+name,side_effect=AssertionError("offline side effect")))
            stack.enter_context(redirect_stdout(out));stack.enter_context(redirect_stderr(err))
            status=joint.main()
        return status,out.getvalue(),err.getvalue()
    def test_actual_offline_verify_and_no_unapproved_real_launch(self):
        args=["--appimage",str(self.image)]
        code,out,err=self.invoke([*args,"--verify-joint-assets"])
        self.assertEqual((code,err),(0,""));self.assertIn("不证明官插件",out)
        for extra in (["--official-dsh-home",str(self.root)],["--orb-input-region","gdk"],["--existing-official-app-normally-exited"]):
            code,out,err=self.invoke([*args,"--verify-joint-assets",*extra])
            self.assertEqual((code,out),(2,""));self.assertIn("未启动",err)
        code,out,err=self.invoke([*args,"--confirmed-joint-text-then-voice"])
        self.assertEqual((code,out),(2,""));self.assertIn("已正常退出",err)
    def test_actual_signed_joint_ready_bound_to_exact_epoch_both_roots_and_deadline(self):
        textroot=self.root/("kouwen-dsh-"+"1"*32);textroot.mkdir(mode=0o700)
        voiceroot=self.root/("kouwen-dsh-"+"2"*32);voiceroot.mkdir(mode=0o700)
        link=OfficialDesktopLink(textroot,"a"*64,object(),fixture=True)
        epoch="3"*32;deadline=int(time.time()*1000)+30000
        expected={"kind":"kouwen-joint-ready-v1","epoch":epoch,"textPair":textroot.name,"voicePair":voiceroot.name,"deadline":deadline}
        p=textroot/"joint-ready.json";p.write_bytes(_json(dict(expected,proof=_mac(link.secret,list(expected.values())))));p.chmod(0o600)
        self.assertTrue(joint.ready(link,epoch,voiceroot,deadline,timeout=.2))
        self.assertFalse(joint.ready(link,"4"*32,voiceroot,deadline,timeout=.2))
        self.assertFalse(joint.ready(link,epoch,voiceroot,deadline+1,timeout=.2))
        p.chmod(0o644);self.assertFalse(joint.ready(link,epoch,voiceroot,deadline,timeout=.2))
        p.chmod(0o600);link.reset()
        self.assertFalse(joint.ready(link,epoch,voiceroot,deadline,timeout=.2))

if __name__=="__main__":unittest.main()
