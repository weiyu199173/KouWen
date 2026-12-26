"""Exact Freefall safety rules + independent visual risk verdict + one native approval.

The original executor, protected compositor frame, Root Task and durable write
fence stay authoritative.  The planner cannot admit its own action.  A failure
of the optional semantic reviewer cannot become an offline low-risk guess.
"""
from dataclasses import dataclass, field
import hashlib
import importlib
import importlib.abc
import importlib.util
import io
import json
from pathlib import Path
import stat
import sys
import threading
import time
import unicodedata

from .desktop_policy import DesktopPolicySample, _regions, _pixel_rect
from .freefall_native import NativeFrame, NativeUnavailable

_ROOT=Path(__file__).resolve().parents[2]
_LOCK=_ROOT/'desktop/native/freefall/risk-source-lock.json'
_NAMESPACE='_kouwen_pinned_freefall_safety_a85dec96'
_IMPORT_LOCK=threading.Lock()

def _blob(data):
    return hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()

def _locked(root):
    """Only the pinned, independently read-back, pure Freefall files."""
    rules=json.loads(_LOCK.read_text())
    if rules['commit']!='a85dec96ac00fbbd59b36a1f308a3b57c9a1c16a':
        raise NativeUnavailable('Freefall risk source lock changed')
    root=Path(root).resolve(strict=True);out={}
    for name,digest in rules['files'].items():
        p=root/name;st=p.lstat()
        if not stat.S_ISREG(st.st_mode) or p.resolve(strict=True)!=p:
            raise NativeUnavailable('Freefall risk source is not an ordinary file')
        b=p.read_bytes()
        if _blob(b)!=digest:raise NativeUnavailable('Freefall risk source differs from lock')
        if name.startswith('src/freefall/'):out[name[len('src/freefall/'):]]=b
    return out

class _ExactLoader(importlib.abc.MetaPathFinder,importlib.abc.Loader):
    """Import immutable checked bytes only, no ambient Brain/provider package.

    Normal relative imports in the authoritative upstream modules are retained.
    No source file is patched, no provider instantiated, no environment read.
    """
    def __init__(self,files):self.files=files
    def _path(self,name):
        if name==_NAMESPACE:return '__init__.py'
        if not name.startswith(_NAMESPACE+'.'):return None
        stem=name[len(_NAMESPACE)+1:].replace('.','/')
        for p in (stem+'/__init__.py',stem+'.py'):
            if p in self.files:return p
        raise ModuleNotFoundError('Non-locked Freefall safety import',name=name)
    def find_spec(self,fullname,path=None,target=None):
        p=self._path(fullname)
        if p is None:return None
        return importlib.util.spec_from_loader(fullname,self,is_package=p.endswith('__init__.py'))
    def create_module(self,spec):return None
    def exec_module(self,module):
        p=self._path(module.__name__)
        exec(compile(self.files[p],f'<Freefall a85dec96:{p}>','exec'),module.__dict__)

def load_freefall_rules(root=None):
    # Source is obtained explicitly (normal pinned gitlink or prepared
    # resource). Never download, install or fall back to an ambient package.
    candidates=(Path(root),) if root is not None else (_ROOT/'desktop/native/freefall/rules',_ROOT/'upstreams/freefall')
    files=None
    for path in candidates:
        try:files=_locked(path);break
        except (OSError,ValueError,KeyError,NativeUnavailable):pass
    if files is None:raise NativeUnavailable('verified Freefall risk rules unavailable')
    with _IMPORT_LOCK:
        finder=_ExactLoader(files);sys.meta_path.insert(0,finder)
        try:
            gate=importlib.import_module(_NAMESPACE+'.safety.gate')
            commands=importlib.import_module(_NAMESPACE+'.commands')
            typed=importlib.import_module(_NAMESPACE+'.typed_text')
            return gate,commands,typed
        finally:sys.meta_path.remove(finder)

_CATEGORIES=frozenset(('reversible','external','irreversible','financial','credential','sensitive','unknown','forbidden'))
@dataclass(frozen=True)
class RiskDecision:
    verdict:str
    category:str
    target:str
    reason:str

def _clean(s,n):
    return type(s) is str and 0<len(s)<=n and not any(unicodedata.category(c) in ('Cc','Cf','Cs','Zl','Zp') for c in s)

def checked_risk(v):
    if (type(v) is not RiskDecision or v.verdict not in ('allow','confirm','deny') or v.category not in _CATEGORIES
            or not _clean(v.target,160) or not _clean(v.reason,320)
            or v.verdict=='allow' and v.category!='reversible'
            or v.category=='forbidden' and v.verdict!='deny'):
        return None
    return v

@dataclass(frozen=True)
class Preflight:
    parsed:object
    action:str
    needs_review:bool

