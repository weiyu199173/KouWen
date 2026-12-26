"""Actual original Assistant + SQLite, fictional scope and official receipts."""
from datetime import datetime,timezone
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from .session import Assistant
from . import delegation
from .official_schedule_authority import OfficialScheduleAuthority

def utc(n):
    return datetime.fromtimestamp(n/1000,timezone.utc).isoformat(timespec="milliseconds").replace("+00:00","Z")

class Authority(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.app=Assistant(Path(self.tmp.name)/"state.sqlite3")
        self.owner=object();self.allowed=object();self.active=True;self.now=1890000000000
        self.clock=patch("desktop.assistant.official_schedule_authority._now",lambda:self.now)
        self.clock.start();self.addCleanup(self.clock.stop)
        self.a=OfficialScheduleAuthority(self.app,self.owner,
            approve=lambda who,t,approval,raw,expiry,restart:who is self.owner and approval is self.allowed and restart is False,
            current=lambda:self.active,verify_result=lambda *_:False)
        self.task=delegation.start(self.app,None,"fictional approved long goal")
        self.addCleanup(lambda:getattr(self.app,"_dsh_live_creator",None) and self.app._dsh_live_creator.close())
        self.due=self.now+60000;self.expires=self.due+60000
        self.s="session-"+"1"*32
        self.plan=dict(title="fictional task",prompt="fictional instruction",at=utc(self.due),expires_ms=self.expires,allow_restart=False,approval=self.allowed)
        self.row=dict(id="schedule-"+"a"*32,status="active",kind="at",target=dict(kind="session",sessionId=self.s),title=self.plan["title"],prompt=self.plan["prompt"],
            scheduledAt=self.plan["at"],createdAt=utc(self.now),updatedAt=utc(self.now),involvedSessionIds=[self.s])
    def prepare(self,**kw):
        return self.a.prepare(self.owner,self.task,session_id=self.s,**{**self.plan,**kw})
    def created(self):
        p=self.prepare();self.assertIsNotNone(p)
        self.assertIsNotNone(self.a.take_create(self.owner,p));self.assertTrue(self.a.bind_created(self.owner,p,self.row))
        return p
    def rcpt(self):
        return dict(scheduleId=self.row["id"],sessionId=self.s,messageId="fictional-msg",scheduledAt=utc(self.due),deliveredAt=utc(self.due+1),prompt=self.plan["prompt"])
    def test_explicit_prepare_no_replay_and_independent_foreground_successor(self):
        self.assertIsNone(self.prepare(approval=object()))
        self.assertIsNone(self.prepare(allow_restart=True))
        p=self.created()
        self.assertIsNone(self.a.take_create(self.owner,p))
        second=delegation.start(self.app,None,"fictional foreground successor")
        self.assertTrue(delegation.current(self.app,second));self.assertFalse(delegation.current(self.app,self.task))
        self.now=self.due+10
        proof=self.a.consume_delivery(self.owner,p,self.rcpt())
        self.assertIsNotNone(proof);self.assertTrue(self.a.delivery_current(self.owner,proof))
        self.assertIsNone(self.a.consume_delivery(self.owner,p,self.rcpt()))
        self.assertFalse(self.a.settle(self.owner,proof,{},verified=True))
        self.assertTrue(self.a.settle(self.owner,proof,{},verified=False))
        self.assertEqual(self.a.local_status(self.owner,p),"settled")
        self.assertFalse(self.a.delivery_current(self.owner,proof))
    def test_unknown_create_durable_no_late_adopt(self):
        p=self.prepare();self.assertIsNotNone(self.a.take_create(self.owner,p))
        self.assertTrue(self.a.create_unknown(self.owner,p));self.assertFalse(self.a.bind_created(self.owner,p,self.row))
        self.assertIsNone(self.a.take_create(self.owner,p))
        self.assertEqual(self.a.local_status(self.owner,p),"creation_unknown")
    def test_wrong_delivery_or_official_edit_never_grants(self):
        p=self.prepare();self.a.take_create(self.owner,p)
        self.assertFalse(self.a.bind_created(self.owner,p,{**self.row,"prompt":"changed"}))
        self.assertTrue(self.a.bind_created(self.owner,p,self.row))
        self.now=self.due+10
        for field,value in (("prompt","wrong"),("scheduledAt",utc(self.due+2)),("sessionId","foreign"),("scheduleId","foreign")):
            self.assertIsNone(self.a.consume_delivery(self.owner,p,{**self.rcpt(),field:value}))
        self.assertIsNone(self.a.consume_delivery(object(),p,self.rcpt()))
        self.assertIsNotNone(self.a.consume_delivery(self.owner,p,self.rcpt()))
    def test_stop_even_if_current_false_and_no_restart_adoption(self):
        p=self.created();self.active=False
        self.assertTrue(self.a.stop(self.owner,p));self.active=True
        self.now=self.due+10
        self.assertEqual(self.a.local_status(self.owner,p),"revoked")
        self.assertIsNone(self.a.consume_delivery(self.owner,p,self.rcpt()))
        fresh=OfficialScheduleAuthority(self.app,object(),approve=lambda *_:True,current=lambda:True,verify_result=lambda *_:True)
        self.assertIsNone(fresh.consume_delivery(fresh.owner,p,self.rcpt()))
    def test_replace_profile_no_late_write_or_restore(self):
        p=self.created();self.app.path.rename(self.app.path.with_suffix(".old.sqlite"))
        other=Assistant(self.app.path)
        self.assertFalse(self.a.stop(self.owner,p))
        self.assertIsNone(self.a.consume_delivery(self.owner,p,self.rcpt()))
        with delegation._db(other) as (db,_,__):
            self.assertIsNone(db.execute("SELECT 1 FROM sqlite_master WHERE name='dot_schedule_owner'").fetchone())
