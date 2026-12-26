"""Actual joint launcher offline/ready preflight; no official App/GUI or device."""
from contextlib import ExitStack,redirect_stdout,redirect_stderr
from hashlib import sha512
from io import StringIO
import json,os,sqlite3,subprocess,sys,time,unittest
from pathlib import Path
from desktop.assistant import Assistant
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
    def test_explicit_existing_archive_offline_preflight_never_creates_or_switches(self):
        state=self.root/"chosen"/"state.sqlite3"
        args=["--appimage",str(self.image),"--verify-joint-assets","--existing-memory-state",str(state)]
        code,out,err=self.invoke(args)
        self.assertEqual(code,2);self.assertNotIn(str(state),err);self.assertFalse(state.parent.exists())
        Assistant(state) # explicitly newly initialised fictional archive only
        selected=joint.select_existing_memory(state)
        before=state.read_bytes()
        code,out,err=self.invoke(args)
        self.assertEqual((code,err),(0,""))
        self.assertEqual(json.loads(out.splitlines()[-1]),{"sharedMemoryProfileSelected":True,"officialMemoryOwnerReady":None})
        self.assertEqual(state.read_bytes(),before)
        expected=selected.official_environment()
        self.assertEqual(set(expected),{"DSH_KOUWEN_MEMORY_REPO","DSH_KOUWEN_MEMORY_PROFILE","DSH_KOUWEN_MEMORY_IDENTITY"})
        self.assertEqual(expected["DSH_KOUWEN_MEMORY_PROFILE"],str(state))
        self.assertEqual(expected["DSH_KOUWEN_MEMORY_IDENTITY"],f"{state.stat().st_dev}:{state.stat().st_ino}")
        self.assertEqual(Path(expected["DSH_KOUWEN_MEMORY_REPO"])/"desktop"/"assistant"/"official_memory.py",
                         Path(joint.__file__).resolve().parents[2]/"desktop"/"assistant"/"official_memory.py")
        with joint.joint_assistant(selected) as app:
            self.assertIs(app,selected.assistant);self.assertEqual(app.path,state)
        self.assertTrue(state.is_file())
        # No selection means no permanent state and no inherited default.
        with joint.joint_assistant(None) as temporary:
            temp=temporary.path
            self.assertNotEqual(temp,state);self.assertTrue(temp.exists())
        self.assertFalse(temp.exists());self.assertTrue(state.exists())
        # A same-name alias, unsafe permissions or replaced inode must not
        # switch the previously selected object to a different file.
        alias=self.root/"alias";alias.symlink_to(state.parent,target_is_directory=True)
        for bad in (Path("relative/state.sqlite3"),alias/"state.sqlite3"):
            with self.assertRaises((OSError,ValueError)):joint.select_existing_memory(bad)
        os.chmod(state,0o644)
        self.assertFalse(selected.current())
        with self.assertRaises(ValueError):selected.official_environment()
        os.chmod(state,0o600)
        other=Assistant(self.root/"other"/"state.sqlite3").path
        os.replace(other,state)
        self.assertFalse(selected.current())
        with self.assertRaises(ValueError):
            with joint.joint_assistant(selected):self.fail("replaced archive was accepted")

    def test_actual_two_host_lifetimes_and_existing_official_helper_share_one_archive(self):
        state=self.root/"selected"/"state.sqlite3"
        other=self.root/"unrelated"/"state.sqlite3"
        Assistant(state);Assistant(other)
        env={"PATH":"/usr/bin:/bin","LANG":"C.UTF-8"}
        repo=Path(joint.__file__).resolve().parents[2]
        script=r"""
from pathlib import Path
from tempfile import TemporaryDirectory
import json,sys
from desktop.qa.native_official_joint_launch import select_existing_memory,joint_assistant
from desktop.qa.native_official_joint import JointCompanionHost
from desktop.assistant.official_desktop_link import OfficialDesktopLink
from desktop.assistant import delegation
from desktop.qa.test_native_official_joint import JointListener,wait
from unittest.mock import patch
state=Path(sys.argv[1]);stage=sys.argv[2]
selected=select_existing_memory(state)
with TemporaryDirectory() as private, joint_assistant(selected) as app:
    pair=Path(private);proc=object();links=[]
    for n,secret,voice in (("1","a",False),("2","b",True)):
        p=pair/("kouwen-dsh-"+n*32);p.mkdir(mode=0o700)
        links.append(OfficialDesktopLink(p,secret*64,proc,fixture=True,voice_preview=voice))
    host=JointCompanionHost(app,text_link=links[0],voice_link=links[1],epoch="3"*32)
    try:
        assert host.assistant is app and app.path==state and host._dsh_task is None and host._local_reply is None
        assert host.phase=="idle" and host.snapshot()["officialJointPreview"]["voiceAvailable"] is False
        assert all(not link.used and link.model_posts==0 for link in links)
        if stage=="first":
            assert host.assistant.handle("记住：虚构的项目甲",allow_cloud=False)["kind"]=="memory"
            # Use the existing private signed synthetic peer with an EOF
            # after admission, not a fake successful result or real service.
            listener=JointListener(links[0],"session-"+"4"*32,"unknown")
            with patch("desktop.assistant.official_desktop_link.socket.socket",return_value=listener),patch.object(
                links[0],"_same_peer",side_effect=lambda p:p is listener.peer and not p.closed.is_set()):
                assert host.command({"kind":"text","text":"虚构的未确认任务"})
                assert wait(lambda:host._local_reply is None and host.phase=="error",5)
            with host.lock:
                old=host._dsh_task
                assert old is not None and host._dsh_completed is None and links[0].model_posts==0
            # Original Stop's unknown local revocation is not retried on
            # shutting down and does not become a new task in process two.
            with patch.object(delegation,"revoke",return_value=False) as revoked:
                assert not host.command({"kind":"dsh_stop","taskId":old.task_id,"revision":old.revision})
                assert host._dsh_unknown_stop is old
                host.begin_shutdown()
                assert revoked.call_count==1
        elif stage=="second":
            assert host.assistant.query(query="虚构的项目乙",reveal=True)["fact"]["text"]=="虚构的项目乙"
            assert host.assistant.query(query="虚构的项目甲")["matches"]==0
        else: raise ValueError()
        print(json.dumps({"sameArchive":True,"freshTask":True,"noProvider":True,"stage":stage}))
    finally:host.begin_shutdown()
"""
        def child(stage):
            run=subprocess.run([sys.executable,"-B","-E","-s","-c",script,str(state),stage],
                cwd=repo,env=env,capture_output=True,text=True,timeout=15)
            self.assertEqual(run.returncode,0,run.stderr)
            self.assertEqual(json.loads(run.stdout),{"sameArchive":True,"freshTask":True,"noProvider":True,"stage":stage})
        selected=joint.select_existing_memory(state)
        ident=[str(x) for x in selected.identity]
        def official(**op):
            run=subprocess.run([sys.executable,"-B","-E","-s","-m","desktop.assistant.official_memory"],
                cwd=repo,env=env,input=json.dumps(dict(profile=str(state),identity=ident,**op)),capture_output=True,text=True,timeout=10)
            self.assertEqual(run.returncode,0,run.stderr)
            return json.loads(run.stdout)
        first_identity=selected.identity
        child("first")
        read=official(op="find",query="虚构的项目甲",reveal=True)
        self.assertEqual(read["fact"]["text"],"虚构的项目甲")
        self.assertEqual(official(op="correct",id=read["ids"][0],body="虚构的项目乙",stamp=read["stamp"])["status"],"saved")
        child("second")
        read=official(op="find",query="虚构的项目乙",reveal=False)
        self.assertEqual(read["matches"],1)
        self.assertEqual(official(op="forget",id=read["ids"][0],stamp=read["stamp"])["status"],"deleted")
        self.assertEqual(official(op="find",query="虚构的项目乙",reveal=False)["matches"],0)
        self.assertEqual(joint.select_existing_memory(state).identity,first_identity)
        self.assertEqual(joint.select_existing_memory(other).assistant.query(query="虚构的项目")["matches"],0)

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