class FreefallRisk:
    """Use the upstream deterministic floor; never use its blind local low score."""
    def __init__(self,source=None):
        self._module,self._commands,self._typed=load_freefall_rules(source)
        self.gate=self._module.SafetyGate(platform=sys.platform,confirmations=True,fast_path=False)
    def precheck(self,command,width,height,context):
        # Original native binary still independently parses the actual line.
        if type(command) is not str or '\n' in command or '\r' in command:
            return Preflight(None,'deny',False)
        try:
            parsed=self._commands.parse_line(command,width=width,height=height)
            if type(parsed) is not self._commands.Command or parsed.raw!=command.strip() or parsed.verb not in ('move','click','double','drag','scroll','press','type'):
                return Preflight(None,'deny',False)
            v=self.gate.rule_check(parsed) or self._module.Verdict('allow')
            v=self.gate.ordered_verdict(parsed,v)
            if v.action=='deny':return Preflight(parsed,'deny',False)
            if (self.gate.always_ask(parsed,'',(),context,()) or
                    parsed.verb=='press' and 'shift' in parsed.args['keys'] and {'delete','forwarddelete'} & set(parsed.args['keys'])):
                v=self._module.Verdict('confirm')
            # Reuse Freefall's cheap established non-mutating/navigation fast
            # path. A coordinate click/drag or typing ALWAYS needs separate
            # visual judgement, not an offline score about the overall goal.
            review=(v.action=='confirm' or parsed.verb in ('click','double','drag','type')
                    or self.gate.needs_risk_check(parsed))
            return Preflight(parsed,v.action,review)
        except Exception:return Preflight(None,'deny',False)
        finally:self._typed.forget_all()
    def decide(self,pre,assessment,context):
        if type(pre) is not Preflight or pre.parsed is None or pre.action=='deny':return 'deny'
        if not pre.needs_review:return 'allow' if pre.action=='allow' else 'deny'
        assessment=checked_risk(assessment)
        if assessment is None or assessment.verdict=='deny' or assessment.category in ('forbidden','credential'):
            return 'deny'
        try:
            # Model-observed text is untrusted and used ONLY to escalate.
            # These are the actual upstream deterministic name/dialog floors.
            floor=(self.gate.floor(pre.parsed,assessment.target,()) or
                   self.gate.always_ask(pre.parsed,assessment.target,(),context,()))
            if pre.action=='confirm' or floor or assessment.verdict=='confirm':return 'confirm'
            return 'allow' if assessment.verdict=='allow' and assessment.category=='reversible' else 'deny'
        except Exception:return 'deny'
    def submitted(self,pre):
        # Upstream's prior typed-line floor advances only after actual native
        # submitted evidence, never on proposal, review, or refusal.
        if type(pre) is Preflight and pre.parsed is not None:self.gate.track_line(pre.parsed)
    def close(self):
        self.gate.typed_line='';self.gate.typed_overflow=False;self._typed.forget_all()

@dataclass(frozen=True)
class ActionWitness:
    task:object=field(repr=False,compare=False)
    task_id:str
    revision:int
    source:int
    geometry:tuple
    focus:int
    focus_rect:tuple
    command_sha:str
    target_sha:str
    frame_ordinal:int=field(compare=False)
    pts_ns:int=field(compare=False)

@dataclass(frozen=True,eq=False,repr=False)
class RiskOffer:
    witness:ActionWitness
    assessment:RiskDecision
    command:str
    preview:bytes
    expires:float=field(default_factory=lambda:time.monotonic()+120)
    _lock:object=field(default_factory=threading.Lock,repr=False)
    _spent:object=field(default_factory=threading.Event,repr=False)
    def __reduce_ex__(self,protocol):raise TypeError('native approval is not transferable')
    # One non-transferable local object; never a bearer or durable grant.

def action_witness(task,command,frame,policy,protected):
    """Fresh protected, same focused native target; high risk cannot use a
    pointer in an unverified background window.  No old epoch is revived."""
    from PIL import Image
    if type(frame) is not NativeFrame or type(policy) is not DesktopPolicySample or policy.focus<=0 or policy.focus_masked or policy.focus_rect is None:return None
    if tuple(frame.geometry)!=policy.monitor or not policy.epoch_started_ns<=frame.pts_ns<=policy.sampled_ns:return None
    regions=_regions(command,frame,policy)
    if not regions:return None
    area=_pixel_rect(policy.focus_rect,frame)
    # Entire visible foreground window is bound, including the recipient/
    # draft/confirmation text, not only the tiny clicked button.
    for x1,y1,x2,y2 in regions:
        # The original pointer patch extends 28px around the actual point;
        # conservative high-risk confirmation requires all of it in focus.
        if not(area[0]<=x1<x2<=area[2] and area[1]<=y1<y2<=area[3]):return None
    for m in policy.masks:
        x1,y1,x2,y2=_pixel_rect(m,frame)
        if area[0]<x2 and area[2]>x1 and area[1]<y2 and area[3]>y1:return None
    with Image.open(io.BytesIO(protected)) as im:
        if im.size!=(frame.width,frame.height):return None
        view=im.convert('RGB').crop(area)
        digest=hashlib.sha256(view.tobytes()).hexdigest()
        out=io.BytesIO();view.save(out,format='PNG')
    return (ActionWitness(task,task.task_id,task.revision,frame.serial,tuple(frame.geometry),policy.focus,
                  tuple(policy.focus_rect),hashlib.sha256(command.encode()).hexdigest(),digest,frame.ordinal,frame.pts_ns),out.getvalue())

