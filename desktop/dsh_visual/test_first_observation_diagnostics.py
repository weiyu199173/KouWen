"""Pure actual GNOME policy callback / Node signer and Python verifier tests.
No compositor, microphone, device, user data, provider traffic or raw screen."""
import json,os,shutil,subprocess,tempfile,threading,time,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from desktop.assistant.official_desktop_link import _json,_mac
from desktop.dsh_visual import official_desktop_vision as vision
from desktop.dsh_visual.desktop_policy import GnomeDesktopProtection,DesktopPolicySample
from desktop.dsh_visual.freefall_native import NativeUnavailable


class FirstObservationDiagnostics(unittest.TestCase):
    def policy(self):
        p=object.__new__(GnomeDesktopProtection)
        p._lock=threading.RLock();p._stopped=threading.Event()
        p._activity=threading.Event();p._activity_reason='none';p._retirement_reason='none'
        p._idle_armed=True;p._idle_early=set();p._idle_id=7;p._idle_before=(1,2);p._idle_ok=True
        p.sample=lambda:DesktopPolicySample(1,time.monotonic_ns(),1,(0,0,100,80),(),1,False,(0,0,100,80))
        p._idle_call=lambda *_:()
        return p
    def test_actual_idle_watch_is_task_veto_not_system_revocation(self):
        p=self.policy()
        p._idle_fired(None,None,None,None,None,SimpleNamespace(unpack=lambda:(7,)))
        # Old source conflated the activity event with actual Shell permission.
        self.assertFalse(p.withdrawn())
        self.assertTrue(p.task_interrupted());self.assertEqual(p.task_interruption_reason(),'desktop_activity')
        self.assertFalse(p.begin_task())  # armed old task cannot be reset
        p._idle_armed=False
        self.assertTrue(p.begin_task());self.assertFalse(p.task_interrupted())
        p._idle_fired(None,None,None,None,None,SimpleNamespace(unpack=lambda:(7,)))
        self.assertFalse(p.task_interrupted())  # late previous watcher
        p._revoked()
        self.assertTrue(p.withdrawn());self.assertEqual(p.retirement_reason(),'policy_revoked')
        self.assertFalse(p.begin_task())
    def test_idle_sample_failure_does_not_claim_user_activity_or_reactivate_old_task(self):
        p=self.policy()
        def fail():raise RuntimeError('fictional private text must not escape')
        p._idle_time=fail
        p.end_wait()
        self.assertFalse(p.withdrawn())
        self.assertTrue(p.task_interrupted());self.assertEqual(p.task_interruption_reason(),'desktop_activity_unverified')
        self.assertFalse(p._idle_armed)
        p.sample=fail
        self.assertFalse(p.begin_task());self.assertTrue(p.task_interrupted())
    def test_actual_node_diagnostic_same_grant_and_stale_or_tampered_refusal(self):
        if not shutil.which('node'):self.skipTest('Node unavailable')
        secret='a'*64
        g=dict(kind='root-desktop-visual',nonce='b'*64,requestId='c'*24,taskId='d'*32,revision=1,
            rootRequestId='e'*24,inputHash='f'*64,goalHash='1'*64,ordinal=1,frameOrdinal=1,bodyHash='2'*64)
        fields=list(g.values());g['mac']=_mac(secret,[vision._DOMAIN+'-grant-v1',*fields])
        module=(Path(__file__).resolve().parents[2]/'packages/dsh-ordinary/root-desktop-visual-carrier.mjs').as_uri()
        script=f"""import fs from 'node:fs';import {{desktopVisualDiagnostic}} from {json.dumps(module)};
const v=JSON.parse(fs.readFileSync(0,'utf8'));
const row=desktopVisualDiagnostic(v.g,v.secret,'provider_claim_unconfirmed','failed');
if(!row||desktopVisualDiagnostic(v.g,v.secret,'private body','failed')||desktopVisualDiagnostic({{...v.g,ordinal:2}},v.secret,'provider_claim_unconfirmed','failed'))process.exit(4);
process.stdout.write(JSON.stringify(row));"""
        output=subprocess.run(['node','--input-type=module','-e',script],input=_json(dict(g=g,secret=secret)),stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True).stdout
        row=json.loads(output);self.assertEqual(set(row),{'kind','reason','state','proof'})
        self.assertNotIn(g['taskId'],output.decode());self.assertNotIn(secret,output.decode());self.assertNotIn(g['nonce'],output.decode())
        root=Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        path=root/'root-desktop-visual-diagnostic.json';path.write_bytes(output);path.chmod(0o600)
        c=object.__new__(vision._DesktopConnection);c.root=root;c.root_id=vision._identity(root);c.secret=secret
        c._diag_fields=tuple(fields);c._stage='provider_peer_unconfirmed'
        self.assertEqual(c.failure_reason(),'provider_claim_unconfirmed')
        c._diag_fields=tuple(fields[:-1]+['3'*64]);self.assertEqual(c.failure_reason(),'provider_peer_unconfirmed')
        c._diag_fields=tuple(fields);row['reason']='provider_tls_unconfirmed';path.write_bytes(_json(row))
        self.assertEqual(c.failure_reason(),'provider_peer_unconfirmed')
    def test_model_decision_parse_failure_has_fixed_code_no_retry(self):
        ask=object.__new__(vision._DesktopAsk);ask.retired=False;ask.ordinal=0;ask.frame_ordinal=0;ask._active=None
        ask.live=lambda:not ask.retired
        ask.r=SimpleNamespace(task=SimpleNamespace(goal='fictional'))
        values=[]
        class Conn:
            def __init__(self,*_):values.append('start')
            def run(self):return '{"choices":[{"message":{"content":"fictional private body"}}]}'
            def close(self):values.append('close')
        with patch.object(vision,'_DesktopConnection',Conn),patch.object(vision,'_body',return_value=b'fictional'):
            with self.assertRaises(NativeUnavailable) as e:
                ask(b'fictional',{'ordinal':1,'after_action':False},())
            self.assertEqual(vision.provider_failure_reason(e.exception),'provider_decision_invalid')
            with self.assertRaises(NativeUnavailable) as e:
                ask(b'fictional',{'ordinal':2,'after_action':False},())
            self.assertEqual(vision.provider_failure_reason(e.exception),'provider_scope_retired')
        self.assertEqual(values,['start','close'])

    def test_private_provider_failure_before_socket_accept_surfaces_immediately(self):
        root=Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        secret='a'*64
        ordinary=SimpleNamespace(root=root,secret=secret)
        link=SimpleNamespace(ordinary=ordinary,_lock=threading.Lock())
        task=SimpleNamespace(task_id='b'*32,revision=1,goal='fictional')
        intent=SimpleNamespace(request_id='c'*24,text='fictional')
        ask=SimpleNamespace(r=SimpleNamespace(link=link,task=task,intent=intent),live=lambda:True)
        attempts=[]
        class Listener:
            def bind(self,path):Path(path).touch()
            def listen(self,*a):pass
            def settimeout(self,*a):pass
            def accept(self):
                attempts.append(1)
                g=json.loads((root/'root-desktop-visual-grant.json').read_text())
                f=[v for k,v in g.items() if k!='mac'];reason='provider_authorization_unconfirmed';state='failed'
                row=dict(kind='root-desktop-visual-diagnostic',reason=reason,state=state,
                    proof=_mac(secret,[vision._DOMAIN+'-diagnostic-v1',*f,reason,state]))
                p=root/'root-desktop-visual-diagnostic.json';p.write_bytes(_json(row));p.chmod(0o600)
                raise vision.socket.timeout()
            def close(self):pass
        c=vision._DesktopConnection(ask,b'fictional body',1,1)
        with patch.object(vision.socket,'socket',return_value=Listener()):
            try:
                with self.assertRaises(NativeUnavailable) as e:c.run()
                self.assertEqual(vision.provider_failure_reason(e.exception),'provider_authorization_unconfirmed')
                self.assertEqual(c.failure_reason(),'provider_authorization_unconfirmed')
                self.assertEqual(attempts,[1]);self.assertIsNone(c.peer)
            finally:c.close()
        self.assertFalse((root/'root-desktop-visual-grant.json').exists())
        self.assertFalse((root/'root-desktop-visual.sock').exists())
