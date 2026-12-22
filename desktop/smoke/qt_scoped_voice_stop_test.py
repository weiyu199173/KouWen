"""Real Qt widget and real Host/capture in Linux, intentionally synthetic input."""
from __future__ import annotations

import os
from pathlib import Path
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from desktop.assistant import Assistant
from desktop.execution.calculator import _run
from desktop.host import Host
from desktop.test_host_deliberate_stop import _BlockedNative
from desktop.voice import mic
from desktop.voice.test_mic import PortAudio

if os.environ.get("XK_QT_VOICE_ENGINEERING")=="1":
    os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import Qt, QCoreApplication, QPointF, QEvent
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from .qt_scoped_voice_stop import QtScopedVoiceStopFixture


@unittest.skipUnless(os.environ.get("XK_QT_VOICE_ENGINEERING")=="1","optional real Qt engineering fixture")
class QtVoiceStopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication(["xukong-synthetic-voice-qa"])
        cls.app.setQuitOnLastWindowClosed(False)

    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.now=10.0
        self.drivers=[]
        self.host=Host(Assistant(Path(self.temp.name)/"state.sqlite3"),self._execute)
        self.addCleanup(self._cleanup_tasks)

    def _execute(self,a,op,b,*,approved,cancelled,on_event):
        return _run(a,op,b,approved,cancelled,on_event,lambda:self.drivers[-1])

    def _cleanup_tasks(self):
        for d in self.drivers: d.release.set()
        if self.host._worker is not None: self.host._worker.join(2)

    def _stage(self):
        self.assertTrue(self.host.command({"kind":"text","text":"算 38×22"}))
        return self.host.snapshot()["taskId"]

    def _act(self,tid=None):
        tid=tid or self._stage()
        d=_BlockedNative()
        self.drivers.append(d)
        self.assertTrue(self.host.approve(tid))
        self.assertTrue(d.entered.wait(1))
        return tid,d

    def _finish(self,driver):
        driver.release.set()
        self.host._worker.join(2)
        self.assertTrue(driver.closed.is_set())

    def _wait(self,fn,timeout=2):
        deadline=time.monotonic()+timeout
        while time.monotonic()<deadline:
            self.app.processEvents()
            if fn(): return
            QTest.qWait(2)
        self.fail("engineering fixture timed out")

    def _capture_factory(self,port,observed,gate=None):
        def open_capture(revoked):
            observed.append(("open",revoked))
            if gate is not None:
                gate[0].set()
                if not gate[1].wait(2): raise AssertionError("setup did not release")
            # This replaces only the mic module's loader, not global importlib.
            loader=SimpleNamespace(import_module=lambda n: port if n=="sounddevice" else None)
            with patch.object(mic,"importlib",loader):
                cap=mic.Capture.start(authorized=True,cancelled=revoked)
            observed.append(("capture",cap))
            return cap
        return open_capture

    def _ui(self,port,obs,*,enabled=True,decoder=lambda _:"立即停止",open_gate=None,factory=None):
        widget=QtScopedVoiceStopFixture(
            self.host,enabled=enabled,synthetic_capture=factory or self._capture_factory(port,obs,open_gate),
            synthetic_decode=decoder,clock=lambda:self.now,
        )
        def cleanup():
            widget.close()
            if open_gate is not None:
                open_gate[1].set()
            if widget._worker is not None:
                widget._worker.join(2)
            widget.deleteLater()
            self.app.processEvents()
        self.addCleanup(cleanup)
        widget.show()
        self.app.processEvents()
        return widget

    def _click(self,button):
        QTest.mouseClick(button,Qt.MouseButton.LeftButton)
        self.app.processEvents()

    def _ready_capture(self,obs):
        self._wait(lambda:len(obs)>1 and obs[1][1]._timed_scope is not None)
        return obs[1][1]

    def _speak(self,port,capture,*,quiet=30):
        for i,loud in enumerate([True]*12+[False]*quiet):
            # Stage the synthetic successful callback in an uncontended slot.
            # Actual callback body, ADC validation and Capture reader still run.
            # Real concurrent callback loss is fail-closed in the mic suite.
            with capture._cond:
                port.feed(b"\x84\x03"*port.cfg["blocksize"] if loud else None,adc=30.01+i*.03)
            self._wait(lambda:not capture._queue or not capture.timed_scope_is_live(capture._timed_scope))

    def _still_acting(self,tid):
        s=self.host.snapshot()
        self.assertEqual((s["phase"],s["taskId"]),("acting",tid))
        self.assertFalse(self.host.cancel.is_set())

    def test_default_off_and_not_acting_never_open_device_even_with_qt_click(self):
        tid=self._stage()
        p,obs=PortAudio(),[]
        w=self._ui(p,obs,enabled=True)
        self.assertFalse(w.arm.isEnabled())
        self._click(w.arm)
        self.assertEqual(obs,[])
        w.close()
        self._act(tid)
        off=self._ui(p,obs,enabled=False)
        self.assertFalse(off.arm.isEnabled())
        self._click(off.arm)
        self.assertEqual(obs,[])
        self.assertEqual(p.did,[])

    def test_real_qt_press_only_then_same_host_receipt(self):
        tid,d=self._act()
        p,obs=PortAudio(48000),[]
        w=self._ui(p,obs)
        self.assertTrue(w.arm.isEnabled())
        w.arm.click()           # ordinary clicked signal is not the native press/release path
        w.arm.clicked.emit()
        pos=QPointF(w.arm.rect().center())
        for event_type,buttons in ((QEvent.Type.MouseButtonPress,Qt.MouseButton.LeftButton),
                                   (QEvent.Type.MouseButtonRelease,Qt.MouseButton.NoButton)):
            e=QMouseEvent(event_type,pos,pos,pos,Qt.MouseButton.LeftButton,buttons,Qt.KeyboardModifier.NoModifier)
            QCoreApplication.sendEvent(w.arm,e)  # non-spontaneous hand-built event
        self.app.processEvents()
        self.assertEqual(obs,[])
        self._click(w.arm)      # genuinely delivered Qt events; synthetic for this test
        cap=self._ready_capture(obs)
        self.assertEqual(cap._timed_scope.input_rate,48000)
        self._speak(p,cap)
        wait_host=lambda:self.host.snapshot()["phase"]=="stopping"
        self._wait(wait_host)
        self.assertFalse(self.host.snapshot()["receipt"] and self.host.snapshot()["receipt"].get("stopConfirmed"))
        self._wait(lambda:w._attempt is None and p.names().count("close")==1)
        self.assertIn("尚未确认执行器已停止",w.status.text())
        self._finish(d)
        receipt=self.host.snapshot()["receipt"]
        self.assertEqual((receipt["taskId"],receipt["submittedCount"]),(tid,0))
        self.assertTrue(receipt["stopConfirmed"])

    def test_close_revokes_open_capture_while_asr_waits(self):
        tid,_=self._act()
        p,obs=PortAudio(),[]
        started,release=threading.Event(),threading.Event()
        def decode(_):
            started.set()
            if not release.wait(2): raise AssertionError("local decode fixture not released")
            return "立即停止"
        w=self._ui(p,obs,decoder=decode)
        self.addCleanup(release.set)
        self._click(w.arm)
        cap=self._ready_capture(obs)
        self._speak(p,cap)
        self._wait(started.is_set)
        w.close()
        self.assertTrue(obs[0][1].is_set())
        self._still_acting(tid)
        release.set()
        self._wait(lambda:p.names().count("close")==1)
        self._still_acting(tid)

    def test_manual_stop_is_independent_of_worker_audio_open_and_old_task_cannot_target_new(self):
        tid,d=self._act()
        p,obs=PortAudio(),[]
        started,release=threading.Event(),threading.Event()
        w=self._ui(p,obs,open_gate=(started,release))
        self._click(w.arm)
        self._wait(started.is_set)
        self._click(w.manual)
        self.assertTrue(w._worker.is_alive())
        self.assertEqual(self.host.snapshot()["phase"],"stopping")
        self.assertTrue(obs[0][1].is_set())
        self._finish(d)
        next_task,_=self._act()
        self.assertNotEqual(tid,next_task)
        release.set()
        self._wait(lambda:not w._worker.is_alive())
        self.assertEqual(p.did,[])   # canceled before even loading the driver
        self._still_acting(next_task)

    def test_task_switch_without_panel_stop_invalidates_the_previous_lease(self):
        task_a,native_a=self._act()
        p,obs=PortAudio(),[]
        started,release=threading.Event(),threading.Event()
        w=self._ui(p,obs,open_gate=(started,release))
        self._click(w.arm)
        self._wait(started.is_set)
        # The host changes independently of the widget, as on another manual surface.
        self.assertTrue(self.host.command({"kind":"stop","taskId":task_a}))
        self._finish(native_a)
        task_b,_=self._act()
        self._wait(obs[0][1].is_set)
        release.set()
        self._wait(lambda:not w._worker.is_alive())
        self.assertEqual(p.did,[])
        self._still_acting(task_b)

    def test_already_open_capture_is_left_owned_and_usable(self):
        tid,_=self._act()
        original=PortAudio()
        loader=SimpleNamespace(import_module=lambda n:original)
        with patch.object(mic,"importlib",loader):
            old=mic.Capture.start(authorized=True)
        self.addCleanup(old.close)
        rival,obs=PortAudio(),[]
        w=self._ui(rival,obs)
        self._click(w.arm)
        self._wait(lambda:w._attempt is None)
        self.assertEqual(len(obs),1)  # tried, did not acquire device or steal the old one
        self.assertEqual(rival.did,[])
        self.assertNotIn("close",original.names())
        original.feed()
        self.assertEqual(old.read_chunk(0),bytes(960))
        self._still_acting(tid)

    def test_existing_resident_voice_prevents_engineering_arm_but_not_manual_stop(self):
        tid,_=self._act()
        self.host.voice=SimpleNamespace(view=lambda:{"available":True,"active":True})
        p,obs=PortAudio(),[]
        w=self._ui(p,obs)
        self.assertFalse(w.arm.isEnabled())
        self._click(w.arm)
        self.assertEqual(obs,[])
        self.assertTrue(w.manual.isEnabled())
        self._click(w.manual)
        self.assertEqual((self.host.snapshot()["phase"],self.host.snapshot()["taskId"]),("stopping",tid))
        self.assertEqual(p.did,[])

    def test_foreign_capture_return_does_not_get_closed(self):
        tid,_=self._act()
        p=PortAudio()
        with patch.object(mic,"importlib",SimpleNamespace(import_module=lambda n:p)):
            unrelated=mic.Capture.start(authorized=True)
        self.addCleanup(unrelated.close)
        w=self._ui(p,[],factory=lambda token:unrelated)
        self._click(w.arm)
        self._wait(lambda:w._attempt is None)
        self.assertNotIn("close",p.names())
        self.assertIsNone(unrelated._timed_scope)
        self._still_acting(tid)

    def test_setup_delay_still_counts_from_native_press(self):
        tid,_=self._act()
        p,obs=PortAudio(),[]
        started,release=threading.Event(),threading.Event()
        w=self._ui(p,obs,open_gate=(started,release))
        self._click(w.arm)
        self._wait(started.is_set)
        # The driver may appear before GUI polling can notice the timeout.
        self.now+=5
        release.set()
        self._wait(lambda:w._attempt is None)
        self.assertTrue(all(kind!="capture" or cap._timed_scope is None for kind,cap in obs))
        self._still_acting(tid)
