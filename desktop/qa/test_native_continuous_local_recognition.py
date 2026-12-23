"""Actual local preview factory, original Host, source and pinned public ASR.
Synthesized driver callbacks only. No desktop, real mic, key, model or input.
"""
from array import array
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
from http.client import HTTPConnection
import json
from threading import Thread
from unittest.mock import patch
import os
import sqlite3
import sys
import time
import unittest
import wave

from desktop.assistant import Assistant
from desktop.assistant.continuous_voice import ContinuousFixtureSession
from desktop.host import Host,make_server
from desktop.qa.native_continuous_local_recognition import prepare_local_session
from desktop.voice.continuous import OrderedSpeechMark
from desktop.voice.controller import FOLLOW_SILENT_END
from desktop.voice.local_asr import LocalASR
from desktop.voice.local_kws import LocalKWS
from desktop.voice.kws_policy import AcousticWake
from desktop.voice.mic import SequenceScope
from desktop.voice.test_continuous import Driver


@unittest.skipUnless(os.environ.get('XK_POINT_ASR_MODEL'),'fixed public local model optional')
class Preview(unittest.TestCase):
    def test_real_direct_preview_one_mic_gesture_two_public_finals_no_adc_or_model(self):
        model=Path(os.environ['XK_POINT_ASR_MODEL'])
        sample=model/'test_wavs'/'0.wav'
        self.assertEqual(hashlib.sha256(sample.read_bytes()).hexdigest(),
            '668bf8df51a10027b84d5d8816a1ce11ae93545538dc05cfe2aa6811d399c250')
        with wave.open(str(sample)) as f:
            self.assertEqual((f.getframerate(),f.getnchannels(),f.getsampwidth()),(16000,1,2))
            raw=f.readframes(f.getnframes())
        original=array('h');original.frombytes(raw)
        if sys.byteorder!='little':original.byteswap()
        native=array('h')
        for i in range(len(original)*44100//16000):
            j,r=divmod(i*16000,44100)
            native.append(round((original[j]*(44100-r)+original[min(j+1,len(original)-1)]*r)/44100))
        pcm=native.tobytes();step=1323*2
        asr=LocalASR(model);asr.validate();expected=asr.decode_pcm16(raw)
        self.assertTrue(expected)
        driver=Driver(self,rate=44100,ordered=True);driver.device.time=0
        profile=Path(self.enterContext(TemporaryDirectory()))/'fictional.sqlite3'
        core=Host(Assistant(profile));self.addCleanup(core.begin_shutdown)
        session,source=prepare_local_session(core,asr,direct_local_listen=True)
        server=self.enterContext(make_server(core))
        http=Thread(target=server.serve_forever,args=(.01,),daemon=True);http.start()
        self.addCleanup(lambda:(server.shutdown(),http.join(2)))
        def request(kind=None,**fields):
            conn=HTTPConnection('127.0.0.1',server.server_port,timeout=2)
            try:
                body=None if kind is None else json.dumps(dict(kind=kind,**fields))
                conn.request('GET' if kind is None else 'POST','/api/state' if kind is None else '/api/command',body,
                    {'Origin':server.origin,'X-Xukong-Key':server.token,'Content-Type':'application/json'})
                res=conn.getresponse();return res.status,json.loads(res.read())
            finally:conn.close()
        self.addCleanup(lambda:(session.withdraw(),session.join(3),source.join(3)))
        def state():
            status,row=request();self.assertEqual(status,200);return row['continuousVoice']
        def await_state(fn,seconds=5):
            end=time.monotonic()+seconds
            while time.monotonic()<end:
                if fn(state()):return
                driver.push(bytes(step),missing=True);time.sleep(.02)
            self.fail('actual local ordered recognition failed to settle: '+state()['status'])
        self.assertEqual(driver.device.names(),[])
        self.assertFalse(state()['listening'])
        self.assertIsNone(core.dsh)
        self.assertFalse(core._pet_preview.enabled)
        self.assertEqual(request('voice_capture',enabled=True,captureRevision=1)[0],200)
        # No second orb/wake command at all. Still require a real quiet
        # boundary before this already authorized local test listens.
        end=time.monotonic()+3
        while not state()['awake'] and time.monotonic()<end:time.sleep(.01)
        self.assertTrue(state()['sourceOpened'])
        self.assertTrue(state()['directLocalListen'])
        self.assertTrue(state()['awake'])
        self.assertTrue(state()['localDiagnostic']['gatePending'])
        self.assertEqual(state()['localDiagnostic']['attentionAccepted'],1)
        for _ in range(12):driver.push(driver.frame(2500),missing=True)
        until=time.monotonic()+3
        while driver.index<driver.scheduled and time.monotonic()<until:time.sleep(.01)
        self.assertEqual(state()['localFinals'],0)
        self.assertTrue(state()['localDiagnostic']['gatePending'])
        self.assertGreater(state()['localDiagnostic']['voicedFrames'],0)
        self.assertEqual(state()['localDiagnostic']['onsets'],0)
        self.assertIsNone(state()['transcript'])
        await_state(lambda s:not s['localDiagnostic']['gatePending'])
        self.assertGreaterEqual(state()['localDiagnostic']['maxConsecutiveQuiet'],FOLLOW_SILENT_END)
        self.assertEqual(state()['localDiagnostic']['quietGatePasses'],1)
        rev=core.snapshot()['voice']['captureRevision']
        self.assertEqual(request('voice_attention',captureRevision=rev)[0],409)
        # The trusted actual source boundary, not just an opaque token,
        # must own every ordered mark.
        alien=OrderedSpeechMark(SequenceScope(object(),0,44100),999)
        self.assertFalse(session.on_onset(source._token,999,alien))
        self.assertFalse(session.on_onset(source._token,999,30.5)) # numeric seconds not ordered evidence
        for n in (1,2):
            for i in range(0,len(pcm),step):driver.push(pcm[i:i+step].ljust(step,b"\0"),missing=True)
            for _ in range(FOLLOW_SILENT_END+8):driver.push(bytes(step),missing=True)
            await_state(lambda s:s['localFinals']==n and s['transcript']==expected,8)
        await_state(lambda s:s['localDiagnostic']['decodeAccepted']==2)
        diagnostic=state()['localDiagnostic']
        self.assertGreater(diagnostic['validFrames'],0)
        self.assertGreater(diagnostic['voicedFrames'],0)
        self.assertGreater(diagnostic['quietFrames'],0)
        self.assertEqual(diagnostic['onsets'],2)
        self.assertEqual(diagnostic['segments'],2)
        self.assertEqual(diagnostic['decodeStarted'],2)
        self.assertEqual(diagnostic['decodeAccepted'],2)
        self.assertEqual(diagnostic['validFrames'],diagnostic['voicedFrames']+diagnostic['quietFrames'])
        self.assertNotIn(expected,json.dumps(diagnostic,ensure_ascii=False))
        self.assertFalse(state()['controlAuthorized'])
        self.assertEqual(state()['evidence'],'ordered_pcm')
        for kind,fields in [('text',{'text':'DSH 不能发给模型'}),
              ('read_withdrawn_history',{'replyId':'a'*32}),('snooze_reminder',{'reminderId':1,'displayedAt':1}),
              ('dsh_scope_prepare',{'taskId':'a'*32,'revision':1,'offerId':'b'*32,'mode':'input'}),
              ('dsh_preview_prepare',{'taskId':'a'*32,'revision':1}),('dsh_stop',{'taskId':'a'*32,'revision':1}),
              ('external_confirm',{'requestId':'a'*32})]:
            self.assertEqual(request(kind,**fields)[0],409,kind)
        self.assertFalse(core.command(dict(kind='text',text='DSH 不能发给模型')))
        self.assertIsNone(core._dsh_task)
        self.assertIsNone(core._local_reply)
        self.assertIsNone(core._pet_preview.command(core,dict(kind='dsh_preview_prepare',taskId='a'*32,revision=1)))
        with sqlite3.connect(profile) as db:
            self.assertNotIn(expected,'\n'.join(db.iterdump()))
        self.assertFalse(driver.device.closed);self.assertEqual(driver.device.names().count('open'),1)
        self.assertEqual(request('voice_capture',enabled=False,captureRevision=core.snapshot()['voice']['captureRevision'])[0],200)
        self.assertTrue(session.shutdown_confirmed(3));self.assertTrue(source.release_known)
        self.assertFalse(state()['listening']);self.assertIsNone(state()['transcript'])
        self.assertEqual(state()['localFinals'],2);self.assertEqual(driver.device.names().count('close'),1)
        self.assertFalse(session.on_final(source._token,999,alien,alien,'late'))
        self.assertFalse(core.command(dict(kind='voice_capture',enabled=True,captureRevision=core.snapshot()['voice']['captureRevision'])))

    @unittest.skipUnless(os.environ.get('XK_LOCAL_KWS_MODEL'),'fixed local KWS assets optional')
    def test_bare_wake_idle_bare_wake_one_capture_no_manual_attention(self):
        # This is a *timing* fixture with explicit fake acoustic/ASR verdicts,
        # not a KWS accuracy test. Real pinned model resource validation, real
        # original Capture and original authenticated local Host are exercised.
        driver=Driver(self,rate=44100,ordered=True);driver.device.time=0
        profile=Path(self.enterContext(TemporaryDirectory()))/'wake.sqlite3'
        core=Host(Assistant(profile));self.addCleanup(core.begin_shutdown)
        asr=LocalASR(Path(os.environ['XK_POINT_ASR_MODEL']))
        kws=LocalKWS(Path(os.environ['XK_LOCAL_KWS_MODEL']))
        self.enterContext(patch.object(LocalKWS,'find_pcm16',return_value=AcousticWake('你好叩问',.1,.6,1.0)))
        self.enterContext(patch.object(LocalASR,'decode_pcm16',side_effect=['你好口问，打开虚构测试应用','你好口问，打开虚构应用','你好口问，打开虚构应用']))
        session,src=prepare_local_session(core,asr,kws)
        self.addCleanup(lambda:(session.withdraw(),session.join(3),src.join(3)))
        self.assertEqual(driver.device.names(),[])
        self.assertTrue(core.command(dict(kind='voice_capture',enabled=True,captureRevision=1)))
        def wait(fn,seconds=8):
            end=time.monotonic()+seconds
            while time.monotonic()<end:
                if fn():return
                driver.push(driver.frame(0),missing=True);time.sleep(.025)
            self.fail(str(session.view()['status']))
        wait(lambda:session.view()['sourceOpened'] and not src.diagnostic_view()['gatePending'])
        self.assertFalse(session.view()['awake'])
        self.assertGreater(session.view()['remainingSeconds'],75)
        scope=src._scope;token=src._token
        for _ in range(10):driver.push(driver.frame(2800),missing=True)
        wait(lambda:src.diagnostic_view()['incompleteCount']>=1)
        self.assertEqual(src.diagnostic_view()['incompleteReason'],'no_wake')
        self.assertFalse(session.view()['awake']);self.assertEqual(session.view()['acousticWakes'],0)
        for _ in range(10):driver.push(driver.frame(2800),missing=True)
        wait(lambda:session.view()['acousticWakes']==1)
        self.assertTrue(session.view()['awake'])
        old=session._turn
        wait(lambda:session.view()['idleReturns']==1)
        self.assertFalse(session.view()['awake']);self.assertTrue(session.view()['listening'])
        self.assertIsNone(session.view()['transcript'])
        self.assertFalse(src.current(token,old.ordinal));self.assertTrue(src.current(token))
        self.assertIs(src._scope,scope)
        for _ in range(10):driver.push(driver.frame(2800),missing=True)
        wait(lambda:session.view()['acousticWakes']==2)
        self.assertTrue(session.view()['awake']);self.assertEqual(session.view()['localFinals'],0)
        self.assertEqual(session.view()['acousticFollowups'],2)
        self.assertEqual(session.view()['targetWakes'],2);self.assertEqual(session.view()['targetIdleReturns'],1)
        self.assertEqual(src.diagnostic_view()['attentionAccepted'],0)
        self.assertIsNone(core._dsh_task);self.assertIsNone(core.dsh)
        self.assertEqual(driver.device.names().count('open'),1)
        self.assertTrue(core.command(dict(kind='voice_capture',enabled=False,captureRevision=session.capture_view()['captureRevision'])))
        self.assertTrue(session.shutdown_confirmed(3));self.assertTrue(src.release_known)
        self.assertEqual(driver.device.names().count('close'),1)

    @unittest.skipUnless(os.environ.get('XK_LOCAL_KWS_MODEL') and os.environ.get('XK_LOCAL_KWS_PCM'),
                         'fixed public-model synthesized wake fixture optional')
    def test_actual_pinned_local_kws_and_asr_two_target_wakes_same_source(self):
        # A fixed sample generated by a public local TTS model, not anyone's
        # voice. Both KWS and ASR are the actual pinned offline engines.
        raw=Path(os.environ['XK_LOCAL_KWS_PCM']).read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),
                         'e81712bb3bc526677561049eea6a04a939a3d41de22811763919b1ace80bd42d')
        self.assertEqual(len(raw),51404)
        original=array('h');original.frombytes(raw)
        if sys.byteorder!='little':original.byteswap()
        native=array('h')
        for i in range(len(original)*44100//16000):
            j,r=divmod(i*16000,44100)
            native.append(round((original[j]*(44100-r)+original[min(j+1,len(original)-1)]*r)/44100))
        pcm=native.tobytes();step=1323*2
        driver=Driver(self,rate=44100,ordered=True);driver.device.time=0
        core=Host(Assistant(Path(self.enterContext(TemporaryDirectory()))/'actual-local-wake.sqlite3'))
        self.addCleanup(core.begin_shutdown)
        session,src=prepare_local_session(core,LocalASR(Path(os.environ['XK_POINT_ASR_MODEL'])),
                                          LocalKWS(Path(os.environ['XK_LOCAL_KWS_MODEL'])))
        self.addCleanup(lambda:(session.withdraw(),session.join(3),src.join(3)))
        self.assertTrue(core.command(dict(kind='voice_capture',enabled=True,captureRevision=1)))
        def wait(fn,seconds=10):
            end=time.monotonic()+seconds
            while time.monotonic()<end:
                if fn():return
                driver.push(bytes(step),missing=True);time.sleep(.03)
            self.fail('content-free evidence: '+str(src.diagnostic_view()))
        wait(lambda:session.view()['sourceOpened'] and not src.diagnostic_view()['gatePending'])
        token,scope,deadline=src._token,src._scope,src._deadline
        for n in (1,2):
            for i in range(0,len(pcm),step):driver.push(pcm[i:i+step].ljust(step,b"\0"),missing=True)
            wait(lambda:session.view()['targetWakes']==n)
            self.assertTrue(session.view()['awake'])
            self.assertEqual(session.view()['localFinals'],0)
            if n==1:
                wait(lambda:session.view()['targetIdleReturns']==1)
                self.assertFalse(session.view()['awake']);self.assertTrue(src.current(token))
                self.assertIs(src._scope,scope);self.assertEqual(src._deadline,deadline)
        self.assertEqual(session.view()['acousticFollowups'],2)
        self.assertEqual(src._deadline,deadline)
        self.assertEqual(src.diagnostic_view()['attentionAccepted'],0)
        self.assertTrue(src.current(token))
        self.assertIsNone(core.dsh);self.assertIsNone(core._dsh_task)
        self.assertEqual(driver.device.names().count('open'),1)
        self.assertTrue(core.command(dict(kind='voice_capture',enabled=False,captureRevision=session.capture_view()['captureRevision'])))
        self.assertTrue(session.shutdown_confirmed(3));self.assertTrue(src.release_known)
        self.assertEqual(driver.device.names().count('close'),1)

    def test_ordered_cannot_be_control_or_bind_arbitrary_scope(self):
        core=Host(Assistant(Path(self.enterContext(TemporaryDirectory()))/'fictional.sqlite3'))
        with self.assertRaises(ValueError):
            ContinuousFixtureSession(core,mode='control',authorized=True,decide=None,allows=lambda *_:True,
                source_current=lambda *_:True,start_source=lambda *_:True,evidence='ordered_pcm',
                ordered_scope_current=lambda *_:True,local_only=True)
        self.assertIsNone(core._continuous_voice)
        core.begin_shutdown()
