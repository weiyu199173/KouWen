"""Native typed first/D owner transactions on the original paired bridge.sock.

No new service/socket name, Key, official process, or microphone activation
state. The existing native owner authenticates/authorizes each exact scope;
this is transport only, not a first planner, task registry or grant mint.
"""
from __future__ import annotations
from contextlib import closing
import asyncio,hashlib,hmac,json,os,re,secrets,socket,stat,threading,time

from .official_desktop_link import OfficialDesktopLink,_kept_dir,_json,_mac,_pairs
from .official_dsh_observation import checked_scope,checked_observation,unavailable
from .dsh_reviewed_descriptor import reviewed_d_descriptor_sha256,scope_d_descriptor_sha256

_MAX=131072
_FIELDS=("kind","nonce","expiresAtMs","requestId","op","payloadHash")
_OPS=("status","describe-d","first","d","d-status","d-stop")
_REQUEST=re.compile(r"[0-9a-f]{24,64}\Z")
_HEX=re.compile(r"[0-9a-f]{64}\Z")
_SESSION=re.compile(r"session-[0-9a-f]{32}\Z")

def _digest(value):return hashlib.sha256(_json(value)).hexdigest()
def owner_grant(secret,op,request,payload,nonce,expires):
    if op not in _OPS or not _REQUEST.fullmatch(request or "") or not _HEX.fullmatch(nonce or ""):
        raise ValueError("Invalid owner transaction")
    g=dict(kind="owner-v3",nonce=nonce,expiresAtMs=expires,requestId=request,
           op=op,payloadHash=_digest(payload))
    g["mac"]=_mac(secret,["kouwen-owner-grant-v3",*(g[k] for k in _FIELDS)])
    return g

def owner_ready(secret,g):
    return dict(kind="owner-ready",protocol="kouwen-native-owner-v3",nonce=g["nonce"],
                requestId=g["requestId"],op=g["op"],
                proof=_mac(secret,["kouwen-owner-ready-v3",g["nonce"],g["requestId"],g["op"],g["payloadHash"]]))

def owner_d_only_ready(secret,g,scope_sha256):
    if scope_sha256 is not None and (type(scope_sha256) is not str or not _HEX.fullmatch(scope_sha256)):
        raise ValueError("Invalid D-only reviewed descriptor")
    return dict(kind="owner-ready",protocol="kouwen-native-owner-d-only-v1",nonce=g["nonce"],
                requestId=g["requestId"],op=g["op"],scopeSha256=scope_sha256,
                proof=_mac(secret,["kouwen-d-only-ready-v1",g["nonce"],g["requestId"],g["op"],
                                   g["payloadHash"],scope_sha256]))

def owner_payload(secret,g,payload):
    if _digest(payload)!=g["payloadHash"]:raise ValueError("Owner payload changed")
    return dict(payload=payload,proof=_mac(secret,["kouwen-owner-admit-v3",g["nonce"],
                                                  g["requestId"],g["op"],g["payloadHash"]]))

def checked_reply(secret,g,value,seq):
    if (type(value) is not dict or set(value)!={"nonce","requestId","op","seq","kind","data","proof"}
            or value["nonce"]!=g["nonce"] or value["requestId"]!=g["requestId"] or value["op"]!=g["op"]
            or type(value["seq"]) is not int or value["seq"]!=seq or type(value["kind"]) is not str
            or type(value["data"]) is not dict or not isinstance(value["proof"],str)):
        raise ValueError("Wrong native owner receipt")
    proof=_mac(secret,["kouwen-owner-reply-v3",g["nonce"],g["requestId"],g["op"],seq,
                       value["kind"],_digest(value["data"])])
    if not hmac.compare_digest(proof,value["proof"]):raise ValueError("Wrong native owner proof")
    return value["kind"],value["data"]

