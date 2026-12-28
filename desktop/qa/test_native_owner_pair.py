"""Actual original paired Unix transport + public rc.4 LLM software fixture.

The private subprocess uses a synthetic in-memory HTTP response. No real
microphone, screen, credentials, official app, D Session, model or tool.
"""
import asyncio,hashlib,os,secrets,signal,socket,subprocess,sys,unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from desktop.assistant.official_desktop_link import OfficialDesktopLink

sha=lambda s:hashlib.sha256(s.encode()).hexdigest()
_NODE=Path(__file__).with_name("native_owner_pair_fixture.mjs")

class NativeOwnerMetadata(unittest.TestCase):
    def test_d_and_stop_preempt_only_exact_read_only_owner_operations(self):
        from types import SimpleNamespace
        from threading import Event,Lock,Thread
        from desktop.assistant.official_owner_access import OfficialOwnerAccess
        # No peer or filesystem access: exercise the actual lane admission
        # and retire checks, then fail the intentionally withdrawn new grant.
        for incoming in ("d","d-stop","first","status"):
            for existing in ("status","describe-d","d-status","first","d","d-stop"):
                with self.subTest(incoming=incoming,existing=existing):
                    access=object.__new__(OfficialOwnerAccess)
                    link=SimpleNamespace(root=Path("/potentially-unused-fixture"),_cancel=Event(),
                        _lock=Lock(),_listener=None,_peer=None)
                    access.link=link;access._lane=Lock();access._state_lock=Lock()
                    stopped=Event()
                    access._state=dict(request="1"*24,op=existing,stop=stopped,listener=None,peer=None)
                    access._lane.acquire()
                    allowed=incoming in ("d","d-stop") and existing in ("status","describe-d","d-status")
                    released=Event()
                    def old_owner():
                        if stopped.wait(.6):
                            with access._state_lock:access._state=None
                            released.set();access._lane.release()
                    worker=Thread(target=old_owner) if allowed else None
                    if worker:worker.start()
                    try:
                        wire=access._wire(incoming,{},"2"*24,lambda:False,lambda:self.fail("denied"),
                                         lambda:self.fail("denied"),{"receipt"})
                        with patch("desktop.assistant.official_owner_access._kept_dir",return_value=False):
                            with self.assertRaisesRegex(RuntimeError,
                                    "Native owner unavailable" if allowed else "Native owner busy"):
                                next(wire)
                        self.assertEqual(stopped.is_set(),allowed)
                        if allowed:self.assertTrue(released.is_set())
                        else:
                            self.assertEqual(access._state["request"],"1"*24)
                            self.assertEqual(access._state["op"],existing)
                    finally:
                        if worker:worker.join(.7)
                        if access._lane.locked():access._lane.release()


    def test_exact_hash_nonce_sequence_and_reply_mac(self):
        from desktop.assistant.official_owner_access import owner_grant,owner_payload,checked_reply,_digest
        from desktop.assistant.official_desktop_link import _mac
        secret="a"*64;payload={"x":"fictional"}
        grant=owner_grant(secret,"status","1"*24,payload,"b"*64,1234)
        self.assertEqual(owner_payload(secret,grant,payload)["payload"],payload)
        with self.assertRaises(ValueError):owner_payload(secret,grant,{"x":"changed"})
        data={"first":None,"dService":False};kind="status"
        packet=dict(nonce=grant["nonce"],requestId=grant["requestId"],op="status",seq=1,kind=kind,data=data,
             proof=_mac(secret,["kouwen-owner-reply-v3",grant["nonce"],grant["requestId"],"status",1,kind,_digest(data)]))
        self.assertEqual(checked_reply(secret,grant,packet,1),(kind,data))
        for bad in (dict(packet,seq=2),dict(packet,nonce="c"*64),dict(packet,data={"first":None,"dService":True})):
            with self.assertRaises(ValueError):checked_reply(secret,grant,bad,1)

    def test_d_passes_exact_scope_to_consume_only_at_carrier_admission(self):
        from desktop.assistant.official_owner_access import OfficialOwnerAccess
        with TemporaryDirectory() as directory:
            link=OfficialDesktopLink(Path(directory),"a"*64,object(),listening_native=True)
            access=link.native_owner_access()
            self.assertIsNotNone(access)
            scope={"requestId":"1"*24,"sessionId":"session-"+"2"*32,"configuration":"3"*64}
            admitted=[]
            def wire(op,payload,request,current,admit,sent,terminal,stop):
                self.assertEqual(op,"d");self.assertEqual(payload["scope"],scope)
                self.assertTrue(current());self.assertEqual(admitted,[])
                self.assertTrue(admit());sent()
                yield "receipt",{"status":"not_admitted","session_ref":None,"proof":None}
            with patch.object(access,"_wire",side_effect=wire):
                r=asyncio.run(access.dispatch(scope,"fictional",lambda:True,admit=lambda actual:admitted.append(actual) or actual==scope))
            self.assertEqual(admitted,[scope])
            self.assertEqual(r,{"status":"not_admitted","session_ref":None,"proof":None})

