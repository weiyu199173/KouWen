"""Actual C3 v2 key nav source -> original planner/WireSink. All OS/HTTP synthetic."""
import asyncio,json,time,unittest
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import patch
from freefall.commands import LineParser
from tests.test_c3_selected_goal import SelectedGoal
from tests import test_native_frame_factory_regression as F
from computer_engine.runtime.session import ComputerSession
from computer_engine.runtime.native_frame_factory import DISPLAY_WITNESS_CAPABILITY
from computer_engine.runtime.native_key_nav import (C3_KEY_NAV_CAPABILITY,C3_WINDOW_KEYBOARD_CAPABILITY,NativeKeyNav,key_nav_command,key_nav_receipt_matches,window_keyboard_command,window_keyboard_receipt_matches)
from computer_engine.runtime.chained_trial import C3_TRIAL,C3_POINTER_CAPABILITY,C3_WIRE_CAPABILITY,c3_command_allowed
from computer_engine.runtime.verified_readback import COMMAND_CLOCK_CAPABILITY

def cmd(line):
    return LineParser(width=320,height=180,space="pixels").feed(line+"\n")[0]

def nav(d,*,token="d"*64,global_only=False):
    g=d["kouwen_geometry"]
    return dict(v=1,frame_seq=g["seq"],capture_epoch=g["capture_epoch"],
        layout_revision=g["layout_revision"],target_signature=g["target_signature"],
        clock_ref=g["clock_ref"],observed_mono_ns=time.monotonic_ns(),
        token=token,global_only=global_only)

class ExactNav(unittest.TestCase):
    def test_reviewed_canonical_grammar_and_receipt_only(self):
        for line in ("press cmd","press option+tab","press control+l","press tab","press shift+tab","press home","press escape","press left"):
            c=cmd(line)
            self.assertTrue(key_nav_command(c),line);self.assertTrue(c3_command_allowed(c,first=True))
            receipt=dict(v=1,keys=c.args["keys"],key_pairs=len(c.args["keys"]),release_known=True)
            self.assertTrue(key_nav_receipt_matches(c,dict(ok=True,observed={"kouwen_c3_key_nav":receipt})))
            for change in (dict(v=True),dict(key_pairs=0),dict(release_known=1),dict(keys=["return"]),dict(extra=True)):
                self.assertFalse(key_nav_receipt_matches(c,dict(ok=True,observed={"kouwen_c3_key_nav":dict(receipt,**change)})))
        for line in ("press return","press control+a","press option+f4","press ctrl+l","press control+v","press cmd+r","press tab+shift","press space","type hello"):
            self.assertFalse(key_nav_command(cmd(line)),line)
            self.assertFalse(c3_command_allowed(cmd(line),first=True),line)

