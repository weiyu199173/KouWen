"""Actual original independent Host command/SQLite; fictional native approval
and explicit official Schedule response shapes in place of external services."""
from datetime import datetime,timezone
import sqlite3,threading,time,unittest
from . import test_independent_root_host as original
from . import delegation

def utc(ms):return datetime.fromtimestamp(ms/1000,timezone.utc).isoformat(timespec="milliseconds").replace("+00:00","Z")

class _SyntheticPort:
    def __init__(self,link,authority,owner,lock):
        self.authority,self.owner,self.lock=authority,owner,lock
        self.rows={};self.permits=[];self.results={};self.connected=True
    def start(self):return True
    def available(self):return self.connected
    def close(self):self.connected=False;self.authority.close(self.owner)
    def queue_create(self,p):
        plan=self.authority.take_create(self.owner,p)
        assert plan is not None
        row=dict(id="schedule-"+p.scope,kind="at",status="active",target=plan["target"],
            title=plan["title"],prompt=plan["prompt"],scheduledAt=plan["timing"]["at"],
            createdAt=utc(int(time.time()*1000)),updatedAt=utc(int(time.time()*1000)),involvedSessionIds=[p.session_id])
        assert self.authority.bind_created(self.owner,p,row)
        self.permits.append(p);self.rows[p.scope]=row;self.results[p.scope]="created";return True
    def queue_stop(self,p):
        self.authority.stop(self.owner,p);self.results[p.scope]="paused_future_only";return True
    def result(self,p):return self.results.get(p.scope)

