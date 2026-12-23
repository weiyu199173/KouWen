"""NOCA-inspired cleanup fault regressions on native API doubles; zero input."""
from contextlib import nullcontext
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import Mock,patch

from PIL import Image

from . import windows
from .native import ForegroundScreen,Surface,InputOutcomeUnknown
from .windows_release import WindowsReleaseFence,_MARKER_NAME,_MARKER_BODY
from .test_platforms import fixture_windows,admitted_windows


class NativeRelease(unittest.TestCase):
    target=Surface(45,8,6,1,22,123)

    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)/".xukong-blackhole"
        self.marker=self.root/_MARKER_NAME

    def win(self):
        win=fixture_windows(self,self.root)
        win.api.GetAsyncKeyState.return_value=0
        win.api.GetAncestor.return_value=self.target.focus
        win.surface=Mock(return_value=self.target)
        win.grab=Mock(return_value=Image.new("RGB",(self.target.width,self.target.height)))
        return win

    def test_exact_known_prefix_up_only_when_down_was_accepted(self):
        for action,n in (("key",2),("click",3)):
            for sent in range(n+1):
                with self.subTest(action=action,prefix=sent):
                    win=self.win();calls=[]
                    def native(*args):
                        calls.append(args)
                        self.assertTrue(self.marker.is_file())
                        self.assertEqual(self.marker.read_bytes(),_MARKER_BODY)
                        return sent if len(calls)==1 else 1
                    win.api.SendInput.side_effect=native
                    with admitted_windows(self,win,action):
                        if sent==n:win.send(self.target,None if action=="key" else (2,3),"Left" if action=="key" else None)
                        else:
                            with self.assertRaises(RuntimeError):
                                win.send(self.target,None if action=="key" else (2,3),"Left" if action=="key" else None)
                    self.assertEqual(len(calls),2 if sent==n-1 else 1)
                    if sent==n-1:
                        recovery=calls[1][1][0]
                        if action=="key":
                            self.assertEqual((recovery.data.key.vk,recovery.data.key.flags),(37,3))
                        else:self.assertEqual(recovery.data.mouse.flags,4)
                    self.assertFalse(self.marker.exists())
                    self.assertEqual(win.native_cleanup_status(),"available")

    def test_unknown_prefix_or_up_rejection_persists_and_refuses_fresh_other_instance(self):
        for outcome in (["unknown"],[1,0],[1,None],[1,2],[1,OSError("private native error")],
                        [1,True],[True],[3],[-1],[OSError("driver unknown")]):
            with self.subTest(types=[type(v).__name__ for v in outcome]):
                # A distinct dedicated fixture root, never remove unknown to
                # recover in place (even in a fake test).
                with tempfile.TemporaryDirectory() as folder:
                    root=Path(folder)/".xukong-blackhole";marker=root/_MARKER_NAME
                    win=fixture_windows(self,root);win.api.SendInput.side_effect=outcome
                    with admitted_windows(self,win,"key"),self.assertRaises((RuntimeError,OSError)):
                        win.send(self.target,None,"Tab")
                    self.assertEqual(win.api.SendInput.call_count,2 if outcome[0] is not True and outcome[0]==1 else 1)
                    self.assertTrue(marker.is_file());self.assertEqual(marker.read_bytes(),_MARKER_BODY)
                    self.assertEqual(win.native_cleanup_status(),"release_unknown")
                    # Same instance and new instance/profile no key or wheel.
                    for other in (win,fixture_windows(self,root)):
                        other.api.reset_mock()
                        other.api.GetAsyncKeyState.return_value=0
                        with other.input_guard() as allowed:self.assertFalse(allowed)
                        self.assertFalse(other.ready(self.target,None))
                        self.assertFalse(other.ready_scroll(self.target,(2,3)))
                        other.api.SendInput.assert_not_called()

    def test_direct_or_repeated_native_without_same_reservation_rejected(self):
        win=self.win()
        with self.assertRaises(RuntimeError):win.send(self.target,None,"Tab")
        win.api.SendInput.assert_not_called()
        win.api.SendInput.return_value=2
        with admitted_windows(self,win,"key"):
            with self.assertRaises(RuntimeError):win.send(self.target,(2,3),None)
            win.api.SendInput.assert_not_called()
            win.send(self.target,None,"Tab")
            with self.assertRaises(RuntimeError):win.send(self.target,None,"Tab")
        win.api.SendInput.assert_called_once();self.assertFalse(self.marker.exists())

    def test_foreground_original_fresh_capture_after_marker_before_writer_and_stop(self):
        win=self.win();screen=ForegroundScreen(win);frame=screen.capture()
        effects=[]
        original=win.grab
        def grab(target):
            effects.append("fresh")
            self.assertTrue(self.marker.exists())
            return original(target)
        win.grab=grab
        def gate():effects.append("gate");return nullcontext(True)
        def reserve():
            effects.append("intent")
            self.assertTrue(self.marker.exists())
            return lambda state:effects.append(state)
        gate.reserve=reserve;screen.effect_gate=gate
        def send(*_):
            effects.append("native")
            self.assertTrue(self.marker.exists());return 3
        win.api.SendInput.side_effect=send
        self.assertTrue(screen.apply(frame,dict(action="click",x=2,y=3),lambda:False))
        self.assertEqual(effects,["fresh","intent","gate","native","submitted"])
        self.assertFalse(self.marker.exists())
        # A stop/fresh frame changed after the marker, before original reserve:
        win=self.win();screen=ForegroundScreen(win);frame=screen.capture()
        win.grab.return_value=Image.new("RGB",(8,6),"red")
        self.assertFalse(screen.apply(frame,dict(action="click",x=2,y=3),lambda:False))
        self.assertFalse(self.marker.exists());win.api.SendInput.assert_not_called()

    def test_final_readiness_veto_no_input_and_no_native_hold_left(self):
        win=self.win();screen=ForegroundScreen(win);frame=screen.capture()
        events=[]
        def gate():return nullcontext(True)
        gate.reserve=lambda:events.append("intent") or (lambda s:events.append(s))
        screen.effect_gate=gate
        # Preflight GetAsyncKeyState sees idle, then actual final readiness
        # sees one pressed key; marker retires because nothing was attempted.
        win.ready=Mock(side_effect=[True,False])
        self.assertFalse(screen.apply(frame,dict(action="click",x=2,y=3),lambda:False))
        self.assertEqual(events,["intent","not_sent"])
        self.assertFalse(self.marker.exists());win.api.SendInput.assert_not_called()

    def test_stop_after_exact_down_still_performs_only_necessary_up(self):
        win=self.win();screen=ForegroundScreen(win);frame=screen.capture()
        stopped=False;receipt=[]
        def gate():return nullcontext(True)
        gate.reserve=lambda:(lambda s:receipt.append(s))
        screen.effect_gate=gate
        def native(*args):
            nonlocal stopped
            if args[0]==3:
                stopped=True
                return 2
            self.assertTrue(stopped)
            self.assertEqual(args[1][0].data.mouse.flags,4)
            return 1
        win.api.SendInput.side_effect=native
        with self.assertRaises(InputOutcomeUnknown):
            screen.apply(frame,dict(action="click",x=2,y=3),lambda:stopped)
        self.assertEqual(win.api.SendInput.call_count,2)
        self.assertEqual(receipt,["unknown"])
        self.assertFalse(self.marker.exists())
        # Receipt remains uncertain; marker retirement is not proof of effect.

    def test_stop_during_marker_reserve_precedes_recapture_and_never_posts(self):
        win=self.win();screen=ForegroundScreen(win);frame=screen.capture()
        stopped=False;original=win._release_fence._marker.create
        def create():
            nonlocal stopped
            identity=original();stopped=True
            return identity
        screen.effect_gate=Mock()
        with patch.object(win._release_fence._marker,"create",side_effect=create):
            self.assertFalse(screen.apply(frame,dict(action="click",x=2,y=3),lambda:stopped))
        win.grab.assert_called_once_with(self.target)
        win.api.SendInput.assert_not_called();screen.effect_gate.assert_not_called()
        self.assertFalse(self.marker.exists())

    def test_unresolved_fence_foreground_zero_recapture_or_effect_receipt(self):
        win=self.win()
        win.api.SendInput.side_effect=[2,0]
        with admitted_windows(self,win,"click"),self.assertRaises(RuntimeError):
            win.send(self.target,(2,3),None)
        other=self.win();screen=ForegroundScreen(other);frame=screen.capture()
        screen.effect_gate=Mock()
        self.assertFalse(screen.apply(frame,dict(action="click",x=2,y=3),lambda:False))
        other.grab.assert_called_once_with(self.target) # initial observation only
        other.api.SendInput.assert_not_called()
        screen.effect_gate.assert_not_called()
        self.assertTrue(self.marker.exists());self.assertIsNone(screen.frame)

    def test_held_native_cleanup_excludes_same_process_and_other_instance(self):
        win=self.win();entered=threading.Event();release=threading.Event();done=[]
        def native(*args):
            if args[0]>1:return 2
            entered.set();release.wait(1);return 1
        win.api.SendInput.side_effect=native
        def worker():
            try:
                with win.input_guard() as admitted:
                    with win.native_reservation("click") as reserved:
                        if admitted and reserved:win.send(self.target,(2,3),None)
            except RuntimeError:done.append("unknown_effect")
        t=threading.Thread(target=worker);t.start()
        self.assertTrue(entered.wait(1))
        try:
            self.assertTrue(self.marker.exists())
            with win.input_guard() as allowed:self.assertFalse(allowed)
            with self.win().input_guard() as allowed:self.assertFalse(allowed)
            self.assertFalse(win.ready(self.target,None))
        finally:release.set();t.join(2)
        self.assertEqual(done,["unknown_effect"])
        self.assertFalse(self.marker.exists())
        with self.win().input_guard() as allowed:self.assertTrue(allowed)

    def test_marker_creation_unavailable_or_replaced_never_removes_other_marker(self):
        self.root.mkdir()
        self.marker.write_bytes(b"private fixture collision")
        win=self.win()
        with win.input_guard() as allowed:self.assertFalse(allowed)
        self.assertEqual(self.marker.read_bytes(),b"private fixture collision")
        win.api.SendInput.assert_not_called()
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)/".xukong-blackhole";win=fixture_windows(self,root)
            with win.input_guard() as owned:
                self.assertTrue(owned)
                with patch("desktop.dsh_visual.windows_release.os.fsync",side_effect=OSError):
                    with win.native_reservation("key") as reserved:self.assertFalse(reserved)
            self.assertTrue((root/_MARKER_NAME).exists())
            self.assertEqual(win.native_cleanup_status(),"release_unknown")
            win.api.SendInput.assert_not_called()

    def test_marker_on_linked_path_is_refused_and_replaced_marker_not_deleted(self):
        with tempfile.TemporaryDirectory() as folder:
            home=Path(folder);foreign=home/"foreign";foreign.mkdir()
            root=home/".xukong-blackhole"
            try:root.symlink_to(foreign,target_is_directory=True)
            except OSError:self.skipTest("filesystem link unavailable")
            win=fixture_windows(self,root)
            with win.input_guard() as allowed:self.assertFalse(allowed)
            self.assertEqual(list(foreign.iterdir()),[])
        win=self.win();old=self.root/"moved"
        with win.input_guard() as allowed:
            self.assertTrue(allowed)
            with win.native_reservation("key") as reserved:
                self.assertTrue(reserved)
                self.marker.rename(old)
                self.marker.write_bytes(b"replacement")
                # The prior marker's identity is no longer current.
                self.assertFalse(win.ready(self.target,None))
        self.assertEqual(self.marker.read_bytes(),b"replacement")
        self.assertEqual(win.native_cleanup_status(),"release_unknown")
        win.api.SendInput.assert_not_called()

    def test_actual_process_exit_with_marker_reopen_new_process_no_native_call(self):
        # Actual process demise in fictional native call, no Python cleanup;
        # another process must remain blocked even with no old task/profile.
        code=r"""
import os,sys
from pathlib import Path
from unittest.mock import Mock
from desktop.dsh_visual.windows import Windows
from desktop.dsh_visual.native import Surface
from desktop.dsh_visual.windows_release import WindowsReleaseFence
root=Path(sys.argv[1]);win=Windows.__new__(Windows)
win.api=Mock();win._release_fence=WindowsReleaseFence(root)
mode=sys.argv[2]
if mode=='crash':
    win.api.SendInput.side_effect=lambda *_:os._exit(73)
    with win.input_guard() as ok:
        assert ok
        with win.native_reservation('key') as reserved:
            assert reserved
            win.send(Surface(45,8,6,1,22,123),None,'Tab')
else:
    with win.input_guard() as ok:assert not ok
    assert win.native_cleanup_status()=='release_unknown'
    win.api.SendInput.assert_not_called()
    sys.exit(0)
"""
        run=lambda mode:subprocess.run([sys.executable,"-B","-c",code,str(self.root),mode],
                         cwd=Path(__file__).resolve().parents[2],capture_output=True,timeout=12).returncode
        self.assertEqual(run("crash"),73)
        self.assertEqual(self.marker.read_bytes(),_MARKER_BODY)
        self.assertEqual(run("restart"),0)
        self.assertTrue(self.marker.exists())


if __name__=="__main__":unittest.main()
