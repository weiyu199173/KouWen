"""Persistent scope/activation with synthetic native review, no real device/API."""
from dataclasses import replace
import hashlib,shutil,sqlite3,tempfile,unittest,json
from pathlib import Path
from unittest.mock import patch

from desktop.assistant import Assistant
from desktop.assistant.persistent_interaction_consent import (
    InteractionReceiver,InteractionScope,InteractionScopeStore,NativeInteractionConsent,native_interaction_review_text)


def scope_for():
    return InteractionScope(
        InteractionReceiver("synthetic-asr","https://asr.example.invalid/v1/audio","1"*64),
        InteractionReceiver("synthetic-model","https://model.example.invalid/v1/messages","2"*64))


class CanonicalScope(unittest.TestCase):
    def test_exact_receiver_and_policy_scope(self):
        s=scope_for()
        self.assertEqual(InteractionScope.parse(s.canonical()),s)
        self.assertNotEqual(replace(s,screen="selected-window",input="selected-window").canonical(),s.canonical())
        self.assertNotEqual(replace(s,model_receiver=replace(s.model_receiver,configuration="3"*64)).canonical(),s.canonical())
        with self.assertRaises(ValueError):replace(s,input="selected-display")
        for url in ("http://localhost/a","https://user:pw@example.invalid/a",
                    "https://example.invalid/a?k=x","https://EXAMPLE.invalid/a","https://example.invalid/a#x",
                    "https://example.invalid","https://example.invalid//a"):
            with self.subTest(url=url),self.assertRaises(ValueError):
                InteractionReceiver("synthetic",url,"a"*64)
        with self.assertRaises(ValueError):InteractionReceiver("synthetic","https://example.invalid/a","not-a-digest")
        with self.assertRaises(ValueError):InteractionScope.parse(s.canonical()+" ")


    def test_split_receiver_schema_exact_and_review(self):
        s=scope_for()
        original=s.canonical()
        direct=InteractionReceiver("deepseek-direct","https://api.deepseek.com/chat/completions","3"*64)
        dsh=InteractionReceiver("deepseek-official","https://api.deepseek.com/anthropic/v1/messages","4"*64)
        split=replace(s,model_receiver=direct,dsh_receiver=dsh,screen="selected-display",input="selected-display")
        self.assertEqual(json.loads(original)["schema"],1)
        self.assertEqual(InteractionScope.parse(original),s)
        self.assertIsNone(InteractionScope.parse(original).dsh_receiver)
        value=json.loads(split.canonical())
        self.assertEqual(value["schema"],2)
        self.assertEqual(value["dsh_media"],"approved-goal-text-only")
        self.assertEqual(InteractionScope.parse(split.canonical()),split)
        self.assertNotEqual(split.canonical(),original)
        self.assertNotEqual(replace(split,dsh_receiver=None).canonical(),split.canonical())
        for receiver in (s.audio_receiver,direct,dsh):
            self.assertIn(receiver.endpoint,native_interaction_review_text(split))
        for notice in ("不随D委托发送","键盘发送不会开麦","操作前后画面和局部细节","静音不会停止任务"):
            self.assertIn(notice,native_interaction_review_text(split))
        value.pop("dsh_receiver")
        with self.assertRaises(ValueError):InteractionScope.parse(json.dumps(value,sort_keys=True,separators=(",",":")))


    def test_selected_display_signature_schema_and_review_local_label_only(self):
        legacy=replace(scope_for(),screen="selected-display",input="selected-display")
        dsh=InteractionReceiver("deepseek-official","https://api.deepseek.com/anthropic/v1/messages","4"*64)
        split=replace(legacy,dsh_receiver=dsh)
        old1=legacy.canonical();old2=split.canonical()
        self.assertEqual(json.loads(old1)["schema"],1);self.assertEqual(json.loads(old2)["schema"],2)
        for base in (legacy,split):
            chosen=replace(base,target_signature="a"*64,target_label="实际显示器 · 1920×1080")
            encoded=chosen.canonical();facts=json.loads(encoded)
            self.assertEqual(facts["schema"],3);self.assertEqual(facts["target_signature"],"a"*64)
            self.assertNotIn("target_label",facts);self.assertNotIn("实际显示器",encoded)
            self.assertEqual(InteractionScope.parse(encoded),chosen)
            self.assertIsNone(InteractionScope.parse(encoded).target_label)
            self.assertEqual(replace(chosen,target_label="另一显示名称").canonical(),encoded)
            self.assertEqual(replace(chosen,target_label="另一显示名称"),chosen)
            self.assertNotEqual(replace(chosen,target_signature="b"*64).canonical(),encoded)
            self.assertIn("实际显示器 · 1920×1080",native_interaction_review_text(chosen))
            self.assertIn("aaaaaaaaaaaa",native_interaction_review_text(chosen))
            self.assertIn("重新确认",native_interaction_review_text(chosen))
            with self.assertRaises(ValueError):
                InteractionScope.parse(json.dumps(dict(facts,target_label="fake"),sort_keys=True,separators=(",",":")))
            with self.assertRaises(ValueError):
                InteractionScope.parse(json.dumps(dict(facts,target_signature=None),sort_keys=True,separators=(",",":")))
        self.assertEqual(InteractionScope.parse(old1).canonical(),old1)
        self.assertEqual(InteractionScope.parse(old2).canonical(),old2)
        for bad in ("A"*64,"a"*63,"a"*65,"x"*64):
            with self.assertRaises(ValueError):replace(legacy,target_signature=bad)
        for label in ("","  ","bad\nreview","bad\u202ereview","界"*41,"\ud800"):
            with self.assertRaises(ValueError):replace(legacy,target_signature="a"*64,target_label=label)
        with self.assertRaises(ValueError):replace(legacy,target_label="not a chosen target")
        for screen in ("none","selected-window"):
            with self.assertRaises(ValueError):replace(scope_for(),screen=screen,target_signature="a"*64)


