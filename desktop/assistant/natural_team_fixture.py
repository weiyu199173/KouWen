"""Owned fake-only two-revision receiver capabilities; never a real grant.

Two exact private revisions of one root. Each reserves at most ten model
streams for Team or two for scope-request only. Team separately reserves one
child and one ledger task before starting a worker. The two
independent owned loopback receivers consume actual request permits without
refund; SDK admission is a second independent gate. No user-facing entry.
"""
from dataclasses import dataclass, field
from http.server import ThreadingHTTPServer
import re
import socket
from threading import Lock,local
import time


def _owned(server,sock,port):
    # Server object alone or a recycled numeric port is not an owned endpoint.
    # Only inspect the supplied object's socket, not other listening services.
    try:
        return (type(server) is ThreadingHTTPServer and server.socket is sock
                and sock.family==socket.AF_INET and sock.fileno()>=0
                and type(port) is int and 0<port<65536
                and server.server_address==('127.0.0.1',port)
                and sock.getsockname()==('127.0.0.1',port)
                and sock.getsockopt(socket.SOL_SOCKET,socket.SO_ACCEPTCONN)==1)
    except (OSError,AttributeError,ValueError,TypeError):
        return False


@dataclass(eq=False,slots=True)
class _Grant:
    scope:tuple
    current:object=field(repr=False)
    receiver:object=field(repr=False)
    sock:object=field(repr=False)
    port:int
    admitted:bool=False
    retired:bool=False
    attempts:int=0


class _OwnedTwoRevisionFixture:
    _stream_budget=0
    def __init__(self,receivers,*,deadline):
        if (type(receivers) is not tuple or len(receivers)!=2
                or type(deadline) not in (float,int) or not 0<deadline-time.monotonic()<=180):
            raise ValueError('exact owned two-revision fake fixture required')
        slots=[]
        for receiver in receivers:
            if type(receiver) is not ThreadingHTTPServer:
                raise ValueError('exact owned receiver required')
            try:sock,port=receiver.socket,receiver.server_address[1]
            except (AttributeError,IndexError,TypeError):raise ValueError('owned receiver unavailable') from None
            if not _owned(receiver,sock,port):
                raise ValueError('owned listening loopback receiver required')
            slots.append((receiver,sock,port))
        if slots[0][2]==slots[1][2] or slots[0][1] is slots[1][1] or slots[0][0] is slots[1][0]:
            raise ValueError('two different owned receivers required')
        self._slots=tuple(slots);self._deadline=deadline
        self._lock=Lock();self._local=local();self._grants=[];self._active=None;self._closed=False

    def _current_locked(self,t,admitted=True):
        return (not self._closed and type(t) is _Grant and self._active is t and not t.retired
                and time.monotonic()<self._deadline and _owned(t.receiver,t.sock,t.port)
                and (not admitted or t.admitted))

    def _current(self,t,admitted=True):
        with self._lock:
            if not self._current_locked(t,admitted):return False
        try:live=t.current() is True
        except Exception:live=False
        with self._lock:return live and self._current_locked(t,admitted)

    def bind(self,scope,request_id,turn,current):
        if (type(scope) is not tuple or len(scope)!=2 or type(scope[0]) is not str
                or not re.fullmatch(r'[0-9a-f]{32}',scope[0]) or type(scope[1]) is not int or not 1<=scope[1]<2**53
                or type(turn) is not int or not 1<=turn<2**53 or type(request_id) is not str
                or not re.fullmatch(r'[0-9a-f]{24}',request_id) or not callable(current) or current() is not True):
            raise ValueError('exact current private fake voice scope required')
        with self._lock:
            previous=self._active
            if (self._closed or time.monotonic()>=self._deadline or len(self._grants)>=2
                    or previous is None and scope[1]!=1
                    or previous is not None and (not previous.retired or scope[0]!=previous.scope[0]
                        or scope[1]!=previous.scope[1]+1 or turn<=previous.scope[2]
                        or request_id==previous.scope[3])):
                raise ValueError('outside this one-root bounded fake fixture')
            receiver,sock,port=self._slots[len(self._grants)]
            if not _owned(receiver,sock,port):raise ValueError('owned receiver retired')
            t=_Grant((*scope,turn,request_id),current,receiver,sock,port)
            self._grants.append(t);self._active=t;self._local.ticket=t
            return t

    def _launch_config_after_current_check(self):
        # Called inside the original gateway spawn lock, after its external
        # currentness recheck OUTSIDE that lock. No callback under the gate.
        t=getattr(self._local,'ticket',None)
        with self._lock:
            if t is None or not self._current_locked(t,False):raise ValueError('retired fake grant')
            return dict(fixturePort=t.port,streamBudget=self._stream_budget)

    def launch_config(self):
        t=getattr(self._local,'ticket',None)
        if t is None or not self._current(t,False):raise ValueError('retired fake grant')
        return self._launch_config_after_current_check()

    def admit(self,t):
        if not self._current(t,False):return False
        with self._lock:
            if not self._current_locked(t,False) or t.admitted:return False
            t.admitted=True;return True

    def attempt(self,receiver):
        """Called by the actual owned endpoint, BEFORE synthetic response.

        The one local request may already have arrived. If the scope changes
        after reservation, reject the response but don't refund the permit.
        """
        with self._lock:
            t=self._active
            if t is None or receiver is not t.receiver or not self._current_locked(t):return False
        if not self._current(t):return False
        with self._lock:
            if receiver is not t.receiver or not self._current_locked(t) or t.attempts>=self._stream_budget:return False
            t.attempts+=1
        return self._current(t)

    def revoke(self,scope=None,*,request_id=None):
        with self._lock:
            t=self._active
            if (t is not None and (scope is None or t.scope[:2]==scope)
                    and (request_id is None or request_id==t.scope[3])):t.retired=True

    def finish(self,t):
        with self._lock:
            if type(t) is _Grant and any(t is prior for prior in self._grants):t.retired=True
        if getattr(self._local,'ticket',None) is t:self._local.ticket=None

    def close(self):
        with self._lock:
            self._closed=True
            if self._active is not None:self._active.retired=True

    def has_turn_budget(self):
        with self._lock:return not self._closed and time.monotonic()<self._deadline and len(self._grants)<2

    def _report_locked(self):
        return {'boundTurns':len(self._grants),'reservedStreams':self._stream_budget*len(self._grants),
                'received':sum(t.attempts for t in self._grants)}


class NaturalTeamFixtureAccess(_OwnedTwoRevisionFixture):
    _stream_budget=10

    def report(self):
        with self._lock:
            return {**self._report_locked(),'reservedChildren':len(self._grants),'reservedTasks':len(self._grants)}


class NaturalScopeRequestFixtureAccess(_OwnedTwoRevisionFixture):
    """Separate metadata-only fixture. No Team child/task or device capability."""
    _stream_budget=2

    def report(self):
        with self._lock:return self._report_locked()
