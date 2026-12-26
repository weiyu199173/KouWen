"""App-owned transport for unchanged upstream Freefall Brain v1.

The pinned official Freefall package is provided by the verified app runtime.
No planning, native input, screen capture, provider selection or key read here.
"""
from __future__ import annotations
import asyncio,concurrent.futures,hashlib,hmac,json,math,secrets,struct,threading,time
from pathlib import Path

_MAX=8<<20
_HEADER=struct.Struct(">BdI")
_PROTOCOL_SHA256='be92f4d167f3fcc63a99e0958c82051e7d94023807521ab39dab3f4e45302e70'
_EVENTS=frozenset(('session.created','computer.label.updated','computer.commands','computer.safety.started',
    'computer.safety.finished','confirm.request','ink.draw','say','say.partial','task.updated','clock.report',
    'error','live.state','live.transcript','live.activity','ax.query'))

# Original capability names; advertised only when the native app proves
# their current implementation/permission, not because a method exists.
_CAPS=frozenset(('ax.query','ax.elements','live','voice.out','draw','draw.visible','routines','say.stream'))
_OPTIONAL_EVENTS={
    'client.state':None,'memory.set':None,'answer.insert':None,
    'task.activate':None,'task.dismiss':None,'task.finish':None,
    'routines.set':'routines','draw.event':'draw',
    'ax.result':'ax.query','ax.elements':'ax.elements',
    'live.start':'live','live.stop':'live',
}

class FreefallUnavailable(RuntimeError):pass
class FreefallRetired(FreefallUnavailable):
    def __init__(self,message,*,reason="original_owner_retired"):
        super().__init__(message);self.reason=reason

_PROTOCOL_FAILURES=frozenset(('original_event_invalid','original_command_invalid',
    'original_command_duplicate','original_command_future','original_confirm',
    'original_owner_retired'))

class FreefallProtocolFailure(FreefallUnavailable):
    # Content-free native client protocol reason, not the raw wire/error text.
    def __init__(self,reason):
        self.reason=reason if reason in _PROTOCOL_FAILURES else 'original_event_invalid'
        super().__init__(self.reason)

def _yes(fn):
    try:return fn() is True
    except Exception:return False

