"""Independent A/voice integration through the original private native owner.

Software fixtures only: no real GUI, DSH, microphone, screen pixels, or model.
The existing authenticated pipe and original Host/consent logic are exercised;
the synthetic peer does not testify to an actual cloud answer or OS release.
"""
import asyncio
import contextlib
import hashlib
import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from computer_engine.runtime import multi_target_wire as wire
from computer_engine.runtime.direct_first_provider import KEY_SLOT
from computer_engine.runtime.native_control import NativePipeOwner
from computer_engine.runtime.owner_generation import BrainStartupExited, OwnerGeneration, OwnerLaunchStageError
from computer_engine.runtime.native_owner_process import NativeOwnerLaunchError
from desktop.assistant.first_turn_metrics import NativeStartupMetrics
from desktop.native.native_editor_lifecycle import NativeEditorLifecycle
from desktop.assistant import Assistant
from desktop.assistant.direct_listening_asr import DirectListeningAsrAccess, direct_recipient
from desktop.assistant.direct_native_launcher import (
    DirectNativeLauncher, InstalledDirectSelection, direct_voice_scope, installed_factory,
)
from desktop.qa import native_official_companion_text as companion
from desktop.qa.test_direct_native_launcher import CLOCK, Process, Writer


def config_at(root,*,c_trial=None,d_only_candidate=None):
    p=root/"verified-python"
    n=root/"verified-owner"
    p.write_bytes(b"synthetic installed interpreter")
    n.write_bytes(b"synthetic installed owner")
    engine=root/"engine"
    engine.mkdir(mode=0o700)
    sha=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
    cfg=None if d_only_candidate is None else d_only_candidate.config
    return InstalledDirectSelection(p,sha(p),n,sha(n),engine,8765,
        None if cfg is None else cfg.workspace_id,None if cfg is None else cfg.workspace_path,None if cfg is None else cfg.agent_preset,
        screen="selected-display",input="none" if c_trial is None else "selected-display",display=2,target_signature="c"*64,
        target_label="Synthetic selected display",dsh_enabled=cfg is not None,audio_enabled=True,
        audio_transport="direct",c_trial=c_trial,d_only_candidate=d_only_candidate)


class AOnlyWriter(Writer):
    """Synthetic peer exercising the exact original v2 reservation/ACK wire."""
    def __init__(self,reader):
        super().__init__(reader)
        self.headers={}
        self.reservations={}
        self.receipts={}
        self.model_requests=[]
        self.pending=None
        self.hold=False
        self.technical_c=False

    def _reply(self,message):
        self.push(dict(type="first_decision",data=message))

    def write(self,raw):
        super().write(raw)
        ctl=json.loads(raw)
        if ctl["kind"]!="input" or ctl["event"]["type"]!="first_decision":return
        d=ctl["event"]["request"]
        rid=d["request_id"]
        op=d["op"]
        if op=="reserve":
            self.headers[rid]=d
            reserved=wire.owner_reserved(d,nonce="f"*64,frame_hash="e"*64 if d["want_frame"] else None,
                                         max_tokens=600)
            self.reservations[rid]=reserved
            self._reply(reserved)
            return
        h,r=self.headers[rid],self.reservations[rid]
        if op=="request":
            self.model_requests.append(d)
            self._reply(wire.owner_reply(h,r,"submitted",local_only=True))
            if self.technical_c:
                result=wire.owner_reply(h,r,"receipt",status="completed",model_terminal=True,
                     route="C",relation="new",goal=d["text"],target_alias="new",proposal_hash="c"*64)
                self.receipts[rid]=result;self._reply(result);return
            self._reply(wire.owner_reply(h,r,"provisional",route="A"))
            answer="合成答复："+d["text"]
            self._reply(wire.owner_reply(h,r,"provisional",delta=answer))
            result=wire.owner_reply(h,r,"receipt",status="completed",model_terminal=True,
                                    route="A",disposition="ready",answer=answer)
            self.receipts[rid]=result
            if self.hold:self.pending=result
            else:self._reply(result)
        elif op=="accept":
            if self.technical_c:
                self._reply(wire.owner_reply(h,r,"retired",local_only=True));return
            self._reply(wire.owner_reply(h,r,"claimed",route="A",local_only=True,
                         dsh_session_ref=None,receipt_hash=d["receipt_hash"]))
        elif op=="cancel":
            self._reply(wire.owner_reply(h,r,"retired",local_only=True))


