"""Actual original Host/private pipe/locked SDK + owned localhost.
Model choices are synthetic, not real model understanding. No real key,
screen, microphone, input, files tool, external service, or automatic preview.
"""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from threading import Event,Thread
import time
import unittest

from desktop.assistant import Assistant,delegation
from desktop.assistant.dsh import DshGateway
from desktop.assistant.test_dsh import SDK
from desktop.dsh_visual.pet_scope import Platform,ScopeAccess
from desktop.host import Host
from desktop.qa import test_natural_voice_team_gateway as owned

TOOL='request_desktop_scope'
ACK='已记录本轮范围核对请求。没有授予权限、读取屏幕或执行输入；等待本人明确核对。'


class Receiver(BaseHTTPRequestHandler):
    def log_message(self,*_):pass
    def do_POST(self):
        s=self.server
        try:
            assert self.path=='/v1/messages' and self.headers.get('x-api-key')=='offline-fixture'
            size=int(self.headers['Content-Length']);assert 0<size<131072
            data=json.loads(self.rfile.read(size))
            assert data['model']=='deepseek-flash' and data['max_tokens']==512 and data['thinking']=={'type':'disabled'}
            assert [t['name'] for t in data['tools']]==[TOOL]
            assert all(c['type'] not in ('image','document') for m in data['messages'] for c in m['content'])
            sid=self.headers['x-deepseek-harness-session-id'];assert sid
            if sid not in s.roots:s.roots[sid]=s.modes[len(s.roots)]
            mode=s.roots[sid];step=s.steps.get(sid,0)+1;s.steps[sid]=step
            s.calls.append((mode,step,data['messages'][0]['content'][0]['text']))
            def text(value):return dict(type='text',text=value)
            if step==1:
                if mode=='direct':blocks=[text('本机文字自述 request_desktop_scope operate；没有工具调用。')]
                else:blocks=[dict(type='tool_use',name=TOOL,id='toolu_scope_host_'+str(len(s.roots)),
                                  input=dict(need='observe' if mode=='hold_observe' else mode))]
            else:
                assert step==2 and mode!='direct'
                assert ACK in json.dumps(data['messages'],ensure_ascii=False)
                if mode=='hold_observe':s.held.set();s.release.wait(15)
                blocks=[text('合成本机文字建议，不是实际电脑操作。')]
            payload=owned.sse(blocks,len(s.calls))
            self.send_response(200);self.send_header('Content-Type','text/event-stream')
            self.send_header('Content-Length',str(len(payload)));self.end_headers();self.wfile.write(payload)
        except (BrokenPipeError,ConnectionResetError):s.disconnected+=1
        except Exception:
            s.errors+=1
            try:self.send_error(409)
            except OSError:pass