class PersistentScope(unittest.TestCase):
    def setUp(self):
        root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path=root/"profile.sqlite3";self.app=Assistant(self.path);self.owner=object()
        self.scope=scope_for();self.ready=True;self.os=True;self.release=True
        self.reviews=[];self.admissions=[];self.retirements=[];self.releases=set()
        self.enterContext(patch("desktop.assistant.persistent_interaction_consent.present_native_interaction_scope",
            side_effect=lambda s:self.reviews.append(s) or True))
        self.c=self.make(self.app,self.owner)
        self.addCleanup(self.c.shutdown)
    def make(self,app,owner):
        def start(a):
            self.assertTrue(a.authority_current())
            self.admissions.append(a);return True
        def retire(a):
            self.retirements.append(a)
            if self.release:self.releases.add(a)
            return True
        c=NativeInteractionConsent(app,owner,selected=lambda:self.scope,ready=lambda _:self.ready,
            os_permission=lambda _:self.os,start=start,retire=retire,released=lambda a:a in self.releases)
        return c
    def open(self):
        self.assertTrue(self.c.enable(self.owner))
        return self.admissions[-1]
    def test_initial_once_then_explicit_resume_and_app_restart_off(self):
        self.assertFalse(self.c.status()["authorized"]);self.assertEqual(self.admissions,[])
        self.assertFalse(self.c.enable(object()));self.assertEqual(self.reviews,[])
        a=self.open();self.assertEqual(len(self.reviews),1);self.assertTrue(a.authority_current())
        self.assertTrue(self.c.mute(self.owner));self.assertFalse(a.local_current())
        self.assertTrue(self.c.status()["authorized"]);self.assertFalse(self.c.status()["activationLive"])
        self.assertTrue(self.c.enable(self.owner));b=self.admissions[-1]
        self.assertEqual((a.generation,b.generation),(1,2))
        self.assertEqual(a.revision,b.revision);self.assertEqual(len(self.reviews),1)
        self.assertTrue(self.c.shutdown_confirmed(.1))
        owner=object();other=self.make(Assistant(self.path),owner)
        self.addCleanup(other.shutdown)
        self.assertTrue(other.status()["authorized"]);self.assertFalse(other.status()["activationLive"])
        self.assertEqual(len(self.admissions),2)
        self.assertTrue(other.enable(owner));self.assertEqual(len(self.reviews),1)
        self.assertFalse(a.authority_current());self.assertFalse(b.authority_current())
        with sqlite3.connect(self.path) as db:
            row=db.execute("SELECT approved,canonical_scope FROM continuous_interaction_consent").fetchone()
            cols=[x[1] for x in db.execute("PRAGMA table_info(continuous_interaction_consent)")]
        self.assertEqual(row,(1,self.scope.canonical()))
        self.assertEqual(cols,["slot","profile","revision","approved","canonical_scope"])
    def test_new_receiver_media_or_configuration_requires_fresh_review(self):
        a=self.open()
        self.scope=replace(self.scope,screen="selected-window",input="selected-window")
        self.assertFalse(a.authority_current());self.assertFalse(a.local_current())
        self.assertEqual(self.retirements,[a])
        b=self.open();self.assertEqual(len(self.reviews),2)
        self.scope=replace(self.scope,model_receiver=replace(self.scope.model_receiver,configuration="3"*64))
        self.assertFalse(b.authority_current())
        self.open();self.assertEqual(len(self.reviews),3)
    def test_exact_x11_target_migration_changed_target_reapproval_same_label_optional(self):
        self.scope=replace(self.scope,screen="selected-display",input="selected-display")
        old=self.open()
        self.assertTrue(self.c.mute(self.owner))
        self.scope=replace(self.scope,target_signature="a"*64,target_label="显示器A")
        selected=self.open()
        self.assertEqual(len(self.reviews),2);self.assertEqual(selected.revision,old.revision+1)
        self.assertTrue(self.c.mute(self.owner))
        self.scope=replace(self.scope,target_label="本机显示器A已重命名")
        same=self.open()
        self.assertEqual(same.revision,selected.revision);self.assertEqual(len(self.reviews),2)
        self.scope=replace(self.scope,target_signature="b"*64,target_label="显示器B")
        self.assertFalse(same.authority_current());self.assertFalse(self.c.status()["authorized"])
        other=self.open()
        self.assertEqual(other.revision,same.revision+1);self.assertEqual(len(self.reviews),3)
        with sqlite3.connect(self.path) as db:
            raw=db.execute("SELECT canonical_scope FROM continuous_interaction_consent").fetchone()[0]
        self.assertEqual(json.loads(raw)["target_signature"],"b"*64)
        self.assertNotIn("显示器B",raw)
    def test_old_scope_cannot_consent_to_split_then_same_scope_reopen(self):
        old=self.open()
        direct=InteractionReceiver("deepseek-direct","https://api.deepseek.com/chat/completions","3"*64)
        dsh=InteractionReceiver("deepseek-official","https://api.deepseek.com/anthropic/v1/messages","4"*64)
        self.scope=replace(self.scope,model_receiver=direct,dsh_receiver=dsh,
                           screen="selected-display",input="selected-display")
        self.assertFalse(old.authority_current())
        self.assertFalse(self.c.status()["authorized"])
        new=self.open();self.assertEqual(len(self.reviews),2)
        self.assertEqual(new.revision,old.revision+1)
        self.assertTrue(self.c.mute(self.owner))
        same=self.open();self.assertEqual(same.revision,new.revision)
        self.assertEqual(len(self.reviews),2)
        self.assertTrue(self.c.shutdown_confirmed(.1))
        owner=object();reopened=self.make(Assistant(self.path),owner)
        self.addCleanup(reopened.shutdown)
        self.assertTrue(reopened.status()["authorized"])
        self.assertFalse(reopened.status()["activationLive"])
        self.assertTrue(reopened.enable(owner));self.assertEqual(len(self.reviews),2)
        self.scope=replace(self.scope,dsh_receiver=replace(dsh,configuration="5"*64))
        self.assertFalse(self.admissions[-1].authority_current())
        self.assertFalse(reopened.status()["authorized"])
        self.assertTrue(reopened.enable(owner));self.assertEqual(len(self.reviews),3)
    def test_os_recheck_without_duplicate_app_review(self):
        self.ready=False;self.assertFalse(self.c.enable(self.owner));self.assertEqual(self.reviews,[])
        self.ready=True;self.os=False
        self.assertFalse(self.c.enable(self.owner));self.assertEqual(len(self.reviews),1)
        self.assertTrue(self.c.status()["authorized"])
        self.assertFalse(self.c.enable(self.owner));self.assertEqual(len(self.reviews),1)
        self.os=True;self.open();self.assertEqual(len(self.reviews),1)
    def test_unknown_release_blocks_reopen_even_same_scope(self):
        a=self.open();self.release=False
        self.assertTrue(self.c.mute(self.owner))
        self.assertFalse(a.local_current())
        self.assertFalse(self.c.enable(self.owner))
        self.assertTrue(self.c.status()["authorized"]);self.assertEqual(len(self.reviews),1)
        self.releases.add(a);self.open()
        self.assertEqual(len(self.reviews),1)
    def test_durable_revocation_advances_version_and_blocks_old_generation(self):
        a=self.open();rev=a.revision
        self.assertTrue(self.c.revoke(self.owner));self.assertFalse(a.authority_current())
        row=InteractionScopeStore(self.app).observe().row
        self.assertFalse(row.approved);self.assertGreater(row.revision,rev)
        self.assertFalse(self.c.status()["authorized"])
        owner=object();other=self.make(Assistant(self.path),owner);self.addCleanup(other.shutdown)
        self.assertFalse(other.status()["authorized"]);self.assertFalse(other.status()["activationLive"])
        self.assertTrue(other.enable(owner));self.assertEqual(len(self.reviews),2)
        self.assertGreater(self.admissions[-1].revision,row.revision)
    def test_revoke_writer_busy_is_not_saved_but_restart_fails_closed(self):
        a=self.open()
        with sqlite3.connect(self.path) as db:
            db.execute("BEGIN IMMEDIATE")
            self.assertFalse(self.c.revoke(self.owner))
            self.assertFalse(a.local_current());self.assertTrue(self.c.status()["persistenceUnknown"])
        owner=object();other=self.make(Assistant(self.path),owner);self.addCleanup(other.shutdown)
        # DB update was refused, but the empty negative marker blocks the
        # earlier approval across a restart. Only a new explicit review can
        # replace it. No marker or database fact autoopens the microphone.
        self.assertFalse(other.status()["authorized"]);self.assertFalse(other.status()["activationLive"])
        self.assertTrue(other.enable(owner));self.assertEqual(len(self.reviews),2)
        self.assertEqual(other.store.observe().markers,())
    def test_profile_copy_move_or_replacement_cannot_inherit_positive_authority(self):
        a=self.open();self.c.shutdown()
        copied=self.path.with_name("copy.sqlite3")
        shutil.copyfile(self.path,copied);copied.chmod(0o600)
        owner2=object();other=self.make(Assistant(copied),owner2);self.addCleanup(other.shutdown)
        self.assertFalse(other.status()["authorized"])
        self.assertTrue(other.enable(owner2));self.assertEqual(len(self.reviews),2)
        moved=self.path.with_name("moved.sqlite3");self.path.rename(moved)
        owner3=object();moved_c=self.make(Assistant(moved),owner3);self.addCleanup(moved_c.shutdown)
        self.assertFalse(moved_c.status()["authorized"])
        new=Assistant(self.path);owner4=object();new_c=self.make(new,owner4);self.addCleanup(new_c.shutdown)
        self.assertFalse(new_c.status()["authorized"]);self.assertFalse(a.authority_current())
        self.assertFalse(self.c.enable(self.owner));self.assertEqual(len(self.reviews),2)
    def test_no_reapproval_from_stale_native_review_after_revoke(self):
        def withdraw(_):
            self.assertTrue(self.c.revoke(self.owner));return True
        with patch("desktop.assistant.persistent_interaction_consent.present_native_interaction_scope",side_effect=withdraw):
            self.assertFalse(self.c.enable(self.owner))
        self.assertEqual(self.admissions,[]);self.assertFalse(self.c.status()["authorized"])