class StandaloneIntegration(unittest.TestCase):
    c_trial=None
    capture_with_driver=False
    d_only_candidate=None
    def d_only_launcher(self,root):return None
    def setUp(self):
        root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.config=config_at(root,c_trial=self.c_trial,d_only_candidate=getattr(self,"d_only_candidate",None))
        self.h=companion.CompanionHost(Assistant(root/"profile.sqlite3"),dsh=None,dsh_text_only=True,
                                       native_direct_only=True)
        self.enterContext(patch.dict(os.environ,{KEY_SLOT:"synthetic-not-a-real-key"}))
        self.enterContext(patch("desktop.assistant.direct_native_launcher.local_clock_ref",return_value=CLOCK))
        self.enterContext(patch("computer_engine.runtime.direct_owner_bootstrap.local_clock_ref",return_value=CLOCK))
        self.enterContext(patch("desktop.assistant.direct_native_launcher.OfficialOwnerAccess",
                                side_effect=AssertionError("no D owner in direct P0")))
        self.enterContext(patch("desktop.assistant.official_desktop_speech.OfficialListeningAsrAccess.native_recipient",
                                side_effect=AssertionError("no paired ASR lookup")))
        self.enterContext(patch("desktop.assistant.direct_listening_asr.HTTPSConnection",
                                side_effect=AssertionError("no live ASR in fixture")))
        if self.capture_with_driver or self._testMethodName=="test_twelve_alternating_keyboard_and_sealed_voice_share_one_conversation":
            # Keep actual Capture.start bound throughout native owner setup;
            # this case substitutes only the PortAudio device and PCM frames.
            pass  # Driver is installed after the other fixture patches.
        else:
            self.capture=self.enterContext(patch("desktop.voice.mic.Capture.start",
                                                 side_effect=AssertionError("physical capture forbidden")))
            # Original source construction/type/lease and consent are used;
            # hardware-arming alone is replaced. Stop/mute still retire the
            # never-open source via its actual release witness.
            self.start=self.enterContext(patch("desktop.voice.continuous.ContinuousSpeechSource.start",
                                               autospec=True,return_value=object()))
        self.processes=[];self.reviews=[];self.launch_faults=[];self.launch_generations=[]
        self.h._native_startup_metrics=NativeStartupMetrics()
        async def launch(**kw):
            self.assertTrue(kw["direct_activation_current"]())
            self.launch_generations.append(kw["direct_selection"].generation)
            if self.launch_faults:
                fault=self.launch_faults.pop(0)
                if callable(fault):fault()
                else:raise fault
            # The real OwnerGeneration rechecks this after brain/child
            # startup too; a delayed synthetic launch must not bypass it.
            if not kw["direct_activation_current"]():raise OwnerLaunchStageError("activationBeforeNative")
            self.assertEqual(kw["provider_env"],{KEY_SLOT:"synthetic-not-a-real-key"})
            driving=self.c_trial is not None
            self.assertEqual(kw["mode"],"drive" if driving else "guide")
            self.assertEqual(kw["drive_selected"],driving)
            self.assertEqual(kw["direct_review"]["input"],self.config.input)
            if driving:self.assertEqual(kw["direct_selection"].c_trial,self.c_trial)
            from desktop.assistant.native_c_trial import native_review_matches
            self.assertTrue(native_review_matches(self.c_trial,kw["direct_review"]))
            reader=asyncio.StreamReader();writer=AOnlyWriter(reader);pipe=NativePipeOwner(reader,writer)
            await pipe.start(brain_url="ws://127.0.0.1:8765/v1/session",mode=kw["mode"],
                drive_selected=kw["drive_selected"],direct_review=kw["direct_review"],display=kw["display"])
            p=Process(reader,writer,pipe);self.processes.append(p);return p
        self.enterContext(patch("desktop.assistant.direct_native_launcher.OwnerGeneration.launch",side_effect=launch))
        self.launcher=DirectNativeLauncher(self.h,None,self.config,d_only_launcher=getattr(self,"d_only_launcher",lambda _root:None)(root))
        self.addCleanup(self.launcher.close)
        self.addCleanup(self.h.begin_shutdown)
        self.binding=self.launcher.binding()
        self.assertTrue(self.h.bind_activated_listening_native(self.binding.owner,self.binding.binding))
        self.consent=self.h._interaction_consent
        self.owner=self.binding.owner
        self.enterContext(patch("desktop.assistant.persistent_interaction_consent.present_native_interaction_scope",
                                side_effect=lambda scope:self.reviews.append(scope) or True))
        self.enterContext(patch("desktop.assistant.persistent_interaction_consent._present_current_native_review",
                                side_effect=lambda scope,current:current() and (self.reviews.append(scope) or True)))

    def eventually(self,check,timeout=3):
        deadline=time.monotonic()+timeout
        while time.monotonic()<deadline:
            result=check()
            if result:return result
            time.sleep(.01)
        self.fail("fixture condition not reached")

    def native_send(self,text):
        a=self.h.native_first_user_actions()
        ticket=a["begin_text"]()
        self.assertIsNotNone(ticket)
        outcome=[]
        self.assertTrue(a["submit_text"](ticket,text,outcome.append))
        self.assertFalse(a["submit_text"](ticket,"forbidden replay",outcome.append))
        self.eventually(lambda:outcome)
        self.assertEqual(outcome,[True])

    def missing_mic_slot(self):
        # Use the actual native timer callback, not a replacement mute
        # predicate. The missing-slot branch does not need a Gtk widget.
        from desktop.native.native_mic_control import NativeMicButton
        m=object.__new__(NativeMicButton)
        m.slot=None;m.invalid_since=time.monotonic();m.muted_missing=False;m._closed=False
        m.state=self.h.native_interaction_mic_view
        m.local_page=lambda:True;m.actions=self.h.native_interaction_actions()
        return m

    def test_cold_keyboard_survives_actual_hidden_mic_slot_timer(self):
        import threading
        self.guide_review();entered=threading.Event();release=threading.Event()
        def stall():
            entered.set();self.assertTrue(release.wait(4.))
        self.launch_faults=[stall]
        a=self.h.native_first_user_actions();ticket=a["begin_text"]()
        self.assertIsNotNone(ticket);out=[]
        life=NativeEditorLifecycle(submit=lambda value:a["submit_text"](ticket,value,out.append),
                                  cancel=lambda:a["cancel_text"](ticket),current=lambda:True)
        self.assertTrue(life.finish(True,"cold keyboard, hidden mic"))
        self.assertFalse(life.finish(False,""))
        try:
            self.assertTrue(entered.wait(2.))
            m=self.missing_mic_slot()
            time.sleep(.82) # exactly the real elapsed >.75s slot-loss threshold
            self.assertTrue(m.refresh())
            self.assertFalse(m.muted_missing)
            v=m.state()
            self.assertFalse(v.active);self.assertEqual(v.stage,"off")
            self.assertIsNone(v.action)
            self.assertTrue(self.consent._active.local_current())
            self.assertIsNone(self.h._listening_fixture)
        finally:release.set()
        self.eventually(lambda:out)
        self.assertEqual(out,[True])
        self.eventually(lambda:self.answered("cold keyboard, hidden mic"))
        self.assertEqual(len(self.processes),1)
        self.assertEqual(len(self.processes[0].writer.model_requests),1)
        self.assertEqual(self.counts()["ownerActivationLocalMute"],0)
        self.assertEqual(self.counts()["ownerLaunchActivationBeforeNative"],0)
        self.start.assert_not_called();self.capture.assert_not_called()

    def test_text_only_promotion_cannot_mint_asr_even_before_final_mute(self):
        from desktop.assistant.ordinary_audio_consent import activated_listening_direct
        self.guide_review();seen=[];original=self.consent.mute
        def checked_mute(owner):
            a=self.consent._active
            if a is not None and a.text_only and not a.preparing and a.local_current():
                self.assertTrue(a.authority_current()) # original owner grant, not mic intent
                with self.assertRaises(ValueError):activated_listening_direct(owner,a)
                seen.append(True)
            return original(owner)
        with patch.object(self.consent,"mute",side_effect=checked_mute):
            self.editor_send("keyboard cannot mint listening approval",True)
            self.eventually(lambda:self.answered("keyboard cannot mint listening approval"))
        self.assertEqual(seen,[True])
        self.assertIsNone(self.h._listening_fixture)
        self.start.assert_not_called();self.capture.assert_not_called()

    def test_explicit_native_mute_during_keyboard_prepare_is_still_a_veto(self):
        import threading
        self.guide_review();entered=threading.Event();release=threading.Event()
        def stall():
            entered.set();self.assertTrue(release.wait(4.))
        self.launch_faults=[stall]
        a=self.h.native_first_user_actions();ticket=a["begin_text"]()
        self.assertIsNotNone(ticket);out=[]
        self.assertTrue(a["submit_text"](ticket,"explicitly stopped keyboard",out.append))
        try:
            self.assertTrue(entered.wait(2.))
            self.assertTrue(self.consent._active.text_only)
            # A genuine private mute/revoke/lifecycle request still wins;
            # only the erroneous projected watchdog action was removed.
            self.assertTrue(self.h.native_interaction_actions()["mute"]())
            self.assertFalse(self.consent._active.local_current())
        finally:release.set()
        self.eventually(lambda:out);self.assertEqual(out,[False])
        self.assertEqual(self.processes,[])
        self.assertEqual(self.counts()["ownerActivationLocalMute"],1)
        self.assertEqual(self.counts()["ownerLaunchSafeRetry"],0)

    def test_actual_voice_preparation_keeps_missing_slot_safety_mute(self):
        import threading
        self.guide_review();entered=threading.Event();release=threading.Event();out=[]
        def stall():
            entered.set();self.assertTrue(release.wait(4.))
        self.launch_faults=[stall]
        thread=threading.Thread(target=lambda:out.append(self.consent.enable(self.owner)));thread.start()
        try:
            self.assertTrue(entered.wait(2.))
            m=self.missing_mic_slot()
            self.assertEqual(m.state().action,"mute")
            time.sleep(.82)
            self.assertTrue(m.refresh())
            self.assertTrue(m.muted_missing)
            self.assertFalse(self.consent._active.local_current())
        finally:release.set();thread.join(4.)
        self.assertEqual(out,[False]);self.assertEqual(self.processes,[])
        self.assertEqual(self.counts()["ownerActivationLocalMute"],1)
        self.assertEqual(self.counts()["ownerLaunchActivationBeforeNative"],1)
        self.start.assert_not_called();self.capture.assert_not_called()

    def test_actual_voice_source_missing_slot_mutes_but_not_existing_brain(self):
        self.h._measure_native_first=True
        self.guide_review();self.assertTrue(self.consent.enable(self.owner))
        app=self.h._native_first_application
        source=self.h._listening_fixture._source
        self.assertEqual(self.start.call_count,1)
        m=self.missing_mic_slot()
        self.assertEqual(m.state().action,"mute")
        time.sleep(.82)
        self.assertTrue(m.refresh())
        self.assertTrue(m.muted_missing)
        self.assertTrue(source.release_known and source.join(0))
        events=companion._local_performance_summary(self.h)["micControls"]
        self.assertEqual(events["missingSlotMuteAttempt"],1)
        self.assertEqual(events["missingSlotMuteAccepted"],1)
        self.assertEqual(events["muteAttempt"],0)
        self.assertTrue(m.refresh())
        self.assertEqual(companion._local_performance_summary(self.h)["micControls"],events)
        self.assertFalse(self.processes[0].stopped)
        self.assertIs(self.h._native_first_application,app)
        self.editor_send("keyboard after real slot mute",True)
        self.eventually(lambda:self.answered("keyboard after real slot mute"))
        self.assertEqual(len(self.processes[0].writer.model_requests),1)
        self.capture.assert_not_called()
        actions=self.h.native_interaction_actions()
        self.assertTrue(actions["enable"]())
        self.assertTrue(actions["mute"]())
        events=companion._local_performance_summary(self.h)["micControls"]
        self.assertEqual(events["missingSlotMuteAccepted"],1)
        self.assertEqual(events["muteAccepted"],1)
        self.assertEqual(events["enableAccepted"],1)
        self.assertEqual(len(self.processes),1)

    def guide_review(self):
        from desktop.qa.native_startup_guide import Display,_NativeGuideReview
        d=Display(2,"Synthetic selected display",1440,900,1.,"c"*64)
        guide=_NativeGuideReview(SimpleNamespace(profile=self.h.assistant.path,audio_transport="direct",c_trial=self.c_trial),d)
        self.assertTrue(guide.commit(d,confirmed=True))
        self.assertEqual(guide.scope,self.launcher.selected())
        self.assertEqual(self.reviews,[])

    def editor_send(self,text,expected):
        a=self.h.native_first_user_actions();ticket=a["begin_text"]()
        self.assertIsNotNone(ticket);out=[]
        life=NativeEditorLifecycle(submit=lambda value:a["submit_text"](ticket,value,out.append),
                                  cancel=lambda:a["cancel_text"](ticket),current=lambda:True)
        life.focused()
        lost=life.focus_lost()
        life.focused() # focus round trip; old timer cannot dismiss
        self.assertFalse(life.dismiss_on_blur(lost,False))
        self.assertTrue(life.finish(True,text))
        self.assertFalse(life.finish(False,"")) # nonmodal GTK destruction after response
        self.eventually(lambda:out)
        self.assertEqual(out,[expected])

    def counts(self):
        return self.h._native_startup_metrics.snapshot()["counts"]

    def test_preapproved_cold_editor_recovers_only_proven_brain_early_exit(self):
        self.guide_review()
        self.launch_faults=[BrainStartupExited("synthetic")]
        self.editor_send("cold keyboard",True)
        self.eventually(lambda:self.answered("cold keyboard"))
        self.assertEqual(len(self.launch_generations),2)
        self.assertNotEqual(*self.launch_generations)
        self.assertEqual(len(self.processes),1)
        self.assertEqual(len(self.processes[0].writer.model_requests),1)
        self.assertEqual(self.reviews,[])
        self.assertEqual(self.counts()["ownerLaunchBrainExited"],1)
        self.assertEqual(self.counts()["ownerLaunchSafeRetry"],1)
        self.assertEqual(self.counts()["generationLaunched"],1)
        self.start.assert_not_called();self.capture.assert_not_called()

    def test_unknown_startup_failure_is_not_retried_later_microphone_can_succeed(self):
        self.guide_review()
        self.launch_faults=[RuntimeError("unknown synthetic failure")]
        self.editor_send("refused cold keyboard",False)
        self.eventually(lambda:self.launcher.state is None)
        self.assertEqual(len(self.launch_generations),1)
        self.assertEqual(self.processes,[])
        self.assertEqual(self.counts()["ownerLaunchOtherFailed"],1)
        self.assertEqual(self.counts()["ownerLaunchSafeRetry"],0)
        self.assertTrue(self.consent.enable(self.owner))
        self.assertEqual(len(self.launch_generations),2)
        self.assertEqual(self.reviews,[])
        self.assertEqual(self.start.call_count,1)
        self.editor_send("keyboard after enable",True)
        self.eventually(lambda:self.answered("keyboard after enable"))
        self.assertEqual(len(self.processes[0].writer.model_requests),1)

    def test_guide_approved_keyboard_recovers_transient_busy_status_without_authorizing_unknown(self):
        import sqlite3,threading
        self.guide_review()
        def fault():
            active=self.consent._active
            locked=threading.Event();release=threading.Event()
            def writer():
                with sqlite3.connect(self.h.assistant.path,timeout=0) as db:
                    db.execute("BEGIN EXCLUSIVE")
                    locked.set();release.wait(2.);db.rollback()
            th=threading.Thread(target=writer);th.start()
            timer=None
            try:
                self.assertTrue(locked.wait(1.))
                status=self.consent.status()
                self.assertFalse(status["authorized"]);self.assertTrue(status["persistenceUnknown"])
                self.assertTrue(active.local_current())
                self.assertIsNone(self.h._native_first_application)
                self.assertIsNone(self.consent._owner_authority)
                # starting_current must wait for an actual positive DB
                # read, never accept unknown status. Release the lock
                # promptly from a different thread.
                timer=threading.Timer(.018,release.set);timer.start()
                self.assertTrue(active.starting_current())
                self.assertFalse(self.consent.status()["persistenceUnknown"])
            finally:
                release.set();th.join(2.)
                if timer is not None:timer.cancel();timer.join(1.)
        self.launch_faults=[fault]
        self.editor_send("keyboard during transient status contention",True)
        self.eventually(lambda:self.answered("keyboard during transient status contention"))
        c=self.counts()
        self.assertEqual(c["ownerActivationStatusBusy"],1)
        self.assertEqual(c["ownerActivationStoreBusy"],1)
        self.assertEqual(c["ownerActivationVetoed"],0)
        self.assertEqual(c["ownerLaunchSafeRetry"],0)
        self.assertEqual(len(self.launch_generations),1)
        self.assertEqual(len(self.processes[0].writer.model_requests),1)
        self.start.assert_not_called();self.capture.assert_not_called()

    def test_guide_approved_keyboard_fails_closed_on_persistent_busy_consent_then_voice_works(self):
        # Real SQLite BUSY on the private synthetic profile, concurrent
        # status poll and original activation predication. Reproduce the
        # symptom without assuming it was the field failure.
        import sqlite3
        self.guide_review()
        def fault():
            active=self.consent._active
            with sqlite3.connect(self.h.assistant.path,timeout=0) as db:
                db.execute("BEGIN EXCLUSIVE")
                status=self.consent.status()
                self.assertFalse(status["authorized"]);self.assertTrue(status["persistenceUnknown"])
                self.assertFalse(active.starting_current()) # lock persists past bound
                db.rollback()
            raise OwnerLaunchStageError("activationBeforeNative")
        self.launch_faults=[fault]
        self.editor_send("keyboard during busy status",False)
        self.eventually(lambda:self.launcher.state is None)
        c=self.counts()
        self.assertEqual(c["ownerActivationStatusBusy"],1)
        self.assertEqual(c["ownerActivationStoreBusy"],1)
        self.assertEqual(c["ownerLaunchActivationBeforeNative"],1)
        self.assertEqual(c["ownerLaunchOtherFailed"],0)
        self.assertEqual(c["ownerLaunchSafeRetry"],0)
        self.assertEqual(self.processes,[])
        # No bypass, repeated review or hidden send. Explicit later mic
        # gesture obtains the same genuine positive durable scope.
        self.assertTrue(self.consent.enable(self.owner))
        self.assertEqual(self.start.call_count,1)
        self.assertEqual(self.reviews,[])
        self.editor_send("keyboard after valid new activation",True)
        self.eventually(lambda:self.answered("keyboard after valid new activation"))
        self.assertEqual(len(self.processes[0].writer.model_requests),1)

    def test_actual_durable_revoke_during_start_is_still_immediate(self):
        self.guide_review()
        def fault():
            active=self.consent._active
            # A genuine durable revoke from the private synthetic profile,
            # not an ambiguous busy status. Immediate veto remains required.
            self.assertTrue(self.consent.store.revoke())
            self.assertFalse(self.consent.status()["authorized"])
            self.assertFalse(active.local_current());self.assertFalse(active.starting_current())
            raise OwnerLaunchStageError("activationBeforeNative")
        self.launch_faults=[fault]
        self.editor_send("revoked keyboard",False)
        self.eventually(lambda:self.launcher.state is None)
        self.assertEqual(self.processes,[])
        self.assertEqual(self.counts()["ownerActivationStatusMismatch"],1)
        self.assertEqual(self.counts()["ownerLaunchSafeRetry"],0)

    def test_proven_startup_exit_after_revoked_activation_forbids_retry(self):
        self.guide_review()
        def retire():
            self.assertTrue(self.consent.mute(self.owner))
            raise BrainStartupExited("synthetic retired")
        self.launch_faults=[retire]
        self.editor_send("cancelled cold keyboard",False)
        self.eventually(lambda:self.launcher.state is None)
        self.assertEqual(len(self.launch_generations),1)
        self.assertEqual(self.processes,[])
        self.assertEqual(self.counts()["ownerLaunchBrainExited"],1)
        self.assertEqual(self.counts()["ownerLaunchSafeRetry"],0)

    def answered(self,text):
        s=self.h.snapshot(native=True)
        return any(row["status"]=="answer" and row["text"]=="合成答复："+text for row in
                   s.get("nativeFirstDecision",{}).get("records",()))

    def assert_legacy_blocked(self):
        for payload in ({"kind":"text","text":"old model path"},
                        {"kind":"voice_capture","enabled":True,"captureRevision":1},
                        {"kind":"voice_attention"},{"kind":"take_voice_draft"},
                        {"kind":"official_workbench_focus"}):
            self.assertFalse(self.h.command(payload),payload["kind"])
        self.assertFalse(self.h.native_first_text(object(),"wrong owner",7))

    def test_twelve_alternating_keyboard_and_sealed_voice_share_one_conversation(self):
        # Actual original continuous-source/VAD/ASR admission/Host/owner
        # integration with the existing fake PortAudio device and local
        # ASR transport result substitute. No mic/network/model is real.
        from desktop.voice.test_continuous import Driver,wait
        driver=Driver(self,ordered=True)
        voices=[]
        def asr_result(access,attempt,pcm,key,deadline,current):
            self.assertTrue(current())
            self.assertGreater(len(pcm),0)
            self.assertEqual(len(pcm)%960,0)
            text="语音 "+str(len(voices)+1)
            voices.append(text)
            return text
        self.enterContext(patch.object(DirectListeningAsrAccess,"_exchange",autospec=True,side_effect=asr_result))
        self.native_send("键盘 1")
        self.eventually(lambda:self.answered("键盘 1"))
        app=self.h._native_first_application
        scope=self.h.snapshot()["nativeConversation"]["scope"]
        self.assertTrue(self.consent.enable(self.owner))
        source=self.h._listening_fixture._source
        self.assertTrue(wait(lambda:source._scope is not None))
        for _ in range(34):driver.push(driver.frame(0))
        self.assertTrue(wait(lambda:source.diagnostic_view()["quietGatePasses"]==1))
        expected=["键盘 1"]
        for i in range(1,7):
            driver.utterance(3500+i*200,voiced=10,quiet=33)
            text="语音 "+str(i)
            self.eventually(lambda:self.answered(text))
            expected.append(text)
            if i<6:
                text="键盘 "+str(i+1)
                self.native_send(text)
                self.eventually(lambda:self.answered(text))
                expected.append(text)
        state=self.h.snapshot()
        rows=state["nativeConversation"]["records"]
        self.assertEqual(state["nativeConversation"]["scope"],scope)
        self.assertEqual([r["inputText"] for r in rows],expected)
        self.assertEqual([r["text"] for r in rows],["合成答复："+x for x in expected])
        self.assertEqual(len({r["requestId"] for r in rows}),12)
        self.assertEqual(len(state["nativeFirstDecision"]["records"]),3)
        self.assertEqual(voices,expected[1::2])
        self.assertEqual([r["text"] for r in self.processes[0].writer.model_requests],expected)
        self.assertIs(self.h._native_first_application,app)
        self.assertEqual(len(self.processes),1)
        self.assertEqual(len(self.reviews),1)
        self.assertTrue(self.consent.mute(self.owner))
        self.assertTrue(source.join(2))
        self.assertEqual(len(self.h.snapshot()["nativeConversation"]["records"]),12)
        self.native_send("静音后键盘")
        self.eventually(lambda:self.answered("静音后键盘"))
        muted=self.h.snapshot()["nativeConversation"]
        self.assertEqual(muted["scope"],scope)
        self.assertEqual([r["inputText"] for r in muted["records"]],expected+["静音后键盘"])
        self.assertTrue(self.consent.revoke(self.owner))
        self.assertNotIn("nativeConversation",self.h.snapshot())

    def test_one_scope_keyboard_voice_mute_and_revoke(self):
        selected=direct_voice_scope("selected-display","c"*64,"Synthetic selected display")
        self.assertEqual(self.launcher.selected(),selected)
        self.assertEqual(selected.audio_receiver,direct_recipient())
        self.assertIsNone(selected.dsh_receiver)
        self.assertIsNone(self.h.dsh)
        self.assertEqual(self.processes,[])
        self.assertEqual(self.reviews,[])
        self.assertIsNone(self.h._listening_fixture)
        self.assertFalse(self.h.snapshot(native=True)["voice"]["active"])
        self.assert_legacy_blocked()

        self.native_send("keyboard one")
        self.eventually(lambda:self.answered("keyboard one"))
        self.start.assert_not_called()
        self.assertFalse(self.consent.status()["activationLive"])
        self.assertEqual(self.reviews,[selected])
        self.assertEqual(len(self.processes),1)
        app=self.h._native_first_application
        writer=self.processes[0].writer
        self.assertIsNone(app.dsh)
        self.assertIsNone(app.ingress._dsh)
        self.assertIsNone(app.ingress._dsh_target)
        self.assertEqual(len(writer.model_requests),1)
        self.assertEqual(list(writer.headers.values())[0]["targets"],[])
        self.assertFalse(self.h.snapshot(native=True)["nativeFirstControls"]["stop"])

        # Open the actual controller on the same consent/owner. It receives
        # the direct ASR class, not the paired status/IPC adapter.
        self.assertTrue(self.consent.enable(self.owner))
        c=self.h._listening_fixture
        self.assertIs(type(c._transcribe),DirectListeningAsrAccess)
        self.assertTrue(c._approval.real and c._approval.direct_asr)
        self.assertIsNone(c._approval.native_link)
        self.assertIs(c._transcribe._approval,c._approval)
        old_source=c._source
        self.assertEqual(self.start.call_count,1)
        self.assertIs(self.h._native_first_application,app)
        self.assertEqual(len(self.processes),1)
        self.assertEqual(self.reviews,[selected])
        self.assert_legacy_blocked()

        # An A sent while mic authority is active remains the same task
        # through local mute and an attempted unrelated/unknown Stop.
        writer.hold=True
        self.native_send("keyboard while listening")
        self.eventually(lambda:writer.pending is not None)
        self.assertIs(c._source,old_source)
        self.assertEqual(self.h.native_first_user_actions()["stop_choices"](),())
        self.assertFalse(self.h.native_first_stop(self.owner,"1"*32,1))
        self.assertTrue(self.consent.mute(self.owner))
        self.assertFalse(self.processes[0].stopped)
        self.assertIs(self.h._native_first_application,app)
        self.assertTrue(old_source.release_known and old_source.join(0))
        self.launcher.loop.call_soon_threadsafe(writer._reply,writer.pending)
        self.eventually(lambda:self.answered("keyboard while listening"))

        # New source generation after mute, same owner and old consent.
        self.assertTrue(self.consent.enable(self.owner))
        self.assertIs(self.h._listening_fixture,c)
        self.assertIsNot(c._source,old_source)
        self.assertIs(self.h._native_first_application,app)
        self.assertEqual(self.start.call_count,2)
        self.assertEqual(self.reviews,[selected])
        self.assertTrue(self.consent.mute(self.owner))
        writer.hold=False
        self.native_send("keyboard after mute")
        self.eventually(lambda:self.answered("keyboard after mute"))
        self.assertEqual(len(writer.model_requests),3)
        self.assertEqual(len(self.processes),1)
        self.assertTrue(self.consent.revoke(self.owner))
        self.eventually(lambda:self.processes[0].stopped)
        self.capture.assert_not_called()


