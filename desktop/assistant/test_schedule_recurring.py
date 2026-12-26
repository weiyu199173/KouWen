"""Original independent Root Host + selected private SQLite: seven official
rules, three targets, recurring receipts, exact restart and Stop. Official
record shapes fictional here; actual official service exercised by Node.
"""
from datetime import datetime,timezone
import json,sqlite3,time,unittest
from unittest.mock import patch
from . import delegation
from .official_schedule_authority import OfficialScheduleAuthority
from .test_root_schedule_host import RootScheduleHost,_SyntheticPort,utc
from .root_intent import RootIntent

def record(plan,id,now,session=None):
    k=plan["timing"]["kind"];t=plan["timing"]
    due=now+60000 if k!="at" else int(datetime.fromisoformat(t["at"].replace("Z","+00:00")).timestamp()*1000)
    if k in ("after","every"):extra={k+"Seconds":t[k+"_seconds"]}
    elif k in ("daily","weekly","cron"):
        x=t[k];extra={"timeZone":x["time_zone"]}
        if k=="cron":extra["expression"]=x["expression"]
        else:extra["time"]=x["time"]+".000"
        if k=="weekly":extra["weekdays"]=sorted(x["weekdays"])
    elif k=="rrule":extra={"rrule":t[k]}
    else:extra={}
    target=plan["target"]
    if target["kind"]=="new_once":target={**target,"sessionId":session or "session-"+"3"*32}
    return dict(id=id,kind=k,title=plan["title"],prompt=plan["prompt"],scheduledAt=utc(due),
                createdAt=utc(now),updatedAt=utc(now),target=target,status="active",
                involvedSessionIds=[target["sessionId"]] if target["kind"]!="new" else [],**extra)

class ModernPort(_SyntheticPort):
    def queue_create(self,p):
        plan=self.authority.take_create(self.owner,p);assert plan is not None
        row=record(plan,"schedule-"+p.scope,int(time.time()*1000))
        assert self.authority.bind_created(self.owner,p,row)
        self.permits.append(p);self.rows[p.scope]=row;self.results[p.scope]="created";return True

