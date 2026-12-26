"""Owned-data-only actual original Host/Scope/Executor fixture for an official Agent.

No desktop, portal, network, credentials, product command or native backend.
The parent Node fixture owns a real official Session and its synthetic adapter.
This pipe is deliberately NOT a proposed production authorization protocol.
"""
import argparse
import base64
from contextlib import nullcontext
import json
import os
import random
import socket
import sqlite3
import sys
import threading
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PIL import Image, ImageDraw
from desktop.assistant import Assistant, delegation, visual_effects
from desktop.control.readback import scope_issue
from desktop.dsh_visual.native import ForegroundScreen, Surface
from desktop.dsh_visual.pet_scope import Platform, ScopeAccess
from desktop.dsh_visual.scope_relay import LoopbackReceiver
from desktop.qa.native_official_companion_text import CompanionHost


def read_line():
    raw=sys.stdin.buffer.readline(16_384)
    if not raw or len(raw)>=16_384:raise RuntimeError("fixture pipe closed")
    value=json.loads(raw)
    if type(value) is not dict:raise ValueError("invalid fixture response")
    return value


def emit(value):
    sys.stdout.write(json.dumps(value,ensure_ascii=True,separators=(",",":"))+"\n")
    sys.stdout.flush()


class FixtureWindow:
    """Pixels and physical receipt are separated. No real device code."""
    requires_post_ready_veto=True
    palette={"red":(204,41,52),"blue":(43,98,208),"green":(55,180,81)}
    def __init__(self,seed):
        rng=random.Random(seed)
        self.rect={}
        positions=[(rng.randint(4,13),rng.randint(5,15)),
                   (rng.randint(55,64),rng.randint(5,15)),
                   (rng.randint(27,42),rng.randint(39,45))]
        rng.shuffle(positions)
        for color,(x,y) in zip(self.palette,positions):self.rect[color]=(x,y,x+20,y+16)
        self.selected=None;self.count=0
        self.identity=Surface(55,96,68,1,8,32)
    def surface(self):return self.identity
    def grab(self,target):
        assert target==self.identity
        im=Image.new("RGB",(target.width,target.height),(8,9,15));d=ImageDraw.Draw(im)
        for color,r in self.rect.items():d.rectangle(r,fill=(245,245,245) if self.selected==color else self.palette[color])
        return im
    def ready(self,target,point):return target==self.identity and point is not None
    def send(self,*_):raise AssertionError("requires original checked write boundary")
    def send_checked(self,target,point,key,mark_started):
        if self.count or not self.ready(target,point) or key is not None or not mark_started():return False
        self.count+=1;x,y=point
        for color,(x1,y1,x2,y2) in self.rect.items():
            if x1<=x<=x2 and y1<=y<=y2:self.selected=color;return True
        raise RuntimeError("fixture hit no button")


class OfficialFixtureConversation:
    """Substitute only official transport in test; actual Host owns delegation."""
    is_loopback_fixture=True
    restarted=False
    def __init__(self):self.bound=None;self.closed=False;self.spent=False
    def reserve(self):
        if self.spent or self.closed:return False
        self.spent=True;return True
    def ask(self,owner,request_id,text,admit,*,task_id,revision,current,**kwargs):
        assert self.bound is None and admit() is True and current() is True
        self.bound=dict(taskId=task_id,revision=revision,requestId=request_id)
        emit(dict(kind="original_goal",**self.bound,goal=text))
        answer=read_line()
        assert set(answer)=={"kind","sessionId","text"} and answer["kind"]=="original_reply" and current() is True
        self.session=answer["sessionId"];return answer["text"]
    def reset(self):self.closed=True
    def reset_task(self,task_id,revision):self.reset()


class SameSessionDecisions:
    """Only the actual scope's original cancellable runner calls this model boundary."""
    def __init__(self,conversation,task,stop,owner):
        self.conversation,self.task,self.stop,self.owner=conversation,task,stop,owner
        self.index=0;self.last=None
    def decide_observed(self,goal,frame,history,witness):
        assert self.conversation.bound["taskId"]==self.task.task_id and self.conversation.bound["revision"]==self.task.revision
        assert self.owner() is True and self._page_witness() is True and witness.ask() is True
        assert not self.stop.is_set() and witness.current() is True
        if self.index==0:assert not history
        else:
            # Original control.loop already checked post-dispatch time/scope;
            # retain only same source, a genuinely newer/different pixel proof.
            assert len(history)==1 and history[0]["pixelsChanged"] is True
            assert self.last is not None and scope_issue(self.last,frame,required=True) is None
            assert frame.captured>self.last.captured and frame.png!=self.last.png
        self.index+=1;self.last=frame
        # Only synthetic local pipe. No file/object save, provider credentials
        # or durable image attachment. Actual adapter holds one ephemeral frame.
        emit(dict(kind="current_frame",**self.conversation.bound,sessionId=self.conversation.session,
                  step=self.index,width=frame.width,height=frame.height,goal=goal,
                  png=base64.b64encode(frame.png).decode("ascii")))
        response=read_line()
        if self.stop.is_set():raise RuntimeError("fixture withdrawn")
        assert set(response)=={"kind","step","decision"} and response["kind"]=="decision" and response["step"]==self.index
        return json.dumps(response["decision"],ensure_ascii=True)
    def reset(self):self.last=None


