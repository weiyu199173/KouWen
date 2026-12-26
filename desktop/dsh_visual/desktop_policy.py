"""GNOME46 local policy metadata for the actual Freefall full-desktop grant.

No screenshot/keyboard/clipboard API in this helper. Before any provider sees
pixels, real compositor metadata brackets source PTS and masks known sensitive
windows, native assistant UI, and notification banners locally. This is not a
claim that all sensitive contents within arbitrary apps can be recognized.
"""
from dataclasses import dataclass
import io
import json
import math
import os
import re
import secrets
import threading
import time

from .freefall_native import NativeUnavailable, NativeFrame, NativeReviewScope
from .gnome_scoped import _ProcessPin
from desktop.native.linux_window_portal_contract import _gi

_NAME='org.kouwen.ScopedWindow1';_PATH='/org/kouwen/ScopedWindow1';_SHELL='org.gnome.Shell'
_DBUS='org.freedesktop.DBus';_DBUS_PATH='/org/freedesktop/DBus'
_IDLE='org.gnome.Mutter.IdleMonitor';_IDLE_PATH='/org/gnome/Mutter/IdleMonitor/Core'


@dataclass(frozen=True)
class DesktopPolicySample:
    epoch:int
    sampled_ns:int
    epoch_started_ns:int
    monitor:tuple
    masks:tuple
    focus:int
    focus_masked:bool
    focus_rect:tuple|None
    shell_overview:bool=False


def _rect(value, monitor=None):
    if type(value) is not list or len(value)!=4 or any(type(n) is not int for n in value) or min(value[2:])<=0:
        raise NativeUnavailable('desktop protection geometry unavailable')
    r=tuple(value)
    if monitor and not (monitor[0]<=r[0] and monitor[1]<=r[1] and r[0]+r[2]<=monitor[0]+monitor[2] and r[1]+r[3]<=monitor[1]+monitor[3]):
        raise NativeUnavailable('desktop protection geometry changed')
    return r


def _sample(value,lo,hi):
    if type(value) is not dict or set(value)!={'phase','epoch','sampled_us','epoch_started_us','monitor','masks','focus','focus_masked','focus_rect','shell_overview'} or value['phase']!='active':
        raise NativeUnavailable('desktop protection inactive')
    epoch,ts,started=value['epoch'],value['sampled_us'],value['epoch_started_us']
    if (type(epoch) is not int or epoch<=0 or type(ts) is not int or type(started) is not int or not 0<started<=ts or not lo<=ts*1000<=hi
            or type(value['focus']) is not int or value['focus']<0 or type(value['focus_masked']) is not bool or type(value['shell_overview']) is not bool or type(value['masks']) is not list):
        raise NativeUnavailable('desktop protection source time unknown')
    monitor=_rect(value['monitor']);masks=tuple(_rect(r,monitor) for r in value['masks'])
    focus=_rect(value['focus_rect'],monitor) if value['focus_rect'] is not None else None
    if bool(value['focus'])!=(focus is not None):raise NativeUnavailable('desktop focus unknown')
    return DesktopPolicySample(epoch,ts*1000,started*1000,monitor,masks,value['focus'],value['focus_masked'],focus,value['shell_overview'])


def _same(a,b):
    return (a.epoch,a.epoch_started_ns,a.monitor,a.masks,a.focus,a.focus_masked,a.focus_rect,a.shell_overview)==(b.epoch,b.epoch_started_ns,b.monitor,b.masks,b.focus,b.focus_masked,b.focus_rect,b.shell_overview)


def _pixel_rect(rect,frame):
    x,y,w,h=frame.geometry
    sx,sy=frame.width/w,frame.height/h
    return (max(0,math.floor((rect[0]-x)*sx)),max(0,math.floor((rect[1]-y)*sy)),
            min(frame.width,math.ceil((rect[0]+rect[2]-x)*sx)),min(frame.height,math.ceil((rect[1]+rect[3]-y)*sy)))


