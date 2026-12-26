"""Actual original native PCM/decision plus actual original CompanionHost and Root.
Original same-Hub add_utterance is separately tested on the real original
Freefall runtime; the local visual endpoint here holds only synthetic work.
"""
import threading,time
from types import SimpleNamespace
from unittest import TestCase
from desktop.assistant import Assistant,delegation
from desktop.dsh_visual.gnome_live import SelectedWindowResult
from desktop.qa.native_official_companion_text import CompanionHost
from desktop.voice.test_continuous import wait
from . import test_freefall_voice_intent_production as fixture
from .test_independent_root_host import _Model

class FreefallEarlyRoot(TestCase):
    open=fixture.OriginalIntentFixture.open
    say=fixture.OriginalIntentFixture.say
    frames=fixture.OriginalIntentFixture.frames
    first_pause=fixture.OriginalIntentFixture.first_pause
    write=fixture.OriginalIntentFixture.write
    close_model=fixture.OriginalIntentFixture.close_model

    def admit(self,receipt):
        return self.host._submit_original_voice_intent(receipt)

    def reconcile(self,receipt,partial):
        result=self.host._finish_original_voice_intent(receipt,partial)
        self.reconciled.append((receipt,partial,result))
        return result

    def setUp(self):
        fixture.OriginalIntentFixture.setUp(self)
        self.host=CompanionHost(Assistant(self.link.root/'fictional-profile.sqlite3'),dsh=self.link,
                                dsh_text_only=True,plain_keyboard=True,dsh_project_name='fiction')
        # Same actual synthetic microphone controller from the signed upstream
        # fixture, now bound to the real Host callbacks instead of list-only
        # fixture callbacks. No new microphone or fake receipt created.
        self.host._ordinary_voice=self.c;self.c._submit=self.host._submit_ordinary_voice
        self.entered=threading.Event();self.release=threading.Event();self.corrected=[]
        self.visual_calls=[];self.addCleanup(self.release.set)
        self.addCleanup(lambda:self.host.begin_shutdown(wait_for_voice=True))
        self.m=_Model()
        def visual(app,task,stop,*,progress):
            self.visual_calls.append(task)
            assert progress("confirming");self.entered.set()
            while not self.release.wait(.015):
                if stop.is_set():break
            return SelectedWindowResult(task.task_id,task.revision,"awaiting_permissions",True,False,())
        def correct(app,task,text,origin):
            self.assertIs(app,self.host.assistant);self.assertTrue(delegation.current(app,task))
            self.assertTrue(origin[0].voice_partial)
            self.corrected.append((task,text));return True
        self.assertTrue(self.host.bind_independent_root(self.m,authorized=lambda:True,authorize_dsh=lambda *_:True,
            share_task=True,visual=SimpleNamespace(available=lambda:True,uses_original_freefall=lambda:True,run=visual,correct_original_voice=correct,
                                                  original_voice_correction_status=lambda _: "original_applied")))

    def test_real_early_visual_root_same_task_final_without_second_routing(self):
        self.m.results.append(dict(kind="visual",goal="Inspect the fictional settings panel"))
        self.first_pause();self.assertTrue(self.entered.wait(3))
        self.assertFalse(self.c._source._sealed)
        w=self.host._independent_root.work
        self.assertTrue(w.job.intent.voice_partial);self.assertTrue(delegation.current(self.host.assistant,w.task))
        self.assertEqual(len(self.m.inputs),1);self.assertEqual(self.visual_calls,[w.task])
        self.speech_text='请改为关闭虚构设置窗口'
        self.frames(12,3000);self.frames(9,0);self.assertTrue(wait(lambda:len(self.uploads)==2))
        self.frames(16,0);self.assertTrue(wait(lambda:len(self.reconciled)==1))
        self.assertEqual(self.corrected,[(w.task,self.speech_text)])
        self.assertIs(self.host._independent_root.work,w);self.assertEqual(len(self.m.inputs),1)
        self.assertEqual(self.visual_calls,[w.task]);self.assertTrue(self.reconciled[0][2])
        self.release.set()

    def test_nonvisual_early_route_waits_for_original_final_no_duplicate_reply(self):
        self.m.results.extend([dict(kind="reply",message="fictional preview must not publish"),
                               dict(kind="reply",message="fictional final answer")])
        self.first_pause()
        self.assertTrue(wait(lambda:len(self.m.inputs)==1 and self.host._local_reply is None))
        self.assertEqual(self.visual_calls,[]);self.assertNotEqual(self.host.detail,"fictional preview must not publish")
        self.frames(16,0)
        self.assertTrue(wait(lambda:len(self.m.inputs)==2 and self.host._local_reply is None))
        self.assertEqual(self.host.detail,"fictional final answer")
        self.assertEqual(self.visual_calls,[]);self.assertEqual(len(self.uploads),1)
