"""Actual ordered Capture and Host, synthetic device and ASR only."""
import threading,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from desktop.voice.mic import Capture
from desktop.voice.test_continuous import Driver,wait
from desktop.assistant.ordinary_audio_consent import fixture_listening_approval
from desktop.assistant.continuous_listening import ListeningFixtureController


class SourceFixture(unittest.TestCase):
    def setUp(self):
        self.owner=object();self.approval=fixture_listening_approval(self.owner)
        self.driver=Driver(self,ordered=True)
        self.calls=[];self.admitted=[];self.held=None;self.entered=threading.Event()
        self.release_expected=True
        def asr(seg,current):
            self.calls.append((seg.generation,seg.epoch,seg.ordinal,len(seg.pcm),current))
            self.entered.set()
            if self.held is not None and len(self.calls)==1:self.held.wait(5)
            return "synthetic final "+str(len(self.calls))
        def submit(receipt):
            if not receipt.claim(self.owner):return False
            self.admitted.append(receipt);return True
        self.c=ListeningFixtureController(self.approval,self.owner,
            start_capture=lambda **kw:Capture.start(**kw),transcribe=asr,submit=submit)
        self.addCleanup(self.finish)
    def finish(self):
        if self.held is not None:self.held.set()
        self.assertIs(self.c.shutdown_confirmed(),self.release_expected)
    def control(self,action):
        return self.c.control(self.owner,action,self.c.view()["captureRevision"])
    def open(self):
        self.assertTrue(self.control("start"))
        s=self.c._source
        self.assertTrue(wait(lambda:s._scope is not None))
        for _ in range(34):self.driver.push(self.driver.frame(0))
        self.assertTrue(wait(lambda:s.diagnostic_view()["quietGatePasses"]==1))
        return s
    def say(self):
        self.driver.utterance(3500,voiced=10,quiet=32)
    def test_two_finals_then_mute_and_new_generation(self):
        self.assertEqual(self.driver.device.names(),[])
        self.assertFalse(self.c.control(object(),"start",1))
        self.assertFalse(self.c.control(self.owner,"start",0))
        s=self.open()
        self.say();self.assertTrue(wait(lambda:len(self.admitted)==1))
        self.say();self.assertTrue(wait(lambda:len(self.admitted)==2))
        self.assertEqual([(r.generation,r.ordinal) for r in self.admitted],[(1,1),(1,2)])
        self.assertFalse(self.admitted[0].claim(self.owner))
        self.assertEqual(self.driver.device.names().count("open"),1)
        self.assertTrue(self.control("mute"))
        self.assertTrue(s.join(2) and s.release_known is True)
        self.assertEqual(self.c.view()["stage"],"muted")
        s2=self.open();self.assertIsNot(s2,s)
        self.say();self.assertTrue(wait(lambda:len(self.admitted)==3))
        self.assertEqual((self.admitted[-1].generation,self.admitted[-1].ordinal),(2,1))
        self.assertEqual(self.driver.device.names().count("open"),2)
        self.assertEqual(len(self.calls),3)
        self.assertTrue(self.control("revoke"))
        self.assertTrue(s2.join(2) and s2.release_known is True)
        self.assertEqual(self.driver.device.names().count("close"),2)
        self.assertFalse(self.control("start"))
    def test_opt_in_activation_archive_keeps_mute_and_frame_stall_separate(self):
        self.assertIsNone(self.c.activation_diagnostics()) # explicit opt-in only
        self.c._aggregate_timings=True
        first=self.open();self.say()
        self.assertTrue(wait(lambda:first.diagnostic_view()["decodeAccepted"]==1))
        self.assertTrue(self.control("mute"));self.assertTrue(first.join(2))
        initial=self.c.activation_diagnostics()
        self.assertEqual(initial["previous"],[])
        self.assertEqual(initial["current"]["retiredBy"],{"temporary_mute":1})
        self.assertEqual(initial["current"]["accepted"],1)
        second=self.open()
        before=self.c.activation_diagnostics()
        self.assertEqual(before["archivedCount"],1)
        self.assertEqual(before["previous"],[initial["current"]])
        self.assertEqual(before["current"]["accepted"],0)
        # The next activation experiences an actual ordered source stall;
        # it is not an explicit mute or an inferred provider failure.
        self.assertTrue(wait(lambda:second.reason=="frame_stall",2))
        self.assertTrue(second.join(2))
        after=self.c.activation_diagnostics()
        self.assertEqual(after["retireCounts"],{"temporary_mute":1,"frame_stall":1})
        self.assertEqual(after["captureFailureCounts"],{})
        self.assertEqual(after["current"]["retiredBy"],{"frame_stall":1})
        self.assertEqual(after["current"]["releaseKnown"],1)
        self.assertEqual(after["current"]["joined"],1)
        self.assertEqual(after["previous"][0]["endpoint"]["sampleCount"],1)
        # A diagnostic caller cannot mutate the retained archive.
        after["previous"][0]["accepted"]=999
        self.assertEqual(self.c.activation_diagnostics()["previous"][0]["accepted"],1)

    def test_archive_is_bounded_and_rejects_arbitrary_diagnostics(self):
        from types import SimpleNamespace
        from desktop.assistant.continuous_listening import ACTIVATION_WINDOW,_activation_observation
        import json
        self.c._aggregate_timings=True
        raw=dict(decodeStarted=2,decodeAccepted=1,validFrames=True,onsets="private-onset",
                 segments=2,incompleteCount=-2,quietGatePasses=1,retireReason="capture_failed",
                 captureFailureKind="callback_queue_full",incompleteReason="private-incomplete",
                 listeningLatency={"sampleCount":1,"completedCount":1,"queue":{"p50Ms":10,"p95Ms":12},
                                   "asr":{"p50Ms":"private-asr","p95Ms":20},"host":{"p50Ms":50,"p95Ms":10},
                                   "sealedToAccepted":{"p50Ms":13,"p95Ms":float("inf")},"private":"body"},
                 listeningEndpoint={"sampleCount":1,"sealedCount":2,"quietAudioTail":{"p50Ms":780,"p95Ms":780}},
                 private="no source content")
        source=SimpleNamespace(_cond=threading.RLock(),diagnostic_view=lambda:raw,reason="capture_failed",
                               release_known=True,join=lambda timeout:True,_stream_issue="asr_unconfirmed")
        result=_activation_observation(source)
        self.assertEqual(result["captureFailureBy"],{"callback_queue_full":1})
        self.assertEqual(result["lastIssue"],{"asr_unconfirmed":1})
        self.assertIsNone(result["validFrames"]);self.assertIsNone(result["incompleteCount"])
        self.assertIsNone(result["onsets"])
        self.assertEqual(result["latency"]["queue"],{"p50Ms":10,"p95Ms":12})
        self.assertEqual(result["latency"]["asr"],{"p50Ms":None,"p95Ms":None})
        self.assertEqual(result["latency"]["host"],{"p50Ms":None,"p95Ms":None})
        self.assertEqual(result["latency"]["sealedToAccepted"],{"p50Ms":None,"p95Ms":None})
        self.assertNotIn("private",json.dumps(result,allow_nan=False))
        source.reason="foreign-private-reason";source._stream_issue="foreign-private-issue"
        self.assertEqual(_activation_observation(source)["retiredBy"],{"unknown":1})
        self.assertEqual(_activation_observation(source)["captureFailureBy"],{})
        source.reason="capture_failed"
        for _ in range(ACTIVATION_WINDOW+3):self.c._archive_activation(source)
        snapshot=self.c.activation_diagnostics()
        self.assertEqual(snapshot["archivedCount"],ACTIVATION_WINDOW+3)
        self.assertEqual(len(snapshot["previous"]),ACTIVATION_WINDOW)
        self.assertEqual(snapshot["retireCounts"],{"capture_failed":ACTIVATION_WINDOW+3})
        self.assertEqual(snapshot["captureFailureCounts"],{"callback_queue_full":ACTIVATION_WINDOW+3})
        self.assertIsNone(snapshot["current"])
        self.assertNotIn("private",json.dumps(snapshot,allow_nan=False))

    def test_only_actual_accepted_inflight_receipt_may_join_voice_marks(self):
        from desktop.assistant.first_turn_metrics import FirstTurnMetrics
        m=FirstTurnMetrics();captured=[]
        def submit(r):
            before=r.source._timing_marks_for_claimed_final(r)
            if not r.claim(self.owner):return False
            after=r.source._timing_marks_for_claimed_final(r)
            turn=m.begin("voice",after);m.mark(turn,"routeHint")
            captured.append((r,before,after));return True
        self.c._submit=submit;s=self.open();self.say()
        self.assertTrue(wait(lambda:s.diagnostic_view()["decodeAccepted"]==1))
        self.assertEqual(len(captured),1);r,before,after=captured[0]
        self.assertIsNone(before);self.assertGreaterEqual(after[1],after[0])
        self.assertIsNone(s._timing_marks_for_claimed_final(r))
        self.assertEqual(m.snapshot()["sources"]["voice"]["durations"]["voiceSealToRoute"]["n"],1)

    def test_busy_preserves_sealed_order(self):
        self.held=threading.Event()
        s=self.open();self.say()
        self.assertTrue(self.entered.wait(1))
        self.say();self.assertTrue(wait(lambda:s._pending is not None))
        self.assertTrue(self.calls[0][-1]())
        self.held.set()
        self.assertTrue(wait(lambda:len(self.admitted)==2))
        self.assertEqual([(r.generation,r.ordinal) for r in self.admitted],[(1,1),(1,2)])
        self.assertEqual(len(self.calls),2)
        self.assertTrue(wait(lambda:s.diagnostic_view()["listeningLatency"]["sampleCount"]==2))
        metrics=s.diagnostic_view()["listeningLatency"]
        self.assertEqual(metrics["completedCount"],2)
        for name in ("queue","asr","host","sealedToAccepted"):
            self.assertTrue(0<=metrics[name]["p50Ms"]<=metrics[name]["p95Ms"])
        self.assertEqual(set(metrics),{"sampleCount","completedCount","queue","asr","host","sealedToAccepted"})
    def test_internal_correction_pause_remains_one_final_then_rearms_without_second_gate(self):
        s=self.open()
        self.assertTrue(wait(lambda:s.diagnostic_view()["validFrames"]>=self.driver.scheduled))
        # Same spoken turn: e.g. a short phrase followed by a 240ms thinking
        # pause and additional speech. No interpretation of the PCM as words.
        self.driver.utterance(3500,voiced=12,quiet=8)
        self.driver.utterance(3100,voiced=14,quiet=25)
        self.assertTrue(wait(lambda:s.diagnostic_view()["validFrames"]>=self.driver.scheduled))
        self.assertEqual(self.calls,[])
        d=s.diagnostic_view()
        self.assertEqual(d["onsets"],1);self.assertEqual(d["segments"],0)
        self.assertEqual(d["consecutiveQuiet"],25)
        # Once this within-turn pause is observed, acoustic endpoint
        # extends to the approved 780ms. Exactly one whole upload follows.
        self.driver.push(self.driver.frame(0))
        self.assertTrue(wait(lambda:len(self.admitted)==1))
        self.assertEqual(s.diagnostic_view()["endpointQuietFrames"],26)
        kept=12+8+14+19  # both speech runs, internal pause, capped quiet tail
        self.assertLessEqual(kept*960,self.calls[0][3])
        self.assertLessEqual(self.calls[0][3],(kept+5)*960)
        # The next short turn requires neither a new mic/open nor another
        # initial quiet gate and returns to the shorter 570ms endpoint.
        self.driver.utterance(3300,voiced=10,quiet=19)
        self.assertTrue(wait(lambda:len(self.admitted)==2))
        self.assertEqual([r.ordinal for r in self.admitted],[1,2])
        self.assertEqual(s.diagnostic_view()["endpointQuietFrames"],19)
        self.assertEqual(s.diagnostic_view()["quietGatePasses"],1)
        self.assertEqual(self.driver.device.names().count("open"),1)

    def test_pause_longer_than_short_endpoint_keeps_both_ordered_finals_under_asr_delay(self):
        self.held=threading.Event()
        s=self.open()
        # An acoustic pause of 600ms after short speech legitimately seals
        # a first complete utterance. A new voiced run is not required to
        # wait for the first network decode or a new wake/activation.
        self.driver.utterance(3500,voiced=12,quiet=20)
        self.assertTrue(self.entered.wait(1))
        self.driver.utterance(3100,voiced=14,quiet=19)
        self.assertTrue(wait(lambda:s._pending is not None))
        self.assertEqual(len(self.calls),1);self.assertTrue(self.calls[0][-1]())
        self.assertEqual(s.diagnostic_view()["quietGatePasses"],1)
        self.assertEqual(s.diagnostic_view()["segments"],2)
        self.held.set()
        self.assertTrue(wait(lambda:s.diagnostic_view()["decodeAccepted"]==2))
        self.assertEqual([r.ordinal for r in self.admitted],[1,2])
        self.assertEqual(self.admitted[0].generation,self.admitted[1].generation)
        self.assertEqual(self.admitted[0].epoch,self.admitted[1].epoch)
        self.assertEqual(self.driver.device.names().count("open"),1)
        self.assertIsNone(s.reason)

    def test_mute_denies_late_and_resume_requires_both_joins(self):
        self.held=threading.Event()
        s=self.open();self.say();self.assertTrue(self.entered.wait(1))
        self.assertTrue(self.control("mute"))
        self.assertTrue(wait(lambda:s.release_known is True))
        self.assertFalse(s.join(0))
        self.assertFalse(self.control("start"))
        self.assertFalse(self.calls[0][-1]())
        self.held.set();self.assertTrue(s.join(2));self.assertEqual(self.admitted,[])
        s2=self.open();self.say()
        self.assertTrue(wait(lambda:len(self.admitted)==1))
        self.assertEqual((self.admitted[0].generation,self.admitted[0].ordinal),(2,1))
        self.assertEqual(self.driver.device.names().count("open"),2)
    def test_revoke_late_never_reopens(self):
        self.held=threading.Event()
        s=self.open();self.say();self.assertTrue(self.entered.wait(1))
        self.assertTrue(self.control("revoke"))
        self.assertFalse(self.calls[0][-1]())
        self.held.set();self.assertTrue(s.join(2))
        self.assertTrue(s.release_known);self.assertEqual(self.admitted,[])
        self.assertFalse(self.control("start"))
    def test_bounded_overload_explicit_not_later_replayed(self):
        self.c._aggregate_timings=True
        self.held=threading.Event()
        s=self.open();self.say();self.assertTrue(self.entered.wait(1))
        self.say();self.assertTrue(wait(lambda:s._pending is not None))
        self.say();self.assertTrue(wait(lambda:s.reason=="decoder_backlog"))
        self.assertEqual(self.c.view()["incomplete"],"decoder_backlog")
        self.assertFalse(self.calls[0][-1]())
        self.held.set();self.assertTrue(s.join(2))
        self.assertEqual(self.admitted,[]);self.assertEqual(len(self.calls),1)
        self.assertFalse(self.control("start"))
        observed=self.c.activation_diagnostics()
        self.assertEqual(observed["retireCounts"],{"decoder_backlog":1})
        self.assertEqual(observed["current"]["lastIssue"],{"decoder_backlog":1})
        self.assertEqual(observed["current"]["jobStarted"],1)
        self.assertEqual(observed["current"]["accepted"],0)
    def test_unknown_release_never_reopens(self):
        # The fixture replacement must not quarantine the real process-wide
        # Capture slot used by unrelated tests after the expected failure.
        with patch.object(Capture,"_active",threading.Lock()):
            s=self.open()
            self.driver.device.fail_close=True
            self.release_expected=False
            self.assertTrue(self.control("mute"))
            self.assertTrue(s.join(2));self.assertIs(s.release_known,False)
            self.assertEqual(self.c.view()["stage"],"release_unknown")
            self.assertFalse(self.control("start"))
            self.assertEqual(self.driver.device.names().count("open"),1)
            self.assertEqual(self.driver.device.names().count("close"),1)

    def test_long_utterance_complete_without_old_short_cap(self):
        s=self.open()
        self.driver.utterance(3500,voiced=320,quiet=26)
        self.assertTrue(wait(lambda:len(self.admitted)==1))
        self.assertEqual(len(self.calls),1)
        self.assertGreater(self.calls[0][3],245*960)
        self.assertLessEqual(self.calls[0][3],666*960)
        self.assertEqual(s.diagnostic_view()["endpointQuietFrames"],26)
        self.assertEqual(s.diagnostic_view()["endpointExtendedCount"],1)
        endpoint=s.diagnostic_view()["listeningEndpoint"]
        self.assertEqual(endpoint["sampleCount"],1)
        self.assertEqual(endpoint["quietAudioTail"],{"p50Ms":780,"p95Ms":780})
        self.assertGreaterEqual(endpoint["lastVoicedObservationToSeal"]["p50Ms"],0)
        # An old receipt does not disclose later timing marks or gain authority.
        self.assertIsNone(s._timing_marks_for_claimed_final(self.admitted[0]))

    def test_quiet_frames_never_transcribe(self):
        s=self.open()
        for _ in range(150):self.driver.push(self.driver.frame(0))
        self.assertTrue(wait(lambda:s.diagnostic_view()["validFrames"]>=150))
        self.assertEqual(self.calls,[])
        self.assertEqual(s.diagnostic_view()["listeningEndpoint"]["sampleCount"],0)
        self.assertIsNone(s.diagnostic_view()["listeningEndpoint"]["quietAudioTail"]["p50Ms"])


