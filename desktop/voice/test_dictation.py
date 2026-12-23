"""Controller + real Capture over scripted fake PortAudio; no real mic/ASR."""
from pathlib import Path
from array import array
import hashlib
import os
import sys
import wave
import tempfile
import threading
import unittest
from unittest.mock import patch

from desktop.assistant import Assistant
from desktop.host import Host
from . import mic
from .controller import DICTATION_SECONDS, FOLLOW_SILENT_END, VoiceController
from .test_controller import wait
from .test_mic import Abort, PortAudio

HEAD = b"\x00\x04" * mic.SAMPLES
TAIL = b"\x00\x05" * mic.SAMPLES
OLD = b"\x00\x06" * mic.SAMPLES
QUIET = bytes(mic.BYTES_PER_CHUNK)


class Script:
    def __init__(self, case, frames, *, rate=16000):
        self.device = PortAudio(rate)
        self.frames = iter(frames)
        self.index = 0
        self.elapsed_ms = 0
        self.owned = None
        self.before_read = self.after_read = self.before_open = self.after_open = None
        self.device.start_hook = lambda: self.push(OLD, adc=29.99)
        self.case = case
        real_read = mic.Capture.read_timed
        def read(capture, scope, timeout):
            self.index += 1
            self.elapsed_ms = self.index * 30
            if self.before_read is not None:
                self.before_read(self.index)
            frame = next(self.frames, None)
            if frame is not None:
                self.push(frame, adc=30.015 + (self.index-1)*.030)
            result = real_read(capture, scope, timeout=.0)
            if self.after_read is not None:
                self.after_read(self.index, result)
            return result
        case.enterContext(patch.object(mic.importlib, "import_module", return_value=self.device))
        case.enterContext(patch.object(mic.Capture, "read_timed", read))
        case.addCleanup(self.cleanup)
    def start(self, event):
        if self.before_open:
            self.before_open(event)
        self.owned = mic.Capture.start(authorized=True, cancelled=event, seconds=DICTATION_SECONDS)
        if self.after_open:
            self.after_open(event)
        return self.owned
    def clock(self):
        return self.elapsed_ms/1000
    def push(self, frame, adc):
        if len(frame)==mic.BYTES_PER_CHUNK and self.device.rate != mic.RATE:
            frame = frame[:2] * self.device.cfg["blocksize"]
        assert len(frame)==self.device.cfg["blocksize"]*2
        return self.device.feed(frame, adc=adc)
    def cleanup(self):
        if self.owned is not None and not self.device.closed:
            self.owned.close()


