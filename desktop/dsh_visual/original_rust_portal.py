"""Thin desktop host for the actual upstream Rust Client and original Brain.

Inherited pipes carry user text and native presentation only. The Rust Client
owns capture, original WebSocket commands, planning, ACK, Held and Stop.
"""
from __future__ import annotations

import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import queue
import re
import stat
import subprocess
import tempfile
import threading
import time

from desktop.assistant import delegation
from desktop.assistant.freefall_brain import FreefallOwnedBrain
from desktop.assistant.freefall_provider_lease import OfficialFreefallProviderLink
from desktop.assistant.root_intent import RootIntent,RootProposal
from desktop.native.linux_qa_pointer_release import QAPointerRelease
from .full_desktop import DesktopVisualResult
from .portal_restore_profile import PortalRestoreProfile


# The native original Portal actor emits this content-free failure detail
# before the separate, unchanged closed receipt. It is never release proof.
_OPEN_FAILURES=frozenset((
    'portal_connect_failed','picker_cancelled','picker_stopped','picker_timeout',
    'portal_request_timeout','desktop_grant_incomplete','source_unconfirmed',
    'portal_disconnected','portal_open_unconfirmed','portal_watch_failed',
    'portal_owner_retired','pipewire_unavailable','pipewire_start_failed',
    'permission_withdrawn',
))
_OPEN_SUMMARIES={
    'picker_cancelled':'本次系统共享已取消，没有操作电脑。',
    'picker_stopped':'已停止本次系统授权，没有操作电脑。',
    'picker_timeout':'等待系统授权超时，本次没有操作电脑。',
    'portal_request_timeout':'等待系统授权超时，本次没有操作电脑。',
    'desktop_grant_incomplete':'系统未授予完整的屏幕和键鼠共享，本次没有操作电脑。',
    'permission_withdrawn':'系统共享已结束，本次没有操作电脑。',
    'portal_connect_failed':'暂时无法连接系统共享，本次没有操作电脑。',
}


class _OriginalOpenFailure(RuntimeError):
    def __init__(self,reason):
        if type(reason) is not str or reason not in _OPEN_FAILURES:raise ValueError('unknown original open failure')
        self.reason=reason
        super().__init__(reason)


def _yes(f):
    try:return f() is True
    except Exception:return False


def _pairs(rows):
    out={}
    for k,v in rows:
        if k in out:raise ValueError('duplicate native message')
        out[k]=v
    return out