class StandaloneC1Integration(unittest.TestCase):
    """Actual Host, scope, native Gate/IPC and bounded ASR source (synthetic devices/cloud)."""
    from desktop.assistant.native_c_trial import C_TRIAL_KEYBOARD_SCROLL as c_trial
    capture_with_driver=True
    setUp=StandaloneIntegration.setUp
    eventually=StandaloneIntegration.eventually
    native_send=StandaloneIntegration.native_send
    editor_send=StandaloneIntegration.editor_send
    answered=StandaloneIntegration.answered
    guide_review=StandaloneIntegration.guide_review

    def test_c1_single_scope_old_grant_denied_keyboard_candidate_voice_only_a(self):
        from desktop.qa.native_startup_guide import Display,_NativeGuideReview
        from desktop.voice.test_continuous import Driver,wait
        from desktop.assistant.ordinary_audio_consent import activated_listening_direct
        # Actual old durable read-only approval does not silently widen.
        d=Display(2,"Synthetic selected display",1440,900,1.,"c"*64)
        before=_NativeGuideReview(SimpleNamespace(profile=self.h.assistant.path,audio_transport="direct"),d)
        self.assertTrue(before.commit(d,confirmed=True))
        self.assertNotEqual(before.scope,self.launcher.selected())
        self.assertEqual(before.scope.input,"none")
        self.assertEqual(self.launcher.selected().input,"selected-display")
        self.assertFalse(self.consent.store.matches(self.consent.store.observe(),self.launcher.selected()))
        with patch("desktop.assistant.persistent_interaction_consent._present_current_native_review",return_value=False):
            self.editor_send("unreviewed widened scope",False)
        self.assertEqual(self.processes,[])
        self.assertTrue(self.consent.store.matches(self.consent.store.observe(),before.scope))
        self.guide_review()
        chosen=self.launcher.selected()
        self.assertFalse(self.consent.store.matches(self.consent.store.observe(),before.scope))
        driver=Driver(self,ordered=True)
        with patch.object(DirectListeningAsrAccess,"_exchange",autospec=True,return_value="语音，请向下滚动"):
            self.native_send("键盘，请向下滚动")
            self.eventually(lambda:self.answered("键盘，请向下滚动"))
            app=self.h._native_first_application;writer=self.processes[0].writer
            self.assertFalse(self.h.snapshot(native=True)["voice"]["active"])
            self.assertIsNone(self.h._listening_fixture)
            self.assertIsNone(app.dsh);self.assertIsNone(app.ingress._dsh_target)
            header=list(writer.headers.values())[0]
            self.assertEqual(header["v"],2);self.assertEqual(header["source"],"text")
            self.assertEqual(header["direct_grant"]["input"],"selected-display")
            self.assertEqual([(t["alias"],t["allowed"]) for t in header["targets"]],[("new",[["C","new"]])])
            self.assertTrue(self.consent.enable(self.owner))
            source=self.h._listening_fixture._source
            self.assertIs(self.h._native_first_application,app)
            self.assertEqual(self.consent._active.scope,chosen)
            self.assertIs(type(self.h._listening_fixture._transcribe),DirectListeningAsrAccess)
            self.assertTrue(self.h._listening_fixture._approval.direct_asr)
            with self.assertRaises(ValueError):
                activated_listening_direct(self.owner,self.consent._active) # the ordinary direct P0 mint cannot widen
            self.assertTrue(wait(lambda:source._scope is not None))
            for _ in range(34):driver.push(driver.frame(0))
            self.assertTrue(wait(lambda:source.diagnostic_view()["quietGatePasses"]==1))
            driver.utterance(3700,voiced=10,quiet=33)
            self.eventually(lambda:self.answered("语音，请向下滚动"))
            voice_header=list(writer.headers.values())[-1]
            self.assertEqual(voice_header["source"],"voice")
            self.assertEqual(voice_header["targets"],[])  # model has no physical C or D target
            self.assertEqual(voice_header["direct_grant"]["input"],"selected-display")
            self.assertEqual(len(self.processes),1)
            self.assertEqual(self.reviews,[])
            # Actual mute remains a microphone operation, not owner retirement.
            self.assertTrue(self.consent.mute(self.owner));self.assertTrue(source.join(2))
            self.assertFalse(self.processes[0].stopped)
            self.native_send("静音后键盘")
            self.eventually(lambda:self.answered("静音后键盘"))
            self.assertEqual(len(self.processes),1)
            self.assertTrue(self.consent.revoke(self.owner))
            self.eventually(lambda:self.processes[0].stopped)
            self.assertFalse(self.consent.store.matches(self.consent.store.observe(),chosen))

    def test_c1_actual_pending_ui_stop_retires_only_exact_candidate_and_keeps_a(self):
        self.guide_review()
        self.native_send("initial")
        self.eventually(lambda:self.answered("initial"))
        app=self.h._native_first_application;writer=self.processes[0].writer
        writer.hold=True
        self.native_send("pending candidate")
        self.eventually(lambda:writer.pending is not None)
        self.native_send("ordinary A while pending")
        actions=self.h.native_first_user_actions()
        with self.h.lock:
            turn=app.ingress._active_turn
            queued=next(t for t in app.ingress._turns.values() if t is not turn)
            choices=actions["stop_choices"]()
            self.assertEqual([(c.route,c.task_id,c.revision) for c in choices],
                             [("P",turn.ticket.binding.task_id,turn.ticket.binding.revision)])
            self.assertTrue(self.h.snapshot(native=True)["nativeFirstControls"]["stop"])
            writer.hold=False
            self.assertEqual(actions["stop_choice"](choices[0]),"pending_requested")
            self.assertTrue(turn.veto.is_set())
            self.assertFalse(queued.veto.is_set())
            self.assertFalse(actions["stop_choice"](choices[0]))
        self.eventually(lambda:self.answered("ordinary A while pending"))
        self.assertIsNone(self.h._listening_fixture)
        self.assertEqual(len(self.processes),1)

    def test_c1_candidate_is_one_outstanding_and_unknown_accept_never_allows_more_input(self):
        self.guide_review()
        # No mic opened or attempted. The initial real Host/peer exchange
        # replies A so that later reservations can be inspected before cloud.
        self.native_send("initial")
        self.eventually(lambda:self.answered("initial"))
        app=self.h._native_first_application;writer=self.processes[0].writer
        writer.hold=True
        self.native_send("first pending")
        self.eventually(lambda:writer.pending is not None)
        self.native_send("second pending")
        with self.h.lock:
            active=app.ingress._active_turn
            self.assertIsNotNone(active)
            p=active.ticket.selection.target
            self.assertEqual(p.capability.c_trial,self.c_trial)
            self.assertEqual(active.ticket.selection.allowed,frozenset({("A",None),("C","new")}))
            queued=next(t for t in app.ingress._turns.values() if t is not active)
            self.assertEqual(queued.ticket.selection.allowed,frozenset({("A",None)}))
            # Actual Host authorization rejects other relations and D even
            # against a pending genuine first-request reservation.
            for r,rel in (("C","continue"),("C","revise"),("D","new")):
                self.assertFalse(app.authorize(active.ticket,dict(route=r,relation=rel,target_alias="new"),active.reserved))
            # Reproduce an unknown outcome after local accepted C: the
            # authenticated exact original reservation is the only authority;
            # do not fake a native claim, ACK, action, or readback here.
            self.assertTrue(app.authorize(active.ticket,dict(route="C",relation="new",target_alias="new"),active.reserved))
            self.assertEqual(app._c_trial_claim,active.ticket.binding.request_id)
            self.assertFalse(app._trial_fresh_c_permitted(None,"different"))
        writer.hold=False
        self.launcher.loop.call_soon_threadsafe(writer._reply,writer.pending)
        self.eventually(lambda:self.answered("second pending"))
        self.native_send("A remains usable despite unknown C")
        self.eventually(lambda:self.answered("A remains usable despite unknown C"))
        self.assertEqual(list(writer.headers.values())[-1]["targets"],[])
        self.assertIsNone(self.h._listening_fixture)
        self.assertEqual(len(self.processes),1)


