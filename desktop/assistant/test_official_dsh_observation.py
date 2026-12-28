"""Exact official D observation/Stop proof metadata; SQLite in memory."""
from contextlib import closing
import hashlib,sqlite3,unittest
from types import SimpleNamespace
from unittest.mock import patch
from . import official_dsh_observation as o

def hx(n):return f"{n:032x}"
def config():
    return SimpleNamespace(workspace_id="work",workspace_path="/owner-selected",
        agent_preset="actual",provider="deepseek-official",model="deepseek-flash",reasoning_effort="off",
        endpoint="https://api.deepseek.com/anthropic/v1/messages",configuration="c"*64)
def submission(n=1,rev=1):
    c=config();s=dict(profileRef="profile",projectRef=None,taskId=hx(n),revision=rev,
        authorityEpoch=3,ownerGeneration=5,requestId=hx(n+100),goalHash="a"*64,
        sessionId="session-"+hx(n+200),createdAt=None,relation="new",prior=None,
        workspaceId=c.workspace_id,workspacePath=c.workspace_path,agentPreset=c.agent_preset,
        provider=c.provider,model=c.model,reasoningEffort=c.reasoning_effort,configuration=c.configuration)
    p={k:s[k] for k in ("taskId","revision","requestId","goalHash")}
    p.update(createdAt=100,messageId="owned-message-"+str(n),insertionSeq=9)
    row=(s["taskId"],rev,s["sessionId"],s["requestId"],s["goalHash"],c.configuration,o._digest(s),"submitted",o._canonical(p))
    return s,row,c
def proof(scope,status="completed",*,cut=20,event=19,turn=1,body="visible answer"):
    spec={"queued":("pending","pending"),"running":("entered","entered"),
          "completed":("turn-end","completed"),"failed":("turn-end","error"),
          "stopped":("pending-remove","canceled"),"unknown":("turn-end","mixed-user-input")}
    stage,reason=spec[status]
    if status in ("queued","stopped"):turn=None
    if status!="completed":body=None
    p={k:scope[k] for k in o.IDENTITY_FIELDS}
    p.update(cutSeq=cut,eventSeq=event,turn=turn,stage=stage,reason=reason,
             answerHash=None if body is None else hashlib.sha256(body.encode()).hexdigest(),
             answerTruncated=False,toolFailures=False)
    return dict(status=status,proof=p,answer=body)

class ObservationSqlite(unittest.TestCase):
    def setup_row(self,db,n=1):
        s,row,c=submission(n)
        db.execute("BEGIN IMMEDIATE")
        self.assertTrue(o.reserve_metadata(db,SimpleNamespace(task_id=s["taskId"],revision=s["revision"]),s,c))
        db.commit()
        scope=o.observation_scope(db,s["taskId"],s["revision"],row,c)
        self.assertIsNotNone(scope)
        return scope,row,c
    def test_actual_metadata_exact_generation_and_receipt_monotonic_no_raw_text(self):
        with closing(sqlite3.connect(":memory:")) as db:
            a,row,c=self.setup_row(db,1);b,_,__=self.setup_row(db,2)
            self.assertEqual((a["ownerGeneration"],a["authorityEpoch"],a["insertionSeq"]),(5,3,9))
            self.assertIsNone(o.observation_scope(db,a["taskId"],1,row,
                SimpleNamespace(**{**vars(c),"workspace_path":"/foreign"})))
            queued=proof(a,"queued",cut=10,event=9)
            running=proof(a,"running",cut=14,event=13)
            completed=proof(a,body="actual answer not copied")
            for beat in (queued,running,completed):
                db.execute("BEGIN IMMEDIATE");self.assertTrue(o.record_observation(db,a,beat));db.commit()
            saved=o.observed_metadata(db,a)
            self.assertEqual(saved["observation"]["status"],"completed")
            self.assertNotIn("actual answer not copied",str(saved))
            self.assertIsNone(o.observed_metadata(db,b)["observation"])
            db.execute("BEGIN IMMEDIATE")
            self.assertFalse(o.record_observation(db,a,running))
            self.assertFalse(o.record_observation(db,a,proof(a,body="different terminal")))
            db.commit()
            malformed=proof(a);malformed["proof"]["ownerGeneration"]=6
            with self.assertRaises(ValueError):o.checked_observation(a,malformed)
            self.assertEqual(o.observed_metadata(db,a)["observation"]["status"],"completed")
    def test_exact_stop_reservation_consumed_once_no_neighbor_or_fake_completion(self):
        with closing(sqlite3.connect(":memory:")) as db:
            a,_,__=self.setup_row(db,1);b,_,__=self.setup_row(db,2);sid=hx(500)
            db.execute("BEGIN IMMEDIATE");self.assertTrue(o.reserve_stop(db,a,sid));db.commit()
            db.execute("BEGIN IMMEDIATE")
            self.assertFalse(o.consume_stop(db,b,sid))
            self.assertTrue(o.consume_stop(db,a,sid));self.assertFalse(o.consume_stop(db,a,sid))
            db.commit()
            db.execute("BEGIN IMMEDIATE")
            self.assertTrue(o.finish_stop(db,a,sid,o.unavailable("unknown")))
            self.assertFalse(o.finish_stop(db,a,sid,proof(a,"stopped")))
            db.commit()
            self.assertEqual(o.observed_metadata(db,a)["stop_state"],"unknown")
            self.assertIsNone(o.observed_metadata(db,a)["observation"])
            self.assertIsNone(o.observed_metadata(db,b)["stop_state"])
            db.execute("BEGIN IMMEDIATE")
            self.assertTrue(o.reserve_stop(db,b,hx(501)));self.assertTrue(o.consume_stop(db,b,hx(501)))
            self.assertTrue(o.finish_stop(db,b,hx(501),proof(b,"stopped")))
            db.commit()
            self.assertEqual(o.observed_metadata(db,b)["stop_state"],"stopped")
    def test_legacy_no_metadata_cannot_adopt_and_opaque_text_digest(self):
        with closing(sqlite3.connect(":memory:")) as db:
            s,row,c=submission()
            self.assertIsNone(o.observation_scope(db,s["taskId"],1,row,c))
            scope,_,__=self.setup_row(db)
            bad=proof(scope);bad["answer"]="other"
            with self.assertRaises(ValueError):o.checked_observation(scope,bad)
            bad=proof(scope,"running");bad["answer"]="not completed"
            with self.assertRaises(ValueError):o.checked_observation(scope,bad)
            bad=proof(scope);bad["proof"]["eventSeq"]=bad["proof"]["cutSeq"]
            with self.assertRaises(ValueError):o.checked_observation(scope,bad)