class _OriginalActor:
    """One pinned native executable, not a generic CLI or second executor."""
    def __init__(self,executable,sha256):
        self.events=queue.Queue();self.closed=None;self.failed=False
        self._wire=threading.Lock();self._eof=threading.Event();self._terminal_examined=False
        fd=os.open(executable,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
        try:
            s=os.fstat(fd)
            if not stat.S_ISREG(s.st_mode) or s.st_uid not in (0,os.getuid()) or s.st_mode&0o022 or not s.st_mode&0o111:raise ValueError('untrusted original client')
            with os.fdopen(os.dup(fd),'rb') as file:
                if hashlib.file_digest(file,'sha256').hexdigest()!=sha256:raise ValueError('original client integrity mismatch')
            env={k:os.environ[k] for k in ('HOME','PATH','LANG','XDG_RUNTIME_DIR','XDG_SESSION_TYPE','WAYLAND_DISPLAY','DBUS_SESSION_BUS_ADDRESS') if k in os.environ}
            self.process=subprocess.Popen([f'/proc/self/fd/{fd}','--stdio'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,close_fds=True,pass_fds=(fd,),env=env,start_new_session=True,bufsize=0)
        finally:os.close(fd)
        self.reader=threading.Thread(target=self._read,name='kw-original-client-presentation',daemon=True)
        self.reader.start()

    def _read(self):
        try:
            while True:
                line=self.process.stdout.readline(8*1024*1024+1)
                if not line:break
                if len(line)>8*1024*1024 or not line.endswith(b'\n'):raise ValueError('invalid native message')
                event=json.loads(line,object_pairs_hook=_pairs)
                if type(event) is not dict or type(event.get('kind')) is not str:raise ValueError('invalid native message')
                if event['kind']=='closed':
                    if set(event)=={'kind','opened','input_known','stream_joined','portal_closed'} and all(type(event[k]) is bool for k in ('opened','input_known','stream_joined','portal_closed')):self.closed=event
                    else:raise ValueError('invalid native release')
                if event['kind']=='actor_failed':self.failed=True
                self.events.put(event)
        except (OSError,ValueError,TypeError):self.failed=True
        finally:self._eof.set()

    def alive(self):return self.process.poll() is None and not self._eof.is_set()

    def send(self,event):
        data=json.dumps(event,ensure_ascii=True,allow_nan=False,separators=(',',':')).encode()+b'\n'
        with self._wire:
            if not self.alive():raise OSError('original client ended')
            fd=self.process.stdin.fileno()
            while data:
                n=os.write(fd,data)
                if n<=0:raise OSError('original client ended')
                data=data[n:]

    def take(self,timeout=.1):
        try:return self.events.get(timeout=timeout)
        except queue.Empty:return None

    def close(self):
        try:self.send({'kind':'close'})
        except Exception:pass

    def terminal_observed(self):
        # Exiting the process is not receipt of its last inherited-pipe
        # message. Only the same reader reaching EOF can retire that fact.
        return self.process.poll() is not None and self._eof.is_set() and not self.reader.is_alive()

    def join(self,timeout=10):
        end=time.monotonic()+max(0,timeout)
        try:self.process.wait(max(0,end-time.monotonic()))
        except subprocess.TimeoutExpired:return False
        self.reader.join(max(0,end-time.monotonic()))
        if not self.terminal_observed():return False
        self._terminal_examined=True  # only after examining the actual complete terminal pipe
        try:self.process.stdin.close();self.process.stdout.close()
        except OSError:pass
        return (self.closed is not None and all(self.closed[k] for k in ('input_known','stream_joined','portal_closed')))


class _OriginalHubPeer:
    """Actual owner-only original Hub control, no second WebSocket Client."""
    def __init__(self,config):
        self.brain=FreefallOwnedBrain(config)
        if not self.brain.start():raise RuntimeError('original Brain unavailable')
        self.session_id=None

    def endpoint(self):
        return f'ws://127.0.0.1:{self.brain._port}/v1/session',self.brain._token

    def _call(self,fn):
        b=self.brain
        if b._loop is None or b._closing.is_set():return None
        f=concurrent.futures.Future()
        def apply():
            try:
                s=next((x for x in b._hub.sessions if x.id==self.session_id and x.owner),None)
                result=fn(s) if s is not None and not s.closing else None
                if not f.done():f.set_result(result)
            except Exception:
                if not f.done():f.set_result(None)
        try:b._loop.call_soon_threadsafe(apply);return f.result(timeout=.5)
        except (RuntimeError,concurrent.futures.TimeoutError):return None

    def bind(self,session):
        if type(session) is not str or not session or self.session_id is not None:return False
        self.session_id=session
        return self._call(lambda s:s.id==session) is True

    def snapshot(self):
        def facts(s):
            return {'idle':not s.turn_busy() and not s.pending and s.current is None,
                    'tasks':{t.id:s.describe_mcp(t) for t in s.tasks.list()}}
        return self._call(facts)

    def renew(self,new,current):
        old=self.brain.config
        if (new.provider,new.decider,new.stt,new.data_dir)!=(old.provider,old.decider,old.stt,old.data_dir):return False
        def renew(s):
            if s.cfg is not old or not _yes(current) or s.turn_busy() or s.pending or s.current is not None:return False
            s.idle();old.key_envs=dict(new.key_envs);old.base_urls=dict(new.base_urls);return True
        return self._call(renew) is True

    def partial(self,task_id,final_text,current):
        from freefall.server.dispatch import SessionBrain
        def apply(s):
            b=s.planning if s.current==task_id else None
            if not _yes(current) or type(b) is not SessionBrain or not getattr(b,'task',None):return False
            b.task_from_partial=True
            if final_text is not None:b.add_utterance(final_text)
            return True
        return self._call(apply) is True

    def frame_mapping(self):
        # Metadata of the actual original retained producer JPEG; no pixels
        # or invented raw-to-model resolution. The upstream ink event has
        # no frame id and is a presentation of the current original frame.
        def latest(s):
            f=s.ring.newest()
            if f is None or not f.meta.get('meta_received'):return None
            return {'width':f.width,'height':f.height,'display':f.meta.get('display'),'seq':f.seq}
        return self._call(latest)

    def instant(self,text):
        from freefall import instant
        def match(s):
            front=s.state.get('frontmost_app');app=s.target_app or (front if isinstance(front,str) else None)
            return instant.match(text,last_scroll=s.last_scroll,now=s.clock.now(),platform=s.platform,app=app) is not None
        return self._call(match) is True

    def close(self):self.brain.close()


class OriginalRustPortalCapability:
    def __init__(self,app,model,*,executable,sha256,owner_current,decider,confirm,on_event,remember_desktop):
        if (not Path(executable).is_absolute() or type(sha256) is not str or re.fullmatch(r'[0-9a-f]{64}',sha256) is None
                or not callable(owner_current) or not callable(confirm) or not callable(on_event)
                or type(remember_desktop) is not bool):raise ValueError('exact original application and native actor required')
        from .root_visual import _native_environment
        env=_native_environment()
        if env is None:raise ValueError('real Linux desktop environment unavailable')
        self.app,self.provider=app,OfficialFreefallProviderLink(model)
        self.executable,self.sha256=Path(executable),sha256
        self.owner_current,self.decider,self.confirm,self.on_event=owner_current,decider,confirm,on_event
        self.guard=QAPointerRelease(env[1]);self.identity=None
        self.restore=PortalRestoreProfile.create() if remember_desktop else None
        self.actor=self.hub=self.data=self.lease=self.active=None
        self.mode=None;self.geometry=None;self.source_serial=None
        self._lock=threading.RLock();self._running=threading.Lock();self._permission=False;self._closing=False;self._revoking=False
        self._asked_stop=False;self._pending_correction=None;self._correction='not_received';self._before_run=None
        self._setup={'stage':'idle','reason':'','protocol':1};self._result={}

    def uses_official(self):return True
    def uses_original_freefall(self):return True
    def uses_original_portal_only(self):return True
    def supports_observation_only(self):return True
    def supports_existing_focus_only(self):return False
    def product_consent_active(self):return False
    def recovery_available(self,recovery=None):return self.available()
    def app_launch_available(self):
        try:
            from .original_client_presentation import registered_open_available
            return registered_open_available() is True and self.available()
        except Exception:return False
    def available(self):
        # A real idle Portal withdrawal is independently observed via the
        # actor's final known closed receipt. It cannot leave a phantom lease.
        a=self.actor
        if a is not None and not a.alive() and self.active is None and self._running.acquire(blocking=False):
            try:
                if self.actor is a:self._discard(0)
            finally:self._running.release()
        try:return (not self._closing and not self._revoking and _yes(self.owner_current) and self.provider.available()
            and (self.guard.absent() if self.identity is None else self._permission and self.actor is not None and self.actor.alive() and self.guard.current(self.identity)))
        except Exception:return False
    def permission_state(self):
        a=self.actor
        yes=bool(self._permission and a is not None and a.alive() and self.identity is not None and self.guard.current(self.identity))
        return {'permission_active':yes,'operation_active':yes and self.active is not None,'stop_pending':not yes and self.identity is not None}
    def setup_diagnostic(self):
        # A previous unknown physical release is temporarily unavailable,
        # not an unconfigured original visual provider. Do not clear it.
        if self.actor is None and self.identity is None and self._setup['stage']=='idle' and not self.guard.absent():
            return {'stage':'idle','reason':'prior_native_release_unconfirmed','protocol':1}
        return dict(self._setup)
    def result_diagnostic(self):return dict(self._result)
    def _note(self,stage,reason=''):self._setup={'stage':stage,'reason':reason,'protocol':1}
    def _task_current(self,task,stop):
        return (not self._closing and not self._revoking and self.active is not None and self.active[0] is task
            and not stop.is_set() and _yes(self.owner_current) and delegation.current(self.app,task)
            and (self.identity is None or self.guard.current(self.identity)))
    def _physical_current(self,task,stop):
        a=self.actor
        return (self._task_current(task,stop) and self._permission and a is not None and a.alive()
            and self.identity is not None and self.guard.current(self.identity))
    def _wait(self,kind,task,stop):
        while self._task_current(task,stop):
            a=self.actor
            if a is None:break
            e=a.take()
            if e is not None:
                if e.get('kind')==kind:return e
                if kind=='opened' and set(e)=={'kind','reason'} and e['kind']=='open_failed':
                    reason=e['reason']
                    if type(reason) is str and reason in _OPEN_FAILURES:raise _OriginalOpenFailure(reason)
                    # Unknown detail is not authority. Keep reading the real
                    # closed receipt, including the prior actor protocol.
                if e.get('kind') in ('closed','actor_failed','disconnect_refused'):break
            elif not a.alive():break
        raise RuntimeError('original client unavailable')
    def _discard(self,timeout=10):
        a,h,d=self.actor,self.hub,self.data
        self._permission=False
        if a is not None:
            a.close()
            known=a.join(timeout)
            if known and self.identity is not None and self.guard.clear_owned(self.identity):self.identity=None
            # Preserve the exact native reader even when the process has
            # just exited and its close message is still in flight. A valid
            # receipt may also survive an unsuccessful marker unlink.
            # An actual negative or absent final receipt never clears it.
            if a._terminal_examined and not (known and self.identity is not None):self.actor=None
        self.hub=self.data=None;self.mode=None;self.geometry=None;self.source_serial=None
        try:
            if h is not None:h.close()
        finally:
            if d is not None:d.cleanup()

    def _start_actor(self,task,stop,progress):
        if self.actor is not None:
            if not self.actor.alive():self._discard()
            elif self._permission:return False
        if self.identity is not None or not self.guard.absent():raise RuntimeError('actual prior physical release unavailable')
        self.actor=_OriginalActor(self.executable,self.sha256)
        hello=self._wait('ready_for_open',task,stop)
        if hello!={'kind':'ready_for_open','actor':'original-freefall-client','protocol':1}:raise RuntimeError('wrong native actor')
        self.identity=self.guard.create()
        self._note('portal_confirmation');progress('os_consent')
        self.actor.send({'kind':'open','remember_dir':self.restore.wire_directory() if self.restore else None})
        opened=self._wait('opened',task,stop)
        if type(opened.get('restore')) is not str:raise RuntimeError('actual Portal result missing')
        self._permission=True
        return True

    def interrupt_task(self,app,task):
        with self._lock:
            if app is not self.app or self.active is None or self.active[0] is not task:return False
            if self._asked_stop:return True
            self._asked_stop=True
            try:
                if self.actor is not None:
                    if self._permission:self.actor.send({'kind':'stop_task'})
                    else:self.actor.close()
                return True
            except Exception:return False
    def correct_original_voice(self,app,task,text,origin):
        with self._lock:
            if (app is not self.app or type(origin) is not tuple or len(origin)!=2 or type(origin[0]) is not RootIntent
                    or type(origin[1]) is not RootProposal or origin[1].origin is not origin[0] or not origin[0].voice_partial
                    or origin[0].text!=task.goal or type(text) is not str or not text.strip()
                    or not delegation.is_original_portal_owner(app,task) or not delegation.current(app,task)):return False
            if self.active is None:
                if self._before_run is not None:return False
                self._before_run=(task,origin,text);self._correction='unconfirmed';return True
            if self.active[0] is not task or self.active[1]!=origin or self._pending_correction is not None:return False
            self._pending_correction=text;self._correction='unconfirmed';return True
    def original_voice_correction_status(self,task):return self._correction
    def matches_original_instant(self,app,task,text):
        return (app is self.app and self.active is not None and self.active[0] is task and self.hub is not None
                and delegation.current(app,task) and self.hub.instant(text))
    def enqueue_original_voice(self,app,task,text,origin,*,claim,current):
        with self._lock:
            if (app is not self.app or self.active is None or self.active[0] is not task or self.active[1]!=origin
                    or self._asked_stop or self.actor is None or self.hub is None or not self._permission or not _yes(current)
                    or type(text) is not str or not text.strip() or not _yes(claim)):return False
            try:self.actor.send({'kind':'text','text':text,'spoken':True});return True
            except Exception:return False
    def close(self):
        with self._lock:
            self._closing=True
            if self.actor is not None:self.actor.close()
        # Never wait on native teardown under the Host UI lock.
        threading.Thread(target=self._close_idle,name='kw-original-client-close',daemon=True).start()
    def _close_idle(self):
        with self._running:
            self._discard()
            if self.restore is not None and self.restore.revoked.is_set():self.restore.forget()
    def revoke_desktop_permission(self):
        with self._lock:
            self._revoking=True
            if self.restore is not None:self.restore.forget()
            if self.actor is not None:self.actor.close()
        def release():
            with self._running:
                self._discard()
                if self.restore is not None:self.restore.forget()
                self._revoking=False
        threading.Thread(target=release,name='kw-original-client-revoke',daemon=True).start()
    def join(self,timeout=17):
        end=time.monotonic()+timeout
        while self.actor is not None and time.monotonic()<end:
            if self._running.acquire(blocking=False):
                try:
                    if self.actor is not None and (self._closing or self._revoking or not self._permission or not self.actor.alive()):
                        self._discard(min(.2,max(0,end-time.monotonic())))
                finally:self._running.release()
            if self.actor is not None:time.sleep(.05)
        return self.actor is None and self.identity is None and self.guard.absent()

    def run(self,app,task,stop,*,progress,origin=None):
        if (app is not self.app or not delegation.is_original_portal_owner(app,task)
                or type(origin) is not tuple or len(origin)!=2 or type(origin[0]) is not RootIntent
                or type(origin[1]) is not RootProposal or origin[1].origin is not origin[0] or origin[1].kind!='visual'
                or origin[0].text!=task.goal or not self.available() or not self._running.acquire(blocking=False)):
            return DesktopVisualResult(task.task_id,task.revision,'awaiting_permissions',True,False,False,())
        with self._lock:
            self.active=(task,origin,stop);self._asked_stop=False;self._pending_correction=None;self._correction='not_received'
            if self._before_run is not None and self._before_run[0] is task and self._before_run[1]==origin:
                self._pending_correction=self._before_run[2];self._correction='unconfirmed'
            self._before_run=None
        status='input_outcome_unknown';summary='';model_done=False;sent=False;release=False;known=False;presentation=None;open_failure=None
        try:
            mode='guide' if origin[1].observe_only else 'drive'
            if self.actor is not None and self.mode is not None and self.mode!=mode:
                # The original Client mode is fixed to a Session. Its actual
                # idle disconnect/release retains the one real Portal grant.
                self.actor.send({'kind':'disconnect'})
                e=self._wait('disconnected',task,stop)
                if e.get('session')!=self.hub.session_id or e.get('input_known') is not True:raise RuntimeError('original release not established')
                self.hub.close();self.hub=None
                self.data.cleanup();self.data=None;self.mode=None
            first=self._start_actor(task,stop,progress)
            current=lambda:self._physical_current(task,stop)
            current.native_lifetime=current
            self.lease=self.provider.bind(app,task,origin,stop,current)
            if first or self.hub is None:
                self.data=tempfile.TemporaryDirectory(prefix='ff-original-rust-',dir=self.lease.root)
                config=self.lease.original_config(data_dir=self.data.name,decider=self.decider)
                self.hub=_OriginalHubPeer(config);url,token=self.hub.endpoint()
                self.actor.send({'kind':'connect','url':url,'owner_token':token,'provider':config.provider,'decider':config.decider,'stt':config.stt,'mode':mode})
                connected=self._wait('connected',task,stop)
                if (connected.get('provider'),connected.get('decider'),connected.get('stt'))!=(config.provider,config.decider,config.stt) or not self.hub.bind(connected.get('session')):
                    raise RuntimeError('original recipient not verified')
                self.mode=mode;self.geometry=connected.get('displays');self.source_serial=connected.get('source_serial')
            else:
                config=self.lease.original_config(data_dir=self.data.name,decider=self.decider)
                if not self.hub.renew(config,current):raise RuntimeError('original Session not idle')
            before=self.hub.snapshot()
            if type(before) is not dict or not before['idle']:raise RuntimeError('original Session not idle')
            prior=set(before['tasks']);tracked=set();settled=False;marked=False;partial_task=None;original_error=False;full_sent=False
            # The original recipient remains the actual signed official lease.
            leased=self.lease
            source_current=current
            current=lambda:source_current() and leased.current()
            from .original_client_presentation import OriginalClientPresentation
            presentation=OriginalClientPresentation(self.geometry,current,self.confirm,source_serial=self.source_serial,owner_confirm=lambda:delegation.confirm_native_session(app,task,final=True),frame_mapping=self.hub.frame_mapping)
            self._note('task_bound');progress('selected');progress('waiting_model')
            with self._lock:
                if self._asked_stop:raise RuntimeError('original task stopped before dispatch')
                final=self._pending_correction
                literal=final if final is not None and origin[0].voice_partial else origin[0].text
                self.actor.send({'kind':'text','text':literal,'spoken':task.source=='voice','partial':origin[0].voice_partial and final is None})
                sent=True
                if final is not None:full_sent=True;marked=True
            while current():
                a=self.actor
                e=a.take()
                if e is None:
                    if not a.alive():break
                else:
                    kind=e.get('kind')
                    if kind in ('closed','actor_failed'):break
                    if kind=='settled':
                        if e.get('session')!=self.hub.session_id or e.get('input_known') is not True:break
                        settled=True
                    elif kind=='confirm_request':
                        approved=presentation.confirm_request(e)
                        if current():a.send({'kind':'confirm_reply','id':e['id'],'approved':approved is True})
                    elif kind=='open_request':
                        outcome=presentation.open_request(e)
                        if outcome not in ('submitted','not_sent','unknown'):outcome='unknown'
                        if current():a.send({'kind':'open_reply','id':e['id'],'state':outcome})
                    elif kind=='original_event':
                        event=e.get('event')
                        if type(event) is not dict or event.get('session')!=self.hub.session_id or type(event.get('data')) is not dict:raise RuntimeError('wrong original event')
                        t=event['type'];p=event['data']
                        if t=='task.updated' and type(p.get('task_id')) in (int,str) and p['task_id'] not in prior:
                            tracked.add(p['task_id'])
                            if partial_task is None and p.get('origin')=='user':
                                partial_task=p['task_id']
                                if full_sent:self._correction='original_applied'
                        if t in ('say','say.partial'):
                            self.on_event(app,task,event,current)
                            if t=='say' and type(p.get('text')) is str:summary=p['text']
                        elif t=='ink.draw':presentation.ink_event(event)
                        elif t=='error':original_error=True
                if partial_task is not None and origin[0].voice_partial:
                    with self._lock:final=self._pending_correction
                    if not marked:marked=self.hub.partial(partial_task,None,current)
                    if final is not None and marked and self._correction!='original_applied' and self.hub.partial(partial_task,final,current):self._correction='original_applied'
                if settled:
                    facts=self.hub.snapshot()
                    if type(facts) is dict and facts['idle']:
                        rows=[v for k,v in facts['tasks'].items() if k not in prior and v.get('origin')=='user']
                        if self._asked_stop:
                            release=known=True;status='interrupted';break
                        if original_error and not rows:
                            release=known=True;status='input_outcome_unknown';break
                        if rows and all(v.get('outcome') in ('completed','needs_input','stopped') for v in rows):
                            release=known=True
                            if any(v.get('outcome')=='needs_input' for v in rows):status='needs_user'
                            elif all(v.get('outcome')=='completed' for v in rows):status='observed';model_done=True
                            else:status='interrupted'
                            break
        except _OriginalOpenFailure as exc:
            open_failure=exc.reason
            self._note('portal_confirmation',open_failure)
        except Exception:
            self._note('runtime_failed','original_client_unconfirmed')
        finally:
            if not release and self.actor is not None:self.actor.close()
            if presentation is not None:
                try:presentation.close()
                except Exception:pass
            if self.lease is not None:self.lease.close();self.lease=None
            if not release:
                self._discard()
                known=self.identity is None
                release=known
                if not sent and known:
                    status='awaiting_permissions'
                    # A reason alone cannot retire the physical marker or
                    # report known termination; only the actual closed flags
                    # and exact owned marker cleanup above establish it.
                    if open_failure is not None:
                        summary=_OPEN_SUMMARIES.get(open_failure,'系统共享未能开启，本次没有操作电脑。')
            self.active=None;self._running.release()
        retained=release and self.permission_state()['permission_active']
        self._result={'terminal':status}
        admission='' if sent else 'consent_cancelled' if known and open_failure in ('picker_cancelled','picker_stopped') else 'portal_unconfirmed'
        return DesktopVisualResult(task.task_id,task.revision,status,release,retained,not known,(),
            model_done=model_done,summary=summary,admission_reason=admission)
