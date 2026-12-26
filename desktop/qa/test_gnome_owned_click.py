"""Actual original task journal/Executor/native dispatch gate with fictional
window/transport observations and a separate simulated fixture receipt.
No GDBus connection, Gtk, input, actual screen, model, or API.
"""
from contextlib import closing
from pathlib import Path
import os
import sqlite3
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import patch

from PIL import Image,ImageDraw
from gi.repository import GLib
from desktop.assistant.session import Assistant
from desktop.assistant import delegation
from desktop.dsh_visual.gnome_scoped import GnomeScopedWindow,_ProcessPin,_surface
from desktop.native.linux_owned_pointer_portal import OwnedPointerPortal, ProtocolRejected
from desktop.native.test_linux_owned_pointer_portal import armed
from .gnome_owned_click import OwnedClickBackend,execute_fixture
from .owned_xvfb_window import WIDTH,HEIGHT,MARK,BEFORE,AFTER


class OwnedClickSoftware(unittest.TestCase):
    def trial(self,mode):
        with TemporaryDirectory() as directory:
            app=Assistant(Path(directory)/"state.sqlite3")
            pin=_ProcessPin(os.getpid())
            try:
                task=delegation.start(app,"KouWen-QA","fictional single click")
                stop=Event()
                target=_surface((15,pin.pid,1,WIDTH,HEIGHT),pin)
                source=object.__new__(GnomeScopedWindow)
                source.pointer_check=True;source.retired=False
                portal=object.__new__(OwnedPointerPortal)
                portal.source=source;portal.attempted=portal.closed=portal.closed_seen=False
                portal.press_ack=portal.release_ack=False
                portal.peer=":1.44";portal.contract=armed()
                events=[]
                state={"effect":False,"invalid":False,"reads":0}
                def surface():
                    if state["invalid"]:raise PermissionError("fictional owner lost")
                    return target
                def grab(_):
                    state["reads"]+=1
                    image=Image.new("RGB",(WIDTH,HEIGHT),"black")
                    x,y,w,h=MARK
                    ImageDraw.Draw(image).rectangle((x,y,x+w-1,y+h-1),
                            fill=tuple((AFTER if state["effect"] else BEFORE).to_bytes(3,"big")))
                    return image
                def transport(_dest,_path,_interface,method,body,signature,*,cleanup=False,before_write=None,**_):
                    self.assertEqual(method,"NotifyPointerButton")
                    session,opts,button,pressed=body.unpack()
                    self.assertEqual((session,opts,button),(portal.contract._session,{},0x110))
                    if pressed:
                        if mode=="late_veto":stop.set()
                        # Same code as actual GDBus pre-write boundary, no call
                        # to a system bus or input device in this test.
                        if before_write() is not True:raise ProtocolRejected("pre_dispatch_veto")
                        events.append("down")
                        if mode=="ambiguous":raise ProtocolRejected("fictional lost ack")
                        if mode=="owner_change":state["invalid"]=True
                    else:
                        events.append("up")
                        if mode=="release_unknown":raise ProtocolRejected("fictional unknown up")
                        if mode=="ok":state["effect"]=True
                    return None
                # Use actual OwnedPointerPortal.click_once, actual backend,
                # real linked app/task/journal and original screen/loop. Only
                # physical source/IPC observations are explicitly substituted.
                with (patch.object(source,"surface",side_effect=surface),
                      patch.object(source,"grab",side_effect=grab),
                      patch.object(source,"check_point",return_value=mode!="off_point"),
                      patch.object(source,"_call",side_effect=transport),
                      patch.object(portal,"_origin",return_value=None),
                      patch.object(portal,"_drain",return_value=None)):
                    backend=OwnedClickBackend(source,portal,pin,lambda:not stop.is_set())
                    result,facts=execute_fixture(app,task,backend,active=lambda:not stop.is_set(),
                                                 receipt=lambda:state["effect"])
                with closing(sqlite3.connect(app.path)) as db:
                    rows=db.execute("SELECT state,goal_verified,task_id,revision FROM visual_input_receipt").fetchall()
                for row in rows:self.assertEqual(row[2:],(task.task_id,task.revision))
                return result,facts,events,[(r[0],r[1]) for r in rows],state
            finally:
                pin.close();app._dsh_live_creator.close()

    def test_original_checked_loop_only_one_submission_and_new_frame(self):
        status,facts,events,rows,state=self.trial("ok")
        self.assertEqual(status,"needs_user")
        self.assertTrue(facts["readback"] and facts["fixture_receipt"] and facts["submission_receipt"])
        self.assertEqual(events,["down","up"]);self.assertGreaterEqual(state["reads"],3)
        self.assertEqual(rows,[("submitted",0)])  # no fake human verification

    def test_final_veto_not_sent_and_no_release_for_no_down(self):
        status,facts,events,rows,_=self.trial("late_veto")
        self.assertEqual(status,"stopped")
        self.assertEqual(events,[]);self.assertEqual(rows,[("not_sent",0)])
        self.assertFalse(facts["readback"])

    def test_ambiguous_down_or_release_unknown_no_retry(self):
        for mode in ("ambiguous","release_unknown"):
            with self.subTest(mode=mode):
                status,facts,events,rows,_=self.trial(mode)
                self.assertEqual(status,"input_outcome_unknown")
                self.assertEqual(events,["down","up"])
                self.assertEqual(rows,[("unknown",0)]);self.assertFalse(facts["readback"])

    def test_wrong_point_or_target_loss_never_verified(self):
        status,facts,events,rows,_=self.trial("off_point")
        self.assertEqual(status,"stale");self.assertEqual(events,[]);self.assertEqual(rows,[])
        status,facts,events,rows,_=self.trial("owner_change")
        self.assertEqual(status,"readback_unavailable")
        self.assertEqual(events,["down","up"]);self.assertEqual(rows,[("submitted",0)])
        self.assertFalse(facts["readback"])


if __name__=="__main__":unittest.main()
