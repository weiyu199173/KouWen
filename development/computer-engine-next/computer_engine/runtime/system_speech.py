"""One asynchronous local Speech Dispatcher speaker; no microphone or cloud."""
from __future__ import annotations
from collections import deque
import os,threading,time
from pathlib import Path,PurePosixPath
from computer_engine.speech.pipeline import TtsState
from computer_engine.speech.upstream_transcript_echo import TranscriptEcho

def _local_unix_path(value):
    # Speech Dispatcher's SSIP UNIX address always has POSIX path syntax,
    # independent of the interpreter running this shared software fixture.
    # Invalid, relative or Windows-style paths must not become addresses.
    path=PurePosixPath(value)
    if not path.is_absolute() or value.startswith('//') or '\\' in value or any(ord(c)<32 or ord(c)==127 for c in value):
        raise ValueError('local Speech Dispatcher UNIX socket unavailable')
    return path

def _system_client():
    from speechd.client import SSIPClient,CallbackType
    # One dedicated connection. The service's selected system voice remains
    # intact; no network TTS provider, personal key or global stop.
    # Use the installed session's UNIX socket, not an inherited remote
    # SPEECHD_ADDRESS. An explicit local custom socket is still respected.
    hint=os.environ.get('SPEECHD_ADDRESS','')
    if hint.startswith('unix:/'):
        socket=_local_unix_path(hint[5:])
    else:
        runtime=os.environ.get('XDG_RUNTIME_DIR') or os.environ.get('XDG_CACHE_HOME') or str(Path.home()/'.cache')
        socket=_local_unix_path(runtime)/'speech-dispatcher/speechd.sock'
    address='unix:'+str(socket)
    return SSIPClient('KouWen',component='computer',address=address),(
        CallbackType.BEGIN,CallbackType.END,CallbackType.CANCEL)

class SystemSpeech:
    def __init__(self,on_state,*,client_factory=None,rate=15):
        if rate is not None and (type(rate) is not int or not -100<=rate<=100):
            raise ValueError('system speech rate out of range')
        self._on_state=on_state;self._factory=client_factory or _system_client;self._rate=rate
        self._cv=threading.Condition(threading.RLock());self._pending=deque()
        self._epoch=0;self._next=0;self._cancel=False;self._closed=False;self._failed=False
        self._client=None;self._events=None;self._active={};self._sent=set();self._terminal=set();self._echo=TranscriptEcho()
        self._thread=threading.Thread(target=self._run,name='kouwen-system-speech',daemon=True)
        self._thread.start()

    def say(self,text,generation):
        """Only caller-attributed actual short say; longer content stays visible."""
        if not isinstance(text,str):return False
        text=text.strip()
        if not text or len(text)>96:return False
        if any(ord(c)<32 and c not in '\n\t' for c in text):return False
        with self._cv:
            if self._closed or self._failed or len(self._pending)+len(self._sent)>=2:return False
            self._next+=1
            self._pending.append((self._next,self._epoch,generation,text))
            self._cv.notify();return True

    def stop(self):
        """Immediately retire pending messages; cancel only the owned SSIP connection."""
        with self._cv:
            if self._closed:return
            self._epoch+=1;self._pending.clear();self._sent.clear();self._cancel=True;self._cv.notify()

    def close(self,timeout=0.5):
        with self._cv:
            if not self._closed:
                self._closed=True;self._epoch+=1;self._pending.clear();self._sent.clear();self._cancel=True;self._cv.notify()
        if threading.current_thread() is self._thread:return False
        self._thread.join(timeout)
        # This is worker/connection closure, not proof that audio ended.
        return not self._thread.is_alive()

    def is_echo(self,text):
        """Exact upstream text-only classifier; no PCM or mic capture."""
        with self._cv:return self._echo.verdict(text,time.monotonic()) in ('echo','tail')

    def _publish(self,g,speaking):
        try:self._on_state(g,TtsState(speaking,time.monotonic()))
        except Exception:pass

    def _notification(self,item,event):
        ident,epoch,g,text=item
        result=None
        with self._cv:
            if self._events is None or ident in self._terminal:return
            begin,end,cancel=self._events
            if event==begin:
                if ident in self._active:return
                self._echo.note(text,time.monotonic(),played=True)
                was=any(old==g for old in self._active.values())
                self._active[ident]=g
                if not was:result=True
            elif event in (end,cancel):
                self._sent.discard(ident)
                self._terminal.add(ident)
                # Only a real terminal notification for a confirmed BEGIN
                # changes speaking state. Never pretend a submitted/canceled
                # but unheard utterance played or finished.
                old=self._active.pop(ident,None)
                if old is not None and old not in self._active.values():result=False
                # Keep only a bounded set of old callback identities.
                if len(self._terminal)>128:self._terminal={i for i in self._terminal if i>=self._next-128}
        if result is not None:self._publish(g,result)

    def _run(self):
        client=None
        cancelled_on_close=False
        try:
            while True:
                with self._cv:
                    while not self._pending and not self._cancel and not self._closed:self._cv.wait()
                    cancel=self._cancel;self._cancel=False
                    closed=self._closed
                    item=None if cancel or closed or not self._pending else self._pending.popleft()
                    if item is not None:self._sent.add(item[0])
                if cancel and client is not None:
                    # Speechd default Scope.SELF, explicitly no global stop.
                    try:client.cancel();cancelled_on_close=closed
                    except Exception:pass
                if closed:return
                if item is None:continue
                ident,epoch,g,text=item
                try:
                    if client is None:
                        client,events=self._factory()
                        self._client=client;self._events=events
                        if self._rate is not None:client.set_rate(self._rate)
                    with self._cv:
                        if self._closed or epoch!=self._epoch:
                            self._sent.discard(ident);continue
                    # speak is a non-blocking SSIP submit. The callback is
                    # the only playback proof; its thread must not issue
                    # further SSIP commands.
                    client.speak(text,callback=lambda event,_item=item,**_:self._notification(_item,event),
                                 event_types=self._events)
                except Exception:
                    # A broken system speaker is a visual-only fallback.
                    # Never block or fail the computer/ordinary DSH lane.
                    with self._cv:self._failed=True;self._pending.clear();self._sent.clear()
                    return
        finally:
            if client is not None:
                if not cancelled_on_close:
                    try:client.cancel()
                    except Exception:pass
                try:client.close()
                except Exception:pass
            self._client=None
