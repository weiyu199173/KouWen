"""In-process GUI bridge to the single native Windows Client.

Only the actual application's user event handlers call start, consent_reply,
and enable_microphone. There is no separate brain connection, no default
Drive selection, and no implicit microphone start. The existing speech
pipeline uses Mini's real PortAudio source and this Client's typed events.
"""
from __future__ import annotations
import asyncio,ctypes,hashlib,json,sys
from pathlib import Path
from threading import RLock

class WindowsOwnerBindings:
    def __init__(self,library:Path|str,expected_sha256:str):
        if sys.platform!='win32':raise RuntimeError('Require actual Windows session')
        p=Path(library)
        if not p.is_absolute() or p.is_symlink() or not p.is_file():raise ValueError('Use exact packaged Windows owner library')
        with p.open('rb') as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
        if digest!=expected_sha256:raise ValueError('Windows owner library digest mismatch')
        self._dll=ctypes.CDLL(str(p));self._lock=RLock()
        ptr,size,integer=ctypes.c_void_p,ctypes.c_size_t,ctypes.c_int32
        apis={'owner_start':((ptr,size),ptr),'owner_send':((ptr,ptr,size),integer),'owner_stop':((ptr,),integer),'owner_finished':((ptr,),integer),'owner_poll':((ptr,ptr,size),ctypes.c_ssize_t),'owner_destroy':((ptr,),None),'microphone_allowed':((),integer)}
        for label,(args,result) in apis.items():
            fn=getattr(self._dll,'kw_windows_'+label);fn.argtypes=list(args);fn.restype=result;setattr(self,'_'+label,fn)
    @staticmethod
    def _wire(value):
        raw=json.dumps(value,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf-8');return ctypes.create_string_buffer(raw),len(raw)
    def start(self,cfg):
        b,n=self._wire(cfg)
        with self._lock:return self._owner_start(b,n)
    def send(self,h,event):
        b,n=self._wire(event)
        with self._lock:return self._owner_send(h,b,n)==1
    def begin_stop(self,h):
        with self._lock:return self._owner_stop(h)==1
    def finished(self,h):
        with self._lock:
            status=self._owner_finished(h)
            if status not in (0,1):raise RuntimeError("native owner completion unavailable")
            return status==1
    def poll(self,h):
        with self._lock:
            n=4096;b=ctypes.create_string_buffer(n);written=self._owner_poll(h,b,n)
            if written==-(2**(ctypes.sizeof(ctypes.c_ssize_t)*8-1)):return False
            if written<0:
                n=-written
                if n>1024*1024:raise RuntimeError('native event exceeds bound')
                b=ctypes.create_string_buffer(n);written=self._owner_poll(h,b,n)
            if written==0:return None
            if written<0 or written>n:raise RuntimeError('native event read failed')
            return json.loads(b.raw[:written])
    def destroy(self,h):
        with self._lock:self._owner_destroy(h)
    def microphone_allowed(self):return self._microphone_allowed()==1

class WindowsGuiOwner:
    def __init__(self,bindings,*,on_event=lambda event:None):
        self.bindings,self.on_event=bindings,on_event;self.handle=None;self.ready=False;self.pending_consent=None;self.pending_confirmations=set();self.closed=True;self._shutdown=[];self._closing_task=None
    def add_shutdown_listener(self,listener):self._shutdown.append(listener)
    def _mark_closed(self):
        changed=not self.closed;self.ready=False;self.closed=True;self.pending_consent=None;self.pending_confirmations.clear()
        if changed:
            for fn in tuple(self._shutdown):fn()
    def start(self,*,brain_url,mode,drive_selected=False,display=None,private=None):
        if self._closing_task is not None:
            if not self._closing_task.done():raise RuntimeError('previous native Windows owner is still ending')
            self._closing_task.result();self._closing_task=None
        if self.handle:raise RuntimeError('stop or close existing owner first')
        if mode not in ('dry-run','guide','background','drive'):raise ValueError('unknown mode')
        if type(drive_selected) is not bool or (mode=='drive' and not drive_selected):raise ValueError('Drive requires actual GUI selection')
        if mode=='background' and not private:raise ValueError('background requires one selected app')
        if display is not None and (type(display) is not int or not 0<display<2**32):raise ValueError('invalid display')
        self.handle=self.bindings.start(dict(brain_url=brain_url,mode=mode,display=display,private=private,drive_selected=drive_selected))
        if not self.handle:raise RuntimeError('native owner did not start')
        self.ready=False;self.closed=False;self.pending_consent=None;self.pending_confirmations.clear()
    def poll(self):
        if not self.handle:return False
        event=self.bindings.poll(self.handle)
        if event is False:
            self._mark_closed();return False
        if event is None:return None
        if self.closed and event['type'] not in ('error','stopped'):return None
        if event['type']=='guide_target' and (self.closed or not self.ready):return None
        if event['type']=='consent_request':self.pending_consent=event['id']
        elif event['type']=='confirmation_request':self.pending_confirmations.add(event['id'])
        elif event['type']=='ready':self.ready=True;self.pending_consent=None
        elif event['type']=='stopped':self._mark_closed()
        self.on_event(event);return event
    def consent_reply(self,request_id,accepted):
        if not self.handle or self.closed or type(accepted) is not bool or request_id!=self.pending_consent:return False
        result=self.bindings.send(self.handle,dict(kind='consent',id=request_id,accepted=accepted))
        if result:self.pending_consent=None
        return result
    def confirmation_reply(self,request_id,approved):
        if not self.handle or self.closed or not self.ready or type(approved) is not bool or request_id not in self.pending_confirmations:return False
        # Only exact upstream request IDs presented to the real GUI. A true
        # return is a local queued reply; native validates expiry/owner.
        result=self.bindings.send(self.handle,dict(kind='input',event=dict(type='confirmation',id=request_id,approved=approved)))
        if result:self.pending_confirmations.discard(request_id)
        return result
    def drawing_control(self,action,*,name=None,paused=None,delta=None):
        if not self.handle or not self.ready or self.closed:return False
        if action=='clear':event={'type':'clear_drawings'}
        elif action=='dismiss' and isinstance(name,str) and name:event={'type':'dismiss_drawing','id':name}
        elif action=='pause' and type(paused) is bool:event={'type':'pause_drawings','paused':paused}
        elif action=='scroll' and isinstance(name,str) and name and type(delta) is int and -(2**31)<=delta<2**31:event={'type':'scroll_drawing','id':name,'delta':delta}
        else:raise ValueError('unknown native drawing control')
        return self.bindings.send(self.handle,dict(kind='input',event=event))
    async def send(self,kind,data):
        # OwnerComputerRoute calls this exact typed inlet. No socket.
        if not self.handle or not self.ready or self.closed:raise RuntimeError('native owner not ready')
        from computer_engine.runtime.native_control import input_control
        if not self.bindings.send(self.handle,input_control(kind,data)):raise RuntimeError('owner event not accepted; no replay')
    def begin_stop(self):
        try:return bool(self.handle and self.bindings.begin_stop(self.handle))
        finally:self._mark_closed()
    async def _reap(self,h):
        # A timeout is not native thread completion. The old real handle stays
        # retained until owner_finished reports that its JoinHandle exited.
        while not await asyncio.to_thread(self.bindings.finished,h):
            await asyncio.sleep(.03)
        # The finished worker cannot produce more events. Deliver its actual
        # release failure or Stopped receipt, never stale actions or Guide.
        for _ in range(257):
            event=self.bindings.poll(h)
            if event is False or event is None:break
            if event.get('type') in ('error','stopped'):
                try:self.on_event(event)
                except Exception:pass
        # Clear the GUI-visible handle before destroy can free it on another
        # thread. start remains serialized by the pending reaper task.
        if self.handle==h:self.handle=None
        await asyncio.to_thread(self.bindings.destroy,h)
        return True
    async def close(self,timeout=3.0):
        if self._closing_task is None:
            if not self.handle:return True
            self.begin_stop();self._closing_task=asyncio.create_task(self._reap(self.handle))
        task=self._closing_task
        try:
            if timeout is None:return await asyncio.shield(task)
            return await asyncio.wait_for(asyncio.shield(task),timeout)
        except TimeoutError:
            # Stop has already been requested; reaping continues automatically.
            return False
        finally:
            if task.done() and self._closing_task is task:self._closing_task=None

class WindowsOwnerMicrophone:
    """Reuse the single Mini native PCM ingress and its actual sounddevice
    callback/close lifecycle. Only the microphone-button user action starts
    it; leaving the owner stops the native mic source, never opens another.
    """
    def __init__(self,owner,pipeline,*,device=None,source_factory=None,on_error=None,pump_factory=None):
        from computer_engine.speech.ingress import MiniAudioIngress,NativeMicPump
        self.owner=owner;self.ingress=MiniAudioIngress(pipeline,source='native')
        factory=pump_factory or NativeMicPump
        if source_factory is None:
            from .windows_audio import windows_pcm16
            source_factory=windows_pcm16
        self.pump=factory(self.ingress,device=device,source_factory=source_factory,on_error=on_error)
        self.enabled=False;self._loop=None;self._closing=None
        owner.add_shutdown_listener(self._owner_stopped)
    def _owner_stopped(self):
        if self.enabled and self._loop is not None:
            self._loop.call_soon_threadsafe(self._start_disable)
    def _start_disable(self):
        if not self.enabled:return self._closing
        self.enabled=False;self._closing=asyncio.create_task(self.pump.stop());return self._closing
    def enable_microphone(self):
        if self.enabled:return
        if not self.owner.ready or self.owner.closed:raise RuntimeError('owner session not ready')
        if not self.owner.bindings.microphone_allowed():raise RuntimeError('Windows microphone access disabled')
        if self._closing is not None and not self._closing.done():raise RuntimeError('microphone is closing')
        self._loop=asyncio.get_running_loop();self.pump.start();self.enabled=True;self._closing=None
    async def disable_microphone(self):
        task=self._start_disable()
        if task is not None:await task
    async def stop_owner(self):
        # Native Stop precedes async speech cleanup. It releases real input
        # independently from the audio/UI queue. Mic cancellation cannot keep it working.
        self.owner.begin_stop()
        await self.disable_microphone()
        await self.owner.close()