class HostNativeScope(unittest.TestCase):
    def test_private_host_native_actions_only_and_shutdown_preserves_same_scope(self):
        from desktop.qa.native_official_companion_text import CompanionHost
        from desktop.assistant.official_desktop_link import OfficialDesktopLink
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);pair=root/"pair";pair.mkdir(mode=0o700)
            app=Assistant(root/"state.sqlite3");owner=object()
            link=OfficialDesktopLink(pair,"a"*64,object(),fixture=True)
            h=CompanionHost(app,dsh=link,dsh_text_only=True)
            started=[];retired=set();s=scope_for();review=[]
            with patch("desktop.assistant.persistent_interaction_consent.present_native_interaction_scope",
                       side_effect=lambda z:review.append(z) or True):
                try:
                    self.assertTrue(h.bind_native_interaction_consent(owner,selected=lambda:s,ready=lambda _:True,
                        os_permission=lambda _:True,start=lambda a:started.append(a) or True,
                        retire=lambda a:retired.add(a) or True,released=lambda a:a in retired))
                    self.assertFalse(h.command({"kind":"voice_capture","enabled":True,"captureRevision":1}))
                    self.assertFalse(h.native_interaction_scope_control(object(),"enable"))
                    self.assertEqual(review,[]);self.assertEqual(started,[])
                    actions=h.native_interaction_actions()
                    self.assertTrue(actions["enable"]());self.assertEqual(len(review),1)
                    h.mute_voice();self.assertFalse(started[0].local_current())
                    self.assertTrue(actions["enable"]());self.assertEqual(len(review),1)
                    self.assertTrue(h.snapshot(native=True)["interactionConsent"]["activationLive"])
                finally:h.begin_shutdown(wait_for_voice=True)
            self.assertFalse(started[-1].local_current())
            store=InteractionScopeStore(Assistant(app.path))
            self.assertTrue(store.matches(store.observe(),s))


