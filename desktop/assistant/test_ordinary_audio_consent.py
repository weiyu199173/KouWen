"""New direct-audio consent and exact source receipt contract; no GTK/device."""
from dataclasses import replace
from types import SimpleNamespace
import time
import unittest
from unittest.mock import patch

from .ordinary_audio_consent import (
    OrdinaryAudioApproval,DirectAudioSourceProof,DirectAudioSnapshot,
    fixture_approval,_present,_FIXTURE_MINT,_FIXTURE_KEY,_NATIVE_MINT,RISK_TEXT,LONG_RISK_TEXT,
)
from desktop.voice.continuous import ContinuousSpeechSource,OrderedSpeechMark
from desktop.voice.mic import SequenceScope


class FakeGtk:
    class DialogFlags:MODAL=1
    class ResponseType:OK=1;CANCEL=0
    class InputPurpose:PASSWORD=1

    def __init__(self,*,response=1,accept=False,prefix=False,key=_FIXTURE_KEY):
        self.response=response;self.accept=accept;self.prefix=prefix;self.key=key
        self.checks=[];self.entry=None;self.dialog=None

    def Label(self,**kw):
        return SimpleNamespace(set_line_wrap=lambda x:None,set_max_width_chars=lambda x:None,set_xalign=lambda x:None)

    def CheckButton(self,**kw):
        value=self.accept if not self.checks else self.prefix
        button=SimpleNamespace(default=None,set_active=lambda x:None,get_active=lambda:value)
        button.set_active=lambda x:setattr(button,"default",x);self.checks.append(button);return button

    def Entry(self):
        entry=SimpleNamespace(value=self.key,visible=None,purpose=None,hidden=False,
             set_placeholder_text=lambda x:None,grab_focus=lambda:None)
        entry.set_visibility=lambda v:setattr(entry,"visible",v)
        entry.set_input_purpose=lambda v:setattr(entry,"purpose",v)
        entry.get_text=lambda:entry.value
        entry.set_text=lambda v:setattr(entry,"value",v)
        entry.hide=lambda:setattr(entry,"hidden",True)
        self.entry=entry;return entry

    def Dialog(self,**kw):
        area=SimpleNamespace(set_spacing=lambda x:None,set_border_width=lambda x:None,pack_start=lambda *x:None)
        d=SimpleNamespace(add_button=lambda *x:None,get_content_area=lambda:area,
                          show_all=lambda:None,run=lambda:self.response,destroyed=False,default=None)
        d.set_default_response=lambda v:setattr(d,"default",v)
        d.destroy=lambda:setattr(d,"destroyed",True)
        self.dialog=d;return d


def synthetic_source(case,approval,owner):
    # Pure test of the exact receipt contract. This is not a real Capture
    # or a claimed physical boundary; C original direct source tests separate.
    source=ContinuousSpeechSource(decode=lambda _:None,on_open=lambda *_:True,on_onset=lambda *_:True,
            on_final=lambda *_:True,on_retire=lambda *_:None,read_mode="ordered_pcm",chat_only=True)
    token=object();scope=SequenceScope(object(),0,44100)
    proof=DirectAudioSourceProof(approval,owner,source,token,scope,1,10,time.monotonic()+20)
    actual=[proof];snap=[None]
    case.enterContext(patch.object(ContinuousSpeechSource,"ordinary_audio_proof_current",
                       lambda s,p:s is source and p is actual[0],create=True))
    case.enterContext(patch.object(ContinuousSpeechSource,"ordinary_audio_snapshot_current",
                       lambda s,p,x:s is source and p is actual[0] and x is snap[0],create=True))
    return source,proof,actual,snap


def fake_snapshot(proof,frames=40,*,complete=True,ordinal=1):
    first=proof.quiet_floor+1;last=first+frames-1
    return DirectAudioSnapshot(proof,ordinal,OrderedSpeechMark(proof.scope,first-1),
            OrderedSpeechMark(proof.scope,last+1),b"\x11\x00"*(frames*480),
            complete,first,last)


