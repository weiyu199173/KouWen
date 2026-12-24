"""Real isolated SQLite/Host and private local HTTP. No SDK, device or API."""
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Event,Thread
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from desktop.assistant import Assistant,delegation,task_history
from desktop.host import Host,make_server
from desktop.qa.native_risk_card_support import ReadOnlyRiskHandler


class HistoryPages(unittest.TestCase):
    def setUp(self):
        self.folder=Path(self.enterContext(TemporaryDirectory()))
        self.app=Assistant(self.folder/'local-fiction.sqlite3')
        for i in range(45):
            self.seed('alpha',i)
            if i in (1,14,30):self.seed('beta',i)
        self.core=Host(self.app,dsh_project_name='alpha')
        self.addCleanup(self.core.begin_shutdown)

    def seed(self,project,i):
        task=delegation.start(self.app,project,'PRIVATE_FIXTURE_GOAL_'+str(i))
        ticket=task_history.begin(self.app,task,1,kind='text',receiver='deepseek')
        self.assertIsNotNone(ticket)
        if i%3==0:self.assertTrue(task_history.append(self.app,ticket,['accepted','handoff','reply']))
        elif i%3==1:self.assertTrue(task_history.append(self.app,ticket,['accepted','failed']))
        return task

    def recent(self):
        return self.core.snapshot()['dshTaskHistory']

    def payload(self,history):
        return dict(kind='dsh_history_page',scope=history['scope'],cursor=history['cursor'])

    def page(self,history):
        return self.core.task_history_page(self.payload(history))

    @staticmethod
    def ordinals(history):
        return [r['ordinal'] for r in history['records']]

    def test_actual_sqlite_three_pages_current_scope_new_insertion_does_not_skip_or_duplicate(self):
        original=self.app.path.read_bytes()
        first=self.recent()
        self.assertEqual(self.ordinals(first),list(range(45,25,-1)))
        self.assertEqual(first['cursor'],self.recent()['cursor'])  # stable latest poll
        old=first['cursor'];state=(self.core.phase,self.core.detail,self.core._dsh_task,self.core._local_reply)
        second=self.page(first)
        self.assertEqual(self.ordinals(second),list(range(25,5,-1)))
        self.assertIsNone(self.page(first))  # one-use token never reopens
        self.assertEqual(self.app.path.read_bytes(),original)  # paging is read-only
        # New entries do not use OFFSET or shift the previous explicit anchor.
        self.seed('alpha',46)
        self.assertEqual(self.ordinals(self.recent()),list(range(46,26,-1)))
        self.assertNotEqual(self.recent()['cursor'],old)
        third=self.page(second)
        self.assertEqual(self.ordinals(third),[5,4,3,2,1])
        self.assertFalse(third['hasMore']);self.assertNotIn('cursor',third)
        self.assertEqual(sum(len(p['records']) for p in (first,second,third)),45)
        serialized=json.dumps([first,second,third],ensure_ascii=False)
        for secret in ('PRIVATE_FIXTURE_GOAL','_before','_epoch',str(self.folder),'"beta"'):
            self.assertNotIn(secret,serialized)
        self.assertEqual((self.core.phase,self.core.detail,self.core._dsh_task,self.core._local_reply),state)
        self.assertIsNone(self.core._pet_preview.attempt)

    def test_old_cursor_and_pending_reads_retire_on_project_round_trip_and_external_forget(self):
        first=self.recent()
        actual=task_history.list_before
        def moved(*a,**kw):
            page=actual(*a,**kw)
            self.core.dsh_project='beta';self.core.dsh_project='alpha'
            return page
        with patch.object(task_history,'list_before',side_effect=moved):
            self.assertIsNone(self.page(first))
        next_view=self.recent()
        self.assertNotEqual(next_view['scope'],first['scope'])
        self.assertIsNone(self.page(first))
        def forgotten(*a,**kw):
            page=actual(*a,**kw)
            self.assertTrue(task_history.forget(self.app,'alpha'))
            return page
        with patch.object(task_history,'list_before',side_effect=forgotten):
            self.assertIsNone(self.page(next_view))
        self.assertIsNone(self.page(next_view))
        cleared=self.recent();self.assertNotEqual(cleared['scope'],next_view['scope'])
        self.assertEqual(cleared['records'],[]);self.assertNotIn('cursor',cleared)
        self.core.dsh_project='beta'
        self.assertEqual(len(self.recent()['records']),3)

    def test_failed_older_page_retires_view_and_other_unconsumed_token(self):
        first=self.recent();second=self.page(first)
        latest=self.recent()  # same scope, new latest token after first was spent
        self.assertNotEqual(latest['cursor'],first['cursor'])
        # Corrupt exactly one older record; do not skip/partially project.
        with sqlite3.connect(self.app.path) as db:
            db.execute("UPDATE observed_dsh_turn SET text_events='[]' WHERE scope='project:alpha' AND local_no=3")
        self.assertIsNone(self.page(second))
        self.assertIsNone(self.page(latest))
        fresh=self.recent()
        self.assertNotEqual(fresh['scope'],latest['scope'])
        self.assertEqual(self.ordinals(fresh),self.ordinals(first))
        # An arbitrary client integer, missing scope or unknown token is not a cursor.
        for bad in (dict(kind='dsh_history_page',scope=fresh['scope'],cursor=1),
                    dict(kind='dsh_history_page',scope=fresh['scope'],cursor='f'*32),
                    {**self.payload(fresh),'before':1}):
            self.assertIsNone(self.core.task_history_page(bad))
        self.assertIsNotNone(self.page(fresh))

    def test_concurrent_same_cursor_once_and_owner_without_scope_refused(self):
        first=self.recent();entered,release=Event(),Event();result=[]
        actual=task_history.list_before
        def delayed(*a,**kw):
            entered.set();release.wait(3);return actual(*a,**kw)
        with patch.object(task_history,'list_before',side_effect=delayed):
            thread=Thread(target=lambda:result.append(self.page(first)),daemon=True);thread.start()
            try:
                self.assertTrue(entered.wait(2))
                self.assertIsNone(self.page(first))
            finally:release.set();thread.join(3)
        self.assertEqual(len(result),1);self.assertIsNotNone(result[0])
        latest=self.recent()
        self.core._continuous_voice=SimpleNamespace(local_only=True)
        try:
            self.assertIsNone(self.page(latest))
        finally:self.core._continuous_voice=None

    def request(self,server,method,path,payload=None,token=True,origin=True):
        headers={'Content-Type':'application/json'}
        if token:headers['X-Xukong-Key']=server.token
        if origin:headers['Origin']=server.origin
        conn=HTTPConnection('127.0.0.1',server.server_port,timeout=3)
        try:
            conn.request(method,path,body=json.dumps(payload) if payload is not None else None,headers=headers)
            res=conn.getresponse()
            return res.status,json.loads(res.read())
        finally:conn.close()

    def test_authenticated_private_dedicated_route_and_readonly_risk_qa_never_enables_post(self):
        for risk in (False,True):
            if risk:
                srv=self.enterContext(ThreadingHTTPServer(('127.0.0.1',0),ReadOnlyRiskHandler))
                srv.core=self.core;srv.origin=f'http://127.0.0.1:{srv.server_port}';srv.token='fictional-session-token'
            else:srv=self.enterContext(make_server(self.core))
            thread=Thread(target=srv.serve_forever,args=(.02,),daemon=True);thread.start()
            try:
                status,state=self.request(srv,'GET','/api/state');self.assertEqual(status,200)
                payload=self.payload(state['dshTaskHistory'])
                self.assertEqual(self.request(srv,'POST','/api/task-history',payload,token=False)[0],404)
                self.assertEqual(self.request(srv,'POST','/api/task-history',payload,origin=False)[0],404)
                self.assertEqual(self.request(srv,'GET','/api/task-history')[0],404)
                if not risk:
                    self.assertEqual(self.request(srv,'POST','/api/command',payload)[0],409)
                    self.assertEqual(self.request(srv,'POST','/api/task-history',{**payload,'project':'beta'})[0],409)
                code,body=self.request(srv,'POST','/api/task-history',payload)
                if risk:self.assertEqual(code,409)
                else:
                    self.assertEqual(code,200);self.assertTrue(body['ok'])
                    self.assertEqual(self.ordinals(body['history']),list(range(25,5,-1)))
                    self.assertEqual(self.request(srv,'POST','/api/task-history',payload)[0],409)
            finally:srv.shutdown();thread.join(2)


if __name__=='__main__':unittest.main()