class _Lines:
    def __init__(self,peer,valid):self.peer=peer;self.valid=valid;self.b=bytearray()
    def take(self,deadline):
        while self.valid() and time.monotonic()<deadline:
            nl=self.b.find(b"\n")
            if nl>=0:
                line=bytes(self.b[:nl]);del self.b[:nl+1]
                if not 0<len(line)<=_MAX:raise ValueError("Oversize owner reply")
                v=json.loads(line,object_pairs_hook=_pairs,parse_constant=lambda _: (_ for _ in ()).throw(ValueError("Nonfinite")))
                if type(v) is not dict or _json(v)!=line:raise ValueError("Noncanonical owner reply")
                return v
            if len(self.b)>_MAX:raise ValueError("Oversize owner reply")
            try:chunk=self.peer.recv(8192)
            except socket.timeout:continue
            if not chunk:raise RuntimeError("Owner peer disconnected")
            self.b.extend(chunk)
        raise RuntimeError("Owner scope retired")

def _inode(path):
    s=path.lstat()
    return s.st_dev,s.st_ino

def _unlink_owned(path,identity):
    if identity is None:return
    try:
        if _inode(path)==identity:path.unlink()
    except OSError:pass

def _close(sock):
    if sock is not None:
        try:sock.shutdown(socket.SHUT_RDWR)
        except OSError:pass
        try:sock.close()
        except OSError:pass

def _receipt(scope,data):
    if (type(data) is not dict or set(data)!={"status","session_ref","proof"}
            or data["status"] not in ("submitted","unknown","not_admitted")):raise ValueError("Invalid D receipt")
    status,ref,p=data["status"],data["session_ref"],data["proof"]
    if ref is not None and (type(ref) is not str or not _SESSION.fullmatch(ref) or ref!=scope["sessionId"]):
        raise ValueError("Wrong official Session")
    if status!="submitted":
        if p is not None or status=="not_admitted" and ref is not None:raise ValueError("Invalid D proof")
        return data
    fields={"taskId","revision","requestId","goalHash","createdAt","messageId"}
    if ref!=scope["sessionId"] or type(p) is not dict or set(p) not in (fields,fields|{"insertionSeq"}):
        raise ValueError("Missing D receipt proof")
    if "insertionSeq" in p and (type(p["insertionSeq"]) is not int or not 0<=p["insertionSeq"]<2**53):
        raise ValueError("Invalid original D inbox insertion anchor")
    if (any(p[k]!=scope[k] for k in ("taskId","revision","requestId","goalHash"))
            or type(p["createdAt"]) is not int or p["createdAt"]<0
            or scope["createdAt"] is not None and p["createdAt"]!=scope["createdAt"]
            or type(p["messageId"]) is not str or not 0<len(p["messageId"].encode())<=512):
        raise ValueError("Wrong official D request proof")
    return data

