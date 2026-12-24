"""Original Host/relay and QA aggregate, fictional inputs only.

Local TLS fixture and explicit transport substitution; no real microphone,
GUI, provider, credentials, SDK, outside request or real profile.
"""
from dataclasses import replace
import json
import shutil
from types import SimpleNamespace
from unittest import TestCase,skipUnless
from unittest.mock import patch

from . import test_natural_host_prebind_gap_independent as host_fixture
from . import test_public_search_wire as wire_fixture
from .public_search_wire import MODEL_PATH,SEARCH_PATH,_sources
from desktop.qa.native_continuous_dsh import _termination_summary,_local_source_diagnostic
from desktop.voice import test_continuous as voice_fixture


class HostDiagnostics(TestCase):
    setup_host=host_fixture.HostPreBindGap.setup_host
    marks=host_fixture.HostPreBindGap.marks
    wake=host_fixture.HostPreBindGap.wake
    speak=host_fixture.HostPreBindGap.speak
    wait=host_fixture.HostPreBindGap.wait
    run_gap=host_fixture.HostPreBindGap.run_gap

    def test_bare_wake_idle_has_no_accepted_slot(self):
        self.setup_host(False)
        self.wake();self.wait(lambda:self.session.view()["idleReturns"]==1)
        self.assertIsNone(self.h._dsh_task)
        result=_termination_summary(self.access,self.session,SimpleNamespace(release_known=True),
                                    returned=True,joined=True,groups_reaped=True)
        self.assertEqual(result["host_accepted_turns"],0)
        self.assertEqual(result["termination_diagnostics"]["slots"],[])
        self.assertEqual(result["real_model_search_wire"]["messages_attempted"],0)

    def test_summary_only_fixed_source_and_wake_aggregates(self):
        self.setup_host(False)
        self.wake();self.wait(lambda:self.session.view()["idleReturns"]==1)
        state=self.session.view()
        reads=[]
        def diagnostic():
            reads.append(True)
            return dict(validFrames=17,voicedFrames=4,quietFrames=13,maxConsecutiveQuiet=9,
                        quietGatePasses=1,onsets=2,segments=1,decodeStarted=1,decodeAccepted=0,
                        incompleteCount=1,incompleteReason="no_wake",retireReason="expired",captureFailureKind="callback_input_overflow",
                        pcm=b"fictional recording",text="fictional transcript",key="fictional key",
                        path="/fictional/user",timestamp=12345678,unknown="raw error")
        src=SimpleNamespace(release_known=True,diagnostic_view=diagnostic)
        result=_termination_summary(self.access,self.session,src,returned=True,joined=True,groups_reaped=True)
        self.assertEqual(len(reads),1)
        self.assertEqual(result["local_diagnostic"],dict(validFrames=17,voicedFrames=4,quietFrames=13,
            maxConsecutiveQuiet=9,quietGatePasses=1,onsets=2,segments=1,decodeStarted=1,decodeAccepted=0,
            incompleteCount=1,incompleteReason="no_wake",retireReason="expired",captureFailureKind=None))
        self.assertEqual((result["acoustic_followups"],result["target_kouwen_wakes"],
                          result["target_kouwen_idle_returns"]),
                         (state["acousticFollowups"],state["targetWakes"],state["targetIdleReturns"]))
        self.assertEqual(result["termination_diagnostics"]["slots"],[])
        self.assertEqual(result["real_model_search_wire"]["messages_attempted"],0)
        self.assertNotIn("fictional",json.dumps(result))
        # Preserve actual zero; invalid, absent or unobserved is null.
        broken=dict(validFrames=-1,voicedFrames=True,quietFrames=0,maxConsecutiveQuiet=2**80,
                    quietGatePasses="0",onsets=0.0,segments=0,
                    incompleteReason="expired",retireReason="short",captureFailureKind="/fictional/path")
        defective=SimpleNamespace(release_known=True,diagnostic_view=lambda:broken)
        state.pop("acousticFollowups");state["targetWakes"]=True;state["targetIdleReturns"]=-1
        second=_termination_summary(self.access,SimpleNamespace(view=lambda:state),defective,
                                     returned=True,joined=True,groups_reaped=True)
        self.assertEqual(second["local_diagnostic"],dict(validFrames=None,voicedFrames=None,quietFrames=0,
            maxConsecutiveQuiet=None,quietGatePasses=None,onsets=None,segments=0,decodeStarted=None,
            decodeAccepted=None,incompleteCount=None,incompleteReason=None,retireReason=None,captureFailureKind=None))
        for name in ("acoustic_followups","target_kouwen_wakes","target_kouwen_idle_returns"):
            self.assertIsNone(second[name])
        def failure():raise ValueError("fictional private error")
        missing=_local_source_diagnostic(SimpleNamespace(diagnostic_view=failure))
        self.assertTrue(all(value is None for value in missing.values()))
        self.assertEqual(missing,_local_source_diagnostic(SimpleNamespace(diagnostic_view=lambda:None)))

    def test_original_host_gap_and_only_current_result_summary(self):
        self.run_gap(False)
        result=_termination_summary(self.access,self.session,SimpleNamespace(release_known=True),
                                    returned=True,joined=True,groups_reaped=True)
        self.assertEqual(result["host_accepted_turns"],3)
        self.assertEqual((result["host_accepted_replies"],result["host_failed_replies"]),(1,0))
        diag=result["termination_diagnostics"]
        self.assertEqual(diag["schema"],1)
        slots=diag["slots"]
        self.assertEqual([s["bound_ordinal"] for s in slots],[1,2,3])
        self.assertEqual([s["worker_claimed"] for s in slots],[True,False,True])
        self.assertEqual([s["admitted"] for s in slots],[True,False,True])
        self.assertEqual([s["host_result"] for s in slots],["discarded","discarded","accepted"])
        self.assertTrue(slots[0]["authority_revoked"]);self.assertTrue(slots[1]["authority_revoked"])
        self.assertIsNone(slots[1]["wire"])
        for s in (slots[0],slots[2]):
            self.assertEqual(s["wire"],dict(messages_attempted=1,messages_validated=1,
                search_attempted=0,search_validated=0,first_result="direct",final_model_validated=True,
                failure_stage="none"))
        self.assertEqual((slots[0]["worker_completion"],slots[2]["worker_completion"]),("not_observed","text"))
        # Current goal, receipt identity, secret, answer, private path and raw
        # errors do not occur anywhere in the actual QA output object.
        rendered=json.dumps(result,ensure_ascii=False)
        for secret in ("虚构","fictional-contract-not-a-provider-key","kw-search-",
                       self.h._dsh_task.task_id,str(self.h.assistant.path)):
            self.assertNotIn(secret,rendered)
        self.assertIsNone(self.access._note_host_accept())
        self.assertEqual(len(self.access.termination_diagnostics()["slots"]),3)

    def test_accepted_but_unbound_has_no_attempt_and_fixed_failure(self):
        host_fixture.HostPreBindGap.test_unavailable_local_reservation_never_falls_back_or_skips(self)
        self.assertEqual(self.access.report()["bound_turns"],0)
        slots=self.access.termination_diagnostics()["slots"]
        self.assertEqual(len(slots),3)
        for item in slots:
            self.assertIsNone(item["bound_ordinal"]);self.assertIsNone(item["wire"])
            self.assertFalse(item["worker_claimed"]);self.assertFalse(item["admitted"])
            self.assertEqual(item["host_result"],"failed")
            self.assertEqual(item["failure"],"local_binding_unavailable")

    def test_worker_completed_then_cap_revoke_is_not_host_acceptance(self):
        host_fixture.HostPreBindGap.test_single_root_independent_close_after_worker_complete_not_published(self)
        diag=self.access.termination_diagnostics()
        self.assertTrue(diag["batch_closed"])
        slot=diag["slots"][0]
        self.assertTrue(slot["authority_revoked"]);self.assertTrue(slot["worker_finished"])
        self.assertEqual(slot["worker_completion"],"text")
        self.assertEqual(slot["host_result"],"discarded")
        self.assertIsNone(slot["wire"])


