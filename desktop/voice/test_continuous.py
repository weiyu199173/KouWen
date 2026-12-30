"""Original Capture and timed FIR, scripted PortAudio only. No real devices/API."""
from array import array
import hashlib
import os
from pathlib import Path
import queue
import sys
import threading
import time
import unittest
from unittest.mock import patch
import wave

from . import mic
from .continuous import ContinuousSpeechSource,OrderedSpeechMark
from .controller import FOLLOW_SILENT_END
from .kws_policy import AcousticWake
from .test_mic import PortAudio


class Driver:
    def __init__(self, case, rate=16000, ordered=False):
        self.device=PortAudio(rate)
        self.q=queue.Queue()
        self.index=0
        self.native_frames=rate*30//1000
        self.opened=threading.Event()
        self.case=case
        method="read_sequence" if ordered else "read_timed"
        real=getattr(mic.Capture,method)
        def read(capture,scope,timeout=.2):
            try:raw,adc=self.q.get(timeout=.01)
            except queue.Empty:return real(capture,scope,timeout=0)
            self.device.feed(raw,adc=adc)
            self.index+=1
            return real(capture,scope,timeout=0)
        case.enterContext(patch.object(mic.importlib,"import_module",return_value=self.device))
        case.enterContext(patch.object(mic.Capture,method,read))
        self.scheduled=0

    def push(self,raw,*,gap=0,missing=False):
        self.scheduled+=1
        adc=30.012+(self.scheduled-1)*.03+gap
        self.q.put((raw,None if missing else adc))

    def frame(self,value):
        return (array("h",[value])*self.native_frames).tobytes()

    def utterance(self,value=2500,voiced=6,quiet=FOLLOW_SILENT_END):
        for _ in range(voiced):self.push(self.frame(value))
        for _ in range(quiet):self.push(self.frame(0))


def wait(predicate, seconds=2):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        if predicate():return True
        time.sleep(.005)
    return bool(predicate())


