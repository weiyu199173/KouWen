"""One actual original controller, Capture and local delegation transaction.

Scripted PortAudio + deterministic decoder only; no real microphone, provider,
real device or user data. The QA Gate is not registered in normal Host.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
import time
import unittest
from unittest.mock import patch
from types import SimpleNamespace

from desktop.assistant import Assistant,delegation
from desktop.dsh_visual.pet_scope import Platform,ScopeAccess
from desktop.dsh_visual.scope_relay import LoopbackReceiver
from desktop.host import Host,_TextSubmission
from desktop.voice import mic
from desktop.voice.controller import FOLLOW_SILENT_END
from desktop.voice.local_asr import LocalASR
from desktop.voice.test_mic import PortAudio
from .local_voice_goal import LocalVoiceRootGate

GOAL='点击本次虚构测试窗口中的浅色长方形按钮，使右下角红色方块变绿；只允许一次点击，并重新观察确认。'
QUIET=bytes(960)
LOUD=b"\x00\x04"*480


class NoModel:
    def __init__(self):self.calls=0
    def ask(self,*a,**k):self.calls+=1;raise AssertionError('no initial model')
    def reset(self):pass


class LocalGoal(unittest.TestCase):
    def open(self,*,bind_ok=True):
        directory=Path(self.enterContext(TemporaryDirectory()))
        self.app=Assistant(directory/'profile.sqlite3')
        self.gateway=NoModel()
        platform=Platform()
        platform.owned_window_only=True
        platform.point_then_input=False
        platform.destination=LoopbackReceiver(1)  # never contacted
        self.h=Host(self.app,dsh=self.gateway,dsh_project_name='fictional',
            scope_access=ScopeAccess(platform,frozenset(('input',))))
        self.asr=LocalASR('/fixture-no-model');self.asr._decoder=object()
        self.decoded=[]
        def decode(pcm):
            self.decoded.append(len(pcm));return '虚构测试按钮的听写（尚未核对）'
        self.asr.decode_pcm16=decode
        self.binds=[]
        def bind(app,task):
            self.binds.append((app,task))
            return bind_ok
        self.gate=LocalVoiceRootGate(self.h,self.asr,goal=GOAL,bind=bind)
        self.driver=PortAudio()
        self.enterContext(patch.object(mic.Capture,"_active",Lock()))
        self.addCleanup(self.h.begin_shutdown)
        self.addCleanup(self._cleanup)
        self.patch=patch.object(mic,'importlib',SimpleNamespace(import_module=lambda _:self.driver))
        self.enterContext(self.patch)

    def _cleanup(self):
        t=self.gate.cancel()
        if t is not None:t.join(2)

    def until(self,condition):
        until=time.monotonic()+3
        while time.monotonic()<until:
            if condition():return
            time.sleep(.005)
        self.fail('original local controller did not settle: '+self.gate.voice.view()['stage'])

    def start(self):
        v=self.gate.voice.view()
        self.assertTrue(self.gate.command(dict(kind='voice_capture',enabled=True,captureRevision=v['captureRevision'])))
        self.until(lambda:self.gate.voice.view()['stage']=='dictation')

    def speech(self):
        self.start()
        for i,pcm in enumerate([QUIET]*6+[LOUD]*20+[QUIET]*FOLLOW_SILENT_END):
            adc=30+.002+i*.03
            self.driver.time=adc+.03
            self.driver.feed(pcm,adc=adc)
            time.sleep(.012)
        self.until(lambda:self.h._voice_draft is not None and self.gate._released())
        self.assertEqual(self.driver.names().count('open'),1)
        self.assertEqual(self.driver.names().count('close'),1)
        self.assertTrue(self.driver.closed)
        self.assertEqual(len(self.decoded),1)
        self.assertEqual(self.gateway.calls,0)
        draft=self.h._voice_draft
        snap=self.h.snapshot()
        self.assertEqual(snap.get("voiceDraft"),draft)
        self.assertEqual(snap.get("voice",{}).get("active"),False)
        return draft

    def take(self,d):
        return self.gate.command(dict(kind='take_voice_draft',draftId=d['id']))

    def confirm(self,goal=GOAL):
        p=dict(kind='text',text=goal)
        if self.gate._taken is not None:p['voiceDraftId']=self.gate._taken['id']
        return self.gate.command(_TextSubmission(p))

    def test_original_actual_dictation_ends_before_one_local_root(self):
        self.open()
        self.assertFalse(self.confirm())
        self.assertIsNone(self.h._dsh_task)
        self.assertEqual(self.driver.names(),[])
        d=self.speech()
        self.assertNotEqual(d['text'],GOAL)  # no fabricated recognized words
        self.assertFalse(self.confirm())
        self.assertFalse(self.take(dict(id='wrong')))
        self.assertTrue(self.take(d))
        # Typed or stale page submit never inherits a real taken draft.
        self.assertFalse(self.gate.command(_TextSubmission(dict(kind="text",text=GOAL))))
        self.assertFalse(self.gate.command(_TextSubmission(dict(kind="text",text=GOAL,voiceDraftId="wrong"))))
        self.assertFalse(self.confirm('其他目标'))
        self.assertEqual(self.binds,[])
        self.assertTrue(self.confirm('DSH '+GOAL))
        task=self.h._dsh_task
        self.assertEqual(task.goal,GOAL)
        self.assertEqual(task.source,'voice')
        self.assertTrue(delegation.current(self.app,task))
        self.assertEqual(self.binds,[(self.app,task)])
        self.assertTrue(self.gate.bound(self.app,task))
        self.assertFalse(self.gate.bound(self.app,object()))
        self.assertFalse(self.gate.bound(object(),task))
        self.assertIsNone(self.h._local_reply)
        self.assertIsNone(self.h._reply_source)
        self.assertIsNone(self.gate._taken)
        self.assertFalse(self.confirm())
        self.assertFalse(self.take(d))
        self.assertFalse(self.gate.command(dict(kind='voice_capture',enabled=True,captureRevision=self.gate.voice.view()['captureRevision'])))
        self.assertEqual(self.gateway.calls,0)
        self.h._dsh_stop_locked(task)  # original local task withdrawal
        self.assertFalse(self.gate.bound(self.app,task))

    def test_wrong_take_muted_or_expired_never_starts_root(self):
        self.open()
        d=self.speech()
        self.assertTrue(self.take(d))
        self.gate.cancel()
        self.assertFalse(self.confirm())
        self.assertIsNone(self.h._dsh_task)
        self.assertEqual(self.binds,[])
        self.assertEqual(self.gateway.calls,0)

    def test_expired_draft_cannot_create_local_root(self):
        self.open()
        d=self.speech()
        self.assertTrue(self.take(d))
        self.gate._review_deadline=time.monotonic()-1
        self.assertFalse(self.confirm())
        self.assertEqual(self.binds,[])
        self.assertIsNone(self.h._dsh_task)

    def test_unconfirmed_mic_release_never_publishes_or_reopens(self):
        self.open()
        self.driver.fail_close=True
        self.start()
        for i,pcm in enumerate([QUIET]*6+[LOUD]*20+[QUIET]*FOLLOW_SILENT_END):
            adc=30+.002+i*.03
            self.driver.time=adc+.03
            self.driver.feed(pcm,adc=adc)
            time.sleep(.012)
        self.until(lambda:self.gate.voice.view()['stage']=='dictation_release_unknown')
        self.assertIsNone(self.h._voice_draft)
        self.assertEqual(self.decoded,[])
        self.assertFalse(self.confirm())
        self.assertEqual(self.binds,[])
        self.assertFalse(self.gate.command(dict(kind='voice_capture',enabled=True,captureRevision=self.gate.voice.view()['captureRevision'])))
        self.assertEqual(self.driver.names().count('open'),1)

    def test_failed_local_batch_binding_never_allows_retry(self):
        self.open(bind_ok=False)
        d=self.speech()
        self.assertTrue(self.take(d))
        self.assertFalse(self.confirm())
        task=self.h._dsh_task
        self.assertFalse(self.gate.bound(self.app,task))
        self.assertFalse(self.confirm())
        self.assertEqual(len(self.binds),1)
        self.assertEqual(self.gateway.calls,0)


if __name__=="__main__":unittest.main()
