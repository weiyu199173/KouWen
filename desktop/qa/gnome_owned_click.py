"""One pointer action in a newly created fixture, using the original Executor.

Only this QA adapter can consume the explicit whole-seat pointer candidate.
No caller-supplied app, window, button, motion, keyboard, screen or model.
"""
from contextlib import closing
import io
import json
import sqlite3
import time
from PIL import Image

from desktop.control.loop import run
from desktop.dsh_visual.native import ForegroundScreen
from desktop.assistant import delegation, visual_progress, visual_effects
from .owned_xvfb_window import WIDTH,HEIGHT,BUTTON,MARK,BEFORE,AFTER
from desktop.native.linux_owned_pointer_portal import OwnedPointerPortal
from desktop.dsh_visual.gnome_scoped import GnomeScopedWindow,_ProcessPin

POINT=(BUTTON[0]+BUTTON[2]//2,BUTTON[1]+BUTTON[3]//2)


class OwnedClickBackend:
    """Prospective exact, no arbitrary target: trusted QA-created actual child."""

    requires_post_ready_veto=True
    def __init__(self,source,portal,pin,active):
        if (type(source) is not GnomeScopedWindow or type(portal) is not OwnedPointerPortal
                or portal.source is not source or type(pin) is not _ProcessPin
                or not source.pointer_check or not portal.ready() or not active()):
            raise PermissionError("owned explicit scope unavailable")
        self.source,self.portal,self.pin,self.active=source,portal,pin,active
        self.target=self.surface()
    def surface(self):
        if not self.active() or not self.pin.current():raise PermissionError("fixture retired")
        target=self.source.surface()
        if (target.owner!=self.pin.pid or target.generation!=self.pin.identity[2]
                or (target.width,target.height)!=(WIDTH,HEIGHT)):
            raise PermissionError("not the actual owned fixture")
        if hasattr(self,"target") and target!=self.target:raise PermissionError("fixture changed")
        return target
    def grab(self,target):
        if self.surface()!=target:raise PermissionError("fixture changed")
        return self.source.grab(target)
    def ready(self,target,point):
        try:return (self.surface()==target and point==POINT and self.portal.ready()
                    and self.source.check_point(point) and self.active())
        except Exception:return False
    def send_checked(self,target,point,key,mark_started):
        # Last real pre-press pick. No source/target from model or command-line.
        if key is not None or not self.ready(target,point):return False
        return self.portal.click_once(mark_started)
    def send(self,*_):raise PermissionError("requires original checked dispatch")


def marker(frame):
    with Image.open(io.BytesIO(frame.png),formats=("PNG",)) as image:
        image=image.convert("RGB")
        x,y,w,h=MARK
        p=image.getpixel(((x+w//2)*image.width//WIDTH,(y+h//2)*image.height//HEIGHT))
        return int.from_bytes(bytes(p),"big")


def execute_fixture(app,task,backend,*,active,receipt):
    """Same original linked task + P0 journal + ForegroundScreen + loop.

    The fixed local fixture proposal is NOT a model. A second independently
    captured green marker and fixture's actual button receipt are reported
    as software/fixture facts, never marked user_verified.
    """
    screen=ForegroundScreen(backend)
    record,revoked,screen.effect_gate=visual_progress.begin_linked(app,task)
    facts={"requested":False,"readback":False,"fixture_receipt":False,"submission_receipt":False}
    def stopped():return not active() or revoked() or not delegation.current(app,task)
    def decide(_goal,frame,history):
        if not history and not facts["requested"] and marker(frame)==BEFORE:
            facts["requested"]=True
            # Map the known fixed button center from logical to actual pixels.
            x=(POINT[0]*frame.width+WIDTH-1)//WIDTH
            y=(POINT[1]*frame.height+HEIGHT-1)//HEIGHT
            return json.dumps(dict(action="click",x=x,y=y,
                                   evidence="owned fictional marker",expected="owned button repaint"))
        if len(history)==1 and facts["requested"]:
            facts["readback"]=marker(frame)==AFTER
            facts["fixture_receipt"]=receipt() is True
        return json.dumps(dict(action="ask",evidence="fixture report only",expected="no further input"))
    def confirm(choice):
        # Scope consent and actual user-selected test window already granted.
        # Avoid exceeding the source's 100ms acquisition interval.
        if choice["action"]!="click":return False
        time.sleep(.12)
        return not stopped()
    def progress(stage):
        if not record(stage,live=True):raise PermissionError("original task receipt unavailable")
    status="interrupted"
    recorded=False
    try:
        status=run(task.goal,screen,decide,confirm,stopped,steps=2,progress=progress)
        recorded=record(status)
        if not recorded:
            status="interrupted";facts["readback"]=facts["fixture_receipt"]=False
        elif status=="needs_user" and facts["readback"] and facts["fixture_receipt"]:
            with closing(sqlite3.connect(app.path.as_uri()+"?mode=ro",uri=True,timeout=0)) as db:
                rows=visual_effects.receipts(db,task.project)
                facts["submission_receipt"]=(len(rows)==1 and rows[0][2:]==(
                    1,task.task_id,task.revision,"submitted",0))
        return status,facts
    finally:
        try:
            if not recorded:record("interrupted")
        finally:screen.close()