class RecurringHost(unittest.TestCase):
    setUp=RootScheduleHost.setUp
    command=RootScheduleHost.command
    finish=RootScheduleHost.finish
    recent=RootScheduleHost.recent
    def set_schedule(self):
        self.owner=self.h._independent_root
        self.assertTrue(self.owner.bind_schedule(self.link,lambda p,c:{"expiresMs":int(time.time()*1000)+86400000*30,"allowRestart":True} if c() else None,
                        port_factory=ModernPort,zone="Asia/Shanghai"))
        self.s=self.owner.schedule
    def proposal(self,k,t,target=None,title=None):
        return dict(kind="schedule",title=title or ("虚构"+k),goal="虚构任务",timing={"kind":k,**t},target=target or {"kind":"new_once"})
    def test_actual_host_structured_seven_rules_original_model_root_no_dsh_prompt(self):
        self.set_schedule()
        now=int(time.time()*1000)
        rules=[("at",{"at":utc(now+80000)}),("after",{"after_seconds":90}),("every",{"every_seconds":60}),
             ("daily",{"daily":{"time":"09:00:00","time_zone":"Asia/Shanghai"}}),
             ("weekly",{"weekly":{"time":"09:00:00","time_zone":"Asia/Shanghai","weekdays":[1,5]}}),
             ("cron",{"cron":{"expression":"0 9 * * 1-5","time_zone":"Asia/Shanghai"}}),
             ("rrule",{"rrule":"DTSTART;TZID=Asia/Shanghai:20300101T090000\nRRULE:FREQ=WEEKLY;BYDAY=MO"})]
        for i,(k,t) in enumerate(rules):
            p=self.proposal(k,t,{"kind":"new" if i%2 else "new_once"})
            self.command("请安排"+p["title"],p)
            self.assertIn("官方自动化中创建",self.h.snapshot(native=True)["detail"])
        self.assertEqual(len(self.s.port.permits),7);self.assertEqual(self.peers,[])
        self.assertEqual(len({p.scope for p in self.s.port.permits}),7)
        with sqlite3.connect(self.app.path) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM dot_schedule_owner WHERE restart_allowed=1 AND phase='active'").fetchone(),(7,))
        self.assertFalse(any(b["goalVerified"] for b in self.s.public_briefs_locked()))

    def test_exact_reused_official_session_recurrence_and_manual_replay_denial(self):
        self.set_schedule()
        p0=self.proposal("every",{"every_seconds":60},title="虚构已有计划")
        self.command("安排虚构已有计划",p0)
        permit=self.s.port.permits[0];row=self.s.port.rows[permit.scope]
        first=int(datetime.fromisoformat(row["scheduledAt"].replace("Z","+00:00")).timestamp()*1000)
        sid=row["target"]["sessionId"]
        def receipt(due,mid,next_due=None):
            delivered=due+1
            last={"scheduledAt":utc(due),"deliveredAt":utc(delivered),"messageId":mid,"targetSessionId":sid}
            r={**row,"updatedAt":utc(delivered),"target":{"kind":"session","sessionId":sid},"lastDelivery":last,"scheduledAt":utc(next_due or due+60000)}
            return {"scheduleId":row["id"],"sessionId":sid,"messageId":mid,"scheduledAt":utc(due),"deliveredAt":utc(delivered),"prompt":row["prompt"],"record":r}
        with patch("desktop.assistant.official_schedule_authority._now",lambda:first+10):
            manual=receipt(first-1000,"manual",first)
            self.assertIsNone(self.s.authority.consume_delivery(self.owner,permit,manual))
            r=receipt(first,"one")
            proof=self.s.authority.consume_delivery(self.owner,permit,r);self.assertIsNotNone(proof)
            self.assertIsNone(self.s.authority.consume_delivery(self.owner,permit,r))
            self.assertTrue(self.s.authority.settle(self.owner,proof,{},verified=False))
            self.assertEqual(self.s.authority.local_status(self.owner,permit),"active")
        # This prior official target was actually realized; only the exact
        # prior literal title can select it. No model Session ID is accepted.
        self.command("安排新的计划使用虚构已有计划",self.proposal("after",{"after_seconds":90},
                     {"kind":"session","title":"虚构已有计划"},title="虚构新计划"))
        self.assertEqual(json.loads(self.s.port.permits[1].request_json)["target"],{"kind":"session","sessionId":sid})
        with patch("desktop.assistant.official_schedule_authority._now",lambda:first+60010):
            wrong=receipt(first+60000,"two");wrong["record"]={**wrong["record"],"everySeconds":120}
            self.assertIsNone(self.s.authority.consume_delivery(self.owner,permit,wrong))
            second=self.s.authority.consume_delivery(self.owner,permit,receipt(first+60000,"two"))
            self.assertIsNotNone(second)
            self.assertTrue(self.s.authority.stop(self.owner,permit))
            self.assertFalse(self.s.authority.delivery_current(self.owner,second))
            self.assertEqual(self.s.authority.local_status(self.owner,permit),"revoked")

    def test_explicit_restart_reads_same_proven_row_no_create_no_replay(self):
        self.set_schedule();self.command("安排虚构重启计划",self.proposal("every",{"every_seconds":60},title="虚构重启计划"))
        p=self.s.port.permits[0];row=self.s.port.rows[p.scope]
        who=object();a=OfficialScheduleAuthority(self.app,who,approve=lambda *_:False,current=lambda:True,verify_result=lambda *_:False)
        candidates=a.restoration_candidates(who)
        self.assertEqual(len(candidates),1);r,id,stored=candidates[0];self.assertEqual(id,row["id"])
        self.assertIsNone(a.take_create(who,r))
        self.assertFalse(a.restore_record(who,r,{**row,"prompt":"changed"}))
        self.assertTrue(a.restore_record(who,r,row))
        self.assertEqual(a.restoration_candidates(who),[])
        self.assertTrue(a.stop(who,r))
        other=OfficialScheduleAuthority(self.app,object(),approve=lambda *_:False,current=lambda:True,verify_result=lambda *_:False)
        self.assertEqual(other.restoration_candidates(other.owner),[])

    def test_structured_proposal_rejects_extra_ids_and_invalid_rules(self):
        root=RootIntent("a"*24,"虚构任务",schedule_clock=("2030-12-25T00:00:00.000Z","Asia/Shanghai"))
        p=self.proposal("every",{"every_seconds":59})
        self.assertIsNone(root.parse(json.dumps(p,ensure_ascii=False)))
        p=self.proposal("every",{"every_seconds":60},{"kind":"session","title":"未指定"})
        self.assertIsNone(root.parse(json.dumps(p,ensure_ascii=False)))
        p=self.proposal("weekly",{"weekly":{"time":"01:00:00","time_zone":"Asia/Shanghai","weekdays":[1,1]}})
        self.assertIsNone(root.parse(json.dumps(p,ensure_ascii=False)))

    def test_new_each_delivery_two_distinct_official_sessions_and_no_replay_of_absent_period(self):
        self.set_schedule();self.command("安排虚构每次新会话",self.proposal("every",{"every_seconds":60},{"kind":"new"},title="虚构每次计划"))
        p=self.s.port.permits[0];row=self.s.port.rows[p.scope]
        due=int(datetime.fromisoformat(row["scheduledAt"].replace("Z","+00:00")).timestamp()*1000)
        def delivery(at,mid,s):
            last={"messageId":mid,"targetSessionId":s,"scheduledAt":utc(at),"deliveredAt":utc(at+1)}
            record={**row,"lastDelivery":last,"scheduledAt":utc(at+60000),"updatedAt":utc(at+1)}
            return dict(scheduleId=row["id"],sessionId=s,messageId=mid,scheduledAt=utc(at),deliveredAt=utc(at+1),
                        prompt=row["prompt"],record=record)
        first=delivery(due,"one","session-"+"4"*32)
        with patch("desktop.assistant.official_schedule_authority._now",lambda:due+10):
            proof=self.s.authority.consume_delivery(self.owner,p,first);self.assertIsNotNone(proof)
            self.assertTrue(self.s.authority.settle(self.owner,proof,{},verified=False))
        missed=delivery(due+60000,"missed","session-"+"5"*32)
        who=object();a=OfficialScheduleAuthority(self.app,who,approve=lambda *_:False,current=lambda:True,verify_result=lambda *_:False)
        with patch("desktop.assistant.official_schedule_authority._now",lambda:due+60100):
            fresh=a.restoration_candidates(who)[0][0]
            self.assertTrue(a.restore_record(who,fresh,first["record"]))
            self.assertIsNone(a.consume_delivery(who,fresh,missed))
        future=delivery(due+120000,"fresh","session-"+"6"*32)
        with patch("desktop.assistant.official_schedule_authority._now",lambda:due+120010):
            proof=a.consume_delivery(who,fresh,future);self.assertIsNotNone(proof)
            self.assertEqual(proof.session_id,future["sessionId"])
            self.assertTrue(a.settle(who,proof,{},verified=False))
            self.assertEqual(a.local_status(who,fresh),"active")

    def test_no_explicit_restart_restoration_even_if_official_row_active(self):
        self.owner=self.h._independent_root
        self.assertTrue(self.owner.bind_schedule(self.link,lambda p,c:{"expiresMs":int(time.time()*1000)+86400000,"allowRestart":False},
                        port_factory=ModernPort,zone="Asia/Shanghai"))
        self.s=self.owner.schedule
        self.command("安排虚构不跨重启",self.proposal("every",{"every_seconds":60}))
        who=object();a=OfficialScheduleAuthority(self.app,who,approve=lambda *_:False,current=lambda:True,verify_result=lambda *_:False)
        self.assertEqual(a.restoration_candidates(who),[])
