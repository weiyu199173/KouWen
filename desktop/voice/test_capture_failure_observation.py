"""Drive the original Capture callback/reader and continuous source with a
scripted PortAudio endpoint. All frames and conditions are fixture data; no
hardware, recognition weights, external messages or real audio output.
"""
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from . import mic
from .continuous import ContinuousSpeechSource
from .test_mic import PortAudio,Abort


class _Status:
    def __init__(self,overflow):self.input_overflow=overflow
    def __bool__(self):return True


class CaptureFailureObservation(unittest.TestCase):
    def _run_fault(self,expected,inject=None,*,reader_fault=None):
        device=PortAudio()
        waiting,release=threading.Event(),threading.Event()
        captures=[]
        real_read=mic.Capture.read_sequence
        def read(capture,scope,timeout=.05):
            captures.append(capture)
            if len(captures)==1:
                device.feed()
                return real_read(capture,scope,timeout=0)
            if len(captures)==2:
                waiting.set()
                if not release.wait(2):raise RuntimeError("fixture gate timed out")
                if reader_fault is not None:return reader_fault(capture,scope,device,real_read)
            return real_read(capture,scope,timeout=0)
        retire=[]
        source=ContinuousSpeechSource(decode=lambda _:self.fail("no decoded utterance in this test"),
            on_open=lambda *_:True,on_onset=lambda *_:True,on_final=lambda *_:True,
            on_retire=lambda _,reason:retire.append(reason),read_mode="ordered_pcm",chat_only=True,diagnostics=True)
        with patch.object(mic.importlib,"import_module",return_value=device),patch.object(mic.Capture,"read_sequence",read):
            try:
                self.assertIsNotNone(source.start(authorized=True))
                self.assertTrue(waiting.wait(2),"original reader reached second read")
                self.assertGreaterEqual(source.diagnostic_view()["validFrames"],1)
                cap=captures[0]
                if inject is not None:inject(cap,device,source)
                release.set()
                self.assertTrue(source.join(3))
            finally:
                release.set()
                source.stop();source.join(3)
        self.assertEqual(source.diagnostic_view()["captureFailureKind"],expected)
        self.assertEqual(source.reason,"withdrawn" if expected is None else "capture_failed")
        self.assertEqual(retire,[source.reason])
        self.assertTrue(source.release_known)
        self.assertEqual((device.names().count("open"),device.names().count("close")),(1,1))
        self.assertFalse(source.current(object()))
        self.assertFalse(mic.Capture._active.locked())

    def test_original_callback_rejections_have_distinct_only_observed_codes(self):
        cases={
            "callback_input_overflow":dict(status=_Status(True)),
            "callback_status":dict(status=_Status(False)),
            "callback_frame_count":dict(frames=1),
            "callback_byte_count":dict(data=b"x"),
        }
        for expected,kwargs in cases.items():
            with self.subTest(expected=expected):
                def inject(c,d,s):
                    with self.assertRaises(Abort):d.feed(**kwargs)
                self._run_fault(expected,inject)

    def test_original_queue_bound_and_callback_mutex_hold_are_distinct(self):
        def full(c,d,s):
            for _ in range(mic.MAX_QUEUE):d.feed()
            with self.assertRaises(Abort):d.feed()
        self._run_fault("callback_queue_full",full)
        def contention(c,d,s):
            raised=[]
            def feed():
                try:d.feed()
                except Abort:raised.append(True)
            with c._cond:
                thread=threading.Thread(target=feed);thread.start();thread.join(.5)
                self.assertFalse(thread.is_alive(),"callback still refuses lock contention promptly")
            self.assertEqual(raised,[True])
        self._run_fault("callback_reader_busy",contention)

    def test_driver_finished_and_already_read_frame_currentness_loss(self):
        self._run_fault("driver_finished",lambda c,d,s:d.cfg["finished_callback"]())
        def after_read(c,scope,d,real):
            d.feed()
            frame=real(c,scope,0)
            self.assertIsInstance(frame,mic.SequenceFrame)
            d.cfg["finished_callback"]()
            return frame
        self._run_fault("driver_finished",reader_fault=after_read)

    def test_sequence_reader_original_format_history_order_length_and_conversion_guards(self):
        def format_changed(c,d,s):d.samplerate=48000
        def gap(c,d,s):
            d.feed()
            with c._cond:
                a,b,z,n=c._queue.popleft();c._queue.append((a,b,z,n+1))
        def byte_length(c,d,s):
            d.feed()
            with c._cond:
                a,b,z,n=c._queue.popleft();c._queue.append((a,b[:-2],z,n))
        def convert(c,d,s):
            d.feed()
            def fail(_):raise ValueError("/fictional/private conversion message")
            c._conversion.convert=fail
        for expected,inject in (("sequence_format_or_history",format_changed),("sequence_order",gap),
                                ("sequence_byte_count",byte_length),("sequence_conversion",convert)):
            with self.subTest(expected=expected):self._run_fault(expected,inject)

    def test_unknown_does_not_guess_from_unrelated_later_fault_or_exception_text(self):
        def generic(c,scope,d,real):
            try:d.feed(status=_Status(True))
            except Abort:pass
            raise RuntimeError("fixture error; not an authenticated MicError cause")
        self._run_fault("unknown",reader_fault=generic)
        def mismatched(c,scope,d,real):return SimpleNamespace(scope=scope)
        self._run_fault("reader_frame_contract",reader_fault=mismatched)
        self._run_fault(None,lambda c,d,s:s.stop("withdrawn"))

    def test_public_termination_white_list_content_and_retirement(self):
        from desktop.qa.native_continuous_dsh import _local_source_diagnostic
        for raw,want in [
            (dict(retireReason="capture_failed",captureFailureKind="callback_input_overflow"),"callback_input_overflow"),
            (dict(retireReason="capture_failed",captureFailureKind="unknown"),"unknown"),
            (dict(retireReason="capture_failed",captureFailureKind="/fictional/private"),None),
            (dict(retireReason="capture_failed",captureFailureKind=True),None),
            (dict(retireReason="withdrawn",captureFailureKind="callback_queue_full"),None),
            (dict(retireReason="release_unknown",captureFailureKind="callback_status"),None),
        ]:
            result=_local_source_diagnostic(SimpleNamespace(diagnostic_view=lambda:raw))
            self.assertEqual(result["captureFailureKind"],want)
            self.assertNotIn("fictional",repr(result))

if __name__=="__main__":unittest.main()
