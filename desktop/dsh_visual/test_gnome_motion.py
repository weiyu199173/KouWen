"""Actual original Host, private Scope, direct vision TLS and native checked
dispatch, with fictional selected-window/Pipe-free input transport only.
No GNOME session, D-Bus, device, user profile or external service.
"""
from contextlib import contextmanager, closing
import sqlite3
import unittest
from unittest.mock import patch

from gi.repository import GLib
from desktop.assistant import delegation
from desktop.native.linux_owned_pointer_portal import OwnedPointerPortal, ProtocolRejected
from desktop.native.linux_qa_pointer_release import QAPointerRelease
from desktop.native.test_linux_owned_pointer_portal import armed
from desktop.dsh_visual.gnome_scoped import GnomeScopedWindow
from desktop.dsh_visual.gnome_motion import GnomeMotionBackend
from desktop.dsh_visual import test_observed_vision as observed


class DynamicMotion(unittest.TestCase):
    setUpClass=classmethod(observed.DirectObserved.setUpClass.__func__)
    arrange=observed.DirectObserved.arrange
    setup_app=observed.DirectObserved.setup_app
    call=observed.DirectObserved.call
    wait=observed.DirectObserved.wait
    prepared=observed.DirectObserved.prepared
    watching=observed.DirectObserved.watching
    wait_for_terminal=observed.DirectObserved.wait_for_terminal
    grant=observed.DirectObserved.grant
    counters=observed.DirectObserved.counters
    only_loopback=staticmethod(observed.DirectObserved.only_loopback)

    def motion_arrange(self, color, rect, mode="ok"):
        self.arrange(color,rect)
        physical=self.source  # explicitly fictional owned backend
        source=object.__new__(GnomeScopedWindow)
        source.pointer_check=source.pointer_motion=True
        source.retired=False;source.helper_version=3;source.peer=":1.33"
        portal=object.__new__(OwnedPointerPortal)
        portal.source=source;portal.attempted=portal.closed=portal.closed_seen=False
        portal.press_ack=portal.release_ack=portal.motion_attempted=portal.motion_ack=False
        portal.peer=":1.44";portal.contract=armed()
        point=((rect[0]+rect[2])//2,(rect[1]+rect[3])//2)
        self.position=point if mode=="positioned" else (3,4)
        self.effects=[]
        def grab(target):
            image=physical.grab(target)
            if mode=="hover" and "motion" in self.effects:image.putpixel((0,0),(55,22,11))
            return image
        def transport(dest,_path,_interface,method,body,signature,*,cleanup=False,before_write=None,**kw):
            if method=="PointerLocal":
                return GLib.Variant("(buu)",(True,*self.position))
            self.assertEqual(dest,portal.peer)
            self.assertEqual(signature,"()")
            session,opts,*args=body.unpack()
            self.assertEqual((session,opts),(portal.contract._session,{}))
            if method=="NotifyPointerMotion":
                self.assertEqual(tuple(args), (float(point[0]-3),float(point[1]-4)))
                if mode=="stop_before_motion":self.host.stop_current()
                if before_write() is not True:raise ProtocolRejected("pre_dispatch_veto")
                self.effects.append("motion")
                if mode=="motion_unknown":raise ProtocolRejected("fictional lost motion ack")
                self.position=point if mode!="wrong_stop" else (point[0]+1,point[1])
            elif method=="NotifyPointerButton":
                button,pressed=args
                self.assertEqual(button,0x110)
                if pressed:
                    if mode=="stop_before_down":self.host.stop_current()
                    if before_write() is not True:raise ProtocolRejected("pre_dispatch_veto")
                    self.effects.append("down")
                    self.assertEqual(self.position,point)
                    if mode=="down_unknown":raise ProtocolRejected("fictional unknown down")
                else:
                    self.effects.append("up")
                    if mode=="release_unknown":raise ProtocolRejected("fictional unknown up")
                    self.device.click(self.device.sample(),self.position)
            else:raise AssertionError("unexpected transport method")
        self.enterContext(patch.object(source,"surface",side_effect=physical.surface))
        self.enterContext(patch.object(source,"grab",side_effect=grab))
        self.enterContext(patch.object(source,"_call",side_effect=transport))
        self.enterContext(patch.object(portal,"_origin",return_value=None))
        self.enterContext(patch.object(portal,"_drain",return_value=None))
        # Deliberately simulated cleanup facts. The marker and its owner
        # identity are real on the isolated temp filesystem.
        self.enterContext(patch.object(portal,"close",return_value=True))
        self.enterContext(patch.object(source,"close",return_value=None))
        self.marker=QAPointerRelease(self.tmp)
        self.marker_id=self.marker.create()
        self.backend=GnomeMotionBackend(source,portal,lambda:delegation.current(self.app,self.task),
                                        self.marker,self.marker_id)
        platform=self.host._pet_preview._platform
        platform.open=self.backend.open
        @contextmanager
        def lease():
            try:yield
            finally:self.backend.close()
        platform.screen_lease=lease
        return point

    def rows(self):
        with closing(sqlite3.connect(self.app.path)) as db:
            rows=db.execute("SELECT state,task_id,revision FROM visual_input_receipt ORDER BY step").fetchall()
        self.assertTrue(all(row[1:]==(self.task.task_id,self.task.revision) for row in rows))
        return [row[0] for row in rows]

    def first_step(self):
        token,scope=self.grant()
        self.wait(lambda:scope.phase=="step")
        action=scope.action
        self.assertEqual(action["action"],"click")
        self.assertEqual(self.call("dsh_scope_step",scopeId=token,actionId=scope.action_proof,accept=True),{})
        return token,scope

    def positive(self,color,rect,mode="ok"):
        point=self.motion_arrange(color,rect,mode)
        token,scope=self.first_step()
        self.wait(lambda:scope.phase=="step" and scope.action and scope.action["action"]=="done")
        self.assertEqual(self.device.attempts,[point])
        self.assertEqual(self.call("dsh_scope_step",scopeId=token,actionId=scope.action_proof,accept=True),{})
        self.wait_for_terminal("finished")
        self.assertEqual(scope.outcome,"user_verified")
        self.assertEqual(self.effects,["down","up"] if mode=="positioned" else ["motion","down","up"])
        self.assertEqual(self.rows(),["submitted"] if mode=="positioned" else ["submitted","submitted"])
        self.assertEqual(self.api.received,[(point,False),(point,True)])
        self.assertTrue(self.marker.absent())

    def test_dynamic_red_full_original_task_tls_motion_then_click(self):
        self.positive("红",(9,17,23,33))

    def test_dynamic_blue_different_point_and_already_positioned(self):
        self.positive("蓝",(61,45,75,61),"positioned")

    def negative(self,mode,events,rows):
        self.motion_arrange("红",(9,17,23,33),mode)
        _,scope=self.first_step()
        self.wait(lambda:scope.phase in ("finished","unavailable","cancelled") or scope.stop.is_set())
        self.wait(lambda:self.backend.closed)
        self.assertEqual(self.effects,events)
        self.assertEqual(self.rows(),rows)
        self.assertEqual(len(self.device.attempts),0)
        self.assertEqual(len(self.api.received),1)
        if mode=="release_unknown":self.assertFalse(self.marker.absent())

    def test_wrong_landing_never_down_or_second_motion(self):
        self.negative("wrong_stop",["motion"],["unknown"])

    def test_unknown_motion_no_down_or_repeat(self):
        self.negative("motion_unknown",["motion"],["unknown"])

    def test_hover_changed_requires_new_review_no_click(self):
        self.negative("hover",["motion"],["submitted"])

    def test_stop_at_each_exact_write_boundary(self):
        # Separate test processes/owners in two trials; each has its own
        # original fresh owner. This method runs only the second boundary.
        self.negative("stop_before_down",["motion"],["submitted","not_sent"])

    def test_stop_before_motion_sends_nothing(self):
        self.negative("stop_before_motion",[],["not_sent"])

    def test_unknown_release_preserves_marker_and_no_second_click(self):
        self.negative("release_unknown",["motion","down","up"],["submitted","unknown"])
