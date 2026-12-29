"""Original Linux runner callback and geometry contracts, no GTK display or device."""
import json
import re
import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch

from desktop.native import linux_overlay as overlay


class _Stub:
    # Native GTK software-shaped test doubles. The actual _run, layout
    # parser, placement methods and XShape calls are not substituted.
    def __getattr__(self,name):
        return lambda *args, **kwargs: None


class _Window(_Stub):
    def __init__(self):
        self.xy=(0,0);self.moves=[];self.opacity=0
    def move(self,x,y):
        self.xy=(x,y);self.moves.append(self.xy)
    def get_position(self):return self.xy
    def get_origin(self):return (True,*self.xy)
    def get_window(self):return self
    def get_state(self):return 1
    def get_xid(self):return 9
    def set_opacity(self,x):self.opacity=x
    def destroy(self):pass


class _Manager(_Stub):
    def __init__(self):self.handlers={}
    def connect(self,name,callback):self.handlers[name]=callback
    def emit(self,name,data):
        result=NS(get_js_value=lambda:NS(to_string=lambda:json.dumps(data)))
        self.handlers['script-message-received::'+name](self,result)


class _View(_Stub):
    def __init__(self,manager):
        self.manager=manager;self.anchors=[]
    def get_settings(self):return self
    def find_property(self,p):return False
    def get_uri(self):return 'http://127.0.0.1:45817/#'+'a'*43
    def get_allocation(self):return NS(width=388,height=540)
    def get_scale_factor(self):return 1
    def run_javascript(self,script,*args):
        m=re.fullmatch(r'window\.__kwNativeAnchor\?\.\((.*)\)',script)
        if m:self.anchors.append(json.loads('['+m[1]+']'))


class _Shape:
    def __init__(self):self.rows=[]
    def set(self,xid,regions=(),scale=1):self.rows.append((xid,tuple(regions),scale))
    def close(self):pass


class Runner:
    WORK=(0,28,1440,872);ORB=(176,139)
    def __init__(self,scenario,*,setup=None):
        self.window=_Window();self.manager=_Manager();self.view=_View(self.manager)
        self.shape=_Shape();self.screen=_Stub();self.ptr=(720,464)
        self.monitor=NS(get_workarea=lambda:NS(x=0,y=28,width=1440,height=872))
        self.disp=NS(get_name=lambda:':synthetic',sync=lambda:None,
            get_default_seat=lambda:NS(get_pointer=lambda:NS(get_position=lambda:(self.screen,*self.ptr))),
            get_monitor_at_point=lambda *args:self.monitor,get_primary_monitor=lambda:self.monitor)
        self.check=None;self.timers=[]
        gdk=NS(WindowTypeHint=NS(UTILITY=1),RGBA=_Stub,WindowState=NS(ABOVE=1))
        gtk=NS(Window=lambda **kw:self.window,WindowType=NS(TOPLEVEL=1),
            CssProvider=_Stub,StyleContext=_Stub(),STYLE_PROVIDER_PRIORITY_APPLICATION=600,STYLE_PROVIDER_PRIORITY_USER=800,
            GestureMultiPress=NS(new=lambda *args:_Stub()),PropagationPhase=NS(CAPTURE=1),
            main=lambda:scenario(self),main_level=lambda:0,main_quit=lambda:None)
        def timeout_add(_ms,fn):
            self.check=fn;self.timers.append((_ms,fn));return len(self.timers)
        glib=NS(timeout_add=timeout_add,unix_signal_add=lambda *args:2,PRIORITY_DEFAULT=1,
            MainContext=NS(default=lambda:NS(find_source_by_id=lambda _id:False)))
        web=NS(UserContentManager=lambda:self.manager,WebContext=NS(new_ephemeral=lambda:_Stub()),
            WebView=lambda **kw:self.view,UserStyleSheet=NS(new=lambda *args:None),
            UserContentInjectedFrames=NS(TOP_FRAME=1),UserStyleLevel=NS(USER=1),
            UserScript=NS(new=lambda *args:None),UserScriptInjectionTime=NS(END=1),LoadEvent=NS(STARTED=1))
        server=NS(origin='http://127.0.0.1:45817',token='a'*43)
        if setup is not None:setup(self,server,gtk)
        with patch.object(overlay,'InputShape',return_value=self.shape):
            overlay._run(server,gdk,glib,gtk,web,self.disp,self.screen)

    def layout(self,number,box,extra=()):
        self.box=box
        self.manager.emit('xukongOverlayLayout',dict(w=388,h=540,scale=1,placement=number,
            orb=box,areas=[list(box)+[min(self.ORB)/2],*extra],focus=[]))

    def acknowledge(self,anchor=None):
        n,sx,sy,mx,my,_rail,*pin=anchor or self.view.anchors[-1];ow,oh=self.ORB
        if len(pin)==2:l,t=pin[0]-ow/2,pin[1]-oh/2
        else:
            l=mx if sx=='left' else 388-mx-ow
            t=my if sy=='top' else 540-my-oh
        self.layout(n,[l,t,l+ow,t+oh])

    def center(self):return (self.window.xy[0]+(self.box[0]+self.box[2])/2,
                              self.window.xy[1]+(self.box[1]+self.box[3])/2)

    def pointer(self,op,serial,x,y):
        self.ptr=(x,y);cx=(self.box[0]+self.box[2])/2;cy=(self.box[1]+self.box[3])/2
        # Run the SAME regression against the exact pre-fix callback wire
        # format and against the new native gesture serial.
        msg=[op,serial,x,y,cx,cy] if 'dragSerial' in overlay.SCRIPT else [op,x,y,cx,cy]
        self.manager.emit('xukongPetMove',msg)

    def startup(self):
        self.layout(0,[204,393,380,532])
        self.acknowledge()
        assert self.check and self.check() is False
        assert self.window.opacity==1