class StandaloneVoiceC1Integration(unittest.TestCase):
    """Real Host + sealed synthetic audio + exact new native review/IPC."""
    from desktop.assistant.native_c_trial import C_TRIAL_VOICE_KEYBOARD_SCROLL as c_trial
    capture_with_driver=True
    setUp=StandaloneIntegration.setUp
    eventually=StandaloneIntegration.eventually
    native_send=StandaloneIntegration.native_send
    editor_send=StandaloneIntegration.editor_send
    answered=StandaloneIntegration.answered
    guide_review=StandaloneIntegration.guide_review

    def test_new_voice_scope_does_not_inherit_old_keyboard_and_exact_voice_pending_stop(self):
        from desktop.assistant.native_c_trial import C_TRIAL_KEYBOARD_SCROLL
        from desktop.qa.native_startup_guide import Display,_NativeGuideReview
        from desktop.voice.test_continuous import Driver,wait
        from desktop.assistant.ordinary_audio_consent import activated_listening_direct
        d=Display(2,"Synthetic selected display",1440,900,1.,"c"*64)
        old=_NativeGuideReview(SimpleNamespace(profile=self.h.assistant.path,audio_transport="direct",
                                               c_trial=C_TRIAL_KEYBOARD_SCROLL),d)
        self.assertTrue(old.commit(d,confirmed=True))
        new=self.launcher.selected()
        self.assertEqual(old.scope.input,new.input);self.assertNotEqual(old.scope,new)
        self.assertFalse(self.consent.store.matches(self.consent.store.observe(),new))
        with patch("desktop.assistant.persistent_interaction_consent._present_current_native_review",return_value=False):
            self.editor_send("旧键盘授权不能继承",False)
        self.assertEqual(self.processes,[])
        self.assertTrue(self.consent.store.matches(self.consent.store.observe(),old.scope))
        self.guide_review()
        self.assertFalse(self.consent.store.matches(self.consent.store.observe(),old.scope))
        self.assertTrue(self.consent.store.matches(self.consent.store.observe(),new))
        driver=Driver(self,ordered=True)
        with patch.object(DirectListeningAsrAccess,"_exchange",autospec=True,return_value="语音，请向下滚动一次"):
            self.native_send("键盘，请向下滚动一次")
            self.eventually(lambda:self.answered("键盘，请向下滚动一次"))
            app=self.h._native_first_application;writer=self.processes[0].writer
            typed=list(writer.headers.values())[-1]
            self.assertEqual(typed["source"],"text")
            self.assertEqual([(t["alias"],t["allowed"]) for t in typed["targets"]],[("new",[["C","new"]])])
            self.assertIsNone(self.h._listening_fixture) # keyboard never opens mic
            self.assertTrue(self.consent.enable(self.owner))
            source=self.h._listening_fixture._source
            self.assertIs(self.h._native_first_application,app)
            self.assertEqual(self.consent._active.scope,new)
            with self.assertRaises(ValueError):
                activated_listening_direct(self.owner,self.consent._active,c_trial=C_TRIAL_KEYBOARD_SCROLL)
            self.assertTrue(wait(lambda:source._scope is not None))
            for _ in range(34):driver.push(driver.frame(0))
            self.assertTrue(wait(lambda:source.diagnostic_view()["quietGatePasses"]==1))
            writer.hold=True
            driver.utterance(3700,voiced=10,quiet=33)
            self.eventually(lambda:writer.pending is not None)
            voice=list(writer.headers.values())[-1]
            self.assertEqual(voice["source"],"voice")
            self.assertEqual([(t["alias"],t["allowed"]) for t in voice["targets"]],[("new",[["C","new"]])])
            self.assertEqual(voice["direct_grant"]["input"],"selected-display")
            self.assertIsNone(voice["direct_grant"]["dsh_configuration"])
            self.native_send("待判别期间的普通问答")
            actions=self.h.native_first_user_actions()
            with self.h.lock:
                active=app.ingress._active_turn
                queued=next(t for t in app.ingress._turns.values() if t is not active)
                self.assertEqual(active.ticket.binding.source,"voice")
                self.assertEqual(active.ticket.input.source,"voice")
                self.assertEqual(queued.ticket.selection.allowed,frozenset({("A",None)}))
                choices=actions["stop_choices"]()
                self.assertEqual([(c.route,c.task_id,c.revision) for c in choices],
                                 [("P",active.ticket.binding.task_id,active.ticket.binding.revision)])
                for r,rel in (("C","continue"),("C","revise"),("D","new")):
                    self.assertFalse(app.authorize(active.ticket,dict(route=r,relation=rel,target_alias="new"),active.reserved))
                # Genuine authenticated current reservation only. This is
                # Host approval of the exact voice C/new proposal, not a
                # claimed native result or physical action in the fixture.
                self.assertTrue(app.authorize(active.ticket,dict(route="C",relation="new",target_alias="new"),active.reserved))
                self.assertEqual(app._c_trial_claim,active.ticket.binding.request_id)
                self.assertFalse(app._trial_fresh_c_permitted(None,"other"))
                writer.hold=False
                self.assertEqual(actions["stop_choice"](choices[0]),"pending_requested")
                self.assertTrue(active.veto.is_set());self.assertFalse(queued.veto.is_set())
                self.assertFalse(actions["stop_choice"](choices[0]))
            self.eventually(lambda:self.answered("待判别期间的普通问答"))
            self.assertTrue(self.h.snapshot(native=True)["voice"]["active"])
            self.assertTrue(self.consent.mute(self.owner));self.assertTrue(source.join(2))
            self.assertEqual(len(self.processes),1)
            self.assertFalse(self.processes[0].stopped)
            self.assertTrue(self.consent.revoke(self.owner))
            self.eventually(lambda:self.processes[0].stopped)


