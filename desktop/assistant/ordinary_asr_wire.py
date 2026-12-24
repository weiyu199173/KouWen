"""Actual private loopback TLS for the ordinary DeepSeek ASR wire contract.

No real hostname, credential, external DNS target, proxy, redirect, or
provider configuration exists in this module. A verified owned test service
observes the exact official path and canonical multipart file. This still
cannot qualify actual audio for external transfer. One socket per attempted
request; no retries, no automatic reconnect or fallback.
"""
from http.client import HTTPSConnection
from http.server import ThreadingHTTPServer
import math
import socket
import ssl
from threading import Event,Lock,Thread,Timer
import time

from .ordinary_asr import (
    FixtureRequest,FixtureResponse,PATH,MAX_BODY,MAX_RESPONSE,FRAME_BYTES,
    MAX_SEGMENT_FRAMES,MAX_ATTEMPTS,MAX_SECONDS,_PREFIX,_SUFFIX,_request,
)

_SOCKET_LIMIT=3.0
_CURRENT_POLL=.05
_SENTINEL=b"offline-fixture-asr"

def _yes(callback):
    try:return callback() is True
    except Exception:return False

def _verified(context):
    return (type(context) is ssl.SSLContext and context.check_hostname is True
            and context.verify_mode==ssl.CERT_REQUIRED)

def _canonical(request,max_frames=MAX_SEGMENT_FRAMES):
    if type(max_frames) is not int or not 1<=max_frames<=666:return False
    max_body=max_frames*FRAME_BYTES+44+len(_PREFIX)+len(_SUFFIX)
    if (type(request) is not FixtureRequest or request.method!="POST" or request.path!=PATH
            or type(request.body) is not bytes or not 0<len(request.body)<=max_body
            or not request.body.startswith(_PREFIX) or not request.body.endswith(_SUFFIX)):
        return False
    pcm=request.body[len(_PREFIX)+44:-len(_SUFFIX)]
    if not 0<len(pcm)<=max_frames*FRAME_BYTES or len(pcm)%FRAME_BYTES:return False
    try:return request==_request(pcm)
    except ValueError:return False