class KeyNavFrame(unittest.IsolatedAsyncioTestCase):
    bind=F.NativeFrameTests.bind
    async def asyncSetUp(self):
        await F.NativeFrameTests.asyncSetUp(self)
        self.s.capabilities.update((DISPLAY_WITNESS_CAPABILITY,COMMAND_CLOCK_CAPABILITY,C3_POINTER_CAPABILITY,C3_WIRE_CAPABILITY,C3_KEY_NAV_CAPABILITY))
        self.s.displays={1:{"id":1}}
        self.s._direct_owner_runtime=SimpleNamespace(selection=SimpleNamespace(c_trial=C3_TRIAL),live=lambda:True,close=lambda:None)
        self.changes={};self.omit=False
        receive=self.s.receive
        async def with_nav(msg):
            if not isinstance(msg,bytes):
                m=json.loads(msg)
                if m.get("type")=="media.frame.meta" and not self.omit:
                    p=nav(m["data"]);p.update(self.changes);m["data"]["kouwen_key_nav"]=p;msg=json.dumps(m)
            return await receive(msg)
        self.s.receive=with_nav
    async def frame(self,n):return await F.NativeFrameTests.frame(self,n,target_signature="f"*64)
    async def test_actual_scope_and_focus_witness_no_pointer_or_text_claim(self):
        a,_=await self.frame(1);factory=self.bind()
        b,_=F.NativeFrameTests.lease(self,factory)
        b=replace(b,source="text",deadline_ns=time.monotonic_ns()+3_000_000_000)
        p=factory.key_nav_for(a);self.assertIs(type(p),NativeKeyNav)
        self.assertIsNone(factory.focus_for(a));self.assertTrue(p.permits(cmd("press option+tab")))
        w=factory.create_c3_target_witness(b,a,cmd("press option+tab"));self.assertTrue(callable(w))
        await self.frame(2);self.assertTrue(w(b.frame_identity,factory.latest))
        self.changes={"token":"e"*64};await self.frame(3)
        self.assertFalse(w(b.frame_identity,factory.latest))
        self.changes={};await self.frame(4)
        self.assertFalse(w(b.frame_identity,factory.latest),"intervening different focus never revives source")
        self.s.capabilities.discard(C3_KEY_NAV_CAPABILITY)
        self.assertIsNone(factory.key_nav_for(a))
    async def test_strict_invalid_receipt_and_multiscreen_never_admitted(self):
        for n,changes in enumerate(({"global_only":1},{"frame_seq":999},{"target_signature":"a"*64},
                {"observed_mono_ns":1},{"token":True},{"extra":True},{"v":True}),1):
            self.changes=changes
            with self.subTest(changes=changes),self.assertRaises(ValueError):await self.frame(n)
        self.changes={};self.s.displays[2]={"id":2}
        with self.assertRaises(ValueError):await self.frame(8)
    async def test_global_only_is_super_not_other_keys(self):
        self.changes={"global_only":True};a,_=await self.frame(1);factory=self.bind()
        p=factory.key_nav_for(a);self.assertTrue(p.permits(cmd("press cmd")));self.assertFalse(p.permits(cmd("press tab")))

class KeyNavGoal(SelectedGoal):
    fixture_key_nav=True
    fixture_scope_keyboard=False
    test_real_selected_c3_goal_exceeds_dormant_ceiling_without_extra_first_request=None
    test_c3_native_pointer_profile_multiple_primitives=None
    test_c3_missing_native_pointer_receipt_never_verifies=None
    test_c3_observe_wait_real_fresh_frame_then_action_progress=None
    test_c3_observe_no_fresh_frame_pauses_not_success=None
    test_c3_feedback_only_after_whole_goal_proof=None
    async def asyncSetUp(self):
        create=ComputerSession.create
        async def actual_create(owner,data):
            return await create(owner,dict(data,capabilities=[*data.get("capabilities",[]),C3_KEY_NAV_CAPABILITY]))
        with patch.object(ComputerSession,"create",actual_create):await super().asyncSetUp()
        self.nav_rows=[];self.nav_live=True;self.nav_token="e"*64;self.nav_global=False
        self.omit_nav_receipt=False
        receive=self.s.receive
        async def nav_native(msg):
            if not isinstance(msg,bytes):
                m=json.loads(msg)
                if m.get("type")=="media.frame.meta" and self.nav_live and not self.fixture_scope_keyboard:
                    p=nav(m["data"],token=self.nav_token,global_only=self.nav_global)
                    self.nav_rows.append(p);m["data"]["kouwen_key_nav"]=p;msg=json.dumps(m)
                elif m.get("type")=="computer.command.results":
                    for row in m["data"]["results"]:
                        wire=next((c for c in self.commands if c["cmd_id"]==row["cmd_id"]),None)
                        if wire and ("kouwen_key_nav" in wire or self.fixture_scope_keyboard and wire["line"].split()[0] in ("type","press")) and not self.omit_nav_receipt:
                            parsed=cmd(wire["line"])
                            if parsed.verb=="type":
                                row["observed"]={"kouwen_c3_window_type":dict(v=1,char_count=len(parsed.args["text"]),release_known=True)}
                            else:
                                keys=parsed.args["keys"]
                                row["observed"]={"kouwen_c3_key_nav":dict(v=1,keys=keys,key_pairs=len(keys),release_known=True)}
                    msg=json.dumps(m)
            return await receive(msg)
        self.s.receive=nav_native
        await self.frame("blue",self.at+.15)
    async def test_actual_navigation_first_and_continuations_release_current_observation(self):
        self.proposal="press cmd";self.plans=["press option+tab","click 500 500","press control+l"];self.desired=4
        await self.start_c();await self.finish()
        self.assertEqual(self.states,["running","verified"])
        self.assertEqual([c["line"] for c in self.physical()],["press cmd","press option+tab","click 160 90 left","press control+l"])
        keys=[c for c in self.physical() if c["line"].startswith("press")]
        self.assertTrue(all(c["kouwen_key_nav"] in self.nav_rows for c in keys))
        self.assertEqual(len({c["kouwen_key_nav"]["frame_seq"] for c in keys}),3)
        self.assertEqual(self.goal_check_count,1);self.assertEqual(self.verify_count,0)
        self.assertTrue(self.seed().action_ledger.ready)
    async def test_missing_actual_native_nav_receipt_never_goes_to_next_action(self):
        self.proposal="press cmd";self.omit_nav_receipt=True;self.desired=2
        await self.start_c();await self.finish()
        self.assertEqual(len(self.physical()),1);self.assertNotIn("verified",self.states)
        self.assertFalse(self.seed().action_ledger.ready)
    async def test_no_positive_nav_proof_first_proposal_not_posted(self):
        self.nav_live=False;await self.frame("blue",self.at+.15);self.proposal="press cmd"
        h,tx=self.transaction();_,r=await self.submit(h,tx)
        self.assertNotEqual(r["status"],"completed");self.assertFalse(self.physical())
        self.assertIn("No positive native navigation focus",self.posts[-1]["messages"][0]["content"])