class RootScheduleHost(unittest.TestCase):
    setUp=original.RootHost.setUp
    command=original.RootHost.command
    finish=original.RootHost.finish
    recent=original.RootHost.recent
    def setup_schedule(self,present):
        self.owner=self.h._independent_root
        self.assertTrue(self.owner.bind_schedule(self.link,present,port_factory=_SyntheticPort,zone="Asia/Shanghai"))
        self.s=self.owner.schedule
    def plan(self):
        self.due=int(time.time()*1000)+60000
        return dict(kind="schedule",title="虚构计划",goal="虚构文字任务",at=utc(self.due))
    def record(self):
        with sqlite3.connect(self.app.path) as db:
            if not db.execute("SELECT 1 FROM sqlite_master WHERE name='dot_schedule_owner'").fetchone():return []
            return db.execute("SELECT task_id,phase FROM dot_schedule_owner").fetchall()
    def test_actual_original_command_schedule_keeps_existing_foreground_and_explicit_stop(self):
        self.command("fictional actual work",dict(kind="delegate",goal="fictional first foreground"))
        old=self.h._dsh_task
        self.setup_schedule(lambda p,current:self.due+60000 if current() else None)
        self.command("明天安排虚构计划",self.plan())
        self.assertEqual(len(self.peers),1)
        self.assertIs(self.h._dsh_task,old);self.assertTrue(delegation.current(self.app,old))
        self.assertEqual(self.record()[0][1],"active")
        self.assertNotEqual(self.record()[0][0],old.task_id)
        snap=self.h.snapshot(native=True)
        self.assertIn("官方自动化中创建，尚未执行",snap["detail"])
        self.assertIn("schedule",self.m.inputs[-1]["payload"])
        self.command("解释虚构问题",dict(kind="reply",message="虚构普通回答"))
        self.assertEqual(self.record()[0][1],"active")
        self.command("停止虚构计划",dict(kind="stop_schedule",title="虚构计划"))
        self.assertEqual(self.record()[0][1],"revoked")
        self.assertIn("已暂停未来调度",self.h.snapshot(native=True)["detail"])
        self.assertEqual(len(self.peers),1)
        self.assertIs(self.h._dsh_task,old)
    def test_real_local_pending_and_delivery_brief_does_not_claim_verified_goal(self):
        from unittest.mock import patch
        self.setup_schedule(lambda p,c:self.due+60000 if c() else None)
        self.command("安排虚构计划",self.plan())
        permit=self.s.port.permits[0]
        self.assertIn("尚未执行",self.h.snapshot(native=True)["detail"])
        with patch("desktop.assistant.official_schedule_authority._now",lambda:self.due+10):
            r={"scheduleId":"schedule-"+permit.scope,"sessionId":permit.session_id,"messageId":"fictional-actual-delivery",
               "scheduledAt":utc(self.due),"deliveredAt":utc(self.due+1),"prompt":"虚构文字任务"}
            proof=self.s.authority.consume_delivery(self.owner,permit,r)
            self.assertIsNotNone(proof)
            self.s._brief_checked=0
            snap=self.h.snapshot(native=True)
            self.assertIn("结果待核对",snap["detail"])
            brief=snap["independentScheduleBriefs"][0]
            self.assertEqual(brief["status"],"delivered");self.assertFalse(brief["goalVerified"])
            self.assertNotIn(permit.scope,str(brief));self.assertNotIn(permit.session_id,str(brief))
            self.assertTrue(self.s.authority.settle(self.owner,proof,{"kind":"official-turn-end"},verified=False))
            self.s._brief_checked=0
            snap=self.h.snapshot(native=True)
            self.assertIn("实际结果仍待核对",snap["detail"])
            self.assertEqual(snap["independentScheduleBriefs"][0]["status"],"settled")
            self.assertFalse(snap["independentScheduleBriefs"][0]["goalVerified"])
    def test_denied_native_plan_does_not_create_or_displace(self):
        self.setup_schedule(lambda *_:None)
        self.command("请安排虚构计划",self.plan())
        self.assertEqual(self.record(),[]);self.assertEqual(self.peers,[])
        self.assertIsNone(self.h._dsh_task);self.assertIn("没有创建",self.h.detail)
    def test_actual_local_stop_during_held_native_review(self):
        entered=threading.Event();release=threading.Event()
        def present(p,current):
            entered.set();release.wait(3);return self.due+60000
        self.setup_schedule(present)
        self.m.results.append(self.plan())
        self.assertTrue(self.h.command(dict(kind="text",text="安排虚构计划")))
        try:
            self.assertTrue(entered.wait(2))
            self.assertEqual(self.h.phase,"awaiting_approval")
            tid=self.h.snapshot(native=True)["localReplyId"]
            self.assertTrue(self.h.command(dict(kind="stop",localReplyId=tid)))
        finally:release.set()
        self.finish();self.assertEqual(self.record(),[]);self.assertEqual(self.peers,[])
    def test_old_profile_epoch_during_native_review_cannot_create(self):
        def present(p,current):
            self.app.handle("记住：新虚构上下文")
            return self.due+60000
        self.setup_schedule(present)
        self.command("安排虚构计划",self.plan())
        self.assertEqual(self.record(),[])
        self.assertEqual(self.peers,[])

class RootScheduleVoice(unittest.TestCase):
    setUp=original.VoiceHost.setUp
    # Reuse actual original voice fixture setup/methods without rerunning the
    # unrelated whole original class here.
    open=original.VoiceHost.open
    say=original.VoiceHost.say
    def test_voice_original_asr_receipt_can_offer_explicit_schedule(self):
        m=original._Model()
        self.assertTrue(self.host.bind_independent_root(m,authorized=lambda:True,authorize_dsh=lambda *_:True,share_recent=True,share_task=True))
        due=int(time.time()*1000)+60000
        owner=self.host._independent_root
        self.assertTrue(owner.bind_schedule(self.host.dsh,lambda p,c:due+60000 if c() else None,port_factory=_SyntheticPort,zone="Asia/Shanghai"))
        self.open();m.results.append(dict(kind="schedule",title="虚构语音计划",goal="虚构长期文字目标",at=utc(due)))
        self.say()
        self.assertTrue(original.wait(lambda:self.host.phase=="done" and self.host._local_reply is None,3))
        self.assertEqual(self.tasks,[]);self.assertEqual(len(self.uploads),1)
        self.assertEqual(len(owner.schedule.port.permits),1)
        self.assertIn("官方自动化中创建，尚未执行",self.host.snapshot(native=True)["detail"])
