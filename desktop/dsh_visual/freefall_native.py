"""One local, private inherited-pipe Freefall Drive worker, no second assistant.

The caller is the actual RootOwner task. Only a previously user-authorized
native factory may Open, and the OS still shows the combined desktop picker.
Raw frames never appear in logs, files, model calls, or public channels here.
"""
from __future__ import annotations

from contextlib import ExitStack
from dataclasses import dataclass
import hashlib
import json
import math
import os
from pathlib import Path
import re
import select
import stat
import subprocess
import threading
import time


class NativeUnavailable(RuntimeError):
    pass


class NativeRetired(NativeUnavailable):
    pass


class NativeObservationUnavailable(NativeUnavailable):
    # An exact terminal response on the original observation request.
    # Distinct from a pipe timeout, partial frame or foreign response.
    pass


@dataclass(frozen=True, repr=False)
class NativeFrame:
    serial: int
    ordinal: int
    pts_ns: int
    geometry: tuple[float, float, float, float]
    width: int
    height: int
    rgb: bytes


@dataclass(frozen=True)
class NativeEffect:
    state: str  # not_sent, submitted, unknown
    after_pts_ns: int = 0
    reason: str = ''  # fixed local diagnosis only
    review_pts_ns: int = 0  # last actual reviewed source frame; never a dispatch


@dataclass(frozen=True,repr=False)
class NativeReviewScope:
    # Private trusted local callback, bound to the actual reviewed frame.
    serial:int
    ordinal:int
    pts_ns:int
    regions:tuple
    confirm:object


@dataclass(frozen=True)
class NativeRelease:
    opened: bool
    input_known: bool
    stream_joined: bool
    portal_closed: bool

    @property
    def known(self):
        return self.input_known and self.stream_joined and self.portal_closed



