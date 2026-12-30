"""PortAudio fixture: no real microphone is opened by these tests."""
from array import array
import math
from types import SimpleNamespace
import time
import threading
import unittest
from unittest.mock import patch
from . import mic

class Abort(Exception): pass

class PortAudio:
    CallbackAbort=Abort
    def __init__(self, rate=16000):
        self.rate=rate
        self.did=[]
        self.stream=None
        self.time=30.0
        self.open_hook=None;self.start_hook=None;self.fail_close=False
        self.closed=False
    def query_devices(self,*,kind):
        self.did.append(("query",kind))
        return {"index":7,"max_input_channels":2,"default_samplerate":self.rate}
    def check_input_settings(self,**kw):
        self.did.append(("check",kw))
    def RawInputStream(self,**kw):
        self.did.append(("open",kw));self.cfg=kw
        self.samplerate=kw["samplerate"]
        if self.open_hook: self.open_hook()
        self.stream=self
        return self
    def start(self):
        self.did.append(("start",None))
        if self.start_hook: self.start_hook()
    def abort(self):
        self.did.append(("abort",None));self.cfg["finished_callback"]()
    def close(self, ignore_errors=True):
        self.did.append(("close",None))
        # Match sounddevice: the Python handle looks closed even after a driver error.
        self.closed=True
        if self.fail_close and not ignore_errors:
            raise OSError("private fixture driver details")
    def feed(self,data=None,frames=None,status=False,adc=None):
        if frames is None: frames=self.cfg["blocksize"]
        if data is None: data=bytes(frames*2)
        return self.cfg["callback"](data,frames,SimpleNamespace(inputBufferAdcTime=adc),status)
    def names(self): return [stage for stage,_ in self.did]