class WindowKeyboardGoal(KeyNavGoal):
    fixture_scope_keyboard=True
    test_actual_navigation_first_and_continuations_release_current_observation=None
    test_missing_actual_native_nav_receipt_never_goes_to_next_action=None
    test_no_positive_nav_proof_first_proposal_not_posted=None
    async def asyncSetUp(self):
        create=ComputerSession.create
        async def actual_create(owner,data):
            return await create(owner,dict(data,capabilities=[*data.get("capabilities",[]),C3_WINDOW_KEYBOARD_CAPABILITY]))
        with patch.object(ComputerSession,"create",actual_create):await super().asyncSetUp()
        self.focus_fixture=False;self.focus_live=False
    async def test_real_selected_c3_click_type_return_without_any_application_metadata(self):
        self.proposal="click 500 500 left";self.plans=['type "http://127.0.0.1/fixture"',"press return"];self.desired=3
        await self.start_c();await self.finish()
        self.assertEqual([c["line"].split()[0] for c in self.physical()],["click","type","press"])
        self.assertEqual(self.states,["running","verified"])
        self.assertFalse(self.nav_rows)
        for c in self.physical()[1:]:
            self.assertNotIn("kouwen_key_nav",c)
            self.assertNotIn("kouwen_focus",c);self.assertNotIn("kouwen_document_focus",c)
        self.assertTrue(self.seed().action_ledger.ready)
    async def test_first_type_can_use_existing_actual_window_focus_without_click(self):
        self.proposal='type "fixture"';self.plans=["press return"];self.desired=2
        await self.start_c();await self.finish()
        self.assertEqual([c["line"].split()[0] for c in self.physical()],["type","press"])
        self.assertEqual(self.states,["running","verified"])
        self.assertFalse(self.nav_rows)
        self.assertTrue(all("kouwen_key_nav" not in c and "kouwen_focus" not in c for c in self.physical()))
    async def test_scope_native_alias_first_and_continuation_keep_exact_source(self):
        self.proposal="press Ctrl+L";self.plans=["type fixture","press Enter","press Super","press Alt+Tab"];self.desired=5
        await self.start_c();await self.finish()
        self.assertEqual(self.states,["running","verified"])
        self.assertEqual([c["line"] for c in self.physical()],["press Ctrl+L","type fixture","press Enter","press Super","press Alt+Tab"])
        self.assertTrue(self.seed().action_ledger.ready);self.assertFalse(self.nav_rows)
        self.assertTrue(all("kouwen_key_nav" not in c and "kouwen_focus" not in c for c in self.physical()))
    def test_scope_alias_only_exact_reviewed_key_semantics(self):
        from types import SimpleNamespace
        from computer_engine.runtime.chained_trial import parse_c3_line
        frame=SimpleNamespace(width=320,height=180)
        for line in ("press Ctrl+L","press Enter","press Super","press Alt+Tab","press PgDn","press ArrowLeft"):
            self.assertIsNotNone(parse_c3_line(line,frame,"pixels",first=True,window_keyboard=True),line)
        for line in ("press Ctrl+V","press Enter now","press c t r l+l","press Alt+F4","press Shift+Tab+Down","press Enter,",
                     "press Super then press tab","press Ctrl+L\npress Enter"):
            self.assertIsNone(parse_c3_line(line,frame,"pixels",first=True,window_keyboard=True),line)
        self.assertIsNone(parse_c3_line("press Ctrl+L",frame,"pixels",first=True))
    async def test_missing_actual_type_receipt_prevents_following_return(self):
        self.proposal="click 500 500 left";self.plans=['type "fixture"',"press return"];self.desired=3
        original=self.s.receive
        async def drop_type(msg):
            if not isinstance(msg,bytes):
                m=json.loads(msg)
                if m.get("type")=="computer.command.results" and any(c["line"].startswith("type") for c in self.commands):
                    self.omit_nav_receipt=True
            return await original(msg)
        self.s.receive=drop_type
        await self.start_c();await self.finish()
        self.assertEqual([c["line"].split()[0] for c in self.physical()],["click","type"])
        self.assertNotIn("verified",self.states)

