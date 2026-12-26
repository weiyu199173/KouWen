"""Real original Host, synthetic PCM/official peer and held visual consent.
No microphone device, display, native input or external API."""
import threading,time
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from . import visual_voice_control
from . import test_official_ordinary_voice_host as voice_fixture
from .test_independent_root_host import _Model
from . import task_history
from desktop.dsh_visual.gnome_live import SelectedWindowResult
from desktop.voice.test_continuous import wait

class VisualVoiceDeferred(TestCase):
    open=voice_fixture.VoiceHost.open
    say=voice_fixture.VoiceHost.say
    def setUp(self):
        voice_fixture.VoiceHost.setUp(self);self.m=_Model();self.entered=threading.Event();self.release=threading.Event()
        self.addCleanup(self.release.set);self.visual_calls=[]
        def visual(app,task,stop,*,progress):
            self.visual_calls.append(task)
            assert progress("confirming");assert progress("select_window","AB12CD")
            self.entered.set()
            while not self.release.wait(.02):
                if stop.is_set():break
            return SelectedWindowResult(task.task_id,task.revision,"awaiting_permissions",True,False,())
        self.assertTrue(self.host.bind_independent_root(self.m,authorized=lambda:True,authorize_dsh=lambda *_:True,share_task=True,
            visual=SimpleNamespace(available=lambda:True,run=visual)))
    def pump(self,predicate,seconds=3):
        until=time.monotonic()+seconds
        while time.monotonic()<until:
            if predicate():return True
            self.driver.push(self.driver.frame(0));time.sleep(.02)
        return predicate()
    def begin(self):
        self.open()
        self.m.results.append(dict(kind="visual",goal="fictional inspect"))
        self.assertTrue(self.host.command(dict(kind="text",text="fictional inspect")))
        self.assertTrue(self.entered.wait(2))
    def diag(self):return self.c._source.diagnostic_view()
    def test_held_visual_decoder_free_latest_utterance_and_task_still_current(self):
        self.enterContext(patch.object(visual_voice_control,"interpret_visual_voice",return_value=None))
        self.begin();self.m.results.append(dict(kind="reply",message="fictional next reply"))
        self.say()
        self.assertTrue(self.pump(lambda:len(self.uploads)==1))
        self.assertTrue(self.pump(lambda:self.host.snapshot(native=True)["voice"]["ordinaryStage"]=="waiting_visual" and self.diag().get("decodeActive") is False,1.2))
        self.assertEqual(self.diag().get("decodeAccepted"),0)
        self.assertEqual(len(self.m.inputs),1)
        w=self.host._independent_root.work
        self.assertFalse(w.stop.is_set())
        # A new complete utterance replaces the prior unadmitted candidate.
        self.say();self.assertTrue(self.pump(lambda:len(self.uploads)==2 and self.diag().get("decodeActive") is False))
        self.assertEqual(len(self.m.inputs),1);self.assertFalse(w.stop.is_set())
        self.release.set()
        self.assertTrue(self.pump(lambda:len(self.m.inputs)==2 and self.host._local_reply is None))
        self.assertEqual(self.host.detail,"fictional next reply")
        self.assertEqual(self.diag().get("decodeAccepted"),1)
        self.assertEqual(len(self.visual_calls),1);self.assertEqual(len(self.uploads),2)
    def test_real_stop_veto_and_mic_off_drop_deferred_without_reopening(self):
        self.enterContext(patch.object(visual_voice_control,"interpret_visual_voice",return_value=None))
        self.begin();self.say()
        self.assertTrue(self.pump(lambda:self.host.snapshot(native=True)["voice"]["ordinaryStage"]=="waiting_visual"))
        w=self.host._independent_root.work
        v=self.host.snapshot(native=True)["voice"]
        self.assertTrue(self.host.command(dict(kind="voice_capture",enabled=False,captureRevision=v["captureRevision"])))
        self.assertTrue(self.c.join(2))
        tid=self.host.snapshot(native=True)["localReplyId"]
        self.assertTrue(self.host.command(dict(kind="stop",localReplyId=tid)))
        self.release.set()
        self.assertTrue(wait(lambda:self.host._local_reply is None,3))
        self.assertTrue(w.stop.is_set());self.assertEqual(task_history.capability_receipt(self.host.assistant,w.ticket)["status"],"withdrawn")
        self.assertEqual(len(self.m.inputs),1);self.assertEqual(len(self.uploads),1)
        self.assertFalse(self.c.capture_view()["active"])
