"""Actual original native pair and official root model grant, local Unix socket
and unchanged a85 provider. All official credentials/stream are fictional.
"""
import asyncio,os,signal,socket,subprocess,tempfile,threading,time,unittest
from pathlib import Path
from . import Assistant,delegation
from .official_ordinary_link import OfficialOrdinaryLink
from .official_root_model import OfficialRootModelLink
from .root_intent import RootIntent
from .freefall_provider_lease import OfficialFreefallProviderLink

class OriginalFreefallProviderLeaseTest(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("KOUWEN_FREEFALL_SOURCE"),"exact upstream source not supplied")
    def test_actual_native_peer_one_original_task_and_pinned_provider_stream(self):
        from freefall.providers import get_provider
        from freefall.types import Message
        from freefall.providers._http import aclose_all
        with tempfile.TemporaryDirectory(prefix="kwfp-") as d:
            root=Path(d)
            # Check the local fixture substrate before starting unrelated
            # work; an unavailable AF_UNIX is not a software pass.
            s=None
            try:
                s=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
                s.bind(str(root/"probe.sock"))
            except OSError as e:
                if e.errno in (1,13,97):self.skipTest("physical AF_UNIX unavailable")
                raise
            finally:
                if s is not None:s.close()
            (root/"probe.sock").unlink()
            base=Path(__file__).resolve().parents[2]
            fixture=base/"packages/dsh-ordinary/freefall-provider-carrier-fixture.mjs"
            leader=subprocess.Popen(["bash","-c",'node "$1" "$2" & wait',"fixture",str(fixture),str(root)],start_new_session=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
            lease=None;app=None;task=None
            try:
                ordinary=OfficialOrdinaryLink(root,"a"*64,leader,fixture=True)
                model=OfficialRootModelLink(ordinary)
                link=OfficialFreefallProviderLink(model)
                until=time.monotonic()+5
                while not link.available() and time.monotonic()<until:time.sleep(.03)
                self.assertTrue(link.available())
                app=Assistant(root/"private-fixture.sqlite3")
                intent=RootIntent("b"*24,"fictional original user request",visual=True)
                answer=model.run(intent,lambda:True)
                self.assertEqual(answer["status"],"completed")
                proposal=intent.parse(answer["text"]);self.assertEqual(proposal.kind,"visual")
                task=delegation.start(app,None,proposal.goal,can_tick=lambda *_:True)
                stop=threading.Event()
                lease=link.bind(app,task,(intent,proposal),stop,lambda:True)
                self.assertTrue(lease.current())
                config=lease.original_config(data_dir=root/"fixture-brain",decider="local")
                self.assertEqual(config.provider,"deepseek:deepseek-flash")
                self.assertEqual(config.api_key("deepseek"),lease.bearer)
                self.assertNotEqual(config.api_key("deepseek"),"fictional-provider-secret")
                created={"brain":"freefall/0.2","session":"fictional","provider":"deepseek:deepseek-flash","decider":"local","stt":"off","screen_local":True}
                self.assertTrue(lease.recipient_current(created,lambda:True))
                self.assertFalse(lease.recipient_current({**created,"provider":"unapproved"},lambda:True))
                self.assertFalse(lease.recipient_current({**created,"missing_key_env":"fixture"},lambda:True))
                env=lease._env_name
                async def run():
                    p=get_provider(config.provider,config)
                    lines=[line async for line in p.stream([Message("user","fictional current input")])]
                    self.assertEqual(lines,["say fictional test\n","done\n"])
                    self.assertEqual(p.coordinate_space,"norm1000")
                    await aclose_all()
                asyncio.run(run())
                stop.set()
                until=time.monotonic()+2
                while lease.current() and time.monotonic()<until:time.sleep(.02)
                self.assertFalse(lease.current())
                lease.close();self.assertNotIn(env,os.environ)
                # Closing once consumes the exact original candidate. A
                # later scope must have its own genuine new user proposal.
                with self.assertRaises((ValueError,RuntimeError,PermissionError,OSError)):
                    link.bind(app,task,(intent,proposal),threading.Event(),lambda:True)
            finally:
                if lease is not None:lease.close()
                if app is not None and task is not None:delegation.revoke(app,task)
                try:os.killpg(leader.pid,signal.SIGTERM)
                except ProcessLookupError:pass
                try:leader.wait(timeout=3)
                except subprocess.TimeoutExpired:os.killpg(leader.pid,signal.SIGKILL);leader.wait()
                if leader.stderr is not None:leader.stderr.close()

class FixedLeaseFailure(unittest.TestCase):
    def test_exact_only_no_exception_detail(self):
        from .freefall_provider_lease import freefall_provider_failure_reason as reason
        self.assertEqual(reason(RuntimeError("Freefall official peer not verified")),"provider_peer_unconfirmed")
        self.assertEqual(reason(RuntimeError("Freefall scope binding not verified")),"provider_claim_unconfirmed")
        self.assertEqual(reason(PermissionError("Freefall local recipient not verified")),"provider_authorization_unconfirmed")
        self.assertEqual(reason(RuntimeError("Freefall scope retired")),"provider_scope_retired")
        self.assertEqual(reason(OSError("private path must not escape")),"provider_socket_unconfirmed")
        self.assertEqual(reason(RuntimeError("Freefall scope retired private context")),"provider_bind")
