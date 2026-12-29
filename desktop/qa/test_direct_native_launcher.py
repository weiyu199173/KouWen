"""Actual CompanionHost/consent/NativePipeOwner/application launcher seam.

Only installed subprocess/device and local official metadata are replaced by
explicit software fixtures. No actual capture/remote model/credentials.
"""
import asyncio,hashlib,json,os,tempfile,time,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from desktop.assistant import Assistant
from desktop.assistant.official_desktop_link import OfficialDesktopLink
from desktop.assistant.persistent_interaction_consent import InteractionReceiver
from desktop.assistant.direct_native_launcher import InstalledDirectSelection,DirectNativeLauncher
from desktop.qa.native_official_companion_text import CompanionHost
from computer_engine.runtime.native_control import NativePipeOwner
from computer_engine.runtime.direct_first_provider import KEY_SLOT

CLOCK="linux-monotonic:"+"a"*64
AUDIO=InteractionReceiver("deepseek-official","https://api.deepseek.com/fictional-asr","a"*64)
DSH=dict(provider="deepseek-official",model="deepseek-flash",reasoningEffort="off",
    endpoint="https://api.deepseek.com/anthropic/v1/messages",configuration="b"*64)

class Writer:
    def __init__(self,reader):self.reader=reader;self.sent=[]
    def push(self,e):self.reader.feed_data(json.dumps(e).encode()+b"\n")
    def write(self,raw):
        m=json.loads(raw);self.sent.append(m)
        if m["kind"]=="open":
            self.evidence=dict(review=m["selection"]["direct_review"],session="synthetic-original",
                display=None if m["selection"]["direct_review"]["screen"]=="none" else (m["selection"]["display"] or 1),
                source="none" if m["selection"]["direct_review"]["screen"]=="none" else ("x11" if m["selection"]["display"] is not None else "wayland"),
                target_signature=m["selection"]["direct_review"].get("target_signature"))
            self.push(dict(type="direct_consent_request",id=1,evidence=self.evidence))
        elif m["kind"]=="direct_consent":
            assert m["evidence"]==self.evidence and m["accepted"] is True
            self.push(dict(type="ready",session="synthetic-original"))
        elif m["kind"]=="stop":self.push(dict(type="stopped"))
    async def drain(self):pass
    def close(self):self.reader.feed_eof()
    async def wait_closed(self):pass

class Process:
    def __init__(self,reader,writer,owner):
        self.reader,self.writer,self.owner=reader,writer,owner
        self.brain=SimpleNamespace(returncode=None)
        self.client=SimpleNamespace(process=SimpleNamespace(returncode=None));self.stopped=False
        self.exit_code=0;self.fail_closes=0;self.close_attempts=0
    async def close(self):
        self.close_attempts+=1
        if self.fail_closes:
            self.fail_closes-=1;raise RuntimeError("synthetic transient native close failure")
        await self.owner.close();self.brain.returncode=0;self.client.process.returncode=self.exit_code
        self.stopped=True;return self.exit_code
    async def wait_exit(self):return self.exit_code if self.stopped else None

