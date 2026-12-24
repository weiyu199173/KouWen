"""Deterministic boundary checks; real private display remains opt-in."""
import json
import unittest
from unittest.mock import Mock, patch

from desktop.control.loop import Frame, run
from desktop.control.readback import TargetScope
from .owned_repaint_readback import CHOICE, NativeRepaintWindow, MemoryRepaintWindow, FixtureScreen
from .owned_xvfb_window import Window


class LoopMeasurement:
    """Controllable monotonic time; no device, network, sleeping or image file."""
    requires_target_scope=True

    def __init__(self,delay,*,fault=None):
        self.now=1.
        self.started=None
        self.delay=delay
        self.fault=fault
        self.captures=self.triggers=self.decisions=0

    def clock(self):return self.now
    def pause(self,seconds):self.now+=seconds

    def stopped(self):
        return self.fault in ('stop','expiry') and self.started is not None and self.now>=self.started+.15

    def capture(self):
        self.captures+=1
        changed=self.started is not None and self.delay is not None and self.now>=self.started+self.delay
        owner_change=self.fault=='owner' and self.started is not None
        focus_change=self.fault=='focus' and self.started is not None
        return Frame(b'after' if changed else b'before',240,148,43 if focus_change else 42,self.now,
                     target_scope=TargetScope(4,1,240,148,9 if owner_change else 8))

    def review_target_is_current(self,frame):return True

    def apply(self,frame,choice,stopped):
        if self.triggers or choice!=CHOICE:
            raise AssertionError('repeat or unexpected input')
        self.triggers+=1
        self.started=self.now
        return True  # fixture-only event, not a real input receipt

    def choose(self,goal,frame,history):
        self.decisions+=1
        if self.decisions==1:return json.dumps(CHOICE)
        if self.decisions!=2 or len(history)!=1 or history[0]['verified'] is not False:
            raise AssertionError('unexpected model seam/history')
        return json.dumps({'action':'ask','evidence':'fixture pixels changed','expected':'verify independently'})

    def run(self):
        return run('fictional marker',self,self.choose,lambda _:True,self.stopped,
                   steps=2,clock=self.clock,pause=self.pause)


class RepaintMeasurement(unittest.TestCase):
    def test_original_350ms_slot_misses_later_repaint_without_repeat(self):
        for delay in (0,.15,.35,.55,.8,None):
            with self.subTest(delay=delay):
                f=LoopMeasurement(delay)
                early=delay is not None and delay<=.35
                self.assertEqual(f.run(),'needs_user' if early else 'unverified')
                self.assertEqual((f.triggers,f.captures,f.decisions),(1,2,2 if early else 1))
                if delay is not None:
                    f.pause(.95-(f.now-f.started))
                    self.assertEqual(f.capture().png,b'after')  # non-operative new observation only

    def test_original_owner_focus_and_withdrawal_veto_followup(self):
        for fault,status,reads in (('stop','stopped',1),('expiry','stopped',1),
                ('focus','readback_focus_changed',2),('owner','readback_target_changed',2)):
            with self.subTest(fault=fault):
                f=LoopMeasurement(.8,fault=fault)
                self.assertEqual(f.run(),status)
                self.assertEqual((f.triggers,f.captures,f.decisions),(1,reads,1))

    def test_private_launch_verifies_before_loading_any_native_library(self):
        with patch('desktop.qa.owned_xvfb_window.require_private_xvfb',side_effect=PermissionError), \
             patch('desktop.qa.owned_xvfb_window.C.CDLL') as load:
            with self.assertRaises(PermissionError):NativeRepaintWindow()
            load.assert_not_called()

    def test_observation_mode_does_not_load_xtest_and_refuses_click(self):
        lib=Mock();lib.XInitThreads.return_value=0
        with patch('desktop.qa.owned_xvfb_window.require_private_xvfb'), \
             patch('desktop.qa.owned_xvfb_window.C.CDLL',return_value=lib) as load:
            with self.assertRaises(RuntimeError):NativeRepaintWindow()
        self.assertEqual([c.args[0] for c in load.call_args_list],['libX11.so.6','libXcomposite.so.1'])
        fixture=Window.__new__(Window)
        fixture.observation_only=True
        with self.assertRaises(PermissionError):fixture.click(None,None)

    def test_late_capture_cannot_observe_replacement_or_withdrawn_fixture(self):
        with MemoryRepaintWindow() as source:
            f=FixtureScreen(source,None,None)
            try:
                before=f.capture()
                self.assertTrue(f.apply(before,CHOICE,f.stopped))
                f.progress('reading_back')
                source.switch_away_and_back()
                # Avoid the real waiting interval; the original capture
                # gate still refuses before pixels reach a replacement.
                with patch('desktop.qa.owned_repaint_readback.time.sleep'):
                    self.assertIsNone(f.late_read())
                self.assertEqual(source.grabs,1)
            finally:f.cleanup()
        with MemoryRepaintWindow() as source:
            f=FixtureScreen(source,None,None)
            try:
                before=f.capture()
                self.assertTrue(f.apply(before,CHOICE,f.stopped))
                f.progress('reading_back')
                f.stop_event.set()
                with patch('desktop.qa.owned_repaint_readback.time.sleep'):
                    self.assertIsNone(f.late_read())
                self.assertEqual(source.grabs,1)
            finally:f.cleanup()


if __name__=='__main__':unittest.main()
