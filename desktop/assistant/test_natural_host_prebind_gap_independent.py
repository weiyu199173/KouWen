"""Same actual original Host pre-bind interleaving (no real API/SDK/device).

Old observed failure archived in c96d9d9: Host accepted three revisions,
cap had bound only one, last Host failed. Desired: all three accepted
positions spent locally, current third reply verified, no middle wire.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event,Thread,current_thread
from unittest import TestCase, main
from unittest.mock import Mock,patch
import ssl,time

from desktop.assistant import Assistant
from desktop.assistant.dsh import DshGateway
from desktop.assistant.continuous_voice import ContinuousFixtureSession
from desktop.assistant.natural_dsh import NaturalDshAccess
from desktop.assistant.public_search_wire import LocalSearchTLS,MODEL_PATH,_dump
from desktop.assistant.test_public_search_wire import stream,wire_body
from desktop.host import Host
from desktop.qa import test_native_live_multi_root as fixture
from desktop.voice.mic import SequenceScope


class HostPreBindGap(TestCase):
    marks=fixture.HostContract.marks
    wake=fixture.HostContract.wake
    speak=fixture.HostContract.speak
    wait=fixture.HostContract.wait

    def setup_host(self,multi):
        self.enterContext(patch("socket.socket",side_effect=AssertionError("no network")))
        self.enterContext(patch("desktop.assistant.public_search_wire.HTTPSConnection",side_effect=AssertionError("no real transport")))
        self.access=fixture.access(confirmed=True,allow_new_roots=multi,confirmed_new_roots=multi,search_allowed=True)
        self.access._relay.port=12345  # structural placeholder; no socket/Node
        self.g=DshGateway("offline-fixture",fixture_port=self.access.port,native_text_only=True,natural_access=self.access)
        path=Path(self.enterContext(TemporaryDirectory()))/"fiction-host.sqlite3"
        self.h=Host(Assistant(path),dsh=self.g,dsh_text_only=True)
        self.addCleanup(self.h.begin_shutdown)
        self.source=object();self.scope=SequenceScope(object(),0,44100)
        self.live=True;self.latest=0;self.request_until=None
        def start(until):self.request_until=until;return self.source
        def stop():self.live=False
        self.session=ContinuousFixtureSession(self.h,mode="chat",authorized=True,decide=None,
            allows=lambda mode,kind,text,task:mode=="chat" and kind=="chat",
            source_current=lambda source,u:self.live and source is self.source and (u is None or u==self.latest),
            ordered_scope_current=lambda source,scope:self.live and source is self.source and scope is self.scope,
            start_source=start,stop_source=stop,join_source=lambda timeout:True,release_known=lambda:not self.live,
            standby_source=lambda source:source is self.source,idle_seconds=1.,idle_standby_source=lambda source,confirm:confirm(),
            evidence="ordered_pcm",kws_ready=True,natural_dsh=True,capture_seconds=90)
        self.addCleanup(lambda:(self.session.withdraw(),self.session.join(3)))
        self.assertTrue(self.h.command(dict(kind="voice_capture",enabled=True,captureRevision=1)))
        self.assertTrue(self.session.on_open(self.source,self.request_until))

    def run_gap(self,multi):
        self.setup_host(multi)
        first_wire,middle_prebind,release=Event(),Event(),Event()
        self.addCleanup(release.set)
        wire_calls=[];ask_revisions=[];exchange_revisions=[];old_threads=[]
        def transport(host,port,**kw):
            self.assertEqual((host,port),("api.deepseek.com",443))
            self.assertTrue(kw["context"].check_hostname)
            client=Mock()
            def request(method,path,*,body,headers):
                self.assertEqual((method,path),("POST","/anthropic/v1/messages"))
                self.assertEqual(headers["x-api-key"],fixture.SYNTHETIC_KEY)
                wire_calls.append(True)
                client.getresponse.return_value=fixture.Response(stream(text="虚构结果"),"text/event-stream")
            client.request.side_effect=request
            return client
        self.enterContext(patch("desktop.assistant.public_search_wire.HTTPSConnection",side_effect=transport))
        original=self.g.ask
        def held_ask(*args,**kwargs):
            rev=kwargs["revision"];ask_revisions.append(rev)
            # This holds the exact original worker before Gateway.ask can
            # claim its reserved local ticket. No context/SDK/wire for rev2.
            if rev==2:
                old_threads.append(current_thread());middle_prebind.set()
                self.assertTrue(release.wait(5))
            return original(*args,**kwargs)
        def exchange(owner,request_id,content,admit,*,current,on_progress,revision,**kw):
            self.assertTrue(current());self.assertTrue(admit())
            exchange_revisions.append(revision)
            t=self.access._active
            self.assertEqual(self.access.launch_config()["token"],t.token)
            on_progress("handoff")
            self.access._relay._request(MODEL_PATH,t.token,_dump(wire_body(content["goal"],grant=self.access.search_allowed)))
            if revision==1:
                old_threads.append(current_thread());first_wire.set()
                self.assertTrue(release.wait(5))
                return "虚构旧答复不得显示"
            on_progress("text_formed")
            return "虚构当前第三轮答复"
        self.enterContext(patch.object(self.g,"_exchange",side_effect=exchange))
        self.enterContext(patch.object(self.g,"ask",side_effect=held_ask))
        self.wake("虚构第一条完整委托");self.wait(first_wire.is_set)
        root=self.h._dsh_task.task_id
        self.assertEqual(self.access.report()["bound_turns"],1)
        self.assertEqual(self.access.report()["messages_validated"],1)
        self.speak("虚构第一次完整改口");self.wait(middle_prebind.is_set)
        self.wait(lambda:self.session.view()["naturalAcceptedTurns"]==2)
        self.assertEqual((self.h._dsh_task.task_id,self.h._dsh_task.revision),(root,2))
        self.assertEqual(self.access.report()["bound_turns"],2)
        middle=self.access._active
        self.assertFalse(middle.worker_claimed);self.assertIsNone(self.access.context(middle.token))
        self.assertEqual(len(wire_calls),1)
        self.speak("虚构第二次完整改口")
        self.wait(lambda:self.session.view()["naturalReplies"]==1 and not self.session.view()["awake"])
        state=self.session.view();snap=self.h.snapshot();report=self.access.report()
        self.assertEqual(state["naturalAcceptedTurns"],3)
        self.assertEqual((self.h._dsh_task.task_id,self.h._dsh_task.revision),(root,3))
        self.assertEqual(ask_revisions,[1,2,3]);self.assertEqual(exchange_revisions,[1,3])
        self.assertEqual((report["bound_turns"],report["messages_attempted"],report["messages_validated"],report["search_attempted"]),(3,2,2,0))
        self.assertEqual((state["naturalReplies"],state["naturalFailures"]),(1,0))
        self.assertEqual((snap["replySource"],snap["dshTextTurn"]["status"]),("dsh_text_reply","reply"))
        self.assertIn("虚构当前第三轮答复",snap["detail"])
        release.set()
        for thread in old_threads:thread.join(3);self.assertFalse(thread.is_alive())
        self.assertEqual(exchange_revisions,[1,3]);self.assertIsNone(self.access.context(middle.token))
        self.assertEqual(self.access.report()["bound_turns"],3)
        self.wake("虚构不应另接第四条")
        self.wait(lambda:self.session.view()["status"]=="batch_exhausted")
        after=self.h.snapshot()
        self.assertEqual(ask_revisions,[1,2,3]);self.assertEqual(len(wire_calls),2)
        self.assertEqual(self.session.view()["naturalAcceptedTurns"],3)
        self.assertEqual((self.h._dsh_task.task_id,self.h._dsh_task.revision),(root,3))
        self.assertEqual((after["replySource"],after["dshTextTurn"]["status"]),("dsh_text_reply","reply"))
        self.assertEqual(after["detail"],snap["detail"])
        self.assertNotIn("虚构旧答复不得显示",after["detail"])

    def test_single_root_prebind_gap(self):self.run_gap(False)
    def test_explicit_multi_root_same_root_prebind_gap(self):self.run_gap(True)

    def test_later_source_veto_after_local_commit_does_not_refund(self):
        self.setup_host(False)
        first_reservation=Event();source_marks=[];wire_calls=[]
        original_reserve=self.access.reserve_local
        def raced(*args,**kw):
            if not source_marks:
                n,start,onset,end=self.marks()
                # Same trusted source has a real next onset after the prior
                # Host commit but before its cap is consumed.
                self.assertTrue(self.session.on_onset(self.source,n,onset))
                source_marks.append((n,start,end))
            ticket=original_reserve(*args,**kw)
            if not first_reservation.is_set():
                self.assertFalse(ticket.current())
                self.assertFalse(ticket.worker_claimed)
                first_reservation.set()
            return ticket
        self.enterContext(patch.object(self.access,"reserve_local",side_effect=raced))
        def transport(host,port,**kw):
            self.assertEqual((host,port),("api.deepseek.com",443))
            client=Mock()
            def request(method,path,*,body,headers):
                self.assertEqual((method,path),("POST","/anthropic/v1/messages"))
                wire_calls.append(True)
                client.getresponse.return_value=fixture.Response(stream(text="虚构结果"),"text/event-stream")
            client.request.side_effect=request
            return client
        self.enterContext(patch("desktop.assistant.public_search_wire.HTTPSConnection",side_effect=transport))
        def exchange(owner,request_id,content,admit,*,current,on_progress,revision,**kw):
            self.assertEqual(revision,2)
            self.assertTrue(current());self.assertTrue(admit())
            ticket=self.access._active
            self.access._relay._request(MODEL_PATH,ticket.token,_dump(wire_body(content["goal"],grant=self.access.search_allowed)))
            return "虚构当前回复"
        self.enterContext(patch.object(self.g,"_exchange",side_effect=exchange))
        self.wake("虚构起始完整目标")
        self.wait(first_reservation.is_set)
        self.wait(lambda:self.session.view()["naturalAcceptedTurns"]==1)
        self.assertEqual((self.access.report()["bound_turns"],self.access.report()["messages_attempted"]),(1,0))
        root=self.h._dsh_task.task_id
        n,start,end=source_marks[0]
        self.assertTrue(self.session.on_final(self.source,n,start,end,"虚构后继完整目标"))
        self.wait(lambda:self.session.view()["naturalReplies"]==1 and not self.session.view()["awake"])
        self.assertEqual((self.h._dsh_task.task_id,self.h._dsh_task.revision),(root,2))
        self.assertEqual((self.access.report()["bound_turns"],self.access.report()["messages_attempted"]),(2,1))
        self.assertEqual(len(wire_calls),1)

    def run_stop_contract(self,multi,confirmed,shutdown=False):
        from desktop.assistant import delegation
        self.setup_host(multi)
        entered,release=Event(),Event();self.addCleanup(release.set)
        asks=[];workers=[]
        def no_wire(*args,**kw):
            asks.append(kw["revision"]);workers.append(current_thread());entered.set()
            self.assertTrue(release.wait(5))
            raise RuntimeError("虚构晚工作器")
        self.enterContext(patch.object(self.g,"ask",side_effect=no_wire))
        self.wake("虚构需停止的完整委托");self.wait(entered.is_set)
        self.wait(lambda:self.session.view()["naturalAcceptedTurns"]==1)
        task=self.h._dsh_task;ticket=self.access._active
        self.assertEqual(self.access.report()["bound_turns"],1)
        original=delegation.revoke;revokes=[]
        def shared(app,same):
            revokes.append(same)
            return original(app,same) if confirmed or len(revokes)>1 else False
        payload=dict(kind="dsh_stop",taskId=task.task_id,revision=task.revision)
        with patch.object(delegation,"revoke",side_effect=shared):
            self.assertEqual(self.h.command(payload),confirmed)
            if confirmed:
                self.assertTrue(self.session.view()["listening"])
                self.assertFalse(self.session.view()["awake"])
                self.assertTrue(self.live)
                self.assertIsNone(self.h._dsh_task)
            else:
                self.assertTrue(self.session.shutdown_confirmed(3))
                self.assertFalse(self.session.view()["listening"])
                self.assertFalse(self.access.has_turn_budget())
                self.assertIs(self.h._dsh_task,task)
                self.assertEqual(self.h.snapshot()["phase"],"error")
                self.assertIn("未能确认",self.h.snapshot()["detail"])
                n,start,onset,end=self.marks()
                self.assertFalse(self.session.on_onset(self.source,n,onset))
                self.assertFalse(self.session.attend(self.session.capture_view()["captureRevision"]))
            release.set()
            for worker in workers:worker.join(3);self.assertFalse(worker.is_alive())
            self.assertEqual(asks,[1])
            self.assertIsNone(self.access.context(ticket.token))
            self.assertEqual(self.access.report()["messages_attempted"],0)
            self.assertEqual(self.access.report()["search_attempted"],0)
            # Cleanup after the unknown source has really joined must not
            # convert a single refused shared revoke into automatic success.
            self.assertEqual(revokes,[task])
            if not confirmed:
                self.assertIs(self.h._dsh_task,task)
                self.assertEqual(self.h.snapshot()["phase"],"error")
                if shutdown:
                    # Whole Host teardown must not rewrite the already
                    # unknown shared Stop as success merely to close locally.
                    self.h.begin_shutdown(wait_for_voice=True)
                    self.assertEqual(revokes,[task])
                    self.assertIs(self.h._dsh_task,task)
                    self.assertEqual(self.h.snapshot()["phase"],"error")
                    self.assertIn("未能确认",self.h.snapshot()["detail"])
                else:
                    # A genuinely separate, exact explicit user's Stop is
                    # not teardown replay; the existing Host route may recheck.
                    self.assertTrue(self.h.command(payload))
                    self.assertEqual(revokes,[task,task])
                    self.assertIsNone(self.h._dsh_task)
                self.assertFalse(self.session.view()["listening"])

    def test_single_root_confirmed_stop_preserves_local_standby(self):self.run_stop_contract(False,True)
    def test_single_root_unknown_stop_retires_source_without_automatic_second_revoke(self):self.run_stop_contract(False,False)
    def test_multi_root_unknown_stop_retires_source_without_automatic_second_revoke(self):self.run_stop_contract(True,False)
    def test_single_unknown_stop_not_retried_by_whole_host_shutdown(self):self.run_stop_contract(False,False,shutdown=True)
    def test_multi_unknown_stop_not_retried_by_whole_host_shutdown(self):self.run_stop_contract(True,False,shutdown=True)

    def test_single_root_independent_close_after_worker_complete_not_published(self):
        self.setup_host(False)
        def exchange(owner,request_id,content,admit,*,current,on_progress,revision,**kw):
            self.assertTrue(current());self.assertTrue(admit())
            return "虚构已撤回的旧结果"
        self.enterContext(patch.object(self.g,"_exchange",side_effect=exchange))
        original=self.access.complete
        closed=Event()
        def after_complete(ticket,answer):
            result=original(ticket,answer)
            # Normal finish remains observable; this independent close
            # before reversible Host display must veto the late answer.
            self.access.__exit__(None,None,None);closed.set()
            return result
        self.enterContext(patch.object(self.access,"complete",side_effect=after_complete))
        self.wake("虚构单根目标")
        self.wait(closed.is_set);self.wait(lambda:self.h._local_reply is None)
        state=self.session.view();snap=self.h.snapshot()
        self.assertEqual(state["naturalReplies"],0)
        self.assertEqual(snap["replySource"],"local_chat_cancelled")
        self.assertNotIn("虚构已撤回的旧结果",snap["detail"])
        self.assertEqual(self.access.report()["bound_turns"],1)
        self.assertEqual(self.access.report()["messages_attempted"],0)
        self.assertFalse(self.access.has_turn_budget())

    def test_unavailable_local_reservation_never_falls_back_or_skips(self):
        self.setup_host(False)
        real=self.access.reserve_local
        def unavailable(*args,**kwargs):
            if args[1][1]==1:raise ValueError("synthetic local reservation refusal")
            return real(*args,**kwargs)
        self.enterContext(patch.object(self.access,"reserve_local",side_effect=unavailable))
        gate=self.enterContext(patch.object(self.g,"ask",side_effect=AssertionError("no fallback worker")))
        self.wake("虚构受理但本机票拒")
        self.wait(lambda:self.session.view()["naturalFailures"]==1 and not self.session.view()["awake"])
        root=self.h._dsh_task.task_id
        for rev in (2,3):
            self.wake("虚构新的完整改口")
            self.wait(lambda:self.session.view()["naturalFailures"]==rev and not self.session.view()["awake"])
            self.assertEqual((self.h._dsh_task.task_id,self.h._dsh_task.revision),(root,rev))
        self.assertEqual(self.session.view()["naturalAcceptedTurns"],3)
        self.assertEqual(self.access.report()["bound_turns"],0)
        self.assertEqual(self.access.report()["messages_attempted"],0)
        snap=self.h.snapshot()
        self.assertEqual((snap["replySource"],snap["dshTextTurn"]["status"]),("dsh_text_failed","failed"))
        self.wake("虚构不接受第四句")
        self.wait(lambda:self.session.view()["status"]=="batch_exhausted")
        self.assertEqual((self.h._dsh_task.task_id,self.h._dsh_task.revision),(root,3))
        self.assertEqual(self.h.snapshot()["detail"],snap["detail"])
        gate.assert_not_called()



class LocalReservation(TestCase):
    def test_single_root_close_atomic_before_delayed_relay_shutdown(self):
        access=NaturalDshAccess("offline-fixture-upstream",deadline=time.monotonic()+60,
            fixture=LocalSearchTLS(49152,ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)))
        access._relay.port=49151
        root="a"*32;current=lambda:True
        t=access.reserve_local("虚构已接目标",(root,1),"1"*24,current,accepted=lambda:True)
        closing,release=Event(),Event()
        self.addCleanup(release.set)
        def delayed(*_):closing.set();release.wait(3)
        with patch.object(access._relay,"__exit__",side_effect=delayed):
            thread=Thread(target=lambda:access.__exit__(None,None,None));thread.start()
            try:
                self.assertTrue(closing.wait(2))
                self.assertFalse(access.has_turn_budget())
                self.assertFalse(access.claim_worker(t,t.goal,(root,1),"1"*24,current))
                self.assertFalse(access.admit(t))
                self.assertFalse(access.observation_current((root,1),"1"*24,terminal=True))
                with self.assertRaises(ValueError):
                    access.reserve_local("虚构越界新目标",(root,2),"2"*24,current,accepted=lambda:True)
                self.assertEqual(access.report()["bound_turns"],1)
                self.assertEqual(access.report()["messages_attempted"],0)
            finally:release.set();thread.join(3)
            self.assertFalse(thread.is_alive())

    def test_consumed_local_veto_and_one_exact_worker_thread_claim(self):
        access=NaturalDshAccess("offline-fixture-upstream",deadline=time.monotonic()+60,fixture=LocalSearchTLS(49152,ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)))
        access._relay.port=49151
        root="a"*32
        # Speech veto arrives after trusted Host local acceptance. Still
        # consume the exact local position, no TLS/claim/admit/context.
        dead=lambda:False
        with self.assertRaises(ValueError):
            access.reserve_local("虚构未接受",(root,1),"1"*24,dead,accepted=lambda:False)
        self.assertEqual(access.report()["bound_turns"],0)
        t1=access.reserve_local("虚构原目标",(root,1),"1"*24,dead,accepted=lambda:True)
        self.assertEqual(access.report()["bound_turns"],1)
        with self.assertRaises(ValueError):access.launch_config()
        self.assertFalse(access.claim_worker(t1,t1.goal,(root,1),"1"*24,dead))
        self.assertFalse(access.admit(t1));self.assertIsNone(access.context(t1.token))
        access.revoke((root,1));access.finish(t1)
        import json
        goal=lambda i:json.dumps({"原始目标（仅供理解，不再执行）":"虚构原目标","当前有效目标":"虚构修订"+str(i)},ensure_ascii=False)
        live=lambda:True
        t2=access.reserve_local(goal(2),(root,2),"2"*24,live,accepted=lambda:True)
        self.assertFalse(access.claim_worker(t2,t2.goal,(root,2),"2"*24,lambda:True))
        self.assertFalse(access.claim_worker(t2,goal(3),(root,2),"2"*24,live))
        self.assertFalse(access.claim_worker(t2,t2.goal,(root,2),"3"*24,live))
        self.assertFalse(access.admit(t2))
        ready,release=Event(),Event()
        self.addCleanup(release.set)
        results=[]
        def worker():
            claimed=access.claim_worker(t2,t2.goal,(root,2),"2"*24,live)
            ok=claimed and access.launch_config()["token"]==t2.token and access.admit(t2)
            duplicate=access.claim_worker(t2,t2.goal,(root,2),"2"*24,live)
            results.append((ok,duplicate));ready.set();release.wait(3)
            access.finish(t2)
        thread=Thread(target=worker);thread.start();self.addCleanup(thread.join,3)
        self.assertTrue(ready.wait(2));self.assertEqual(results,[(True,False)])
        with self.assertRaises(ValueError):access.launch_config()
        self.assertFalse(access.admit(t2));self.assertFalse(access.claim_worker(t2,t2.goal,(root,2),"2"*24,live))
        access.revoke((root,2))
        t3=access.reserve_local(goal(3),(root,3),"3"*24,live,accepted=lambda:True)
        self.assertTrue(access.claim_worker(t3,t3.goal,(root,3),"3"*24,live))
        self.assertTrue(access.admit(t3))
        release.set();thread.join(3);self.assertFalse(thread.is_alive())
        self.assertEqual(access.launch_config()["token"],t3.token)
        self.assertEqual(access.report()["bound_turns"],3)
        self.assertEqual(access.report()["messages_attempted"],0)
        self.assertEqual(access.report()["search_attempted"],0)
        access.revoke((root,3));access.finish(t3)
        with self.assertRaises(ValueError):access.reserve_local(goal(4),(root,4),"4"*24,live,accepted=lambda:True)

if __name__=="__main__":main()