class InstalledLaunch(unittest.TestCase):
    screen="selected-display";input="selected-display";display=None;signature=None;label=None;measure_startup=False;dsh_enabled=True;audio_enabled=True
    def eventually(self,check,timeout=3.):
        end=time.monotonic()+timeout
        while time.monotonic()<end:
            if check():return
            time.sleep(.01)
        self.fail("fixture condition not reached")
    def setUp(self):
        t=Path(self.enterContext(tempfile.TemporaryDirectory()));pair=t/"pair";pair.mkdir(mode=0o700)
        self.official_exited=[False]
        official=SimpleNamespace(poll=lambda:1 if self.official_exited[0] else None)
        self.h=CompanionHost(Assistant(t/"profile.sqlite3"),dsh=OfficialDesktopLink(pair,"a"*64,official,listening_native=True),dsh_text_only=True)
        if self.measure_startup:
            from desktop.assistant.first_turn_metrics import NativeStartupMetrics
            self.h._native_startup_metrics=NativeStartupMetrics()
            self.h._native_startup_metrics.spawn_attempt()
            self.h._native_startup_metrics.spawned()  # fixture, not actual official process
        p=t/"verified-python";p.write_bytes(b"synthetic installed interpreter");n=t/"verified-owner";n.write_bytes(b"synthetic installed owner")
        engine=t/"engine";engine.mkdir(mode=0o700)
        self.config=InstalledDirectSelection(p,hashlib.sha256(p.read_bytes()).hexdigest(),n,hashlib.sha256(n.read_bytes()).hexdigest(),
            engine,8765,*(("workspace-actual","/synthetic/workspace","agent-default") if self.dsh_enabled else (None,None,None)),screen=self.screen,input=self.input,display=self.display,target_signature=self.signature,target_label=self.label,dsh_enabled=self.dsh_enabled,audio_enabled=self.audio_enabled)
        self.enterContext(patch.dict(os.environ,{KEY_SLOT:"synthetic-no-real-key"}))
        self.enterContext(patch("desktop.assistant.direct_native_launcher.local_clock_ref",return_value=CLOCK))
        self.enterContext(patch("computer_engine.runtime.direct_owner_bootstrap.local_clock_ref",return_value=CLOCK))
        self.enterContext(patch("desktop.assistant.direct_native_launcher.OfficialListeningAsrAccess.native_recipient",return_value=AUDIO if self.audio_enabled else None))
        self.enterContext(patch("desktop.assistant.direct_native_launcher.OfficialOwnerAccess.status",return_value={
            "first":None,"dService":True,"dReceiver":DSH}))
        self.enterContext(patch("desktop.assistant.direct_native_launcher.OfficialOwnerAccess.describe_d",side_effect=lambda args,current:{**args,
            "endpoint":DSH["endpoint"],"configuration":DSH["configuration"]}))
        self.launches=[];self.reviews=[]
        async def launch(**kw):
            self.assertTrue(kw["direct_activation_current"]())
            self.assertEqual(kw["provider_env"],{KEY_SLOT:"synthetic-no-real-key"})
            self.assertTrue(self.consent.store.matches(self.consent.store.observe(),self.factory.selected()))  # exact native review or guide review
            reader=asyncio.StreamReader();writer=Writer(reader);pipe=NativePipeOwner(reader,writer)
            await pipe.start(brain_url="ws://127.0.0.1:8765/v1/session",mode=kw["mode"],drive_selected=kw["drive_selected"],
                direct_review=kw["direct_review"],display=kw.get("display"))
            p=Process(reader,writer,pipe);self.launches.append(p);return p
        self.enterContext(patch("desktop.assistant.direct_native_launcher.OwnerGeneration.launch",side_effect=launch))
        self.factory=DirectNativeLauncher(self.h,self.h.dsh,self.config)
        self.addCleanup(self.factory.close);self.addCleanup(self.h.begin_shutdown)
        self.binding=self.factory.binding()
        self.assertTrue(self.h.bind_activated_listening_native(self.binding.owner,self.binding.binding))
        self.consent=self.h._interaction_consent
        self.enterContext(patch("desktop.assistant.persistent_interaction_consent.present_native_interaction_scope",
            side_effect=lambda scope:self.reviews.append(scope) or True))
        # Actual native gesture worker schedules the real GTK dialog on its
        # presentation thread. Only the dialog is replaced in this headless
        # software fixture, and its exact current-gesture predicate is kept.
        self.enterContext(patch("desktop.assistant.persistent_interaction_consent._present_current_native_review",
            side_effect=lambda scope,current:current() and (self.reviews.append(scope) or True)))
        self.enterContext(patch.object(self.consent,"_start",return_value=True)) # no real Capture
        self.eventually(lambda:self.factory.selected() is not None)
    def test_start_after_review_mute_resume_same_owner_and_revoke_releases(self):
        self.assertEqual(self.launches,[]);self.assertEqual(self.reviews,[])
        self.assertTrue(self.consent.enable(self.binding.owner))
        self.assertEqual(len(self.launches),1);self.assertEqual(len(self.reviews),1)
        app=self.h._native_first_application
        self.assertIsNotNone(app);self.assertTrue(app.pipe.direct_evidence)
        self.assertTrue(self.consent.mute(self.binding.owner))
        self.assertFalse(self.launches[0].stopped);self.assertTrue(self.consent.enable(self.binding.owner))
        self.assertEqual(len(self.launches),1);self.assertEqual(len(self.reviews),1)
        self.assertIs(self.h._native_first_application,app)
        self.assertTrue(self.consent.revoke(self.binding.owner))
        self.eventually(lambda:self.launches[0].stopped)
        self.assertTrue(self.consent.enable(self.binding.owner))
        self.assertEqual(len(self.launches),2);self.assertEqual(len(self.reviews),2)
        self.assertIsNot(self.h._native_first_application,app)
    def test_first_capture_failure_reaps_new_owner_keeps_same_durable_review(self):
        self.consent._start.return_value=False
        self.assertFalse(self.consent.enable(self.binding.owner))
        self.assertEqual(len(self.launches),1)
        self.eventually(lambda:self.launches[0].stopped and self.factory.state is None)
        self.assertTrue(self.consent.status()["authorized"])
        self.consent._start.return_value=True
        self.assertTrue(self.consent.enable(self.binding.owner))
        self.assertEqual(len(self.launches),2);self.assertEqual(len(self.reviews),1)

    def test_reopen_capture_failure_does_not_close_existing_exact_owner(self):
        self.assertTrue(self.consent.enable(self.binding.owner))
        app=self.h._native_first_application
        self.assertTrue(self.consent.mute(self.binding.owner))
        self.consent._start.return_value=False
        self.assertFalse(self.consent.enable(self.binding.owner))
        self.assertFalse(self.launches[0].stopped)
        self.assertIs(self.h._native_first_application,app)
        self.consent._start.return_value=True
        self.assertTrue(self.consent.enable(self.binding.owner))
        self.assertEqual(len(self.launches),1);self.assertEqual(len(self.reviews),1)

    def test_attach_failure_retires_actual_application_and_its_owned_process(self):
        failed=[]
        with patch.object(self.h,"attach_prepared_native_first_application",
                          side_effect=lambda owner,a,app:failed.append(app) or False):
            self.assertFalse(self.consent.enable(self.binding.owner))
        self.assertEqual(len(failed),1);self.assertTrue(failed[0]._closing)
        self.eventually(lambda:self.launches[0].stopped and self.factory.state is None)
        self.assertIsNone(self.h._native_first_application)
        self.assertTrue(self.consent.status()["authorized"])
        self.assertTrue(self.consent.enable(self.binding.owner));self.assertEqual(len(self.reviews),1)

    def test_unexpected_native_eof_reaped_without_input_proof_and_preserved_d(self):
        self.assertTrue(self.consent.enable(self.binding.owner))
        app=self.h._native_first_application;p=self.launches[0];p.exit_code=7
        with patch.object(app.dsh,"retire_native_owned",wraps=app.dsh.retire_native_owned) as retired:
            self.factory.loop.call_soon_threadsafe(p.reader.feed_eof)
            self.eventually(lambda:p.stopped)
            if self.input=="selected-display":
                self.eventually(lambda:self.consent.status()["ownerReleaseUnknown"])
                self.assertTrue(self.factory.state.reaped)
                self.assertFalse(self.factory.state.released)
                self.assertTrue(self.consent.status()["authorized"])
                self.assertFalse(self.consent.enable(self.binding.owner))
                v=self.h.native_interaction_mic_view()
                self.assertEqual(v.stage,"release_unknown");self.assertIsNone(v.action)
            else:
                self.eventually(lambda:self.factory.state is None)
                self.assertTrue(self.consent.enable(self.binding.owner))
                self.assertEqual(len(self.reviews),1)
            retired.assert_not_called()

    def test_transient_close_error_keeps_old_handle_and_retries_exact_revoke(self):
        self.assertTrue(self.consent.enable(self.binding.owner))
        p=self.launches[0];p.fail_closes=100
        self.assertTrue(self.consent.revoke(self.binding.owner))
        self.eventually(lambda:p.close_attempts>=1)
        self.assertFalse(p.stopped);self.assertFalse(self.consent.enable(self.binding.owner))
        p.fail_closes=0
        self.assertTrue(self.consent.revoke(self.binding.owner))
        self.eventually(lambda:p.stopped and self.factory.state is None)
        self.assertTrue(self.consent.enable(self.binding.owner));self.assertEqual(len(self.launches),2)

    def test_dead_original_official_pair_does_not_reuse_signed_cached_recipient(self):
        self.assertTrue(self.consent.enable(self.binding.owner))
        app=self.h._native_first_application
        with patch.object(app.dsh,"retire_native_owned",wraps=app.dsh.retire_native_owned) as retired:
            self.official_exited[0]=True
            self.eventually(lambda:self.factory.state is None)
            self.assertIsNone(self.factory.selected())
            self.assertFalse(self.consent.enable(self.binding.owner))
            self.assertTrue(self.consent.store.observe().row.approved)
            retired.assert_not_called()

    def test_stale_d_metadata_does_not_revoke_reviewed_a_c_scope(self):
        before=self.factory.selected()
        self.assertTrue(self.consent.enable(self.binding.owner))
        with self.factory.lock:self.factory._meta_at=0.
        self.assertIsNone(self.factory.describe_d())
        self.assertEqual(self.factory.selected(),before)
        self.assertTrue(self.factory.ready(before))
        self.assertTrue(self.consent._active.authority_current())
        self.assertTrue(self.consent._active.owner_scope_current())
        self.assertFalse(self.launches[0].stopped)
    def test_periodic_current_combines_only_duplicate_signed_metadata_reads(self):
        import threading
        self.assertTrue(self.consent.enable(self.binding.owner))
        a=self.consent._active
        receiver=[AUDIO];counter=[];calling=threading.get_ident()
        def select(*args):
            if threading.get_ident()==calling:counter.append(1)
            return receiver[0]
        with patch("desktop.assistant.direct_native_launcher.OfficialListeningAsrAccess.native_recipient",side_effect=select):
            # Original periodic reader's authority boundary: a fresh exact
            # signed receiver sample + persisted scope + original app/OS
            # evidence, with no duplicated reads and no positive cache.
            self.assertTrue(a.authority_current());self.assertEqual(len(counter),1)
            self.assertTrue(a.authority_current());self.assertEqual(len(counter),2)
            self.assertTrue(a.owner_scope_current());self.assertEqual(len(counter),3)
            # Same actual scope/wire/Host fixture on the preserved legacy
            # checks establishes the repeat-count baseline, not elapsed time.
            with patch.object(self.consent,"_current_ready_scope",None),patch.object(self.consent,"_current_preflight_scope",None):
                before=len(counter);self.assertTrue(a.authority_current());self.assertEqual(len(counter)-before,4)
                before=len(counter);self.assertTrue(a.owner_scope_current());self.assertEqual(len(counter)-before,3)
            receiver[0]=InteractionReceiver(AUDIO.provider,AUDIO.endpoint,"b"*64)
            self.assertFalse(a.authority_current());self.assertFalse(a.local_current())
        self.eventually(lambda:self.launches[0].stopped)
    def test_optional_host_measurement_survives_actual_owner_release(self):
        from desktop.qa.native_official_companion_text import _local_performance_summary
        self.h._measure_native_first=True
        self.assertTrue(self.consent.enable(self.binding.owner))
        a=self.h._native_first_application
        m=a.ingress._metrics
        # A numeric aggregate may survive the exact owner, but never its
        # private turn/task/frame records. The real shutdown path clears app.
        m.begin("text")
        active=_local_performance_summary(self.h)["first"]
        self.assertEqual(active["sources"]["text"]["counts"]["admitted"],1)
        self.h.begin_shutdown(wait_for_voice=True)
        self.assertIsNone(self.h._native_first_application)
        self.assertTrue(self.launches[0].stopped)
        ended=_local_performance_summary(self.h)["first"]
        self.assertEqual(ended,active)
        self.assertIs(self.h._native_last_host_metrics,m)

    def test_periodic_combined_current_never_ignores_owner_evidence_loss(self):
        self.assertTrue(self.consent.enable(self.binding.owner))
        a=self.consent._active
        self.assertTrue(a.authority_current())
        self.launches[0].brain.returncode=1
        self.assertFalse(a.authority_current());self.assertFalse(a.local_current())
        self.eventually(lambda:self.launches[0].stopped)

    def test_actual_native_keyboard_first_owner_prepares_without_capture_then_reuses_scope(self):
        actions=self.h.native_first_user_actions()
        ticket=actions["begin_text"]();self.assertIsNotNone(ticket);out=[]
        self.assertTrue(actions["submit_text"](ticket,"synthetic native keyboard final",out.append))
        self.assertFalse(actions["submit_text"](ticket,"replay",out.append))
        self.eventually(lambda:out==[True])
        self.assertEqual(len(self.reviews),1);self.assertEqual(len(self.launches),1)
        self.assertEqual(self.consent._start.call_count,0)
        self.assertFalse(self.consent.status()["activationLive"])
        self.assertTrue(self.consent.status()["authorized"])
        self.assertTrue(self.h._native_first_application.ingress._turns)
        self.assertTrue(self.consent.enable(self.binding.owner))
        self.assertEqual(self.consent._start.call_count,1)
        self.assertEqual(len(self.reviews),1);self.assertEqual(len(self.launches),1)

    def test_original_native_text_gesture_cancel_or_reload_never_prepares_owner(self):
        actions=self.h.native_first_user_actions()
        a=actions["begin_text"]();self.assertIsNotNone(a)
        self.assertTrue(actions["cancel_text"](a))
        self.assertFalse(actions["submit_text"](a,"cancelled",lambda _:None))
        b=actions["begin_text"]();self.assertIsNotNone(b)
        self.h.invalidate_native_text_gesture()
        self.assertFalse(actions["submit_text"](b,"stale after reload",lambda _:None))
        self.assertEqual(self.launches,[]);self.assertEqual(self.reviews,[])

    def test_original_native_stop_choice_revalidates_c_identity_and_skips_generic_a(self):
        from desktop.qa.native_official_companion_text import NativeFirstStopChoice
        from computer_engine.runtime.c_scheduler import NativeCTaskRef
        self.assertTrue(self.consent.enable(self.binding.owner))
        app=self.h._native_first_application
        ref=NativeCTaskRef("synthetic-profile","synthetic-c",None,4,app.generation,1,"a"*32,"scheduled")
        actions=self.h.native_first_user_actions()
        with patch.object(app,"native_c_prior",return_value=ref),patch.object(app,"stop_task",return_value=True) as stop:
            app._c_observed=(None,)*9+("scheduled",None,"")
            choices=actions["stop_choices"]();self.assertEqual(len(choices),1)
            choice=choices[0];self.assertEqual((choice.route,choice.task_id,choice.revision),("C",ref.task_id,ref.revision))
            self.assertFalse(actions["stop_choice"](NativeFirstStopChoice(app,"C",ref.task_id,ref.revision+1,"stale")))
            self.assertEqual(actions["stop_choice"](choice),"computer_requested")
            stop.assert_called_once_with(ref.task_id,ref.revision)
            app._c_observed=(None,)*9+("verified",None,"");self.assertFalse(actions["stop_choice"](choice))
            stop.assert_called_once()

    def test_native_professional_stop_selects_exact_real_row_not_other_or_a(self):
        from desktop.assistant import delegation
        from desktop.qa.native_official_companion_text import NativeFirstStopChoice
        self.assertTrue(self.consent.enable(self.binding.owner))
        app=self.h._native_first_application;actions=self.h.native_first_user_actions()
        # A newer definitively unadmitted D correction may coexist with an
        # earlier still-running execution proof. Its goal must not relabel
        # or redirect the actual earlier Stop. The owner helper is the
        # authority; actual durable fallback is tested at that boundary.
        tasks=(SimpleNamespace(task_id="synthetic-d1",revision=2,goal="被拒的改口"),
               SimpleNamespace(task_id="synthetic-d2",revision=3,goal="第二个委托"))
        records=({"route":"D","taskId":"synthetic-d1","revision":1,"status":"dsh_running"},
                 {"route":"D","taskId":"synthetic-d1","revision":2,"status":"dsh_not_admitted"},
                 {"route":"D","taskId":"synthetic-d2","revision":3,"status":"dsh_result_unknown"},
                 {"route":"A","taskId":"synthetic-a","revision":1,"status":"answered"})
        pending=(("synthetic-d3",1),)
        allowed={("synthetic-d1",1),("synthetic-d2",3),*pending,("synthetic-a",1)}
        def stop(task_id,revision):
            k=(task_id,revision)
            if k not in allowed:return False
            allowed.remove(k);return "local_requested"
        with patch.object(delegation,"native_owned_tasks",return_value=tasks), \
             patch.object(app,"view",return_value={"scope":"synthetic","records":records}), \
             patch.object(app,"pending_d_targets",return_value=pending), \
             patch.object(app,"stoppable_d_target",side_effect=lambda a,b:(a,b) in allowed), \
             patch.object(app,"stop_d_target",side_effect=stop) as dstop,patch.object(app,"stop_task") as generic:
            choices=actions["stop_choices"]()
            self.assertEqual({x.route for x in choices},{"D"})
            self.assertEqual({(x.task_id,x.revision) for x in choices},
                             {("synthetic-d1",1),("synthetic-d2",3),*pending})
            first=next(x for x in choices if x.task_id=="synthetic-d1")
            self.assertNotIn("被拒的改口",first.label)
            self.assertFalse(actions["stop_choice"](NativeFirstStopChoice(app,"D","synthetic-d1",2,"wrong")))
            self.assertEqual(actions["stop_choice"](first),"dsh_requested")
            self.assertFalse(actions["stop_choice"](first))
            dstop.assert_called_once_with("synthetic-d1",1);generic.assert_not_called()

    def test_denied_review_never_launches(self):
        with patch("desktop.assistant.persistent_interaction_consent.present_native_interaction_scope",return_value=False):
            self.assertFalse(self.consent.enable(self.binding.owner))
        self.assertEqual(self.launches,[])

