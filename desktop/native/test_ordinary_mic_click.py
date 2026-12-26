"""Existing original Host/ordered-PCM fixture, no physical device or provider."""
from unittest import TestCase
from unittest.mock import patch
from .ordinary_mic_click import NativeMicClick
from .linux_overlay import bind_voice_lifecycle,validated_linux_layout
from desktop.qa.native_official_companion_text import CompanionHost
from desktop.assistant.test_official_ordinary_voice_host import VoiceHost
from desktop.voice.test_continuous import wait


class ClickWitness(TestCase):
    def test_exact_current_native_event_no_replay_or_cross_layout(self):
        calls=[];at=[1.]
        gate=NativeMicClick(lambda r:calls.append(r) or True,clock=lambda:at[0])
        area=(10,10,50,50,14)
        self.assertFalse(gate.consume([1,1,"pointer",20,20],area,1))
        self.assertTrue(gate.observe("pointer",area,1,1,20,20))
        self.assertFalse(gate.consume([2,1,"pointer",20,20],area,2))
        self.assertTrue(gate.observe("pointer",area,1,1,20,20))
        self.assertFalse(gate.consume([3,1,"pointer",45,45],area,1))
        self.assertTrue(gate.observe("pointer",area,1,1,20,20))
        self.assertTrue(gate.consume([4,1,"pointer",21,21],area,1))
        self.assertFalse(gate.consume([4,1,"pointer",21,21],area,1))
        self.assertEqual(calls,[1])
        self.assertTrue(gate.observe("pointer",area,1,1,20,20))
        self.assertFalse(gate.consume([5,2,"pointer",20,20],area,1))
        self.assertTrue(gate.observe("key",area,1,2))
        at[0]=6.;self.assertFalse(gate.consume([6,2,"key",None,None],area,1))
        self.assertTrue(gate.observe("key",area,1,2))
        gate.retire(document=True)
        self.assertFalse(gate.consume([1,2,"key",None,None],area,1))
        self.assertTrue(gate.observe("key",area,1,2))
        self.assertTrue(gate.consume([2,2,"key",None,None],area,1))
        self.assertEqual(calls,[1,2])

    def test_layout_mic_must_be_existing_non_orb_hit(self):
        import json
        row=dict(w=388,h=540,scale=1,areas=[[10,10,70,70,30],[80,10,110,40,14]],focus=[],orb=[10,10,70,70],placement=1,mic=1)
        self.assertIsNotNone(validated_linux_layout(json.dumps(row),1))
        for bad in (0,2,True,-1,"1"):
            self.assertIsNone(validated_linux_layout(json.dumps(dict(row,mic=bad)),1))

    def test_ordinary_native_document_and_unmap_only_revoke(self):
        class Own:
            def __init__(self):self.slots={}
            def connect(self,k,f):self.slots[k]=f
        class Voice:
            def capture_view(self):return {"active":False}
        class Core:
            _ordinary_voice=Voice()
            def __init__(self):self.mutes=0
            def mute_voice(self):self.mutes+=1
        core=Core();window=Own();view=Own()
        mute=bind_voice_lifecycle(core,window,view,"start")
        self.assertTrue(callable(mute));self.assertEqual(core.mutes,0)
        view.slots["load-changed"](view,"start");self.assertEqual(core.mutes,0)
        view.slots["load-changed"](view,"start");self.assertEqual(core.mutes,1)
        window.slots["unmap-event"]();view.slots["web-process-terminated"]()
        self.assertEqual(core.mutes,3)


class NativeClickActualHost(VoiceHost):
    def setUp(self):
        original=CompanionHost.bind_ordinary_voice
        def bind(h,*_a,**_kw):return original(h,click_to_authorize=True)
        with patch.object(CompanionHost,"bind_ordinary_voice",bind):
            super().setUp()

    def test_no_startup_open_current_native_one_click_and_original_mute(self):
        v=self.host.snapshot(native=True)["voice"]
        self.assertTrue(v["available"]);self.assertTrue(v["nativeClickToAuthorize"])
        self.assertFalse(v["active"]);self.assertIn("完整语段",v["scopeHint"])
        self.assertEqual(self.driver.device.names(),[])
        rev=v["captureRevision"]
        self.assertFalse(self.host.command(dict(kind="voice_capture",enabled=True,captureRevision=rev)))
        self.assertEqual(self.driver.device.names(),[])
        gate=NativeMicClick(self.c.native_open_action())
        area=(10,10,50,50,14)
        self.assertTrue(gate.observe("pointer",area,1,rev,20,20))
        self.assertTrue(gate.consume([1,rev,"pointer",20,20],area,1))
        self.assertFalse(gate.consume([1,rev,"pointer",20,20],area,1))
        self.assertTrue(wait(lambda:self.c._source._scope is not None))
        for _ in range(32):self.driver.push(self.driver.frame(0))
        self.assertTrue(wait(lambda:self.host.snapshot(native=True)["voice"]["stage"]=="instruction"))
        self.assertEqual(self.driver.device.names().count("open"),1)
        self.say();self.settled(1)
        v=self.host.snapshot(native=True)["voice"]
        self.assertTrue(self.host.command(dict(kind="voice_capture",enabled=False,captureRevision=v["captureRevision"])))
        self.assertTrue(self.c.join(2));self.assertTrue(self.c._source.release_known)
        self.assertEqual(len(self.uploads),1);self.assertEqual(len(self.tasks),1)
        self.assertFalse(self.host.snapshot(native=True)["voice"]["active"])
        self.assertFalse(self.c.native_open_action()(rev))
        self.assertEqual(self.driver.device.names().count("open"),1)

    # Inherited fixture helpers continue to exercise the unchanged original
    # speech path; open through the same exact native action in this lane.
    def open(self):
        v=self.host.snapshot(native=True)["voice"]
        self.assertTrue(self.c.native_open_action()(v["captureRevision"]))
        self.assertTrue(wait(lambda:self.c._source._scope is not None))
        for _ in range(32):self.driver.push(self.driver.frame(0))
        self.assertTrue(wait(lambda:self.host.snapshot(native=True)["voice"]["stage"]=="instruction"))