class StandaloneVoiceC2Integration(StandaloneVoiceC1Integration):
    """The new C2 scope uses the same actual Host, direct ASR and Stop ingress.

    The inherited case deliberately proves an old keyboard grant cannot be
    promoted, and neither a pending C nor a concurrent A can borrow authority.
    It does not assert physical input: the native/engine suites own that test.
    """
    from desktop.assistant.native_c_trial import C_TRIAL_VOICE_KEYBOARD_MULTIACTION as c_trial

    def test_mic_activation_fences_only_voice_c_and_reopen_needs_no_review(self):
        from desktop.voice.test_continuous import Driver,wait
        self.guide_review();self.native_send("keyboard initial")
        self.eventually(lambda:self.answered("keyboard initial"))
        app=self.h._native_first_application;writer=self.processes[0].writer
        driver=Driver(self,ordered=True)
        with patch.object(DirectListeningAsrAccess,"_exchange",autospec=True,return_value="新的语音操作"):
            self.assertTrue(self.consent.enable(self.owner))
            first=self.h._listening_fixture._source
            self.assertTrue(wait(lambda:first._scope is not None))
            for _ in range(34):driver.push(driver.frame(0))
            self.assertTrue(wait(lambda:first.diagnostic_view()["quietGatePasses"]==1))
            writer.hold=True;writer.pending=None
            driver.utterance(3700,voiced=10,quiet=33)
            self.eventually(lambda:writer.pending is not None)
            with self.h.lock:
                turn=app.ingress._active_turn
                self.assertIn(("C","new"),turn.ticket.selection.allowed)
                generation=turn.ticket.input.source_generation
                self.assertTrue(app._voice_c_live(turn.ticket.input,turn.ticket.scope,turn.ticket.selection.target.consent))
            self.assertTrue(self.consent.mute(self.owner));self.assertTrue(first.join(2))
            with self.h.lock:
                self.assertIn("new",turn.target_veto)
                self.assertFalse(app.authorize(turn.ticket,dict(route="C",relation="new",target_alias="new"),turn.reserved))
            writer.hold=False
            self.launcher.loop.call_soon_threadsafe(writer._reply,writer.pending)
            self.eventually(lambda:app.ingress._active_turn is None)
            self.native_send("keyboard independent during mute")
            self.eventually(lambda:self.answered("keyboard independent during mute"))
            self.assertEqual([(t["alias"],t["allowed"]) for t in list(writer.headers.values())[-1]["targets"]],[("new",[["C","new"]])])
            self.assertTrue(self.consent.enable(self.owner))
            second=self.h._listening_fixture._source
            self.assertIsNot(second,first);self.assertTrue(wait(lambda:second._scope is not None))
            for _ in range(34):driver.push(driver.frame(0))
            self.assertTrue(wait(lambda:second.diagnostic_view()["quietGatePasses"]==1))
            writer.hold=True;writer.pending=None
            driver.utterance(3700,voiced=10,quiet=33)
            self.eventually(lambda:writer.pending is not None)
            with self.h.lock:
                new=app.ingress._active_turn
                self.assertGreater(new.ticket.input.source_generation,generation)
                self.assertIn(("C","new"),new.ticket.selection.allowed)
                self.assertTrue(app._voice_c_live(new.ticket.input,new.ticket.scope,new.ticket.selection.target.consent))
                self.assertFalse(app._voice_c_live(turn.ticket.input,turn.ticket.scope,turn.ticket.selection.target.consent))
                self.assertEqual(self.reviews,[])
            writer.hold=False
            self.launcher.loop.call_soon_threadsafe(writer._reply,writer.pending)
            self.eventually(lambda:app.ingress._active_turn is None)
            self.assertTrue(self.consent.mute(self.owner));self.assertTrue(second.join(2))
            self.assertEqual(len(self.processes),1)

    def test_technical_no_claim_allows_next_request_without_fake_authority_error(self):
        self.guide_review();self.native_send("initial")
        self.eventually(lambda:self.answered("initial"))
        app=self.h._native_first_application;writer=self.processes[0].writer
        writer.technical_c=True;self.native_send("synthetic blocked input")
        self.eventually(lambda:any(r["status"]=="blocked_owner_input" for r in app.projection._items.values()))
        self.assertIsNone(app.native_c_prior())
        self.eventually(lambda:app.ingress._active_turn is None)
        writer.technical_c=False;self.native_send("new explicit input")
        self.eventually(lambda:self.answered("new explicit input"))
        self.assertEqual([(t["alias"],t["allowed"]) for t in list(writer.headers.values())[-1]["targets"]],[("new",[["C","new"]])])
        self.assertEqual(len(self.processes),1)

    def test_exact_quiescent_c2_terminal_releases_only_new_user_request(self):
        from dataclasses import asdict,replace
        from computer_engine.runtime.c_scheduler import NativeCTaskRef
        self.guide_review()
        self.native_send("initial")
        self.eventually(lambda:self.answered("initial"))
        app=self.h._native_first_application;writer=self.processes[0].writer
        writer.hold=True
        self.native_send("first pending")
        self.eventually(lambda:writer.pending is not None)
        with self.h.lock:
            active=app.ingress._active_turn;ticket=active.ticket;p=ticket.selection.target
            self.assertTrue(app.authorize(ticket,dict(route="C",relation="new",target_alias="new"),active.reserved))
            ref=replace(NativeCTaskRef.from_binding(ticket.binding,11),phase="scheduled")
            # An authenticated native peer fixture—not a physical effect—
            # supplies the same exact scheduled identity/terminal envelope.
            x=asdict(ref);x.pop("phase");evidence=(active.header["target_set_hash"],"e"*64,"new",x)
            app._c_observed=(p.profile,p.project,p.selection,p.consent,p.scope,p.consent_revision,ref,
                active.reserved["nonce"],active.reserved["header_hash"],"running",evidence,"")
            self.assertEqual(app.native_c_prior(),ref)
            receipt=dict(v=2,nonce=active.reserved["nonce"],header_hash=active.reserved["header_hash"],
                native_ref=asdict(ref),target_set_hash=evidence[0],receipt_hash=evidence[1],
                target_alias=evidence[2],execution_ref=evidence[3],status="retired_unknown")
            self.assertFalse(app.report_c_state(dict(receipt,nonce="0"*64)))
            self.assertTrue(app._fresh_c_permitted(ref,c_trial=self.c_trial)) # owner, not historical outcome, gates scheduling
            self.assertTrue(app.report_c_state(receipt))
            self.assertEqual(app._c_observed[9],"retired_unknown")
            self.assertTrue(app._fresh_c_permitted(ref,c_trial=self.c_trial))
            self.assertFalse(app._fresh_c_permitted(ref))
            self.assertFalse(app._trial_fresh_c_permitted(ref,"new",c_trial=self.c_trial)) # active reservation
        writer.hold=False
        self.launcher.loop.call_soon_threadsafe(writer._reply,writer.pending)
        self.eventually(lambda:app.ingress._active_turn is None)
        self.native_send("explicit next command")
        self.eventually(lambda:self.answered("explicit next command"))
        self.assertEqual([(t["alias"],t["allowed"]) for t in list(writer.headers.values())[-1]["targets"]],
                         [("new",[["C","new"]])])
        self.assertEqual(len(self.processes),1)


