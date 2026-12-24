"""Bound voice revisions can be retired before reaching the existing relay.

Only actual local capability/relay code + a fixed in-process HTTPS substitute.
No key from a person, real network, SDK, microphone, or desktop.
"""
from dataclasses import replace
import json
import ssl
from threading import Event,current_thread
import time
import unittest
from unittest.mock import Mock,patch

from desktop.assistant.natural_dsh import NaturalDshAccess
from desktop.assistant.public_search_wire import (
    MODEL_PATH,PublicSearchContext,PublicSearchRelay,PublicSearchUnavailable,_dump)
from desktop.assistant.test_public_search_wire import stream,wire_body
from desktop.qa.test_native_live_multi_root import ROOTS,REQS,SYNTHETIC_KEY,Response
from desktop.qa import test_native_live_multi_root as live_fixture


def correction(original,current):
    return json.dumps({'原始目标（仅供理解，不再执行）':original,'当前有效目标':current},ensure_ascii=False)


class BindingGap(unittest.TestCase):
    def setUp(self):
        self.calls=[]
        def transport(host,port,**kw):
            self.assertEqual((host,port),('api.deepseek.com',443))
            self.assertTrue(kw['context'].check_hostname)
            self.assertEqual(kw['context'].verify_mode,ssl.CERT_REQUIRED)
            response=Mock()
            def request(method,path,*,body,headers):
                self.assertEqual((method,path),('POST','/anthropic/v1/messages'))
                self.assertEqual(headers['x-api-key'],SYNTHETIC_KEY)
                self.calls.append(json.loads(body))
                response.getresponse.return_value=Response(stream(text='合成文字答复'),'text/event-stream')
            response.request.side_effect=request
            return response
        self.enterContext(patch('desktop.assistant.public_search_wire.HTTPSConnection',side_effect=transport))
        # No listening socket is needed for these actual capability calls.
        self.enterContext(patch('socket.socket',side_effect=AssertionError('no network')))
        self.a=None

    def make_access(self,multi=False):
        a=self.a=NaturalDshAccess(SYNTHETIC_KEY,deadline=time.monotonic()+60,confirmed=True,
            search_allowed=False,allow_new_roots=multi,confirmed_new_roots=multi)
        a._relay.port=12345  # only structural presence; no socket/real service
        self.addCleanup(a.__exit__,None,None,None)
        return a

    def bind(self,root,revision,request,goal,successor=None):
        a=self.a
        t=a.bind(goal,(root,revision),request,lambda:True,successor=successor)
        self.assertTrue(a.admit(t))
        return t

    def message(self,t):
        return self.a._relay._request(MODEL_PATH,t.token,_dump(wire_body(t.goal,grant=False)))

    def retire(self,t):
        self.a.revoke(t.scope[:2]);self.a.finish(t)

    def assert_retired(self,*grants):
        for t in grants:
            self.assertIsNone(self.a.context(t.token))
            with self.assertRaises(PublicSearchUnavailable):self.message(t)

    def test_same_root_middle_bound_but_never_wire_still_allows_current_third_revision(self):
        a=self.make_access()
        one=self.bind(ROOTS[0],1,REQS[0],'本机合成起始目标')
        self.message(one);self.retire(one)
        middle=self.bind(ROOTS[0],2,REQS[1],correction('原任务','第一处完整改口'))
        self.retire(middle)
        self.assertEqual(a.report()['bound_turns'],2)
        self.assertEqual(a.report()['messages_attempted'],1)
        final=self.bind(ROOTS[0],3,REQS[2],correction('原任务','第二处完整改口'))
        self.assert_retired(one,middle)
        self.message(final)
        self.assertIn('合成文字答复',a.complete(final,'合成文字答复'));a.finish(final)
        self.assertEqual(a.report()['bound_turns'],3)
        self.assertEqual(a.report()['messages_attempted'],2)
        self.assertEqual(a.report()['messages_validated'],2)
        self.assertEqual(a.report()['search_attempted'],0)
        self.assertEqual(len(self.calls),2)
        self.assertEqual(self.calls[-1]['messages'][0]['content'][0]['text'],'用户目标\n'+final.goal)
        with self.assertRaises(ValueError):
            a.bind(correction('原任务','第四'),(ROOTS[0],4),REQS[3],lambda:True)

    def test_new_root_first_revision_bound_without_wire_then_its_correction(self):
        a=self.make_access(multi=True)
        one=self.bind(ROOTS[0],1,REQS[0],'本机第一项')
        self.message(one);a.complete(one,'合成文字答复');a.finish(one)
        with self.assertRaises(ValueError):
            a.bind('未核新根',(ROOTS[1],1),REQS[1],lambda:True)
        proof=a.seal_root((ROOTS[0],1));self.assertIsNotNone(proof)
        middle=self.bind(ROOTS[1],1,REQS[1],'已经接纳但并未发送的第二项',proof)
        self.retire(middle)
        final=self.bind(ROOTS[1],2,REQS[2],correction('第二项','新的纠正'))
        self.assert_retired(one,middle)
        self.message(final);a.complete(final,'合成文字答复');a.finish(final)
        self.assertEqual(a.report()['bound_turns'],3)
        self.assertEqual(a.report()['messages_attempted'],2)
        self.assertEqual(a.report()['messages_validated'],2)
        self.assertEqual(len(self.calls),2)
        self.assertEqual(self.calls[-1]['messages'][0]['content'][0]['text'],'用户目标\n'+final.goal)
        self.assertIsNone(a.seal_root((ROOTS[1],2)))

    def test_legacy_context_without_binding_evidence_still_cannot_skip_revision(self):
        current=None
        relay=PublicSearchRelay(SYNTHETIC_KEY,lambda token:current,deadline=time.monotonic()+60,confirmed=True)
        current=PublicSearchContext((ROOTS[0],1,REQS[0]),'kw-search-'+'A'*44,'合成目标',lambda:True,lambda q:False)
        relay._turn(relay._context_for(current.token))
        current=PublicSearchContext((ROOTS[0],3,REQS[2]),'kw-search-'+'B'*44,'合成目标二',lambda:True,lambda q:False)
        with self.assertRaises(PublicSearchUnavailable):relay._turn(relay._context_for(current.token))
        self.assertEqual(relay.report()['messages_attempted'],0);self.assertEqual(self.calls,[])

    def test_stale_context_registration_never_reorders_newer_current_turn(self):
        a=self.make_access()
        old=self.bind(ROOTS[0],1,REQS[0],'原目标')
        captured=a._relay._context_for(old.token)
        self.retire(old)
        newest=self.bind(ROOTS[0],2,REQS[1],correction('原目标','明确改口'))
        newer_context=a._relay._context_for(newest.token)
        registered=a._relay._turn(newer_context)
        with self.assertRaises(PublicSearchUnavailable):a._relay._turn(captured)
        self.assertIs(a._relay._turn(newer_context),registered)
        self.assertEqual(a.report()['messages_attempted'],0)
        self.assert_retired(old);self.message(newest)
        self.assertEqual(len(self.calls),1)

    def test_missing_first_wire_binding_and_bound_request_identity(self):
        a=self.make_access()
        one=self.bind(ROOTS[0],1,REQS[0],'未送达的原目标')
        self.retire(one)
        with self.assertRaises(ValueError):
            a.bind(correction('原目标','改口'),(ROOTS[0],2),REQS[0],lambda:True)
        self.assertEqual(a.report()['bound_turns'],1)
        two=self.bind(ROOTS[0],2,REQS[1],correction('原目标','改口'))
        self.message(two);self.retire(two)
        three=self.bind(ROOTS[0],3,REQS[2],correction('原目标','再改口'))
        self.message(three)
        self.assertEqual((a.report()['bound_turns'],a.report()['messages_attempted']),(3,2))
        self.assert_retired(one,two)

    def test_position_is_local_complete_bounded_and_consistent_with_exact_root(self):
        a=self.make_access(multi=True)
        one=self.bind(ROOTS[0],1,REQS[0],'原目标')
        old=a._relay._context_for(one.token)
        self.assertEqual((old.bound_ordinal,old.root_first_ordinal,old.root_epoch),(1,1,1))
        a._relay._turn(old);self.retire(one)
        two=self.bind(ROOTS[0],2,REQS[1],correction('原目标','改口'))
        actual=a._relay._context_for(two.token)
        # Simulate malformed internal callback metadata, not a public
        # authority to supply these facts. None/boolean/inconsistent
        # revision/root base cannot bridge a gap or move another root.
        for fields in [
            dict(bound_ordinal=True),dict(bound_ordinal=None),dict(bound_ordinal=9),
            dict(root_first_ordinal=2),dict(root_epoch=2),
            dict(scope=(ROOTS[0],3,REQS[1])),
        ]:
            a._relay._context=lambda _,fields=fields:replace(actual,**fields)
            with self.assertRaises(PublicSearchUnavailable):a._relay._context_for(two.token)
        for fields in [
            dict(bound_ordinal=None,root_first_ordinal=None),
            dict(scope=(ROOTS[1],2,REQS[1])),
            dict(scope=(ROOTS[0],1,REQS[1]),bound_ordinal=2,root_first_ordinal=2,root_epoch=2)
        ]:
            a._relay._context=lambda _,fields=fields:replace(actual,**fields)
            with self.assertRaises(PublicSearchUnavailable):a._relay._turn(a._relay._context_for(two.token))
        a._relay._context=a.context
        self.message(two)
        self.assertEqual(len(self.calls),1)

    def test_registration_before_withdrawal_is_not_a_wire_attempt(self):
        a=self.make_access()
        old=self.bind(ROOTS[0],1,REQS[0],'原任务')
        ctx=a._relay._context_for(old.token);registered=a._relay._turn(ctx)
        self.retire(old)
        with self.assertRaises(PublicSearchUnavailable):a._relay._reserve(ctx,registered,MODEL_PATH)
        self.assertEqual(a.report()['messages_attempted'],0)
        newest=self.bind(ROOTS[0],2,REQS[1],correction('原任务','改口'))
        self.message(newest);self.assertEqual(len(self.calls),1)