def protect_frame(frame,pre,post):
    # Same actual protection epoch before AND after the exact producer time;
    # returning to the same geometry after observed lifecycle cannot revive.
    if (type(frame) is not NativeFrame or not _same(pre,post) or not pre.epoch_started_ns<=frame.pts_ns<=post.sampled_ns
            or tuple(frame.geometry)!=pre.monitor or len(frame.rgb)!=frame.width*frame.height*3):return None
    from PIL import Image,ImageDraw
    image=Image.frombytes('RGB',(frame.width,frame.height),frame.rgb)
    draw=ImageDraw.Draw(image)
    for rect in post.masks:
        left,top,right,bottom=_pixel_rect(rect,frame)
        if right>left and bottom>top:draw.rectangle((left,top,right-1,bottom-1),fill=(0,0,0))
    target=io.BytesIO();image.save(target,format='PNG');return target.getvalue()


def _touches(point,rect):return rect[0]<=point[0]<rect[2] and rect[1]<=point[1]<rect[3]


# Exact canonical pointer forms proposed to the real Freefall parser. Its
# Rust int() accepts i32-range decimal pixels and rounds ties-to-even. Keep
# precisely the same integer pixels for local masking and the native write.
_POINTER_COUNTS={'move':2,'click':2,'rightclick':2,'right_click':2,'double':2,'drag':4,'scroll':4}
_NUMBER=re.compile(r'-?[0-9]+(?:\.[0-9]+)?',re.ASCII)
CORRECTABLE_REVIEW_REASONS=frozenset({
    'keyboard_focus_unavailable','keyboard_focus_protected','keyboard_syntax_invalid',
    'pointer_syntax_invalid','pointer_outside_observation','pointer_protected_target',
    'pointer_protected_drag','action_kind_unsupported','app_selection_unavailable','app_registration_changed',
    'app_window_unavailable','app_already_focused','app_activation_not_sent',
})

def canonical_pointer_command(command):
    parts=command.split() if type(command) is str else []
    if not parts or parts[0].lower() not in _POINTER_COUNTS:return None
    kind=parts[0].lower()
    # Original Freefall lines.rs permits left/right/middle and x1..x3
    # on click. They all use the SAME reviewed point and native write gate.
    # Normalize aliases and options; never reinterpret them as extra targets.
    clicking=kind in ('click','rightclick','right_click')
    expected=_POINTER_COUNTS[kind]
    if (not clicking and len(parts)!=1+expected) or (clicking and not 1+expected<=len(parts)<=3+expected):return None
    numbers=[]
    for p in parts[1:1+expected]:
        if not _NUMBER.fullmatch(p):return None
        try:v=float(p)
        except ValueError:return None
        if not -2147483648<=v<=2147483647:return None
        numbers.append(round(v))
    if clicking:
        button='right' if kind!='click' else 'left';count=1;seen=set()
        for option in parts[1+expected:]:
            opt=option.lower()
            if opt in ('left','right','middle') and 'button' not in seen:
                button=opt;seen.add('button')
            elif opt in ('x1','x2','x3') and 'count' not in seen:
                count=int(opt[1]);seen.add('count')
            else:return None
        short={('left',1):'click',('right',1):'rightclick',('left',2):'double'}.get((button,count))
        if short:return ' '.join((short,*map(str,numbers)))
        return ' '.join(('click',*map(str,numbers),button,'x'+str(count)))
    return ' '.join((kind,*map(str,numbers)))


def _regions_reason(command,frame,sample):
    """Local geometry/mask coverage; Rust remains the action parser.

    Content-free refusal categories. Never treat absent window focus as
    an authorized Shell search or arbitrary keyboard target.
    """
    parts=command.split() if type(command) is str else [];kind=parts[0].lower() if parts else ''
    if kind in ('type','press'):
        if len(parts)<2:return None,'keyboard_syntax_invalid'
        if sample.shell_overview and kind=='press' and len(parts)==2 and parts[1].lower() in ('escape','super','esc','win'):
            return [(0,0,frame.width,frame.height)],'none'
        if sample.focus_masked:return None,'keyboard_focus_protected'
        if sample.focus==0 or sample.focus_rect is None:return None,'keyboard_focus_unavailable'
        box=_pixel_rect(sample.focus_rect,frame)
        return ([box],'none') if box[2]>box[0] and box[3]>box[1] else (None,'keyboard_focus_unavailable')
    if kind not in _POINTER_COUNTS:return None,'action_kind_unsupported'
    canonical=canonical_pointer_command(command)
    if canonical is None:return None,'pointer_syntax_invalid'
    parts=canonical.split();n=4 if kind=='drag' else 2
    points=[tuple(map(int,parts[i:i+2])) for i in range(1,n+1,2)]
    if any(not (0<=x<frame.width and 0<=y<frame.height) for x,y in points):return None,'pointer_outside_observation'
    masks=[_pixel_rect(m,frame) for m in sample.masks]
    if any(_touches(p,r) for p in points for r in masks):return None,'pointer_protected_target'
    if len(points)==2:
        x1,y1=points[0];x2,y2=points[1];a,b,c,d=min(x1,x2),min(y1,y2),max(x1,x2),max(y1,y2)
        if any(a<r[2] and c>=r[0] and b<r[3] and d>=r[1] for r in masks):return None,'pointer_protected_drag'
    return [(max(0,x-28),max(0,y-28),min(frame.width,x+29),min(frame.height,y+29)) for x,y in points],'none'