class PreparedScope(unittest.TestCase):
    """Actual original consent state machine with reviewed SQLite row."""
    def setUp(self):
        root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.app=Assistant(root/"prepared.sqlite3");self.owner=object();self.scope=scope_for()
        self.preflight=True;self.runtime=False;self.os=True;self.prepare_ok=True;self.release=True
        self.events=[];self.released=set();self.prepares=[];self.starts=[];self.reviews=[];self.before_ready=None
        self.enterContext(patch("desktop.assistant.persistent_interaction_consent.present_native_interaction_scope",
            side_effect=lambda scope:self.reviews.append(scope) or self.events.append("review") or True))
        self.c=NativeInteractionConsent(self.app,self.owner,selected=lambda:self.scope,
            preflight=lambda scope:self.preflight and scope==self.scope,prepare=self.prepare,
            ready=lambda scope:self.runtime and scope==self.scope,os_permission=lambda scope:self.os,
            start=self.start,retire=self.retire,released=lambda a:a in self.released)
        self.addCleanup(self.c.shutdown)
    def prepare(self,a):
        self.events.append("prepare");self.prepares.append(a)
        self.assertTrue(a.starting_current())
        self.assertFalse(a.authority_current())
        self.assertTrue(self.c.store.current(a.scope,a.revision))
        if self.before_ready is not None:self.before_ready(a)
        if not self.prepare_ok:return False
        self.runtime=True;return True
    def start(self,a):
        self.assertFalse(a.starting_current());self.assertTrue(a.authority_current())
        self.events.append("start");self.starts.append(a);return True
    def retire(self,a):
        self.events.append("retire")
        if self.release:self.released.add(a)
        return True
    def test_preflight_review_before_owner_and_actual_os_then_start(self):
        self.preflight=False
        self.assertFalse(self.c.enable(self.owner));self.assertEqual(self.events,[])
        self.preflight=True;self.os=False
        self.assertFalse(self.c.enable(self.owner))
        self.assertEqual(self.events,["review","prepare","retire"]);self.assertEqual(self.starts,[])
        a=self.prepares[-1];self.assertTrue(a.preparing);self.assertFalse(a.local_current())
        self.assertFalse(a.starting_current());self.assertFalse(a.authority_current())
        self.assertTrue(self.c.status()["authorized"])
        self.os=True;self.runtime=False
        self.assertTrue(self.c.enable(self.owner));self.assertEqual(len(self.reviews),1)
        b=self.starts[-1];self.assertEqual(a.revision,b.revision);self.assertFalse(b.preparing)
        self.assertEqual(self.events[-2:],["prepare","start"])
        self.assertTrue(self.c.mute(self.owner));self.assertFalse(b.authority_current())
    def test_mute_during_preparation_cannot_promote_and_unknown_release_blocks(self):
        self.release=False
        def cancel(a):
            self.assertTrue(self.c.mute(self.owner));self.assertFalse(a.starting_current())
        self.before_ready=cancel
        self.assertFalse(self.c.enable(self.owner));self.assertEqual(self.starts,[])
        a=self.prepares[-1];self.assertFalse(a.authority_current())
        self.before_ready=None
        self.assertFalse(self.c.enable(self.owner));self.assertEqual(self.prepares,[a])
        self.released.add(a);self.release=True;self.runtime=False
        self.assertTrue(self.c.enable(self.owner));self.assertEqual(len(self.reviews),1)
    def test_c3_native_single_reopen_click_waits_for_real_previous_mic_release(self):
        from desktop.assistant.native_c_trial import C_TRIAL_GOAL_CONTINUOUS,C3_GOAL_MAX_ACTIONS,C3_GOAL_MAX_SECONDS
        import threading
        self.scope=replace(self.scope,screen="selected-display",input="selected-display",
                           target_signature="a"*64,c_trial=C_TRIAL_GOAL_CONTINUOUS,
                           c3_max_actions=C3_GOAL_MAX_ACTIONS,c3_max_seconds=C3_GOAL_MAX_SECONDS)
        self.assertTrue(self.c.enable(self.owner));old=self.starts[-1]
        self.release=False;self.assertTrue(self.c.mute(self.owner))
        # Native async gesture carries exact serial. Real previous mic release
        # is initially absent and then arrives, no second approval/click.
        timer=threading.Timer(.06,lambda:self.released.add(old));self.addCleanup(timer.cancel);timer.start()
        self.assertTrue(self.c.enable(self.owner,expected_serial=self.c._serial))
        self.assertEqual(len(self.reviews),1)
        self.assertEqual(self.starts[-1].revision,old.revision)
        self.assertNotEqual(self.starts[-1].generation,old.generation)

    def test_c3_native_reopen_wait_obeys_mute_serial(self):
        from desktop.assistant.native_c_trial import C_TRIAL_GOAL_CONTINUOUS,C3_GOAL_MAX_ACTIONS,C3_GOAL_MAX_SECONDS
        import threading
        self.scope=replace(self.scope,screen="selected-display",input="selected-display",
                           target_signature="a"*64,c_trial=C_TRIAL_GOAL_CONTINUOUS,
                           c3_max_actions=C3_GOAL_MAX_ACTIONS,c3_max_seconds=C3_GOAL_MAX_SECONDS)
        self.assertTrue(self.c.enable(self.owner));old=self.starts[-1]
        self.release=False;self.assertTrue(self.c.mute(self.owner))
        serial=self.c._serial
        timer=threading.Timer(.04,lambda:self.c.mute(self.owner));self.addCleanup(timer.cancel);timer.start()
        self.assertFalse(self.c.enable(self.owner,expected_serial=serial))
        self.assertEqual(len(self.starts),1);self.assertEqual(len(self.reviews),1)
        self.released.add(old)

    def test_scope_changed_during_start_and_stale_native_click(self):
        serial=self.c._serial;self.assertTrue(self.c.mute(self.owner))
        self.assertFalse(self.c.enable(self.owner,expected_serial=serial));self.assertEqual(self.events,[])
        changed=replace(self.scope,screen="selected-window",input="selected-window")
        self.before_ready=lambda a:setattr(self,"scope",changed)
        self.assertFalse(self.c.enable(self.owner));self.assertEqual(self.starts,[])
        self.assertFalse(self.prepares[-1].starting_current());self.assertFalse(self.c.status()["authorized"])
        self.before_ready=None;self.runtime=False
        self.assertTrue(self.c.enable(self.owner));self.assertEqual(len(self.reviews),2)