def wait(f,seconds=8.):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        v=f()
        if v:return v
        time.sleep(.02)
    raise RuntimeError("owned fixture did not settle")


def exercise(goal,seed,cancel):
    io=FixtureWindow(seed);conv=OfficialFixtureConversation();models=[]
    plat=Platform();plat.focus_delay=0.;plat.open=lambda:ForegroundScreen(io);plat.screen_lease=nullcontext
    # Existing *fixture-only* destination type. Its network/model method is
    # replaced below by this same official Session pipe, and all sockets blocked.
    plat.destination=LoopbackReceiver(45123)
    def model(receiver,stop,task,owner):
        assert receiver is plat.destination and not models
        m=SameSessionDecisions(conv,task,stop,owner);models.append(m);return m
    def deny(*a,**k):raise AssertionError("device/network unavailable in owned software fixture")
    with TemporaryDirectory(prefix="kw-owned-official-vision-") as d, patch.object(LoopbackReceiver,"model",new=model), patch.object(socket,"socket",new=deny):
        app=Assistant(Path(d)/"state.sqlite3")
        host=CompanionHost(app,dsh=conv,dsh_project_name="fiction",
            scope_access=ScopeAccess(plat,frozenset({"input"})))
        watch_stop=threading.Event();watch=None
        try:
            assert host.command(dict(kind="text",text="DSH 新任务 "+goal)) is True
            wait(lambda:host.phase=="done" and host._local_reply is None)
            task=host._dsh_task;assert task is not None and task.goal==goal and delegation.current(app,task)
            assert (task.task_id,task.revision)==(conv.bound["taskId"],conv.bound["revision"])
            ids={"taskId":task.task_id,"revision":task.revision}
            lane=host._pet_preview
            def cmd(kind,**kw):return lane.command(host,dict(kind=kind,**ids,**kw))
            offered=cmd("dsh_preview_prepare");ids["offerId"]=offered["previewOffer"]["offerId"]
            assert cmd("dsh_preview_start")=={}
            wait(lambda:lane.attempt.status=="awaiting_permissions")
            assert io.count==0
            assert cmd("dsh_scope_prepare",mode="input")
            scope=lane.attempt.scope;token=scope.token
            wait(lambda:scope.phase=="offered")
            assert io.count==0 and not scope.used
            # Distinct original permission and original per-action review;
            # these are fictional trusted-page gestures, not a real human.
            assert cmd("dsh_scope_grant",scopeId=token)=={}
            def page():
                while not watch_stop.wait(.05):
                    r=cmd("dsh_scope_read",scopeId=token)
                    if r and (n:=r["permissionScope"]["presenceId"]):cmd("dsh_scope_presence",scopeId=token,presenceId=n)
            watch=threading.Thread(target=page,daemon=True);watch.start()
            wait(lambda:scope.phase=="step")
            p=cmd("dsh_scope_read",scopeId=token)["permissionScope"]
            assert p["action"]["action"]=="click" and io.count==0
            if cancel:
                assert host.command(dict(kind="dsh_stop",taskId=task.task_id,revision=task.revision)) is True
                assert cmd("dsh_scope_step",scopeId=token,actionId=p["actionId"],accept=True) is None
                wait(lambda:scope.stop.is_set())
                assert io.count==0
                emit(dict(kind="result",cancelled=True,submissions=0,modelSteps=1,persistentImages=0))
            else:
                assert cmd("dsh_scope_step",scopeId=token,actionId=p["actionId"],accept=True)=={}
                wait(lambda:scope.phase=="finished")
                view=host.snapshot()
                assert view["dshPreview"]["taskId"]==task.task_id
                assert view["dshPreview"]["revision"]==task.revision
                assert view["dshPreview"]["actionReceipt"]=="submitted_unverified"
                with sqlite3.connect(app.path) as db:receipts=visual_effects.receipts(db,task.project)
                assert len(receipts)==1 and receipts[0][2:]==(1,task.task_id,task.revision,"submitted",0)
                assert io.count==1 and models[0].index==2
                # Content-free same Host native snapshot for original briefing
                # projection. Model information, pixels, task goal stay private.
                emit(dict(kind="result",cancelled=False,submissions=io.count,selected=io.selected,
                          modelSteps=models[0].index,persistentImages=0,
                          observation={k:view[k] for k in ("phase","taskId","receiptCurrent","dshTask","dshPreview","replySource")}))
        finally:
            watch_stop.set()
            if watch is not None:watch.join(1)
            host.begin_shutdown()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fictional-only",action="store_true",required=True)
    p.add_argument("--goal",required=True);p.add_argument("--seed",type=int,required=True)
    p.add_argument("--cancel",action="store_true")
    a=p.parse_args()
    if any(os.environ.get(k) for k in ("DISPLAY","WAYLAND_DISPLAY","DBUS_SESSION_BUS_ADDRESS")):return 2
    exercise(a.goal,a.seed,a.cancel)
    return 0

if __name__=="__main__":raise SystemExit(main())
