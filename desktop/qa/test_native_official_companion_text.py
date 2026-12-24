from pathlib import Path
import tempfile,time,unittest,json,subprocess,hashlib,contextlib,io,threading,http.client
from desktop.assistant import Assistant
from desktop.qa.native_official_companion_text import CompanionHost,submit_fixed_text
from desktop.host import make_server
from desktop.assistant.official_desktop_link import _mac,_FIELDS,checked_diagnostic
class Gateway:
  is_loopback_fixture=True;is_team_fixture=False;is_team_mode=False;restarted=False
  def __init__(self):self.used=False;self.calls=0;self.stopped=False
  def can_accept(self):return not self.used and not self.stopped
  def reserve(self):
    if self.used:return False
    self.used=True;return True
  def reset(self):self.stopped=True
  def reset_task(self,*args):self.reset()
  def ask(self,owner,request_id,text,admit,*,task_id,revision,current,on_progress):
    assert current() and admit() and revision==1 and text=='synthetic complete goal'
    self.calls+=1
    for phase in ('handoff','sdk_received','model_step','text_formed'):on_progress(phase)
    return 'synthetic exact official receipt'
class CompanionTextTest(unittest.TestCase):
    def test_diagnostics_reject_content_and_regressed_receipts(self):
        r=dict(kind="diagnostic",taskId="synthetic",revision=1,requestId="synthetic",
               stage="created_preset",terminal=False,promptInvoked=False,promptAccepted=False,
               preparedRequests=0,llmStreams=0,preparedWire=0,ownedPostAttempts=0,fenceIntact=True,requestGate='not_reached',streamGate='not_reached')
        d=checked_diagnostic(r)
        self.assertEqual(d["stage"],"created_preset");self.assertNotIn("taskId",d)
        with self.assertRaises(ValueError):checked_diagnostic({**r,"private":"reject"},d)
        with self.assertRaises(ValueError):checked_diagnostic({**r,"requestGate":"private data"},d)
        with self.assertRaises(ValueError):checked_diagnostic({**r,"stage":"workspace_validate"},d)
        with self.assertRaises(ValueError):checked_diagnostic({**r,"ownedPostAttempts":1},d)
        attempted={**r,"stage":"prompt_receipt","terminal":True,"promptInvoked":True,
                   "preparedRequests":1,"llmStreams":1,"preparedWire":1,"ownedPostAttempts":1}
        last=checked_diagnostic(attempted,d)
        self.assertEqual(last["ownedPostAttempts"],1);self.assertFalse(last["promptAccepted"])
        with self.assertRaises(ValueError):checked_diagnostic(attempted,last)


    def test_python_grant_matches_node_exact(self):
        secret='a'*64; text='合成完整文字'
        g=dict(nonce='1'*64,expiresAtMs=int(time.time()*1000)+30000,taskId='2'*32,revision=1,requestId='3'*24,
               goalHash=hashlib.sha256(text.encode()).hexdigest(),provider='deepseek-official',model='deepseek-flash',maxTokens=1024,reasoningEffort='off')
        g['mac']=_mac(secret,['kouwen-grant-v2',*(g[k] for k in _FIELDS)])
        expected=_mac(secret,['kouwen-ready-v2',g['nonce'],g['taskId'],1,g['requestId']])
        code="import {signedGrant,readyProof} from './packages/dsh-companion-bridge/contract.mjs';const r=JSON.parse(process.argv[1]),s=process.argv[2];const g=signedGrant(r,s);if(!g)process.exit(2);console.log(readyProof(s,g));"
        got=subprocess.run(['node','--input-type=module','-e',code,json.dumps(g),secret],capture_output=True,text=True,check=True,timeout=5)
        self.assertEqual(got.stdout.strip(),expected)

    def test_fixed_submit_uses_only_original_text(self):
        class FixedGateway(Gateway):
            model_posts=0;session_id=None
            def ask(self,owner,request_id,text,admit,*,task_id,revision,current,on_progress):
                if text!="用一句话解释事件视界" or not current() or not admit():raise RuntimeError()
                self.calls+=1;self.model_posts=1;self.session_id="synthetic-session"
                return "synthetic answer"
        with tempfile.TemporaryDirectory() as t:
            g=FixedGateway();h=CompanionHost(Assistant(Path(t)/'state.sqlite3'),dsh=g,dsh_text_only=True)
            stream=io.StringIO()
            with contextlib.redirect_stdout(stream):submit_fixed_text(h,g)
            report=json.loads(stream.getvalue());self.assertTrue(report["hostReply"]);self.assertEqual(report["modelPosts"],1)
            self.assertEqual(g.calls,1);self.assertFalse(h.command({"kind":"text","text":"DSH other"}));h.begin_shutdown()

    def test_original_host_one_typed_task(self):
        with tempfile.TemporaryDirectory() as t:
          g=Gateway();h=CompanionHost(Assistant(Path(t)/'state.sqlite3'),dsh=g,dsh_text_only=True)
          self.assertTrue(h.command({'kind':'text','text':'DSH synthetic complete goal'}))
          for n in range(100):
            if h.phase in ('done','error'):break
            time.sleep(.02)
          self.assertFalse(h.command({'kind':'text','text':'DSH second synthetic goal'}))
          self.assertEqual(g.calls,1);self.assertEqual(h.phase,'done');self.assertTrue(h.detail.endswith('synthetic exact official receipt'))
          h.begin_shutdown()


    def test_native_http_one_free_typed_goal_preserves_real_receipt_after_exhaustion(self):
        # Real original Host + loopback HTTP + private SQLite; model receipt
        # is a synthetic local test double, never the person's configured Key.
        class FreeGateway(Gateway):
            is_loopback_fixture=False
            def __init__(self):super().__init__();self.goals=[]
            def ask(self,owner,request_id,text,admit,*,task_id,revision,current,on_progress):
                assert current() and admit() and revision==1
                self.goals.append(text);self.calls+=1
                for phase in ('handoff','sdk_received','model_step','text_formed'):on_progress(phase)
                return "合成独立回答"
        with tempfile.TemporaryDirectory() as t:
            g=FreeGateway();h=CompanionHost(Assistant(Path(t)/'state.sqlite3'),dsh=g,
                                            dsh_text_only=True,plain_keyboard=True)
            with make_server(h) as server:
                worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
                def post(payload):
                    conn=http.client.HTTPConnection("127.0.0.1",server.server_port,timeout=5)
                    try:
                        conn.request("POST","/api/command",json.dumps(payload,ensure_ascii=False).encode(),
                                     {"Content-Type":"application/json","Origin":server.origin,"X-Xukong-Key":server.token})
                        r=conn.getresponse();return r.status,json.loads(r.read())
                    finally:conn.close()
                try:
                    self.assertEqual(h.snapshot(native=True)["officialTextPreview"],{"available":True})
                    self.assertEqual(post({"kind":"text","text":"   "})[0],409)
                    self.assertEqual(post({"kind":"text","text":"合成文字","taskId":"f"*32})[0],409)
                    self.assertEqual(g.calls,0)
                    goal="清除 DSH 任务记录" # literal question-shaped text, not a local delete
                    status,receipt=post({"kind":"text","text":goal})
                    self.assertEqual(status,200);self.assertIs(receipt["ok"],True)
                    self.assertEqual(receipt["dshDisplay"]["revision"],1)
                    self.assertEqual(receipt["dshTextTurn"],1)
                    for _ in range(200):
                        if h.phase in ("done","error"):break
                        time.sleep(.01)
                    before=h.snapshot(native=True)
                    self.assertEqual(g.goals,[goal]);self.assertEqual(before["phase"],"done")
                    self.assertEqual(before["officialTextPreview"],{"available":False})
                    self.assertEqual(before["dshTextTurn"]["status"],"reply")
                    self.assertEqual(post({"kind":"text","text":"另一个合成问题"})[0],409)
                    after=h.snapshot(native=True)
                    self.assertEqual(g.calls,1);self.assertEqual(after["dshTextTurn"],before["dshTextTurn"])
                    self.assertEqual(after["detail"],before["detail"])
                finally:
                    server.shutdown();worker.join(timeout=3);h.begin_shutdown()

if __name__=='__main__':unittest.main()