def _regions(command,frame,sample):
    return _regions_reason(command,frame,sample)[0]


def review_frame_reason(old,new,command,previous,current,*,mask_new=False):
    """Content-free diagnosis; exactly the original target/protection gates."""
    if (type(old) is not NativeFrame or type(new) is not NativeFrame
            or type(previous) is not DesktopPolicySample or type(current) is not DesktopPolicySample):
        return 'review_frame_unavailable'
    if not _same(previous,current):return 'policy_epoch_changed'
    if (old.serial!=new.serial or new.geometry!=old.geometry or tuple(new.geometry)!=current.monitor
            or new.pts_ns<old.pts_ns or new.pts_ns>current.sampled_ns or (old.width,old.height)!=(new.width,new.height)):
        return 'review_frame_unavailable'
    boxes,reason=_regions_reason(command,new,current)
    if not boxes:return reason
    # Compare actual target-local pixels; unrelated animations elsewhere do
    # not force a new model decision. Small cursor/AA differences are allowed.
    from PIL import Image,ImageChops,ImageStat,ImageDraw
    a,b=(Image.frombytes('RGB',(f.width,f.height),f.rgb) for f in (old,new))
    # The exact original Freefall witness is already locally masked. Apply
    # the same current masks to the latest native crop before comparing it;
    # never compare protected pixels against unredacted raw pixels.
    masks=[_pixel_rect(r,new) for r in current.masks] if mask_new else ()
    for box in boxes:
        if box[2]<=box[0] or box[3]<=box[1]:return 'protected_or_invalid_target'
        left,top,right,bottom=box
        old_crop,new_crop=a.crop(box),b.crop(box)
        if masks:
            draw=ImageDraw.Draw(new_crop)
            for ml,mt,mr,mb in masks:
                x0,y0,x1,y1=max(left,ml),max(top,mt),min(right,mr),min(bottom,mb)
                if x1>x0 and y1>y0:draw.rectangle((x0-left,y0-top,x1-left-1,y1-top-1),fill=(0,0,0))
        x,y=(im.convert('L').resize((32,32)) for im in (old_crop,new_crop))
        diff=ImageStat.Stat(ImageChops.difference(x,y)).mean[0]
        if diff>14:return 'review_target_changed'
    return 'none'


def admit_frame(old,new,command,previous,current):
    return review_frame_reason(old,new,command,previous,current)=='none'


def _idle_event_interval(lo_ns,hi_ns,idle_ms):
    # IdleMonitor reports whole milliseconds. Keep the actual roundtrip
    # uncertainty instead of fabricating a precise physical input timestamp.
    if type(idle_ms) is not int or idle_ms<0 or hi_ns<lo_ns:return None
    return lo_ns-idle_ms*1_000_000-1_000_000,hi_ns-idle_ms*1_000_000+1_000_000


def _new_idle_event(before,after):
    return before is not None and after is not None and after[0]>before[1]


