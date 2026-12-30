"""Software checks for GUI's trusted production handoff, not fake API/device proof."""
import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import AsyncMock,patch
from desktop.qa.native_startup_guide import (Installed,display_choices,valid_key,metrics_record,preview_html,KEY_ENV,PALETTES,STEPS,step_allowed,parse_update_feed,offline_standby,wizard_theme,wizard_css,vis_brand_asset,vis_geometry,navigation_gates,RadioTiles,guide_scope,guide_scope_text,ready,detect_environment)

class GuideTests(unittest.TestCase):
    def row(self):
        return {"id":1,"label":"eDP-1","width_pt":1440,"height_pt":900,"scale":1.0,
                "target_signature":"f"*64}
    def test_display_metadata_strict(self):
        actual=display_choices(json.dumps([self.row()]))
        self.assertEqual((actual[0].id,actual[0].width,actual[0].signature),(1,1440,"f"*64))
        for rows in ([],[self.row(),self.row()],[dict(self.row(),target_signature="bad")],
                     [dict(self.row(),id=True)],[dict(self.row(),scale=0)],
                     [dict(self.row(),label="bad\n")]):
            with self.subTest(rows=rows),self.assertRaises(ValueError):
                display_choices(json.dumps(rows))
    def test_handoff_keeps_existing_gates_and_secret_only_in_child_env(self):
        with TemporaryDirectory() as temp:
            root=Path(temp);native=root/"native";(native/"venv/bin").mkdir(parents=True)
            (native/"venv/bin/python").write_bytes(b"fake python bytes")
            (native/"native-x11-verified.sha256").write_text("a"*64)
            i=Installed(root,native,root/"trusted.AppImage")
            d=display_choices(json.dumps([self.row()]))[0]
            with self.assertRaises(ValueError):i.command(d,consent=False,timings=True)
            key="sk-fixture-not-real"
            with patch.dict(os.environ,{KEY_ENV:"old-key","DEEPSEEK_API_KEY":"other-key","DSH_KEY":"other-key"}):
                env=i.child_env(key);unkeyed=i.child_env()
            self.assertEqual(env[KEY_ENV],key)
            self.assertNotIn(KEY_ENV,unkeyed)
            self.assertNotIn("DEEPSEEK_API_KEY",env)
            self.assertNotIn("DSH_KEY",env)
            cmd=i.command(d,consent=True,timings=True)
            for flag in ("--native-view-only","--native-disable-d","--native-direct-asr","--local-aggregate-timings","--native-x11-preview",
                         "--confirmed-native-continuous-preview"):
                self.assertIn(flag,cmd)
            self.assertNotIn("--native-keyboard-only",cmd)
            self.assertNotIn("--existing-official-app-normally-exited",cmd)
            self.assertNotIn("--official-dsh-home",cmd)
            self.assertNotIn("--appimage",cmd)
            self.assertIn(d.signature,cmd)
            self.assertNotIn(key," ".join(cmd))
            self.assertNotIn("--submit-once",cmd)
            diagnostic=Installed(root,native,i.appimage,audio_transport="keyboard-only")
            fallback=diagnostic.command(d,consent=True,timings=False)
            self.assertIn("--native-keyboard-only",fallback)
            self.assertIn("--existing-official-app-normally-exited",fallback)
            self.assertIn("--official-dsh-home",fallback)
            self.assertIn("--appimage",fallback)
            self.assertNotIn("--native-direct-asr",fallback)
            self.assertNotIn("--local-aggregate-timings",fallback)
            self.assertEqual(Installed(root,native,None).command(d,consent=True,timings=True),cmd)
            with self.assertRaises(ValueError):Installed(root,native,None,audio_transport="keyboard-only")
    def test_desktop_input_method_survives_isolated_guide_environment(self):
        from desktop.native.input_method_env import DESKTOP_IM_ENV_KEYS
        from desktop.qa.native_official_companion_text import _WORKBENCH_ENV
        with TemporaryDirectory() as temp:
            root=Path(temp);i=Installed(root,root/"native",root/"trusted.AppImage")
            fields={"GTK_IM_MODULE":"fcitx","QT_IM_MODULE":"fcitx","XMODIFIERS":"@im=fcitx",
                    "IBUS_ADDRESS":"unix:abstract=synthetic-ibus"}
            with patch.dict(os.environ,{**fields,"DEEPSEEK_API_KEY":"other-key","GTK_PATH":"/untrusted/plugin","GTK_IM_MODULE_FILE":"/untrusted/modules"},clear=True):
                env=i.child_env("sk-fixture-not-real")
            self.assertEqual({k:env[k] for k in DESKTOP_IM_ENV_KEYS},fields)
            self.assertTrue(set(DESKTOP_IM_ENV_KEYS)<=set(_WORKBENCH_ENV))
            self.assertNotIn("DEEPSEEK_API_KEY",env)
            self.assertNotIn("GTK_PATH",env);self.assertNotIn("GTK_IM_MODULE_FILE",env)
            self.assertEqual(env["HOME"],str(root/"cli-home"))
    def test_native_guide_review_exact_scope_revision_and_revocation(self):
        from desktop.assistant.session import Assistant
        from desktop.assistant.persistent_interaction_consent import InteractionScopeStore
        from desktop.qa.native_startup_guide import _KeyboardGuideReview
        with TemporaryDirectory() as temp:
            root=Path(temp);i=Installed(root,root/"native",root/"trusted.AppImage")
            app=Assistant(i.profile);store=InteractionScopeStore(app)
            d=display_choices(json.dumps([self.row()]))[0]
            other=display_choices(json.dumps([dict(self.row(),target_signature="e"*64)]))[0]
            never=_KeyboardGuideReview(i,d)
            self.assertFalse(never.commit(d,confirmed=False))
            self.assertFalse(never.commit(other,confirmed=True))
            self.assertIsNone(store.observe().row)
            review=_KeyboardGuideReview(i,d)
            self.assertTrue(review.commit(d,confirmed=True))
            self.assertFalse(review.commit(d,confirmed=True))
            self.assertTrue(store.matches(store.observe(),review.scope))
            same=_KeyboardGuideReview(i,d);rev=store.observe().row.revision
            self.assertTrue(same.saved);self.assertTrue(same.same_offer(d))
            self.assertTrue(same.commit(d,confirmed=False))
            self.assertEqual(store.observe().row.revision,rev)
            stale=_KeyboardGuideReview(i,d)
            self.assertTrue(store.revoke())
            self.assertTrue(stale.saved)
            self.assertFalse(stale.same_offer(d))
            self.assertFalse(stale.commit(d,confirmed=False))
            self.assertFalse(store.matches(store.observe(),review.scope))
            revoked=_KeyboardGuideReview(i,d)
            self.assertFalse(revoked.saved);self.assertFalse(revoked.commit(d,confirmed=False))
    def test_direct_review_draws_fresh_scope_from_same_actual_receivers(self):
        from desktop.assistant.session import Assistant
        from desktop.assistant.persistent_interaction_consent import InteractionScopeStore,InteractionScope
        from desktop.assistant.direct_native_launcher import direct_voice_scope
        from desktop.qa.native_startup_guide import _KeyboardGuideReview,_NativeGuideReview
        with TemporaryDirectory() as temp:
            root=Path(temp);i=Installed(root,root/"native",root/"trusted.AppImage")
            app=Assistant(i.profile);store=InteractionScopeStore(app)
            d=display_choices(json.dumps([self.row()]))[0]
            other=display_choices(json.dumps([dict(self.row(),target_signature="e"*64)]))[0]
            legacy=_KeyboardGuideReview(i,d)
            self.assertTrue(legacy.commit(d,confirmed=True))
            previous=store.observe().row.revision
            new=_NativeGuideReview(i,d)
            self.assertEqual(new.scope,direct_voice_scope("selected-display",d.signature,d.label))
            self.assertIsNotNone(new.scope.audio_receiver)
            self.assertIsNone(new.scope.dsh_receiver)
            self.assertEqual(new.scope.input,"none")
            self.assertNotEqual(new.scope.canonical(),legacy.scope.canonical())
            label=guide_scope_text(new.scope)
            for receiver in (new.scope.audio_receiver,new.scope.model_receiver):
                self.assertIn(receiver.provider,label)
                self.assertIn(receiver.endpoint,label)
            self.assertIn("麦克风启动时关闭",label);self.assertIn("静音不影响键盘",label)
            self.assertIn(d.label,label)
            self.assertFalse(new.commit(other,confirmed=True))
            self.assertFalse(new.commit(d,confirmed=False))
            self.assertEqual(store.observe().row.revision,previous)
            self.assertFalse(store.matches(store.observe(),new.scope))
            self.assertTrue(new.commit(d,confirmed=True))
            self.assertFalse(new.commit(d,confirmed=True))
            self.assertGreater(store.observe().row.revision,previous)
            self.assertTrue(store.matches(store.observe(),new.scope))
            self.assertEqual(InteractionScope.parse(new.scope.canonical()),new.scope)
            self.assertFalse(store.matches(store.observe(),legacy.scope))
            # An unchanged reviewed recipient doesn't create repeated revisions.
            revision=store.observe().row.revision
            same=_NativeGuideReview(i,d)
            self.assertTrue(same.saved);self.assertTrue(same.commit(d,confirmed=False))
            self.assertEqual(store.observe().row.revision,revision)
            stale=_NativeGuideReview(i,d)
            self.assertTrue(store.revoke())
            self.assertFalse(stale.commit(d,confirmed=True))
            self.assertFalse(store.matches(store.observe(),new.scope))
            # A wider capability could never silently match the P0 guide text.
            scope=new.scope
            wider=InteractionScope(scope.audio_receiver,scope.model_receiver,"selected-display","selected-display",
                                   target_signature=d.signature,target_label=d.label)
            with patch("desktop.assistant.direct_native_launcher.direct_voice_scope",return_value=wider):
                with self.assertRaises(ValueError):guide_scope("direct",d)

    def test_direct_environment_does_not_require_dsh_readiness_or_exit(self):
        from types import SimpleNamespace as N
        with patch("desktop.qa.native_startup_guide.subprocess.run",return_value=N(returncode=0,stdout="")) as proc, \
             patch("desktop.qa.native_startup_guide.socket.socket") as listener:
            ready(18765,direct_only=True)
            proc.assert_not_called()
            listener.return_value.__enter__.return_value.bind.assert_called_once_with(("127.0.0.1",18765))
            with self.assertRaises(RuntimeError):ready(18765)
        d=display_choices(json.dumps([self.row()]))[0]
        for mode,pass_expected in (("direct",True),("keyboard-only",False)):
            i=N(check=lambda:None,metadata=lambda:[d],appimage=Path("/not-real"),audio_transport=mode)
            with patch("desktop.qa.native_official_companion_text._image",return_value=False), \
                 patch("desktop.qa.native_startup_guide.subprocess.run",return_value=N(returncode=0,stdout="card 1")):
                rows,found,ok=detect_environment(i)
            self.assertEqual(found,[d])
            self.assertEqual(ok,pass_expected)
            self.assertEqual(next(row[2] for row in rows if row[0]=="官方 DSH"),None if pass_expected else False)

    def test_cli_direct_asr_uses_standalone_companion_and_keeps_p0_gates(self):
        import hashlib
        from desktop.qa import native_direct_entry
        from computer_engine.runtime.x11_display_preflight import X11DisplayChoice
        from io import StringIO
        from contextlib import redirect_stderr
        with TemporaryDirectory() as temp:
            root=Path(temp);native=root/"native";(native/"venv/bin").mkdir(parents=True)
            i=Installed(root,native,root/"trusted.AppImage")
            i.python.write_bytes(b"synthetic python")
            i.owner.parent.mkdir(parents=True);i.owner.write_bytes(b"synthetic owner")
            (native/"native-x11-verified.sha256").write_text(hashlib.sha256(i.owner.read_bytes()).hexdigest())
            (root/"engine-home").mkdir(mode=0o700)
            d=display_choices(json.dumps([self.row()]))[0]
            choice=X11DisplayChoice(d.id,d.width,d.height,d.scale,(0,0),d.label,d.signature)
            cmd=i.command(d,consent=True,timings=False)
            argv=["guide-child",*cmd[4:]]
            env={"DISPLAY":":99","XDG_SESSION_TYPE":"x11"}
            with patch.object(sys,"argv",argv),patch.dict(os.environ,env,clear=True), \
                 patch("computer_engine.runtime.x11_display_preflight.preflight_x11_displays",new_callable=AsyncMock,return_value=(choice,)), \
                 patch("desktop.qa.native_official_companion_text.main",return_value=0) as companion:
                self.assertEqual(native_direct_entry.main(),0)
                kw=companion.call_args.kwargs;cfg=kw["native_x11_selection"]
                self.assertTrue(kw["native_direct_only"])
                self.assertTrue(cfg.audio_enabled)
                self.assertEqual(cfg.audio_transport,"direct")
                self.assertFalse(cfg.dsh_enabled);self.assertEqual(cfg.input,"none")
                self.assertEqual(cfg.target_signature,d.signature)
                self.assertIsNone(cfg.workspace_id)
            for bad in ([x for x in argv if x!="--native-disable-d"],
                        [x for x in argv if x!="--native-view-only"],
                        [x for x in argv if x!="--native-x11-preview"],
                        [*argv,"--native-official-workspace-id","fixture"],
                        [*argv,"--native-keyboard-only"]):
                with patch.object(sys,"argv",bad),patch.dict(os.environ,env,clear=True), \
                     patch("computer_engine.runtime.x11_display_preflight.preflight_x11_displays",new_callable=AsyncMock,return_value=(choice,)) as metadata, \
                     patch("desktop.qa.native_official_companion_text.main") as companion,redirect_stderr(StringIO()):
                    if "--native-keyboard-only" in bad:
                        with self.assertRaises(SystemExit) as e:native_direct_entry.main()
                        self.assertEqual(e.exception.code,2)
                    else:self.assertEqual(native_direct_entry.main(),2)
                    companion.assert_not_called();metadata.assert_not_called()
    def test_c1_guide_requires_new_input_review_and_exact_cli_trial(self):
        import hashlib
        from dataclasses import replace
        from desktop.assistant.session import Assistant
        from desktop.assistant.persistent_interaction_consent import InteractionScopeStore
        from desktop.assistant.native_c_trial import C_TRIAL_KEYBOARD_SCROLL
        from desktop.qa.native_startup_guide import _NativeGuideReview
        from desktop.qa import native_direct_entry
        from computer_engine.runtime.x11_display_preflight import X11DisplayChoice
        from io import StringIO
        from contextlib import redirect_stderr
        with TemporaryDirectory() as temp:
            root=Path(temp);native=root/"native";(native/"venv/bin").mkdir(parents=True)
            old=Installed(root,native,None);trial=replace(old,c_trial=C_TRIAL_KEYBOARD_SCROLL)
            app=Assistant(old.profile);store=InteractionScopeStore(app)
            trial.python.write_bytes(b"synthetic python")
            trial.owner.parent.mkdir(parents=True);trial.owner.write_bytes(b"synthetic owner")
            (native/"native-x11-verified.sha256").write_text(hashlib.sha256(trial.owner.read_bytes()).hexdigest())
            (root/"engine-home").mkdir(mode=0o700)
            d=display_choices(json.dumps([self.row()]))[0]
            a=_NativeGuideReview(old,d);self.assertTrue(a.commit(d,confirmed=True))
            r=_NativeGuideReview(trial,d);self.assertEqual(r.scope.input,"selected-display")
            self.assertEqual(a.scope.audio_receiver,r.scope.audio_receiver)
            self.assertEqual(a.scope.model_receiver,r.scope.model_receiver)
            self.assertIsNone(r.scope.dsh_receiver)
            from desktop.assistant.persistent_interaction_consent import InteractionScope,native_interaction_review_text
            self.assertEqual(InteractionScope.parse(r.scope.canonical()),r.scope)
            self.assertEqual(json.loads(r.scope.canonical())["schema"],5)
            self.assertEqual(r.scope.c_trial,C_TRIAL_KEYBOARD_SCROLL)
            self.assertEqual(json.loads(a.scope.canonical())["schema"],3)
            self.assertNotIn("c_trial",json.loads(a.scope.canonical()))
            broad=replace(r.scope,c_trial=None)
            self.assertNotEqual(broad,r.scope);self.assertNotEqual(broad.canonical(),r.scope.canonical())
            self.assertEqual(json.loads(broad.canonical())["schema"],3)
            for change in ({"c_trial":None},{"c_trial":"other"},{"schema":3},{"input":"none"},{"target_signature":None}):
                raw=json.loads(r.scope.canonical());raw.update(change)
                with self.subTest(change=change),self.assertRaises(ValueError):
                    InteractionScope.parse(json.dumps(raw,sort_keys=True,separators=(",",":")))
            self.assertIn("完整电脑操作必须再授权",native_interaction_review_text(r.scope))
            self.assertFalse(store.matches(store.observe(),r.scope))
            text=guide_scope_text(r.scope)
            for term in ("键盘发起新任务","执行一次滚动","不允许点击","语音操作电脑","不允许委托 DSH","停止和撤销"):
                self.assertIn(term,text)
            self.assertFalse(r.commit(d,confirmed=False))
            self.assertTrue(store.matches(store.observe(),a.scope))
            # Simulate an older positively reviewed unrestricted selected-
            # display policy with the original private proof mint. It is
            # not C1 authority, even in the opposite direction.
            from desktop.assistant.persistent_interaction_consent import _NATIVE_REVIEW_MINT
            self.assertIsNotNone(store._approve(_NATIVE_REVIEW_MINT,broad,store.observe()))
            self.assertTrue(store.matches(store.observe(),broad))
            self.assertFalse(store.matches(store.observe(),r.scope))
            self.assertFalse(r.commit(d,confirmed=True)) # stale pre-existing review
            r=_NativeGuideReview(trial,d)
            self.assertTrue(r.commit(d,confirmed=True))
            self.assertFalse(store.matches(store.observe(),a.scope))
            self.assertTrue(store.matches(store.observe(),r.scope))
            self.assertFalse(store.matches(store.observe(),broad))
            self.assertIn("--native-view-only",old.command(d,consent=True,timings=False))
            cmd=trial.command(d,consent=True,timings=False)
            self.assertNotIn("--native-view-only",cmd)
            self.assertEqual(cmd[cmd.index("--native-c-trial")+1],C_TRIAL_KEYBOARD_SCROLL)
            self.assertIn("--native-disable-d",cmd);self.assertNotIn("--appimage",cmd)
            with self.assertRaises(ValueError):trial.command(d,consent=False,timings=False)
            with self.assertRaises(ValueError):replace(trial,audio_transport="keyboard-only",appimage=root/"appimage")
            choice=X11DisplayChoice(d.id,d.width,d.height,d.scale,(0,0),d.label,d.signature)
            argv=["guide-child",*cmd[4:]]
            env={"DISPLAY":":99","XDG_SESSION_TYPE":"x11"}
            with patch.object(sys,"argv",argv),patch.dict(os.environ,env,clear=True), \
                 patch("computer_engine.runtime.x11_display_preflight.preflight_x11_displays",new_callable=AsyncMock,return_value=(choice,)), \
                 patch("desktop.qa.native_official_companion_text.main",return_value=0) as companion:
                self.assertEqual(native_direct_entry.main(),0)
                kw=companion.call_args.kwargs;cfg=kw["native_x11_selection"]
                self.assertTrue(kw["native_direct_only"]);self.assertEqual(cfg.c_trial,C_TRIAL_KEYBOARD_SCROLL)
                self.assertEqual(cfg.input,"selected-display");self.assertEqual(cfg.target_signature,d.signature)
                self.assertTrue(cfg.audio_enabled);self.assertFalse(cfg.dsh_enabled)
                for changes in (dict(c_trial=None),dict(input="none"),dict(display=None,target_signature=None,target_label=None),
                                dict(dsh_enabled=True),dict(audio_enabled=False),dict(audio_transport="paired")):
                    with self.subTest(changes=changes),self.assertRaises(ValueError):replace(cfg,**changes)
            for bad in ([x for x in argv if x!="--native-disable-d"],
                        [x for x in argv if x!="--native-direct-asr"],
                        [x for x in argv if x!="--native-x11-preview"],
                        [*argv,"--native-view-only"],[*argv,"--native-no-screen"],
                        [x for x in argv if x not in ("--native-c-trial",C_TRIAL_KEYBOARD_SCROLL)]):
                with patch.object(sys,"argv",bad),patch.dict(os.environ,env,clear=True), \
                     patch("computer_engine.runtime.x11_display_preflight.preflight_x11_displays",new_callable=AsyncMock,return_value=(choice,)) as metadata, \
                     patch("desktop.qa.native_official_companion_text.main") as companion,redirect_stderr(StringIO()):
                    self.assertEqual(native_direct_entry.main(),2)
                    companion.assert_not_called();metadata.assert_not_called()
    def test_c2_scope7_is_distinct_from_both_c1_scopes(self):
        import hashlib
        from dataclasses import replace
        from desktop.assistant.session import Assistant
        from desktop.assistant.native_c_trial import (C_TRIAL_KEYBOARD_SCROLL,
            C_TRIAL_VOICE_KEYBOARD_SCROLL,C_TRIAL_VOICE_KEYBOARD_MULTIACTION,c_trial_source_allowed)
        from desktop.assistant.persistent_interaction_consent import (InteractionScope,InteractionScopeStore,native_interaction_review_text)
        from desktop.qa.native_startup_guide import _NativeGuideReview
        with TemporaryDirectory() as temp:
            root=Path(temp);native=root/"native";(native/"venv/bin").mkdir(parents=True)
            base=Installed(root,native,None,c_trial=C_TRIAL_KEYBOARD_SCROLL)
            c1=replace(base,c_trial=C_TRIAL_VOICE_KEYBOARD_SCROLL)
            c2=replace(base,c_trial=C_TRIAL_VOICE_KEYBOARD_MULTIACTION)
            app=Assistant(base.profile);store=InteractionScopeStore(app)
            c2.python.write_bytes(b"synthetic python")
            c2.owner.parent.mkdir(parents=True);c2.owner.write_bytes(b"synthetic owner")
            (native/"native-x11-verified.sha256").write_text(hashlib.sha256(c2.owner.read_bytes()).hexdigest())
            (root/"engine-home").mkdir(mode=0o700)
            d=display_choices(json.dumps([self.row()]))[0]
            prior=_NativeGuideReview(c1,d);self.assertTrue(prior.commit(d,confirmed=True))
            new=_NativeGuideReview(c2,d)
            self.assertEqual(json.loads(prior.scope.canonical())["schema"],6)
            self.assertEqual(json.loads(new.scope.canonical())["schema"],7)
            self.assertFalse(store.matches(store.observe(),new.scope))
            self.assertFalse(new.commit(d,confirmed=False))
            self.assertTrue(store.matches(store.observe(),prior.scope))
            for bad in (dict(schema=5),dict(schema=6),dict(c_trial=C_TRIAL_VOICE_KEYBOARD_SCROLL)):
                row=json.loads(new.scope.canonical());row.update(bad)
                with self.assertRaises(ValueError):InteractionScope.parse(json.dumps(row,sort_keys=True,separators=(",",":")))
            self.assertTrue(new.commit(d,confirmed=True))
            self.assertTrue(store.matches(store.observe(),new.scope))
            self.assertFalse(store.matches(store.observe(),prior.scope))
            for text in (guide_scope_text(new.scope),native_interaction_review_text(new.scope)):
                for term in ("C2","旧","四个","非安全","回车","DSH","停止","撤权"):
                    self.assertIn(term,text)
            self.assertEqual(c2.command(d,consent=True,timings=False)[c2.command(d,consent=True,timings=False).index("--native-c-trial")+1],C_TRIAL_VOICE_KEYBOARD_MULTIACTION)
        for source in ("text","voice","partial",None):
            self.assertEqual(c_trial_source_allowed(C_TRIAL_VOICE_KEYBOARD_MULTIACTION,source),source in ("text","voice"))

    def test_c3_goal_scope8_exact_review_budget_not_task_completion(self):
        import hashlib
        from dataclasses import replace
        from desktop.assistant.session import Assistant
        from desktop.assistant.native_c_trial import (C_TRIAL_VOICE_KEYBOARD_MULTIACTION,C_TRIAL_GOAL_CONTINUOUS,
            C3_GOAL_MAX_ACTIONS,C3_GOAL_MAX_SECONDS,c_trial_source_allowed)
        from desktop.assistant.persistent_interaction_consent import InteractionScope,InteractionScopeStore,native_interaction_review_text
        from desktop.qa.native_startup_guide import _NativeGuideReview
        with TemporaryDirectory() as temp:
            root=Path(temp);native=root/"native";(native/"venv/bin").mkdir(parents=True)
            old=Installed(root,native,None,c_trial=C_TRIAL_VOICE_KEYBOARD_MULTIACTION)
            new=replace(old,c_trial=C_TRIAL_GOAL_CONTINUOUS)
            app=Assistant(old.profile);store=InteractionScopeStore(app)
            new.python.write_bytes(b"synthetic python");new.owner.parent.mkdir(parents=True);new.owner.write_bytes(b"synthetic owner")
            (native/"native-x11-verified.sha256").write_text(hashlib.sha256(new.owner.read_bytes()).hexdigest())
            d=display_choices(json.dumps([self.row()]))[0]
            prior=_NativeGuideReview(old,d);self.assertTrue(prior.commit(d,confirmed=True))
            review=_NativeGuideReview(new,d);row=json.loads(review.scope.canonical())
            self.assertEqual(row["schema"],9);self.assertEqual((row["c3_max_actions"],row["c3_max_seconds"]),(C3_GOAL_MAX_ACTIONS,C3_GOAL_MAX_SECONDS))
            self.assertEqual(row["action_profile"],"c3-goal-v2-nav")
            self.assertEqual(row["presentation_profile"],"x11-annotation-v1")
            # Old C3 scope explicitly disclosed circle only: no silent
            # inheritance of text/freehand/erase presentation authority.
            old_c3=dict(row,schema=8);old_c3.pop("presentation_profile")
            with self.assertRaises(ValueError):InteractionScope.parse(json.dumps(old_c3,sort_keys=True,separators=(",",":")))
            self.assertFalse(store.matches(store.observe(),review.scope));self.assertFalse(review.commit(d,confirmed=False))
            self.assertTrue(store.matches(store.observe(),prior.scope))
            self.assertEqual(InteractionScope.parse(review.scope.canonical()),review.scope)
            for changes in (dict(schema=7),dict(c_trial=C_TRIAL_VOICE_KEYBOARD_MULTIACTION),dict(c3_max_actions=1025),dict(c3_max_actions=True),dict(c3_max_seconds=0),dict(action_profile="unknown"),dict(presentation_profile="unknown")):
                bad=dict(row,**changes)
                with self.assertRaises(ValueError):InteractionScope.parse(json.dumps(bad,sort_keys=True,separators=(",",":")))
            for key in ("c3_max_actions","c3_max_seconds","action_profile","presentation_profile"):
                bad=dict(row);bad.pop(key)
                with self.assertRaises(ValueError):InteractionScope.parse(json.dumps(bad,sort_keys=True,separators=(",",":")))
            for content in (guide_scope_text(review.scope),native_interaction_review_text(review.scope)):
                for word in ("开麦","关麦","改口","暂停","完成","Stop","撤权","透明","笔触","公式","清空"):
                    self.assertIn(word,content)
            self.assertTrue(review.commit(d,confirmed=True))
            self.assertTrue(store.matches(store.observe(),review.scope));self.assertFalse(store.matches(store.observe(),prior.scope))
            # Restart of the exact schema-9 scope needs no second checkbox.
            saved=_NativeGuideReview(new,d);revision=store.observe().row.revision
            self.assertTrue(saved.saved)
            self.assertTrue(navigation_gates(5,environment_ok=True,key="sk-fixture-safe",permission=saved.saved)["next"])
            self.assertTrue(saved.commit(d,confirmed=False))
            self.assertFalse(saved.commit(d,confirmed=False));self.assertEqual(store.observe().row.revision,revision)
            other=display_choices(json.dumps([dict(self.row(),target_signature="e"*64)]))[0]
            self.assertFalse(_NativeGuideReview(new,other).saved)
            self.assertFalse(_NativeGuideReview(new,other).commit(other,confirmed=False))
            from desktop.qa.native_startup_guide import _saved_guide_display
            self.assertEqual(_saved_guide_display(new,[other,d]),d)
            self.assertIsNone(_saved_guide_display(new,[other]))
            self.assertEqual(new.command(d,consent=True,timings=False)[new.command(d,consent=True,timings=False).index("--native-c-trial")+1],C_TRIAL_GOAL_CONTINUOUS)
        for source in ("text","voice","partial",None):self.assertEqual(c_trial_source_allowed(C_TRIAL_GOAL_CONTINUOUS,source),source in ("text","voice"))

    def test_voice_c1_distinct_exact_scope_review_and_cli(self):
        import hashlib
        from dataclasses import replace
        from desktop.assistant.session import Assistant
        from desktop.assistant.native_c_trial import (C_TRIAL_KEYBOARD_SCROLL,C_TRIAL_VOICE_KEYBOARD_SCROLL,
                                                     c_trial_source_allowed)
        from desktop.assistant.persistent_interaction_consent import (InteractionScope,InteractionScopeStore,
                                                                     native_interaction_review_text)
        from desktop.qa.native_startup_guide import _NativeGuideReview
        from desktop.qa import native_direct_entry
        from computer_engine.runtime.x11_display_preflight import X11DisplayChoice
        for source in ("text","voice","renderer",None,True):
            self.assertEqual(c_trial_source_allowed(C_TRIAL_KEYBOARD_SCROLL,source),source=="text")
            self.assertEqual(c_trial_source_allowed(C_TRIAL_VOICE_KEYBOARD_SCROLL,source),source in ("text","voice"))
            self.assertFalse(c_trial_source_allowed(None,source))
            self.assertFalse(c_trial_source_allowed("unknown-trial",source))
        with TemporaryDirectory() as temp:
            root=Path(temp);native=root/"native";(native/"venv/bin").mkdir(parents=True)
            old=Installed(root,native,None,c_trial=C_TRIAL_KEYBOARD_SCROLL)
            new=replace(old,c_trial=C_TRIAL_VOICE_KEYBOARD_SCROLL)
            app=Assistant(old.profile);store=InteractionScopeStore(app)
            new.python.write_bytes(b"synthetic python")
            new.owner.parent.mkdir(parents=True);new.owner.write_bytes(b"synthetic owner")
            (native/"native-x11-verified.sha256").write_text(hashlib.sha256(new.owner.read_bytes()).hexdigest())
            (root/"engine-home").mkdir(mode=0o700)
            d=display_choices(json.dumps([self.row()]))[0]
            first=_NativeGuideReview(old,d);self.assertTrue(first.commit(d,confirmed=True))
            old_canonical=first.scope.canonical();old_revision=store.observe().row.revision
            review=_NativeGuideReview(new,d)
            self.assertEqual(json.loads(old_canonical)["schema"],5)
            self.assertEqual(json.loads(review.scope.canonical())["schema"],6)
            self.assertEqual(first.scope.input,review.scope.input)
            self.assertEqual(first.scope.audio_receiver,review.scope.audio_receiver)
            self.assertEqual(first.scope.model_receiver,review.scope.model_receiver)
            self.assertIsNone(review.scope.dsh_receiver)
            self.assertNotEqual(first.scope,review.scope)
            self.assertEqual(InteractionScope.parse(old_canonical),first.scope)
            self.assertEqual(InteractionScope.parse(review.scope.canonical()),review.scope)
            for scope,change in ((first.scope,{"schema":6}),(review.scope,{"schema":5}),
                        (first.scope,{"c_trial":C_TRIAL_VOICE_KEYBOARD_SCROLL}),
                        (review.scope,{"c_trial":C_TRIAL_KEYBOARD_SCROLL})):
                obj=json.loads(scope.canonical());obj.update(change)
                with self.subTest(change=change),self.assertRaises(ValueError):
                    InteractionScope.parse(json.dumps(obj,sort_keys=True,separators=(",",":")))
            self.assertFalse(store.matches(store.observe(),review.scope))
            self.assertFalse(review.commit(d,confirmed=False))
            self.assertTrue(store.matches(store.observe(),first.scope))
            self.assertEqual(store.observe().row.revision,old_revision)
            for text in (guide_scope_text(review.scope),native_interaction_review_text(review.scope)):
                for term in ("语音终稿","新任务","一次","完整电脑操作","DSH","停止"):
                    # Native review describes the new task as 新电脑任务.
                    self.assertIn(term,text.replace("新电脑任务","新任务"))
            review=_NativeGuideReview(new,d)
            self.assertTrue(review.commit(d,confirmed=True))
            self.assertTrue(store.matches(store.observe(),review.scope))
            self.assertFalse(store.matches(store.observe(),first.scope))
            self.assertGreater(store.observe().row.revision,old_revision)
            self.assertEqual(first.scope.canonical(),old_canonical)
            cmd=new.command(d,consent=True,timings=False)
            self.assertNotIn("--native-view-only",cmd)
            self.assertEqual(cmd[cmd.index("--native-c-trial")+1],C_TRIAL_VOICE_KEYBOARD_SCROLL)
            self.assertIn("--native-disable-d",cmd)
            choice=X11DisplayChoice(d.id,d.width,d.height,d.scale,(0,0),d.label,d.signature)
            with patch.object(sys,"argv",["guide-child",*cmd[4:]]),patch.dict(os.environ,{"DISPLAY":":99","XDG_SESSION_TYPE":"x11"},clear=True), \
                 patch("computer_engine.runtime.x11_display_preflight.preflight_x11_displays",new_callable=AsyncMock,return_value=(choice,)), \
                 patch("desktop.qa.native_official_companion_text.main",return_value=0) as companion:
                self.assertEqual(native_direct_entry.main(),0)
                cfg=companion.call_args.kwargs["native_x11_selection"]
                self.assertEqual(cfg.c_trial,C_TRIAL_VOICE_KEYBOARD_SCROLL)
                self.assertEqual(cfg.input,"selected-display");self.assertTrue(cfg.audio_enabled)
                self.assertFalse(cfg.dsh_enabled);self.assertEqual(cfg.target_signature,d.signature)
    def test_invalid_api_key_is_refused(self):
        for key in ("","x","sk-test\nsecret","sk-test secret",None,"超长密钥测试"):
            self.assertFalse(valid_key(key))
        self.assertTrue(valid_key("sk-test-placeholder"))
    def test_explicit_key_check_only_contacts_official_https_read_endpoint(self):
        from desktop.qa.native_startup_guide import check_key_connection
        from unittest.mock import MagicMock
        import ssl
        key="sk-test-fixture-never-real"
        for status,body,expected in (
            (200,b'{"is_available":true,"balance_infos":[{"total_balance":"fixture-sensitive"}]}',"verified"),
            (200,b'{"is_available":false}',"unavailable"),
            (200,b'{"is_available":1}',"unconfirmed"),
            (200,b'{"is_available":"true"}',"unconfirmed"),
            (200,b'{"is_available":true,"is_available":false}',"unconfirmed"),
            (200,b'{"error":"fixture"}',"unconfirmed"),
            (200,b"x"*16385,"unconfirmed"),
            (200,b"not json","unconfirmed"),
            (200,b"\xff","unconfirmed"),
            (401,b"never read","unauthorized"),
            (402,b"never read","insufficient_balance"),
            (429,b"never read","rate_limited"),
            (503,b"never read","service_busy"),
            (302,b"never follow","unconfirmed"),
            (307,b"never follow","unconfirmed"),
            (500,b"never read","unconfirmed"),
        ):
            with self.subTest(status=status,expected=expected),patch("http.client.HTTPSConnection") as make:
                client=make.return_value;response=MagicMock();response.status=status
                response.read.return_value=body;client.getresponse.return_value=response
                self.assertEqual(check_key_connection(key),expected)
                make.assert_called_once()
                self.assertEqual(make.call_args.args,("api.deepseek.com",443))
                self.assertEqual(make.call_args.kwargs["timeout"],8)
                context=make.call_args.kwargs["context"]
                self.assertTrue(context.check_hostname);self.assertEqual(context.verify_mode,ssl.CERT_REQUIRED)
                client.request.assert_called_once_with("GET","/user/balance",
                    headers={"Authorization":"Bearer "+key,"Accept":"application/json"})
                client.getresponse.assert_called_once_with();client.close.assert_called_once_with()
                if status==200:response.read.assert_called_once_with(16385)
                else:response.read.assert_not_called()
        with patch("http.client.HTTPSConnection") as make:
            self.assertEqual(check_key_connection(""),"unconfirmed")
            make.assert_not_called()
        with patch("http.client.HTTPSConnection") as make:
            make.return_value.getresponse.side_effect=OSError(key)
            self.assertEqual(check_key_connection(key),"network_error")
            make.return_value.close.assert_called_once_with()
        with patch("http.client.HTTPSConnection",side_effect=OSError(key)) as make:
            self.assertEqual(check_key_connection(key),"network_error")
    def test_key_review_exact_bad_key_and_stale_async_generation(self):
        from desktop.qa.native_startup_guide import KeyConnectionReview
        r=KeyConnectionReview();first="sk-first-fixture";second="sk-second-fixture"
        self.assertFalse(r.blocked);self.assertFalse(r.busy)
        r.edit(first);self.assertTrue(r.status=="unchecked")
        ticket=r.begin(first);self.assertTrue(r.checking)
        self.assertIsNone(r.begin(first)) # only one in-flight verification
        r.edit(second);self.assertFalse(r.checking);self.assertTrue(r.busy)
        self.assertIsNone(r.begin(second))
        self.assertFalse(r.complete(ticket,"unauthorized"))
        self.assertFalse(r.blocked);self.assertFalse(r.busy);self.assertEqual(r.status,"unchecked")
        ticket=r.begin(second)
        self.assertTrue(r.complete(ticket,"unauthorized"));self.assertTrue(r.blocked)
        self.assertFalse(r.complete(ticket,"verified"));self.assertTrue(r.blocked)
        r.edit(first);self.assertFalse(r.blocked)
        r.edit(second);self.assertTrue(r.blocked)
        self.assertIn("401",r.message())
        self.assertTrue(r.complete(r.begin(second),"rate_limited"));self.assertTrue(r.blocked)
        self.assertIn("429",r.message())
        self.assertTrue(r.complete(r.begin(second),"verified"));self.assertFalse(r.blocked)
        self.assertTrue(r.complete(r.begin(second),"unavailable"));self.assertTrue(r.blocked)
        # No raw key is persisted or placed in UI/status or the state record.
        self.assertNotIn(first,repr(vars(r)));self.assertNotIn(second,repr(vars(r)))
        self.assertNotIn(first,r.message());self.assertNotIn(second,r.message())
    def test_key_review_is_optional_but_known_bad_key_cannot_skip_or_launch(self):
        key="sk-test-fixture"
        ok=dict(key=key,environment_ok=True,detected=True,permission=True)
        for step in (4,5):
            with self.subTest(step=step):
                self.assertTrue(navigation_gates(step,**ok)["next"])
                self.assertTrue(navigation_gates(step,**ok)["skip"])
                for condition in ("key_blocked","key_checking"):
                    g=navigation_gates(step,**ok,**{condition:True})
                    self.assertFalse(g["next"])
                    self.assertEqual(g["skip"],step==5) # final step skip is offline only
                    self.assertTrue(g["skip_all"])
                    self.assertTrue(g["back"])
                    self.assertFalse(step_allowed(step,key=key,environment_ok=True,permission=True,
                                                 **{condition:True}))
        self.assertTrue(navigation_gates(4,design_preview=True)["next"])

    def test_preview_canonical_four_palettes_no_key_or_network(self):
        h=preview_html()
        for key,name in PALETTES:self.assertIn(name,h);self.assertIn(key,h)
        self.assertIn("function render(w,h,p,out=",h)
        self.assertIn("default-src 'none'",h)
        self.assertNotIn(KEY_ENV,h)
        self.assertNotIn("http://",h)
        self.assertNotIn("https://",h)
    def test_metrics_never_persist_arbitrary_text(self):
        self.assertIsNone(metrics_record("some plaintext status sk-secret"))
        self.assertIsNone(metrics_record('{"secret":"secret"}'))
        row=metrics_record(json.dumps({"kouwenLocalTiming":1,"first":{"counts":{"admitted":1},
            "unsafe":"private literal","clock":"host.monotonic"},"key":"secret"}))
        self.assertEqual(row["first"]["counts"]["admitted"],1)
        self.assertIsNone(row["first"]["unsafe"]);self.assertNotIn("key",row)
        self.assertEqual(row["first"]["clock"],"host.monotonic")
        mic=metrics_record(json.dumps({"kouwenLocalTiming":1,"micControls":{"missingSlotMuteAccepted":1},
                     "voiceActivations":{"terminal":{"frame_stall":1},"raw":"private transcript"}}))
        self.assertEqual(mic["micControls"]["missingSlotMuteAccepted"],1)
        self.assertEqual(mic["voiceActivations"]["terminal"]["frame_stall"],1)
        self.assertIsNone(mic["voiceActivations"]["raw"])

    def test_explicit_native_exit_not_mistaken_for_startup_failure(self):
        from desktop.qa.native_startup_guide import user_exit_record,reopen_after_child_exit
        marker='{"kouwenLocalLifecycle":1,"event":"user_exit"}'
        self.assertTrue(user_exit_record(marker))
        for invalid in ('{"kouwenLocalLifecycle":true,"event":"user_exit"}',
                        '{"kouwenLocalLifecycle":1,"event":"failed"}',
                        '{"kouwenLocalLifecycle":1,"event":"user_exit","extra":1}',"raw text"):
            self.assertFalse(user_exit_record(invalid))
        for code in (0,1,2,-15):
            self.assertFalse(reopen_after_child_exit(code,True))
        self.assertFalse(reopen_after_child_exit(0,False))
        self.assertTrue(reopen_after_child_exit(1,False))
        self.assertTrue(reopen_after_child_exit(2,False))

    def test_wizard_progress_and_manual_skip_never_grant_online_authority(self):
        self.assertEqual(STEPS,("认识叩问","个性化","环境检测","安装与版本","连接认知","系统授权"))
        self.assertTrue(step_allowed(0))
        self.assertTrue(step_allowed(1))
        self.assertFalse(step_allowed(2))
        self.assertTrue(step_allowed(2,environment_ok=True))
        self.assertFalse(step_allowed(3,environment_ok=True))
        self.assertTrue(step_allowed(3,environment_ok=True,install_confirmed=True))
        self.assertFalse(step_allowed(4,key=""))
        self.assertTrue(step_allowed(4,key="sk-test-placeholder"))
        # User may skip the separate install confirmation, but the final
        # explicit current-environment scope, real env and key are mandatory.
        for env,key,permission in ((False,"sk-test-placeholder",True),(True,"",True),(True,"sk-test-placeholder",False)):
            self.assertFalse(step_allowed(5,environment_ok=env,key=key,permission=permission))
        self.assertTrue(step_allowed(5,environment_ok=True,key="sk-test-placeholder",permission=True))
    def test_official_feed_parses_version_and_staged_rollout_only(self):
        self.assertEqual(parse_update_feed(b"version: 0.4.0-rc.2\nstagingPercentage: 10\n"),("0.4.0-rc.2",10))
        self.assertEqual(parse_update_feed("version: '0.4.0-rc.1'\n"),("0.4.0-rc.1",100))
        for raw in ("no version","version: 0.4.0-rc.1\nversion: 0.4.0-rc.2",
                    "version: 0.4.0-rc.2\nstagingPercentage: 101","x"*32769):
            with self.assertRaises(ValueError):parse_update_feed(raw)
    def test_skip_all_uses_original_readonly_host_and_native_reopen(self):
        from urllib.request import Request,urlopen
        from urllib.error import HTTPError
        with TemporaryDirectory() as d:
            root=Path(d);(root/"profile").mkdir(mode=0o700)
            i=Installed(root,root,root/"official.AppImage")
            def owned_runner(server):
                self.assertEqual(server._quick_appearance_path,i.cosmetics)
                self.assertIn("离线待命",server.core.snapshot()["detail"])
                with self.assertRaises(HTTPError) as e:
                    urlopen(Request(server.origin+"/api/command",data=b'{"kind":"anything"}'),timeout=3)
                self.assertEqual(e.exception.code,409)
                server._native_startup_settings()
            with patch("desktop.host._prepare_native",return_value=owned_runner):
                self.assertTrue(offline_standby(i))

    def test_wizard_all_eight_styles_share_palette_and_readable_contrast(self):
        from desktop.assistant.quick_appearance import DEFAULT
        self.assertEqual(DEFAULT["panel"],"light")
        def luminance(color):
            rgb=[int(color[i:i+2],16)/255 for i in (1,3,5)]
            return sum(w*(v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4)
                       for w,v in zip((.2126,.7152,.0722),rgb))
        def contrast(a,b):
            a,b=sorted((luminance(a),luminance(b)))
            return (b+.05)/(a+.05)
        accents=set()
        for orb,_ in PALETTES:
            for panel in ("light","dark"):
                bg,surface,ink,muted,border,accent,button,button_ink=wizard_theme(orb,panel)
                css=wizard_css(orb,panel).decode()
                self.assertIn(bg,css);self.assertIn(accent,css);self.assertIn(button,css)
                self.assertGreaterEqual(contrast(bg,ink),4.5)
                self.assertGreaterEqual(contrast(bg,muted),4.5)
                self.assertGreaterEqual(contrast(button,button_ink),4.5)
                self.assertGreaterEqual(contrast(bg,accent),4.5)
                self.assertGreater(luminance(bg),.85) if panel=="light" else self.assertLess(luminance(bg),.05)
                accents.add(accent)
        self.assertEqual(len(accents),8)
        self.assertEqual(wizard_theme("unknown","bad"),wizard_theme("black","light"))

    def test_actual_vis_identity_and_geometry_not_a_redrawn_logo(self):
        import xml.etree.ElementTree as ET
        self.assertEqual(vis_geometry(),(4,(8,14,24)))
        a,b=vis_brand_asset("light"),vis_brand_asset("dark")
        self.assertEqual((a.name,b.name),("ink.svg","ice.svg"))
        ns={"svg":"http://www.w3.org/2000/svg"}
        one,two=ET.parse(a).getroot(),ET.parse(b).getroot()
        self.assertEqual(one.find("svg:path",ns).get("d"),two.find("svg:path",ns).get("d"))
        self.assertTrue(a.is_file() and b.is_file())
        preview=preview_html()
        self.assertIn("THE EVENT HORIZON",preview)
        self.assertIn('width="200" height="160"',preview)
        self.assertIn("function render(w,h,p,out=",preview)
        css=wizard_css("black","light").decode()
        self.assertIn("border-radius:12px",css);self.assertIn("border-radius:24px",css)
        self.assertIn("#kw-wizard-header",css)

    def test_detection_is_not_skippable_even_in_design_review(self):
        for preview in (True,False):
            with self.subTest(preview=preview):
                for g in (navigation_gates(2,design_preview=preview),
                          navigation_gates(2,detected=True,environment_ok=True,detecting=True,design_preview=preview)):
                    self.assertFalse(g["next"])
                    self.assertFalse(g["skip"])
                    self.assertFalse(g["skip_all"])
                g=navigation_gates(2,detected=True,environment_ok=False,design_preview=preview)
                self.assertFalse(g["next"]);self.assertFalse(g["skip"]);self.assertTrue(g["skip_all"])
                g=navigation_gates(2,detected=True,environment_ok=True,design_preview=preview)
                self.assertTrue(g["next"]);self.assertFalse(g["skip"]);self.assertTrue(g["back"])
                g=navigation_gates(3,detected=True,environment_ok=True,install_confirmed=True,
                                   checking_update=True,design_preview=preview)
                self.assertEqual(g,{"next":False,"back":False,"skip":False,"skip_all":False})
        self.assertTrue(navigation_gates(0)["skip_all"])
        self.assertTrue(navigation_gates(1)["skip"])

    def test_native_palette_tiles_are_independent_exclusive_groups(self):
        try:
            import gi
            gi.require_version("Gtk","3.0")
            from gi.repository import Gtk
            result=Gtk.init_check(None)
            if not (result[0] if isinstance(result,tuple) else result):self.skipTest("No actual GTK display")
        except (ImportError,ValueError):self.skipTest("GTK unavailable")
        one=RadioTiles(Gtk,PALETTES,"black",swatches={k:"swatch-"+k for k,_ in PALETTES})
        two=RadioTiles(Gtk,(("light","浅色"),("dark","深色")),"light",
                       swatches={"light":"tone-light","dark":"tone-dark"})
        changes=[]
        one.connect("changed",lambda group:changes.append(group.get_active_id()))
        self.assertEqual(one.get_active_id(),"black")
        for key,_ in PALETTES[1:]:
            # Real Gtk radio-button activation; no synthetic duplicate state.
            one.buttons[key].set_active(True)
            self.assertEqual(one.get_active_id(),key)
            self.assertEqual(sum(b.get_active() for b in one.buttons.values()),1)
            self.assertTrue(one.buttons[key].get_style_context().has_class("choice-selected"))
            self.assertEqual(two.get_active_id(),"light")
        two.set_active_id("dark")
        self.assertEqual(two.get_active_id(),"dark")
        self.assertEqual(one.get_active_id(),"inferno")
        self.assertEqual(changes,["white","silver","inferno"])
        self.assertEqual(len(one.widget.get_children()),4)
        self.assertEqual(len(two.widget.get_children()),2)

    def test_wizard_label_matches_the_existing_verified_official_lock(self):
        from desktop.qa.native_official_companion_text import APPIMAGE_VERSION, SIZE, SHA
        from desktop.qa.native_startup_guide import PINNED_DSH_VERSION
        self.assertEqual(PINNED_DSH_VERSION,APPIMAGE_VERSION)
        self.assertEqual(len(SHA),128)
        if SIZE==411320769:
            self.assertEqual(APPIMAGE_VERSION,"0.4.0-alpha.1")
        elif SIZE==411676750:
            self.assertEqual(APPIMAGE_VERSION,"0.4.0-rc.1")
        else:
            self.fail("verified package lock changed; update version evidence")

if __name__=="__main__":unittest.main()
