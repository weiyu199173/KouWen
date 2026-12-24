"""Private gateway/owned fake Team source; no Host/UI or actual user audio.

The original DshGateway and official locked SDK really use two owned 127
receivers. Synthetic model decisions (not a task classifier) choose direct
or real internal Team tool calls. Two revision tickets share reserved20.
"""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import json
import shutil
from threading import Event,Thread
import time
import unittest

from desktop.assistant.dsh import DshGateway
from desktop.assistant.natural_team_fixture import NaturalTeamFixtureAccess
from desktop.assistant.test_dsh import SDK

ROOT='a'*32
TOOLS=['subagent','team_task_create','team_task_get','team_task_list','team_task_update']

def sse(blocks,serial):
    events=[dict(type='message_start',message=dict(id='msg_voice_gateway_'+str(serial),model='deepseek-flash',
                                               usage=dict(input_tokens=3,output_tokens=0)))]
    for i,b in enumerate(blocks):
        tool=b['type']=='tool_use'
        events.extend([dict(type='content_block_start',index=i,content_block={**b,'input':{}} if tool else dict(type='text',text='')),
                    dict(type='content_block_delta',index=i,delta=dict(type='input_json_delta',partial_json=json.dumps(b['input'])) if tool else dict(type='text_delta',text=b['text'])),
                    dict(type='content_block_stop',index=i)])
    events.extend([dict(type='message_delta',delta=dict(stop_reason='tool_use' if any(b['type']=='tool_use' for b in blocks) else 'end_turn'),usage=dict(output_tokens=3)),
                dict(type='message_stop')])
    return ''.join(f"event: {e['type']}\ndata: {json.dumps(e,ensure_ascii=False)}\n\n" for e in events).encode()


