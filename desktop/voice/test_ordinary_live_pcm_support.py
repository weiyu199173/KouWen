"""Owned synthetic PCM through the actual normal Capture/VAD/WAV selection.

This is not a speech recognition accuracy benchmark or real microphone.
"""
from array import array
from io import BytesIO
import math
import wave
import unittest
from desktop.assistant.official_desktop_speech import _wav
from .continuous import ContinuousSpeechSource
from .ordinary_live import OrdinaryMicLease
from .controller import voiced_pcm
from .mic import Conversion
from .test_continuous import Driver,wait


def synth(rate,amp,n,frequency=700):
    return (array('h',(round(amp*math.sin(2*math.pi*frequency*(n+i)/rate))
                       for i in range(rate*30//1000)))).tobytes()


class OrdinaryLivePCM(unittest.TestCase):
    def test_complete_low_energy_support_retained_before_and_after_loud_core(self):
        rate=44100;d=Driver(self,rate=rate,ordered=True);got=[];owner=object()
        def final(source,job,current):
            self.assertTrue(current())
            # This is the actual WAV constructor used by official ASR.
            with wave.open(BytesIO(_wav(job)),"rb") as f:
                self.assertEqual((f.getnchannels(),f.getsampwidth(),f.getframerate()),(1,2,16000))
                got.append(f.readframes(f.getnframes()))
            return object()
        lease=OrdinaryMicLease(owner,1,final,lambda:True)
        source=ContinuousSpeechSource(decode=None,ordinary_live=(lease,owner),read_mode="ordered_pcm",
            chat_only=True,diagnostics=True,on_open=lambda token,deadline:source.attend(token),
            on_onset=lambda *args:True,on_final=lambda *args:True,on_retire=lambda *args:True)
        self.addCleanup(lambda:(source.stop(),source.join(2)))
        self.assertIsNotNone(source.start(authorized=True,seconds=None))
        self.assertTrue(wait(lambda:source._scope is not None))
        # Actual VAD quiet gate and native rational-rate FIR, not synthetic
        # output frames. The quiet support is below the original RMS threshold.
        bands=[0]*34+[220,230,240,250,260,270,280,270,260,250,240,230]+[1200]*12+[250]*24+[0]*52
        step=rate*30//1000;raw=[synth(rate,a,i*step) for i,a in enumerate(bands)]
        conv=Conversion(rate);converted=[conv.convert(x) for x in raw]
        lead=converted[34:46];core=converted[46:58];tail=converted[58:82]
        self.assertTrue(all(not voiced_pcm(x) for x in (*lead,*tail)))
        self.assertTrue(all(voiced_pcm(x) for x in core))
        for x in raw:d.push(x)
        self.assertTrue(wait(lambda:len(got)==1,3))
        pcm=got[0]
        at=pcm.find(b"".join(core))
        self.assertGreaterEqual(at,0)
        with self.subTest(edge="onset"):
            self.assertTrue(b"".join(lead+core) in pcm,
                f"low-level onset support: actual {at//960} frames, required {len(lead)}")
        with self.subTest(edge="tail"):
            self.assertTrue(b"".join(core+tail) in pcm,
                f"low-level tail support: actual {(len(pcm)-at)//960-len(core)} frames, required {len(tail)}")
        self.assertLessEqual(len(pcm),666*960)
        self.assertEqual(d.device.names().count("open"),1)
        source.stop();self.assertTrue(source.join(2));self.assertTrue(source.release_known)

    def test_44100_48000_conversion_preserves_pcm_rate_and_tone(self):
        # Basic actual FIR sanity, not a claim of real mic quality.
        for rate in (16000,44100,48000):
            with self.subTest(rate=rate):
                c=Conversion(rate);step=rate*30//1000
                for f in (700,2500):
                    c.clear()
                    b=b"".join(c.convert(synth(rate,4000,j*step,f)) for j in range(8))
                    a=array('h');a.frombytes(b);a=a[480:]
                    self.assertEqual(len(a),7*480)
                    crossings=sum(a[i-1]<=0<a[i] for i in range(1,len(a)))
                    self.assertAlmostEqual(crossings/(len(a)/16000),f,delta=7)
                    rms=math.sqrt(sum(x*x for x in a)/len(a))
                    self.assertAlmostEqual(rms,4000/math.sqrt(2),delta=180)
