"""Independent exact original Host unknown-Stop safety contracts.
No real provider, device or user archive.
"""
from threading import Event,current_thread
from unittest import TestCase, main
from unittest.mock import Mock,patch
from desktop.assistant import delegation
from desktop.assistant.public_search_wire import MODEL_PATH,_dump
from desktop.assistant.test_public_search_wire import stream,wire_body
from desktop.assistant import test_natural_host_prebind_gap_independent as existing
from desktop.qa import test_native_live_multi_root as fixture

class SingleStopIndependent(TestCase):
    setup_host=existing.HostPreBindGap.setup_host
    marks=existing.HostPreBindGap.marks
    wake=existing.HostPreBindGap.wake
    speak=existing.HostPreBindGap.speak
    wait=existing.HostPreBindGap.wait

    def test_single_bare_wake_no_budget_and_confirmed_stop_preserves_source(self):
        self.setup_host(False)
        self.wake()
        self.wait(lambda:not self.session.view()['awake'])
        self.assertEqual(self.session.view()['naturalAcceptedTurns'],0)
        self.assertEqual(self.access.report()['bound_turns'],0)
        first,release=Event(),Event();self.addCleanup(release.set);old=[]
        original=self.g.ask
        def held(*a,**kw):
            old.append(current_thread());first.set();release.wait(4)
            return original(*a,**kw)
        self.enterContext(patch.object(self.g,'ask',side_effect=held))
        self.wake('虚构完整目标')
        self.wait(first.is_set)
        self.wait(lambda:self.session.view()['naturalAcceptedTurns']==1)
        task=self.h._dsh_task
        self.assertEqual(self.access.report()['bound_turns'],1)
        self.assertTrue(self.h.command(dict(kind='dsh_stop',taskId=task.task_id,revision=task.revision)))
        self.assertIsNone(self.h._dsh_task)
        self.assertTrue(self.session.view()['listening'])
        self.assertFalse(self.session.view()['awake'])
        self.assertEqual(self.session.view()['naturalAcceptedTurns'],1)
        release.set()
        for thread in old:thread.join(2);self.assertFalse(thread.is_alive())
        self.assertEqual(self.access.report()['messages_attempted'],0)
        print('confirmed single Stop:',self.session.view()['status'], 'bound',self.access.report()['bound_turns'],'wire',self.access.report()['messages_attempted'])

    def test_single_unconfirmed_stop_must_not_resume_same_root(self):
        self.setup_host(False)
        first,release=Event(),Event();self.addCleanup(release.set);old=[];wire=[];asks=[]
        original=self.g.ask
        def held(*a,**kw):
            rev=kw['revision'];asks.append(rev)
            if rev==1:
                old.append(current_thread());first.set();release.wait(4)
            return original(*a,**kw)
        self.enterContext(patch.object(self.g,'ask',side_effect=held))
        def transport(host,port,**kw):
            self.assertEqual((host,port),('api.deepseek.com',443))
            c=Mock()
            def request(method,path,*,body,headers):
                self.assertEqual((method,path),('POST','/anthropic/v1/messages'))
                wire.append((method,path))
                c.getresponse.return_value=fixture.Response(stream(text='虚构回执'),'text/event-stream')
            c.request.side_effect=request
            return c
        self.enterContext(patch('desktop.assistant.public_search_wire.HTTPSConnection',side_effect=transport))
        def exchange(owner,request_id,content,admit,*,current,on_progress,revision,**kw):
            self.assertTrue(current());self.assertTrue(admit());t=self.access._active
            self.access._relay._request(MODEL_PATH,t.token,_dump(wire_body(content['goal'])))
            return '从未核实旧Stop继任的虚构答复'
        self.enterContext(patch.object(self.g,'_exchange',side_effect=exchange))
        self.wake('虚构已接受但未发送的目标')
        self.wait(first.is_set);self.wait(lambda:self.session.view()['naturalAcceptedTurns']==1)
        old_root=self.h._dsh_task
        with patch.object(delegation,'revoke',return_value=False):
            self.assertFalse(self.h.command(dict(kind='dsh_stop',taskId=old_root.task_id,revision=old_root.revision)))
        state=self.session.view();self.assertEqual(state['status'],'stop_unconfirmed')
        self.assertEqual(self.access.report()['bound_turns'],1);self.assertEqual(self.access.report()['messages_attempted'],0)
        release.set()
        for thread in old:thread.join(2);self.assertFalse(thread.is_alive())
        # If a retired source is safely closed, late awake/final must reject.
        if not state['listening']:
            n,start,onset,end=self.marks()
            self.assertFalse(self.session.on_onset(self.source,n,onset))
        else:
            # The single source actually stays live. A genuine new wake is
            # provided, but no new permission or confirmed shared Stop.
            self.wake('虚构试图接续的完整指令')
            self.wait(lambda:self.session.view()['naturalReplies']==1 or self.session.view()['status'] in ('pause_unconfirmed','unconfirmed','batch_exhausted','stop_unconfirmed'))
        now=self.h.snapshot();r=self.access.report()
        print('unknown single Stop:',{'listeningAfterUnknown':state['listening'],'firstState':state['status'],
            'accepted':self.session.view()['naturalAcceptedTurns'],'bound':r['bound_turns'],
            'attempted':r['messages_attempted'],'validated':r['messages_validated'],
            'asks':asks,'replySource':now.get('replySource'),
            'sameRoot':bool(self.h._dsh_task and self.h._dsh_task.task_id==old_root.task_id),
            'revision':self.h._dsh_task.revision if self.h._dsh_task else None})
        self.assertEqual(wire,[],'unconfirmed Stop must close further task effects; no real network is used by this test')
        self.assertEqual(r['messages_attempted'],0)

    def test_multi_unknown_stop_does_not_auto_retry_shared_revoke_or_promote_receipt(self):
        self.setup_host(True)
        first,release=Event(),Event();self.addCleanup(release.set);old=[]
        original_ask=self.g.ask
        def held(*a,**kw):
            old.append(current_thread());first.set();release.wait(4)
            return original_ask(*a,**kw)
        self.enterContext(patch.object(self.g,'ask',side_effect=held))
        self.wake('虚构完整目标')
        self.wait(first.is_set);self.wait(lambda:self.session.view()['naturalAcceptedTurns']==1)
        task=self.h._dsh_task
        original=delegation.revoke;calls=[]
        def first_unknown(*a,**kw):
            calls.append(True)
            if len(calls)==1:return False
            return original(*a,**kw)
        with patch.object(delegation,'revoke',side_effect=first_unknown):
            result=self.h.command(dict(kind='dsh_stop',taskId=task.task_id,revision=task.revision))
            self.assertFalse(result)
            release.set()
            self.assertTrue(self.session.join(3))
            for th in old:th.join(3);self.assertFalse(th.is_alive())
            print('unknown multi Stop:',{'originalStopAck':result,'revokeCalls':len(calls),'phase':self.h.phase,
                'taskRetained':self.h._dsh_task is task,'accepted':self.session.view()['naturalAcceptedTurns'],
                'bound':self.access.report()['bound_turns'],'wire':self.access.report()['messages_attempted']})
            self.assertEqual(len(calls),1,'source teardown must not repeat an unknown shared Stop')
            self.assertEqual(self.h.phase,'error')
            self.assertIs(self.h._dsh_task,task)
            self.assertFalse(self.session.view()['listening'])
            self.assertEqual(self.session.view()['naturalAcceptedTurns'],1)
            self.assertEqual(self.access.report()['bound_turns'],1)
            self.assertEqual(self.access.report()['messages_attempted'],0)
            # The user may explicitly try again, unlike automatic teardown.
            self.assertTrue(self.h.command(dict(kind='dsh_stop',taskId=task.task_id,revision=task.revision)))
            self.assertEqual(len(calls),2)
            self.assertIsNone(self.h._dsh_task)
            self.assertEqual(self.h.phase,'done')
            self.assertFalse(self.session.view()['listening'])

if __name__=='__main__':main()