class LoopbackAsrHTTP:
    """Exact owned 127.0.0.1 TLS fixture. A port is not production authority.

    Caller must supply a context verifying the actual loopback certificate.
    The only accepted authorization header is the fixed synthetic fixture
    sentinel from the canonical builder. No actual API key option.
    """
    def __init__(self,server,context,*,fixture_only=False):
        if fixture_only is not True or not isinstance(server,ThreadingHTTPServer) or not _verified(context):
            raise ValueError("verified owned loopback ASR fixture only")
        # An arbitrary local port/string is not ownership. The original
        # privately constructed listening TLS socket and its actual address
        # must remain the same before connect/send.
        self._server,self._listener=server,server.socket
        addr=server.server_address
        if (type(addr) is not tuple or len(addr)!=2 or addr[0]!="127.0.0.1"
                or type(addr[1]) is not int or not 1<=addr[1]<=65535):
            raise ValueError("exact IPv4 loopback listener required")
        self._port,self._context=addr[1],context
        if not self._listener_current():raise ValueError("live owned TLS listener required")
        self._init_wire()

    def _init_wire(self):
        self._owner=None;self._lock=Lock()
        self._opened=False;self._closed=False;self._connection=None;self._socket=None
        self._connections=self._posts=0;self._watchers=0;self._release_unknown=False
        self._pre_send_denials=0

    def _request_frame_limit(self):
        # The ordinary private fixture remains at the original short cap.
        # Only the separate exact official approval may select its long cap.
        return MAX_SEGMENT_FRAMES

    def _connection_for(self,deadline):
        if not _verified(self._context):raise ValueError("owned TLS context changed")
        return HTTPSConnection("127.0.0.1",self._port,timeout=self._timeout(deadline),context=self._context)

    def _request_headers(self,request):
        headers=dict(request.headers)
        headers.update({"Accept":"application/json","Accept-Encoding":"identity","Connection":"close"})
        return headers

    def _response_safe(self,data):
        return _SENTINEL not in data

    def _listener_current(self):
        try:return (self._server.socket is self._listener and isinstance(self._listener,ssl.SSLSocket)
                    and self._listener.fileno()>=0
                    and self._listener.getsockname()==self._server.server_address==("127.0.0.1",self._port)
                    and self._listener.getsockopt(socket.SOL_SOCKET,socket.SO_ACCEPTCONN)==1)
        except (OSError,ValueError,AttributeError):return False

    def reserve(self,lease):
        with self._lock:
            if self._owner is not None or self._closed:return False
            self._owner=lease;return True

    def open(self,lease):
        with self._lock:
            if self._owner is not lease or self._opened or self._closed or not self._listener_current():return False
            self._opened=True;return True

    def current(self,lease):
        with self._lock:
            return self._owner is lease and self._opened and not self._closed and self._listener_current()

    @staticmethod
    def _shutdown(conn,sock=None):
        if conn is None:return
        # HTTPConnection can detach its socket upon a Connection: close
        # response while the response file object still owns the fd. Keep
        # the exact original socket to wake a blocked body read.
        if sock is None:sock=conn.sock
        if sock is not None:
            try:sock.shutdown(socket.SHUT_RDWR)
            except (OSError,ValueError):pass
        try:conn.close()
        except Exception:pass

    def abort(self,lease):
        with self._lock:
            if self._owner is not lease:return False
            self._closed=True;conn=self._connection;sock=self._socket
        # No waiting on worker, server, or remote confirmation. A connect
        # crossing this snapshot must recheck before sending and closes in
        # its own finally. report.drained, not this latch, confirms worker
        # has left the local socket use.
        self._shutdown(conn,sock);return True

    def _expire_connection(self,conn):
        with self._lock:
            if self._connection is not conn:return
            self._closed=True;sock=self._socket
        self._shutdown(conn,sock)

    def _watch_source(self,conn,done,callback,deadline):
        # A source withdrawal while an HTTPS read is blocked must not wait
        # for the full socket timeout. No new requests or media on this
        # lightweight local watcher; only the exact current owner's veto.
        try:
            while not done.wait(_CURRENT_POLL):
                if time.monotonic()>=deadline or not _yes(callback):
                    self._expire_connection(conn);return
        finally:
            with self._lock:self._watchers-=1

    @staticmethod
    def _timeout(deadline):
        value=deadline-time.monotonic()
        if value<=0:raise TimeoutError
        return min(_SOCKET_LIMIT,value)

    def _check(self,lease,callback,deadline):
        return time.monotonic()<deadline and self.current(lease) and _yes(callback) and time.monotonic()<deadline and self.current(lease)

    def _no_post_denials(self):
        # Local evidence, not a provider delivery guarantee. The count is
        # incremented only at the exact current-check before a POST.
        with self._lock:return self._pre_send_denials

    def _record_pre_send_denial(self,lease,receipt_current,deadline):
        if not self._check(lease,receipt_current,deadline):return
        with self._lock:
            if self._owner is lease and not self._closed:self._pre_send_denials+=1

    def post(self,lease,request,*,before_send,receipt_current,deadline):
        if (type(deadline) not in (float,int) or not math.isfinite(deadline)
                or not time.monotonic()<deadline<=time.monotonic()+MAX_SECONDS
                or not _canonical(request,self._request_frame_limit())):
            return None
        if not self._check(lease,before_send,deadline):
            self._record_pre_send_denial(lease,receipt_current,deadline);return None
        conn=None;sock=None;timer=None;watch=None;done=Event()
        try:
            # Numeric loopback only; no proxy support, no redirect handling.
            conn=self._connection_for(deadline)
            # http.client normally auto-connects on send if its socket was
            # closed. A revoke between POST reservation and request must
            # NEVER reopen/retry the just-retired connection.
            conn.auto_open=0
            with self._lock:
                if (self._owner is not lease or not self._opened or self._closed or self._connection is not None
                        or not self._listener_current() or self._connections>=MAX_ATTEMPTS
                        or self._watchers!=0):return None
                self._connection=conn;self._connections+=1
            timer=Timer(max(0,deadline-time.monotonic()),self._expire_connection,args=(conn,))
            timer.daemon=True;timer.start()
            # Existing source/epoch/deadline callback, independent of
            # potentially blocked TLS. A stale ordinal does not by itself
            # reopen/retry; the batch's global source lease must be current.
            watch=Thread(target=self._watch_source,args=(conn,done,receipt_current,deadline),daemon=True)
            with self._lock:self._watchers+=1
            try:watch.start()
            except Exception:
                with self._lock:self._watchers-=1
                watch=None;return None
            conn.connect();sock=conn.sock
            with self._lock:
                if self._closed or self._connection is not conn:return None
                self._socket=sock
            # TLS handshake itself has not sent audio; exact captured
            # snapshot must still be current before the sole actual POST.
            if not self._check(lease,before_send,deadline):
                self._record_pre_send_denial(lease,receipt_current,deadline);return None
            sock.settimeout(self._timeout(deadline))
            headers=self._request_headers(request)
            with self._lock:
                if self._closed or self._connection is not conn:return None
                self._posts+=1
            conn.request("POST",PATH,body=request.body,headers=headers)
            if not self._check(lease,receipt_current,deadline):return None
            sock.settimeout(self._timeout(deadline))
            with conn.getresponse() as response:
                if not self._check(lease,receipt_current,deadline):return None
                if response.status!=200:
                    # Never follow a redirect, read arbitrary error payloads,
                    # retry 408/429/503/504, or expose external diagnostics.
                    return FixtureResponse(response.status,"",b"")
                relevant={}
                for name,value in response.getheaders():
                    name=name.lower()
                    if name not in ("content-type","content-encoding","content-length","transfer-encoding"):continue
                    if name in relevant or any(ord(c)<32 or ord(c)==127 for c in value):return None
                    relevant[name]=value.strip()
                if relevant.get("content-encoding","identity").lower()!="identity":return None
                ct=relevant.get("content-type","").lower().split(";")
                if ct[0].strip()!="application/json" or (len(ct)!=1 and
                     (len(ct)!=2 or ct[1].strip() not in ("charset=utf-8",'charset="utf-8"'))):return None
                length=relevant.get("content-length")
                transfer=relevant.get("transfer-encoding")
                if length is not None:
                    if (transfer is not None or not length.isascii() or not length.isdecimal()
                            or len(length)>5 or not 0<int(length)<=MAX_RESPONSE):return None
                    expected=int(length)
                elif transfer is not None and transfer.lower()=="chunked":expected=None
                else:return None
                data=bytearray()
                # A superseded ordinal may finish its already-attempted
                # bounded receipt while the same batch is live; original
                # source retirement/deadline stops even this read. Never use
                # the old result as a caption or Host candidate.
                while expected is None or len(data)<expected:
                    if not self._check(lease,receipt_current,deadline):return None
                    if sock is not None:sock.settimeout(self._timeout(deadline))
                    chunk=response.read1(min(4096,MAX_RESPONSE+1-len(data)))
                    if not chunk:break
                    data.extend(chunk)
                    if len(data)>MAX_RESPONSE:return None
                if (not self._check(lease,receipt_current,deadline) or not data
                        or expected is not None and len(data)!=expected or not self._response_safe(data)):return None
                return FixtureResponse(200,"application/json",bytes(data))
        except Exception:
            # No raw exception, TLS detail, headers or body in diagnostics.
            return None
        finally:
            done.set()
            if timer is not None:timer.cancel()
            self._shutdown(conn,sock)
            if watch is not None:watch.join(.2)
            # Do not accept a response or open a successor if the exact
            # local source watcher/socket exit remains unknown. A trusted
            # callback may be held on another lock; never force/retry it.
            uncertain=False
            with self._lock:
                if self._connection is conn:
                    self._connection=self._socket=None
                    try:sock_unknown=sock is not None and sock.fileno()>=0
                    except (OSError,ValueError):sock_unknown=True
                    self._release_unknown|=sock_unknown
                    uncertain=(self._release_unknown or self._watchers!=0
                               or watch is not None and watch.is_alive())
                    if uncertain:self._closed=True
            if uncertain:return None

    def report(self):
        with self._lock:
            return {"ownedLoopback":True,"connectionAttempts":self._connections,
                    "postAttempts":self._posts,"drained":self._connection is None and self._watchers==0
                                                       and not self._release_unknown}