class Dictation(unittest.TestCase):
    def make(self, script, text, *, deliver=None, stop=None):
        decoded, drafts, stops, wakes = [], [], [], []
        def decode(pcm):
            self.assertEqual(script.device.names().count("close"),1)
            decoded.append((script.elapsed_ms, pcm))
            return text(pcm) if callable(text) else text
        def no_wake(pcm):
            wakes.append(pcm)
            raise AssertionError("Dictation must not call wake/KWS")
        def no_stop():
            stops.append(True)
            raise AssertionError("Dictation must not stop a task")
        def no_passive(_):
            raise AssertionError("Dictation must not open passive capture")
        def local_sink(text, permit):
            return permit() and (drafts.append(text) or True)
        c = VoiceController(no_passive, decode, lambda s: self.fail("Passive draft sink reached"), stop or no_stop,
                            detect_wake=no_wake, start_dictation_capture=script.start,
                            deliver_dictation=deliver or local_sink, clock=script.clock)
        self.addCleanup(c.mute)
        return c, decoded, drafts, stops, wakes

    def run_once(self, ctl):
        self.assertTrue(ctl.start_dictation())
        ctl._thread.join(2)
        self.assertFalse(ctl._thread.is_alive())

    def test_disabled_by_default_no_capture_attempt(self):
        calls=[]
        c=VoiceController(lambda _: calls.append("open"), None, None, None)
        self.assertFalse(c.start_dictation())
        no_sink=VoiceController(None, None, None, None, start_dictation_capture=lambda _:calls.append("open"))
        self.assertFalse(no_sink.start_dictation())
        self.assertEqual(calls, [])
        self.assertEqual(c.view()["stage"], "off")

    def test_660ms_tail_and_no_second_utterance(self):
        frames=[HEAD]*20+[QUIET]*22+[TAIL]*9+[QUIET]*FOLLOW_SILENT_END+[HEAD]*30
        s=Script(self,frames)
        def decode(pcm):
            return "请明早打开笔记，但不要保存。" if TAIL in pcm else "只听到前半段"
        ctl, decoded, drafts, stops, wakes=self.make(s,decode)
        self.run_once(ctl)
        self.assertEqual((s.index, s.elapsed_ms), (81, 2430))
        self.assertEqual([(t,len(p)//mic.BYTES_PER_CHUNK, p.count(HEAD),p.count(TAIL),p.count(OLD))
                          for t,p in decoded],[(2430,70,20,9,0)])
        self.assertEqual(drafts,["请明早打开笔记，但不要保存。"])
        self.assertEqual((stops,wakes), ([],[]))
        self.assertEqual(ctl.view()["stage"],"off")
        self.assertFalse(ctl.view()["active"])
        with self.assertRaises(Abort):
            s.push(HEAD, adc=33.0)

    def test_exact_stop_phrase_at_48khz_is_plain_unsubmitted_text(self):
        s=Script(self,[TAIL]*6+[QUIET]*FOLLOW_SILENT_END, rate=48000)
        ctl, decoded, drafts, stops, wakes=self.make(s,"停止")
        self.run_once(ctl)
        self.assertEqual((drafts,stops,wakes),(["停止"],[],[]))
        self.assertEqual(len(decoded),1)
        self.assertNotIn(OLD, decoded[0][1])
        self.assertEqual(len(decoded[0][1]), (6+19)*mic.BYTES_PER_CHUNK)

    def test_plain_44100_native_rate_draft_after_close(self):
        s=Script(self,[HEAD]*6+[QUIET]*FOLLOW_SILENT_END,rate=44100)
        ctl, decoded, drafts, stops, wakes=self.make(s,"请整理记录。")
        self.run_once(ctl)
        self.assertEqual((drafts,stops,wakes),(["请整理记录。"],[],[]))
        self.assertEqual(len(decoded),1);self.assertNotIn(OLD,decoded[0][1])
        self.assertEqual(s.device.cfg["samplerate"],44100)
        self.assertEqual(s.device.names().count("close"),1)

    @unittest.skipUnless(os.environ.get("XK_POINT_ASR_MODEL"),"fixed public local ASR assets optional")
    def test_actual_offline_asr_public_44100_native_sample(self):
        from .local_asr import LocalASR
        model=Path(os.environ["XK_POINT_ASR_MODEL"]);p=model/"test_wavs"/"0.wav"
        self.assertEqual(p.stat().st_size,179646)
        self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(),
                         "668bf8df51a10027b84d5d8816a1ce11ae93545538dc05cfe2aa6811d399c250")
        with wave.open(str(p)) as f:
            self.assertEqual((f.getframerate(),f.getnchannels(),f.getsampwidth()),(16000,1,2))
            raw=f.readframes(f.getnframes())
        # Recreate a *public fixture* at the actual default device's native rate.
        # This test-side linear interpolation is not the production converter.
        src=array("h");src.frombytes(raw)
        if sys.byteorder!="little":src.byteswap()
        native=array("h")
        for i in range(len(src)*44100//16000):
            j,rem=divmod(i*16000,44100)
            native.append(round((src[j]*(44100-rem)+src[min(j+1,len(src)-1)]*rem)/44100))
        pcm=native.tobytes() # PortAudio native int16 byte order
        size=1323*2
        blocks=[pcm[i:i+size].ljust(size,b"\0") for i in range(0,len(pcm),size)]
        blocks += [bytes(size)]*(FOLLOW_SILENT_END+6)
        s=Script(self,blocks,rate=44100)
        asr=LocalASR(model);asr.validate()
        ctl,decoded,drafts,stops,wakes=self.make(s,asr.decode_pcm16)
        self.run_once(ctl)
        self.assertEqual((stops,wakes),([],[]))
        self.assertEqual(len(decoded),1);self.assertEqual(len(drafts),1)
        direct=asr.decode_pcm16(raw)
        self.assertEqual(drafts,[direct]) # exact actual recognized text, no mocked answer
        self.assertTrue(direct);self.assertEqual(s.device.names().count("close"),1)
        self.assertEqual(ctl.view()["stage"],"off")

    def test_unsupported_native_rate_never_falls_back_to_untrusted_pcm(self):
        s=Script(self,[HEAD]*6+[QUIET]*FOLLOW_SILENT_END, rate=96000)
        ctl, decoded, drafts, stops, wakes=self.make(s,"停止")
        self.run_once(ctl)
        self.assertEqual(s.index,0)
        self.assertEqual(s.device.names().count("close"),1)
        self.assertEqual((decoded,drafts,stops,wakes),([],[],[],[]))
        self.assertEqual(ctl.view()["stage"],"error")

    def test_elapsed_wall_without_frames_does_not_qualify_as_terminal_silence(self):
        s=Script(self,[HEAD]*8 + [QUIET]*19)
        ctl, decoded, drafts, stops, wakes=self.make(s,"不能截断")
        self.run_once(ctl)
        self.assertEqual((decoded,drafts,stops,wakes),([],[],[],[]))
        self.assertGreaterEqual(s.elapsed_ms,12000)
        self.assertEqual(ctl.view()["stage"],"off")
        self.assertIn("超时", ctl.view()["hint"])

    def test_overlong_candidate_and_later_short_speech_never_yield_prefix(self):
        s=Script(self,[HEAD]*250+[QUIET]*FOLLOW_SILENT_END+[TAIL]*8+[QUIET]*FOLLOW_SILENT_END)
        ctl, decoded, drafts, stops, wakes=self.make(s,"不生成")
        self.run_once(ctl)
        self.assertEqual(s.index,246)
        self.assertEqual((decoded,drafts,stops,wakes),([],[],[],[]))
        self.assertIn("过长",ctl.view()["hint"])

    def test_missing_adc_midturn_denies_and_closes(self):
        s=Script(self,[HEAD]*8+[QUIET]*FOLLOW_SILENT_END)
        def insert_missing(index):
            if index==7:
                s.push(HEAD, adc=None)
        s.before_read=insert_missing
        ctl, decoded, drafts, stops, wakes=self.make(s,"未核验")
        self.run_once(ctl)
        self.assertEqual(s.index,7)
        self.assertEqual((decoded,drafts,stops,wakes),([],[],[],[]))
        self.assertEqual(s.device.names().count("close"),1)
        self.assertEqual(ctl.view()["stage"],"error")

    def test_reported_overflow_after_last_frame_before_seal_denies(self):
        s=Script(self,[HEAD]*8+[QUIET]*FOLLOW_SILENT_END)
        cutoff=8+FOLLOW_SILENT_END
        def report_overrun(index, frame):
            if index==cutoff:
                self.assertIsNotNone(frame)
                with self.assertRaises(Abort):
                    s.device.feed(status=True, adc=31.2)
        s.after_read=report_overrun
        ctl, decoded, drafts, stops, wakes=self.make(s,"不得生成")
        self.run_once(ctl)
        self.assertEqual(s.index,cutoff)
        self.assertEqual((decoded,drafts,stops,wakes),([],[],[],[]))
        self.assertEqual(ctl.view()["stage"],"error")

    def test_late_terminal_frame_denied_even_when_adc_is_contiguous(self):
        s=Script(self,[HEAD]*8+[QUIET]*FOLLOW_SILENT_END)
        def delay(index, frame):
            if index==8+FOLLOW_SILENT_END:
                self.assertIsNotNone(frame)
                s.elapsed_ms=int(DICTATION_SECONDS*1000)
        s.after_read=delay
        ctl, decoded, drafts, stops, wakes=self.make(s,"不会生成")
        self.run_once(ctl)
        self.assertEqual((decoded,drafts,stops,wakes),([],[],[],[]))
        self.assertEqual(s.device.names().count("close"),1)
        self.assertIn("超时",ctl.view()["hint"])

    def test_late_recognizer_drop_and_repeat_request_cannot_extend_deadline(self):
        s=Script(self,[HEAD]*8+[QUIET]*FOLLOW_SILENT_END)
        def decode(_):
            s.elapsed_ms=12000
            self.assertFalse(ctl.start_dictation())
            return "迟到，不能新建草稿"
        ctl, decoded, drafts, stops, wakes=self.make(s,decode)
        self.run_once(ctl)
        self.assertEqual(len(decoded),1)
        self.assertEqual((drafts,stops,wakes),([],[],[]))
        self.assertEqual(s.device.names().count("open"),1)
        self.assertIn("超时",ctl.view()["hint"])

    def test_close_failure_neither_confirmed_off_nor_decoding_nor_new_session(self):
        self.enterContext(patch.object(mic.Capture,"_active",threading.Lock()))
        s=Script(self,[HEAD]*8+[QUIET]*FOLLOW_SILENT_END)
        s.device.fail_close=True
        ctl, decoded, drafts, stops, wakes=self.make(s,"不能听写")
        self.run_once(ctl)
        self.assertEqual((decoded,drafts,stops,wakes),([],[],[],[]))
        self.assertEqual(s.device.names().count("close"),1)
        self.assertEqual(ctl.view()["stage"],"dictation_release_unknown")
        self.assertTrue(ctl.view()["active"])
        self.assertIn("未确认",ctl.view()["hint"])
        ctl.mute()
        self.assertFalse(ctl.toggle())
        self.assertFalse(ctl.start_dictation())
        self.assertEqual(s.device.names().count("open"),1)
        self.assertEqual(s.device.names().count("close"),1)

    def test_mute_during_asr_no_late_draft_already_not_recording(self):
        s=Script(self,[HEAD]*10+[QUIET]*FOLLOW_SILENT_END)
        decoding,resume=threading.Event(),threading.Event()
        def decode(_):
            decoding.set()
            if not resume.wait(1):
                raise TimeoutError()
            return "不得晚到"
        ctl, decoded, drafts, stops, wakes=self.make(s,decode)
        try:
            self.assertTrue(ctl.start_dictation())
            self.assertTrue(decoding.wait(1))
            self.assertEqual(s.device.names().count("close"),1)
            self.assertEqual(ctl.view()["stage"],"dictation_decoding")
            ctl.mute()
            self.assertFalse(ctl.start_dictation())
            self.assertEqual(drafts,[])
        finally:
            resume.set()
            ctl._thread.join(2)
        self.assertEqual(len(decoded),1)
        self.assertEqual((drafts,stops,wakes),([],[],[]))
        self.assertEqual(ctl.view()["stage"],"off")

    def test_stale_open_after_mute_closes_without_any_armed_frames(self):
        s=Script(self,[HEAD]*8+[QUIET]*FOLLOW_SILENT_END)
        opened,resume=threading.Event(),threading.Event()
        def opened_hook(_):
            opened.set()
            if not resume.wait(1):
                raise TimeoutError()
        s.after_open=opened_hook
        ctl, decoded, drafts, stops, wakes=self.make(s,"停止")
        try:
            self.assertTrue(ctl.start_dictation())
            self.assertTrue(opened.wait(1))
            self.assertFalse(ctl.start_dictation())
            ctl.mute()
            self.assertFalse(ctl.start_dictation())
        finally:
            resume.set()
            ctl._thread.join(2)
        self.assertEqual((decoded,drafts,stops,wakes),([],[],[],[]))
        self.assertEqual(s.index,0)
        self.assertEqual(s.device.names().count("close"),1)

    def test_late_sink_permit_cannot_write_or_escape_its_synchronous_turn(self):
        s=Script(self,[HEAD]*8+[QUIET]*FOLLOW_SILENT_END)
        observed, escaped = [], []
        def stalled_sink(text, permit):
            escaped.append(permit)
            s.elapsed_ms=12000
            if permit():
                observed.append(text)
            return True
        ctl,decoded,drafts,stops,wakes=self.make(s,"不能在宿主锁等待后写入",deliver=stalled_sink)
        self.run_once(ctl)
        self.assertEqual(len(decoded),1)
        self.assertEqual((observed,drafts,stops,wakes),([],[],[],[]))
        s.elapsed_ms=1000
        self.assertFalse(escaped[0]())
        self.assertIn("超时",ctl.view()["hint"])

    def test_mute_while_sink_blocked_revokes_without_waiting_for_it(self):
        s=Script(self,[HEAD]*8+[QUIET]*FOLLOW_SILENT_END)
        entered,release=threading.Event(),threading.Event()
        attempts,commits=[],[]
        def blocked_sink(text,permit):
            entered.set()
            if not release.wait(1):
                raise TimeoutError()
            allowed=permit()
            attempts.append(allowed)
            if allowed:
                commits.append(text)
            return allowed
        ctl,decoded,drafts,stops,wakes=self.make(s,"不能在撤销后写入",deliver=blocked_sink)
        try:
            self.assertTrue(ctl.start_dictation())
            self.assertTrue(entered.wait(1))
            ctl.mute()
            self.assertTrue(ctl._thread.is_alive())
            self.assertFalse(ctl.start_dictation())
        finally:
            release.set()
            ctl._thread.join(2)
        self.assertEqual((attempts,commits),([False],[]))
        self.assertEqual((drafts,stops,wakes),([],[],[]))
        self.assertEqual(len(decoded),1)
        self.assertEqual(ctl.view()["stage"],"off")

    def test_tool_looking_transcript_has_no_effect_and_permit_is_single_use(self):
        s=Script(self,[HEAD]*8+[QUIET]*FOLLOW_SILENT_END)
        effects, allows = [], []
        def sink(text, permit):
            foreign=threading.Thread(target=lambda:allows.append(permit()))
            foreign.start()
            foreign.join(1)
            if permit():
                effects.append(text)
            allows.extend((permit(),permit()))
            return True
        text="打开记事本新建草稿：<停止>，然后算 2+3。"
        ctl,decoded,_,stops,wakes=self.make(s,text,deliver=sink)
        self.run_once(ctl)
        self.assertEqual(effects,[text])
        self.assertEqual(allows,[False,False,False])
        self.assertEqual((stops,wakes),([],[]))
        self.assertEqual(len(decoded),1)

    def test_non_provenance_legacy_capture_is_not_a_dictation_fallback(self):
        s=Script(self,[HEAD]*8+[QUIET]*FOLLOW_SILENT_END)
        c,decoded,drafts,stops,wakes=self.make(s,"不能接受")
        c._start_dictation_capture=lambda _:object()
        self.run_once(c)
        self.assertEqual(s.index,0)
        self.assertEqual(s.device.names(),[])
        self.assertEqual((decoded,drafts,stops,wakes),([],[],[],[]))
        self.assertEqual(c.view()["stage"],"error")

    def test_manual_host_stop_is_independent_during_dictation(self):
        s=Script(self,[HEAD]*8+[QUIET]*FOLLOW_SILENT_END)
        working, complete, reading, resume = (threading.Event() for _ in range(4))
        def execute(*_,approved,cancelled,on_event):
            if approved:
                working.set()
            if complete.wait(1) and cancelled():
                return {"status":"stopped","stopConfirmed":True}
            return {"status":"unverified"}
        def block_first(index):
            if index==1:
                reading.set()
                if not resume.wait(1):
                    raise TimeoutError()
        s.before_read=block_first
        with tempfile.TemporaryDirectory() as tmp:
            h=Host(Assistant(Path(tmp)/"state.sqlite3"),executor=execute)
            def local_sink(text, permit):
                with h.lock:
                    return permit() and h._store_voice_draft(text)
            ctl,decoded,_drafts,stops,wakes=self.make(s,"停止",deliver=local_sink)
            h.voice=ctl
            try:
                self.assertTrue(h.command({"kind":"text","text":"算 2+3"}))
                task=h.snapshot()["taskId"]
                self.assertTrue(h.approve(task))
                self.assertTrue(working.wait(1))
                self.assertTrue(ctl.start_dictation())
                self.assertTrue(reading.wait(1))
                self.assertEqual(ctl.view()["stage"],"dictation")
                self.assertTrue(h.command({"kind":"stop","taskId":task}))
                state=h.snapshot()
                self.assertEqual(state["phase"],"stopping")
                self.assertIsNone(state["receipt"])
                self.assertIsNone(state["voiceDraft"])
                complete.set()
                resume.set()
                ctl._thread.join(2)
                self.assertFalse(ctl._thread.is_alive())
                wait(lambda:h.snapshot()["phase"]=="paused")
                state=h.snapshot()
                self.assertEqual(state["voiceDraft"]["text"],"停止")
                self.assertEqual(stops+wakes,[])
                self.assertEqual(len(decoded),1)
                self.assertEqual(state["receipt"]["taskId"],task)
                self.assertTrue(state["receipt"]["stopConfirmed"])
                self.assertNotIn("result",state["receipt"])
            finally:
                complete.set()
                resume.set()
                worker=h.begin_shutdown()
                if worker is not None:worker.join(2)


if __name__ == "__main__":
    unittest.main()