class LateOrdinaryFocus(SelectedGoal):
    test_real_selected_c3_goal_exceeds_dormant_ceiling_without_extra_first_request=None
    test_c3_native_pointer_profile_multiple_primitives=None
    test_c3_missing_native_pointer_receipt_never_verifies=None
    test_c3_observe_wait_real_fresh_frame_then_action_progress=None
    test_c3_observe_no_fresh_frame_pauses_not_success=None
    test_c3_feedback_only_after_whole_goal_proof=None
    async def asyncSetUp(self):
        await super().asyncSetUp()
        # Native positive editable field appears only after the first physical
        # click's settled readback, on a later original frame.
        self.focus_fixture=False;self.focus_live=False;self.focus_navigation=False
        async def later_field():
            seed=self.s._kouwen_active_c_seed
            if not self.focus_live and self.plan_count==0:
                self.assertIsNone(seed._c2_focus)
                async def incoming():
                    await asyncio.sleep(.15)
                    self.focus_live=True;await self.frame("green",self.at+.15)
                self.goal_frames.append(asyncio.create_task(incoming()))
        self.before_continuation=later_field
    async def test_late_exact_ordinary_field_does_not_permanently_block_typing(self):
        # Ask for one observe, then model can act on the later actual field.
        self.plans=[dict(v=1,kind="observe"),'type "synthetic editable text"'];self.desired=2
        await self.start_c();await self.finish()
        self.assertEqual([c["line"].split()[0] for c in self.physical()],["click","type"])
        self.assertEqual(self.states,["running","verified"]);self.assertTrue(self.seed().action_ledger.ready)
        self.assertIn(self.physical()[1]["kouwen_focus"],self.focus_rows)

    async def test_existing_protected_ax_target_not_replaced_by_positive_native_editable(self):
        from freefall.safety.gate import SafetyGate
        assess=SafetyGate.assess
        async def original_protected(gate,cmd,*args,**kw):
            if cmd.verb=="type":kw["targets"]=[{"role":"AXSecureTextField","title":"Password"}]
            return await assess(gate,cmd,*args,**kw)
        self.focus_fixture=True;self.before_continuation=None
        self.plans=['type "synthetic editable text"'];self.desired=2
        with patch.object(SafetyGate,"assess",original_protected):
            await self.start_c();await self.finish()
        self.assertEqual([c["line"].split()[0] for c in self.physical()],["click"])
        self.assertNotIn("verified",self.states)
