"""Only synthetic/public audio through original dictation and timed Capture."""
from array import array
import hashlib
import os
from pathlib import Path
from threading import Lock
import unittest
from unittest.mock import patch
import wave

from . import mic
from .controller import VoiceController,LEVEL,MIN_VOICED,FOLLOW_SILENT_END,voiced_pcm
from .dictation_diagnostics import DictationDiagnostics
from .test_dictation import Script,HEAD,TAIL,QUIET
from .local_asr import LocalASR


class ContentFree(unittest.TestCase):
    def run_case(self,frames,*,rate=16000,decoder=None,script_hook=None):
        self.enterContext(patch.object(mic.Capture,'_active',Lock()))
        script=Script(self,frames,rate=rate)
        if script_hook is not None:script_hook(script)
        diag=DictationDiagnostics()
        out=[];calls=[]
        def decode(pcm):
            self.assertTrue(script.device.closed)
            calls.append(len(pcm))
            return decoder(pcm) if decoder else '仅测试草稿'
        def forbidden(_):raise AssertionError('not ambient listening')
        def deliver(text,permit):
            return permit() and (out.append(text) or True)
        c=VoiceController(forbidden,decode,None,None,clock=script.clock,
                          start_dictation_capture=script.start,deliver_dictation=deliver,
                          dictation_diagnostics=diag)
        self.assertEqual(diag.snapshot()['phase'],'idle')
        self.assertEqual(script.device.names(),[])
        self.assertTrue(c.start_dictation())
        c._thread.join(4)
        self.assertFalse(c._thread.is_alive())
        data=diag.snapshot()
        self.assertEqual(data['phase'],'done')
        self.assertNotIn('仅测试草稿',repr(data))
        self.assertNotIn('pcm',data)
        self.assertNotIn('frames',data)  # counts only, no trace
        self.assertFalse(any(isinstance(v,(bytes,list,dict)) for v in data.values()))
        return data,out,calls,script

    def test_short_sentence_and_terminal_silence_original_acceptance(self):
        data,out,calls,script=self.run_case([QUIET]*6+[HEAD]*12+[TAIL]*10+[QUIET]*FOLLOW_SILENT_END)
        self.assertEqual(data['result'],'draft_ready')
        self.assertEqual(out,['仅测试草稿'])
        self.assertEqual(len(calls),1)
        self.assertEqual(data['configured_rate'],16000)
        self.assertEqual(data['timed_rate'],16000)
        self.assertEqual(data['voiced_frames'],22)
        self.assertGreaterEqual(data['final_consecutive_quiet'],FOLLOW_SILENT_END)
        self.assertTrue(data['release_known'])
        self.assertEqual(script.device.names().count('close'),1)

    def test_very_low_level_no_onset_not_a_hardware_diagnosis(self):
        quiet=(200).to_bytes(2,'little',signed=True)*480
        self.assertFalse(voiced_pcm(quiet))
        data,out,calls,_=self.run_case([quiet]*160)
        self.assertEqual(data['result'],'no_onset')
        self.assertEqual(data['signal'],'below_voice_gate')
        self.assertEqual((data['rms_min'],data['rms_max'],data['voiced_frames']),(200,200,0))
        self.assertEqual(out,[]);self.assertEqual(calls,[])

    def test_brief_above_gate_cannot_become_a_complete_sentence(self):
        data,out,calls,_=self.run_case([QUIET]*6+[HEAD]*2+[QUIET]*160)
        self.assertEqual(data['result'],'no_onset')
        self.assertEqual(data['signal'],'brief_above_gate')
        self.assertEqual(data['voiced_frames'],2)
        self.assertEqual(out,[]);self.assertEqual(calls,[])

    def test_sustained_near_constant_high_input_keeps_original_limit(self):
        # Objective amplitude observation, not a claim whether signal is noise,
        # speech, feedback, or a microphone fault.
        data,out,calls,_=self.run_case([HEAD]*270)
        self.assertEqual(data['result'],'utterance_limit')
        self.assertEqual(data['signal'],'above_gate_without_pause')
        self.assertTrue(data['low_variation'])
        self.assertEqual(data['max_consecutive_quiet'],0)
        self.assertEqual(data['voiced_frames'],data['valid_frames'])
        self.assertEqual(out,[]);self.assertEqual(calls,[])

    def test_clipping_and_dc_counts_only_never_pcm_trace(self):
        diag=DictationDiagnostics();diag.begin(level=LEVEL,min_voiced=MIN_VOICED,tail_frames=FOLLOW_SILENT_END)
        p=(-32768).to_bytes(2,'little',signed=True)*480
        for _ in range(12):diag.observe(p)
        diag.finish('deadline',release_known=True)
        data=diag.snapshot()
        self.assertEqual(data['peak'],32768)
        self.assertEqual(data['rms'],32768)
        self.assertEqual(data['clipped_samples'],12*480)
        self.assertEqual(data['clipping_ppm'],1000000)
        self.assertEqual(data['mean_abs_block_dc'],32768)
        self.assertTrue(data['low_variation'])
        self.assertEqual(data['signal'],'above_gate_without_pause')
        self.assertFalse(any(isinstance(v,(bytes,list,dict)) for v in data.values()))
        diag.observe(QUIET)
        self.assertEqual(data,diag.snapshot())

    def test_96000_arm_refusal_distinct_from_recognition_failure(self):
        data,out,calls,script=self.run_case([HEAD]*20+[QUIET]*FOLLOW_SILENT_END,rate=96000)
        self.assertEqual(data['result'],'timed_arm_rejected')
        self.assertEqual(data['configured_rate'],96000)
        self.assertIsNone(data['timed_rate'])
        self.assertEqual(data['valid_frames'],0)
        self.assertEqual(data['signal'],'no_valid_pcm')
        self.assertTrue(data['release_known'])
        self.assertEqual(script.device.names().count('open'),1)
        self.assertEqual(out,[]);self.assertEqual(calls,[])

    def test_44100_native_declared_timed_and_actual_draft(self):
        data,out,calls,script=self.run_case([HEAD]*20+[QUIET]*FOLLOW_SILENT_END,rate=44100)
        self.assertEqual(data['result'],'draft_ready')
        self.assertEqual((data['configured_rate'],data['timed_rate']),(44100,44100))
        self.assertGreater(data['valid_frames'],0)
        self.assertTrue(data['release_known'])
        self.assertEqual(script.device.names().count('open'),1)
        self.assertEqual(script.device.names().count('close'),1)
        self.assertEqual(len(out),1);self.assertEqual(len(calls),1)

    def test_adc_missing_still_rejects_and_never_describes_audio(self):
        def inject(s):
            s.before_read=lambda i:s.push(HEAD,None) if i==1 else None
        data,out,calls,_=self.run_case([HEAD]*20,script_hook=inject)
        self.assertEqual(data['result'],'timed_frame_rejected')
        self.assertEqual(data['timed_rate'],16000)
        self.assertEqual(data['valid_frames'],0)
        self.assertTrue(data['release_known'])
        self.assertEqual(out,[]);self.assertEqual(calls,[])

    def test_empty_local_asr_distinct_and_release_receipt_still_required(self):
        data,out,calls,_=self.run_case([HEAD]*20+[QUIET]*FOLLOW_SILENT_END,decoder=lambda p:'')
        self.assertEqual(data['result'],'asr_empty')
        self.assertTrue(data['release_known'])
        self.assertEqual(len(calls),1)
        self.assertEqual(out,[])

    @unittest.skipUnless(os.environ.get('XK_POINT_ASR_MODEL'),'fixed public local ASR assets optional')
    def test_actual_locked_public_sample_still_yields_original_complete_draft(self):
        model=Path(os.environ['XK_POINT_ASR_MODEL']);p=model/'test_wavs'/'0.wav'
        self.assertEqual(p.stat().st_size,179646)
        self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(),'668bf8df51a10027b84d5d8816a1ce11ae93545538dc05cfe2aa6811d399c250')
        with wave.open(str(p)) as f:
            self.assertEqual((f.getframerate(),f.getnchannels(),f.getsampwidth()),(16000,1,2))
            raw=f.readframes(f.getnframes())
        frames=[raw[i:i+960].ljust(960,b'\0') for i in range(0,len(raw),960)]+[QUIET]*(FOLLOW_SILENT_END+6)
        asr=LocalASR(model);asr.validate()
        data,out,calls,_=self.run_case(frames,decoder=asr.decode_pcm16)
        self.assertEqual(data['result'],'draft_ready')
        self.assertEqual(len(calls),1)
        self.assertEqual(len(out),1);self.assertTrue(out[0])
        self.assertNotIn(out[0],repr(data))
        self.assertTrue(data['release_known'])


if __name__=='__main__':unittest.main()