class OwnerLifecycleTransport(unittest.IsolatedAsyncioTestCase):
    async def test_actual_scope_passed_to_bound_observe_and_exact_stop_admit(self):
        from .official_owner_access import OfficialOwnerAccess
        with closing(sqlite3.connect(":memory:")) as db:
            scope,_,__=ObservationSqlite().setup_row(db)
        access=object.__new__(OfficialOwnerAccess)
        calls=[]
        def wire(op,payload,request,current,admit,sent,terminal,stop):
            self.assertEqual(payload["scope"],scope);self.assertTrue(current())
            self.assertTrue(admit());sent();calls.append((op,request))
            yield "d-observation",proof(scope,"queued" if op=="d-status" else "stopped")
        with patch.object(access,"_wire",side_effect=wire):
            self.assertEqual((await access.observe_d(scope,lambda:True))["status"],"queued")
            sid=hx(999);admitted=[]
            stopped=await access.stop_d(scope,sid,lambda:True,admit=lambda s,n:admitted.append((s,n)) or True)
            self.assertEqual(stopped["status"],"stopped")
        self.assertEqual(admitted,[(scope,sid)]);self.assertEqual(calls[-1],("d-stop",sid))


class IndependentAccountReceiver(unittest.TestCase):
    def test_account_receiver_is_explicit_and_descriptor_model_effort_bound(self):
        from .official_first_dsh import OfficialDshConfiguration
        from .persistent_interaction_consent import InteractionReceiver,InteractionScope
        a=InteractionReceiver("deepseek-official","https://api.deepseek.com/v1/tools/asr","a"*64)
        m=InteractionReceiver("deepseek-direct","https://api.deepseek.com/chat/completions","b"*64)
        d=InteractionReceiver("deepseek-account","https://api.deepseek.com/anthropic/v1/messages","d"*64)
        cfg=OfficialDshConfiguration("work","/owner-selected","actual",d.provider,"deepseek-flash","off",d.configuration,d.endpoint)
        self.assertTrue(cfg.receiver_matches(InteractionScope(a,m,dsh_receiver=d)))
        self.assertFalse(cfg.receiver_matches(InteractionScope(a,m)))
        self.assertFalse(cfg.receiver_matches(InteractionScope(a,m,dsh_receiver=InteractionReceiver(
            "deepseek-official",d.endpoint,d.configuration))))
        self.assertFalse(cfg.receiver_matches(InteractionScope(a,m,dsh_receiver=InteractionReceiver(
            d.provider,"https://api.deepseek.com/other",d.configuration))))
        s,row,_=submission();s.update(provider=cfg.provider,configuration=cfg.configuration)
        s["workspaceId"]=cfg.workspace_id;s["workspacePath"]=cfg.workspace_path;s["agentPreset"]=cfg.agent_preset
        row=(row[0],row[1],row[2],row[3],row[4],cfg.configuration,o._digest(s),row[7],row[8])
        from dataclasses import replace
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute("BEGIN IMMEDIATE")
            self.assertTrue(o.reserve_metadata(db,SimpleNamespace(task_id=s["taskId"],revision=1),s,cfg))
            db.commit()
            actual=o.observation_scope(db,s["taskId"],1,row,cfg)
            self.assertEqual((actual["provider"],actual["endpoint"]),(d.provider,d.endpoint))
            self.assertIsNone(o.observation_scope(db,s["taskId"],1,row,replace(cfg,reasoning_effort="max")))
            self.assertIsNone(o.observation_scope(db,s["taskId"],1,row,replace(cfg,model="another-model")))