class HostBindingGap(unittest.TestCase):
    # Reuse the exact original Host/ordered-source fixture and Gateway; only
    # its private SDK pipe and real HTTPS destination are replaced here.
    setUp=live_fixture.HostContract.setUp
    marks=live_fixture.HostContract.marks
    wake=live_fixture.HostContract.wake
    speak=live_fixture.HostContract.speak
    wait=live_fixture.HostContract.wait

    def test_original_host_rapid_two_corrections_one_never_wire_current_reply(self):
        first_sent,middle_bound,release=Event(),Event(),Event()
        self.addCleanup(release.set)
        calls=[];wire=[];old=[];threads=[]
        def transport(host,port,**kw):
            self.assertEqual((host,port),('api.deepseek.com',443))
            self.assertTrue(kw['context'].check_hostname)
            c=Mock()
            def request(method,path,*,body,headers):
                self.assertEqual((method,path),('POST','/anthropic/v1/messages'))
                data=json.loads(body);wire.append(data)
                self.assertEqual(headers['x-api-key'],SYNTHETIC_KEY)
                c.getresponse.return_value=Response(stream(text='独立合成答复'),'text/event-stream')
            c.request.side_effect=request
            return c
        self.enterContext(patch('desktop.assistant.public_search_wire.HTTPSConnection',side_effect=transport))
        def exchange(owner,request_id,content,admit,*,current,on_progress,revision,**kw):
            self.assertTrue(current());self.assertTrue(admit())
            t=self.access._active;calls.append(revision)
            on_progress('handoff');on_progress('sdk_received');on_progress('model_step')
            if revision==2:
                # Already consumed the true local ticket, before any relay
                # registration or wire write.
                old.append(t);threads.append(current_thread());middle_bound.set();self.assertTrue(release.wait(4))
                return '不得显示的中间改口答复'
            grant=self.access.search_allowed
            self.access._relay._request(MODEL_PATH,t.token,_dump(wire_body(content['goal'],grant=grant)))
            if revision==1:
                old.append(t);threads.append(current_thread());first_sent.set();self.assertTrue(release.wait(4))
                return '不得显示的第一轮迟答'
            on_progress('text_formed')
            return '独立合成答复'
        self.enterContext(patch.object(self.g,'_exchange',side_effect=exchange))
        self.wake('第一个自然完整目标');self.wait(first_sent.is_set)
        root=self.h._dsh_task.task_id
        self.speak('第一次完整改口');self.wait(middle_bound.is_set)
        self.assertEqual((self.h._dsh_task.task_id,self.h._dsh_task.revision),(root,2))
        self.assertEqual(self.access.report()['messages_attempted'],1)
        self.speak('第二次完整改口')
        self.wait(lambda:self.session.view()['naturalReplies']==1 and not self.session.view()['awake'])
        self.assertEqual((self.h._dsh_task.task_id,self.h._dsh_task.revision),(root,3))
        snap=self.h.snapshot()
        self.assertEqual((snap['replySource'],snap['dshTextTurn']['status']),('dsh_text_reply','reply'))
        self.assertIn('独立合成答复',snap['detail'])
        self.assertEqual(calls,[1,2,3]);self.assertEqual(len(wire),2)
        self.assertIn('第二次完整改口',wire[-1]['messages'][0]['content'][0]['text'])
        self.assertEqual((self.access.report()['bound_turns'],self.access.report()['messages_attempted'],
                         self.access.report()['messages_validated']),(3,2,2))
        self.assertEqual(self.access.report()['search_attempted'],0)
        release.set()
        for thread in threads:thread.join(3);self.assertFalse(thread.is_alive())
        for t in old:self.assertIsNone(self.access.context(t.token))
        self.wake('第四条不应再发送');self.wait(lambda:self.session.view()['status']=='batch_exhausted')
        snap=self.h.snapshot()
        self.assertEqual((snap['dshTask']['taskId'],snap['dshTask']['revision']),(root,3))
        self.assertNotIn('不得显示',snap['detail']);self.assertEqual(len(wire),2)


if __name__=='__main__':unittest.main()