def confirmed_target(offer,answer,witness,current):
    # A boolean, equal copy, another task, changed pixels/focus or Stop can
    # never authorize the previously observed action.
    if (type(offer) is not RiskOffer or answer is not offer or type(witness) is not ActionWitness
            or witness.task is not offer.witness.task or witness!=offer.witness
            or witness.frame_ordinal<=offer.witness.frame_ordinal or witness.pts_ns<=offer.witness.pts_ns):return False
    with offer._lock:
        if offer._spent.is_set() or time.monotonic()>=offer.expires or current() is not True:return False
        offer._spent.set()
        return current() is True

def present_action_on_main(offer,current):
    """Real native one-action confirmation, no wait while a physical batch
    is pending. The caller must discard/re-observe after this window closes."""
    from gi.repository import Gtk,Gdk,GLib,GdkPixbuf
    if type(offer) is not RiskOffer:return None
    answer=threading.Event();yes=[];until=time.monotonic()+120
    def live():
        try:return not answer.is_set() and time.monotonic()<until and current() is True
        except Exception:return False
    def show():
        if not live():answer.set();return False
        dlg=Gtk.Dialog(title='叩问 · 确认这一次操作',flags=Gtk.DialogFlags.MODAL)
        dlg.set_keep_above(True);dlg.add_button('停止，不执行',Gtk.ResponseType.CANCEL)
        ok=dlg.add_button('仅确认当前动作',Gtk.ResponseType.OK);dlg.set_default_response(Gtk.ResponseType.CANCEL)
        box=dlg.get_content_area();box.set_border_width(12)
        text=Gtk.Label(label='当前目标：'+offer.assessment.target+'\n风险：'+offer.assessment.reason+
            '\n候选动作：'+offer.command+'\n仅确认这一动作。目标或内容变化后不再执行。')
        text.set_xalign(0);text.set_line_wrap(True);text.set_max_width_chars(72);box.pack_start(text,True,True,0)
        try:
            loader=GdkPixbuf.PixbufLoader.new_with_type('png');loader.write(offer.preview);loader.close();pix=loader.get_pixbuf()
            w,h=pix.get_width(),pix.get_height();scale=min(1.,700/max(1,w),420/max(1,h))
            if scale<1:pix=pix.scale_simple(max(1,int(w*scale)),max(1,int(h*scale)),GdkPixbuf.InterpType.BILINEAR)
            box.pack_start(Gtk.Image.new_from_pixbuf(pix),True,True,4)
        except Exception:
            dlg.destroy();answer.set();return False
        pressed=[]
        def press(button,event):
            if live() and dlg.is_active() and event.type==Gdk.EventType.BUTTON_PRESS and event.button==1:pressed[:]=[event.get_device()]
            return False
        def release(button,event):
            if live() and dlg.is_active() and pressed and event.type==Gdk.EventType.BUTTON_RELEASE and event.button==1 and event.get_device()==pressed[0]:
                # Real native button press/release on this exact offer.
                yes.append(offer)
            pressed.clear();return False
        ok.add_events(Gdk.EventMask.BUTTON_PRESS_MASK|Gdk.EventMask.BUTTON_RELEASE_MASK)
        ok.connect('button-press-event',press);ok.connect('button-release-event',release)
        def update():
            if live():return True
            dlg.response(Gtk.ResponseType.CANCEL);return False
        src=GLib.timeout_add(100,update)
        try:
            dlg.show_all();dlg.present()
            if dlg.run()!=Gtk.ResponseType.OK or not live():yes.clear()
        finally:
            if GLib.MainContext.default().find_source_by_id(src) is not None:GLib.source_remove(src)
            dlg.destroy();answer.set()
        return False
    GLib.idle_add(show)
    while live() and not answer.wait(.05):pass
    return offer if answer.is_set() and yes==[offer] and current() is True else None
