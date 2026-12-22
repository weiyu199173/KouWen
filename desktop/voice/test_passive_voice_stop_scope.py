"""Real authenticated Host and Controller, synthetic tasks and microphone."""
from contextlib import contextmanager
from dataclasses import replace
import threading
import unittest
from unittest.mock import patch

from desktop.host import Host, MockTextFixture
from . import local_asr, mic
from .controller import FOLLOW_SILENT_END, SILENT_END
from .test_controller import LOUD, QUIET, wait
from .test_mic import Abort, PortAudio
from .test_passive_release import _post


class PassiveStopScopeTests(unittest.TestCase):
    @contextmanager
    def running(self, *, mock=False, repeated=False):
        driver = PortAudio()
        asr_entered, asr_go = threading.Event(), threading.Event()
        go = {i:threading.Event() for i in (2,3)}
        ext_active, ext_go = threading.Event(), threading.Event()
        words = iter(["你好虚空"]*(2 if repeated else 1)+["停止"])

        class Decode:
            def validate(self):
                pass
            def decode_pcm16(self, _):
                text=next(words)
                if text=="停止":
                    asr_entered.set()
                    if not asr_go.wait(3):
                        raise RuntimeError("ASR fixture timed out")
                return text

        def execute(a, *_args, approved, cancelled, **_kwargs):
            assert approved is True and go[a].wait(4)
            return {"status":"stopped" if cancelled() else "unverified"}

        def external(_):
            ext_active.set()
            assert ext_go.wait(4)
            return "本地模拟回复"

        host=Host(None,executor=execute,external_mock=MockTextFixture(external) if mock else None)
        with patch.object(local_asr,"LocalASR",return_value=Decode()):
            host.configure_voice("synthetic")
        voice=host.voice
        try:
            with patch.object(mic.importlib,"import_module",return_value=driver):
                self.post(host,kind="voice_capture",enabled=True,captureRevision=voice.view()["captureRevision"])
                wait(lambda:voice.view()["stage"]=="wake")
            def feed(n, cutoff):
                for i, frame in enumerate([LOUD]*8 + [QUIET]*cutoff):
                    # Synthetic producer only. Wait for a free reader lock before
                    # simulating an uncontended callback. Real callbacks never wait.
                    with voice._capture._cond:
                        driver.feed(frame,adc=28.+3*n+.03*i)
                    wait(lambda:not voice._capture._queue)
            yield host,voice,driver,feed,asr_entered,asr_go,go,ext_active
        finally:
            asr_go.set();ext_go.set()
            for gate in go.values():gate.set()
            worker=voice.mute()
            for t in (worker,host._worker,host._external_thread):
                if t is not None:
                    t.join(3)
                    self.assertFalse(t.is_alive())

    def post(self, host, **cmd):
        status, data=_post(host,cmd)
        self.assertEqual(status,200)
        self.assertTrue(data["ok"])
        return data

    def task(self, host, n, active=True):
        r=self.post(host,kind="text",text=f"算 {n}+5")
        item,flag=host.task,host.cancel
        self.assertEqual(r["reviewTaskId"],item.id)
        if active:self.post(host,kind="approve",taskId=item.id)
        return item,flag

    def wake(self, voice, feed):
        feed(0,SILENT_END)
        wait(lambda:voice._stage=="instruction")

    def test_only_the_original_acting_task_can_be_stopped(self):
        for mode in ("same","new-pending","new-acting","initially-none","new-event","cloned-object","inner-wake"):
            with self.subTest(mode=mode), self.running(repeated=mode=="inner-wake") as (h,v,p,feed,ready,release,go,_):
                task,flag=self.task(h,2) if mode!="initially-none" else (None,None)
                self.wake(v,feed)
                n=1
                if mode=="inner-wake":
                    p.time=30.3
                    feed(1,FOLLOW_SILENT_END)
                    wait(lambda:v._capture._follow_after==30.3)
                    n=2
                feed(n,FOLLOW_SILENT_END)
                self.assertTrue(ready.wait(2))
                if mode in ("new-pending","new-acting","initially-none"):
                    if task:
                        go[2].set()
                        wait(lambda:h.task is None)
                    task,flag=self.task(h,3,mode!="new-pending")
                elif mode=="new-event":
                    with h.lock:
                        h.cancel=flag=threading.Event()
                elif mode=="cloned-object":
                    with h.lock:
                        h.task=task=replace(task)
                release.set()
                wait(lambda:v._stage=="wake")
                self.assertIs(h.task,task)
                self.assertIs(h.cancel,flag)
                self.assertEqual(flag.is_set(),mode=="same")
                if mode=="same":
                    self.assertEqual(h.phase,"stopping")
                else:
                    self.assertEqual(h.phase,"awaiting_approval" if mode=="new-pending" else "acting")
                    self.post(h,kind="stop",taskId=task.id)  # manual stop is unchanged

    def test_simulated_external_preview_and_transaction_are_not_stop_targets(self):
        for active in (False,True):
            with self.subTest(active=active), self.running(mock=True) as (h,v,_p,feed,ready,release,go,ext_started):
                self.task(h,2)
                self.wake(v,feed)
                feed(1,FOLLOW_SILENT_END)
                self.assertTrue(ready.wait(2))
                go[2].set()
                wait(lambda:h.task is None)
                self.post(h,kind="external_request",text="本地测试")
                preview=h._mock_preview_locked()
                if active:
                    self.post(h,kind="external_confirm",requestId=preview.request_id)
                    self.assertTrue(ext_started.wait(2))
                    transaction=h._external_active
                release.set()
                wait(lambda:v._stage=="wake")
                if active:self.assertIs(h._external_active,transaction)
                else:self.assertIs(h._mock_preview_locked(),preview)

    def test_busy_lock_at_wake_or_stop_cannot_retarget(self):
        for at_wake in (False,True):
            with self.subTest(at_wake=at_wake), self.running() as (h,v,_p,feed,ready,release,_go,_ext):
                _,flag=self.task(h,2)
                if at_wake:
                    with h.lock:self.wake(v,feed)
                else:self.wake(v,feed)
                feed(1,FOLLOW_SILENT_END)
                self.assertTrue(ready.wait(2))
                if at_wake:
                    release.set()
                    wait(lambda:v._stage=="wake")
                else:
                    with h.lock:
                        release.set()
                        wait(lambda:v._stage=="wake")
                self.assertFalse(flag.is_set())
                self.assertEqual(h.phase,"acting")

    def test_capture_fault_already_recorded_inside_host_lock_refuses_stop(self):
        with self.running() as (h,v,p,feed,ready,go,_,_):
            _,flag=self.task(h,2)
            self.wake(v,feed)
            feed(1,FOLLOW_SILENT_END)
            self.assertTrue(ready.wait(2))
            lock=h.lock
            acquired,unblock=threading.Event(),threading.Event()

            class ObserveLock:
                def acquire(self,blocking=True):
                    owned=lock.acquire(blocking=blocking)
                    if owned and threading.current_thread() is v._thread and not acquired.is_set():
                        acquired.set()
                        if not unblock.wait(2):
                            lock.release()
                            raise RuntimeError("lock fixture timed out")
                    return owned
                def release(self):
                    lock.release()
                def __enter__(self):
                    return self.acquire()
                def __exit__(self,*_):
                    self.release()

            h.lock=ObserveLock()
            try:
                go.set()
                self.assertTrue(acquired.wait(2))
                for i in range(mic.MAX_QUEUE):p.feed(QUIET,adc=33.+.03*i)
                with self.assertRaises(Abort):p.feed(QUIET,adc=34.)
                self.assertIs(v._capture._fault[0],mic.MicrophoneOverflow)
            finally:
                unblock.set()
            wait(lambda:v.view()["stage"]=="error")
            self.assertFalse(flag.is_set())
            self.assertEqual(h.phase,"acting")
