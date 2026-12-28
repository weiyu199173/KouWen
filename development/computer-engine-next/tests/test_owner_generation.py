import asyncio,hashlib,os,sys,unittest
from pathlib import Path
from unittest.mock import patch
from computer_engine.runtime.owner_generation import OwnerGeneration, _platform_profiles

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
        desktop_env={'PATH':'/usr/bin','DISPLAY':':fixture','DSH_API_KEY':'omit'}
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
        self.assertEqual((await owner.owner.poll())['type'],'ready')
        await owner.owner.send('input.text.append',{'text':'continue'})
        self.assertEqual(await owner.close(),0)
        self.assertEqual((await owner.owner.poll())['type'],'stopped')
        self.assertTrue(all(p.returncode is not None for p in children))
    async def test_failed_bind_never_launches_native(self):
        actual=asyncio.create_subprocess_exec;children=[]
        async def spawn(*args,**kwargs):
            child=await actual(sys.executable,'-I','-B','-c','raise SystemExit(2)',**kwargs)
            children.append(child);return child
        with patch('asyncio.create_subprocess_exec',new=spawn):
            with self.assertRaisesRegex(RuntimeError,'before listening'):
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