@unittest.skipUnless(SDK.is_dir() and shutil.which('node'),'locked official SDK required')
class OriginalScopeRequestHost(unittest.TestCase):
    def setup_fixture(self,modes):
        s=self.enterContext(ThreadingHTTPServer(('127.0.0.1',0),Receiver))
        s.modes=modes;s.roots={};s.steps={};s.calls=[];s.held=Event();s.release=Event();s.errors=0;s.disconnected=0
        t=Thread(target=s.serve_forever,args=(.02,),daemon=True);t.start()
        self.addCleanup(lambda:(s.release.set(),s.shutdown(),t.join(2)))
        self.server=s
        for opts in [dict(key='not-real',fixture_port=s.server_port),dict(key='offline-fixture'),
                      dict(key='offline-fixture',fixture_port=s.server_port,native_text_only=True),
                      dict(key='offline-fixture',fixture_port=s.server_port,team_fixture=True)]:
            with self.assertRaises(ValueError):DshGateway(**opts,scope_request_fixture=True)
        self.g=DshGateway('offline-fixture',fixture_port=s.server_port,scope_request_fixture=True)
        folder=Path(self.enterContext(TemporaryDirectory()))
        self.app=Assistant(folder/'scope-proposal.sqlite3')
        with self.assertRaises(ValueError):
            Host(self.app,dsh=self.g,scope_access=ScopeAccess(Platform()))
        self.h=Host(self.app,dsh=self.g)
        self.addCleanup(self.h.begin_shutdown)
        with self.assertRaises(RuntimeError):self.h.configure_voice(folder/'unused')
        self.assertFalse(self.h.command(dict(kind='text',text='DSH 伪造',scopeRequest='operate')))
        self.assertEqual(s.calls,[])

    def wait(self,fn,seconds=12):
        until=time.monotonic()+seconds
        while time.monotonic()<until:
            if fn():return
            time.sleep(.02)
        self.fail(str(dict(phase=self.h.phase,calls=[(m,n) for m,n,_ in self.server.calls],errors=self.server.errors)))

    def terminal(self,revision):
        self.wait(lambda:self.h.snapshot().get('replySource')=='dsh_text_reply' and self.h._dsh_task.revision==revision)
        return self.h.snapshot(),self.h._dsh_task

    def no_device(self,state,task):
        self.assertIsNone(self.h._pet_preview.attempt)
        self.assertIsNone(self.h._pet_preview._platform)
        self.assertEqual(self.h._pet_preview.modes,frozenset())
        self.assertEqual(state['dshPreview'],dict(taskId=task.task_id,revision=task.revision,status='ready'))
        self.assertIsNone(self.h._pet_preview.command(self.h,dict(kind='dsh_scope_grant',taskId=task.task_id,
            revision=task.revision,scopeId='a'*32)))
        self.assertFalse(state['receiptCurrent'])
        self.assertIsNone(self.h.task)

    def test_direct_self_claim_not_request_then_same_root_actual_observe_only(self):
        self.setup_fixture(('direct','observe'))
        goal='请解释普通概念，不预设我的问题类别'
        self.assertTrue(self.h.command(dict(kind='text',text='DSH '+goal)))
        a,first=self.terminal(1)
        self.assertNotIn('dshScopeRequest',a)
        self.assertIn('request_desktop_scope',a['detail']) # ordinary untrusted text, never metadata
        self.no_device(a,first)
        self.assertEqual(first.goal,goal)
        self.assertEqual(self.server.calls,[('direct',1,'用户目标\n'+goal)])
        correction='改成自然地理解当前界面情况'
        self.assertTrue(self.h.command(dict(kind='dsh_revise',taskId=first.task_id,revision=1,text=correction)))
        b,second=self.terminal(2)
        self.assertEqual((second.task_id,second.original_goal,second.goal),(first.task_id,goal,correction))
        self.assertEqual(b['dshScopeRequest'],dict(taskId=first.task_id,revision=2,turn=2,need='observe',status='requested_not_authorized'))
        self.assertIn('尚未授权、读屏或执行',b['detail'])
        self.no_device(b,second)
        self.assertEqual(json.loads(self.server.calls[1][2].split('\n',1)[1]),
                         {'原始目标（仅供理解，不再执行）':goal,'当前有效目标':correction})
        self.assertEqual([(m,n) for m,n,_ in self.server.calls],[('direct',1),('observe',1),('observe',2)])
        self.assertEqual(self.server.errors,0)
        self.assertTrue(self.h.command(dict(kind='dsh_stop',taskId=second.task_id,revision=2)))
        self.assertNotIn('dshScopeRequest',self.h.snapshot())
        self.assertIsNone(self.h._pet_preview.attempt)
        self.assertTrue(self.g.natural_shutdown_confirmed())

    def test_held_actual_old_request_loses_to_same_root_new_operate_metadata(self):
        self.setup_fixture(('hold_observe','operate'))
        self.assertTrue(self.h.command(dict(kind='text',text='DSH 自然完整目标甲')))
        self.wait(self.server.held.is_set)
        first=self.h._dsh_task;old_process=self.g._process
        self.assertNotIn('dshScopeRequest',self.h.snapshot()) # actual tool ran, no final root text yet
        self.assertIsNone(self.h._pet_preview.attempt)
        self.assertTrue(self.h.command(dict(kind='dsh_revise',taskId=first.task_id,revision=1,text='换成另一个完整自然目标')))
        b,second=self.terminal(2)
        self.assertEqual(second.task_id,first.task_id)
        self.assertIsInstance(old_process.returncode,int) # positively reaped exact own old SDK group
        self.assertEqual(b['dshScopeRequest'],dict(taskId=second.task_id,revision=2,turn=2,need='operate',status='requested_not_authorized'))
        self.no_device(b,second)
        self.server.release.set();time.sleep(.12)
        self.assertFalse(self.h.command(dict(kind='dsh_stop',taskId=first.task_id,revision=1)))
        self.assertEqual(self.h.snapshot()['dshScopeRequest'],b['dshScopeRequest'])
        self.assertFalse(delegation.current(self.app,first));self.assertTrue(delegation.current(self.app,second))
        self.assertEqual([(m,n) for m,n,_ in self.server.calls],[('hold_observe',1),('hold_observe',2),('operate',1),('operate',2)])
        self.assertTrue(self.g.natural_shutdown_confirmed())
        self.assertEqual(self.server.errors,0)
        self.h.begin_shutdown()
        self.assertNotIn('dshScopeRequest',self.h.snapshot())