class NativeFreefallWorker:
    """One exact built native binary, owned by the root, with inherited pipes.

    No public socket or arbitrary argv. The file descriptor is pinned while
    hashing and spawning. Device permission is not requested in __init__.
    A separate local stop caller may send Stop even during model/pipe waits.
    """
    _MAX_CONTROL = 64 * 1024
    _MAX_PIXELS = 16_000_000

    def __init__(self, executable, sha256, *, loader_path=None, restore_profile=None):
        path = Path(executable)
        if not path.is_absolute() or not re.fullmatch(r'[0-9a-f]{64}', sha256):
            raise NativeUnavailable('native executable not pinned')
        from .portal_restore_profile import PortalRestoreProfile
        if restore_profile is not None and type(restore_profile) is not PortalRestoreProfile:
            raise NativeUnavailable('untrusted desktop restore profile')
        self._restore_profile=restore_profile
        self.restore_state='disabled'
        self._process = None
        self._wire_lock = threading.Lock()
        self._stopped = threading.Event()
        self._buffer = bytearray()
        self._id = 0
        self._task = None
        self._opened = False
        self._release = None
        self._serial = None
        self._geometry = None
        self._last_frame = None
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        try:
            st = os.fstat(fd)
            if (not stat.S_ISREG(st.st_mode) or st.st_uid not in (0, os.getuid()) or st.st_mode & 0o022
                    or not st.st_mode & 0o111):
                raise NativeUnavailable('untrusted native executable')
            with os.fdopen(os.dup(fd), 'rb') as file:
                actual = hashlib.file_digest(file, 'sha256').hexdigest()
            if actual != sha256:
                raise NativeUnavailable('native binary integrity mismatch')
            env = {k: os.environ[k] for k in ('HOME', 'PATH', 'LANG', 'XDG_RUNTIME_DIR',
                    'XDG_SESSION_TYPE', 'WAYLAND_DISPLAY', 'DBUS_SESSION_BUS_ADDRESS') if k in os.environ}
            # Only a trusted packaged loader path is optional; never inherit
            # arbitrary provider secrets / DSH bridge credentials / LD_PRELOAD.
            if loader_path is not None:
                env['LD_LIBRARY_PATH'] = str(loader_path)
            self._process = subprocess.Popen([f'/proc/self/fd/{fd}', '--stdio'], stdin=subprocess.PIPE,
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, close_fds=True, pass_fds=(fd,),
                env=env, bufsize=0, start_new_session=True)
        finally:
            os.close(fd)
        try:
            hello=self._message(4)
            if (type(hello) is not dict or type(hello.get('protocol')) is not int
                    or hello not in ({'kind':'ready_for_open','protocol':1},{'kind':'ready_for_open','protocol':2})):
                raise NativeUnavailable('native handshake unavailable')
            self._protocol=hello['protocol']
        except BaseException:
            self.close()
            raise

    def supports_target_review(self):return self._protocol==2

    @staticmethod
    def _valid_review_scope(scope,frame):
        return (type(scope) is NativeReviewScope and callable(scope.confirm)
            and (scope.serial,scope.ordinal,scope.pts_ns)==(frame.serial,frame.ordinal,frame.pts_ns)
            and type(scope.regions) is tuple and 1<=len(scope.regions)<=2
            and all(type(r) is tuple and len(r)==4 and all(type(v) is int for v in r)
                    and 0<=r[0]<r[2]<=frame.width and 0<=r[1]<r[3]<=frame.height for r in scope.regions))

    def _send(self, message):
        data = json.dumps(message, separators=(',', ':'), ensure_ascii=True, allow_nan=False).encode() + b'\n'
        if len(data) > self._MAX_CONTROL:
            raise NativeUnavailable('native message too large')
        with self._wire_lock:
            if self._process is None or self._process.poll() is not None or self._process.stdin.closed:
                raise NativeRetired('native worker ended')
            if self._stopped.is_set() and message.get('kind') != 'stop':
                raise NativeRetired('native permission withdrawn')
            fd = self._process.stdin.fileno()
            while data:
                n = os.write(fd, data)
                if n <= 0:
                    raise NativeRetired('native channel ended')
                data = data[n:]

    def _ready(self, deadline):
        fd = self._process.stdout.fileno()
        remaining = deadline - time.monotonic()
        if remaining <= 0 or not select.select([fd], [], [], remaining)[0]:
            raise NativeUnavailable('native observation/response unavailable')
        data = os.read(fd, 65536)
        if not data:
            raise NativeRetired('native channel ended')
        self._buffer.extend(data)

    def _line(self, deadline):
        while b'\n' not in self._buffer:
            if len(self._buffer) >= self._MAX_CONTROL:
                raise NativeUnavailable('native protocol line invalid')
            self._ready(deadline)
        n = self._buffer.index(b'\n')
        if n > self._MAX_CONTROL:
            raise NativeUnavailable('native protocol line invalid')
        raw = bytes(self._buffer[:n]); del self._buffer[:n+1]
        try:
            value = json.loads(raw)
        except (ValueError, UnicodeError):
            raise NativeUnavailable('native protocol invalid') from None
        if type(value) is not dict:
            raise NativeUnavailable('native protocol invalid')
        return value

    def _bytes(self, size, deadline):
        while len(self._buffer) < size:
            self._ready(deadline)
        data = bytes(self._buffer[:size]); del self._buffer[:size]
        return data

    def _message(self, timeout=8):
        msg = self._line(time.monotonic()+timeout)
        if msg.get('kind') == 'closed':
            if set(msg) != {'kind','opened','input_known','stream_joined','portal_closed'} or any(type(msg[k]) is not bool for k in ('opened','input_known','stream_joined','portal_closed')):
                raise NativeUnavailable('native release unverified')
            self._release = NativeRelease(*(msg[k] for k in ('opened','input_known','stream_joined','portal_closed')))
            self._stopped.set()
            raise NativeRetired('native permission ended')
        return msg

    def _request(self, kind, *, task=False, **fields):
        self._id += 1
        req = {'kind':kind,'id':self._id,**fields}
        if task:
            if self._task is None: raise NativeUnavailable('no bound root task')
            req.update(task=self._task[0], revision=self._task[1])
        self._send(req)
        return self._id

    def _matches(self, msg, ident, *, task):
        return type(msg.get('id')) is int and msg['id']==ident and (not task or (msg.get('task'),msg.get('revision'))==self._task and type(msg.get('revision')) is int)

    def open_authorized(self):
        """Only the root's previously accepted native permission setup calls this."""
        if self._opened or self._stopped.is_set(): raise NativeUnavailable('desktop grant unavailable')
        directory=self._restore_profile.wire_directory() if self._restore_profile is not None else None
        if self._restore_profile is not None and directory is None:raise NativeRetired('desktop permission withdrawn')
        arguments={'remember_dir':directory} if directory is not None else {}
        ident = self._request('open',**arguments)
        # Existing official Freefall's combined compositor-picker deadline.
        msg = self._message(145)
        from .portal_restore_profile import _STATES
        expected={'kind','id','restore'} if directory is not None else {'kind','id'}
        if (not self._matches(msg,ident,task=False) or set(msg)!=expected or msg.get('kind')!='opened'
                or (directory is not None and msg.get('restore') not in _STATES)):
            raise NativeUnavailable('system desktop permission was not obtained')
        self.restore_state=msg.get('restore','disabled')
        if self._restore_profile is not None and not self._restore_profile.current():
            self._restore_profile.forget();self.request_stop()
            raise NativeRetired('desktop permission withdrawn')
        self._opened = True

    def forget_restore(self):
        self.request_stop()
        return self._restore_profile is None or self._restore_profile.forget()

    def bind(self, task):
        if not self._opened or self._task is not None or not re.fullmatch(r'[0-9a-f]{32}',task.task_id) or type(task.revision) is not int or task.revision<=0:
            raise NativeUnavailable('root task not bound')
        self._task = (task.task_id, task.revision)
        ident = self._request('bind',task=True)
        msg = self._message()
        if not self._matches(msg,ident,task=True) or msg.get('kind')!='bound': raise NativeUnavailable('root task admission not confirmed')

    def unbind(self):
        ident = self._request('unbind',task=True)
        msg = self._message()
        if not self._matches(msg,ident,task=True) or msg.get('kind')!='unbound': raise NativeUnavailable('root task retirement unconfirmed')
        self._task = None
        self._last_frame = None  # no historic image retained in Python

    def _frame(self,msg,ident,kind,*,previous=None):
        keys={'kind','id','task','revision','serial','pts_ns','ordinal','width','height','geometry','bytes'}
        if set(msg)!=keys or msg['kind']!=kind or not self._matches(msg,ident,task=True): raise NativeUnavailable('foreign observation')
        if any(type(msg[k]) is not int or msg[k]<=0 for k in ('serial','pts_ns','ordinal','width','height','bytes')) or msg['pts_ns']>time.monotonic_ns(): raise NativeUnavailable('unproven desktop producer timestamp')
        w,h=msg['width'],msg['height']; g=msg['geometry']
        if (w*h>self._MAX_PIXELS or msg['bytes']!=w*h*3 or type(g) is not list or len(g)!=4
                or any(type(x) not in (float,int) or not math.isfinite(x) for x in g) or min(g[2:])<=0): raise NativeUnavailable('invalid native geometry')
        if (self._serial is not None and self._serial!=msg['serial'] or self._geometry is not None and self._geometry!=tuple(g)):
            raise NativeUnavailable('native desktop source changed')
        if previous is not None and (msg['pts_ns']<previous.pts_ns or msg['ordinal']<previous.ordinal): raise NativeUnavailable('old native frame')
        data=self._bytes(msg['bytes'],time.monotonic()+5)
        self._serial,self._geometry=msg['serial'],tuple(g)
        return NativeFrame(msg['serial'],msg['ordinal'],msg['pts_ns'],tuple(g),w,h,data)

    def observe(self, after_min_pts_ns):
        if type(after_min_pts_ns) is not int or after_min_pts_ns<0 or after_min_pts_ns>time.monotonic_ns(): raise NativeUnavailable('invalid local observation barrier')
        ident=self._request('observe',task=True,after_min_pts_ns=after_min_pts_ns)
        msg=self._message(8)
        if (self._matches(msg,ident,task=True) and msg.get('kind')=='observation_unavailable'
                and set(msg)=={'kind','id','task','revision'}):
            raise NativeObservationUnavailable('no new compositor frame')
        frame=self._frame(msg,ident,'observation',previous=self._last_frame)
        if frame.pts_ns<=after_min_pts_ns or self._last_frame is not None and frame.ordinal<=self._last_frame.ordinal: raise NativeUnavailable('cached frame refused')
        self._last_frame=frame
        return frame

    def action_original_portal(self,frame,command,*,review,current,owner_confirm):
        """Original Portal current transport only: real native owner, crop,
        native receipt and Stop, with no action-journal/SQLite adapter.
        """
        if self._protocol!=2 or not callable(owner_confirm):return NativeEffect('not_sent',reason='native_proposal_invalid')
        return self._action(frame,command,review=review,current=current,owner_confirm=owner_confirm)

    def action(self,frame,command,*,review,current,effect_gate):
        return self._action(frame,command,review=review,current=current,effect_gate=effect_gate)

    def _action(self,frame,command,*,review,current,effect_gate=None,owner_confirm=None):
        """Root's real current-frame gate AND actual native effect receipt.

        Native subprocess requests the write gate only after re-reading the
        actual frame. Original SQLite transaction is held only across the
        actual native submission, never perception, model or user consent.
        Only the legacy lane uses that transaction; original Portal uses the
        current in-memory actual owner and the native effect ACK directly.
        """
        original=owner_confirm is not None
        if (original and (effect_gate is not None or self._protocol!=2 or not callable(owner_confirm))
                or not original and effect_gate is None):return NativeEffect('not_sent',reason='native_proposal_invalid')
        if frame is not self._last_frame or type(command) is not str or not command:
            return NativeEffect('not_sent',reason='native_proposal_invalid')
        if not current():return NativeEffect('not_sent',reason='owner_changed')
        ident=self._request('act',task=True,pts_ns=frame.pts_ns,ordinal=frame.ordinal,command=command)
        approved=None;approved_scope=None;finish=None;holding=None if original else ExitStack();state=None;write_sent=False
        review_pts=0;reason='native_before_review'
        try:
            while True:
                msg=self._message(20)
                if not self._matches(msg,ident,task=True): raise NativeUnavailable('foreign action response')
                kind=msg.get('kind')
                if kind=='review' and approved is None and not write_sent:
                    reason='review_frame_unavailable'
                    candidate=self._frame(msg,ident,'review',previous=frame)
                    review_pts=candidate.pts_ns
                    reason='owner_changed'
                    allow=False
                    if current():
                        reason='local_review_denied'
                        try:
                            result=review(frame,candidate,command)
                            if self._protocol==2 and self._valid_review_scope(result,candidate):
                                approved_scope=result;allow=True
                            else:allow=not original and result is True
                        except Exception:reason='local_review_failed'
                        if allow and not current():allow=False;reason='owner_changed'
                    if allow:reason='native_before_write_gate'
                    approved=(candidate.pts_ns,candidate.ordinal) if allow else False
                    reply={'kind':'review','id':ident,'task':self._task[0],'revision':self._task[1],'pts_ns':candidate.pts_ns,'ordinal':candidate.ordinal,'allow':bool(allow)}
                    if self._protocol==2:reply['regions']=approved_scope.regions if allow and approved_scope is not None else ()
                    self._send(reply)
                elif kind=='write_gate' and not write_sent and type(approved) is tuple:
                    latest=(msg.get('pts_ns'),msg.get('ordinal'))
                    if self._protocol==2:
                        # Actual reviewed → latest candidate is checked for
                        # exact target equality in the pinned native worker.
                        # No changed frame without the original owner binding.
                        if ((msg.get('review_pts_ns'),msg.get('review_ordinal'))!=approved
                            or any(type(v) is not int for v in latest)
                            or latest[0]<approved[0] or latest[1]<approved[1]
                            or (latest!=approved and (approved_scope is None or latest[0]<=approved[0] or latest[1]<=approved[1]))
                            or latest[0]>time.monotonic_ns()):
                            raise NativeUnavailable('native target review identity invalid')
                    elif latest!=approved:raise NativeUnavailable('native write gate frame mismatch')
                    allow=False;reason='owner_changed';proof_ns=0;owner_deadline=0
                    if original and current():
                        # Actual native review witness, followed by the real
                        # local owner confirmation. This is the existing
                        # final owner aperture, not a task or model budget.
                        reason='native_before_write_gate'
                        try:
                            proof_ns=approved_scope.confirm(latest[0]) if approved_scope is not None else 0
                            if type(proof_ns) is int and latest[0]<=proof_ns<=time.monotonic_ns() and current():
                                reason='owner_ack_denied';owner_deadline=time.monotonic_ns()+20_000_000
                                allow=owner_confirm() is True and current() and time.monotonic_ns()<owner_deadline
                        except Exception:allow=False
                    elif not original and current():
                        reason='receipt_reserve_denied'
                        try:
                            finish=effect_gate.reserve()
                            if callable(finish):
                                # Actual current protection sample after reserve,
                                # BEFORE the short SQLite write transaction.
                                # A false/late proof is a known negative.
                                if self._protocol==2:
                                    reason='native_before_write_gate'
                                    proof_ns=approved_scope.confirm(latest[0]) if approved_scope is not None else approved[0]
                                    if type(proof_ns) is not int or not latest[0]<=proof_ns<=time.monotonic_ns():
                                        proof_ns=0
                                if self._protocol==1 or proof_ns:
                                    reason='receipt_gate_denied'
                                    if holding.enter_context(effect_gate()) is True and current():
                                        reason='owner_ack_denied';allow=finish.owner_confirm() is True
                                        if allow and self._protocol==2:
                                            # Preserve, never extend, the original live owner aperture.
                                            owner_deadline=finish.owner_deadline_ns()
                                            allow=type(owner_deadline) is int and time.monotonic_ns()<owner_deadline
                        except Exception: allow=False
                    if not allow:
                        if holding is not None:holding.close()
                        if callable(finish):
                            commit,finish=finish,None;commit('not_sent')
                    # Mark this before the actual pipe write: an interrupted
                    # pipe write after durable intent is never a known refusal.
                    write_sent=bool(allow)
                    if allow:reason='native_before_write'
                    reply={'kind':'write_gate','id':ident,'task':self._task[0],'revision':self._task[1],'pts_ns':msg['pts_ns'],'ordinal':msg['ordinal'],'allow':bool(allow)}
                    if self._protocol==2:reply.update(policy_sampled_ns=proof_ns if allow else 0,owner_deadline_ns=owner_deadline if allow else 0)
                    self._send(reply)
                elif kind=='progress' and write_sent and state is None:
                    continue  # native write is live; no total action time cap
                elif kind=='effect' and state is None and write_sent and (original or callable(finish)) and msg.get('state') in ('submitted','not_sent','unknown'):
                    state=msg['state']
                    if not original:holding.close();commit,finish=finish,None;commit(state)
                elif kind=='submitted' and state=='submitted' and type(msg.get('after_pts_ns')) is int and frame.pts_ns<msg['after_pts_ns']<=time.monotonic_ns():
                    self._last_frame=None;return NativeEffect('submitted',msg['after_pts_ns'])
                elif kind=='action_not_confirmed':
                    if write_sent and state!='not_sent':return NativeEffect('unknown',reason='native_effect_unknown')
                    # A positive local review but no native write-gate request
                    # is a proven *pre-write* refusal, not proof of its Rust
                    # internal cause (e.g. frame advanced or session changed).
                    return NativeEffect('not_sent',reason=reason,review_pts_ns=review_pts)
                else: raise NativeUnavailable('native action protocol invalid')
        except Exception:
            # After the actual native grant crossed the pipe, missing/foreign
            # acknowledgement is unknown, never a known refusal or retry.
            # In the legacy lane a failed durable commit is also unknown.
            return NativeEffect('unknown' if write_sent else 'not_sent',reason='native_channel_failed',review_pts_ns=review_pts)
        finally:
            if holding is not None:holding.close()
            if callable(finish):
                try:finish('unknown' if write_sent else 'not_sent')
                except Exception:pass  # durable intent remains, never replay
            self._last_frame=None

    def alive(self):
        return self._process is not None and self._process.poll() is None and not self._stopped.is_set()

    def request_stop(self):
        if self._stopped.is_set():return
        self._stopped.set()
        try:self._send({'kind':'stop'})
        except (OSError,NativeUnavailable):pass

    def close(self):
        self.request_stop()
        proc=self._process
        if proc is None:return NativeRelease(False,False,False,False)
        try:
            if self._release is None:
                deadline=time.monotonic()+13
                while self._release is None and time.monotonic()<deadline:
                    try:
                        msg=self._message(max(.01,deadline-time.monotonic()))
                        if msg.get('kind') in ('observation','review'):
                            size=msg.get('bytes')
                            if type(size) is not int or not 0<size<=self._MAX_PIXELS*3:break
                            self._bytes(size,deadline)  # discard, never publish a late frame
                    except NativeRetired:break
                    except (OSError,NativeUnavailable):break
            if proc.poll() is None:
                try:proc.wait(timeout=3)
                except subprocess.TimeoutExpired:proc.terminate();proc.wait(timeout=3)
        except (OSError,subprocess.TimeoutExpired):
            try:proc.kill();proc.wait(timeout=2)
            except (OSError,subprocess.TimeoutExpired):pass
        finally:
            proc.stdin.close();proc.stdout.close();self._process=None;self._last_frame=None
        result=self._release if self._release is not None and proc.returncode==0 else NativeRelease(self._opened,False,False,False)
        if self._restore_profile is not None and (self._restore_profile.revoked.is_set() or not result.known):
            self._restore_profile.forget(revoke=self._restore_profile.revoked.is_set())
        return result
