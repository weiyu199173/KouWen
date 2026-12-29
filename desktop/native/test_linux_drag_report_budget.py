"""Regression for the native drag -> forced DOM report -> drag feedback loop.

Use the original _run, PlacementEpoch, validation and shape callbacks; only
the GTK/WM device and the renderer's asynchronous report delivery are fake.
A valid hidden mic (nativeMic=-1) must never self-schedule an identical DOM
report just because a genuine drag previously moved. No actual display,
capture, provider, keyboard or task action is opened.
"""
from collections import deque
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch

from desktop.native import native_mic_control as control
from desktop.native import test_linux_drag_stability as harness
from desktop.native.test_linux_mic_drag_lifecycle import MicRunner


class HiddenMicRunner(MicRunner):
    def layout(self,number,box,extra=(),*,missing=True):
        return super().layout(number,box,extra,missing=missing)


class SoftwareMic:
    def __init__(self,*args,allow_enable,**kwargs):
        self.gesture=control.NativeMicGesture()
        self.slot=None;self.refresh_count=0;self.closed=False
        self.allow_enable=allow_enable
    def hide_slot(self):
        self.gesture.invalidate();self.slot=None
    def update_layout(self,placement,area,revealed):
        self.slot=(placement,area,area[:4]) if area and revealed else None
    def _allocated(self):return self.slot is not None
    def refresh(self):
        self.refresh_count+=1
        return not self.closed
    def close(self):
        self.closed=True;self.hide_slot()


class ExitWindow(harness._Window):
    def __init__(self):
        super().__init__();self.handlers={};self.destroyed=False
    def connect(self,name,fn):
        self.handlers.setdefault(name,[]).append(fn)
    def is_destroyed(self):return self.destroyed
    def destroy(self):
        if self.destroyed:return
        self.destroyed=True
        for fn in self.handlers.get("destroy",[]):fn(self)


class ReportQueue:
    """The renderer executes forced __kwNativeReport asynchronously.

    SCRIPT sets old='' before layout() so every forced request posts the
    same valid row even if there was no DOM change. Deliberately don't
    collapse repeated requests in the fake: that would mask the real race.
    """
    def __init__(self,runner):
        self.r=runner;self.pending=deque();self.total=0
        original=runner.view.run_javascript
        def dispatch(script,*args):
            original(script,*args)
            if script=="window.__kwNativeReport?.()":
                self.pending.append(script);self.total+=1
        runner.view.run_javascript=dispatch
    def drain(self,*,missing=True):
        rounds=0
        # A generous explicit cap avoids ever hanging the regression on
        # the old deterministic infinite queue. No timeouts/sleeps needed.
        while self.pending and rounds<128:
            self.pending.popleft()
            self.r.layout(self.r.view.anchors[-1][0],self.r.box,missing=missing)
            rounds+=1
        return rounds


class NativeDragReportBudget(unittest.TestCase):
    def run_scenario(self,scenario):
        widgets=[];exits=[];actions=[]
        def setup(r,server,gtk):
            gtk.Overlay=harness._Stub
            server.core=NS(native_interaction_actions=lambda **_:{"enable":lambda:actions.append("enable"),
                    "mute":lambda:actions.append("mute")},
                native_interaction_mic_view=lambda:control.MicView(1,1,"off",False,"enable","fixture"))
            server._native_user_exit=lambda:exits.append(True)
        def widget(*args,**kwargs):
            m=SoftwareMic(*args,**kwargs);widgets.append(m);return m
        def wrapped(r):
            r.startup();m=widgets[0]
            self.assertIsNone(m.slot)
            scenario(r,m,ReportQueue(r),exits)
        with patch.object(control,"NativeMicButton",side_effect=widget),patch.object(harness,"_Window",ExitWindow):
            HiddenMicRunner(wrapped,setup=setup)
        self.assertEqual(actions,[]);self.assertTrue(widgets[0].closed)

    def assert_quiescent(self,q,*,missing=True,max_rounds=2):
        rounds=q.drain(missing=missing)
        self.assertEqual(len(q.pending),0,"stationary valid report self-queued (no new user move)")
        self.assertLessEqual(rounds,max_rounds,"same motion must not flood forced reports")
        return rounds

    def test_hidden_mic_async_report_queue_drains_even_when_pointer_end_is_lost_and_exit_works(self):
        def scenario(r,m,q,exits):
            start=r.center();anchors=len(r.view.anchors)
            r.pointer("begin",1,*start)
            self.assertFalse(m.allow_enable())
            r.pointer("move",1,start[0]+20,start[1])
            self.assertEqual(r.center(),(start[0]+20,start[1]))
            self.assertEqual(len(r.view.anchors),anchors)
            moves=len(r.window.moves)
            # No further actual pointer event or mutation, not even end.
            # Old runner red: 128 callbacks, queue remains 1 forever,
            # zero new physical carrier moves and zero new anchor epochs.
            self.assert_quiescent(q)
            self.assertEqual(len(r.window.moves),moves)
            self.assertEqual(len(r.view.anchors),anchors)
            self.assertEqual(r.center(),(start[0]+20,start[1]))
            self.assertIsNone(m.slot)
            count=m.refresh_count;total=q.total
            # Original 150ms mic timer remains callable while a held/lost
            # pointer is outstanding; it does not restart a report loop.
            self.assertTrue(r.mic_callback());self.assertEqual(m.refresh_count,count+1)
            self.assertEqual(q.total,total)
            # Existing own-window delete callback stays reachable, even
            # without end. The fixture represents event ordering/closure,
            # not the responsiveness of a live compositor or physical mic.
            self.assertTrue(r.window.handlers["delete-event"][-1](r.window,None))
            self.assertEqual(exits,[True]);self.assertTrue(r.window.destroyed)
        self.run_scenario(scenario)

    def test_separate_real_moves_and_fresh_layout_can_recover_without_self_queue(self):
        def scenario(r,m,q,exits):
            start=r.center();anchors=len(r.view.anchors)
            r.pointer("begin",1,*start)
            for dx in (20,40,60):
                moves=len(r.window.moves);before=q.total
                r.pointer("move",1,start[0]+dx,start[1])
                self.assertEqual(r.center(),(start[0]+dx,start[1]))
                self.assertGreater(len(r.window.moves),moves)
                self.assertEqual(len(r.view.anchors),anchors)
                self.assert_quiescent(q)
                self.assertLessEqual(q.total-before,2)
                self.assertIsNone(m.slot)
                # A normal current report (observer/IPC, not a new drag)
                # can be delivered twice. Both must be idempotent.
                before=q.total
                for _ in range(2):r.layout(r.view.anchors[-1][0],r.box,missing=True)
                self.assertEqual(q.total,before)
            # A genuinely new valid mic layout may recover the widget
            # during this same drag, not an invented action/permission.
            r.layout(r.view.anchors[-1][0],r.box,missing=False)
            self.assertIsNotNone(m.slot);self.assertFalse(m.allow_enable())
            self.assert_quiescent(q,missing=False)
            center=r.center();r.pointer("end",1,*center)
            if r.requested_box()!=r.box:r.acknowledge()
            r.layout(r.view.anchors[-1][0],r.box,missing=False)
            self.assert_quiescent(q,missing=False)
            self.assertEqual(r.center(),center);self.assertIsNotNone(m.slot)
            self.assertTrue(m.allow_enable())
            self.assertEqual(exits,[])
        self.run_scenario(scenario)