def _pairs(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError('duplicate Freefall field')
        d[k]=v
    return d

def _number(x):return type(x) in (int,float) and math.isfinite(x)

def _decode(raw):
    if type(raw) is not str or len(raw)>_MAX:raise FreefallUnavailable('invalid Freefall event')
    try:
        e=json.loads(raw,object_pairs_hook=_pairs)
        if (type(e) is not dict or set(e)!={'type','id','session','ts','data'} or e['type'] not in _EVENTS or
                type(e['id']) is not str or not e['id'] or type(e['session']) is not str or not e['session'] or
                not _number(e['ts']) or e['ts']<0 or type(e['data']) is not dict):raise ValueError()
        return e
    except (ValueError,TypeError,KeyError):raise FreefallUnavailable('invalid Freefall event') from None


class FreefallOwnedBrain:
    """Original Hub.websocket embedded on a private ephemeral loopback port.

    The official serve function also exposes MCP control. We use its actual
    Hub without that second local entry. No default provider substitution.
    """
    def __init__(self,config,*,protocol_path=None,allow_session_logs=False):
        from freefall.config import Config
        if type(config) is not Config or (config.log_sessions is not False and allow_session_logs is not True):
            raise ValueError('explicit original Freefall configuration required')
        self.config=config;self._token=secrets.token_hex(32)
        self._schema=None
        if protocol_path is None:
            import freefall
            candidate=Path(freefall.__file__).resolve().parents[2]/'protocol/freefall-protocol.v1.json'
            if candidate.is_file():protocol_path=candidate
        if protocol_path is not None:
            from jsonschema import Draft202012Validator
            raw=Path(protocol_path).read_bytes()
            if hashlib.sha256(raw).hexdigest()!=_PROTOCOL_SHA256:raise ValueError('original Freefall protocol lock mismatch')
            self._schema=Draft202012Validator(json.loads(raw))
        self._ready=threading.Event();self._closing=threading.Event()
        self._thread=None;self._loop=None;self._exit=None;self._hub=None;self._port=None
        self._session=None;self._lock=threading.Lock()

    def start(self):
        if self._closing.is_set():return False
        if self._thread is None:
            self._thread=threading.Thread(target=self._worker,name='kouwen-original-freefall-brain',daemon=True)
            self._thread.start()
        return self._ready.wait(10) and self._port is not None and not self._closing.is_set()

    def _worker(self):
        async def run():
            from freefall.server import Hub,ws_logger
            from websockets.asyncio.server import serve
            self._loop=asyncio.get_running_loop();self._exit=asyncio.Event()
            self._hub=Hub(self.config,owner_token=self._token)
            try:
                async with serve(self._hub.websocket,'127.0.0.1',0,max_size=_MAX,origins=[None],logger=ws_logger()) as server:
                    self._port=server.sockets[0].getsockname()[1];self._ready.set()
                    if self._closing.is_set():self._exit.set()
                    await self._exit.wait()
                await self._hub.cancel_control()
            finally:self._port=None
        try:asyncio.run(run())
        except Exception:self._port=None
        finally:self._ready.set()

    def new_session(self,current,*,feature_current=None):
        if not callable(current) or feature_current is not None and not callable(feature_current) or not self.start():raise FreefallUnavailable('original Brain unavailable')
        with self._lock:
            if self._session is not None and not self._session.closed:
                raise FreefallUnavailable('original Freefall client already active')
            self._session=FreefallSession(self,current,feature_current=feature_current)
            return self._session

    def _outcome(self,sid,task_id):
        # Query the same original live Session's own outcome; task.updated
        # alone omits needs_input. No public MCP socket, title or notes.
        f=concurrent.futures.Future()
        def read():
            try:
                s=next((s for s in self._hub.sessions if s.id==sid and s.owner),None)
                t=s.tasks.get(task_id) if s is not None else None
                d=s.describe_mcp(t) if t is not None else None
                if not f.done():f.set_result({k:d[k] for k in ('task_id','state','outcome','origin') if k in d} if d else None)
            except Exception:
                if not f.done():f.set_result(None)
        try:
            self._loop.call_soon_threadsafe(read);return f.result(timeout=.5)
        except (RuntimeError,concurrent.futures.TimeoutError):return None

    def _partial_voice(self,client,sid,task_id,final_text):
        """Actual original current SessionBrain callback, never input.text.append."""
        if client is not self._session or client.closed or not _yes(client.current):return False
        f=concurrent.futures.Future()
        def apply():
            try:
                from freefall.server.dispatch import SessionBrain
                s=next((s for s in self._hub.sessions if s.id==sid and s.owner),None)
                b=s.planning if s is not None and s.current==task_id else None
                if (client is not self._session or client.closed or client._stop_requested.is_set()
                        or not _yes(client.current) or type(b) is not SessionBrain or not getattr(b,'task',None)):
                    if not f.done():f.set_result(False)
                    return
                # These are the actual upstream CLI callbacks: mark partial,
                # then deliver the full utterance to the same existing Brain.
                b.task_from_partial=True
                if final_text is not None:b.add_utterance(final_text)
                if not f.done():f.set_result(True)
            except Exception:
                if not f.done():f.set_result(False)
        try:
            self._loop.call_soon_threadsafe(apply);return f.result(timeout=.5)
        except (RuntimeError,concurrent.futures.TimeoutError):return False

    def original_instant_matches(self,client,text):
        """Only the original instant recognizer with this actual Session state."""
        if client is not self._session or client.closed or not _yes(client.current) or type(text) is not str:return False
        f=concurrent.futures.Future()
        def check():
            try:
                from freefall import instant
                s=next((x for x in self._hub.sessions if x.id==client.session_id and x.owner),None)
                if s is None or s.closing or client._stop_requested.is_set() or not _yes(client.current):
                    if not f.done():f.set_result(False)
                    return
                front=s.state.get('frontmost_app')
                app=s.target_app or (front if isinstance(front,str) else None)
                match=instant.match(text,last_scroll=s.last_scroll,now=s.clock.now(),platform=s.platform,app=app)
                if not f.done():f.set_result(match is not None)
            except Exception:
                if not f.done():f.set_result(False)
        try:self._loop.call_soon_threadsafe(check);return f.result(timeout=.5)
        except (RuntimeError,concurrent.futures.TimeoutError):return False

    def original_idle(self,client):
        if client is not self._session or client.closed or self._loop is None:return False
        f=concurrent.futures.Future()
        def check():
            try:
                s=next((x for x in self._hub.sessions if x.id==client.session_id and x.owner),None)
                if s is None or s.current is not None or s.closing or s.pending:
                    if not f.done():f.set_result(False)
                    return
                s.idle()
                if not f.done():f.set_result(True)
            except Exception:
                if not f.done():f.set_result(False)
        try:self._loop.call_soon_threadsafe(check);return f.result(timeout=.5)
        except (RuntimeError,concurrent.futures.TimeoutError):return False

    def accept_original_user_input(self,client,text):
        # Actual original Session receive handler on its own loop. The
        # caller is the one original native actor, already holding an
        # exact current user utterance (not a model's generated goal).
        if client is not self._session or client.closed or not _yes(client.current) or not client.session_id:return False
        async def receive():
            s=next((x for x in self._hub.sessions if x.id==client.session_id and x.owner),None)
            if s is None or client.closed or client._stop_requested.is_set() or not _yes(client.current):return False
            await s.receive(json.dumps({'type':'input.text.append','data':{'text':text,'spoken':True}},ensure_ascii=False,separators=(',',':')))
            return True
        future=None
        try:
            future=asyncio.run_coroutine_threadsafe(receive(),self._loop)
            return future.result(timeout=5) is True
        except (RuntimeError,concurrent.futures.TimeoutError):
            if future is not None:future.cancel()
            return False

    def renew_idle_config(self,client,new,source_current):
        # An original task has settled and the native owner has confirmed its
        # unbind. Reuse the exact original Hub/Session while renewing the
        # existing per-task same-recipient credential transport. No old task
        # authorizes another one, and no model/command is run by this method.
        from freefall.config import Config
        if (type(new) is not Config or client is not self._session or client.closed or not _yes(source_current)
                or not client.session_id or self._closing.is_set() or self._loop is None):return False
        old=self.config
        if (new.provider,new.decider,new.stt,new.data_dir)!=(old.provider,old.decider,old.stt,old.data_dir):return False
        f=concurrent.futures.Future()
        def renew():
            try:
                current=next((x for x in self._hub.sessions if x.id==client.session_id and x.owner),None)
                if (client is not self._session or client.closed or current is None or current.cfg is not old
                        or current.current is not None or current.pending or current.list is not None
                        or current.closing or not _yes(source_current)):
                    if not f.done():f.set_result(False)
                    return
                current.idle()
                old.key_envs=dict(new.key_envs);old.base_urls=dict(new.base_urls)
                if not f.done():f.set_result(True)
            except Exception:
                if not f.done():f.set_result(False)
        try:
            self._loop.call_soon_threadsafe(renew)
            return f.result(timeout=.5)
        except (RuntimeError,concurrent.futures.TimeoutError):return False

    def close(self):
        self._closing.set()
        if self._session is not None:self._session.close()
        if self._loop is not None and self._exit is not None:
            try:self._loop.call_soon_threadsafe(self._exit.set)
            except RuntimeError:pass
        if self._thread is not None:self._thread.join(4)
        return self._thread is None or not self._thread.is_alive()


class FreefallSession:
    """Single native actor's exact owner session; it never executes a line."""
    def __init__(self,brain,current,*,feature_current=None):
        if type(brain) is not FreefallOwnedBrain:raise ValueError('exact original Brain owner required')
        self.brain=brain;self.current=current;self.feature_current=feature_current;self.clock_origin_ns=time.monotonic_ns()
        self.socket=None;self.session_id=None;self.mode=None;self.closed=False;self._seq=0
        self._ordinal=-1;self._frames={};self._pending={};self._seen=set();self._receipt_only=set();self._confirms=set();self._tasks=set()
        self.capabilities=frozenset();self._audio_seq=-1;self._capture='screen';self._target_app=None
        self._stop_requested=threading.Event();self._stop_sent=threading.Event();self._stop_lock=threading.Lock()
        self._partial_voice_started=False;self._partial_voice_task=None;self._partial_final=None;self._partial_final_delivered=False;self._partial_marked=False;self._partial_lock=threading.Lock()

    def current_ts(self,absolute_ns):
        if type(absolute_ns) is not int or not self.clock_origin_ns<=absolute_ns<=time.monotonic_ns():
            raise FreefallUnavailable('native timestamp outside original session')
        return (absolute_ns-self.clock_origin_ns)/1e9

    def _now(self):return self.current_ts(time.monotonic_ns())
    def _live(self):
        reason=('original_session_closed' if self.closed else
                'original_session_stopped' if self._stop_requested.is_set() else
                'original_brain_closed' if self.brain._closing.is_set() else
                'original_session_scope_unconfirmed' if not _yes(self.current) else None)
        if reason is not None:raise FreefallRetired('Freefall owner retired',reason=reason)
    def _send(self,kind,data,*,retirement=False):
        if not retirement:self._live()
        if self.socket is None or self.closed:raise FreefallUnavailable('Freefall client disconnected')
        envelope={'type':kind,'data':data}
        schema=self.brain._schema
        if schema is not None and not schema.is_valid(envelope):raise FreefallUnavailable('invalid original Freefall protocol payload')
        self.socket.send(json.dumps(envelope,ensure_ascii=False,separators=(',',':'),allow_nan=False))

    def _feature(self,event,metadata=None):
        self._live()
        if self.brain._schema is None or not callable(self.feature_current) or not _yes(lambda:self.feature_current(event,metadata)):
            raise FreefallUnavailable('native Freefall capability not authorized or implemented')

    def start(self,displays,*,mode='dry-run',drive_consent=False,input_backend='kouwen-native',
              capabilities=(),capture='screen',target_app=None,app_notes=False):
        from freefall.server import OWNER_APP_ROLE,OWNER_BRAIN_ROLE,owner_proof
        from websockets.sync.client import connect
        self._live()
        if self.socket is not None or self.session_id is not None or mode not in ('dry-run','guide','drive','background'):
            raise FreefallUnavailable('invalid Freefall session mode')
        if mode=='drive' and drive_consent is not True:raise FreefallUnavailable('actual desktop permission required')
        if type(capabilities) not in (tuple,list) or any(type(c) is not str or c not in _CAPS for c in capabilities) or len(set(capabilities))!=len(capabilities):
            raise ValueError('invalid native capability declaration')
        if capture not in ('screen','app') or type(app_notes) is not bool or capture=='screen' and target_app is not None:
            raise ValueError('invalid native capture declaration')
        if capture=='app':
            if type(target_app) is not str or not 0<len(target_app)<=256 or not target_app.isprintable():
                raise ValueError('exact bound native target required')
            self._feature('capture.app',target_app)
        if mode=='background' and capture!='app':raise FreefallUnavailable('background requires a verified native target')
        if capture!='app' and any(c in ('ax.elements','routines') for c in capabilities):
            raise FreefallUnavailable('native private capability needs its bound target')
        if 'draw.visible' in capabilities and 'draw' not in capabilities:raise ValueError('visible drawing requires drawing')
        for c in capabilities:self._feature('capability',c)
        if app_notes:self._feature('app_notes',None)
        self.capabilities=frozenset(capabilities);self._capture=capture;self._target_app=target_app
        if type(displays) is not list or not displays:raise ValueError('native displays required')
        for d in displays:
            if (type(d) is not dict or set(d)!={'id','width_pt','height_pt','scale','origin'} or
                type(d['id']) is not int or not 0<=d['id']<2**32 or
                not all(_number(d[k]) and d[k]>0 for k in ('width_pt','height_pt','scale')) or type(d['origin']) is not list
                or len(d['origin'])!=2 or not all(_number(v) for v in d['origin'])):raise ValueError('invalid native display')
        if len({d['id'] for d in displays})!=len(displays):raise ValueError('duplicate native display')
        if type(input_backend) is not str or not input_backend or len(input_backend)>64:raise ValueError('invalid input backend')
        nonce=secrets.token_hex(32);token=self.brain._token
        self.socket=connect(f'ws://127.0.0.1:{self.brain._port}/v1/session',open_timeout=5,close_timeout=1,proxy=None,max_size=_MAX)
        self.mode=mode
        try:
            self._send('session.create',dict(client='KouWen/freefall-a85',displays=displays,
                modes=['dry-run']+([mode] if mode!='dry-run' else []),mode=mode,
                input_backend=input_backend if mode in ('drive','background') else 'dry-run',capabilities=list(capabilities),
                drive_consent=mode=='drive',capture=capture,target_app=target_app,platform='linux',confirmations=True,app_notes=app_notes,
                owner_nonce=nonce,owner_proof=owner_proof(token,OWNER_APP_ROLE,nonce)))
            end=time.monotonic()+5
            while time.monotonic()<end:
                self._live()
                e=_decode(self.socket.recv(timeout=max(.001,end-time.monotonic())))
                if e['type']!='session.created':continue
                d=e['data'];p=d.get('owner_proof')
                if type(p) is not str or not hmac.compare_digest(p,owner_proof(token,OWNER_BRAIN_ROLE,nonce)) or d.get('session')!=e['session']:
                    raise FreefallUnavailable('original Brain owner proof failed')
                self.session_id=e['session']
                return {k:v for k,v in d.items() if k!='owner_proof'}
            raise FreefallUnavailable('original Brain readiness timed out')
        except Exception:self.close();raise

    def observe(self,jpeg,width,height,source_ordinal,*,captured,display=1,scale=1,region=None):
        self._live()
        if self._capture=='app':self._feature('capture.app',self._target_app)
        if not self.session_id or type(jpeg) is not bytes or not jpeg.startswith(b'\xff\xd8') or not jpeg.endswith(b'\xff\xd9') or not 0<len(jpeg)<_MAX-13:
            raise FreefallUnavailable('invalid native frame')
        if (type(width) is not int or width<=0 or type(height) is not int or height<=0 or
            type(source_ordinal) is not int or source_ordinal<=self._ordinal or not _number(captured) or not 0<=captured<=self._now() or
            type(display) is not int or not 0<=display<2**32 or not _number(scale) or scale<=0):raise FreefallUnavailable('stale native frame')
        if region is not None and (type(region) not in (list,tuple) or len(region)!=4 or not all(_number(v) for v in region) or min(region[2:])<=0):
            raise FreefallUnavailable('invalid native frame region')
        if self._seq>=2**32-1:raise FreefallUnavailable('Freefall frame counter retired')
        seq=self._seq+1
        self._live()
        self.socket.send(_HEADER.pack(1,self._now(),seq)+jpeg)
        meta=dict(seq=seq,width=width,height=height,display=display,scale=scale,captured=captured)
        if region is not None:meta['region']=list(region)
        self._send('media.frame.meta',meta)
        self._ordinal=source_ordinal;self._seq=seq;self._frames[seq]=source_ordinal
        while len(self._frames)>32:self._frames.pop(next(iter(self._frames)))
        return seq

    def task(self,text,spoken=False,*,routine_only=False,replay=False,partial_voice=False):
        if type(partial_voice) is not bool or partial_voice and (not spoken or routine_only or replay or self._partial_voice_started) or type(routine_only) is not bool or type(replay) is not bool or routine_only and (spoken or replay) or replay and spoken:
            raise ValueError('invalid original user input mode')
        if routine_only:
            if 'routines' not in self.capabilities:raise FreefallUnavailable('native routines unavailable')
            self._feature('routines.run',None)
        if replay:self._feature('task.replay',None)
        if not self.session_id or type(text) is not str or not text.strip() or type(spoken) is not bool:raise ValueError('exact native user input required')
        if partial_voice:
            with self._partial_lock:self._partial_voice_started=True
        self._send('input.text.append',{'text':text,**({'spoken':True} if spoken else {}),
            **({'routine_only':True} if routine_only else {}),**({'replay':True} if replay else {})})

    def original_instant_matches(self,text):
        self._live()
        return self.brain.original_instant_matches(self,text)

    def original_idle(self):
        self._live()
        return self.brain.original_idle(self)

    def accept_original_user_input(self,text):
        self._live()
        if type(text) is not str or not text.strip():raise ValueError('actual user input required')
        if not self.brain.accept_original_user_input(self,text):
            raise FreefallUnavailable('original user input acknowledgement unconfirmed')

    def complete_partial_voice(self,text):
        """One full same-utterance final; no new owner protocol task."""
        if type(text) is not str or not text.strip():return False
        with self._partial_lock:
            if self.closed or self._stop_requested.is_set() or not self._partial_voice_started or self._partial_final is not None:return False
            self._partial_final=text
        return True

    def _apply_partial_voice(self):
        # Only the original client owning actor applies; no Host lock or
        # cross-thread WebSocket command. An unready/instant/terminal task
        # cannot be retold as a successfully corrected active planner.
        with self._partial_lock:
            tid=self._partial_voice_task;text=self._partial_final
            if not self._partial_voice_started or tid is None or self._partial_final_delivered or self._partial_marked and text is None:return
        if self.brain._partial_voice(self,self.session_id,tid,text):
            with self._partial_lock:
                self._partial_marked=True
                if text is not None:self._partial_final_delivered=True

    def audio_frame(self,pcm,source_seq):
        # Original protocol audio-in: 24 kHz mono PCM16 little endian.
        # The native microphone owner separately proves this frame can leave.
        self._feature('audio_in',None)
        if (not self.session_id or type(pcm) is not bytes or not 0<len(pcm)<_MAX-13 or len(pcm)%2 or
            type(source_seq) is not int or not self._audio_seq<source_seq<2**32):
            raise FreefallUnavailable('invalid native audio frame')
        self.socket.send(_HEADER.pack(2,self._now(),source_seq)+pcm);self._audio_seq=source_seq

    def audio_end(self):
        self._feature('input.audio.end',None);self._send('input.audio.end',{})

    def send_native_feature(self,event,data):
        # Original optional events, never exposed as a renderer API. The
        # verified native contributor must authorize this *exact* event.
        if event not in _OPTIONAL_EVENTS or type(data) is not dict or not self.session_id:
            raise FreefallUnavailable('not an original native feature event')
        cap=_OPTIONAL_EVENTS[event]
        if cap is not None and cap not in self.capabilities:raise FreefallUnavailable('native feature not advertised')
        if event in ('task.activate','task.dismiss','task.finish') and (type(data.get('task_id')) is not int or data['task_id'] not in self._tasks):
            raise FreefallUnavailable('foreign original task')
        if event=='ax.elements' and self.source_ordinal(data.get('frame_seq')) is None:
            raise FreefallUnavailable('foreign original element frame')
        # Full-screen native client does not send unrelated app identity by
        # pretending a private target has focus.
        if event=='client.state' and self._capture=='app' and data.get('frontmost_app') not in (None,self._target_app):
            raise FreefallUnavailable('foreign native target')
        self._feature(event,data)
        self._send(event,data)

    def source_ordinal(self,frame_seq):return self._frames.get(frame_seq)

    def parse_line(self,line,width,height):
        from freefall.commands import parse_line
        return parse_line(line,width=width,height=height)

    def next_event(self,timeout=.15):
        self._live()
        if not self.session_id:raise FreefallUnavailable('Freefall client not ready')
        self._apply_partial_voice()
        try:raw=self.socket.recv(timeout=timeout)
        except TimeoutError:return None
        self._live()
        if type(raw) is bytes:
            if 'voice.out' not in self.capabilities or len(raw)<=13 or (len(raw)-13)%2:
                raise FreefallUnavailable('unexpected Freefall voice output')
            kind,ts,seq=_HEADER.unpack_from(raw)
            if kind!=3 or not _number(ts) or ts<0:raise FreefallUnavailable('invalid original voice output')
            self._feature('voice.out',None)
            # Internal binary event only; no player or public text log.
            return {'type':'media.voice_out','session':self.session_id,'data':{'seq':seq,'ts':ts,'pcm':raw[13:]}}
        try:e=_decode(raw)
        except FreefallUnavailable:raise FreefallProtocolFailure('original_event_invalid') from None
        if e['session']!=self.session_id:raise FreefallProtocolFailure('original_owner_retired')
        d=e['data'];kind=e['type']
        if kind=='computer.commands':
            cmds=d.get('cmds')
            if type(cmds) is not list:raise FreefallProtocolFailure('original_command_invalid')
            # Original media seq is contiguous from one on this exact owned
            # socket. A long model turn can refer to a genuinely issued seq
            # whose bounded local mapping was evicted. Admit its command ID
            # to the *receipt* ledger only, so the adapter can issue the
            # original no_frame_mapping negative ACK. Never revive or
            # reassign the expired local frame, and never admit future seq.
            batch=set()
            for c in cmds:
                if (type(c) is not dict or type(c.get('cmd_id')) is not str or not c['cmd_id'] or
                    type(c.get('line')) is not str or c.get('mode')!=self.mode or
                    type(c.get('frame_seq')) is not int or c['frame_seq']<=0):
                    raise FreefallProtocolFailure('original_command_invalid')
                if c['cmd_id'] in self._seen or c['cmd_id'] in batch:
                    raise FreefallProtocolFailure('original_command_duplicate')
                if c['frame_seq']>self._seq:
                    raise FreefallProtocolFailure('original_command_future')
                batch.add(c['cmd_id'])
            for c in cmds:
                self._seen.add(c['cmd_id']);self._pending[c['cmd_id']]=c
                if self.source_ordinal(c['frame_seq']) is None:self._receipt_only.add(c['cmd_id'])
        elif kind=='confirm.request':
            if type(d.get('confirm_id')) is not str or d['confirm_id'] in self._confirms:raise FreefallProtocolFailure('original_confirm')
            self._confirms.add(d['confirm_id'])
        elif kind=='task.updated':
            t=d.get('task_id')
            if type(t) is int and t>0:
                self._tasks.add(t)
                with self._partial_lock:
                    if self._partial_voice_started and self._partial_voice_task is None and d.get('state')=='active':self._partial_voice_task=t
                self._apply_partial_voice()
        return e

    def command_result(self,cmd_id,state,*,at=None,error=None):
        self._live()
        if cmd_id not in self._pending or state not in ('submitted','not_sent','unknown','noop','dry_run','drawn'):
            raise FreefallUnavailable('foreign or duplicate Freefall command receipt')
        if cmd_id in self._receipt_only and state!='not_sent':
            raise FreefallProtocolFailure('original_command_invalid')
        if state=='unknown':
            # Unknown physical effect is not a false "not sent" ACK.
            self.close();return False
        if state=='noop':
            from freefall.commands import Command,parse_line
            parsed=parse_line(self._pending[cmd_id]['line'])
            if not isinstance(parsed,Command) or parsed.verb not in ('say','done','note','task','wait','inspect'):
                raise FreefallUnavailable('original input command is not a noop')
        if state=='drawn':
            from freefall.commands import Command,parse_line
            from freefall.draw import DRAW_VERBS
            parsed=parse_line(self._pending[cmd_id]['line'])
            if ('draw' not in self.capabilities or type(parsed) is not Command
                    or parsed.verb not in DRAW_VERBS|{'point_at'} or not _number(at) or not 0<=at<=self._now()):
                raise FreefallUnavailable('actual original overlay receipt required')
            self._feature('draw.command',cmd_id)
        if state=='submitted' and (self.mode not in ('drive','background') or not _number(at) or not 0<=at<=self._now()):
            raise FreefallUnavailable('actual native post timestamp required')
        if state=='dry_run' and self.mode!='dry-run':raise FreefallUnavailable('not a dry-run command')
        if at is not None and (not _number(at) or not 0<=at<=self._now()):raise FreefallUnavailable('invalid result timestamp')
        row=dict(cmd_id=cmd_id,ok=state!='not_sent',at=self._now() if at is None else at)
        if state=='not_sent':row['error']=error if type(error) is str and 0<len(error)<=120 and all(c.isascii() and (c.isalnum() or c in ' _:-') for c in error) else 'refused by the app'
        if state in ('noop','dry_run','drawn'):row['observed']={'via':{'noop':'noop','dry_run':'dry-run','drawn':'overlay'}[state]}
        self._send('computer.command.results',{'results':[row]});self._pending.pop(cmd_id);self._receipt_only.discard(cmd_id)
        return True

    def confirm(self,confirm_id,approved):
        if type(approved) is not bool or confirm_id not in self._confirms:raise FreefallUnavailable('foreign Freefall confirmation')
        self._send('confirm.reply',dict(confirm_id=confirm_id,approved=approved));self._confirms.remove(confirm_id)

    def task_outcome(self,task_id):
        if type(task_id) is not int or task_id not in self._tasks or not self.session_id:return None
        return self.brain._outcome(self.session_id,task_id)

    def request_stop(self,scope='user-input'):
        # Nonblocking original Brain cancellation from the same trusted app's
        # independent Stop thread. Retire further input synchronously; never
        # claim release of a native button/key and don't touch actor maps.
        if scope not in ('user-input','permission','escape'):raise ValueError('invalid Freefall stop scope')
        with self._stop_lock:
            if self.closed or self._stop_requested.is_set():return False
            self._stop_requested.set()
            peer=self.socket
            if peer is None or not self.session_id:self._stop_sent.set();return True
            def send():
                try:
                    self._send('computer.input.nack',dict(scope=scope,cmd_ids=[],released=[]),retirement=True)
                    self._stop_sent.set()
                except Exception:
                    # Disconnecting the exact former owner invokes original
                    # Session.close/stop. The native receipt remains separate.
                    try:peer.close()
                    except Exception:pass
            try:threading.Thread(target=send,name='kouwen-freefall-stop',daemon=True).start()
            except RuntimeError:
                # Local input is already retired; owning actor closes peer.
                return False
            return True

    def stop(self,released=(),scope='user-input'):
        """Call only after the real native owner has retired/settled input."""
        if scope not in ('user-input','permission','escape') or type(released) not in (tuple,list) or not all(type(x) is str for x in released):
            raise ValueError('invalid actual native release')
        if not self.closed and self.session_id and not self._stop_requested.is_set():
            self._send('computer.input.nack',dict(scope=scope,cmd_ids=list(self._pending),released=list(released)),retirement=True)
        self._pending.clear();self._receipt_only.clear();self._confirms.clear()

    def renew_after_native_unbind(self,new,source_current):
        # Only the same native owner (proved by the caller) can reuse this
        # original session; its queue must really be idle. An old command is
        # never made live again, including after original NACK/Stop.
        if self.closed or not _yes(source_current):return False
        stopping=self._stop_requested.is_set()
        if stopping and not self._stop_sent.wait(2):return False
        # The previous original terminal publication can precede the
        # original planner's final return by a few scheduler turns.
        end=time.monotonic()+self.brain.config.app_response_timeout_s
        while _yes(source_current):
            if self.brain.renew_idle_config(self,new,source_current):break
            if time.monotonic()>=end:return False
            time.sleep(.01)
        else:return False
        try:
            while _yes(source_current):
                try:raw=self.socket.recv(timeout=.02)
                except TimeoutError:break
                e=_decode(raw)
                if e['session']!=self.session_id:return False
                if e['type'] in ('computer.commands','confirm.request') and not stopping:return False
        except Exception:return False
        if not _yes(source_current):return False
        if not stopping and (self._pending or self._confirms):return False
        self._pending.clear();self._receipt_only.clear();self._confirms.clear()
        with self._partial_lock:
            self._partial_voice_started=False;self._partial_voice_task=None;self._partial_final=None
            self._partial_final_delivered=False;self._partial_marked=False
        with self._stop_lock:self._stop_requested.clear();self._stop_sent.clear()
        return True

    def close(self):
        if self.closed:return
        self.closed=True
        if self.socket is not None:
            try:self.socket.close()
            except Exception:pass
        self._pending.clear();self._receipt_only.clear();self._confirms.clear()
