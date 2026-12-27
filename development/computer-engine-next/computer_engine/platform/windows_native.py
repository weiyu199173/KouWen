"""Thin in-process marshaler into the packaged Windows Rust native library."""
from __future__ import annotations
import ctypes,hashlib,json,math,sys
from pathlib import Path
from threading import RLock
from .apps import Result,Status
from .ink_projection import FrameMapping
class _AppReceipt(ctypes.Structure):
    _fields_=[('status',ctypes.c_int32),('handle',ctypes.c_ssize_t),('pid',ctypes.c_uint32),('creation',ctypes.c_uint64)]
class NativeWindowsBindings:
    def __init__(self,library:Path|str,expected_sha256:str):
        if sys.platform!='win32':raise RuntimeError('Require actual Windows session')
        path=Path(library)
        if not path.is_absolute() or path.is_symlink() or not path.is_file():raise ValueError('Use exact packaged Windows library')
        with path.open('rb') as f:actual=hashlib.file_digest(f,'sha256').hexdigest()
        if actual!=expected_sha256:raise ValueError('Windows native package digest mismatch')
        self._dll=ctypes.CDLL(str(path));self._lock=RLock();self._request=0
        p,n,u,v=ctypes.c_void_p,ctypes.c_size_t,ctypes.c_uint64,ctypes.c_uint32
        apis={'open_app':((p,n,v,u),_AppReceipt),'cancel_app':((u,),ctypes.c_int32),'ink_create':((),p),'ink_begin':((p,u),ctypes.c_int32),'ink_frame':((p,p,n),ctypes.c_int32),'ink_render':((p,u,u,p,n,v,v,v),ctypes.c_int32),'ink_clear':((p,u,u),ctypes.c_int32),'ink_stop':((p,u),ctypes.c_int32),'ink_destroy':((p,),None)}
        for label,(args,result) in apis.items():
            fn=getattr(self._dll,'kw_windows_'+label);fn.argtypes,fn.restype=list(args),result;setattr(self,'_'+label,fn)
    @staticmethod
    def _wire(payload):
        data=json.dumps(payload,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf-8');return ctypes.create_string_buffer(data),len(data)
    def registered_open(self,key:str,timeout:float=4,*,request_id:int|None=None)->Result:
        if not isinstance(key,str) or not key.strip() or not math.isfinite(timeout) or not 0<=timeout<=4294967.295:return Result(Status.REFUSED,'invalid application request')
        data=key.encode('utf-8');buf=ctypes.create_string_buffer(data)
        if request_id is None:
            with self._lock:self._request+=1;request_id=self._request
        if isinstance(request_id,bool) or not isinstance(request_id,int) or not 0<request_id<2**64:return Result(Status.REFUSED,'invalid active request identity')
        r=self._open_app(buf,len(data),int(timeout*1000),request_id)
        status={1:Status.ACTIVE,2:Status.LAUNCHED,3:Status.UNKNOWN,4:Status.REFUSED,5:Status.UNAVAILABLE,6:Status.REFUSED}.get(r.status,Status.UNAVAILABLE)
        verified=status in (Status.ACTIVE,Status.LAUNCHED)
        token=f'{r.handle}:{r.pid}:{r.creation}' if verified and r.handle and r.pid and r.creation else None
        if verified and token is None:return Result(Status.UNKNOWN,'native foreground identity unconfirmed')
        return Result(status,'foreground window observed' if verified else 'cancelled before native dispatch' if r.status==6 else 'native application outcome not verified',token)
    def cancel_registered_app(self,request_id:int)->bool:return isinstance(request_id,int) and not isinstance(request_id,bool) and 0<request_id<2**64 and self._cancel_app(request_id)==1
    def create_ink(self):return self._ink_create()
    def begin_ink(self,h,g):return self._ink_begin(h,g)==1
    def send_frame(self,h,payload):
        buf,n=self._wire(payload);return self._ink_frame(h,buf,n)==1
    def render_ink(self,h,g,s,shape,ttl,color=0xFFFFFFFF,stroke=0):
        buf,n=self._wire(shape);return self._ink_render(h,g,s,buf,n,ttl,color,stroke)==1
    def clear_ink(self,h,g,s):return self._ink_clear(h,g,s)==1
    def stop_ink(self,h,g):return self._ink_stop(h,g)==1
    def destroy_ink(self,h):self._ink_destroy(h)
def _rect_wire(rect):
    x,y,w,h=rect
    if not all(isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v) for v in rect):raise ValueError('invalid rectangle')
    return dict(x=x,y=y,w=w,h=h)
