"""Original instant direct: actual paired Unix credential scope with a
fictional official provider; no actual device, real account, or API."""
import asyncio,os,signal,socket,subprocess,tempfile,threading,time,unittest
from pathlib import Path
from . import Assistant,delegation
from .official_ordinary_link import OfficialOrdinaryLink
from .official_root_model import OfficialRootModelLink
from .root_intent import RootIntent,RootProposal
from .freefall_provider_lease import OfficialFreefallProviderLink

class OriginalDirectProviderTest(unittest.TestCase):
    def test_exact_original_host_direct_and_ordinary_route(self):
        from desktop.assistant.test_independent_root_host import RootCapabilityHost
        from desktop.dsh_visual.gnome_live import SelectedWindowResult
        t=RootCapabilityHost('test_product_consent_is_not_os_sharing_but_can_be_revoked_explicitly')
        t.setUp()
        try:
            owner=t.h._independent_root;direct=[]
            owner.visual.uses_original_freefall=lambda:True
            def actual(app,task,stop,*,progress):
                w=owner.work;direct.append((task.goal,w.proposal.original_direct))
                self.assertTrue(delegation.current(t.app,task))
                return SelectedWindowResult(task.task_id,task.revision,"needs_user_verification",True,False,(),True,True)
            owner.visual.run=actual
            self.assertTrue(t.h.command(dict(kind="text",text="scroll down")));t.finish()
            self.assertEqual(direct,[("scroll down",("text",None))])
            self.assertEqual(t.m.inputs,[])
            t.command("请解释虚构普通问题",dict(kind="reply",message="虚构答复"))
            self.assertEqual(len(t.m.inputs),1);self.assertEqual(len(direct),1)
            self.assertEqual(t.h.detail,"虚构答复")
        finally:t.doCleanups()

    @unittest.skipUnless(os.environ.get("KOUWEN_FREEFALL_SOURCE"),"exact upstream source not supplied")
    def test_direct_private_peer_without_model_claim(self):
        from freefall.providers import get_provider
        from freefall.types import Message
        from freefall.providers._http import aclose_all
        with tempfile.TemporaryDirectory(prefix="kwfd-") as d:
            root=Path(d);s=None
            try:
                s=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM);s.bind(str(root/"probe.sock"))
            except OSError as e:
                if e.errno in (1,13,97):self.skipTest("physical AF_UNIX unavailable")
                raise
            finally:
                if s is not None:s.close()
            (root/"probe.sock").unlink()
            fixture=Path(__file__).resolve().parents[2]/"packages/dsh-ordinary/freefall-direct-provider-carrier-fixture.mjs"
            leader=subprocess.Popen(["bash","-c",'node "$1" "$2" & wait',"fixture",str(fixture),str(root)],start_new_session=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
            lease=None;app=None;task=None
            try:
                ordinary=OfficialOrdinaryLink(root,"a"*64,leader,fixture=True)
                model=OfficialRootModelLink(ordinary);link=OfficialFreefallProviderLink(model)
                until=time.monotonic()+5
                while not link.available() and time.monotonic()<until:time.sleep(.03)
                self.assertTrue(link.available())
                app=Assistant(root/"fictional.sqlite3")
                intent=RootIntent("b"*24,"scroll down",visual=True)
                proposal=RootProposal(intent,"visual",goal=intent.text,original_direct=("text",None))
                task=delegation.start(app,None,proposal.goal,source="text",can_tick=lambda *_:True)
                stop=threading.Event();lease=link.bind(app,task,(intent,proposal),stop,lambda:True)
                self.assertTrue(lease.current())
                config=lease.original_config(data_dir=root/"fixture-brain",decider="local")
                async def run():
                    p=get_provider(config.provider,config)
                    lines=[line async for line in p.stream([Message("user","fictional current input")])]
                    self.assertEqual(lines,["say fictional test\n","done\n"])
                    await aclose_all()
                asyncio.run(run())
                stop.set();lease.close()
                self.assertFalse(lease.current())
            finally:
                if lease is not None:lease.close()
                if app is not None and task is not None:delegation.revoke(app,task)
                try:os.killpg(leader.pid,signal.SIGTERM)
                except ProcessLookupError:pass
                try:leader.wait(timeout=3)
                except subprocess.TimeoutExpired:os.killpg(leader.pid,signal.SIGKILL);leader.wait()
                if leader.stderr is not None:leader.stderr.close()