class ExplicitNoScreen(InstalledLaunch):
    screen="none";input="none"

class ExplicitX11Selected(InstalledLaunch):
    display=2;signature="c"*64;label="Synthetic actual selected display"
    def test_combined_current_rejects_live_wrong_target_signature(self):
        from unittest.mock import PropertyMock
        self.assertTrue(self.consent.enable(self.binding.owner))
        a=self.consent._active;p=self.launches[0].owner
        self.assertTrue(a.authority_current())
        wrong=p.direct_evidence;wrong["target_signature"]="f"*64
        with patch.object(type(p),"direct_evidence",new_callable=PropertyMock,return_value=wrong):
            self.assertFalse(a.authority_current());self.assertFalse(a.local_current())
        self.eventually(lambda:self.launches[0].stopped)


class MeasuredInstalledLaunch(InstalledLaunch):
    measure_startup=True
    def test_actual_factory_observes_ready_and_warm_without_fabricated_capture(self):
        m=self.h._native_startup_metrics
        self.assertEqual(m.snapshot()["counts"]["pairedDMetadataObserved"],1)
        self.assertEqual(m.snapshot()["counts"]["pairedScopeObserved"],1)
        self.assertTrue(self.consent.enable(self.binding.owner))
        self.assertTrue(self.consent.mute(self.binding.owner))
        self.assertTrue(self.consent.enable(self.binding.owner))
        c=m.snapshot()["counts"]
        self.assertEqual(c["scopeAccepted"],2)
        self.assertEqual(c["generationLaunched"],1);self.assertEqual(c["typedGateReady"],1)
        self.assertEqual(c["reusedOwnerReady"],1)
        # Existing fixture intercepts Capture.start; no actual ordered
        # reader open event occurred and Capture cannot be called ready.
        self.assertEqual(c["captureArmedNew"],0);self.assertEqual(c["captureArmedReused"],0)

