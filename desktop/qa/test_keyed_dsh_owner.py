"""Keyed original Host delegation -> exact paired D submission regression.

Real private SQLite/Host-life/consent. Synthetic completed model timing and
paired service receipts only, no actual DSH Session, API, device or input.
"""
import asyncio,json,sqlite3,time,unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from desktop.assistant import Assistant,delegation
from desktop.assistant.official_desktop_link import OfficialDesktopLink
from desktop.assistant.official_first_dsh import OfficialFirstDshOwner,OfficialDshConfiguration,_table
from desktop.assistant import official_dsh_observation as observations
from desktop.assistant.test_official_dsh_observation import proof as observed_proof
from desktop.assistant.persistent_interaction_consent import InteractionReceiver,InteractionScope
from desktop.assistant.first_decision_host import AdmittedFirstInput,HostTaskSelection,HostFirstTicket
from desktop.qa.native_official_companion_text import CompanionHost
from computer_engine.runtime.unified_route import Binding
from computer_engine.runtime.multi_target_route import ExecutionTarget,TargetSet,TargetAuthority,TargetGrant
from computer_engine.runtime.multi_target_route import MultiTargetDecisionTurn
from freefall.providers.base import StreamTiming

def id32(n):return f"{n:032x}"
class Provider:
    name="deepseek:deepseek-flash";strict_action_stream=True
    def __init__(self):self.timing=StreamTiming(request_start=1,headers_at=2,first_token_at=3)
    def finish(self):
        self.timing.done_at=4;self.timing.terminal_event=True
        self.timing.complete_body=True;self.timing.full_completion_verified=True

class OldSubmissionMigration(unittest.TestCase):
    def test_preserve_previous_exact_receipt_and_multiple_revisions(self):
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute("""CREATE TABLE dsh_official_first_submission(
                slot INTEGER PRIMARY KEY CHECK(slot=1),task_id TEXT NOT NULL,revision INTEGER NOT NULL,
                session_ref TEXT NOT NULL,request_id TEXT NOT NULL,goal_hash TEXT NOT NULL,
                configuration TEXT NOT NULL,scope_hash TEXT NOT NULL,state TEXT NOT NULL,proof TEXT)""")
            old=(1,id32(1),1,"session-"+id32(10),id32(20),"a"*64,"b"*64,"c"*64,"unknown",None)
            db.execute("INSERT INTO dsh_official_first_submission VALUES(?,?,?,?,?,?,?,?,?,?)",old);db.commit()
            db.execute("BEGIN IMMEDIATE");_table(db)
            self.assertEqual(db.execute("SELECT * FROM dsh_official_first_submission").fetchone(),old)
            db.rollback()
            self.assertEqual([r[1] for r in db.execute("PRAGMA table_info(dsh_official_first_submission)") if r[5]],["slot"])
            db.execute("BEGIN IMMEDIATE");_table(db)
            db.execute("INSERT INTO dsh_official_first_submission VALUES(?,?,?,?,?,?,?,?,?,?)",
                       (None,id32(2),1,"session-"+id32(11),id32(21),"a"*64,"b"*64,"d"*64,"submitted","{}"))
            db.execute("INSERT INTO dsh_official_first_submission VALUES(?,?,?,?,?,?,?,?,?,?)",
                       (None,id32(2),2,"session-"+id32(11),id32(22),"e"*64,"b"*64,"f"*64,"reserved",None))
            db.commit()
            self.assertEqual(db.execute("SELECT * FROM dsh_official_first_submission WHERE slot=1").fetchone(),old)
            self.assertEqual(db.execute("SELECT task_id,revision FROM dsh_official_first_submission ORDER BY task_id,revision").fetchall(),
                             [(id32(1),1),(id32(2),1),(id32(2),2)])

