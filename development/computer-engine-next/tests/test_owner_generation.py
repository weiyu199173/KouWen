import asyncio,hashlib,os,sys,unittest
from pathlib import Path
from unittest.mock import patch
from computer_engine.runtime.owner_generation import OwnerGeneration, BrainStartupExited, _platform_profiles

BRAIN=r'''
import os,sys,time
assert len(os.environ['FREEFALL_OWNER_TOKEN'])==64
assert os.environ['FIXTURE_API_KEY']=='fake'
print('brain listening on '+os.environ['FREEFALL_OWNER_BRAIN']+' (provider=fixture decider=local)',flush=True)
time.sleep(30)
'''
NATIVE=r'''
import os,json,sys
assert len(os.environ['FREEFALL_OWNER_TOKEN'])==64
assert 'FIXTURE_API_KEY' not in os.environ
def read():return json.loads(sys.stdin.readline())
def write(t,**k):print(json.dumps(dict(type=t,**k)),flush=True)
o=read()
assert o['selection']['brain_url']==os.environ['FREEFALL_OWNER_BRAIN']
write('ready',session='fixture')
assert read()['event']['text']=='continue'
assert read()['kind']=='stop'
write('stopped')
'''
class Test(unittest.IsolatedAsyncioTestCase):
    def inputs(self):
        py=Path(sys.executable);native=py.resolve()
        with native.open('rb') as f:sha=hashlib.file_digest(f,'sha256').hexdigest()
        home=Path.cwd()
        desktop_env={'PATH':'/usr/bin','DISPLAY':':fixture','DSH_API_KEY':'omit','KOUWEN_LOCAL_PORTAL_REPORT_V1':'1'}
        if sys.platform=='win32':
            import tempfile
            temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
            profile=Path(temp.name)/'synthetic-profile';profile.mkdir()
            home=Path(temp.name)/'isolated-brain';home.mkdir()
            desktop_env['USERPROFILE']=str(profile)
            desktop_env['PATH']=os.environ.get('PATH','')
            if 'SYSTEMROOT' in os.environ:desktop_env['SYSTEMROOT']=os.environ['SYSTEMROOT']
        return dict(python=py,python_sha256=sha,native=native,native_sha256=sha,
            runtime_home=home,desktop_env=desktop_env,
            provider='fake:fixture',decider='local',provider_env={'FIXTURE_API_KEY':'fake'},
            port=28765,mode='guide')
    async def test_actual_children_share_token_and_close_owned_only(self):
        actual=asyncio.create_subprocess_exec;calls=[];children=[]
        async def spawn(*args,**kwargs):
            calls.append((args,kwargs['env'].copy()))
            child=await actual(sys.executable,'-I','-B','-c',BRAIN if len(calls)==1 else NATIVE,**kwargs)
            children.append(child);return child
        with patch('asyncio.create_subprocess_exec',new=spawn):
            owner=await OwnerGeneration.launch(**self.inputs())
        self.addAsyncCleanup(owner.close)
        b,n=calls
        self.assertIn('--host',b[0]);self.assertIn('127.0.0.1',b[0])
        self.assertIn('--provider=fake:fixture',b[0]);self.assertIn('--stt=off',b[0])
        self.assertEqual(b[1]['FREEFALL_OWNER_TOKEN'],n[1]['FREEFALL_OWNER_TOKEN'])
        self.assertNotIn('DSH_API_KEY',b[1]);self.assertNotIn('FIXTURE_API_KEY',n[1])
        self.assertNotIn('KOUWEN_LOCAL_PORTAL_REPORT_V1',n[1]);self.assertNotIn('KOUWEN_LOCAL_PORTAL_REPORT_V1',b[1])
        self.assertEqual((await owner.owner.poll())['type'],'ready')
        await owner.owner.send('input.text.append',{'text':'continue'})
        self.assertEqual(await owner.close(),0)
        self.assertEqual((await owner.owner.poll())['type'],'stopped')
        self.assertTrue(all(p.returncode is not None for p in children))
    async def test_direct_explicit_local_sink_enables_only_native_portal_report(self):
        from types import SimpleNamespace
        from computer_engine.runtime.direct_owner_bootstrap import DirectOwnerSelection
        from computer_engine.runtime.direct_first_provider import DirectFirstReceiver,KEY_SLOT,NAME
        if sys.platform!="linux":self.skipTest("Linux native environment fixture")
        config=self.inputs()
        # Synthetic clock witness for the environment test; no real native
        # approval, capture or model/service request is made.
        clock="linux-monotonic:"+"a"*64
        with patch("computer_engine.runtime.direct_owner_bootstrap.local_clock_ref",return_value=clock):
            selection=DirectOwnerSelection(7,clock)
        receiver=DirectFirstReceiver()
        config.update(provider=NAME,provider_env={KEY_SLOT:"synthetic"},mode="dry-run",
            direct_selection=selection,direct_activation_current=lambda:True,
            direct_review={"receiver":{"provider":receiver.provider,"provider_name":receiver.provider_name,
                    "endpoint":receiver.endpoint,"configuration":receiver.configuration,"owner_generation":7},
                "scope_revision":1,"screen":"none","input":"none","target_signature":None})
        actual=asyncio.create_subprocess_exec;calls=[]
        async def spawn(*args,**kwargs):
            calls.append(kwargs["env"].copy())
            # Real owned subprocess, not actual model/OS. No external endpoint.
            return await actual(sys.executable,"-I","-B","-c",BRAIN.replace("FIXTURE_API_KEY",KEY_SLOT).replace("'fake'","'synthetic'"),**kwargs)
        from computer_engine.runtime.native_owner_process import NativeOwnerProcess
        for enabled in (False,True):
            with patch("asyncio.create_subprocess_exec",new=spawn),patch.object(NativeOwnerProcess,"launch",return_value=SimpleNamespace(owner=SimpleNamespace(),process=None)) as launch:
                gen=await OwnerGeneration.launch(**config,local_timing_sink=(lambda _:None) if enabled else None)
                try:
                    env=launch.call_args.kwargs["owner_env"]
                    self.assertEqual(env.get("KOUWEN_LOCAL_PORTAL_REPORT_V1"),"1" if enabled else None)
                    self.assertNotIn("KOUWEN_LOCAL_PORTAL_REPORT_V1",calls[-1])
                    self.assertNotIn(KEY_SLOT,env)
                finally:
                    await OwnerGeneration._terminate_owned(gen.brain,timeout=2.)
                    await gen._stdout_task
    async def test_exact_private_trial_to_brain_only_and_invalid_mode_before_spawn(self):
        from computer_engine.runtime.scroll_trial import KEYBOARD_SCROLL_ONCE
        await self._exact_private_trial_to_brain(KEYBOARD_SCROLL_ONCE)

    async def test_new_voice_keyboard_trial_to_brain_only_and_invalid_mode_before_spawn(self):
        from computer_engine.runtime.scroll_trial import VOICE_KEYBOARD_SCROLL_ONCE
        await self._exact_private_trial_to_brain(VOICE_KEYBOARD_SCROLL_ONCE)

    async def _exact_private_trial_to_brain(self,trial):
        from types import SimpleNamespace
        from computer_engine.runtime.direct_owner_bootstrap import DirectOwnerSelection,TRIAL_SLOT
        from computer_engine.runtime.direct_first_provider import DirectFirstReceiver,KEY_SLOT,NAME
        from computer_engine.runtime.native_owner_process import NativeOwnerProcess
        if sys.platform!="linux":self.skipTest("Linux native environment fixture")
        config=self.inputs();clock="linux-monotonic:"+"a"*64
        with patch("computer_engine.runtime.direct_owner_bootstrap.local_clock_ref",return_value=clock):
            selection=DirectOwnerSelection(7,clock,c_trial=trial)
            with self.assertRaises(ValueError):DirectOwnerSelection(7,clock,c_trial="any-input")
        receiver=DirectFirstReceiver()
        review={"receiver":{"provider":receiver.provider,"provider_name":receiver.provider_name,
                  "endpoint":receiver.endpoint,"configuration":receiver.configuration,"owner_generation":7},
                "scope_revision":1,"screen":"selected-display","input":"selected-display","target_signature":"b"*64}
        config.update(provider=NAME,provider_env={KEY_SLOT:"synthetic"},mode="drive",
                      display=1,drive_selected=True,direct_selection=selection,
                      direct_activation_current=lambda:True,direct_review=review)
        with patch("asyncio.create_subprocess_exec") as spawn:
            for args in (
                dict(mode="guide",drive_selected=False,direct_review=dict(review,input="none")),
                dict(mode="dry-run",drive_selected=False,display=None,
                     direct_review=dict(review,screen="none",input="none",target_signature=None)),
            ):
                with self.assertRaises(ValueError):await OwnerGeneration.launch(**dict(config,**args))
            spawn.assert_not_called()
        actual=asyncio.create_subprocess_exec;calls=[]
        async def spawn(*args,**kwargs):
            calls.append(kwargs["env"].copy())
            return await actual(sys.executable,"-I","-B","-c",BRAIN.replace("FIXTURE_API_KEY",KEY_SLOT).replace("'fake'","'synthetic'"),**kwargs)
        with patch("asyncio.create_subprocess_exec",new=spawn),patch.object(NativeOwnerProcess,"launch",return_value=SimpleNamespace(owner=SimpleNamespace(),process=None)) as launch:
            gen=await OwnerGeneration.launch(**config)
            try:
                self.assertEqual(calls[0][TRIAL_SLOT],trial)
                self.assertNotIn(TRIAL_SLOT,launch.call_args.kwargs["owner_env"])
                self.assertNotIn(KEY_SLOT,launch.call_args.kwargs["owner_env"])
            finally:
                await OwnerGeneration._terminate_owned(gen.brain,timeout=2.)
                await gen._stdout_task

    async def test_failed_bind_never_launches_native(self):
        actual=asyncio.create_subprocess_exec;children=[]
        async def spawn(*args,**kwargs):
            child=await actual(sys.executable,'-I','-B','-c','raise SystemExit(2)',**kwargs)
            children.append(child);return child
        with patch('asyncio.create_subprocess_exec',new=spawn):
            with self.assertRaises(BrainStartupExited):
                await OwnerGeneration.launch(**self.inputs())
        self.assertEqual(len(children),1);self.assertEqual(children[0].returncode,2)
    async def test_reject_remote_and_nonprovider_env_before_spawn(self):
        data=self.inputs();data['provider_env']={'FREEFALL_ALLOW_REMOTE_WS':'1'}
        with self.assertRaises(ValueError):await OwnerGeneration.launch(**data)