class VoiceSource(unittest.TestCase):
    def make(self,rate=16000,decode=None,kws=None,**overrides):
        driver=Driver(self,rate,ordered=overrides.get("read_mode")=="ordered_pcm")
        events=[]
        def mark(kind):
            return lambda *args: events.append((kind,*args)) or True
        source=ContinuousSpeechSource(decode=decode or (lambda pcm:"可核对的一句"),
            on_open=overrides.pop("on_open",mark("open")),on_onset=overrides.pop("on_onset",mark("onset")),
            on_final=overrides.pop("on_final",mark("final")),on_retire=overrides.pop("on_retire",mark("retire")),
            on_incomplete=overrides.pop("on_incomplete",mark("incomplete")),
            detect_wake=kws,on_wake=mark("wake") if kws is not None else None,**overrides)
        self.addCleanup(lambda:(source.stop(),source.join(3)))
        return driver,source,events

    def start(self,source,events):
        token=source.start(authorized=True)
        self.assertIsNotNone(token)
        self.assertTrue(wait(lambda:any(e[0]=="open" for e in events)))
        self.assertTrue(source.current(token))
        return token

    def test_no_default_open_and_click_only_continuous_two_finals(self):
        calls=[]
        d,s,e=self.make(decode=lambda pcm:calls.append(len(pcm)) or "原完整文字")
        for no in (False,1,None):self.assertIsNone(s.start(authorized=no))
        self.assertEqual(d.device.names(),[])
        token=self.start(s,e)
        d.utterance()
        self.assertTrue(wait(lambda:any(x[0]=="incomplete" for x in e)))
        self.assertEqual(calls,[]) # no configured acoustic hit; no raw standby transcript
        self.assertTrue(s.attend(token))
        self.assertIsNone(s.start(authorized=True))
        d.utterance()
        self.assertTrue(wait(lambda:len([x for x in e if x[0]=="final"])==1))
        d.utterance(3600)
        self.assertTrue(wait(lambda:len([x for x in e if x[0]=="final"])==2))
        finals=[x for x in e if x[0]=="final"]
        self.assertEqual([x[2] for x in finals],[2,3])
        self.assertTrue(all(x[1] is token and x[-1]=="原完整文字" for x in finals))
        self.assertLess(finals[0][4],finals[1][3])
        self.assertFalse(s.current(token,2));self.assertTrue(s.current(token,3))
        self.assertTrue(s.standby(token));self.assertTrue(s.current(token))
        self.assertFalse(s.current(token,3));self.assertFalse(d.device.closed)
        d.utterance()
        self.assertTrue(wait(lambda:len([x for x in e if x[0]=="incomplete"])==2))
        self.assertEqual(len(calls),2)
        s.stop();self.assertTrue(s.join(1));self.assertTrue(s.release_known)
        self.assertEqual((d.device.names().count("open"),d.device.names().count("close")),(1,1))
        self.assertFalse(s.current(token));self.assertFalse(s.attend(token))

    def test_acoustic_followup_still_rejected_by_strict_control_source(self):
        d,s,e=self.make(decode=lambda pcm:"你好口问，打开虚构应用",
                        kws=lambda pcm:AcousticWake("你好叩问",.1,.6,1.0))
        token=self.start(s,e)
        d.utterance()
        self.assertTrue(wait(lambda:any(x[0]=="incomplete" for x in e)))
        self.assertEqual([x[-1] for x in e if x[0]=="incomplete"],["no_wake"])
        self.assertFalse(any(x[0] in ("wake","final") for x in e))
        self.assertTrue(s.current(token));s.stop()
        self.assertTrue(s.join(1))

    def test_wake_agreement_same_sentence_tail_then_natural_followup(self):
        texts=iter(["不要说你好叩问","你好，叩问，帮我写标题","继续缩短一点","叩问，帮我"])
        seen=[]
        hit=AcousticWake("你好叩问",.14,.75,.93)
        d,s,e=self.make(decode=lambda p:seen.append(True) or next(texts),
                        kws=lambda p:hit if len(seen)<3 else AcousticWake("叩问帮我",.14,.75,.93))
        token=self.start(s,e)
        d.utterance()
        self.assertTrue(wait(lambda:len([x for x in e if x[0]=="incomplete"])==1))
        self.assertFalse(any(x[0] in ("wake","final") for x in e))
        d.utterance()
        self.assertTrue(wait(lambda:len([x for x in e if x[0]=="wake"])==1))
        w=[x for x in e if x[0]=="wake"][0]
        self.assertEqual((w[2],w[-1].source,w[-1].command),(2,"agreement","帮我写标题"))
        self.assertFalse(any(x[0]=="final" for x in e))
        d.utterance()
        self.assertTrue(wait(lambda:len([x for x in e if x[0]=="final"])==1))
        self.assertEqual([x for x in e if x[0]=="final"][0][-1],"继续缩短一点")
        self.assertTrue(s.standby(token))
        d.utterance()
        self.assertTrue(wait(lambda:len([x for x in e if x[0]=="wake"])==2))
        self.assertIsNone([x for x in e if x[0]=="wake"][-1][-1].command)
        self.assertEqual(d.device.names().count("open"),1)
        self.assertFalse(d.device.closed)

    def test_new_onset_invalidates_slow_old_final_without_blocking_reader(self):
        started,release=threading.Event(),threading.Event()
        calls=[]
        def decode(pcm):
            calls.append(pcm[0:2])
            if len(calls)==1:
                started.set();release.wait(2)
            return "旧文字" if len(calls)==1 else "新文字"
        d,s,e=self.make(rate=44100,decode=decode)
        token=self.start(s,e);self.assertTrue(s.attend(token))
        d.utterance()
        self.assertTrue(started.wait(1));self.assertTrue(s.current(token,1))
        # Actual reader consumes all native frames while decode waits.
        d.utterance(3500,quiet=FOLLOW_SILENT_END+3)  # actual FIR tail may retain voiced energy
        self.assertTrue(wait(lambda:d.index==d.scheduled))
        self.assertTrue(wait(lambda:s.current(token,2)))
        self.assertFalse(s.current(token,1))
        release.set()
        self.assertTrue(wait(lambda:any(x[0]=="final" for x in e)))
        self.assertEqual([(x[2],x[-1]) for x in e if x[0]=="final"],[(2,"新文字")])
        self.assertFalse(d.device.closed)

    def test_bounded_decoder_overload_explicitly_retires_instead_of_overwrite(self):
        started,release=threading.Event(),threading.Event()
        def decode(pcm):
            started.set();release.wait(2);return "迟到"
        d,s,e=self.make(decode=decode)
        token=self.start(s,e);self.assertTrue(s.attend(token))
        d.utterance();self.assertTrue(started.wait(1))
        d.utterance();self.assertTrue(wait(lambda:d.index==d.scheduled))
        d.utterance();self.assertTrue(wait(lambda:s.reason=="decoder_backlog"))
        release.set()
        self.assertTrue(s.join(2));self.assertTrue(s.release_known)
        self.assertFalse(s.current(token));self.assertFalse(any(x[0]=="final" for x in e))
        self.assertEqual([x[-1] for x in e if x[0]=="retire"],["decoder_backlog"])

    def test_no_fake_endpoints_or_prefix_on_short_long_and_missing_audio(self):
        d,s,e=self.make()
        token=self.start(s,e);self.assertTrue(s.attend(token))
        d.utterance(voiced=2);self.assertTrue(wait(lambda:any(x[-1]=="short" for x in e)))
        d.utterance(voiced=251);self.assertTrue(wait(lambda:any(x[-1]=="too_long" for x in e)))
        d.utterance(voiced=6,quiet=19);self.assertTrue(wait(lambda:d.index==d.scheduled))
        self.assertFalse(any(x[0]=="final" for x in e))
        # Actual quiet blocks, unlike elapsed wall time, complete the sentence.
        for _ in range(11):d.push(d.frame(0))
        self.assertTrue(wait(lambda:len([x for x in e if x[0]=="final"])==1))
        d.push(d.frame(2500),missing=True)
        self.assertTrue(wait(lambda:s.reason=="capture_failed"))
        self.assertTrue(s.join(1));self.assertFalse(s.current(token))

    def test_withdrawal_while_decoder_active_does_not_wait_or_adopt_late_final(self):
        started,release=threading.Event(),threading.Event()
        d,s,e=self.make(decode=lambda pcm:(started.set(),release.wait(2),"迟到文字")[-1])
        token=self.start(s,e);self.assertTrue(s.attend(token))
        d.utterance();self.assertTrue(started.wait(1))
        self.assertTrue(s.stop());self.assertFalse(s.current(token))
        self.assertTrue(wait(lambda:d.device.closed))
        release.set()
        self.assertTrue(s.join(1));self.assertTrue(s.release_known)
        self.assertFalse(any(x[0]=="final" for x in e))

    def test_standby_reset_during_pending_final_cannot_rewake_from_old_text(self):
        started,release=threading.Event(),threading.Event()
        d,s,e=self.make(decode=lambda p:(started.set(),release.wait(2),"你好叩问，继续操作")[-1],
                        kws=lambda p:AcousticWake("你好叩问",.14,.75,.93))
        token=self.start(s,e);d.utterance()
        self.assertTrue(started.wait(1));self.assertTrue(s.standby(token));release.set()
        self.assertTrue(wait(lambda:not s.current(token,1)))
        self.assertFalse(any(x[0]=="wake" for x in e))
        s.stop();self.assertTrue(s.join(1));self.assertTrue(s.release_known)

    def test_stop_before_start_latches_both_modes_and_no_device_attempt(self):
        # Authorize then withdraw before worker start; a stale click cannot open.
        for mode in ("timed","ordered_pcm"):
            with self.subTest(mode=mode):
                d,s,e=self.make(read_mode=mode,chat_only=mode=="ordered_pcm")
                self.assertTrue(s.stop("temporary_mute"))
                self.assertIsNone(s.start(authorized=True))
                self.assertTrue(s.join(1))
                self.assertTrue(s.release_known)
                self.assertEqual(d.device.names(),[])
                self.assertEqual(e,[])

    def test_temporary_mute_closes_this_capture_and_never_reuses_token(self):
        d,s,e=self.make(read_mode="ordered_pcm",chat_only=True)
        token=self.start(s,e);self.assertTrue(s.attend(token))
        self.assertTrue(s.stop("temporary_mute"))
        self.assertFalse(s.current(token))
        self.assertTrue(s.join(1));self.assertTrue(s.release_known)
        self.assertEqual([x[-1] for x in e if x[0]=="retire"],["temporary_mute"])
        self.assertIsNone(s.start(authorized=True))
        self.assertFalse(s.attend(token));self.assertFalse(s.standby(token))
        self.assertEqual(d.device.names().count("close"),1)

    def test_explicit_ordered_chat_non_numeric_marks_no_timed_fallback(self):
        with self.assertRaises(TypeError):
            ContinuousSpeechSource(decode=lambda p:"",on_open=lambda *x:True,on_onset=lambda *x:True,
                 on_final=lambda *x:True,on_retire=lambda *x:True,read_mode="ordered_pcm")
        d,s,e=self.make(rate=44100,read_mode="ordered_pcm",chat_only=True)
        d.device.time=0 # strict timed scope cannot accept this clock
        token=self.start(s,e);self.assertTrue(s.attend(token))
        # Before a genuine quiet boundary, a loud startup fragment receives
        # no onset/final. Missing ADC is deliberately *not* used as time.
        for _ in range(8):d.push(d.frame(2500),missing=True)
        self.assertTrue(wait(lambda:d.index==d.scheduled))
        self.assertFalse(any(x[0] in ("onset","final") for x in e))
        for _ in range(FOLLOW_SILENT_END+3):d.push(d.frame(0),missing=True)
        for _ in range(10):d.push(d.frame(2700),missing=True)
        for _ in range(FOLLOW_SILENT_END+3):d.push(d.frame(0),missing=True)
        self.assertTrue(wait(lambda:any(x[0]=="final" for x in e)))
        onset=next(x for x in e if x[0]=="onset")
        final=next(x for x in e if x[0]=="final")
        self.assertTrue(all(type(x) is OrderedSpeechMark for x in (onset[3],final[3],final[4])))
        self.assertIs(onset[3].scope,final[3].scope)
        self.assertIs(final[3].scope,final[4].scope)
        self.assertIs(type(final[3].scope),mic.SequenceScope)
        self.assertTrue(final[3].sequence<=onset[3].sequence<final[4].sequence)
        self.assertLessEqual(onset[3].sequence-final[3].sequence,6)
        self.assertTrue(s.current(token,1));self.assertTrue(s.standby(token))
        self.assertFalse(s.current(token,1));self.assertFalse(d.device.closed)
        s.stop();self.assertTrue(s.join(1));self.assertTrue(s.release_known)

    @unittest.skipUnless(os.environ.get("XK_POINT_ASR_MODEL"),"fixed public local ASR optional")
    def test_actual_offline_public_sample_at_44100_click_attention(self):
        from .local_asr import LocalASR
        model=Path(os.environ["XK_POINT_ASR_MODEL"]);p=model/"test_wavs"/"0.wav"
        self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(),
            "668bf8df51a10027b84d5d8816a1ce11ae93545538dc05cfe2aa6811d399c250")
        with wave.open(str(p)) as f:
            self.assertEqual((f.getframerate(),f.getnchannels(),f.getsampwidth()),(16000,1,2))
            raw=f.readframes(f.getnframes())
        src=array("h");src.frombytes(raw)
        if sys.byteorder!="little":src.byteswap()
        native=array("h")
        for i in range(len(src)*44100//16000):
            j,r=divmod(i*16000,44100)
            native.append(round((src[j]*(44100-r)+src[min(j+1,len(src)-1)]*r)/44100))
        asr=LocalASR(model);asr.validate()
        expected=asr.decode_pcm16(raw)
        d,s,e=self.make(rate=44100,decode=asr.decode_pcm16)
        token=self.start(s,e);self.assertTrue(s.attend(token))
        pcm=native.tobytes();size=1323*2
        for i in range(0,len(pcm),size):d.push(pcm[i:i+size].ljust(size,b"\0"))
        for _ in range(FOLLOW_SILENT_END+6):d.push(bytes(size))
        self.assertTrue(wait(lambda:any(x[0]=="final" for x in e),4))
        self.assertTrue(expected)
        self.assertEqual([x[-1] for x in e if x[0]=="final"],[expected])
        self.assertFalse(d.device.closed) # continuous session, not one-shot
        s.stop();self.assertTrue(s.join(1));self.assertTrue(s.release_known)


    @unittest.skipUnless(os.environ.get("XK_POINT_ASR_MODEL"),"fixed public local ASR optional")
    def test_actual_public_asr_explicit_ordered_mode_with_no_adc(self):
        from .local_asr import LocalASR
        model=Path(os.environ["XK_POINT_ASR_MODEL"]);p=model/"test_wavs"/"0.wav"
        self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(),
            "668bf8df51a10027b84d5d8816a1ce11ae93545538dc05cfe2aa6811d399c250")
        with wave.open(str(p)) as f:
            self.assertEqual((f.getframerate(),f.getnchannels(),f.getsampwidth()),(16000,1,2))
            raw=f.readframes(f.getnframes())
        src=array("h");src.frombytes(raw)
        if sys.byteorder!="little":src.byteswap()
        native=array("h")
        for i in range(len(src)*44100//16000):
            j,r=divmod(i*16000,44100)
            native.append(round((src[j]*(44100-r)+src[min(j+1,len(src)-1)]*r)/44100))
        asr=LocalASR(model);asr.validate()
        expected=asr.decode_pcm16(raw)
        d,s,e=self.make(rate=44100,decode=asr.decode_pcm16,read_mode="ordered_pcm",chat_only=True)
        d.device.time=0
        token=self.start(s,e);self.assertTrue(s.attend(token))
        pcm=native.tobytes();size=1323*2
        for _ in range(FOLLOW_SILENT_END):d.push(bytes(size),missing=True)
        for i in range(0,len(pcm),size):d.push(pcm[i:i+size].ljust(size,b"\0"),missing=True)
        for _ in range(FOLLOW_SILENT_END+6):d.push(bytes(size),missing=True)
        self.assertTrue(wait(lambda:any(x[0]=="final" for x in e),4))
        finals=[x for x in e if x[0]=="final"]
        self.assertEqual([x[-1] for x in finals],[expected]);self.assertTrue(expected)
        self.assertIs(type(finals[0][4]),OrderedSpeechMark)
        self.assertFalse(d.device.closed)
        s.stop();self.assertTrue(s.join(1));self.assertTrue(s.release_known)


    def test_ordered_early_backup_attention_cannot_skip_actual_initial_quiet(self):
        d,s,e=self.make(rate=44100,read_mode="ordered_pcm",chat_only=True)
        token=self.start(s,e)
        self.assertTrue(s.attend(token))  # before the initial quiet arrives
        d.utterance(2500,voiced=10,quiet=FOLLOW_SILENT_END+8)
        self.assertTrue(wait(lambda:d.index==d.scheduled))
        self.assertFalse(any(x[0] in ("onset","final") for x in e))
        d.utterance(3500,voiced=10,quiet=FOLLOW_SILENT_END+8)
        self.assertTrue(wait(lambda:any(x[0]=="final" for x in e)))
        self.assertEqual(len([x for x in e if x[0]=="final"]),1)
        s.stop();self.assertTrue(s.join(1));self.assertTrue(s.release_known)

    def test_pre_token_withdrawal_permanently_refuses_later_start(self):
        d,s,e=self.make()
        self.assertTrue(s.stop())
        self.assertEqual(s.reason,'withdrawn')
        self.assertTrue(s.release_known)  # known never opened
        self.assertIsNone(s.start(authorized=True))
        self.assertFalse(s.stop())
        self.assertTrue(s.join(1))
        self.assertEqual(d.device.names(),[])
        self.assertEqual(e,[])

    def test_stop_during_first_actual_open_closes_once_without_late_on_open(self):
        d,s,e=self.make()
        entered,resume=threading.Event(),threading.Event()
        def hook():
            entered.set()
            if not resume.wait(2):raise AssertionError('fixture release missing')
        d.device.start_hook=hook
        token=s.start(authorized=True)
        self.assertIsNotNone(token);self.assertTrue(entered.wait(1))
        self.assertTrue(s.stop())
        self.assertFalse(s.current(token));resume.set()
        self.assertTrue(s.join(2));self.assertTrue(s.release_known)
        self.assertEqual(d.device.names().count('open'),1)
        self.assertEqual(d.device.names().count('close'),1)
        self.assertFalse(any(x[0]=='open' for x in e))
        self.assertIsNone(s.start(authorized=True))


class DirectRetirementOrdering(unittest.TestCase):
    def test_capture_veto_precedes_transport_retirement(self):
        """Use the same actual ordered capture/consent with a held driver read."""
        from desktop.assistant.ordinary_audio_consent import fixture_approval

        driver = Driver(self, ordered=True)
        owner = object()
        approval = fixture_approval(owner)
        opened, entered, release = (threading.Event() for _ in range(3))
        observed = []

        def on_open(token, deadline):
            if source.attend(token):
                opened.set()
                return True
            return False

        source = ContinuousSpeechSource(
            decode=None, on_open=on_open, on_onset=lambda *args: True,
            on_final=lambda *args: True, on_retire=lambda *args: True,
            chat_only=True, read_mode="ordered_pcm",
            ordinary_audio=(approval, owner))
        self.addCleanup(lambda: (release.set(), source.stop(), source.join(3)))
        self.assertIsNotNone(source.start(authorized=True))
        self.assertTrue(opened.wait(1))
        capture = source._capture
        self.assertIsNotNone(capture)
        original_read = mic.Capture.read_sequence

        def held_read(actual, scope, timeout=.05):
            entered.set()
            if not release.wait(3):
                raise TimeoutError("held fixture read")
            return original_read(actual, scope, timeout)

        self.assertIsNotNone(approval.take_key(owner, "asr"))

        def retire_transport():
            # Revoke already vetoes ASR, but must also have stopped the
            # device callback independently before transport cleanup starts.
            observed.append((capture._local.is_set(),
                             approval.is_current(owner)))
            return True

        self.assertTrue(approval.register_asr_retire(owner, retire_transport))
        try:
            with patch.object(mic.Capture, "read_sequence", held_read):
                self.assertTrue(entered.wait(1))
                self.assertTrue(source.stop("temporary_mute"))
                self.assertEqual(observed, [(True, False)])
        finally:
            release.set()
        self.assertTrue(source.join(3))
        self.assertIs(source.release_known, True)
        self.assertEqual(driver.device.names().count("close"), 1)


class AdaptiveListeningEndpoint(unittest.TestCase):
    @staticmethod
    def feed(seg,count,loud):
        return [seg.feed(object(),loud) for _ in range(count)]

    def test_short_clean_speech_finishes_at_19_quiet_frames(self):
        from .continuous import _Utterance
        seg=_Utterance(max_frames=666,quiet_end=19,trim_limit_tail=True,adaptive=True)
        self.assertEqual(self.feed(seg,40,False),[None]*40)
        self.assertEqual(self.feed(seg,10,True),[None]*10)
        self.assertEqual(self.feed(seg,18,False),[None]*18)
        self.assertEqual(seg.feed(object(),False)[0],"final")

    def test_reviewed_short_control_has_ninety_ms_floor_only(self):
        from .continuous import _Utterance
        for voiced,minimum,expected in ((2,3,"short"),(3,3,"final"),(3,4,"short"),(4,4,"final")):
            seg=_Utterance(max_frames=666,quiet_end=19,trim_limit_tail=True,adaptive=True,min_voiced=minimum)
            self.feed(seg,voiced,True)
            self.assertEqual(self.feed(seg,18,False),[None]*18)
            self.assertEqual(seg.feed(object(),False)[0],expected)

    def test_internal_pause_or_long_speech_extends_tail_then_resets(self):
        from .continuous import _Utterance
        for loud,pause in ((10,True),(40,False)):
            seg=_Utterance(max_frames=666,quiet_end=19,trim_limit_tail=True,adaptive=True)
            self.feed(seg,loud,True)
            if pause:
                self.assertEqual(self.feed(seg,7,False),[None]*7)
                self.feed(seg,8,True)
            self.assertEqual(self.feed(seg,25,False),[None]*25)
            self.assertEqual(seg.feed(object(),False)[0],"final")
            self.feed(seg,10,True);self.assertEqual(self.feed(seg,18,False),[None]*18)
            self.assertEqual(seg.feed(object(),False)[0],"final")


if __name__=="__main__":unittest.main()