class KeyedDshOwner(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        root=Path(self.enterContext(TemporaryDirectory()));pair=root/"pair";pair.mkdir(mode=0o700)
        self.profile=Assistant(root/"state.sqlite3")
        self.link=OfficialDesktopLink(pair,"a"*64,object(),listening_native=True)
        self.host=CompanionHost(self.profile,dsh=self.link,dsh_text_only=True)
        a=InteractionReceiver("deepseek-official","https://api.deepseek.com/v1/tools/asr","a"*64)
        m=InteractionReceiver("deepseek-direct","https://api.deepseek.com/chat/completions","b"*64)
        d=InteractionReceiver("deepseek-official","https://api.deepseek.com/anthropic/v1/messages","c"*64)
        self.scope=InteractionScope(a,m,dsh_receiver=d)
        self.config=OfficialDshConfiguration("fictional-work","/selected/fictional","configured-agent",
                         d.provider,"deepseek-flash","off",d.configuration,d.endpoint)
        self.native_owner=object()
        self.assertTrue(self.host.bind_native_interaction_consent(self.native_owner,selected=lambda:self.scope,
            ready=lambda _:True,os_permission=lambda _:True,start=lambda _:True,retire=lambda _:True,released=lambda _:True))
        self.consent=self.host._interaction_consent
        self.enterContext(patch("desktop.assistant.persistent_interaction_consent.present_native_interaction_scope",return_value=True))
        self.assertTrue(self.consent.enable(self.native_owner))
        self.granted={};self.counter=0;self.calls=[];self.sessions={};self.mode="submitted"
        self.events={};self.stop_mode="stopped";self.stop_calls=[];self.jobs=[]
        def schedule(job):self.jobs.append(asyncio.create_task(job));return True
        self.owner=OfficialFirstDshOwner(self.host,describe=lambda:self.config,dispatch=self.dispatch,
                         grant_current=self.grant_current,target_current=self.target_current,
                         observe=self.observe,stop=self.stop,observation_current=self.observation_current,schedule=schedule)

    async def asyncTearDown(self):
        if self.jobs:await asyncio.gather(*self.jobs,return_exceptions=True)
        with self.host.lock:self.owner.retire_native_owned(self.profile,None)
        self.host.begin_shutdown()
        for x in getattr(self.profile,"_dsh_live_creators",{}).values():x.close()
        x=getattr(self.profile,"_dsh_live_creator",None)
        if x is not None:x.close()

    def grant_current(self,t):
        return (self.granted.get(t.binding.request_id,(None,))[0] is t
                and self.host.assistant is self.profile and t.profile is self.profile
                and self.consent.store.current(t.scope,t.binding.authority_epoch))

    def target_current(self,t,claim,task):
        value=self.granted.get(t.binding.request_id)
        if (value is None or value[0] is not t or value[1] is not claim or not self.grant_current(t)):
            return False
        prior=value[2];e=claim.execution
        if task is None:
            if prior is None:return e.prior_revision is None and e.revision==1 and e.task_id==t.binding.task_id
            return (self.owner.prior_task(prior.task.task_id)==prior and e.task_id==prior.task.task_id
                    and e.prior_revision==prior.task.revision and e.revision==prior.task.revision+1
                    and e.dsh_session_ref==prior.session_ref)
        return (task.native and delegation.native_owned(self.profile,None,task.task_id)==task
                and (task.task_id,task.revision)==(e.task_id,e.revision))

    def prepare(self,relation,goal,prior=None,*,also=(),wire=False):
        self.counter+=1;n=self.counter+100
        req=id32(n);candidate=id32(n+10000);end=time.monotonic_ns()+2_000_000_000
        b=Binding(self.consent.store._bound[2],candidate,1,id32(n+20000),1,1,
                  self.consent._active.revision,1,req,Provider.name,end,goal,source="text")
        fresh=ExecutionTarget("new",candidate,1,frozenset({("D","new")}))
        selected=tuple(x for x in ((prior,) if prior is not None else ()) + tuple(also))
        targets=(fresh,)+tuple(ExecutionTarget("t"+str(i+1),p.task.task_id,p.task.revision+1,
              frozenset({("D","continue"),("D","revise")}),p.task.revision,
              dsh_session_ref=p.session_ref,context=p.task.goal,context_allowed=True) for i,p in enumerate(selected))
        envelope=TargetSet(b,targets);alias="new" if prior is None else "t1"
        admission=AdmittedFirstInput(goal,"text",0,1,n,None,b.utterance_id,b.request_id,n,1,end)
        selection=HostTaskSelection(envelope,b.profile_ref,None,b.task_id,1,b.authority_epoch,
                     b.provider_name,None,frozenset({("A",None),("D","new"),("D","continue"),("D","revise")}),512)
        ticket=HostFirstTicket(admission,selection,b,self.scope,self.profile,None)
        tx=header=reserved=None
        if wire:
            from computer_engine.runtime import multi_target_wire as w,first_decision_ipc as wire_v1
            pairs={("A",None)}|{p for t in targets for p in t.allowed}
            direct=dict(configuration=self.scope.model_receiver.configuration,
                dsh_configuration=self.scope.dsh_receiver.configuration,screen="none",input="none",
                allowed=[list(x) for x in sorted(pairs)])
            header=w.reserve_message(envelope,request_seq=n,clock_ref="test",direct=direct)
            reserved=w.owner_reserved(header,nonce=id32(n)*2,frame_hash=None,max_tokens=512)
            tx=w.HostTargetTransaction(envelope,header);request=tx.request(reserved)
            owner_binding=Binding(**{k:header[k] for k in wire_v1.FIELDS},final_text=request["text"])
            self.assertIsNot(owner_binding,b)
            actual=w.bind_targets(header,owner_binding,request["context"])
        else:actual=envelope
        p=Provider();turn=MultiTargetDecisionTurn(actual)
        turn.feed(p,json.dumps(dict(v=2,route="D",target=alias,relation=relation,goal=goal),ensure_ascii=False)+"\n")
        p.finish();proposal=turn.finish(p,exhausted=True);self.assertIsNotNone(proposal)
        target=actual.target(alias)
        if wire:
            r=w.proposal_receipt(header,reserved,proposal)
            def current_target(original,selected,route,rel):
                return (original is envelope and selected is envelope.target(alias) and route=="D" and rel==relation
                        and self.host.assistant is self.profile and self.consent.store.current(self.scope,b.authority_epoch))
            self.assertIsNotNone(tx.accept(r,now_ns=time.monotonic_ns(),current=current_target))
        authority=TargetAuthority(actual,True,False,(TargetGrant(target,"D",relation,dsh_allowed=True,
                                      dsh_create_allowed=relation=="new"),))
        claim=turn.claim(authority,now_ns=time.monotonic_ns(),
                   target_current=lambda e,x,rel:e is actual and x is target and rel==relation)
        self.assertIsNotNone(claim)
        if wire:
            reply=w.owner_claimed(header,reserved,r,claim)
            claim=tx.claim(reply,now_ns=time.monotonic_ns(),current=current_target)
            self.assertIsNotNone(claim);self.assertIs(claim.request_binding,b)
            self.assertIsNone(tx.claim(reply,now_ns=time.monotonic_ns(),current=current_target))
        self.granted[req]=(ticket,claim,prior)
        return ticket,claim

    async def execute(self,relation,goal,prior=None,*,also=(),wire=False):
        t,c=self.prepare(relation,goal,prior,also=also,wire=wire)
        result=await self.owner.run_target(t,c,lambda:self.grant_current(t))
        return t,c,result

    async def dispatch(self,scope,goal,current,*,admit):
        self.assertTrue(current())
        actual=delegation.native_owned(self.profile,None,scope["taskId"])
        self.assertIsNotNone(actual);self.assertEqual(actual.revision,scope["revision"])
        self.assertEqual(scope["configuration"],self.scope.dsh_receiver.configuration)
        self.assertNotEqual(scope["configuration"],self.scope.model_receiver.configuration)
        with sqlite3.connect(self.profile.path) as db:
            row=db.execute("SELECT session_ref,state,request_id FROM dsh_official_first_submission WHERE task_id=? AND revision=?",
                           (scope["taskId"],scope["revision"])).fetchone()
            self.assertEqual(row,(scope["sessionId"],"reserved",scope["requestId"]))
        self.calls.append((scope,goal))
        self.assertFalse(admit(dict(scope,taskId=id32(9))))
        self.assertTrue(admit(scope));self.assertFalse(admit(scope))
        if self.mode=="unknown":return {"status":"unknown","session_ref":scope["sessionId"],"proof":None}
        if self.mode=="not_admitted":return {"status":"not_admitted","session_ref":None,"proof":None}
        if scope["relation"]=="new":
            self.assertNotIn(scope["sessionId"],self.sessions)
            self.sessions[scope["sessionId"]]=1000+len(self.sessions)
        else:self.assertIn(scope["sessionId"],self.sessions)
        return {"status":"submitted","session_ref":scope["sessionId"],
                "proof":{**{k:scope[k] for k in ("taskId","revision","requestId","goalHash")},
                         "createdAt":self.sessions[scope["sessionId"]],"messageId":"actual-fixture-"+scope["requestId"],
                         "insertionSeq":10*len(self.calls)}}

    def observation_current(self,scope,stop):
        return (self.host.assistant is self.profile and scope["ownerGeneration"]==1
                and scope["configuration"]==self.scope.dsh_receiver.configuration
                and self.consent.store.current(self.scope,scope["authorityEpoch"]))

    async def observe(self,scope,current):
        self.assertTrue(current())
        status,offset=self.events.get(scope["requestId"],("queued",0))
        event=scope["insertionSeq"]+offset
        return observed_proof(scope,status,cut=event+1,event=event,body="actual synthetic D answer")

    async def stop(self,scope,stop_id,current,*,admit):
        self.assertTrue(current())
        self.assertTrue(admit(scope,stop_id));self.assertFalse(admit(scope,stop_id))
        self.stop_calls.append((scope,stop_id))
        if self.stop_mode=="unknown":return observations.unavailable("unknown")
        event=scope["insertionSeq"]+5
        return observed_proof(scope,"stopped",cut=event+1,event=event)

    def views(self):
        return {r["taskId"]:r for r in self.owner.lifecycle_views(profile=self.profile,project=None,
                   authority_epoch=self.consent._active.revision,owner_generation=1,receiver=self.scope.dsh_receiver)}

    async def test_submission_commit_excludes_concurrent_profile_view(self):
        finish=self.owner._finish
        blocked=[]
        def read_view():
            if self.host.lock.acquire(blocking=False):
                self.host.lock.release()
                return False
            return True
        def commit(*args):
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=1) as pool:
                blocked.append(pool.submit(read_view).result(timeout=1))
            return finish(*args)
        with patch.object(self.owner,"_finish",side_effect=commit):
            _,_,receipt=await self.execute("new","single dispatch",wire=True)
        self.assertEqual(receipt.status,"submitted")
        self.assertEqual(blocked,[True])
        self.assertEqual(len(self.calls),1)

    async def test_actual_keyed_D_wire_claim_preserves_two_independent_sessions(self):
        from computer_engine.runtime.multi_target_wire import VerifiedTargetReceipt
        t1,c1,r1=await self.execute("new","wire task one",wire=True)
        t2,c2,r2=await self.execute("new","wire task two",wire=True)
        self.assertIs(type(c1),VerifiedTargetReceipt);self.assertIs(type(c2),VerifiedTargetReceipt)
        self.assertEqual((r1.status,r2.status),("submitted","submitted"))
        self.assertNotEqual(r1.session_ref,r2.session_ref)
        prior=self.owner.prior_task(c1.execution.task_id)
        other=self.owner.prior_task(c2.execution.task_id)
        self.assertIsNotNone(prior);self.assertIsNotNone(other)
        t3,c3,r3=await self.execute("continue","continue first only",prior,also=(other,),wire=True)
        self.assertEqual(r3.status,"submitted");self.assertEqual(r3.session_ref,r1.session_ref)
        self.assertEqual(c3.execution.task_id,prior.task.task_id)
        self.assertNotEqual(t3.binding.task_id,c3.execution.task_id)
        self.assertEqual(self.owner.prior_task(other.task.task_id),other)
        self.assertEqual((await self.owner.run_target(t3,c3,lambda:True)).status,"not_admitted")
        self.assertEqual(len(self.calls),3)

    async def test_actual_per_task_observation_and_exact_stop_proof_not_submission(self):
        _,a,ra=await self.execute("new","professional A");_,b,rb=await self.execute("new","professional B",also=(self.owner.prior_task(a.execution.task_id),))
        self.assertEqual((ra.status,rb.status),("submitted","submitted"))
        ta,tb=a.execution.task_id,b.execution.task_id
        self.assertEqual((self.views()[ta]["status"],self.views()[tb]["status"]),("dsh_submitted","dsh_submitted"))
        self.events[a.request_binding.request_id]=("running",1)
        self.events[b.request_binding.request_id]=("queued",0)
        self.assertTrue(self.consent.mute(self.native_owner)) # observation survives microphone mute
        self.assertTrue(await self.owner.observe_one());self.assertTrue(await self.owner.observe_one())
        self.assertEqual((self.views()[ta]["status"],self.views()[tb]["status"]),("dsh_running","dsh_queued"))
        # Actual original D turn terminal proof produces a result only for A.
        self.events[a.request_binding.request_id]=("completed",3)
        self.assertTrue(await self.owner.observe_one())
        self.assertEqual(self.views()[ta]["status"],"dsh_completed")
        self.assertEqual(self.views()[ta]["text"],"actual synthetic D answer")
        self.assertEqual(self.views()[tb]["status"],"dsh_queued")
        with sqlite3.connect(self.profile.path) as db:
            saved=db.execute("SELECT observation FROM dsh_official_submission_lifecycle WHERE task_id=?",(ta,)).fetchone()[0]
        self.assertNotIn("actual synthetic D answer",saved)
        self.assertEqual(json.loads(saved)["status"],"completed")
        # B exact local stop is initially *not* a claimed external stop.
        self.assertFalse(self.owner.stop_local(tb,1))
        self.assertEqual(self.views()[tb]["status"],"dsh_stopping")
        await self.jobs[-1]
        self.assertEqual(self.views()[tb]["status"],"dsh_stopped")
        self.assertEqual(self.views()[ta]["status"],"dsh_completed")
        self.assertEqual(len(self.stop_calls),1);self.assertFalse(self.link._cancel.is_set())
        self.assertTrue(delegation.current(self.profile,self.owner.prior_task(ta).task))

    async def test_local_stop_after_unknown_actual_observation_preserves_unknown_proof(self):
        _,a,result=await self.execute("new","ambiguous original observed task",wire=True)
        tid=a.execution.task_id
        self.events[a.request_binding.request_id]=("unknown",2)
        self.assertTrue(await self.owner.observe_one())
        self.assertEqual(self.views()[tid]["status"],"dsh_result_unknown")
        self.assertTrue(self.owner.stoppable_revision(tid,1))
        self.assertFalse(self.owner.stop_local(tid,1)) # no proof of remote stop
        self.assertEqual(self.views()[tid]["status"],"dsh_stop_unknown")
        self.assertEqual(self.stop_calls,[])
        self.assertIsNone(self.owner.prior_task(tid))
        with sqlite3.connect(self.profile.path) as db:
            row=db.execute("SELECT stop_id,observation FROM dsh_official_submission_lifecycle WHERE task_id=?",(tid,)).fetchone()
        self.assertIsNone(row[0]);self.assertEqual(json.loads(row[1])["status"],"unknown")

    async def test_active_stop_unknown_keeps_local_veto_without_fake_terminal(self):
        _,a,ra=await self.execute("new","cannot prove active cancel")
        self.events[a.request_binding.request_id]=("running",1)
        self.assertTrue(await self.owner.observe_one())
        ta=a.execution.task_id;self.stop_mode="unknown"
        self.assertFalse(self.owner.stop_local(ta,1))
        self.assertEqual(self.views()[ta]["status"],"dsh_stopping")
        await self.jobs[-1]
        self.assertEqual(self.views()[ta]["status"],"dsh_stop_unknown")
        self.assertIsNone(self.owner.prior_task(ta))
        with sqlite3.connect(self.profile.path) as db:
            state=db.execute("SELECT stop_state,observation FROM dsh_official_submission_lifecycle WHERE task_id=?",(ta,)).fetchone()
        self.assertEqual(state[0],"unknown");self.assertEqual(json.loads(state[1])["status"],"running")

    async def test_two_distinct_sessions_same_task_continue_and_other_revise_preserve_legacy(self):
        legacy=delegation.start(self.profile,None,"existing foreground")
        self.host._dsh_task,self.host._dsh_profile=legacy,self.profile
        self.host.phase,self.host.detail="thinking","unrelated existing task"
        t1,c1,r1=await self.execute("new","first professional task");self.assertEqual(r1.status,"submitted")
        a=self.owner.prior_task(c1.execution.task_id);self.assertIsNotNone(a)
        t2,c2,r2=await self.execute("new","second professional task",also=(a,));self.assertEqual(r2.status,"submitted")
        b=self.owner.prior_task(c2.execution.task_id);self.assertIsNotNone(b)
        self.assertNotEqual(a.session_ref,b.session_ref)
        self.assertEqual(set(self.owner.native_priors()),{a,b})
        _,c3,r3=await self.execute("continue","additional detail",a,also=(b,));self.assertEqual(r3.status,"submitted")
        a2=self.owner.prior_task(a.task.task_id);self.assertEqual((a2.task.revision,a2.task.goal,a2.session_ref),
                (2,a.task.goal,a.session_ref))
        self.assertIs(c3.request_binding,c3.proposal.decision.binding)
        _,c4,r4=await self.execute("revise","new second goal",b,also=(a2,));self.assertEqual(r4.status,"submitted")
        b2=self.owner.prior_task(b.task.task_id);self.assertEqual((b2.task.revision,b2.task.goal,b2.session_ref),
                (2,"new second goal",b.session_ref))
        self.assertIs(self.host._dsh_task,legacy)
        self.assertEqual((self.host.phase,self.host.detail),("thinking","unrelated existing task"))
        self.assertTrue(delegation.current(self.profile,legacy))
        self.assertTrue(delegation.current(self.profile,a2.task));self.assertTrue(delegation.current(self.profile,b2.task))
        self.assertEqual(len(self.sessions),2);self.assertEqual(len(self.calls),4)
        with sqlite3.connect(self.profile.path) as db:
            rows=db.execute("SELECT task_id,revision,state FROM dsh_official_first_submission ORDER BY task_id,revision").fetchall()
        self.assertEqual(len(rows),4);self.assertTrue(all(row[2]=="submitted" for row in rows))
        self.assertFalse(self.owner.stop_local(a2.task.task_id,a2.task.revision))
        self.assertTrue(delegation.current(self.profile,b2.task));self.assertTrue(delegation.current(self.profile,legacy))
        self.assertFalse(self.link._cancel.is_set())

    async def test_definitive_denied_revision_retains_exact_old_D_observe_stop_never_adopts(self):
        _,a,ra=await self.execute("new","original active",wire=True)
        _,b,rb=await self.execute("new","independent active",wire=True)
        self.assertEqual((ra.status,rb.status),("submitted","submitted"))
        tid=a.execution.task_id;other=b.execution.task_id
        prior=self.owner.prior_task(tid)
        self.events[a.request_binding.request_id]=("running",1)
        self.assertTrue(await self.owner.observe_one());self.assertTrue(await self.owner.observe_one())
        # rc.4 can definitively deny a revision of the already claimed
        # original turn. The synthetic carrier consumes this local request
        # but never calls the original inbox, just like that exact path.
        self.mode="not_admitted"
        ticket,failed,result=await self.execute("revise","unaccepted correction",prior,wire=True)
        self.assertEqual(result.status,"not_admitted")
        current=delegation.native_owned(self.profile,None,tid)
        self.assertEqual(current.revision,2)
        self.assertIsNone(self.owner.prior_task(tid)) # no automatic re-adoption
        oldscope=self.owner._scope_for(current)
        self.assertEqual((oldscope["revision"],oldscope["requestId"],oldscope["sessionId"]),
                         (1,a.request_binding.request_id,ra.session_ref))
        with sqlite3.connect(self.profile.path) as db:
            rows=db.execute("SELECT revision,state,request_id,proof FROM dsh_official_first_submission WHERE task_id=? ORDER BY revision",(tid,)).fetchall()
            self.assertEqual([(r[0],r[1]) for r in rows],[(1,"submitted"),(2,"not_admitted")])
            self.assertIsNotNone(rows[0][3]);self.assertIsNone(rows[1][3])
            self.assertNotEqual(rows[0][2],rows[1][2])
        self.assertEqual((await self.owner.run_target(ticket,failed,lambda:True)).status,"not_admitted")
        self.assertEqual(len(self.calls),3) # no duplicate/rollback/reissue
        self.events[a.request_binding.request_id]=("running",2)
        self.assertTrue(await self.owner.observe_one());self.assertTrue(await self.owner.observe_one())
        records=self.owner.lifecycle_views(profile=self.profile,project=None,authority_epoch=self.consent._active.revision,
                                           owner_generation=1,receiver=self.scope.dsh_receiver)
        own={(r["revision"],r["requestId"]):r["status"] for r in records if r["taskId"]==tid}
        self.assertEqual(own,{(1,a.request_binding.request_id):"dsh_running",
                             (2,failed.request_binding.request_id):"dsh_not_admitted"})
        self.assertTrue(self.owner.stoppable_revision(tid,1));self.assertFalse(self.owner.stoppable_revision(tid,2))
        # Wrong denied revision cannot accidentally Stop the actual old one.
        self.assertFalse(self.owner.stop_local(tid,2));self.assertEqual(self.stop_calls,[])
        self.assertIsNotNone(delegation.native_owned(self.profile,None,tid))
        # Exact old proof only; active remote stop may still be unknown.
        self.stop_mode="unknown";self.assertFalse(self.owner.stop_local(tid,1))
        await self.jobs[-1];self.assertEqual(len(self.stop_calls),1)
        stopped=self.stop_calls[0][0]
        self.assertEqual((stopped["revision"],stopped["requestId"],stopped["sessionId"]),
                         (1,a.request_binding.request_id,ra.session_ref))
        self.assertIsNotNone(self.owner.prior_task(other)) # no neighboring stop
        self.assertIsNone(self.owner.prior_task(tid))
        with sqlite3.connect(self.profile.path) as db:
            before,after=db.execute("SELECT revision,stop_state,observation FROM dsh_official_submission_lifecycle WHERE task_id=? ORDER BY revision",(tid,)).fetchall()
            self.assertEqual((before[0],before[1],after[0],after[1]),(1,"unknown",2,None))
            self.assertEqual(json.loads(before[2])["status"],"running");self.assertIsNone(after[2])

    async def test_ambiguous_new_D_revision_does_not_show_old_as_current_or_stop_it(self):
        _,a,r=await self.execute("new","original actual D",wire=True)
        tid=a.execution.task_id;prior=self.owner.prior_task(tid)
        self.events[a.request_binding.request_id]=("running",1)
        self.assertTrue(await self.owner.observe_one())
        self.mode="unknown"
        _,failed,result=await self.execute("continue","unknown correction",prior,wire=True)
        self.assertEqual(result.status,"unknown")
        t=delegation.native_owned(self.profile,None,tid)
        self.assertIsNone(self.owner._scope_for(t));self.assertIsNone(self.owner.prior_task(tid))
        records=self.owner.lifecycle_views(profile=self.profile,project=None,authority_epoch=self.consent._active.revision,
                                           owner_generation=1,receiver=self.scope.dsh_receiver)
        own=[(r["revision"],r["status"]) for r in records if r["taskId"]==tid]
        self.assertEqual(own,[(2,"dsh_result_unknown")])
        self.assertFalse(self.owner.stoppable_revision(tid,1));self.assertTrue(self.owner.stoppable_revision(tid,2))
        self.assertFalse(self.owner.stop_local(tid,1));self.assertEqual(self.stop_calls,[])
        self.assertIsNotNone(delegation.native_owned(self.profile,None,tid))

    async def test_unknown_candidate_retained_and_no_repeat_but_explicit_independent_new_allowed(self):
        self.mode="unknown"
        t,c,r=await self.execute("new","unknown professional task")
        self.assertEqual(r.status,"unknown")
        self.assertIsNone(self.owner.prior_task(c.execution.task_id))
        same=await self.owner.run_target(t,c,lambda:self.grant_current(t))
        self.assertEqual(same.status,"not_admitted");self.assertEqual(len(self.calls),1)
        self.mode="submitted"
        _,other,result=await self.execute("new","explicit independent new")
        self.assertEqual(result.status,"submitted")
        self.assertNotEqual(other.execution.task_id,c.execution.task_id)
        self.assertNotEqual(result.session_ref,r.session_ref)
        with sqlite3.connect(self.profile.path) as db:
            row=db.execute("SELECT session_ref,state FROM dsh_official_first_submission WHERE task_id=?",(c.execution.task_id,)).fetchone()
        self.assertEqual(row,(r.session_ref,"unknown"))
        self.assertEqual(len(self.calls),2)