class WindowsProfileFixture(unittest.TestCase):
    def test_explicit_native_profile_brain_home_are_isolated(self):
        import tempfile
        with tempfile.TemporaryDirectory() as root:
            base=Path(root); profile=base/'native-user'; profile.mkdir()
            runtime=base/'brain-runtime'; runtime.mkdir()
            n,b={},{}
            _platform_profiles(n,b,{'USERPROFILE':str(profile),'DSH_API_KEY':'omit'},runtime,windows=True)
            self.assertEqual(n,{'USERPROFILE':str(profile)})
            self.assertEqual(b,{'USERPROFILE':str(runtime)})
            self.assertEqual(list(profile.iterdir()),[])
            self.assertEqual(list(runtime.iterdir()),[])

    def test_missing_invalid_conflicting_profile_rejected_before_spawn(self):
        import tempfile
        with tempfile.TemporaryDirectory() as root:
            runtime=Path(root)
            for env in ({},{'USERPROFILE':'relative'},{'USERPROFILE':str(runtime/'missing')},{'USERPROFILE':str(runtime)}):
                with self.subTest(env=env),self.assertRaises(ValueError):
                    _platform_profiles({}, {}, env,runtime,windows=True)
            n,b={},{}
            _platform_profiles(n,b,{},runtime,windows=False)
            self.assertEqual((n,b),({},{}))