class PortalLocalDiagnostic(InstalledLaunch):
    def test_optin_last_portal_metadata_retained_after_actual_owner_release(self):
        from tests.test_portal_acceptance_report import report
        self.h._measure_native_first=True
        self.assertTrue(self.consent.enable(self.binding.owner))
        original=report()
        self.factory.loop.call_soon_threadsafe(self.launches[0].writer.push,{"type":"portal_diagnostic","data":original})
        self.eventually(lambda:getattr(self.h,"_native_last_portal_diagnostic",None)==original)
        self.assertFalse(self.h._native_last_portal_diagnostic["strict_readback_accepted"])
        self.assertTrue(self.consent.revoke(self.binding.owner))
        self.eventually(lambda:self.launches[0].stopped)
        self.assertIsNone(self.launches[0].owner.portal_diagnostic)
        self.assertEqual(self.h._native_last_portal_diagnostic,original)

if __name__=="__main__":unittest.main()

class ExplicitKeyboardOnly(unittest.TestCase):
    # Same original installed owner and Host harness, but no ASR status.
    screen="selected-display";input="none";display=2;signature="c"*64;label="Synthetic selected display"
    measure_startup=False;dsh_enabled=False;audio_enabled=False
    setUp=InstalledLaunch.setUp
    eventually=InstalledLaunch.eventually
    def test_keyboard_with_no_asr_has_distinct_authority_and_never_opens_mic(self):
        from dataclasses import replace
        from desktop.assistant.persistent_interaction_consent import InteractionScope,native_interaction_review_text
        from desktop.assistant.ordinary_audio_consent import activated_listening_native
        scope=self.factory.selected()
        self.assertIsNone(scope.audio_receiver)
        self.assertIsNone(scope.dsh_receiver)
        self.assertEqual(scope.input,"none")
        self.assertEqual(InteractionScope.parse(scope.canonical()),scope)
        self.assertIn("不启用麦克风",native_interaction_review_text(scope))
        with self.assertRaises(ValueError):replace(scope,input="selected-display")
        with self.assertRaises(ValueError):replace(scope,dsh_receiver=AUDIO)
        self.assertFalse(self.consent.enable(self.binding.owner))
        self.assertEqual(self.launches,[])
        self.assertIsNone(self.h.native_interaction_mic_view().action)
        actions=self.h.native_first_user_actions()
        ticket=actions["begin_text"]();self.assertIsNotNone(ticket);out=[]
        self.assertTrue(actions["submit_text"](ticket,"synthetic keyboard without ASR",out.append))
        self.eventually(lambda:out==[True],timeout=5.)
        self.assertEqual(len(self.reviews),1);self.assertEqual(len(self.launches),1)
        self.assertEqual(self.h._native_first_application.selected(),scope)
        self.assertEqual(self.consent._start.call_count,0)
        self.assertFalse(self.consent.status()["activationLive"])
        self.assertFalse(self.consent.enable(self.binding.owner))
        self.assertFalse(self.consent.status()["activationLive"])
        self.assertFalse(self.consent.store.matches(self.consent.store.observe(),replace(scope,audio_receiver=AUDIO)))
        with self.assertRaises(ValueError):
            activated_listening_native(self.binding.owner,self.consent._owner_authority,self.h.dsh)
        self.assertTrue(self.consent.revoke(self.binding.owner))
        self.eventually(lambda:self.launches[0].stopped)

    def test_guide_grant_is_used_by_original_host_without_second_review(self):
        from types import SimpleNamespace
        from desktop.qa.native_startup_guide import _KeyboardGuideReview,Display
        d=Display(self.display,self.label,1440,900,1.0,self.signature)
        review=_KeyboardGuideReview(SimpleNamespace(profile=self.h.assistant.path),d)
        self.assertEqual(review.scope,self.factory.selected())
        self.assertTrue(review.commit(d,confirmed=True))
        actions=self.h.native_first_user_actions();ticket=actions["begin_text"]();self.assertIsNotNone(ticket)
        out=[]
        self.assertTrue(actions["submit_text"](ticket,"synthetic first text after guide",out.append))
        self.eventually(lambda:out==[True],timeout=5.)
        self.assertEqual(self.reviews,[]) # actual guide scope, no second dialog
        self.assertEqual(self.consent._start.call_count,0)
        self.assertFalse(self.consent.status()["activationLive"])