class OriginalOwnerScope(unittest.TestCase):
    def test_c3_temporary_store_busy_not_revoke_and_actual_authority_retries_positive_read(self):
        from desktop.assistant.direct_native_launcher import direct_voice_scope
        from desktop.assistant.native_c_trial import C_TRIAL_GOAL_CONTINUOUS
        root=Path(self.enterContext(tempfile.TemporaryDirectory()));owner=object()
        app=Assistant(root/"c3-locked.sqlite3")
        scope=[direct_voice_scope("selected-display","a"*64,"Synthetic display",c_trial=C_TRIAL_GOAL_CONTINUOUS)]
        events=[];starts=[];retired=[]
        review=self.enterContext(patch("desktop.assistant.persistent_interaction_consent.present_native_interaction_scope",return_value=True))
        c=NativeInteractionConsent(app,owner,selected=lambda:scope[0],preflight=lambda _:True,prepare=lambda _:True,
           ready=lambda _:True,os_permission=lambda _:True,start=lambda a:starts.append(a) or True,
           retire=lambda a:retired.append(a) or True,released=lambda _:True,
           revoke_owner=lambda a,why:events.append((a,why)) or True,owner_released=lambda _:True)
        self.addCleanup(c.shutdown)
        self.assertTrue(c.enable(owner));a=starts[-1]
        busy=sqlite3.OperationalError("synthetic profile busy");busy.sqlite_errorcode=sqlite3.SQLITE_BUSY
        with patch.object(c.store,"observe",side_effect=busy):
            view=c.status()
            self.assertFalse(view["authorized"]);self.assertTrue(view["persistenceUnknown"])
            self.assertTrue(view["activationLive"]);self.assertTrue(a.local_current())
            self.assertEqual(events,[]);self.assertEqual(retired,[])
        real=c.store._current_state
        for check in (a.authority_current,a.owner_scope_current):
            calls=[]
            def transient(s,r):
                calls.append(1)
                return "busy" if len(calls)==1 else real(s,r)
            with patch.object(c.store,"_current_state",side_effect=transient):
                self.assertTrue(check())
            self.assertEqual(len(calls),2)
        self.assertEqual(events,[]);self.assertEqual(retired,[]);self.assertEqual(review.call_count,1)
        # A persistent actual read failure never authorizes input. It is a
        # technical unconfirmed state, not a new durable review/revocation.
        with patch.object(c.store,"_current_state",return_value="busy"):
            self.assertFalse(a.owner_scope_current())
        self.assertFalse(a.local_current())
        self.assertEqual(events,[(a,"scope_unconfirmed")])
        self.assertTrue(c.status()["authorized"])
        self.assertTrue(c.enable(owner));self.assertEqual(review.call_count,1)

    def test_c3_busy_display_read_cannot_hide_actual_selected_scope_change(self):
        from desktop.assistant.direct_native_launcher import direct_voice_scope
        from desktop.assistant.native_c_trial import C_TRIAL_GOAL_CONTINUOUS
        root=Path(self.enterContext(tempfile.TemporaryDirectory()));owner=object()
        app=Assistant(root/"c3-change.sqlite3")
        scope=[direct_voice_scope("selected-display","a"*64,"Synthetic display",c_trial=C_TRIAL_GOAL_CONTINUOUS)]
        events=[];starts=[]
        self.enterContext(patch("desktop.assistant.persistent_interaction_consent.present_native_interaction_scope",return_value=True))
        c=NativeInteractionConsent(app,owner,selected=lambda:scope[0],preflight=lambda _:True,prepare=lambda _:True,
           ready=lambda _:True,os_permission=lambda _:True,start=lambda a:starts.append(a) or True,
           retire=lambda _:True,released=lambda _:True,
           revoke_owner=lambda a,why:events.append((a,why)) or True,owner_released=lambda _:True)
        self.addCleanup(c.shutdown)
        self.assertTrue(c.enable(owner));a=starts[-1]
        scope[0]=replace(scope[0],target_signature="b"*64)
        busy=sqlite3.OperationalError("synthetic busy");busy.sqlite_errorcode=sqlite3.SQLITE_BUSY
        with patch.object(c.store,"observe",side_effect=busy):
            self.assertFalse(c.status()["authorized"])
        self.assertFalse(a.local_current())
        self.assertEqual(events,[(a,"scope_changed")])

    def test_mute_and_reopen_preserve_exact_owner_but_revoke_waits_actual_release(self):
        root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        app=Assistant(root/"owner-scope.sqlite3");owner=object();scope=scope_for()
        reviews=[];starts=[];retired=[];notified=[];release=set();owner_release=set()
        self.enterContext(patch("desktop.assistant.persistent_interaction_consent.present_native_interaction_scope",
            side_effect=lambda s:reviews.append(s) or True))
        ready=[False]
        def prepare(a):
            self.assertTrue(a.starting_current());ready[0]=True;return True
        def revoke_owner(a,reason):
            self.assertFalse(a.owner_scope_current())
            # Explicit revoke callback is before persistent write, but old
            # actual owner is already locally vetoed.
            if reason=="revoked":self.assertTrue(c.store.current(a.scope,a.revision))
            notified.append((a,reason));return True
        c=NativeInteractionConsent(app,owner,selected=lambda:scope,preflight=lambda _:True,prepare=prepare,
            ready=lambda _:ready[0],os_permission=lambda _:True,start=lambda a:starts.append(a) or True,
            retire=lambda a:retired.append(a) or release.add(a) or True,released=lambda a:a in release,
            revoke_owner=revoke_owner,owner_released=lambda a:a in owner_release)
        self.addCleanup(c.shutdown)
        self.assertTrue(c.enable(owner));a=starts[-1];self.assertTrue(a.owner_scope_current())
        self.assertTrue(c.mute(owner));self.assertFalse(a.authority_current());self.assertTrue(a.owner_scope_current())
        self.assertEqual(notified,[])
        self.assertTrue(c.enable(owner));b=starts[-1];self.assertTrue(a.owner_scope_current())
        self.assertFalse(b.owner_scope_current());self.assertEqual(len(reviews),1)
        self.assertTrue(c.revoke(owner));self.assertEqual(notified,[(a,"revoked")])
        self.assertFalse(a.owner_scope_current());self.assertFalse(c.enable(owner))
        owner_release.add(a);ready[0]=False
        self.assertTrue(c.enable(owner));fresh=starts[-1];self.assertTrue(fresh.owner_scope_current())
        self.assertEqual(len(reviews),2);self.assertFalse(a.owner_lost())
        self.assertTrue(fresh.owner_lost());self.assertEqual(notified[-1],(fresh,"native_owner_lost"))
        self.assertFalse(c.enable(owner));owner_release.add(fresh)
        self.assertTrue(c.enable(owner));self.assertEqual(len(reviews),2)
    def test_scope_change_after_mute_retires_original_owner_without_new_review(self):
        root=Path(self.enterContext(tempfile.TemporaryDirectory()));owner=object()
        app=Assistant(root/"owner-change.sqlite3");scope=[scope_for()];events=[];starts=[];release=set()
        self.enterContext(patch("desktop.assistant.persistent_interaction_consent.present_native_interaction_scope",return_value=True))
        c=NativeInteractionConsent(app,owner,selected=lambda:scope[0],preflight=lambda _:True,prepare=lambda _:True,
           ready=lambda _:True,os_permission=lambda _:True,start=lambda a:starts.append(a) or True,
           retire=lambda a:release.add(a) or True,released=lambda a:a in release,
           revoke_owner=lambda a,why:events.append((a,why)) or True,owner_released=lambda _:False)
        self.addCleanup(c.shutdown)
        self.assertTrue(c.enable(owner));a=starts[-1];self.assertTrue(c.mute(owner))
        scope[0]=replace(scope[0],screen="selected-display",input="selected-display")
        self.assertFalse(a.owner_scope_current());self.assertEqual(events,[(a,"scope_changed")])
        self.assertFalse(c.status()["authorized"]);self.assertFalse(c.enable(owner))
        self.assertEqual(starts,[a])