class ActivatedSourceArchive(unittest.TestCase):
    def test_persistent_scope_rebind_retains_prior_source_termination(self):
        from desktop.assistant import Assistant
        from desktop.assistant.persistent_interaction_consent import NativeInteractionConsent
        from desktop.assistant.ordinary_audio_consent import activated_listening_fixture
        from desktop.qa.test_persistent_interaction_consent import scope_for
        t=Path(self.enterContext(tempfile.TemporaryDirectory()))
        assistant=Assistant(t/"profile.sqlite3");owner=object();scope=scope_for()
        self.enterContext(patch("desktop.assistant.persistent_interaction_consent.present_native_interaction_scope",return_value=True))
        driver=Driver(self,ordered=True)
        controller=None
        def start(a):
            nonlocal controller
            approval=activated_listening_fixture(owner,a)
            asr=lambda segment,current:"synthetic" if current() else None
            if controller is None:
                controller=ListeningFixtureController(approval,owner,start_capture=lambda **kw:Capture.start(**kw),
                    transcribe=asr,submit=lambda r:r.claim(owner),aggregate_timings=True)
            else:
                self.assertTrue(controller.rebind_activation(owner,approval,asr))
            return controller.control(owner,"start",controller.view()["captureRevision"])
        def retire(a):
            if controller is not None and controller._source is not None and controller._source.reason is None:
                controller.control(owner,"mute",controller.view()["captureRevision"])
            return True
        def released(a):
            src=controller._source if controller is not None else None
            return src is None or src.release_known is True and src.join(0)
        consent=NativeInteractionConsent(assistant,owner,selected=lambda:scope,ready=lambda _:True,
            os_permission=lambda _:True,start=start,retire=retire,released=released)
        self.addCleanup(consent.shutdown)
        def arm():
            self.assertTrue(consent.enable(owner))
            src=controller._source
            self.assertTrue(wait(lambda:src._scope is not None))
            for _ in range(34):driver.push(driver.frame(0))
            self.assertTrue(wait(lambda:src.diagnostic_view()["quietGatePasses"]==1))
            return src
        first=arm()
        driver.utterance(3500,voiced=10,quiet=32)
        self.assertTrue(wait(lambda:first.diagnostic_view()["decodeAccepted"]==1))
        self.assertTrue(wait(lambda:first.reason=="frame_stall",2))
        self.assertTrue(first.join(2))
        second=arm()
        self.assertIsNot(first,second)
        observed=controller.activation_diagnostics()
        self.assertEqual(observed["archivedCount"],1)
        self.assertEqual(observed["previous"][0]["retiredBy"],{"frame_stall":1})
        self.assertEqual(observed["previous"][0]["accepted"],1)
        self.assertEqual(observed["current"]["accepted"],0)
        self.assertTrue(consent.mute(owner));self.assertTrue(second.join(2))
        self.assertEqual(controller.activation_diagnostics()["retireCounts"],{"frame_stall":1,"temporary_mute":1})


