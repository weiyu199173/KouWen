"""Private launcher protocol tests only; no display, microphone, key or API."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

from desktop.voice.dictation_diagnostics import DictationDiagnostics
from desktop.qa.real_visual_batch_launcher import (
    ChildMessages,NativeMutePipe,process_environment,safe_result,send_status,stage_of,result_text,DIAG_BOOLS)


class PrivateLauncherTest(unittest.TestCase):
    def test_only_native_mute_and_eof_signal_in_private_pipe(self):
        r,w=os.pipe()
        try:
            proxy=NativeMutePipe(w)
            self.assertIsNotNone(proxy.voice)
            proxy.mute_voice();self.assertEqual(os.read(r,1),b'M')
            proxy.close();self.assertEqual(os.read(r,1),b'')
            proxy.mute_voice()
        finally:os.close(r)

    def test_child_environment_excludes_user_desktop_provider_and_secret(self):
        with TemporaryDirectory() as folder, patch.dict(os.environ,dict(
            DISPLAY=':999',XAUTHORITY='/bad',DEEPSEEK_API_KEY='fake-never-forward',
            DEEPSEEK_BASE_URL='https://invalid',NODE_OPTIONS='bad',LD_LIBRARY_PATH='/bad',
            HTTPS_PROXY='http://invalid',HOME='/bad',DBUS_SESSION_BUS_ADDRESS='bad')):
            home=Path(folder)
            env=process_environment(home)
            self.assertEqual(env['HOME'],str(home))
            self.assertEqual(env['TMPDIR'],str(home))
            for k in ('DISPLAY','XAUTHORITY','DEEPSEEK_API_KEY','DEEPSEEK_BASE_URL','NODE_OPTIONS',
                      'LD_LIBRARY_PATH','HTTPS_PROXY','DBUS_SESSION_BUS_ADDRESS'):
                self.assertNotIn(k,env)
            self.assertEqual((home/'run').stat().st_mode&0o777,0o700)

    def test_private_status_data_free_result_never_echoes_unknown_fields(self):
        counts=dict(model_decisions=2,files_attempted=2,messages_attempted=2,files_replies=2,messages_replies=2,
            input_attempted=True,input_submitted=True,retired=True,secret='not-a-real-key')
        r,w=os.pipe()
        try:
            send_status(w,dict(kind='result',counts=counts,terminal='user_verified',voice_confirmed=True,
                voice_release_known=True,mode='rehearsal',stage='goal_confirmed',reason='rehearsal_complete',
                diagnosis={**{k:True for k in DIAG_BOOLS},'source_rate':48000,'voice_stage':'off','rejection':None,'quality':{**DictationDiagnostics().snapshot(),'raw':'never-output'},'raw':'never-output'},
                key='never-output',owned_posts=1,owned_presses=1,owned_releases=1,owned_clicks=1))
            data=ChildMessages(r).receive(time.monotonic()+.3)
            result=safe_result(data)
            self.assertNotIn('never-output',json.dumps(result))
            self.assertNotIn('not-a-real-key',json.dumps(result))
            self.assertEqual(result['counts']['messages_attempted'],2)
            data['counts']['files_attempted']=3
            self.assertIsNone(safe_result(data))
        finally:os.close(r);os.close(w)



    def test_arm_reason_pipe_whitelist_rejects_untrusted_raw_clock_and_device_value(self):
        from desktop.qa.real_visual_batch_launcher import safe_quality
        q=DictationDiagnostics().snapshot()
        q.update(source_backend="portaudio",clock_domain="portaudio_stream_adc",arm_mode="voice",
                 arm_phase="clock",arm_reason="clock_invalid",reported_rate_class="rate_44100",clock_state="zero",
                 privateActualClock=123456.789,deviceName="never-output-device")
        observed=safe_quality(q)
        self.assertEqual(observed["clock_state"],"zero")
        self.assertNotIn("never-output-device",repr(observed));self.assertNotIn("123456.789",repr(observed))
        for field in ("arm_mode","arm_reason","clock_state","reported_rate_class","source_backend","clock_domain","arm_phase"):
            self.assertIsNone(safe_quality({**q,field:"never-output-device"}))
            self.assertIsNone(safe_quality({**q,field:{"value":"secret"}}))

    def test_data_free_first_failure_and_success_stages(self):
        d={**{k:False for k in DIAG_BOOLS},'source_rate':None,'voice_stage':'off','rejection':None}
        self.assertEqual(stage_of(d),'waiting_mic')
        d.update(mic_requested=True,mic_started=True,voice_stage='dictation_starting')
        self.assertEqual(stage_of(d),'mic_starting')
        d.update(capture_opened=True,source_rate=44100,voice_stage='error')
        self.assertEqual(stage_of(d),'voice_failed')
        d.update(source_rate=48000,timed_armed=True,draft_generated=True,voice_stage='off')
        self.assertEqual(stage_of(d),'draft_ready')
        d['draft_taken']=True;self.assertEqual(stage_of(d),'draft_taken')
        d['root_confirmed']=True;self.assertEqual(stage_of(d),'goal_confirmed')
        self.assertIn('未取得完整本机诊断回执',result_text(None))


class RehearsalEntryTest(unittest.TestCase):
    def test_actual_no_key_worker_http_and_original_local_capture_gate_only(self):
        """Run the actual launcher worker entry, mocked display/PortAudio/ASR.
        No actual key, target pixels, API/receiver, mic or user device.
        """
        from contextlib import ExitStack
        from io import BytesIO
        import http.client
        import sys
        from threading import Lock,Thread
        from types import SimpleNamespace
        from desktop.qa import real_visual_batch_launcher as launcher
        from desktop.qa import private_fixture_x11,owned_xvfb_window,owned_window_readback
        from desktop.voice import mic
        from desktop.voice.local_asr import LocalASR
        from desktop.voice.test_mic import PortAudio
        from desktop.voice.controller import FOLLOW_SILENT_END
        from desktop.dsh_visual.native import Surface
        from desktop.dsh_visual import scope_relay

        driver=PortAudio()
        surface=Surface(42,240,148,1,5,7)
        class Native:
            posts=presses=releases=clicks=0
            def __enter__(self):return self
            def __exit__(self,*_):pass
            def sample(self):return owned_window_readback.Witness(surface,(0,0))
            def pixels(self):raise AssertionError('no rehearsal pixels')
            def click(self,*_):raise AssertionError('no rehearsal input')
        def validate(asr):asr._decoder=object()
        errors=[]
        with TemporaryDirectory() as rootname,ExitStack() as stack:
            root=Path(rootname);home=root/'private';home.mkdir(mode=0o700)
            sr,sw=os.pipe();rr,ww=os.pipe()
            stack.callback(os.close,sw);stack.callback(os.close,rr)
            stack.enter_context(patch.object(launcher,'private_root',return_value=root))
            stack.enter_context(patch.object(launcher,'no_core'))
            stack.enter_context(patch.object(Path,'home',return_value=home))
            stack.enter_context(patch.object(private_fixture_x11,'require_private_xvfb'))
            stack.enter_context(patch.object(owned_xvfb_window,'Window',Native))
            stack.enter_context(patch.object(sys,'stdin',SimpleNamespace(buffer=BytesIO(b'{"rehearsal":true}\n'),isatty=lambda:False)))
            stack.enter_context(patch.object(mic.Capture,'_active',Lock()))
            stack.enter_context(patch.object(mic,'importlib',SimpleNamespace(import_module=lambda _:driver)))
            stack.enter_context(patch.object(LocalASR,'validate',validate))
            stack.enter_context(patch.object(LocalASR,'decode_pcm16',return_value='合成本机听写'))
            stack.enter_context(patch.object(scope_relay.DeepSeekReceiver,'__init__',
                side_effect=AssertionError('no real receiver')))
            def work():
                try:launcher.worker(Path('/fixture'),ww,sr,rehearsal=True)
                except Exception as exc:errors.append(type(exc).__name__)
                finally:os.close(ww);os.close(sr)
            t=Thread(target=work,daemon=True)
            t.start()
            messages=ChildMessages(rr)
            try:
                ready=messages.receive(time.monotonic()+3)
                self.assertIsNotNone(ready,errors);self.assertEqual(ready['kind'],'ready')
                origin=ready['origin'];token=ready['token']
                port=int(origin.rsplit(':',1)[-1])
                def request(data=None):
                    cx=http.client.HTTPConnection('127.0.0.1',port,timeout=2)
                    try:
                        body=json.dumps(data) if data is not None else None
                        cx.request('POST' if data is not None else 'GET','/api/command' if data is not None else '/api/state',
                                   body,{'X-Xukong-Key':token,'Origin':origin,'Content-Type':'application/json'})
                        res=cx.getresponse();return res.status,json.loads(res.read())
                    finally:cx.close()
                def until(check):
                    deadline=time.monotonic()+3
                    while time.monotonic()<deadline:
                        status,state=request()
                        self.assertEqual(status,200)
                        if check(state):return state
                        time.sleep(.01)
                    self.fail('local no-Key worker did not reach expected safe stage')
                state=until(lambda s:s['localVoiceGuide']['stage']=='waiting_mic')
                self.assertEqual(driver.names(),[])
                self.assertEqual(request(dict(kind='voice_capture',enabled=True,captureRevision=state['voice']['captureRevision']))[0],200)
                until(lambda s:s['voice']['stage']=='dictation')
                for i,pcm in enumerate([bytes(960)]*6+[b"\x00\x04"*480]*20+[bytes(960)]*FOLLOW_SILENT_END):
                    adc=30+.002+i*.03;driver.time=adc+.03;driver.feed(pcm,adc=adc);time.sleep(.012)
                d=until(lambda s:s.get('voiceDraft') is not None and s['voice']['active'] is False)['voiceDraft']
                self.assertEqual(request(dict(kind='take_voice_draft',draftId=d['id']))[0],200)
                self.assertEqual(request(dict(kind='text',text=launcher.GOAL))[0],409)
                status,ack=request(dict(kind='text',text=launcher.GOAL,voiceDraftId=d['id']))
                self.assertEqual(status,200);root=ack['dshDisplay']
                self.assertEqual(request(dict(kind='dsh_preview_prepare',**root))[0],409)
                result=safe_result(messages.receive(time.monotonic()+4))
                self.assertIsNotNone(result)
                self.assertEqual(result['reason'],'rehearsal_complete')
                self.assertEqual(result['mode'],'rehearsal')
                self.assertTrue(result['voice_confirmed'] and result['voice_release_known'])
                self.assertEqual(result['diagnosis']['quality']['result'],'draft_ready')
                self.assertGreater(result['diagnosis']['quality']['valid_frames'],0)
                self.assertEqual(result['counts']['model_decisions'],0)
                self.assertEqual(result['counts']['files_attempted'],0)
                self.assertEqual(result['counts']['messages_attempted'],0)
                self.assertFalse(result['counts']['input_attempted'])
                self.assertEqual(driver.names().count('open'),1)
                self.assertEqual(driver.names().count('close'),1)
            finally:
                # Only the dedicated worker, never a user's process/device.
                try:os.write(sw,b'M')
                except OSError:pass
                t.join(5)
            self.assertFalse(t.is_alive())
            self.assertEqual(errors,[])
