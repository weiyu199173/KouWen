"""Actual production selected-window runner, original Host/Task and TLS model.

Only the OS chooser/capture/device facts are fictional. The real native
portal motion/button methods, original scope, independent fresh readback,
original SQLite ownership/receipts and provider HTTP/TLS path are exercised.
No actual screen, GNOME, real inputs, user profile, or external API.
"""
import threading
import os
from dataclasses import replace
import time
import unittest
from unittest.mock import patch
from gi.repository import GLib
from desktop.assistant import delegation

from desktop.native.linux_owned_pointer_portal import OwnedPointerPortal,ProtocolRejected
from desktop.native.test_linux_owned_pointer_portal import armed
from .gnome_scoped import GnomeScopedWindow
from .gnome_live import SelectedWindowGrant,run_selected_window
from .root_visual import NativeRootVisualCapability,_NATIVE,present_native_visual_capability
from .observed_vision import DirectVisionReceiver
from .__main__ import Stop
from . import test_observed_vision as obs


class LiveSelectedWindow(unittest.TestCase):
    setUpClass=classmethod(obs.DirectObserved.setUpClass.__func__)
    arrange=obs.DirectObserved.arrange
    setup_app=obs.DirectObserved.setup_app
    call=obs.DirectObserved.call
    wait=obs.DirectObserved.wait
    prepared=obs.DirectObserved.prepared
    watching=obs.DirectObserved.watching
    wait_for_terminal=obs.DirectObserved.wait_for_terminal
    only_loopback=staticmethod(obs.DirectObserved.only_loopback)

    def run_case(self, color, rect, mode):
        # The fictional target must not collide with the actual runner PID
        # (e.g. PID 8 in a small isolated cloud namespace). Production still
        # excludes its own process exactly.
        init=obs.Pixels.__init__
        def fictional_pixels(device,*args,**kwargs):
            init(device,*args,**kwargs)
            if device.surface.owner==os.getpid():
                device.surface=replace(device.surface,owner=9)
        with patch.object(obs.Pixels,"__init__",fictional_pixels):
            self.arrange(color,rect)
        physical=self.source
        point=((rect[0]+rect[2])//2,(rect[1]+rect[3])//2)
        self.position=(3,4)
        self.events=[]
        self.thread=threading.get_ident()
        self.portal=None
        def event(name):
            self.assertEqual(threading.get_ident(),self.thread)
            self.events.append(name)
        def init_source(source,*,address,deadline,current):
            event("source")
            source.thread=self.thread;source.current=current
            source.retired=False;source.helper_version=3;source.peer=":1.33"
            source.pointer_check=source.pointer_motion=False
        def selected(source,code,*,pointer_check,pointer_motion):
            event("select")
            self.assertTrue(pointer_check and pointer_motion)
            self.assertRegex(code,r"^[0-9A-F]{6}$")
            source.pointer_check=source.pointer_motion=True
        def init_portal(portal,source):
            event("portal")
            self.portal=portal
            portal.source=source;portal.peer=":1.44";portal.contract=armed()
            portal.attempted=portal.closed=portal.closed_seen=portal.lost=False
            portal.press_ack=portal.release_ack=portal.motion_attempted=portal.motion_ack=False
        def transport(source,dest,_path,_interface,method,body,signature,*,before_write=None,**kw):
            self.assertEqual(threading.get_ident(),self.thread)
            if method=="PointerLocal":
                return GLib.Variant("(buu)",(True,*self.position))
            self.assertEqual(dest,self.portal.peer)
            self.assertEqual(signature,"()")
            session,opts,*args=body.unpack()
            self.assertEqual((session,opts),(self.portal.contract._session,{}))
            if method=="NotifyPointerMotion":
                self.assertEqual(args,[float(point[0]-3),float(point[1]-4)])
                if mode=="stop":self.host.stop_current()
                if before_write() is not True:raise ProtocolRejected("pre_dispatch_veto")
                event("motion");self.position=point
            elif method=="NotifyPointerButton":
                button,pressed=args
                self.assertEqual(button,0x110)
                if pressed:
                    self.assertEqual(self.position,point)
                    if before_write() is not True:raise ProtocolRejected("pre_dispatch_veto")
                    event("down")
                else:
                    event("up");self.device.click(self.device.sample(),self.position)
            else:raise AssertionError(method)
        def close_portal(portal):
            event("portal-close")
            return mode!="release"
        def close_source(source):event("source-close")
        for klass,name,func in (
          (GnomeScopedWindow,"__init__",init_source),
          (GnomeScopedWindow,"request",selected),
          (GnomeScopedWindow,"poll",lambda _:True),
          (GnomeScopedWindow,"surface",lambda _:physical.surface()),
          (GnomeScopedWindow,"grab",lambda _,target:physical.grab(target)),
          (GnomeScopedWindow,"_call",transport),
          (GnomeScopedWindow,"close",close_source),
          (OwnedPointerPortal,"__init__",init_portal),
          (OwnedPointerPortal,"prepare",lambda _:event("os-consent")),
          (OwnedPointerPortal,"_origin",lambda *a,**k:None),
          (OwnedPointerPortal,"_drain",lambda _:None),
          (OwnedPointerPortal,"close",close_portal),
        ):self.enterContext(patch.object(klass,name,func))
        reviewed=[]
        def review(frame,choice):
            event("review")
            reviewed.append(choice["action"] if choice else None)
            return True
        stop=Stop()
        grant=SelectedWindowGrant(self.app,self.task,DirectVisionReceiver(obs.KEY,768),
            lambda:mode!="unapproved",
            lambda target:mode!="wrong-target" and target==self.device.surface,
            lambda code:event("code"),lambda target:event("approved"),review,time.monotonic()+44)
        def run():
            return run_selected_window(self.app,self.task,stop,grant,address="unix:path=/fictional",runtime=self.tmp)
        if mode=="unapproved":
            with self.assertRaises(PermissionError):run()
            self.assertEqual(self.events,[])
            self.assertEqual(self.connects,[])
            return
        if mode in ("root","declined","no_code"):
            outer_stop=threading.Event()
            messages=[]
            cap=NativeRootVisualCapability(_NATIVE,self.app,DirectVisionReceiver(obs.KEY,768),
                ("unix:path=/fictional",self.tmp),
                lambda task,current:task is self.task and current() and mode!="declined")
            def progress(stage,value):
                messages.append((stage,value))
                return mode!="no_code" or stage!="select_window"
            result=cap.run(self.app,self.task,outer_stop,progress=progress)
            self.assertFalse(outer_stop.is_set())  # normal native cleanup is not root Stop
            if mode=="declined":
                self.assertEqual(messages,[("confirming",None)])
                self.assertEqual(self.events,[])
                self.assertEqual(self.connects,[])
                cap.close();self.assertFalse(cap.available())
                return
            if mode=="no_code":
                self.assertEqual(self.events,["source","portal","os-consent","select","portal-close","source-close"])
                self.assertEqual(self.connects,[])
                self.assertEqual(self.device.attempts,[])
                self.assertTrue(result.cleanup_known)
                return
            self.assertEqual([m[0] for m in messages],
                ["confirming","os_consent","select_window","selected","waiting_model","reviewing",
                 "reading_back","waiting_after_observation","reviewing"])
            self.assertRegex(messages[2][1],r"^[0-9A-F]{6}$")
            self.assertTrue(result.readback_changed and result.model_done)
            self.assertEqual(result.status,"needs_user_verification")
            self.assertEqual(result.receipts,("submitted","submitted"))
            self.assertEqual(self.events.count("motion"),1)
            self.assertEqual(self.events.count("down"),1)
            self.assertEqual(self.events.count("up"),1)
            self.assertEqual(self.api.received,[(point,False),(point,True)])
            cap.close();self.assertFalse(cap.available())
            return
        result=run()
        self.assertEqual((result.task_id,result.revision),(self.task.task_id,self.task.revision))
        self.assertEqual(self.events[:5],["source","portal","os-consent","select","code"])
        self.assertEqual(self.events[-2:],["portal-close","source-close"])
        self.assertTrue(stop.is_set())
        with self.assertRaises(PermissionError):run()
        if mode=="wrong-target":
            self.assertNotIn("approved",self.events)
            self.assertEqual(self.connects,[])
            self.assertEqual(self.device.attempts,[])
            self.assertTrue(result.cleanup_known)
        elif mode=="stop":
            self.assertNotIn("motion",self.events)
            self.assertNotIn("down",self.events)
            self.assertEqual(len(self.api.received),1)
        else:
            self.assertEqual(self.events.count("motion"),1)
            self.assertEqual(self.events.count("down"),1)
            self.assertEqual(self.events.count("up"),1)
            self.assertEqual(self.device.attempts,[point])
            self.assertEqual(self.api.received,[(point,False),(point,True)], (result,self.events,physical.grabs,self.api.denied))
            self.assertEqual(reviewed,["click","done"])
            # The model and even a local callback do not claim user verification.
            self.assertNotEqual(result.status,"user_verified")
            self.assertEqual(result.receipts,("submitted","submitted"))
            self.assertEqual(result.cleanup_known,mode!="release")
            events=tuple(self.events)
            # A fresh apparent local permit still cannot replay the same
            # already claimed original delegation, even with a fresh Stop.
            replay=SelectedWindowGrant(self.app,self.task,DirectVisionReceiver(obs.KEY,768),
                lambda:True,lambda target:True,lambda code:None,lambda target:None,
                review,time.monotonic()+44)
            with self.assertRaises(PermissionError):
                run_selected_window(self.app,self.task,Stop(),replay,address="unix:path=/fictional",runtime=self.tmp)
            self.assertEqual(tuple(self.events),events)
            self.assertEqual(self.api.received,[(point,False),(point,True)])
            if mode=="release":self.assertEqual(result.status,"release_unknown")

    def test_actual_original_task_selected_actor_and_dynamic_point(self):
        self.run_case("红",(11,16,25,32),"ok")
    def test_actual_different_target_and_unknown_close(self):
        self.run_case("蓝",(60,43,76,57),"release")
    def test_no_grant_does_not_open_any_native_channel(self):
        self.run_case("红",(11,16,25,32),"unapproved")
    def test_wrong_selected_actor_never_sends_image_or_input(self):
        self.run_case("红",(11,16,25,32),"wrong-target")
    def test_original_stop_at_motion_boundary(self):
        self.run_case("红",(11,16,25,32),"stop")

    def test_root_capability_actual_worker_projection_no_second_brain(self):
        # Same real original Task + native software producer + local TLS.
        # Count plain exact-task rereads, not the linked owner/Stop check,
        # or the actual final challenge. Hundreds of duplicate reads of
        # the same task previously exhausted the unchanged short gates.
        calls=0
        original=delegation.current
        def counted(*args,**kwargs):
            nonlocal calls
            calls+=1
            return original(*args,**kwargs)
        with patch.object(delegation,"current",counted):
            self.run_case("蓝",(60,43,76,57),"root")
        self.assertLess(calls,350)
    def test_root_native_declines_before_source(self):
        self.run_case("红",(11,16,25,32),"declined")
    def test_root_cannot_capture_without_real_code_projection(self):
        self.run_case("红",(11,16,25,32),"no_code")
    def test_native_setup_without_supported_environment_no_prompt(self):
        with patch.dict("os.environ",{"XDG_SESSION_TYPE":"x11"},clear=True):
            self.assertIsNone(present_native_visual_capability(object()))