class NativeDragStability(unittest.TestCase):
    def test_actual_runner_no_middle_line_jump_or_queue_of_stale_reflows(self):
        def scenario(r):
            r.startup();self.assertEqual(r.center(),(720,464))
            old_xy=r.window.xy;old_anchor=r.view.anchors[-1];num=len(r.view.anchors)
            r.pointer('begin',1,720,464)
            r.pointer('move',1,720,463)
            # Actual GTK runner must NOT move the old box hundreds of pixels
            # in the opposite direction while an async new anchor is pending.
            self.assertLessEqual(abs(r.window.xy[1]-old_xy[1]),2)
            self.assertEqual(r.view.anchors[-1][2],old_anchor[2])
            for y in (465,462,466,463,467):
                r.pointer('move',1,720,y)
            self.assertLessEqual(len(r.view.anchors),num+1)
            # A real obsolete page-layout message cannot cancel or complete
            # the placement transaction.
            anchor=r.view.anchors[-1]
            if anchor[0]>old_anchor[0]:
                old_box=list(r.box);r.layout(old_anchor[0],old_box)
                self.assertEqual(r.window.xy,old_xy)
                self.assertEqual(r.shape.rows[-1][1],())
                r.acknowledge(anchor)
            self.assertEqual(r.center(),(720,467))
            self.assertEqual(r.view.anchors[-1][2],old_anchor[2])
            self.assertTrue(r.shape.rows[-1][1])
            r.pointer('end',1,720,467)
        Runner(scenario)

    def test_actual_runner_reaches_edge_then_repositions_surroundings_without_ball_jump(self):
        def scenario(r):
            r.startup();r.pointer('begin',1,720,464)
            for x,y in [(90,110),(1350,800),(100,100),(720,105)]:
                r.pointer('move',1,x,y)
                for _ in range(5):
                    if not r.shape.rows[-1][1]:r.acknowledge()
                    else:break
                target=(max(96,min(1440-96,x)),max(28+77.5,min(900-77.5,y)))
                self.assertAlmostEqual(r.center()[0],target[0],delta=.51)
                self.assertAlmostEqual(r.center()[1],target[1],delta=.51)
                self.assertGreaterEqual(r.window.xy[0],0)
                self.assertGreaterEqual(r.window.xy[1],28)
                self.assertLessEqual(r.window.xy[0]+388,1440)
                self.assertLessEqual(r.window.xy[1]+540,900)
            before=r.center();old_xy=r.window.xy;release_anchor=r.view.anchors[-1][0]
            r.pointer('end',1,720,105)
            # Layout may now choose the other side for the future bubble
            # rail, but must not pre-move the old orb. A temporarily
            # retained exact same-pin orb shape is NOT a placement ACK.
            self.assertEqual(r.window.xy,old_xy)
            if r.view.anchors[-1][0]!=release_anchor:r.acknowledge()
            self.assertEqual(r.center(),before)
            self.assertEqual(r.view.anchors[-1][2],'top')
            self.assertTrue(r.shape.rows[-1][1])
            # A stale previous gesture cannot end or move the successor.
            r.pointer('begin',2,*before)
            r.pointer('end',1,*before);r.pointer('move',1,720,500)
            next_anchor=r.view.anchors[-1][0]
            r.pointer('move',2,720,130)
            if r.view.anchors[-1][0]!=next_anchor or not r.shape.rows[-1][1]:r.acknowledge()
            self.assertAlmostEqual(r.center()[1],130,delta=.51)
            r.pointer('end',2,720,130)
        Runner(scenario)

    def test_motion_uses_measured_room_not_monitor_half_and_preserves_negative_monitor(self):
        box=(204,393,380,532);frame=overlay.OrbFrame(-388,-300,388,540,'right','bottom',-96,162.5,8,8,340)
        work=(-1440,-300,1440,872);allocation=(388,540)
        # A validated 120-high physical bubble region above the ball must
        # inform the direction decision, not a fabricated full dock area.
        areas=[(*box,69.5),(208,253,370,373,14)]
        for center in [(-720,135),(-720,137),(-720,120),(-710,138)]:
            f=overlay.motion_orb_frame(work,center,box,allocation,frame,areas)
            self.assertEqual(f.vertical,'bottom')
            self.assertEqual(f.horizontal,'right')
        near_top=overlay.motion_orb_frame(work,(-720,-222),box,allocation,frame,areas)
        self.assertEqual(near_top.vertical,'top')
        self.assertGreaterEqual(near_top.y,-300)


if __name__=='__main__':unittest.main()