class HostFixture(unittest.TestCase):
    def test_actual_companion_private_owner_and_independent_input_acceptance(self):
        from desktop.assistant import Assistant
        from desktop.assistant.official_desktop_link import OfficialDesktopLink
        from desktop.qa.native_official_companion_text import CompanionHost
        with tempfile.TemporaryDirectory() as t:
            path=Path(t);pair=path/"pair";pair.mkdir(mode=0o700)
            link=OfficialDesktopLink(pair,"a"*64,object(),fixture=True)
            h=CompanionHost(Assistant(path/"state.sqlite3"),dsh=link,dsh_text_only=True)
            owner=object();approval=fixture_listening_approval(owner)
            d=Driver(self,ordered=True);admitted=[]
            try:
                self.assertFalse(h.bind_listening_fixture(approval,owner,start_capture=Capture.start,
                    transcribe=lambda *_:"synthetic",admit=lambda _:True))
                self.assertTrue(h.bind_listening_fixture(approval,owner,
                    start_capture=lambda **kw:Capture.start(**kw),
                    transcribe=lambda seg,current:"fixture "+str(seg.ordinal) if current() else None,
                    admit=lambda r:admitted.append(r) or True))
                self.assertFalse(h.command(dict(kind="voice_capture",enabled=True,captureRevision=1)))
                self.assertFalse(h.native_listening_fixture_control(object(),"start",1))
                self.assertEqual(d.device.names(),[])
                self.assertTrue(h.native_listening_fixture_control(owner,"start",1))
                src=h._listening_fixture._source
                self.assertTrue(wait(lambda:src._scope is not None))
                for _ in range(34):d.push(d.frame(0))
                self.assertTrue(wait(lambda:src.diagnostic_view()["quietGatePasses"]==1))
                for i in range(2):
                    d.utterance(3500,voiced=10,quiet=32)
                    self.assertTrue(wait(lambda:len(admitted)==i+1))
                self.assertFalse(admitted[0].claim(owner))
                # Exact original Host Stop remains independent of the mic
                # and its next accepted utterance. No model is launched.
                from desktop.host import _LocalReply
                pending=_LocalReply()
                with h.lock:h._local_reply=pending;h.phase="thinking"
                self.assertTrue(h.command(dict(kind="stop",localReplyId=pending.id)))
                self.assertTrue(pending.revoked)
                self.assertTrue(src.current(src._token))
                d.utterance(3500,voiced=10,quiet=32)
                self.assertTrue(wait(lambda:len(admitted)==3))
                # Conversely microphone mute does not revoke the active
                # (synthetic) independent reply.
                pending2=_LocalReply()
                with h.lock:h._local_reply=pending2;h.phase="thinking"
                rev=h.snapshot(native=True)["listeningFixture"]["captureRevision"]
                self.assertTrue(h.native_listening_fixture_control(owner,"mute",rev))
                self.assertTrue(src.join(2) and src.release_known is True)
                self.assertEqual(h.snapshot(native=True)["listeningFixture"]["stage"],"muted")
                # Mic off never revokes already accepted Host input facts.
                self.assertEqual([r.ordinal for r in admitted],[1,2,3])
                self.assertFalse(pending2.revoked)
                self.assertFalse(link.used)
                self.assertFalse(h.command(dict(kind="text",text="not an official D task")))
                rev=h.snapshot(native=True)["listeningFixture"]["captureRevision"]
                self.assertTrue(h.native_listening_fixture_control(owner,"start",rev))
                self.assertIsNot(src,h._listening_fixture._source)
            finally:
                h.begin_shutdown(wait_for_voice=True)
            self.assertTrue(h._listening_fixture.shutdown_confirmed())
            self.assertFalse(h._listening_fixture.view()["authorized"])