class Scope(unittest.TestCase):
    def setUp(self): self.p=PortAudio()
    def open(self,**kw):
        with patch.object(mic.importlib,"import_module",return_value=self.p):
            c=mic.Capture.start(authorized=True,**kw)
        self.addCleanup(c.close)
        return c
    def test_without_consent_no_module_loading(self):
        with patch.object(mic.importlib,"import_module") as loader:
            for no in (None,0,1,"yes",False):
                with self.assertRaises(mic.MicrophoneUnavailable): mic.Capture.start(authorized=no)
            loader.assert_not_called()
    def test_pre_cancel_no_module_loading(self):
        e=threading.Event();e.set()
        with patch.object(mic.importlib,"import_module") as loader, self.assertRaises(mic.MicrophoneClosed):
            mic.Capture.start(authorized=True,cancelled=e)
        loader.assert_not_called()
    def test_late_permission_or_start(self):
        for hook,need in (("open_hook",["query","check","open","abort","close"]),
                          ("start_hook",["query","check","open","start","abort","close"])):
            with self.subTest(hook=hook):
                e=threading.Event()
                self.p=PortAudio();setattr(self.p,hook,e.set)
                with patch.object(mic.importlib,"import_module",return_value=self.p), self.assertRaises(mic.MicrophoneClosed):
                    mic.Capture.start(authorized=True,cancelled=e)
                self.assertEqual(self.p.names(),need)
    def test_explicit_90s_local_wake_capture_cannot_become_timed_point_or_legacy(self):
        now=time.monotonic()
        with patch.object(mic.importlib,"import_module") as loader:
            for kwargs in (dict(seconds=90),dict(seconds=91,local_ordered_wake=True,cancelled=threading.Event(),request_deadline=now+90),
                           dict(seconds=90,local_ordered_wake=True,stamp_frames=True,cancelled=threading.Event(),request_deadline=now+90),
                           dict(seconds=90,local_ordered_wake=True)):
                with self.assertRaises(ValueError):mic.Capture.start(authorized=True,**kwargs)
            loader.assert_not_called()
        c=self.open(seconds=90,local_ordered_wake=True,cancelled=threading.Event(),request_deadline=now+90)
        for other in (c.arm_timed,lambda:c.arm_timed(pointing=True),c.arm_followup,c.check_passive_current,lambda:c.read_chunk(0)):
            with self.assertRaises(mic.MicrophoneUnavailable):other()
        scope=c.arm_sequence(local_text_only=True)
        self.p.feed(data=bytes(960),adc=None)
        self.assertIs(type(c.read_sequence(scope,0)),mic.SequenceFrame)
        self.assertGreater(c._deadline-now,80)
        self.assertFalse(c.point_scope_is_live(scope))
        self.assertEqual(self.p.names().count("open"),1)
        c.close();self.assertEqual(self.p.names().count("close"),1)

    def test_pinned_default_only_and_exact_frame(self):
        c=self.open()
        self.assertEqual(self.p.cfg["device"],7)
        self.assertEqual(self.p.cfg["channels"],1)
        self.assertEqual(self.p.cfg["samplerate"],16000)
        self.assertEqual(self.p.cfg["dtype"],"int16")
        self.assertIsNone(c.read_chunk(0))
        data=b"\x01\xff"*480;self.p.feed(data)
        self.assertEqual(c.read_chunk(0),data)
        c.close();c.close()
        self.assertTrue(self.p.closed)
        self.assertEqual(self.p.names().count("close"),1)
        self.assertFalse(mic.Capture._active.locked())
    def test_followup_rejects_backlog_late_old_frames_and_missing_time(self):
        c = self.open()
        stale = b"\x01\xff" * 480
        fresh = b"\x45\x23" * 480
        self.p.feed(stale, adc=29.90)
        c.arm_followup()
        self.p.feed(stale, adc=29.99)  # crosses the boundary; reject entire block
        self.p.feed(stale, adc=None)
        self.p.feed(stale, adc=float("nan"))
        self.p.feed(fresh, adc=30.0)
        self.assertEqual(c.read_chunk(0), fresh)
        self.assertIsNone(c.read_chunk(0))
        c.request_stop()
        with self.assertRaises(mic.MicrophoneClosed):
            c.arm_followup()

    def test_followup_does_not_guess_invalid_stream_clock(self):
        c = self.open()
        self.p.time = float("nan")
        with self.assertRaises(mic.MicrophoneUnavailable):
            c.arm_followup()

    def test_timed_frames_drop_backlog_and_overlap_and_keep_native_sample_boundaries(self):
        c=self.open()
        stale=b"\x01\xff"*480
        fresh=b"\x45\x23"*480
        self.p.feed(stale,adc=29.91)
        window=c.arm_timed()
        self.assertEqual(window.floor_s,30.0)
        self.p.feed(stale,adc=29.99)  # old start, crosses scope floor
        self.p.feed(stale,adc=30.0)   # equality is not a proven post-arm sample
        self.p.feed(fresh,adc=30.015)
        self.p.feed(fresh,adc=30.045)
        # Read time and delivery time can change; neither rewrites ADC time.
        self.p.time=38.0
        a,b=c.read_timed(window,0),c.read_timed(window,0)
        self.assertIs(a.scope,window)
        self.assertIs(a.scope.capture_key,b.scope.capture_key)
        self.assertEqual((a.start_s,b.start_s),(30.015,30.045))
        self.assertAlmostEqual(a.end_s,a.start_s+480/16000)
        self.assertAlmostEqual(b.end_s,b.start_s+480/16000)
        self.assertEqual(window.input_rate,16000)
        for frame in (a,b):
            self.assertEqual((frame.start_s,frame.end_s),(frame.support_start_s,frame.support_end_s))
        self.assertEqual((a.pcm,b.pcm),(fresh,fresh))
        self.assertNotIn("capture_key", repr(window))
        self.assertNotIn(repr(window.capture_key), repr(a))
        self.assertNotIn("pcm=", repr(a))
        self.assertNotIn(repr(fresh), repr(a))
        self.assertIsNone(c.read_timed(window,0))
        self.assertTrue(c.timed_scope_is_live(window))
        c.request_stop()
        self.assertFalse(c.timed_scope_is_live(window))
        with self.assertRaises(mic.MicrophoneClosed): c.read_timed(window,0)

    def test_arm_prunes_full_old_queue_so_first_fresh_frame_can_enter(self):
        c=self.open()
        for k in range(mic.MAX_QUEUE):
            self.p.feed(adc=29.5+k*.030)
        scope=c.arm_timed()
        self.p.feed(adc=30.015)
        self.assertEqual(c.read_timed(scope,0).start_s,30.015)

    def test_timed_reader_wait_remains_exclusive_and_mute_immediately_wakes_it(self):
        c=self.open();scope=c.arm_timed()
        got=[]
        def read():
            try: got.append(c.read_timed(scope,.8))
            except mic.MicrophoneClosed: got.append("muted")
        t=threading.Thread(target=read)
        t.start()
        try:
            until=time.monotonic()+.2
            while not c._read_lock.locked() and time.monotonic()<until:
                time.sleep(.001)
            self.assertTrue(c._read_lock.locked())
            with self.assertRaises(mic.MicError): c.read_timed(scope,0)
            with self.assertRaises(mic.MicError): c.read_chunk(0)
            with self.assertRaises(mic.MicError): c.arm_timed()
        finally:
            c.request_stop()
            t.join(.3)
        self.assertFalse(t.is_alive())
        self.assertEqual(got,["muted"])

    def test_timed_initial_gap_missing_and_bad_timestamps_fail_closed(self):
        for adc in (None, float("nan"), True, -1, float("inf"), 10**320, 30.04):
            with self.subTest(adc=adc):
                self.p=PortAudio();c=self.open()
                try:
                    window=c.arm_timed()
                    self.p.feed(adc=adc);self.p.feed(adc=30.01)
                    with self.assertRaises(mic.MicrophoneUnavailable): c.read_timed(window,0)
                    self.assertFalse(c.timed_scope_is_live(window))
                    with self.assertRaises(mic.MicrophoneUnavailable): c.read_timed(window,0)
                    with self.assertRaises(mic.MicError): c.arm_timed()
                finally: c.close()

    def test_timed_out_of_order_overlapping_duplicate_or_missing_sample_closes_window(self):
        for invalid in (29.99,30.0,30.012,30.034,30.042+1/16000,None):
            with self.subTest(invalid=invalid):
                self.p=PortAudio();c=self.open()
                try:
                    scope=c.arm_timed()
                    self.p.feed(adc=30.012)
                    self.assertEqual(c.read_timed(scope,0).start_s,30.012)
                    self.p.feed(adc=invalid)
                    with self.assertRaises(mic.MicrophoneUnavailable): c.read_timed(scope,0)
                    self.assertFalse(c.timed_scope_is_live(scope))
                finally: c.close()

    def test_timed_is_exclusive_and_old_scope_cannot_read_replacement_device(self):
        c=self.open();scope=c.arm_timed()
        forged=mic.TimedScope(scope.capture_key,scope.floor_s)
        with self.assertRaises(mic.MicrophoneUnavailable): c.read_timed(forged,0)
        self.assertFalse(c.timed_scope_is_live(forged))
        with self.assertRaises(mic.MicrophoneUnavailable): c.read_chunk(0)
        with self.assertRaises(mic.MicError): c.arm_followup()
        c.close()
        self.p=PortAudio();other=self.open();replacement=other.arm_timed()
        self.assertIsNot(scope.capture_key,replacement.capture_key)
        self.p.feed(adc=30.012)
        with self.assertRaises(mic.MicrophoneUnavailable): other.read_timed(scope,0)
        self.assertIs(other.read_timed(replacement,0).scope,replacement)

    def test_unaudited_or_mismatched_rate_declines_timed_without_changing_legacy(self):
        for configured,reported in ((96000,96000),(16000,48000),(48000,16000),(16000,None)):
            with self.subTest(configured=configured,reported=reported):
                self.p=PortAudio(configured);c=self.open()
                try:
                    self.p.samplerate=reported
                    with self.assertRaises(mic.MicrophoneUnavailable): c.arm_timed()
                    self.p.feed()
                    self.assertEqual(c.read_chunk(0),bytes(960))
                finally: c.close()

    def test_direct_callback_startup_floor_and_real_overflow_remain_fail_closed(self):
        c=self.open()
        # Private synthetic mode fixture; real activation integration tests
        # separately exercise Capture.start's exact direct lease claim.
        c._ordered_direct_only=True
        self.p.feed()
        scope=c.arm_sequence(local_text_only=True)
        with c._cond:
            c._queue.append((None,bytes(mic.BYTES_PER_CHUNK),None,scope.floor))
        self.p.feed()
        self.assertEqual(c.read_sequence(scope,0).sequence,scope.floor+1)
        for _ in range(mic.MAX_DIRECT_QUEUE):self.p.feed()
        with self.assertRaises(Abort):self.p.feed()
        self.assertEqual(c.failure_observation(),"callback_queue_full")
        with self.assertRaises(mic.MicrophoneOverflow):c.read_sequence(scope,0)

    def test_ordered_sequence_is_never_timed_or_legacy_and_scope_cannot_be_forged(self):
        self.p=PortAudio(44100);c=self.open()
        self.p.time=0
        self.p.feed(b"\x41\x55"*1323,adc=None) # startup backlog
        with self.assertRaises(mic.MicrophoneUnavailable):c.arm_sequence()
        scope=c.arm_sequence(local_text_only=True)
        self.assertIs(type(scope),mic.SequenceScope)
        self.assertEqual(scope.floor,1)
        with self.assertRaises(mic.MicError):c.arm_timed()
        with self.assertRaises(mic.MicError):c.arm_followup()
        with self.assertRaises(mic.MicrophoneUnavailable):c.read_chunk(0)
        with self.assertRaises(mic.MicrophoneUnavailable):c.read_timed(scope,0)
        with self.assertRaises(mic.MicrophoneUnavailable):c.seal_timed(scope)
        self.assertFalse(c.point_scope_is_live(scope));self.assertFalse(c.timed_scope_is_live(scope))
        forged=mic.SequenceScope(scope.capture_key,scope.floor,scope.input_rate)
        with self.assertRaises(mic.MicrophoneUnavailable):c.read_sequence(forged,0)
        self.assertFalse(c.sequence_scope_is_live(forged))
        self.assertIsNone(c.read_sequence(scope,0))
        self.p.feed(adc=None);a=c.read_sequence(scope,0)
        self.assertIs(type(a),mic.SequenceFrame);self.assertEqual(a.pcm,bytes(960))
        self.assertEqual((a.sequence,a.support_first,a.support_last),(2,2,2))
        self.p.feed(adc=-5);b=c.read_sequence(scope,0)
        self.assertEqual((b.sequence,b.support_first,b.support_last),(3,2,3))
        self.assertFalse(hasattr(a,"start_s"))
        c.close();self.assertFalse(c.sequence_scope_is_live(scope))

    def test_no_automatic_ordered_fallback_after_timed_or_legacy_attempt(self):
        for prior in ("timed_failed","timed","legacy","followup","ordered_failed"):
            with self.subTest(prior=prior):
                self.p=PortAudio(44100);c=self.open()
                try:
                    if prior=="timed_failed":
                        self.p.time=0
                        with self.assertRaises(mic.MicrophoneUnavailable):c.arm_timed()
                    elif prior=="timed":c.arm_timed()
                    elif prior=="legacy":c.read_chunk(0)
                    elif prior=="followup":c.arm_followup()
                    else:
                        self.p.samplerate=48000
                        with self.assertRaises(mic.MicrophoneUnavailable):c.arm_sequence(local_text_only=True)
                        self.p.samplerate=44100
                        with self.assertRaises(mic.MicError):c.arm_timed()
                        with self.assertRaises(mic.MicrophoneUnavailable):c.read_chunk(0)
                    with self.assertRaises(mic.MicrophoneUnavailable):c.arm_sequence(local_text_only=True)
                finally:c.close()

    def test_contended_mode_attempt_also_latches_without_later_fallback(self):
        for mode in ("timed","ordered"):
            with self.subTest(mode=mode):
                self.p=PortAudio(44100);c=self.open()
                try:
                    c._read_lock.acquire()
                    try:
                        with self.assertRaises(mic.MicError):
                            if mode=="timed":c.arm_timed()
                            else:c.arm_sequence(local_text_only=True)
                    finally:c._read_lock.release()
                    if mode=="timed":
                        with self.assertRaises(mic.MicrophoneUnavailable):c.arm_sequence(local_text_only=True)
                    else:
                        with self.assertRaises(mic.MicrophoneUnavailable):c.arm_timed()
                        with self.assertRaises(mic.MicrophoneUnavailable):c.read_chunk(0)
                finally:c.close()

    def test_ordered_seq_gap_or_status_or_wrong_format_withdraw(self):
        for fault in ("drop","count","status","format","history"):
            with self.subTest(fault=fault):
                self.p=PortAudio(44100);c=self.open();scope=c.arm_sequence(local_text_only=True)
                try:
                    self.p.feed(adc=None);self.assertIsNotNone(c.read_sequence(scope,0))
                    if fault=="drop":
                        self.p.feed(adc=None);c._queue.popleft();self.p.feed(adc=None)
                    elif fault in ("count","status"):
                        with self.assertRaises(Abort):
                            self.p.feed(frames=1322 if fault=="count" else 1323,status=fault=="status")
                    else:
                        if fault=="format":self.p.samplerate=48000
                        else:c._conversion.history.pop()
                        self.p.feed(adc=None)
                    with self.assertRaises(mic.MicError):c.read_sequence(scope,0)
                    self.assertFalse(c.sequence_scope_is_live(scope))
                    self.assertIsNone(c._sequence_history)
                finally:c.close()

    def test_44100_rational_support_no_old_history_and_no_point_upgrade(self):
        self.p=PortAudio(44100);c=self.open()
        loud=(array("h",[24000])*1323).tobytes()
        self.p.feed(loud);c.read_chunk(0)
        self.assertEqual(set(c._conversion.history),{24000})
        with self.assertRaises(mic.MicrophoneUnavailable): c.arm_timed(pointing=True)
        scope=c.arm_timed()
        self.assertFalse(c.point_scope_is_live(scope))
        self.assertEqual((scope.input_rate, c._conversion.timed_support_shape()),(44100,(30,1321)))
        self.assertEqual(c._conversion.rows[479][0],1320)
        self.p.feed(loud,adc=29.99)
        raw=(array("h",[0])*1321+array("h",[30000,-30000])).tobytes()
        self.p.feed(raw,adc=30.01)
        a=c.read_timed(scope,0)
        self.assertEqual(a.pcm,bytes(960))
        self.assertEqual(a.support_start_s,a.start_s)
        self.assertAlmostEqual(a.support_end_s,30.01+1321/44100,places=11)
        self.assertLess(a.support_end_s,a.end_s)
        # Driver timestamps have existing sub-microsecond rounding tolerance.
        self.p.feed(adc=30.04+4e-7)
        b=c.read_timed(scope,0)
        self.assertNotEqual(b.pcm[:24],bytes(24))
        self.assertEqual(b.pcm[24:],bytes(936))
        self.assertAlmostEqual(b.support_start_s,30.01+1293/44100,places=11)
        self.assertGreater(b.start_s-30/44100-b.support_start_s,3e-7)
        self.assertAlmostEqual(b.support_end_s,b.start_s+1321/44100,places=11)
        self.assertEqual((a.end_s,b.start_s),(30.01+.03,30.04+4e-7))
        c.seal_timed(scope);self.assertIsNone(c._timed_history)

    def test_44100_bad_adc_history_rate_or_shape_refuses_without_another_frame(self):
        for fault in ("no_adc","gap","overlap","old","drift","history","rate","rows"):
            with self.subTest(fault=fault):
                self.p=PortAudio(44100);c=self.open();scope=c.arm_timed()
                try:
                    self.p.feed(adc=30.011);self.assertIsNotNone(c.read_timed(scope,0))
                    adc={"no_adc":None,"gap":30.041+1/44100,
                         "overlap":30.041-1/44100,"old":29.995,
                         "drift":30.041+2e-6}.get(fault,30.041)
                    if fault=="history": c._conversion.history.pop()
                    if fault=="rate": self.p.samplerate=48000
                    if fault=="rows": c._conversion.rows=tuple(list(c._conversion.rows))
                    self.p.feed(adc=adc)
                    with self.assertRaises(mic.MicrophoneUnavailable): c.read_timed(scope,0)
                    self.assertFalse(c.timed_scope_is_live(scope))
                    self.assertEqual(c._conversion.history,[0]*30)
                    self.assertIsNone(c._timed_history)
                    with self.assertRaises(mic.MicrophoneUnavailable): c.read_timed(scope,0)
                finally:c.close()

    def test_44100_wrong_phase_or_index_is_not_an_audited_converter(self):
        for fault in ("phase","index","frame_count"):
            with self.subTest(fault=fault):
                self.p=PortAudio(44100);c=self.open()
                try:
                    conv=c._conversion;rows=list(conv.rows);index,taps=rows[1]
                    if fault=="phase":rows[1]=(index,rows[0][1]) # same length, wrong rational phase
                    elif fault=="index":rows[1]=(index+1,taps)
                    else:conv.frames-=1
                    conv.rows=tuple(rows)
                    self.assertIsNone(conv.timed_support_shape())
                    with self.assertRaises(mic.MicrophoneUnavailable):c.arm_timed()
                finally:c.close()

    def test_44100_bad_callback_sample_count_does_not_start_or_continue_timed(self):
        self.p=PortAudio(44100);c=self.open();scope=c.arm_timed()
        self.p.feed(adc=30.012);self.assertIsNotNone(c.read_timed(scope,0))
        with self.assertRaises(Abort):self.p.feed(frames=1322,adc=30.042)
        with self.assertRaises(mic.MicrophoneOverflow):c.read_timed(scope,0)
        self.assertFalse(c.timed_scope_is_live(scope))

    def test_44100_rational_filter_rejects_10khz_alias(self):
        conv=mic.Conversion(44100)
        raw=array("h",[round(18000*math.sin(2*math.pi*10000*i/44100)) for i in range(1323)])
        conv.convert(raw.tobytes());out=array("h");out.frombytes(conv.convert(raw.tobytes()))
        if mic.sys.byteorder!="little":out.byteswap()
        self.assertLess((sum(x*x for x in out)/len(out))**.5,500)

    def test_48k_arm_clears_legacy_fir_history_and_discards_overlapping_loud_block(self):
        self.p=PortAudio(48000)
        c=self.open()
        loud=(array("h",[24000])*1440).tobytes()
        self.p.feed(loud)
        self.assertNotEqual(c.read_chunk(0),bytes(960))  # legacy seeded actual filter history
        self.assertEqual(set(c._conversion.history),{24000})
        self.p.feed(loud,adc=29.95)
        scope=c.arm_timed()
        self.assertEqual(scope.input_rate,48000)
        self.assertEqual(set(c._conversion.history),{0})
        self.p.feed(loud,adc=29.99)  # late old input crossing the boundary
        self.p.feed(adc=30.01)
        frame=c.read_timed(scope,0)
        self.assertEqual(frame.pcm,bytes(960))
        self.assertEqual((frame.start_s,frame.end_s),(30.01,30.01+1440/48000))
        self.assertEqual(frame.support_start_s,frame.start_s)
        self.assertAlmostEqual(frame.support_end_s,frame.start_s+1438/48000,places=11)
        self.assertLess(frame.support_end_s,frame.end_s)

    def test_48k_support_carries_only_verified_prior_tail_using_prior_adc_time(self):
        self.p=PortAudio(48000)
        c=self.open()
        scope=c.arm_timed()
        # Last two samples cannot affect this block (last output reads
        # through index 1437), but can affect the start of the next one.
        raw=(array("h",[0])*1438 + array("h",[30000,-30000])).tobytes()
        first_adc=30.01
        self.p.feed(raw,adc=first_adc)
        a=c.read_timed(scope,0)
        self.assertEqual(a.pcm,bytes(960))
        second_adc=first_adc+.03+4e-7  # allowed driver numeric tolerance, never synthesize time
        self.p.feed(adc=second_adc)
        b=c.read_timed(scope,0)
        self.assertNotEqual(b.pcm[:24],bytes(24))
        self.assertEqual(b.pcm[24:],bytes(936))
        self.assertEqual((b.start_s,b.end_s),(second_adc,second_adc+.03))
        self.assertAlmostEqual(b.support_start_s,first_adc+1410/48000,places=11)
        self.assertGreater(second_adc-30/48000-b.support_start_s,3e-7)
        self.assertGreater(b.support_start_s,scope.floor_s)
        self.assertAlmostEqual(b.support_end_s,second_adc+1438/48000,places=11)
        self.assertLess(b.support_end_s,b.end_s)

    def test_48k_never_supplies_fir_history_across_a_missing_sample_or_adc_timestamp(self):
        for invalid in (None,30.041+1/48000,30.041-1/48000,29.995):
            with self.subTest(invalid=invalid):
                self.p=PortAudio(48000)
                c=self.open()
                try:
                    scope=c.arm_timed()
                    self.p.feed(adc=30.011)
                    self.assertIsNotNone(c.read_timed(scope,0))
                    self.p.feed(adc=invalid)
                    with self.assertRaises(mic.MicrophoneUnavailable): c.read_timed(scope,0)
                    self.assertFalse(c.timed_scope_is_live(scope))
                    self.assertEqual(set(c._conversion.history),{0})
                    with self.assertRaises(mic.MicrophoneUnavailable): c.read_timed(scope,0)
                finally: c.close()

    def test_timed_rejects_imprecise_clock_without_restricting_legacy_clock_origin(self):
        c=self.open()
        self.p.time=2.0**40  # representable legacy clock; ULP too coarse to prove timing
        with self.assertRaises(mic.MicrophoneUnavailable): c.arm_timed()
        c.arm_followup()
        self.p.feed(adc=self.p.time+.010)
        self.assertEqual(c.read_chunk(0),bytes(960))

    def test_timed_clock_invalid_and_converter_history_cleared_at_valid_floor(self):
        c=self.open()
        c._conversion.history=[142]*30
        self.p.time=float("nan")
        with self.assertRaises(mic.MicrophoneUnavailable): c.arm_timed()
        self.p.time=30.0
        self.assertEqual(c.arm_timed().floor_s,30.0)
        self.assertEqual(c._conversion.history,[0]*30)

    def test_timed_disconnect_invalidates_after_returned_frame_and_wakes_waiting_reader(self):
        c=self.open();scope=c.arm_timed()
        self.p.feed(adc=30.012)
        self.assertIsNotNone(c.read_timed(scope,0))
        entered=threading.Event();faults=[]
        def read():
            entered.set()
            try: c.read_timed(scope,.40)
            except mic.MicrophoneUnavailable: faults.append("unavailable")
        t=threading.Thread(target=read)
        t.start()
        self.assertTrue(entered.wait(.2))
        self.p.cfg["finished_callback"]()
        t.join(.3)
        self.assertFalse(t.is_alive())
        self.assertEqual(faults,["unavailable"])
        self.assertFalse(c.timed_scope_is_live(scope))

    def test_cancel_discards_queue_and_late_driver(self):
        c=self.open();self.p.feed();c.request_stop()
        with self.assertRaises(mic.MicrophoneClosed): c.read_chunk(0)
        with self.assertRaises(Abort): self.p.feed()
        self.assertEqual(self.p.names()[-1],"start")  # gating != device closed
        c.close();self.assertEqual(self.p.names()[-1],"close")
    def test_cancel_wakes_reader(self):
        c=self.open();err=[];entered=threading.Event()
        def read():
            entered.set()
            try: c.read_chunk(1)
            except mic.MicrophoneClosed: err.append("closed")
        t=threading.Thread(target=read);t.start()
        self.assertTrue(entered.wait(.3));c.request_stop();t.join(.3)
        self.assertFalse(t.is_alive());self.assertEqual(err,["closed"])
    def test_timeout_stops_generation(self):
        c=self.open(seconds=.01)
        with self.assertRaises(mic.MicrophoneClosed): c.read_chunk(.20)
        with self.assertRaises(Abort): self.p.feed()
    def test_timestamped_callback_never_waits_for_reader(self):
        capture = self.open(stamp_frames=True)
        self.p.feed()
        aborted = threading.Event()

        def deliver():
            try:
                self.p.feed()
            except Abort:
                aborted.set()

        with capture._cond:
            worker = threading.Thread(target=deliver)
            worker.start()
            self.assertTrue(aborted.wait(1))
        worker.join(1)
        with self.assertRaises(mic.MicrophoneOverflow):
            capture.read_chunk(0)

    def test_followup_prunes_proven_old_slots_before_next_callback(self):
        c = self.open()
        for i in range(mic.MAX_QUEUE):
            self.p.feed(adc=29.50 + i * .030)
        c.arm_followup()
        fresh = b'\x09\x00' * 480
        self.p.feed(fresh, adc=30.01)
        self.assertEqual(c.read_chunk(0), fresh)
        self.assertIsNone(c.read_chunk(0))

    def test_followup_prunes_only_known_old_and_keeps_floor_frame(self):
        c = self.open()
        for i in range(mic.MAX_QUEUE - 2):
            self.p.feed(adc=29.50 + i * .030)
        floor, fresh = b'\x07\x00' * 480, b'\x09\x00' * 480
        self.p.feed(adc=None)
        self.p.feed(floor, adc=30.0)
        c.arm_followup()
        self.p.feed(fresh, adc=30.03)
        self.assertIsNone(c._queue[0][0])  # unknown time is not pruned as old
        self.assertEqual(c.read_chunk(0), floor)
        self.assertEqual(c.read_chunk(0), fresh)
        self.assertIsNone(c.read_chunk(0))

    def test_followup_arm_never_recovers_a_prior_capture_overflow(self):
        c = self.open()
        for i in range(mic.MAX_QUEUE):
            self.p.feed(adc=29.00 + i * .030)
        with self.assertRaises(Abort):
            self.p.feed(adc=29.49)
        with self.assertRaises(mic.MicrophoneOverflow):
            c.arm_followup()
        with self.assertRaises(mic.MicrophoneOverflow):
            c.read_chunk(0)

    def test_followup_full_fresh_queue_still_overflows(self):
        c = self.open()
        for i in range(mic.MAX_QUEUE):
            self.p.feed(adc=30.00 + i * .030)
        c.arm_followup()
        with self.assertRaises(Abort):
            self.p.feed(adc=30.48)
        with self.assertRaises(mic.MicrophoneOverflow):
            c.read_chunk(0)

    def test_overflow_rejects_entire_turn(self):
        c=self.open()
        for _ in range(mic.MAX_QUEUE): self.p.feed()
        with self.assertRaises(Abort): self.p.feed()
        with self.assertRaises(mic.MicrophoneOverflow): c.read_chunk(0)
    def test_driver_discontinuity(self):
        for cause in ({"frames":240},{"status":True},{"data":b"x"}):
            with self.subTest(cause=cause):
                self.p=PortAudio();capture=self.open()
                try:
                    with self.assertRaises(Abort): self.p.feed(**cause)
                    with self.assertRaises(mic.MicrophoneOverflow): capture.read_chunk(0)
                finally: capture.close()
    def test_disconnect_cannot_return_an_old_frame(self):
        c=self.open();self.p.feed()
        self.p.cfg["finished_callback"]()
        with self.assertRaises(mic.MicrophoneUnavailable): c.read_chunk(0)
    def test_unconfirmed_close_never_retries_or_allows_overlap(self):
        # Failure intentionally retains the slot; isolate it from other tests.
        self.enterContext(patch.object(mic.Capture,"_active",threading.Lock()))
        with patch.object(mic.importlib,"import_module",return_value=self.p):
            c=mic.Capture.start(authorized=True)
            self.p.fail_close=True
            with self.assertRaisesRegex(mic.MicrophoneTeardownError,"未确认") as error:
                c.close()
            self.assertNotIn("private fixture",str(error.exception))
            self.assertTrue(self.p.closed)  # the wrapper flag is not a device receipt
            self.p.fail_close=False
            with self.assertRaises(mic.MicrophoneTeardownError): c.close()
            with self.assertRaises(mic.MicrophoneUnavailable): mic.Capture.start(authorized=True)
        self.assertEqual(self.p.names().count("close"),1)
        self.assertEqual(self.p.names().count("open"),1)
        with self.assertRaises(mic.MicrophoneClosed): c.read_chunk(0)
    def test_default_native_rates_and_resampling_continuity(self):
        for rate in (44100,48000,96000):
            with self.subTest(rate=rate):
                self.p=PortAudio(rate);c=self.open()
                try:
                    buffer=array("h",[8000]) * self.p.cfg["blocksize"]
                    self.p.feed(buffer.tobytes());self.assertEqual(len(c.read_chunk(0)),960)
                    self.p.feed(buffer.tobytes());out=array("h");out.frombytes(c.read_chunk(0))
                    if mic.sys.byteorder!="little": out.byteswap()
                    self.assertEqual(set(out),{8000})
                finally: c.close()
    def test_resampler_rejects_10khz_alias(self):
        conv=mic.Conversion(48000)
        source=array("h",[round(18000*math.sin(2*math.pi*10000*i/48000)) for i in range(1440)])
        conv.convert(source.tobytes());out=array("h");out.frombytes(conv.convert(source.tobytes()))
        if mic.sys.byteorder!="little": out.byteswap()
        rms=(sum(x*x for x in out)/len(out))**.5
        self.assertLess(rms,500)

if __name__=="__main__": unittest.main()

