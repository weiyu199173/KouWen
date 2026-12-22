"""Actual timed Capture + Host worker and receipt, with mocked PortAudio only."""
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from .assistant import Assistant
from .execution.calculator import _run
from .host import Host
from .test_host_deliberate_stop import _BlockedNative
from .voice import mic
from .voice.scoped_stop import ScopedVoiceStop
from .voice.test_mic import Abort, PortAudio

LOUD = b"\x84\x03" * 480


def wait(test, timeout=2):
    end = time.monotonic()+timeout
    while time.monotonic()<end:
        if test(): return
        time.sleep(.0005)
    raise AssertionError("fixture timed out")


class HostScopedStopTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.drivers=[]
        self.now=10.0
        self.host=Host(Assistant(Path(temp.name)/"local.sqlite3"),self._execute)
        self.addCleanup(self._release)

    def _execute(self,a,op,b,*,approved,cancelled,on_event):
        return _run(a,op,b,approved,cancelled,on_event,lambda:self.drivers[-1])

    def _release(self):
        for driver in self.drivers: driver.release.set()
        if self.host._worker is not None: self.host._worker.join(2)

    def _stage_task(self):
        self.assertTrue(self.host.command({"kind":"text","text":"算 38×22"}))
        return self.host.snapshot()["taskId"]

    def _act(self,tid=None):
        d=_BlockedNative()
        self.drivers.append(d)
        tid=tid or self._stage_task()
        self.assertTrue(self.host.approve(tid))
        self.assertTrue(d.entered.wait(1))
        return tid,d

    def _finished(self,driver):
        driver.release.set()
        self.host._worker.join(2)
        self.assertTrue(driver.closed.is_set())

    def _capture(self,decoder=lambda _:"立即停止", *, rate=16000):
        port=PortAudio(rate)
        with patch.object(mic.importlib,"import_module",return_value=port):
            capture=mic.Capture.start(authorized=True)
        self.addCleanup(capture.close)
        return ScopedVoiceStop(self.host,capture,decoder,clock=lambda:self.now),capture,port

    def _worker(self,bridge,capture,*,wait_for_arm=True):
        result=[]
        thread=threading.Thread(target=lambda:result.append(bridge.run_on_worker()),daemon=True)
        self.addCleanup(thread.join,2)
        self.addCleanup(capture.request_stop)
        thread.start()
        if wait_for_arm: wait(lambda:capture._timed_scope is not None)
        return thread,result

    def _feed(self,port,capture,*,quiet=30,floor=None):
        time_from_adc=port.time if floor is None else floor
        for i,v in enumerate([True]*12 + [False]*quiet):
            self._feed_in_test_slot(capture,port,b"\x84\x03"*port.cfg["blocksize"] if v else None,
                                    adc=time_from_adc+.01+i*.03)
            wait(lambda:not capture._queue or not capture.timed_scope_is_live(capture._timed_scope))

    @staticmethod
    def _feed_in_test_slot(capture,port,pcm,*,adc):
        # The synthetic happy-path clock advances immediately; do not make it
        # randomly collide with Capture's reader. A separate test below
        # exercises the actual fail-closed callback under a concurrent lock.
        with capture._cond:
            port.feed(pcm,adc=adc)

    def _acting_uncancelled(self,tid):
        self.assertEqual((self.host.snapshot()["phase"],self.host.snapshot()["taskId"]),("acting",tid))
        self.assertFalse(self.host.cancel.is_set())

    def test_exact_visible_approved_task_only_then_real_stop_request_and_receipt(self):
        tid=self._stage_task()
        bridge,capture,port=self._capture()
        self.assertFalse(bridge.arm_from_native_control(tid))  # before approval
        self.assertFalse(self.host.command({"kind":"voice_stop_approval","taskId":tid}))
        self.assertFalse(bridge.run_on_worker())               # no passive arm
        self.assertIsNone(capture._timed_scope)
        tid,driver=self._act(tid)
        self.assertFalse(bridge.arm_from_native_control("f"*24))
        self.assertTrue(bridge.arm_from_native_control(tid))
        self.assertFalse(bridge.arm_from_native_control(tid)) # cannot renew
        worker,result=self._worker(bridge,capture)
        self._feed_in_test_slot(capture,port,LOUD,adc=29.99)  # late overlapping old samples
        self._feed(port,capture)
        worker.join(1)
        self.assertEqual(result,[True])
        self.assertEqual(port.names().count("close"),1)
        state=self.host.snapshot(native=True)
        self.assertEqual((state["phase"],state["taskId"]),("stopping",tid))
        self.assertFalse(state["receipt"] and state["receipt"].get("stopConfirmed"))
        self._finished(driver)
        receipt=self.host.snapshot(native=True)["receipt"]
        self.assertEqual((receipt["taskId"],receipt["status"],receipt["submittedCount"]),(tid,"stopped",0))
        self.assertTrue(receipt["stopConfirmed"])

    def test_real_capture_48k_reaches_same_host_only_with_continuous_post_arm_adc(self):
        for gap in (False,True):
            with self.subTest(gap=gap):
                decoded=[]
                bridge,capture,port=self._capture(lambda _:decoded.append(True) or "立即停止",rate=48000)
                tid,driver=self._act()
                self.assertTrue(bridge.arm_from_native_control(tid))
                worker,result=self._worker(bridge,capture)
                self.assertEqual(capture._timed_scope.input_rate,48000)
                self._feed_in_test_slot(capture,port,b"\x84\x03"*1440,adc=29.999)  # overlapped pre-arm audio
                if gap:
                    self._feed_in_test_slot(capture,port,b"\x84\x03"*1440,adc=30.01)
                    wait(lambda:not capture._queue)
                    self._feed_in_test_slot(capture,port,b"\x84\x03"*1440,adc=30.04+1/48000)
                else:
                    self._feed(port,capture)
                worker.join(1)
                self.assertEqual(result,[not gap])
                self.assertEqual(decoded,[] if gap else [True])
                self.assertEqual(port.names().count("close"),1)
                if gap:
                    self._acting_uncancelled(tid)
                else:
                    self.assertEqual(self.host.snapshot()["phase"],"stopping")
                self._finished(driver)
                if not gap:
                    self.assertEqual(self.host.snapshot()["receipt"]["taskId"],tid)
                    self.assertTrue(self.host.snapshot()["receipt"]["stopConfirmed"])

    def test_before_final_frame_neither_decode_nor_stop(self):
        calls=[]
        bridge,capture,port=self._capture(lambda _:calls.append(1) or "停止")
        tid,_=self._act()
        self.assertTrue(bridge.arm_from_native_control(tid))
        worker,result=self._worker(bridge,capture)
        self._feed(port,capture,quiet=29)
        self.assertEqual(calls,[])
        self._acting_uncancelled(tid)
        bridge.revoke()
        worker.join(1)
        self.assertEqual(result,[False])
        self._acting_uncancelled(tid)

    def test_timed_adc_fault_no_action_or_decode(self):
        for kind in ("missing","gap","disconnect"):
            with self.subTest(kind=kind):
                calls=[]
                bridge,capture,port=self._capture(lambda _:calls.append(1) or "停止")
                tid,driver=self._act()
                self.assertTrue(bridge.arm_from_native_control(tid))
                worker,result=self._worker(bridge,capture)
                self._feed_in_test_slot(capture,port,LOUD,adc=30.01)
                wait(lambda:not capture._queue)
                if kind=="disconnect":
                    port.cfg["finished_callback"]()
                else:
                    self._feed_in_test_slot(capture,port,LOUD,adc=None if kind=="missing" else 30.041)
                worker.join(1)
                self.assertEqual(result,[False])
                self.assertEqual(calls,[])
                self._acting_uncancelled(tid)
                self._finished(driver)

    def test_contended_adc_callback_aborts_without_decoding_or_stopping(self):
        decoded, aborted = [], threading.Event()
        bridge,capture,port=self._capture(lambda _:decoded.append(True) or "立即停止")
        tid,driver=self._act()
        self.assertTrue(bridge.arm_from_native_control(tid))
        worker,result=self._worker(bridge,capture)

        def produce():
            try:
                port.feed(LOUD,adc=30.01)
            except Abort:
                aborted.set()

        with capture._cond:
            producer=threading.Thread(target=produce,daemon=True)
            producer.start()
            self.assertTrue(aborted.wait(1))
        producer.join(1)
        worker.join(1)
        self.assertEqual(result,[False])
        self.assertEqual(decoded,[])
        self._acting_uncancelled(tid)
        self._finished(driver)

    def _blocking_decode(self):
        entered,release=threading.Event(),threading.Event()
        self.addCleanup(release.set)
        def decode(_):
            entered.set()
            if not release.wait(2): raise AssertionError("fixture failed to release decode")
            return "立即停止"
        return decode,entered,release

    def test_disconnect_during_final_decoding_denies_stop_and_confirms_device_close(self):
        decode,entered,release=self._blocking_decode()
        bridge,capture,port=self._capture(decode)
        tid,_=self._act()
        self.assertTrue(bridge.arm_from_native_control(tid))
        worker,result=self._worker(bridge,capture)
        self._feed(port,capture)
        self.assertTrue(entered.wait(1))
        # Malfunction explicitly occurs before final admission.
        port.cfg["finished_callback"]()
        release.set()
        worker.join(1)
        self.assertEqual(result,[False])
        self.assertEqual(port.names().count("close"),1)
        self._acting_uncancelled(tid)

    def test_fault_or_expiry_after_final_audio_prevents_late_action(self):
        for mode in ("PortAudio overrun","lease expiry"):
            with self.subTest(mode=mode):
                self.now=10.0
                decode,entered,release=self._blocking_decode()
                bridge,capture,port=self._capture(decode)
                tid,driver=self._act()
                self.assertTrue(bridge.arm_from_native_control(tid))
                worker,result=self._worker(bridge,capture)
                self._feed(port,capture)
                self.assertTrue(entered.wait(1))
                if mode=="PortAudio overrun":
                    with self.assertRaises(Abort): port.feed(status=True)
                else:
                    self.now+=5
                release.set()
                worker.join(1)
                self.assertEqual(result,[False])
                self._acting_uncancelled(tid)
                self._finished(driver)

    def test_nonexact_final_closes_dedicated_capture_without_stopping(self):
        bridge,capture,port=self._capture(lambda _:"不要立即停止")
        tid,_=self._act()
        self.assertTrue(bridge.arm_from_native_control(tid))
        worker,result=self._worker(bridge,capture)
        self._feed(port,capture)
        worker.join(1)
        self.assertEqual(result,[False])
        self.assertEqual(port.names().count("close"),1)
        self.assertFalse(bridge.arm_from_native_control(tid))
        self._acting_uncancelled(tid)

    def test_manual_stop_and_task_replacement_prevent_old_decoded_stop_or_rearming(self):
        decode,entered,release=self._blocking_decode()
        bridge,capture,port=self._capture(decode)
        task_a,native_a=self._act()
        self.assertTrue(bridge.arm_from_native_control(task_a))
        worker,result=self._worker(bridge,capture)
        self._feed(port,capture)
        self.assertTrue(entered.wait(1))
        self.assertTrue(self.host.command({"kind":"stop","taskId":task_a}))
        self.assertTrue(worker.is_alive())  # manual path never waits for decode
        self._finished(native_a)
        task_b,native_b=self._act()
        self.assertFalse(bridge.arm_from_native_control(task_b))
        release.set()
        worker.join(1)
        self.assertEqual(result,[False])
        self._acting_uncancelled(task_b)
        new,capture_b,driver_b=self._capture()
        self.assertFalse(new.arm_from_native_control(task_a))
        self.assertTrue(new.arm_from_native_control(task_b))
        worker_b,result_b=self._worker(new,capture_b)
        self._feed(driver_b,capture_b)
        worker_b.join(1)
        self.assertEqual(result_b,[True])
        self._finished(native_b)
        self.assertEqual(self.host.snapshot()["receipt"]["taskId"],task_b)

    def test_press_expires_before_worker_arm_and_audio_driver_closes_outside_host_lock(self):
        bridge,capture,port=self._capture()
        tid,_=self._act()
        self.assertTrue(bridge.arm_from_native_control(tid))
        self.now+=5
        released=[]
        close=port.close
        def verify_close(*, ignore_errors):
            released.append((self.host.lock._is_owned(), ignore_errors))
            close(ignore_errors=ignore_errors)
        port.close=verify_close
        worker,result=self._worker(bridge,capture,wait_for_arm=False)
        worker.join(1)
        self.assertEqual(result,[False])
        self.assertEqual(released,[(False, False)])
        self.assertIsNone(capture._timed_scope)
        self._acting_uncancelled(tid)
