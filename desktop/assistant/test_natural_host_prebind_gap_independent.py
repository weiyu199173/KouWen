"""Real Host -> cap before-binding interleaving, fake source and transport.

This independent reproduction holds the second real Gateway.ask thread
BEFORE it can enter NaturalDshAccess.bind. No actual microphone, SDK pipe,
provider, real credentials, user profile or network.
"""
from threading import Event, current_thread
from unittest import TestCase, main
from unittest.mock import Mock, patch

from desktop.assistant.public_search_wire import MODEL_PATH, _dump
from desktop.assistant.test_public_search_wire import stream, wire_body
from desktop.qa import test_native_live_multi_root as fixture

class PreBindGap(TestCase):
    setUp=fixture.HostContract.setUp
    marks=fixture.HostContract.marks
    wake=fixture.HostContract.wake
    speak=fixture.HostContract.speak
    wait=fixture.HostContract.wait

    def test_actual_host_middle_accepted_before_cap_bind_then_current_third(self):
        first_wire,middle_prebind,release=Event(),Event(),Event()
        self.addCleanup(release.set)
        wire_calls=[];ask_revisions=[];exchange_revisions=[];old_threads=[]

        def transport(host,port,**kw):
            self.assertEqual((host,port),("api.deepseek.com",443))
            client=Mock()
            def request(method,path,*,body,headers):
                self.assertEqual((method,path),("POST","/anthropic/v1/messages"))
                self.assertEqual(headers["x-api-key"],fixture.SYNTHETIC_KEY)
                wire_calls.append(True)
                client.getresponse.return_value=fixture.Response(stream(text="虚构旧答复"),"text/event-stream")
            client.request.side_effect=request
            return client
        self.enterContext(patch("socket.socket",side_effect=AssertionError("no network")))
        self.enterContext(patch("desktop.assistant.public_search_wire.HTTPSConnection",side_effect=transport))

        # Original Gateway.ask binds its actual cap. Replace only the private
        # SDK exchange and transport; hold the second thread at the real
        # ask entry before calling that original method.
        original=self.g.ask
        def held_ask(*args,**kwargs):
            rev=kwargs["revision"]
            ask_revisions.append(rev)
            if rev==2:
                old_threads.append(current_thread())
                middle_prebind.set()
                self.assertTrue(release.wait(5))
            return original(*args,**kwargs)
        def exchange(owner,request_id,content,admit,*,current,on_progress,revision,**kw):
            self.assertTrue(current());self.assertTrue(admit())
            exchange_revisions.append(revision)
            t=self.access._active
            on_progress("handoff")
            self.access._relay._request(MODEL_PATH,t.token,_dump(wire_body(content["goal"],grant=self.access.search_allowed)))
            if revision==1:
                old_threads.append(current_thread());first_wire.set()
                self.assertTrue(release.wait(5))
            return "虚构答复"
        self.enterContext(patch.object(self.g,"_exchange",side_effect=exchange))
        self.enterContext(patch.object(self.g,"ask",side_effect=held_ask))

        self.wake("虚构第一条完整委托");self.wait(first_wire.is_set)
        root=self.h._dsh_task.task_id
        self.assertEqual(self.access.report()["bound_turns"],1)
        self.assertEqual(self.access.report()["messages_validated"],1)
        self.speak("虚构第一次完整改口");self.wait(middle_prebind.is_set)
        self.wait(lambda:self.session.view()["naturalAcceptedTurns"]==2)
        self.assertEqual((self.h._dsh_task.task_id,self.h._dsh_task.revision),(root,2))
        self.assertEqual(self.access.report()["bound_turns"],1,"middle is definitely not bound")
        self.speak("虚构第二次完整改口")
        self.wait(lambda:self.session.view()["naturalFailures"]==1 or self.session.view()["naturalReplies"]==1)
        self.wait(lambda:not self.session.view()["awake"])
        state=self.session.view();snap=self.h.snapshot();report=self.access.report()
        self.assertEqual(state["naturalAcceptedTurns"],3)
        self.assertEqual((self.h._dsh_task.task_id,self.h._dsh_task.revision),(root,3))
        self.assertEqual(ask_revisions,[1,2,3])
        # Explicitly observe the known old defect: the valid third Host
        # revision receives a current failure before access.bind succeeds.
        self.assertEqual(exchange_revisions,[1])
        self.assertEqual((report["bound_turns"],report["messages_attempted"],report["messages_validated"],report["search_attempted"]),(1,1,1,0))
        self.assertEqual((state["naturalReplies"],state["naturalFailures"]),(0,1))
        self.assertEqual((snap["replySource"],snap["dshTextTurn"]["status"]),("dsh_text_failed","failed"))
        self.assertEqual(len(wire_calls),1)
        release.set()
        for thread in old_threads:thread.join(3);self.assertFalse(thread.is_alive())
        self.assertEqual(self.access.report()["bound_turns"],1)
        self.wake("虚构不应另接第四条")
        self.wait(lambda:self.session.view()["status"]=="batch_exhausted")
        self.assertEqual(ask_revisions,[1,2,3])
        self.assertEqual(self.session.view()["naturalAcceptedTurns"],3)
        self.assertEqual(len(wire_calls),1)
        print("accepted=3 cap_bound=1 current_failure=1 relay_attempts=1 validated=1 fourth_refused=true")

if __name__=="__main__":
    main()