def _frame_wire(frame,generation):return {'generation':generation,'sequence':frame.seq,'pixels':list(frame.pixels),'physical':_rect_wire(frame.region),'allowed':[_rect_wire(r) for r in frame.clips]}
def _shape_wire(event,frame):
    kind,p=event['shape'],event.get('params',{})
    if not isinstance(p,dict):raise ValueError('invalid ink params')
    if kind=='clear':return None
    if kind in ('pen','marker','line'):
        points=p.get('points') or []
        if p.get('norm_points'):
            w,h=frame.pixels;points=[[x*w,y*h] for x,y in p['norm_points']]
        if kind=='line' and not points:points=[[p['x'],p['y']],[p['x']+p.get('w',40),p['y']+p.get('h',40)]]
        return {'kind':'marker' if kind=='marker' else 'pen','value':points}
    if kind in ('circle','rect'):
        w=p.get('w',p.get('r',20)*2);h=p.get('h',w)
        return {'kind':kind,'value':_rect_wire((p.get('x',0),p.get('y',0),w,h))}
    if kind=='arrow':
        x,y=p.get('x',0),p.get('y',0);return {'kind':'arrow','value':[[x,y],[x+p.get('w',40),y+p.get('h',40)]]}
    if kind in ('label','text'):
        text=p.get('text')
        if not isinstance(text,str) or not text.strip():raise ValueError('invalid label')
        return {'kind':'label','value':[[p.get('x',0),p.get('y',0)],text]}
    if kind=='caption' and isinstance(p.get('text'),str):return {'kind':'caption','value':p['text']}
    raise ValueError('unknown mark')
def _ink_style(payload):
    c=payload.get('color');aliases={'red':'#FF685C','yellow':'#FFB547','white':'#FFFFFF','blue':'#3A71FF','green':'#32B66A'}
    c=aliases.get(c.lower(),c) if isinstance(c,str) else None
    color=0xFFFFFFFF
    if isinstance(c,str) and len(c)==7 and c.startswith('#'):
        try:rgb=int(c[1:],16);color=((rgb&255)<<16)|(rgb&0xFF00)|(rgb>>16)
        except ValueError:pass
    w=payload.get('params',{}).get('width',0)
    return color,int(round(w)) if isinstance(w,(int,float)) and not isinstance(w,bool) and math.isfinite(w) and 0<w<2**31 else 0
class WindowsInkReceiver:
    """New frame-bound ABI (not Freefall v1 immediate ink.draw)."""
    def __init__(self,bindings):
        self._bindings,self._handle,self._owner=bindings,None,None;self._epoch,self._frame,self._lock=0,None,RLock()
    def begin(self,generation):
        with self._lock:
            self._owner=self._frame=None
            if self._handle is None:self._handle=self._bindings.create_ink()
            if not self._handle:return False
            self._epoch+=1
            if not self._bindings.begin_ink(self._handle,self._epoch):return False
            self._owner=generation;return True
    def frame(self,mapping):
        with self._lock:
            if self._owner is None or mapping.generation!=self._owner or self._frame is not None and mapping.seq<=self._frame.seq:return False
            try:
                if not self._bindings.send_frame(self._handle,_frame_wire(mapping,self._epoch)):return False
            except (TypeError,ValueError,OverflowError):return False
            self._frame=mapping;return True
    def ink(self,generation,payload):
        with self._lock:
            if self._owner is None or generation!=self._owner or self._frame is None:return False
            try:
                seq=payload.get('seq')
                if isinstance(seq,bool) or not isinstance(seq,int) or seq!=self._frame.seq:return False
                shape=_shape_wire(payload,self._frame)
                if shape is None:return self._bindings.clear_ink(self._handle,self._epoch,seq)
                ttl=payload.get('ttl_ms',10000)
                if isinstance(ttl,bool) or not isinstance(ttl,int) or not 0<ttl<=0xFFFFFFFF:return False
                c,w=_ink_style(payload);return self._bindings.render_ink(self._handle,self._epoch,seq,shape,ttl,c,w)
            except (KeyError,TypeError,ValueError,OverflowError):return False
    def stop(self,generation):
        with self._lock:
            if self._owner is None or generation!=self._owner:return False
            self._owner=self._frame=None;return self._bindings.stop_ink(self._handle,self._epoch)
    def close(self):
        with self._lock:
            self._owner=self._frame=None
            if self._handle:self._bindings.destroy_ink(self._handle);self._handle=None