class TeamReceiver(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_POST(self):
        s=self.server
        try:
            assert self.path=='/v1/messages'
            if not s.access.attempt(s):
                s.rejected+=1;self.send_error(409);return
            size=int(self.headers['Content-Length']);assert 0<size<=262144
            body=json.loads(self.rfile.read(size))
            assert body['model']=='deepseek-flash' and body['max_tokens']==512 and body['thinking']=={'type':'disabled'}
            assert self.headers.get('x-api-key')=='offline-fixture'
            assert sorted(t['name'] for t in body['tools'])==TOOLS
            assert all(b['type'] not in ('image','document') for m in body['messages'] for b in m['content'])
            sid=self.headers.get('x-deepseek-harness-session-id');assert isinstance(sid,str) and sid
            if s.root is None:s.root=sid
            n=s.steps.get(sid,0)+1;s.steps[sid]=n
            summary=json.dumps(body['messages'],ensure_ascii=False)
            s.calls.append((sid==s.root,n,summary))
            def use(tool,args):return dict(type='tool_use',name=tool,id='toolu_gateway_fixture_'+str(len(s.calls)),input=args)
            def text(value):return dict(type='text',text=value)
            # Scenario controls the synthetic MODEL, not the gateway or user
            # wording. Official Team task/subagent services really run below.
            if sid==s.root:
                if s.mode in ('direct','hold_direct'):
                    assert n==1
                    if s.mode=='hold_direct':s.held.set();s.release.wait(15)
                    blocks=[text('本机虚构直接答复')]
                elif n==1:blocks=[use('team_task_create',dict(subject='合成内部核对',description='文字核对',write_scopes=[]))]
                elif n==2:blocks=[use('subagent',dict(name='reviewer',description='合成文字审阅',prompt='GATEWAY_CHILD 仅本机合成文字核对。'))]
                elif 'GATEWAY_CHILD_DONE' in summary:blocks=[text('GATEWAY_ROOT_REVIEW_COMPLETE')]
                else:blocks=[text('本机子任务仍在途，未完成')]
            else:
                assert 'GATEWAY_CHILD' in summary
                if n==1:blocks=[use('team_task_update',dict(task_id='task-1',expected_revision=1,action='claim'))]
                elif n==2:
                    if s.mode=='hold':
                        s.held.set();s.release.wait(15)
                    blocks=[use('team_task_update',dict(task_id='task-1',expected_revision=2,action='complete'))]
                elif n==3:blocks=[text('GATEWAY_CHILD_DONE')]
                else:raise ValueError('unexpected child turn')
            payload=sse(blocks,len(s.calls))
            self.send_response(200);self.send_header('Content-Type','text/event-stream')
            self.send_header('Content-Length',str(len(payload)));self.end_headers();self.wfile.write(payload)
        except (BrokenPipeError,ConnectionResetError):s.disconnected+=1
        except Exception:
            s.errors+=1
            try:self.send_error(409)
            except OSError:pass


@unittest.skipUnless(SDK.is_dir() and shutil.which('node'),'locked official SDK required')
class GatewayVoiceTeam(unittest.TestCase):
    def setup_fixture(self,modes):
        receivers=[]
        for mode in modes:
            s=self.enterContext(ThreadingHTTPServer(('127.0.0.1',0),TeamReceiver))
            s.mode=mode;s.root=None;s.steps={};s.calls=[];s.rejected=0;s.errors=0;s.disconnected=0
            s.held=Event();s.release=Event();receivers.append(s)
        self.servers=tuple(receivers)
        self.access=NaturalTeamFixtureAccess(self.servers,deadline=time.monotonic()+100)
        self.addCleanup(self.access.close)
        for s in receivers:
            s.access=self.access
            thread=Thread(target=s.serve_forever,args=(.02,),daemon=True);thread.start()
            self.addCleanup(lambda srv=s,t=thread:(srv.release.set(),srv.shutdown(),t.join(2)))
        self.g=DshGateway('offline-fixture',native_text_only=True,natural_team_access=self.access)
        self.addCleanup(self.g.reset)
        self.owner=object();self.live={1:True,2:True,3:True};self.admits=[];self.progress=[];self.views={1:[],2:[],3:[]}

    def ask(self,revision,goal,task=ROOT):
        def admit():self.admits.append(revision);return self.live[revision]
        return self.g.ask(self.owner,str(revision)*24,goal,admit,
            task_id=task,revision=revision,current=lambda:self.live[revision],
            on_progress=lambda stage:self.progress.append((revision,stage)),
            team_turn=revision,on_team_progress=lambda view:self.views[revision].append(view))

    def wait(self,fn,seconds=12):
        until=time.monotonic()+seconds
        while time.monotonic()<until:
            if fn():return
            time.sleep(.02)
        self.fail(str(dict(report=self.access.report(),steps=[list(s.steps.values()) for s in self.servers],
                           errors=[s.errors for s in self.servers])))

    def assert_tree(self,rev,children,tasks):
        tree=self.views[rev][-1]
        self.assertEqual((tree['source'],tree['taskId'],tree['revision'],tree['turn'],tree['status']),
                         ('dsh_voice_team_fixture',ROOT,rev,rev,'fixture-complete'))
        self.assertEqual((len(tree['children']),len(tree['teamTasks'])),(children,tasks))
        self.assertEqual(tree['events'][-1]['stage'],'root_complete')
        if children:
            self.assertEqual([e['stage'] for e in tree['events'] if e.get('childId')=='child-1'],
                             ['child_created','child_working','child_settled'])
            self.assertEqual([e['stage'] for e in tree['events'] if e.get('teamTaskId')=='task-1'],
                             ['task_pending','task_working','task_completed'])
            self.assertEqual(tree['teamTasks'][0]['ownerId'],'child-1')
            self.assertIn('root_review',[e['stage'] for e in tree['events']])
        else:self.assertEqual([e['stage'] for e in tree['events']],['root_received','root_step','root_complete'])

    def close(self):
        self.g.reset();self.assertTrue(self.g.natural_shutdown_confirmed());self.access.close()

    def test_exact_gateway_direct_and_actual_one_child_same_root_budget(self):
        self.setup_fixture(('direct','team'))
        self.assertEqual(self.ask(1,'用简单语言解释树荫与日照'),'本机虚构直接答复')
        self.assert_tree(1,0,0)
        first=self.g._process
        self.assertEqual(len(self.servers[0].calls),1)
        self.assertIn('用简单语言解释树荫与日照',self.servers[0].calls[0][2])
        self.assertFalse(self.access.attempt(self.servers[0]))
        self.assertEqual(self.ask(2,'改口，整理一份虚构读书安排'),'GATEWAY_ROOT_REVIEW_COMPLETE')
        self.assert_tree(2,1,1)
        self.assertIsInstance(first.returncode,int) # original group gate positively reaped predecessor before next
        self.assertIn('改口，整理一份虚构读书安排',self.servers[1].calls[0][2])
        self.assertEqual(len(self.servers[1].steps),2)
        self.assertEqual(self.admits,[1,2])
        self.assertEqual(self.access.report()['reservedStreams'],20)
        self.assertEqual(self.access.report()['received'],sum(len(s.calls) for s in self.servers))
        self.assertLessEqual(self.access.report()['received'],20)
        for task,rev in ((ROOT,3),('b'*32,1)):
            with self.assertRaises(ValueError):self.ask(rev,'越界第三轮或新根',task)
        self.assertEqual(self.admits,[1,2])
        self.assertEqual([s.errors for s in self.servers],[0,0])
        self.g.reset_task(ROOT,1)
        self.assertEqual(self.g._scope,(ROOT,2)) # old exact Stop cannot affect successor
        self.close()

    def test_actual_child_inflight_retired_scope_cannot_contaminate_successor(self):
        self.setup_fixture(('hold','direct'))
        old_answer=[];old_error=[]
        def old():
            try:old_answer.append(self.ask(1,'为虚构故事作一次内部审阅'))
            except Exception as e:old_error.append(type(e).__name__)
        thread=Thread(target=old,daemon=True);thread.start()
        self.addCleanup(lambda:(self.servers[0].release.set(),thread.join(3)))
        first,second=self.servers
        self.wait(first.held.is_set)
        self.wait(lambda:self.views[1] and any(t['status']=='in_progress' for t in self.views[1][-1]['teamTasks']))
        old_process=self.g._process
        self.live[1]=False;self.g.reset_task(ROOT,1)
        self.assertFalse(self.access.attempt(first))
        # Preserve exact original same-root version, but only after the
        # entire old self-owned SDK group is known inactive.
        self.assertEqual(self.ask(2,'改成一段简单直接文字说明'),'本机虚构直接答复')
        self.assert_tree(2,0,0)
        self.assertIsInstance(old_process.returncode,int)
        first.release.set();thread.join(3)
        self.assertFalse(thread.is_alive());self.assertEqual(old_answer,[]);self.assertTrue(old_error)
        self.assertFalse(any(v['status']=='fixture-complete' for v in self.views[1]))
        self.assertEqual(self.access.report()['reservedStreams'],20)
        self.assertEqual(self.access.report()['received'],sum(len(s.calls) for s in self.servers))
        self.assertFalse(self.access.attempt(first))
        self.assertEqual(self.admits,[1,2])
        self.g.reset_task(ROOT,1)
        self.assertEqual(self.g._scope,(ROOT,2))
        self.close()

    def test_independent_capability_close_vetoes_actual_late_pipe_despite_live_caller(self):
        self.setup_fixture(('hold_direct','direct'))
        answers=[];errors=[]
        def old():
            try:answers.append(self.ask(1,'完整虚构直接文字目标'))
            except Exception as e:errors.append(type(e).__name__)
        thread=Thread(target=old,daemon=True);thread.start()
        self.addCleanup(lambda:(self.servers[0].release.set(),thread.join(3)))
        first,second=self.servers
        self.wait(first.held.is_set)
        self.assertTrue(self.live[1])
        # Independent capability withdrawal wins even if no external witness
        # has seen it yet. The already-received reply is allowed to be late.
        self.access.close()
        first.release.set();thread.join(5)
        self.assertFalse(thread.is_alive())
        self.assertEqual(answers,[]);self.assertTrue(errors);self.assertTrue(self.live[1])
        self.assertFalse(any(v['status']=='fixture-complete' for v in self.views[1]))
        self.assertTrue(self.g.natural_shutdown_confirmed())
        self.assertEqual(len(first.calls),1);self.assertEqual(len(second.calls),0)
        self.assertEqual(self.access.report()['received'],1)
        with self.assertRaises(ValueError):self.ask(2,'关闭后不能继续')


class UnknownGroupFence(unittest.TestCase):
    def test_observed_direct_event_but_unsettled_group_blocks_successor_and_retains_budget(self):
        a=self.enterContext(ThreadingHTTPServer(('127.0.0.1',0),TeamReceiver))
        b=self.enterContext(ThreadingHTTPServer(('127.0.0.1',0),TeamReceiver))
        access=NaturalTeamFixtureAccess((a,b),deadline=time.monotonic()+30)
        g=DshGateway('offline-fixture',native_text_only=True,natural_team_access=access)
        t=access.bind((ROOT,1),'1'*24,1,lambda:True)
        access.finish(t)
        # Trusted injection of unresolved own-session cleanup: a completion
        # event set is NOT group inactivity, and no actual process is killed.
        pending=object();event=Event();event.set();g._draining[pending]=event
        spawn=[];admit=[]
        g._start=lambda:spawn.append(True)
        try:
            with self.assertRaisesRegex(RuntimeError,'Previous worker exit unconfirmed'):
                g.ask(object(),'2'*24,'新修订',lambda:admit.append(True) or True,
                      task_id=ROOT,revision=2,team_turn=2,current=lambda:True,on_team_progress=lambda view:None)
            self.assertFalse(g.natural_shutdown_confirmed(.1))
            self.assertEqual(spawn,[]);self.assertEqual(admit,[])
            self.assertEqual(access.report(),dict(boundTurns=2,reservedStreams=20,reservedChildren=2,reservedTasks=2,received=0))
            with self.assertRaises(ValueError):
                g.ask(object(),'3'*24,'第三轮',lambda:True,task_id=ROOT,revision=3,team_turn=3,current=lambda:True,on_team_progress=lambda view:None)
        finally:
            # Remove ONLY the synthetic test witness; no real process or signal.
            g._draining.pop(pending,None);g.reset();access.close()


class VoicePrivateObservation(unittest.TestCase):
    def test_source_and_lifecycle_exactly_distinguish_direct_and_team(self):
        from copy import deepcopy
        from desktop.assistant.team_observation import normalize_team
        source='dsh_voice_team_fixture'
        def check(raw):return normalize_team(raw,ROOT,1,1,source=source)
        def events(items):
            return [dict(sequence=i+1,stage=stage,**fields) for i,(stage,fields) in enumerate(items)]
        direct=dict(schema=1,source=source,taskId=ROOT,revision=1,turn=1,status='fixture-complete',
            root=dict(id='lead',state='settled'),children=[],teamTasks=[],projectionIncomplete=False,
            events=events([('root_received',{}),('root_step',{}),('root_complete',{})]))
        self.assertIsNotNone(check(direct))
        # Existing strict local Team cannot claim ordinary zero-node final.
        old={**direct,'source':'dsh_local_fixture'}
        self.assertIsNone(normalize_team(old,ROOT,1,1))
        fake=deepcopy(direct);fake['events']=events([('root_received',{}),('root_step',{}),('root_review',{}),('root_complete',{})])
        self.assertIsNone(check(fake))
        child=dict(childId='child-1')
        task=lambda revision:dict(teamTaskId='task-1',teamTaskRevision=revision)
        stages=[('root_received',{}),('root_step',{}),('task_pending',task(1)),
                ('child_created',child),('child_working',child),('task_working',task(2)),
                ('task_completed',task(3)),('child_settled',child),('root_review',{}),('root_complete',{})]
        team=deepcopy(direct);team.update(children=[dict(id='child-1',state='settled',taskIds=['task-1'])],
            teamTasks=[dict(teamTaskId='task-1',teamTaskRevision=3,status='completed',ownerId='child-1',blockedBy=[],ready=False)],
            events=events(stages))
        self.assertIsNotNone(check(team))
        bad=deepcopy(team);bad['teamTasks'][0]['ownerId']='lead';bad['children'][0]['taskIds']=[]
        self.assertIsNone(check(bad))
        bad=deepcopy(team);bad['events']=events([(k,v) for k,v in stages if k!='child_working'])
        self.assertIsNone(check(bad))
        bad=deepcopy(team);bad['teamTasks'][0]['teamTaskRevision']=2
        bad['events']=events([(k,task(2) if k=='task_completed' else v) for k,v in stages if k!='task_working'])
        self.assertIsNone(check(bad))
        bad=deepcopy(team);bad['teamTasks'][0]['teamTaskRevision']=4
        bad['events']=events(stages[:-1]+[('task_update',task(4)),stages[-1]])
        self.assertIsNone(check(bad))