class OfficialOwnerAccess:
    """One reusable lane on the explicitly paired actual original link.

    All real first/D calls require the supplied original owner's exact current
    and one-use admit callbacks. Metadata reads never call a model. No call
    here asserts native first readiness or invents a workspace selection.
    """
    def __init__(self,link):
        if (type(link) is not OfficialDesktopLink or link.listening_native==link.native_d_only
                or link.voice_preview or link.is_loopback_fixture or not _kept_dir(link.root)):
            raise ValueError("Exact paired native official link required")
        self.link=link;self._lane=threading.Lock();self._state_lock=threading.Lock();self._state=None
        self._d_only=link.native_d_only;self._reviewed_d=link.d_scope_sha256

    def _d_only_current(self):
        # Legacy callers remain the original exact paired link. The D-only
        # mode is fixed at actual pairing, never a per-request fallback.
        if not getattr(self,"_d_only",False):return True
        return self.link.native_d_only is True and self.link.listening_native is False and self.link.d_scope_sha256==self._reviewed_d

    def _d_only_allows(self,op,payload):
        if not getattr(self,"_d_only",False):return True
        if not self._d_only_current():return False
        if op in ("status","describe-d"):return True
        if op not in ("d","d-status","d-stop") or self._reviewed_d is None:return False
        # Before even publishing a grant, the local approved descriptor
        # must match the exact official scope. The bridge independently
        # verifies live official recipient/workspace/preset after ready.
        return scope_d_descriptor_sha256(payload.get("scope"),execution=op=="d")==self._reviewed_d
    def retire(self,request_id,*,op):
        """Close only this transaction's bridge peer, never ASR or another D."""
        with self._state_lock:
            s=self._state
            if s is None or s["request"]!=request_id or s["op"]!=op:return False
            s["stop"].set();listener,peer=s["listener"],s["peer"]
        _close(listener);_close(peer)
        return True

    def yield_d_observation(self,current):
        """An exact already-selected lazy D claim gets the original lane.

        Only its existing read-only D observation may be retired. Never
        preempt an actual D submission, explicit Stop, metadata setup or
        unknown owner. No retry/proof substitution and no media action.
        """
        if not self._d_only or self._reviewed_d is None or not self._d_only_current() or current() is not True:return False
        if self._lane.acquire(blocking=False):
            self._lane.release()
            return current() is True
        with self._state_lock:s=self._state
        if s is not None:
            if s["op"]!="d-status":return False
            if not self.retire(s["request"],op="d-status"):return False
        if not self._lane.acquire(timeout=.35):return False
        self._lane.release()
        return current() is True

    def _wire(self,op,payload,request_id,current,admit,sent,terminal,stop=None):
        link=self.link
        if (op not in _OPS or not callable(current) or not callable(admit) or not callable(sent)
                or type(payload) is not dict or not self._d_only_allows(op,payload)):
            raise RuntimeError("Native owner busy or unbound")
        if not self._lane.acquire(blocking=False):
            # Actual D submission/explicit Stop takes priority over
            # background read-only observation. Never retire another D,
            # first planner, ASR, or an unproved owner.
            with self._state_lock:s=self._state
            if op not in ("d","d-stop") or s is not None and s["op"] not in ("status","describe-d","d-status"):
                raise RuntimeError("Native owner busy or unbound")
            if s is not None:self.retire(s["request"],op=s["op"])
            if not self._lane.acquire(timeout=.35):
                raise RuntimeError("Native owner observation release unconfirmed")
        stop=threading.Event() if stop is None else stop
        state=dict(request=request_id,op=op,stop=stop,listener=None,peer=None)
        with self._state_lock:self._state=state
        listener=peer=None;socket_id=grant_id=temp_id=None
        path=link.root/"bridge.sock";grant_path=link.root/"grant.json";temp=link.root/"grant.tmp"
        deadline=time.monotonic()+65.
        def valid():
            try:return (not stop.is_set() and not link._cancel.is_set() and
                        _kept_dir(link.root) and self._d_only_current() and current() is True and time.monotonic()<deadline)
            except Exception:return False
        try:
            if not valid() or any(os.path.lexists(p) for p in (path,grant_path,temp)):
                raise RuntimeError("Native owner unavailable")
            g=owner_grant(link.secret,op,request_id,payload,secrets.token_hex(32),int(time.time()*1000)+65000)
            wire=_json(owner_payload(link.secret,g,payload))+b"\n"
            if len(wire)>_MAX:raise ValueError("Oversize native owner request")
            listener=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
            with link._lock:
                if link._cancel.is_set() or link._listener is not None or link._peer is not None:
                    raise RuntimeError("Native owner busy")
                link._listener=listener
            with self._state_lock:state["listener"]=listener
            listener.bind(str(path));socket_id=_inode(path);path.chmod(0o600)
            listener.listen(1);listener.settimeout(.15)
            if not valid():raise RuntimeError("Owner scope retired")
            fd=os.open(temp,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
            try:
                temp_id=(os.fstat(fd).st_dev,os.fstat(fd).st_ino)
                with os.fdopen(fd,"wb",closefd=False) as stream:stream.write(_json(g))
            finally:os.close(fd)
            if not valid():raise RuntimeError("Owner scope retired")
            os.replace(temp,grant_path);grant_id=temp_id;temp_id=None
            while valid():
                try:peer,_=listener.accept();break
                except socket.timeout:continue
            if peer is None:raise RuntimeError("No official owner peer")
            with self._state_lock:state["peer"]=peer
            with link._lock:
                if link._cancel.is_set() or link._listener is not listener:raise RuntimeError("Owner retired")
                link._peer=peer
            _close(listener);peer.settimeout(.15)
            if not link._same_peer(peer):raise RuntimeError("Foreign official owner peer")
            lines=_Lines(peer,valid)
            ready=lines.take(deadline)
            expected=(owner_d_only_ready(link.secret,g,self._reviewed_d)
                      if getattr(self,"_d_only",False) else owner_ready(link.secret,g))
            if (set(ready)!=set(expected) or any(ready[k]!=v for k,v in expected.items() if k!="proof")
                    or not isinstance(ready.get("proof"),str)
                    or not hmac.compare_digest(ready["proof"],expected["proof"])):
                raise ValueError("Wrong native owner ready proof")
            # Important: durable D/first consume is after actual same peer,
            # exact ready proof, and current. No task goal has crossed yet.
            if not valid() or not link._same_peer(peer) or admit() is not True or not valid():
                raise RuntimeError("Native owner admission withdrawn")
            sent()
            peer.sendall(wire)
            seq=0
            while valid():
                seq+=1
                kind,data=checked_reply(link.secret,g,lines.take(deadline),seq)
                if not valid() or not link._same_peer(peer):raise RuntimeError("Owner scope retired")
                yield kind,data
                if kind in terminal:return
            raise RuntimeError("Owner scope retired")
        finally:
            _close(peer);_close(listener)
            with link._lock:
                if link._listener is listener:link._listener=None
                if link._peer is peer:link._peer=None
            if _kept_dir(link.root):
                _unlink_owned(grant_path,grant_id);_unlink_owned(temp,temp_id);_unlink_owned(path,socket_id)
            with self._state_lock:
                if self._state is state:self._state=None
            self._lane.release()

    def status(self,current):
        """Read actual selected first-model status; not a native owner grant."""
        try:
            with closing(self._wire("status",{},secrets.token_hex(12),current,lambda:True,
                            lambda:None,{"status","error"})) as wire:
                kind,data=next(wire)
                if kind!="status" or set(data)!={"first","dService","dReceiver"} or type(data["dService"]) is not bool:return None
                f=data["first"]
                if getattr(self,"_d_only",False) and f is not None:return None
                if f is not None and (type(f) is not dict or set(f)!={"provider","model","reasoningEffort","endpoint","configuration","text","inlineImage"}
                    or f["provider"]!="deepseek-official" or f["model"]!="deepseek-flash" or f["reasoningEffort"]!="off"
                    or f["endpoint"]!="https://api.deepseek.com/anthropic/v1/messages"
                    or not _HEX.fullmatch(f["configuration"] or "") or f["text"] is not True or f["inlineImage"] is not False):return None
                d=data["dReceiver"]
                if d is not None and (type(d) is not dict or set(d)!={"provider","model","reasoningEffort","endpoint","configuration"}
                        or d["provider"] not in ("deepseek-official","deepseek-account") or type(d["model"]) is not str
                        or d["reasoningEffort"] not in (None,"off","low","high","max")
                        or d["endpoint"]!="https://api.deepseek.com/anthropic/v1/messages"
                        or not _HEX.fullmatch(d["configuration"] or "")):return None
                return data
        except Exception:return None

    def describe_d(self,selection,current):
        """Only an already selected/approved actual workspace/preset request."""
        try:
            with closing(self._wire("describe-d",dict(selection),secrets.token_hex(12),current,lambda:True,
                            lambda:None,{"d-description","error"})) as wire:
                kind,data=next(wire)
                if kind!="d-description" or set(data)!={"descriptor"}:return None
                d=data["descriptor"]
                if (type(d) is not dict or set(d)!=set(selection)|{"configuration","endpoint"} or
                        any(d[k]!=v for k,v in selection.items()) or d["endpoint"]!="https://api.deepseek.com/anthropic/v1/messages"
                        or not _HEX.fullmatch(d["configuration"] or "")):return None
                if getattr(self,"_d_only",False):
                    digest=reviewed_d_descriptor_sha256(d)
                    if digest is None or self._reviewed_d is not None and digest!=self._reviewed_d:return None
                return d
        except Exception:return None

    def first_stream(self,binding,*,configuration,owner_provider_name,max_tokens,system,text,current,admit):
        """Text transport for the sole actual native first owner, not a planner.

        The caller owns the true one-use original FirstDecision reservation
        and typed final receipt. No frame is downgraded to this carrier.
        """
        if (getattr(self,"_d_only",False) or type(binding) is not dict or binding.get("want_frame") is not False
                or binding.get("provider_name")!=owner_provider_name):raise ValueError("No authorized inline image carrier")
        p=dict(binding=dict(binding),ownerProviderName=owner_provider_name,configuration=configuration,
               maxTokens=max_tokens,system=system,text=text)
        total=0
        with closing(self._wire("first",p,binding["request_id"],current,admit,lambda:None,{"finish","error"})) as wire:
            for kind,data in wire:
                if kind=="delta" and set(data)=={"text"} and type(data["text"]) is str:
                    total+=len(data["text"].encode())
                    if total>16384:raise ValueError("Oversize owner model result")
                    if data["text"]:yield {"kind":"delta","text":data["text"]}
                elif kind=="finish" and data=={"reason":"stop"} and total>0:
                    yield {"kind":"finish","reason":"stop"};return
                else:raise RuntimeError("Unconfirmed native first model result")
        raise RuntimeError("Incomplete native first model result")

    async def dispatch(self,scope,goal,current,*,admit,configuration=None):
        """Actual D receipt, no fallback/retry; Host records proof itself."""
        request=scope.get("requestId") if type(scope) is dict else None
        candidate=scope.get("sessionId") if type(scope) is dict else None
        if type(candidate) is not str or not _SESSION.fullmatch(candidate):candidate=None
        stop=threading.Event()
        def run():
            invoked=False
            def sent():
                nonlocal invoked
                invoked=True
            try:
                bound=scope.get('configuration')
                if not _HEX.fullmatch(bound or '') or configuration is not None and bound!=configuration:
                    return dict(status='not_admitted',session_ref=None,proof=None)
                p=dict(scope=dict(scope),goal=goal,configuration=bound)
                with closing(self._wire("d",p,request,current,lambda:admit(scope),sent,{"receipt","error"},stop)) as wire:
                    kind,data=next(wire)
                    if kind=="receipt":return _receipt(scope,data)
                    if kind=="error" and data=={"status":"not_admitted"}:
                        return dict(status="not_admitted",session_ref=None,proof=None)
                    raise RuntimeError("Unconfirmed native D receipt")
            except Exception:
                return dict(status="unknown" if invoked else "not_admitted",session_ref=candidate if invoked else None,proof=None)
        try:return await asyncio.to_thread(run)
        except asyncio.CancelledError:
            stop.set();self.retire(request,op="d");raise


    async def observe_d(self,scope,current):
        """Read one exact already-owned Session log observation, no model."""
        request=secrets.token_hex(16);stop=threading.Event()
        def run():
            try:
                checked_scope(scope)
                with closing(self._wire("d-status",dict(scope=dict(scope)),request,current,
                         lambda:True,lambda:None,{"d-observation","error"},stop)) as wire:
                    kind,data=next(wire)
                    if kind!="d-observation":return unavailable()
                    return checked_observation(scope,data)
            except Exception:return unavailable()
        try:return await asyncio.to_thread(run)
        except asyncio.CancelledError:
            stop.set();self.retire(request,op="d-status");raise

    async def stop_d(self,scope,stop_id,current,*,admit):
        """Only exact explicit scoped Stop; no broad Session cancel/fallback."""
        stop=threading.Event()
        def run():
            sent=False
            def sent_once():
                nonlocal sent
                sent=True
            try:
                checked_scope(scope)
                if not _REQUEST.fullmatch(stop_id or ""):return unavailable("not_admitted")
                with closing(self._wire("d-stop",dict(scope=dict(scope),stopId=stop_id),stop_id,
                         current,lambda:admit(scope,stop_id),sent_once,{"d-observation","error"},stop)) as wire:
                    kind,data=next(wire)
                    if kind=="d-observation":return checked_observation(scope,data)
                    if kind=="error" and data=={"status":"not_admitted"}:
                        return unavailable("not_admitted")
                    return unavailable("unknown" if sent else "not_admitted")
            except Exception:return unavailable("unknown" if sent else "not_admitted")
        try:return await asyncio.to_thread(run)
        except asyncio.CancelledError:
            stop.set();self.retire(stop_id,op="d-stop");raise