class StandaloneEntry(unittest.TestCase):
    def test_trusted_main_without_dsh_never_spawns_or_pairs(self):
        root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        config=config_at(root)
        profile=Assistant(root/"profile.sqlite3")
        runtime=root/"xdg-runtime";runtime.mkdir(mode=0o700)
        data=root/"xdg-data";data.mkdir()
        seen=[]
        argv=["fixture","--confirmed-native-continuous-preview","--assistant-profile",str(profile.path)]
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.dict(os.environ,{"XDG_RUNTIME_DIR":str(runtime),"XDG_DATA_HOME":str(data),
                                                      KEY_SLOT:"synthetic-not-a-real-key"}))
            stack.enter_context(patch("sys.argv",argv))
            stack.enter_context(patch.object(companion,"_verified_x11_preview_selection",return_value=True))
            stack.enter_context(patch.object(companion,"_check_web_assets"))
            stack.enter_context(patch.object(companion,"_prepare_native",return_value=object()))
            stack.enter_context(patch("desktop.assistant.direct_native_launcher.local_clock_ref",return_value=CLOCK))
            no_spawn=stack.enter_context(patch.object(companion.subprocess,"Popen",side_effect=AssertionError("no DSH launch")))
            no_unshare=stack.enter_context(patch.object(companion.subprocess,"run",side_effect=AssertionError("no DSH preflight")))
            no_pair=stack.enter_context(patch.object(companion,"OfficialDesktopLink",side_effect=AssertionError("no paired gateway")))
            # No real server, GTK, native process or device is opened.
            stack.enter_context(patch.object(companion,"make_server",side_effect=lambda core:contextlib.nullcontext(SimpleNamespace(core=core))))
            def serve(server,runner):
                h=server.core;seen.append(h)
                self.assertIsNone(h.dsh)
                self.assertTrue(h._native_direct_only and h._dsh_text_only)
                self.assertFalse(h._canonical_workbench)
                self.assertFalse(h.snapshot(native=True)["voice"]["active"])
                self.assertIsNone(h._native_first_application)
                self.assertIsNone(h._listening_fixture)
                self.assertFalse(h.command({"kind":"text","text":"legacy"}))
            stack.enter_context(patch.object(companion,"serve_native",side_effect=serve))
            stack.enter_context(patch("desktop.assistant.direct_native_launcher.OwnerGeneration.launch",
                                      side_effect=AssertionError("no native owner before explicit gesture")))
            self.assertEqual(companion.main(native_first_owner_factory=installed_factory(config),
                                              native_x11_selection=config,native_direct_only=True),0)
            no_spawn.assert_not_called();no_unshare.assert_not_called();no_pair.assert_not_called()
            self.assertEqual(len(seen),1);self.assertTrue(seen[0]._closing)
            self.assertEqual(list(runtime.iterdir()),[])

    def test_typed_brain_exit_is_reaped_before_native_client(self):
        # The ONLY real subprocess in this test is an inert Python child.
        # Its actual exit proves the typed safe-recovery signal. No daemon,
        # network socket, desktop app, native client or model runs here.
        import sys
        async def run(root):
            py=Path(sys.executable);digest=hashlib.sha256(py.read_bytes()).hexdigest()
            actual=asyncio.create_subprocess_exec;children=[]
            async def spawn(*args,**kw):
                self.assertEqual(children,[])
                child=await actual(sys.executable,"-I","-B","-c","pass",**kw)
                children.append(child);return child
            with patch("asyncio.create_subprocess_exec",side_effect=spawn):
                with self.assertRaises(BrainStartupExited):
                    await OwnerGeneration.launch(python=py,python_sha256=digest,native=py.resolve(),
                        native_sha256=digest,runtime_home=root,desktop_env={},
                        provider="fake:fixture",decider="local",provider_env={"FIXTURE_API_KEY":"synthetic"},
                        port=28765,mode="guide")
            self.assertEqual(len(children),1)
            self.assertIsNotNone(children[0].returncode)
        with tempfile.TemporaryDirectory() as t:asyncio.run(run(Path(t)))

    def test_actual_stage_classification_reaps_inert_children(self):
        # No real native or brain service. Owned inert children exercise
        # process creation, exact late consent veto and Open/Stop lifecycle.
        import sys
        from computer_engine.runtime.direct_owner_bootstrap import DirectOwnerSelection
        from computer_engine.runtime.direct_first_provider import DirectFirstReceiver, NAME
        async def run(root,stage):
            py=Path(sys.executable);digest=hashlib.sha256(py.read_bytes()).hexdigest()
            actual=asyncio.create_subprocess_exec;children=[];checks=[]
            def current():
                checks.append(True)
                return len(checks)<({"activationBeforeNative":3,"activationAfterNative":4}.get(stage,100))
            receiver=DirectFirstReceiver()
            with patch("computer_engine.runtime.direct_owner_bootstrap.local_clock_ref",return_value=CLOCK):
                selected=DirectOwnerSelection(8,CLOCK)
            review={"receiver":{"provider":receiver.provider,"provider_name":receiver.provider_name,
                       "endpoint":receiver.endpoint,"configuration":receiver.configuration,"owner_generation":8},
                    "scope_revision":1,"screen":"none","input":"none","target_signature":None}
            brain='import os,time;print("brain listening on "+os.environ["FREEFALL_OWNER_BRAIN"]+" fixture",flush=True);time.sleep(30)'
            native='import sys;sys.stdin.readline();sys.stdin.readline()'
            async def spawn(*args,**kw):
                if stage=="brainSpawnRuntime":raise RuntimeError("private fixture detail")
                if children and stage=="nativeSpawnRuntime":raise RuntimeError("private fixture detail")
                child=await actual(sys.executable,"-I","-B","-c",brain if not children else native,**kw)
                children.append(child);return child
            typ=NativeOwnerLaunchError if stage=="nativeSpawnRuntime" else OwnerLaunchStageError
            with patch("asyncio.create_subprocess_exec",side_effect=spawn):
                with self.assertRaises(typ) as raised:
                    await OwnerGeneration.launch(python=py,python_sha256=digest,native=py.resolve(),
                        native_sha256=digest,runtime_home=root,desktop_env={},provider=NAME,decider="local",
                        provider_env={KEY_SLOT:"synthetic"},port=28765,mode="dry-run",
                        direct_selection=selected,direct_activation_current=current,direct_review=review)
            self.assertEqual(raised.exception.stage,stage)
            self.assertNotIn("private fixture detail",str(raised.exception))
            expected={"brainSpawnRuntime":0,"activationBeforeNative":1,"nativeSpawnRuntime":1,"activationAfterNative":2}
            self.assertEqual(len(children),expected[stage])
            self.assertTrue(all(child.returncode is not None for child in children))
        with tempfile.TemporaryDirectory() as t:
            for stage in ("brainSpawnRuntime","activationBeforeNative","nativeSpawnRuntime","activationAfterNative"):
                with self.subTest(stage=stage):asyncio.run(run(Path(t),stage))