class LocalSourceDiagnostics(TestCase):
    make=voice_fixture.VoiceSource.make
    start=voice_fixture.VoiceSource.start

    def test_actual_ordered_source_uses_existing_scripted_portaudio_counts(self):
        d,src,events=self.make(read_mode="ordered_pcm",chat_only=True,diagnostics=True)
        token=self.start(src,events)
        self.assertTrue(src.attend(token))
        for _ in range(voice_fixture.FOLLOW_SILENT_END+4):d.push(d.frame(0),missing=True)
        self.assertTrue(voice_fixture.wait(lambda:src.diagnostic_view()["quietGatePasses"]>=1))
        d.utterance(voiced=10,quiet=voice_fixture.FOLLOW_SILENT_END+4)
        self.assertTrue(voice_fixture.wait(lambda:src.diagnostic_view()["decodeAccepted"]==1))
        d.utterance(voiced=1,quiet=voice_fixture.FOLLOW_SILENT_END+4)
        self.assertTrue(voice_fixture.wait(lambda:src.diagnostic_view()["incompleteReason"]=="short"))
        src.stop("expired");self.assertTrue(src.join(2));self.assertTrue(src.release_known)
        before=src.diagnostic_view()
        actual=_local_source_diagnostic(src)
        self.assertEqual(set(actual),{"validFrames","voicedFrames","quietFrames","maxConsecutiveQuiet",
            "quietGatePasses","onsets","segments","decodeStarted","decodeAccepted","incompleteCount",
            "incompleteReason","retireReason","captureFailureKind"})
        self.assertEqual(actual,{name:before[name] for name in actual})
        self.assertEqual(actual["validFrames"],actual["voicedFrames"]+actual["quietFrames"])
        self.assertGreater(actual["validFrames"],0);self.assertGreaterEqual(actual["quietGatePasses"],1)
        self.assertEqual((actual["segments"],actual["decodeStarted"],actual["decodeAccepted"]),(1,1,1))
        self.assertEqual((actual["incompleteCount"],actual["incompleteReason"],actual["retireReason"]),(1,"short","expired"))
        self.assertEqual((d.device.names().count("open"),d.device.names().count("close")),(1,1))