class GnomeDesktopProtection:
    """Private unique-peer actual Shell metadata, approved once by owner UI.

    Uses the existing actual Shell process pin, no other app metadata returned,
    no new screen service. The caller's trusted native UI explains the actual
    locally displayed authorization code; the user confirms once, not per task.
    """
    def __init__(self,address,show_code,*,excluded=()):
        if (type(address) is not str or not address.startswith('unix:') or ';' in address or not callable(show_code)):raise NativeUnavailable('invalid GNOME policy setup')
        self.show_code=show_code;self.excluded=tuple(excluded);self._stopped=threading.Event();self._lock=threading.RLock();self._conn=None;self._pin=None;self._peer=None;self._signal=0
        self._idle_signal=0;self._idle_id=None;self._idle_armed=False;self._idle_early=set();self._idle_before=None;self._idle_ok=False
        self._activity=threading.Event();self._activity_reason='none';self._retirement_reason='none'
        self._policy_version=0;self._request_state='none';self._actual_approved=False;self._setup_reason='helper_unavailable';self._review_reason='none'
        Gio,GLib=_gi();self._Gio,self._GLib=Gio,GLib
        try:
            cancel=Gio.Cancellable.new();timer=threading.Timer(1.5,cancel.cancel);timer.daemon=True;timer.start()
            try:self._conn=Gio.DBusConnection.new_for_address_sync(address,Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT|Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION,None,cancel)
            finally:timer.cancel()
            self._conn.set_exit_on_close(False)
            self._peer=self._name(_NAME)
            if not re.fullmatch(r':[0-9]+\.[0-9]+',self._peer) or self._name(_SHELL)!=self._peer:raise NativeUnavailable('GNOME Shell owner unknown')
            pid=self._bus('GetConnectionUnixProcessID','(s)',(self._peer,),'(u)')[0]
            self._pin=_ProcessPin(pid,shell=True)
            version=self._call('GetDesktopPolicyVersion','()',(),'(u)')
            if version not in ((1,),(2,),(3,)):raise NativeUnavailable('desktop policy helper needs update')
            self._policy_version=version[0];self._setup_reason='none'
            self._signal=self._conn.signal_subscribe(self._peer,_NAME,'DesktopPolicyRevoked',_PATH,None,Gio.DBusSignalFlags.NONE,self._revoked)
            # Actual standard Mutter idle activity service. Its events include
            # injected virtual input too, so use it ONLY while awaiting a model
            # and no own input write is active. No keys/coordinates are read.
            try:
                if self._name(_IDLE)==self._peer:
                    self._idle_signal=self._conn.signal_subscribe(self._peer,_IDLE,'WatchFired',_IDLE_PATH,None,Gio.DBusSignalFlags.NONE,self._idle_fired)
                    self._idle_ok=True
            except Exception:pass
        except Exception:
            self.close();raise
    def _idle_call(self,method,sig,args,out):
        Gio,GLib=self._Gio,self._GLib
        if self._conn is None or self._name(_IDLE)!=self._peer or not self._pin.current():raise NativeUnavailable('idle monitor owner changed')
        return self._conn.call_sync(self._peer,_IDLE_PATH,_IDLE,method,GLib.Variant(sig,args),GLib.VariantType(out),Gio.DBusCallFlags.NONE,750,None).unpack()
    def _idle_fired(self,_conn,_sender,_path,_iface,_signal,parameters,*_):
        try:ident=parameters.unpack()[0]
        except Exception:return
        with self._lock:
            if not self._idle_armed:return
            if self._idle_id is None:self._idle_early.add(ident)
            elif ident==self._idle_id:self._interrupt_task('desktop_activity')
    def _idle_time(self):
        lo=time.monotonic_ns();value=self._idle_call('GetIdletime','()',(),'(t)')[0];hi=time.monotonic_ns()
        return _idle_event_interval(lo,hi,value)
    def begin_wait(self):
        # While no native write is possible, a new idle reset is opposing or
        # otherwise unexplained activity. Stop, never read actual user input.
        # Does NOT assert physical-device discrimination during native input.
        with self._lock:
            if not self._idle_ok or self.withdrawn() or self.task_interrupted():return False
            try:
                self._idle_before=self._idle_time();self._idle_early.clear();self._idle_id=None;self._idle_armed=True
                self._idle_id=self._idle_call('AddUserActiveWatch','()',(),'(u)')[0]
                if type(self._idle_id) is not int or self._idle_id<=0:raise NativeUnavailable('idle activity watch unavailable')
                if self._idle_id in self._idle_early:self._interrupt_task('desktop_activity')
                return True
            except Exception:
                self._idle_armed=False;self._idle_id=None;self._idle_ok=False;return False
    def end_wait(self):
        with self._lock:
            if not self._idle_armed:return
            ident=self._idle_id
            try:
                if _new_idle_event(self._idle_before,self._idle_time()):self._interrupt_task('desktop_activity')
            except Exception:
                # Lost observation is not proof a physical user did anything.
                # Veto this task, not a separately still-current Shell grant.
                self._interrupt_task('desktop_activity_unverified')
            self._idle_armed=False;self._idle_id=None;self._idle_early.clear()
            try:
                if ident is not None:self._idle_call('RemoveWatch','(u)',(ident,),'()')
            except Exception:pass # one-shot may already have fired; never adopt old watch
    def takeover_wait_supported(self):return self._idle_ok
    def _interrupt_task(self,reason):
        # IdleMonitor is armed ONLY while waiting for the model, when no
        # native device batch is in flight. Never revive this task; only an
        # actual new bound root task may reset the activity veto.
        if not self._activity.is_set():
            self._activity_reason=reason;self._activity.set()
    def task_interrupted(self):return self._activity.is_set()
    def task_interruption_reason(self):return self._activity_reason
    def retirement_reason(self):return self._retirement_reason
    def begin_task(self):
        with self._lock:
            if self.withdrawn() or self._idle_armed:return False
            try:self.sample()   # positive current owner / active Shell policy
            except Exception:return False
            if self.withdrawn():return False
            self._activity.clear();self._activity_reason='none'
            return True
    def _revoked(self,*args):
        self._retirement_reason='policy_revoked';self._stopped.set()
    def _bus(self,method,sig,args,out):
        Gio,GLib=self._Gio,self._GLib
        return self._conn.call_sync(_DBUS,_DBUS_PATH,_DBUS,method,GLib.Variant(sig,args),GLib.VariantType(out),Gio.DBusCallFlags.NONE,750,None).unpack()
    def _name(self,name):return self._bus('GetNameOwner','(s)',(name,),'(s)')[0]
    def _call(self,method,sig,args,out):
        with self._lock:
            if self._conn is None or self._pin is None or not self._pin.current() or self._name(_NAME)!=self._peer or self._name(_SHELL)!=self._peer:raise NativeUnavailable('GNOME policy owner changed')
            Gio,GLib=self._Gio,self._GLib
            result=self._conn.call_sync(self._peer,_PATH,_NAME,method,GLib.Variant(sig,args),GLib.VariantType(out),Gio.DBusCallFlags.NONE,1000,None).unpack()
            if not self._pin.current():raise NativeUnavailable('GNOME policy owner changed')
            return result
    def _state(self):
        lo=time.monotonic_ns();value=self._call('DesktopPolicyState','()',(),'(s)')[0];hi=time.monotonic_ns()
        if type(value) is not str or len(value)>128*1024:raise NativeUnavailable('GNOME policy metadata unknown')
        return json.loads(value),lo,hi
    def shell_consent_available(self):return self._policy_version in (2,3)
    def app_launch_supported(self):
        return self._policy_version==3 and not self.withdrawn()
    def app_state(self,identity,digest,*,prepare):
        # Probe ONLY the actual previously selected registered app, not a
        # window list. Shell's opaque token belongs to this exact peer/scope.
        if (not self.app_launch_supported() or type(identity) is not str or len(identity)>255
            or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*\.desktop',identity) or type(digest) is not str
            or not re.fullmatch(r'[0-9a-f]{64}',digest) or type(prepare) is not bool):return None
        try:
            lo=time.monotonic_ns()
            raw=self._call('DesktopPolicyAppState','(ssb)',(identity,digest,prepare),'(s)')[0]
            hi=time.monotonic_ns()
            if type(raw) is not str or len(raw)>512:return None
            row=json.loads(raw)
            if (type(row) is not dict or set(row)!={'state','epoch','sampled_us','token'} or
                row['state'] not in ('focused','existing','absent','unavailable') or
                type(row['epoch']) is not int or type(row['sampled_us']) is not int or type(row['token']) is not str):return None
            if row['state']=='unavailable':
                return row if row=={'state':'unavailable','epoch':0,'sampled_us':0,'token':''} else None
            if row['epoch']<=0 or not lo<=row['sampled_us']*1000<=hi:return None
            needs_token=prepare and row['state'] in ('existing','absent')
            if (needs_token and not re.fullmatch(r'[0-9a-f]{32}',row['token'])) or not needs_token and row['token']:return None
            return row
        except Exception:return None
    def app_apply(self,token,deadline_ns):
        # The caller already performed the original durable reserve plus
        # final current owner ACK. Send the short, one-use action request
        # directly to the pinned unique Shell peer; no discovery/SQL waits
        # inside the remaining physical dispatch aperture. The helper checks
        # its active own scope, exact token and deadline BEFORE activation.
        if (not self.app_launch_supported() or type(token) is not str or not re.fullmatch(r'[0-9a-f]{32}',token)
            or type(deadline_ns) is not int or not 0<deadline_ns-time.monotonic_ns()<=20_000_000):return 'not_sent'
        with self._lock:
            if self.withdrawn() or self._conn is None or self._pin is None or not self._pin.current():return 'not_sent'
            if time.monotonic_ns()>=deadline_ns:return 'not_sent'
            Gio,GLib=self._Gio,self._GLib
            try:
                result=self._conn.call_sync(self._peer,_PATH,_NAME,'DesktopPolicyApplyApp',
                    GLib.Variant('(st)',(token,deadline_ns//1000)),GLib.VariantType('(s)'),Gio.DBusCallFlags.NO_AUTO_START,1000,None).unpack()
                if not self._pin.current():return 'unknown'
                return result[0] if result in (('not_sent',),('submitted_existing',),('submitted_launch',),('unknown',)) else 'unknown'
            except Exception:return 'unknown' # request may already have crossed D-Bus
    def setup_reason(self):return self._setup_reason
    def authorize_task(self,app,task,current):
        # Only the trusted original root task is displayed locally. The v5
        # Shell modal owns the first and only product consent; Portal still
        # requires the actual system chooser afterward.
        from desktop.assistant import delegation,task_history
        if (not self.shell_consent_available() or type(task) is not delegation.Delegation
                or not current() or not delegation.current(app,task)):
            self._setup_reason='owner_changed';return False
        return self.authorize_once(current,goal=task.goal,recovery=task_history.recovered_visual_successor(app,task))
    def authorize_once(self,current,*,goal=None,recovery=False):
        code=secrets.token_hex(3).upper();modal=self.shell_consent_available()
        if self._request_state!='none' or not current():
            self._setup_reason='owner_changed';return False
        # For v5 display the matching local code BEFORE the Shell opens its
        # native modal. For v4 its existing top-panel request remains explicit.
        if modal:
            if (type(goal) is not str or not goal.strip() or len(goal)>2000 or type(recovery) is not bool
                    or self.show_code(code,True) is not True or not current()):
                self._setup_reason='owner_changed';return False
        elif goal is not None:
            self._setup_reason='policy_not_admitted';return False
        self._request_state='inflight'
        try:
            reply=self._call('RequestDesktopPolicyV2','(sassb)',(code,list(self.excluded),goal,recovery),'(b)') if modal else self._call('RequestDesktopPolicy','(sas)',(code,list(self.excluded)),'(b)')
        except Exception:
            self._setup_reason='policy_unavailable';return False
        if reply!=(True,):
            # An explicit negative ack opened no permission for this caller.
            self._request_state='denied';self._setup_reason='policy_not_admitted';return False
        self._request_state='accepted'
        if not modal and self.show_code(code) is not True:
            self._setup_reason='owner_changed';return False
        self._setup_reason='policy_waiting'
        until=time.monotonic()+120  # initial user approval only, not a task budget
        while current() and not self.withdrawn() and time.monotonic()<until:
            try:
                row,lo,hi=self._state();phase=row.get('phase')
                if phase=='active':_sample(row,lo,hi);self._actual_approved=True;self._setup_reason='none';return True
            except Exception:
                self._setup_reason='policy_unavailable';return False
            if phase not in ('pending','unavailable'):
                self._setup_reason='policy_cancelled';return False
            time.sleep(.1)
        self._setup_reason='policy_timeout' if time.monotonic()>=until else 'policy_cancelled' if self.withdrawn() else 'owner_changed'
        return False
    def retained_consent_current(self):
        # A previously approved real same Shell D-Bus connection may remain
        # a product policy while the separate physical worker is closed.
        # The metadata must still be scoped to this exact live peer.
        if not getattr(self,"_actual_approved",False) or self._request_state!="accepted" or self.withdrawn():return False
        try:
            row,lo,hi=self._state()
            if row.get("phase")=="active":_sample(row,lo,hi);return not self.withdrawn()
            # Stable protected geometry can temporarily be unavailable; the
            # Shell still owns the original approval. Capture/input must
            # independently wait for a later valid protected sample.
            return row=={"phase":"unavailable"} and not self.withdrawn()
        except Exception:return False
    def withdrawn(self):return self._stopped.is_set()
    def sample(self):
        # Real Shell overview/modal transition may briefly make its protected
        # geometry unavailable. Wait for actual stable metadata, never send an
        # old frame or retry any previous physical input.
        deadline=time.monotonic()+2
        while not self.withdrawn():
            row,lo,hi=self._state()
            if row.get('phase')!='unavailable':return _sample(row,lo,hi)
            if time.monotonic()>=deadline:break
            time.sleep(.05)
        raise NativeUnavailable('desktop protection withdrawn or temporarily unavailable')
    def protect(self,frame,pre,post):return protect_frame(frame,pre,post)
    def review_reason(self):return self._review_reason
    def admit(self,old,new,command,previous):
        self._review_reason='review_frame_unavailable'
        if self.withdrawn():
            self._review_reason='owner_changed';return False
        try:self._review_reason=review_frame_reason(old,new,command,previous,self.sample())
        except Exception:return False
        return self._review_reason=='none' 
    def admit_original(self,original,new,command,previous,bridge):
        # Same original protected model witness, latest physical write-review
        # frame, current Shell metadata. The two former pixel comparisons
        # become one at the actual write boundary, not a weaker current→new
        # comparison. Keep all original scope/epoch/mask and source gates.
        self._review_reason='review_frame_unavailable'
        if self.withdrawn():
            self._review_reason='owner_changed';return False
        try:
            current=self.sample()
            if not _same(previous,bridge) or not _same(bridge,current):
                self._review_reason='policy_epoch_changed';return False
            if not current.epoch_started_ns<=new.pts_ns<=current.sampled_ns:return False
            self._review_reason=review_frame_reason(original,new,command,previous,current,mask_new=True)
        except Exception:return False
        return self._review_reason=='none'
    def native_scope_proof(self,frame,command,previous,current):
        # Called only AFTER the actual admitted native review and Root gate.
        # Regions are the same exact reviewed target (drag includes its path).
        if type(frame) is not NativeFrame or type(previous) is not DesktopPolicySample or not callable(current):return None
        if not current() or self.withdrawn() or tuple(frame.geometry)!=previous.monitor:return None
        boxes,reason=_regions_reason(command,frame,previous)
        if not boxes:return None
        if len(boxes)==2:
            boxes=[(min(b[0] for b in boxes),min(b[1] for b in boxes),max(b[2] for b in boxes),max(b[3] for b in boxes))]
        def confirm(pts):
            if not current() or self.withdrawn():return None
            try:
                row,lo,hi=self._state()
                latest=_sample(row,lo,hi) # one real metadata sample; never wait through ambiguity
                return latest.sampled_ns if (_same(previous,latest) and latest.epoch_started_ns<=pts<=latest.sampled_ns
                    and current() and not self.withdrawn()) else None
            except Exception:return None
        return NativeReviewScope(frame.serial,frame.ordinal,frame.pts_ns,tuple(boxes),confirm)
    def close(self):
        self.end_wait()
        if not self._stopped.is_set():self._retirement_reason='local_closed'
        self._stopped.set()
        # Before a request, or after exact denial, there is no granted
        # Shell scope to stop. An in-flight/accepted request instead needs
        # the actual original Stop acknowledgement, even on timeout.
        known=self._request_state in ('none','denied')
        with self._lock:
            try:
                if not known and self._conn is not None and self._pin is not None:known=self._call('StopDesktopPolicy','()',(),'(b)')==(True,)
            except Exception:known=False
            try:
                if self._conn is not None:
                    if self._signal:self._conn.signal_unsubscribe(self._signal)
                    if self._idle_signal:self._conn.signal_unsubscribe(self._idle_signal)
                    cancel=self._Gio.Cancellable.new();timer=threading.Timer(.5,cancel.cancel);timer.daemon=True;timer.start()
                    try:known=self._conn.close_sync(cancel) is True and known
                    except Exception:known=False
                    finally:timer.cancel();self._conn=None
            except Exception:known=False
            if self._pin:self._pin.close();self._pin=None
        return known
