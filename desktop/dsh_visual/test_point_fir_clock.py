"""One actual Capture on scripted 48k PCM, actual FIR + fixed public ASR.

Optional verified private Xvfb test additionally delivers *actual X11 native
MotionNotify* from the one self-window, never the user's desktop/pointer/mic.
"""
import hashlib
import io
import os
from pathlib import Path
from types import SimpleNamespace
import time
import unittest
from unittest.mock import patch
import wave

from PIL import Image
from desktop.control.loop import Frame
from desktop.dsh_visual.native import Surface
from desktop.dsh_visual.point_sources import BoardSource,PointFeed
from desktop.dsh_visual.point_voice import PointSpeechReader
from desktop.dsh_visual.reference_evidence import Bounds
from desktop.dsh_visual.source_ticks import SourceTick32
from desktop.voice import mic
from desktop.voice.controller import Utterances,SILENT_END
from desktop.voice.local_asr import LocalASR
from desktop.voice.test_mic import PortAudio

_ASSETS=os.environ.get("XK_POINT_ASR_MODEL")
_PUBLIC="668bf8df51a10027b84d5d8816a1ce11ae93545538dc05cfe2aa6811d399c250"


class AudioClock(unittest.TestCase):
    def open_audio(self, board):
        root=Path(_ASSETS)
        path=root/"test_wavs"/"0.wav"
        self.assertEqual(path.stat().st_size,179646)
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),_PUBLIC)
        with wave.open(str(path)) as f:
            self.assertEqual((f.getframerate(),f.getnchannels(),f.getsampwidth()),(16000,1,2))
            raw=f.readframes(f.getnframes())
        chunks=[raw[i:i+960].ljust(960,b"\0") for i in range(0,len(raw),960)]
        self.chunks=chunks+[bytes(960)]*(SILENT_END+5)
        asr=LocalASR(root)
        asr.validate()
        self.asr=asr
        self.driver=PortAudio(48000)
        with patch.object(mic,"importlib",SimpleNamespace(import_module=lambda _:self.driver)):
            self.capture=mic.Capture.start(authorized=True)
        self.addCleanup(self.capture.close)
        self.scope=self.capture.arm_timed(pointing=True)
        self.assertEqual(self.scope.input_rate,48000)
        self.task=SimpleNamespace(task_id="fictional-clock-task",revision=1)
        self.app=object()
        self.feed=PointFeed(self.app,self.task,board,self.capture,self.scope)
        self.turn=self.feed.begin(self.app,self.task,lambda:True,lambda:True)
        self.assertIsNotNone(self.turn)
        self.reader=PointSpeechReader(self.turn,asr)
        self.addCleanup(self.reader.cancel)
        self.frames=[]
        original=self.capture.read_timed
        def observe(*args,**kw):
            frame=original(*args,**kw)
            if frame is not None:self.frames.append(frame)
            return frame
        self.capture.read_timed=observe  # witness actual reduced PCM, not another reader

    def audio_frame(self,i,pcm):
        adc=30+.002+i*.03
        # Preserve a genuinely monotonic source clock in this scripted flow.
        self.driver.time=adc-.0001 if i==0 else adc+.001
        self.assertIsNone(self.reader.step(0))
        self.driver.time=adc+.03
        # Deterministic fixture expansion of public 16k source to a scripted
        # 48k native-device input. The existing Capture performs the actual
        # 48→16k FIR; never call a second converter to manufacture timestamps.
        expanded=b"".join(pcm[j:j+2]*3 for j in range(0,len(pcm),2))
        self.driver.feed(expanded,adc=adc)
        return self.reader.step(0)

    def put_frame(self, pixels, current):
        b=self.feed.board
        # Bound the acquisition itself, not PNG encoding or receipt.
        lo=time.monotonic_ns()
        image=pixels(current)
        hi=time.monotonic_ns()
        out=io.BytesIO();image.save(out,"PNG")
        surface=b.surface
        frame=Frame(out.getvalue(),surface.width,surface.height,surface.focus,
                    lo/1e9,target_scope=surface.witness())
        return b.observed(b._owner,frame,Bounds(lo,hi))

    def exercise(self,point,pixels):
        draft=None
        for i,pcm in enumerate(self.chunks):
            d=self.audio_frame(i,pcm)
            if i==30:point(10,10)
            if i==50:self.assertTrue(self.put_frame(pixels,False))
            if i==80:point(12,10)
            if d is not None:
                self.assertIsNone(draft)
                draft=d
                break
        self.assertIsNotNone(draft)
        self.assertTrue(self.put_frame(pixels,True))
        self.assertGreater(len(self.frames),100)
        first=self.frames[0]
        self.assertEqual(first.start_s,first.support_start_s)
        for old,frame in zip(self.frames,self.frames[1:]):
            self.assertIs(frame.scope,self.scope)
            self.assertAlmostEqual(frame.start_s,old.end_s)
            self.assertAlmostEqual(frame.support_start_s,old.start_s+1410/48000,places=11)
            self.assertLess(frame.support_start_s,frame.start_s)
            self.assertAlmostEqual(frame.support_end_s,frame.start_s+1438/48000,places=11)
            self.assertLess(frame.support_end_s,frame.end_s)
            self.assertEqual(len(frame.pcm),960)
        segmenter=Utterances()
        same,=[s for f in self.frames if (s:=segmenter.feed(f.pcm)) is not None]
        self.assertEqual(draft.text,self.asr.decode_pcm16(same))
        self.assertTrue(draft.text)
        self.assertIs(draft.origin,self.turn.window.origin)
        self.assertEqual(self.turn.window.voice[:2],(draft.capture_id,draft.utterance))
        v=self.turn.window.view(draft.origin,draft.capture_id,draft.utterance)
        self.assertEqual(v.status,"associated")
        self.assertEqual(len(v.candidates),1)
        self.assertIsNotNone(v.current)
        self.assertEqual([(x,y) for _,x,y in v.trajectory],[(10,10),(12,10)])
        # Public sample is not a consented pointing utterance, even when
        # all source times coincide. No automatic verdict or image result.
        self.assertIsNone(self.turn.result())
        self.assertFalse(self.reader.resolve(draft,"control_or_ambiguous",owner_current=lambda:True))
        self.assertIsNone(self.turn.result())
        self.assertFalse(self.capture.point_scope_is_live(self.scope))

    @unittest.skipUnless(_ASSETS,"fixed public ASR locally configured")
    def test_real_48k_fir_and_sampled_fixture_pointer_clocks_no_verdict(self):
        owner=object()
        b=BoardSource(Surface(55,80,40,1,12,4),owner=owner)
        self.open_audio(b)
        self.assertTrue(b.claim_pointer(owner))
        clock=SourceTick32(b,owner)
        def stamp():
            now=time.monotonic_ns()
            return (now//1_000_000)&0xffffffff,Bounds(now,now)
        def point(x,y):
            self.assertTrue(clock.mark(*stamp()))
            time.sleep(.005)
            event,_=stamp()
            time.sleep(.005)
            self.assertTrue(clock.mark(*stamp()))
            seconds=clock.inside(event)
            self.assertIsNotNone(seconds)
            self.assertTrue(b.pointer(owner,seconds,x,y))
        def pixels(current):
            return Image.new("RGB",(80,40),"navy" if current else "white")
        self.exercise(point,pixels)

    @unittest.skipUnless(_ASSETS and os.environ.get("KW_OWNED_XVFB_POINT_CLOCK")=="1",
                         "explicit verified private-Xvfb point source and public ASR requested")
    def test_actual_private_x11_motion_source_and_real_48k_fir(self):
        from desktop.qa.owned_x11_point_clock import OwnedX11Pointer
        from desktop.qa.owned_xvfb_window import Window,ORIGIN,AFTER
        w=self.enterContext(Window())
        b=BoardSource(w.sample().surface,owner=w)
        self.open_audio(b)
        source=OwnedX11Pointer(w,b)
        self.addCleanup(source.close)
        def point(x,y):
            t=source.begin()
            self.assertIsNotNone(t)
            time.sleep(.005)
            # Existing native test driver, only the verified own private
            # window. Source adapter itself has no injection method.
            with w.lock:
                w.private._check_current()
                self.assertTrue(w.motion(w.d,w.screen,ORIGIN[0]+x,ORIGIN[1]+y,0))
                w._sync()
            time.sleep(.005)
            self.assertTrue(source.finish(t))
        def pixels(current):
            if current:
                with w.lock:
                    w.color=AFTER  # generated owned fixture, no input click
                    w._paint();w._sync()
            return w.pixels()
        self.exercise(point,pixels)
        self.assertEqual((w.posts,w.presses,w.releases,w.clicks),(0,0,0,0))

    @unittest.skipUnless(_ASSETS and os.environ.get("KW_OWNED_XVFB_POINT_CLOCK")=="1",
                         "explicit verified private-Xvfb point source requested")
    def test_native_focus_away_return_retires_source_not_new_pointer_or_device(self):
        from desktop.qa.owned_x11_point_clock import OwnedX11Pointer
        from desktop.qa.owned_xvfb_window import Window
        w=self.enterContext(Window())
        b=BoardSource(w.sample().surface,owner=w)
        self.open_audio(b)
        source=OwnedX11Pointer(w,b)
        self.addCleanup(source.close)
        ticket=source.begin()
        self.assertIsNotNone(ticket)
        w.switch_away_and_back()
        self.assertFalse(source.finish(ticket))
        self.assertTrue(source.closed)
        self.assertFalse(b.alive)
        self.assertIsNone(source.begin())
        self.assertIsNone(self.turn.result())
        self.assertEqual((w.posts,w.presses,w.releases,w.clicks),(0,0,0,0))