class DirectConsent(unittest.TestCase):
    def test_native_scope_mock_requires_explicit_choice_and_cleanup(self):
        owner=object()
        for args in (dict(response=0,accept=True),dict(response=1,accept=False),
                     dict(response=1,accept=True,key="bad key"),
                     dict(response=1,accept=True,key="arbitrary-not-fixture")):
            ui=FakeGtk(**args);self.assertIsNone(_present(ui,owner,_FIXTURE_MINT))
            self.assertEqual([c.default for c in ui.checks],[False,False])
            self.assertFalse(ui.entry.visible);self.assertEqual(ui.entry.value,"")
            self.assertTrue(ui.dialog.destroyed);self.assertEqual(ui.dialog.default,0)
        for prefix in (False,True):
            ui=FakeGtk(accept=True,prefix=prefix)
            a=_present(ui,owner,_FIXTURE_MINT);self.assertIs(type(a),OrdinaryAudioApproval)
            self.assertFalse(a.real);self.assertEqual(a.prefix_allowed,prefix)
            self.assertEqual((a.max_attempts,a.max_upload_frames,a.max_rounded_seconds),
                             (2,490,16) if prefix else (1,245,8))
            self.assertFalse(ui.entry.visible);self.assertEqual(ui.entry.value,"")
            self.assertTrue(ui.dialog.destroyed)
        for required in ("原音","初始缓冲","不保证物理采样","不读屏","关闭公开搜索","点击开麦以前","没有他人谈话"):
            self.assertIn(required,RISK_TEXT)

    def test_owner_once_two_distinct_same_key_claims_and_revocation(self):
        owner=object();a=fixture_approval(owner)
        self.assertIsNone(a.take_key(object(),"asr"));self.assertIsNone(a.take_key(owner,"other"))
        self.assertEqual(a.take_key(owner,"asr"),_FIXTURE_KEY)
        self.assertIsNone(a.take_key(owner,"asr"))
        self.assertEqual(a.take_key(owner,"dsh"),_FIXTURE_KEY)
        self.assertIsNone(a.take_key(owner,"dsh"));self.assertIsNone(a._key)
        self.assertFalse(a.capture_cancelled(owner));self.assertTrue(a.capture_cancelled(object()))
        self.assertTrue(a.revoke(owner));self.assertFalse(a.is_current(owner))
        self.assertTrue(a.capture_cancelled(owner));self.assertFalse(a.revoke(owner))

    def test_exact_one_fresh_source_bound_and_current_immutable_snapshot(self):
        owner=object();a=fixture_approval(owner,prefix_allowed=True)
        s,p,actual,snap=synthetic_source(self,a,owner)
        self.assertIsNone(a.bind_capture(owner,p))
        self.assertFalse(a.reserve_source(object(),s))
        self.assertTrue(a.reserve_source(owner,s));self.assertFalse(a.reserve_source(owner,s))
        self.assertIsNone(a.bind_capture(owner,replace(p)))
        g=a.bind_capture(owner,p);self.assertIsNotNone(g)
        self.assertTrue(a.capture_is_bound(owner,p));self.assertFalse(a.capture_is_bound(owner,replace(p)))
        self.assertIsNone(a.bind_capture(owner,p));self.assertFalse(a.current(owner,replace(g)))
        self.assertTrue(a.current(owner,g))
        f=fake_snapshot(p);snap[0]=f
        self.assertTrue(a.snapshot_current(owner,g,f))
        self.assertFalse(a.snapshot_current(owner,g,replace(f)))
        wrong=replace(f,pcm=f.pcm[:-960]);snap[0]=wrong
        self.assertFalse(a.snapshot_current(owner,g,wrong))
        snap[0]=f;actual[0]=None
        self.assertFalse(a.snapshot_current(owner,g,f))
        self.assertFalse(a.current(owner,g))
        self.assertTrue(a.revoke(owner));self.assertFalse(a.capture_is_bound(owner,p))

    def test_exact_new_native_approval_constructs_and_binds_only_its_original_dsh_cap(self):
        from .natural_dsh import NaturalDshAccess
        owner=object();fixture=fixture_approval(owner)
        self.assertFalse(fixture.native_current(owner));self.assertIsNone(fixture.make_dsh_access(owner))
        # Synthetic native-shaped receipt, no actual person/Key/API. The
        # real-config original capability is constructed only; never enter
        # or request any external model or Search in this test.
        key="synthetic-native-scope-not-real-credential"
        a=OrdinaryAudioApproval(_NATIVE_MINT,owner,key,prefix_allowed=False)
        self.assertTrue(a.native_current(owner))
        self.assertIsNone(a.make_dsh_access(object()))
        access=a.make_dsh_access(owner);self.assertIs(type(access),NaturalDshAccess)
        self.assertIsNone(a.make_dsh_access(owner));self.assertTrue(a.bind_dsh_access(owner,access))
        self.assertTrue(a.dsh_current(owner,access));self.assertFalse(a.dsh_current(object(),access))
        other=NaturalDshAccess(key,deadline=a.deadline,confirmed=True,search_allowed=False,max_turns=1)
        self.addCleanup(other.retire_batch)
        self.assertFalse(a.bind_dsh_access(owner,other))
        self.assertTrue(access.real);self.assertFalse(access.search_allowed)
        self.assertEqual((access.max_turns,access.allow_new_roots),(1,False))
        self.assertEqual(a.take_key(owner,"asr"),key);self.assertIsNone(a._key)
        self.assertEqual(access.report()["messages_attempted"],0)
        self.assertTrue(a.veto(owner));self.assertFalse(a.dsh_current(owner,access))
        a.revoke(owner);self.assertTrue(access._closed)

    def test_explicit_long_profile_preserves_short_limits_and_exact_prefix(self):
        owner=object()
        short=fixture_approval(owner,prefix_allowed=True)
        self.assertEqual((short.profile,short.capture_seconds,short.max_segment_frames,short.silence_frames,
                          short.max_prefix_frames,short.max_upload_frames,short.max_rounded_seconds),
                         ("short",30,245,30,245,490,16))
        ui=FakeGtk(accept=True,prefix=True)
        long=_present(ui,owner,_FIXTURE_MINT,profile="long")
        self.assertEqual((long.profile,long.capture_seconds,long.max_segment_frames,long.silence_frames,
                          long.max_prefix_frames,long.max_upload_frames,long.max_rounded_seconds),
                         ("long",60,666,50,34,700,22))
        self.assertFalse(long.real)
        self.assertIsNone(_present(FakeGtk(accept=False),owner,_FIXTURE_MINT,profile="long"))
        for phrase in ("19.98秒","1.5秒","60秒","22秒","不需手动发送","麦克风仍可能在本机采音","后续声音不形成语段、不上传"):
            self.assertIn(phrase,LONG_RISK_TEXT)
        s,p,_,snap=synthetic_source(self,long,owner)
        self.assertTrue(long.reserve_source(owner,s));g=long.bind_capture(owner,p);self.assertIsNotNone(g)
        for n,complete,valid in ((34,False,True),(35,False,False),(666,True,True),(667,True,False)):
            val=fake_snapshot(p,n,complete=complete);snap[0]=val
            self.assertIs(long.snapshot_current(owner,g,val),valid)

    def test_direct_expiry_cannot_be_renewed_or_reissue_key(self):
        owner=object();a=fixture_approval(owner)
        s,p,_,_=synthetic_source(self,a,owner);self.assertTrue(a.reserve_source(owner,s))
        self.assertIsNone(a.bind_capture(owner,replace(p,deadline=time.monotonic()+100)))
        a._deadline=time.monotonic()-1
        self.assertTrue(a.capture_cancelled(owner));self.assertFalse(a.is_current(owner))
        self.assertIsNone(a.take_key(owner,"asr"));self.assertIsNone(a._key)
        self.assertIsNone(a.bind_capture(owner,p))