@skipUnless(shutil.which("openssl"),"owned local TLS fixture requires OpenSSL")
class WireDiagnostics(TestCase):
    setUpClass=classmethod(wire_fixture.ActualWire.setUpClass.__func__)
    setUp=wire_fixture.ActualWire.setUp
    request=wire_fixture.ActualWire.request
    success=wire_fixture.ActualWire.success

    def set_turn(self,revision,goal,search=True,task="task-1"):
        wire_fixture.ActualWire.set_turn(self,revision,goal,search,task)
        # Trusted binder position equivalent; never an HTTP field.
        self.current=replace(self.current,bound_ordinal=revision,root_first_ordinal=1)

    def first_search(self):
        goal=self.current.goal
        self.assertEqual(self.request(MODEL_PATH,wire_fixture.wire_body(goal))[0],200)
        status,raw=self.request(SEARCH_PATH,{"query":self.srv.query,"count":3,"need_content":False})
        self.assertEqual(status,200)
        _,_,rendered=_sources(raw,3)
        assistant=[{"type":"tool_use","id":"toolu_fixture","name":"web_search",
                    "input":{"queries":[self.srv.query]}}]
        return wire_fixture.wire_body(goal,assistant=assistant,result=rendered)

    def test_actual_local_tls_search_then_final_and_direct_no_retry(self):
        second=self.first_search()
        before=self.relay.termination_observations()[1]
        self.assertEqual(before,dict(messages_attempted=1,messages_validated=1,search_attempted=1,
                     search_validated=1,first_result="tool_use",final_model_validated=False,failure_stage="none"))
        self.assertEqual(self.request(MODEL_PATH,second)[0],200)
        old=self.current.token
        self.set_turn(2,"虚构另一公开目标")
        self.srv.query=None
        self.assertEqual(self.request(MODEL_PATH,wire_fixture.wire_body(self.current.goal))[0],200)
        slots=self.relay.termination_observations()
        self.assertEqual(slots[1],{**before,"messages_attempted":2,"messages_validated":2,"final_model_validated":True})
        self.assertEqual(slots[2],dict(messages_attempted=1,messages_validated=1,search_attempted=0,
                     search_validated=0,first_result="direct",final_model_validated=True,failure_stage="none"))
        self.assertEqual(self.request(MODEL_PATH,second,token=old)[0],403)
        self.assertEqual(self.relay.termination_observations(),slots)
        self.assertEqual(len(self.srv.received),4)
        for secret in (wire_fixture.KEY,old,wire_fixture.QUERY,wire_fixture.MOON["url"],self.current.goal):
            self.assertNotIn(secret,json.dumps(slots,ensure_ascii=False))
        self.assertEqual(self.relay.report(),dict(messages_attempted=3,messages_validated=3,
                                                  search_attempted=1,search_validated=1))

    def test_actual_local_tls_first_search_then_typed_unknown_timeout(self):
        second=self.first_search()
        # A typed local timeout observed before the third upstream connection.
        # Not an actual retry or inference that a remote request otherwise ran.
        with patch("desktop.assistant.public_search_wire.HTTPSConnection",
                   side_effect=TimeoutError("fictional private diagnostic must not be copied")) as https:
            self.assertEqual(self.request(MODEL_PATH,second)[0],403)
            self.assertEqual(self.request(MODEL_PATH,second)[0],403)
            https.assert_called_once()
        self.assertEqual(len(self.srv.received),2)
        self.assertEqual(self.relay.termination_observations()[1],
                         dict(messages_attempted=2,messages_validated=1,search_attempted=1,search_validated=1,
                              first_result="tool_use",final_model_validated=False,failure_stage="timeout_observed"))

    def test_pre_wire_rejection_and_invalid_response_are_not_validated(self):
        wrong=wire_fixture.wire_body("虚构错误目标")
        self.assertEqual(self.request(MODEL_PATH,wrong)[0],403)
        slot=self.relay.termination_observations()[1]
        self.assertEqual(slot["messages_attempted"],0)
        self.assertEqual(slot["first_result"],"not_observed")
        self.assertEqual(slot["failure_stage"],"request_or_current_rejected")
        self.set_turn(2,"虚构合法公开目标")
        self.srv.query=None;self.srv.model_stop="max_tokens"
        self.assertEqual(self.request(MODEL_PATH,wire_fixture.wire_body(self.current.goal))[0],403)
        slot=self.relay.termination_observations()[2]
        self.assertEqual((slot["messages_attempted"],slot["messages_validated"]),(1,0))
        self.assertFalse(slot["final_model_validated"])
        self.assertEqual(slot["failure_stage"],"response_or_current_rejected")
        self.assertEqual(len(self.srv.received),1)