class NativeOwnerPair(unittest.TestCase):
    def test_shared_original_pair_first_and_denied_d_not_asr(self):
        try:
            with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM):pass
        except PermissionError:self.skipTest("execution environment denies AF_UNIX")
        with TemporaryDirectory(prefix="owned-native-pair-") as directory:
            root=Path(directory);root.chmod(0o700);secret=secrets.token_hex(32)
            env=dict(os.environ,KOUWEN_OWNER_FIXTURE_SECRET=secret)
            leader=subprocess.Popen([sys.executable,"-c",
                "import subprocess,sys;raise SystemExit(subprocess.call(sys.argv[1:]))",
                "node",str(_NODE),str(root)],start_new_session=True,env=env)
            link=None;asr_a=asr_b=None
            try:
                link=OfficialDesktopLink(root,secret,leader,listening_native=True)
                access=link.native_owner_access()
                self.assertIsNotNone(access);self.assertIs(access,link.native_owner_access())
                asr_a,asr_b=socket.socketpair()
                link._speech_listener=asr_a;link._speech_peer=asr_b
                status=access.status(lambda:True)
                self.assertIsNotNone(status)
                f=status["first"];self.assertFalse(f["inlineImage"]);self.assertFalse(status["dService"]);self.assertIsNone(status["dReceiver"])
                receipt_id="1"*24
                b=dict(v=1,op="reserve",profile_ref="profile",task_id="task",revision=1,
                    utterance_id="u",utterance_revision=0,source_epoch=1,authority_epoch=1,owner_generation=1,
                    request_id=receipt_id,provider_name="fixture-actual-provider",deadline_ns=123,source="text",
                    project_ref=None,dsh_session_ref=None,text_hash=sha("synthetic final"),context_hash=sha(""),
                    context_allowed=False,want_frame=False,clock_ref="host",request_seq=1)
                admitted=[]
                def admit():
                    admitted.append(True);return True
                args=dict(configuration=f["configuration"],owner_provider_name=b["provider_name"],max_tokens=1024,
                    system="synthetic route contract",text='{"utterance":"synthetic final"}',
                    current=lambda:True,admit=admit)
                self.assertEqual(list(access.first_stream(b,**args)),[
                    {"kind":"delta","text":"synthetic result"},{"kind":"finish","reason":"stop"}])
                self.assertEqual(len(admitted),1)
                # Frame must fail locally before publishing any grant.
                with self.assertRaises(ValueError):list(access.first_stream(dict(b,want_frame=True),**args))
                self.assertEqual(len(admitted),1)
                # Same physical paired link remains available after terminal/mute.
                self.assertEqual(access.status(lambda:True)["first"],f)
                with self.assertRaises(RuntimeError):
                    list(access.first_stream(dict(b,request_id="2"*24),**dict(args,admit=lambda:False)))
                self.assertEqual(access.status(lambda:True)["first"],f)
                scope=dict(requestId="3"*24,sessionId="session-"+"4"*32,configuration=f["configuration"],
                    workspaceId="absent",workspacePath="/synthetic",agentPreset="absent",
                    provider="deepseek-official",model="deepseek-flash",reasoningEffort="off")
                # D has no actual service/workspace and may never create.
                result=asyncio.run(access.dispatch(scope,"never dispatch",lambda:True,admit=lambda _scope:admit()))
                self.assertEqual(result,dict(status="not_admitted",session_ref=None,proof=None))
                self.assertEqual(len(admitted),2)
                # Same real private pairing, exact typed local observation/
                # Stop of a fictitious absent Session. No D service here:
                # unavailable is not a fabricated successful task/Stop.
                observed=dict(profileRef="profile",projectRef=None,taskId="5"*32,revision=1,
                    authorityEpoch=1,ownerGeneration=1,requestId="6"*24,goalHash=sha("fictional goal"),
                    sessionId="session-"+"7"*32,createdAt=123,messageId="synthetic-message",insertionSeq=1,
                    workspaceId="absent",workspacePath="/synthetic",agentPreset="absent",
                    provider="deepseek-official",model="deepseek-flash",reasoningEffort="off",
                    endpoint="https://api.deepseek.com/anthropic/v1/messages",configuration="8"*64)
                self.assertEqual(asyncio.run(access.observe_d(observed,lambda:True)),
                                 dict(status="unavailable",proof=None,answer=None))
                stop=asyncio.run(access.stop_d(observed,"9"*24,lambda:True,admit=lambda _scope,_id:admit()))
                self.assertEqual(stop,dict(status="unavailable",proof=None,answer=None))
                self.assertEqual(len(admitted),3)
                self.assertFalse(link._cancel.is_set())
                self.assertGreaterEqual(asr_a.fileno(),0);self.assertGreaterEqual(asr_b.fileno(),0)
                self.assertEqual(access.status(lambda:True)["first"],f)
                self.assertFalse((root/"bridge.sock").exists());self.assertFalse((root/"grant.json").exists())
            finally:
                if link is not None:link.reset()
                for s in (asr_a,asr_b):
                    if s is not None:s.close()
                try:os.killpg(leader.pid,signal.SIGTERM)
                except ProcessLookupError:pass
                try:leader.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    os.killpg(leader.pid,signal.SIGKILL);leader.wait(timeout=3)

if __name__=="__main__":unittest.main()
