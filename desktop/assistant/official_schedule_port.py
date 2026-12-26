"""Explicit original root-owner connection to the official Schedule plugin.

One authenticated local duplex channel. It does not schedule, scan a catalog,
evaluate recurrence, open a model, or restore old authority. The actual
official runtime is the only timer. All authority stays in the original
selected profile and original Host lock.
"""
import hashlib,hmac,json,os,re,secrets,socket,threading,time
from .official_desktop_link import _json,_mac,_pairs,_kept_dir
from .official_ordinary_link import OfficialOrdinaryLink
from .official_schedule_authority import OfficialScheduleAuthority,SchedulePermit

_CAP=1048576
_HEX=re.compile(r"[a-f0-9]{64}\Z")
_SCOPE=re.compile(r"[a-f0-9]{32}\Z")


def _hash(s):return hashlib.sha256(s.encode("utf-8")).hexdigest()


def _frame(secret,kind,id,body):
    raw=_json(body).decode("utf-8")
    return _json(dict(kind=kind,id=id,bodyJson=raw,
        mac=_mac(secret,["kouwen-schedule-owner-v1",kind,id,_hash(raw)])))+b"\n"


def _decode(secret,raw):
    if len(raw)>_CAP:raise ValueError("schedule frame limit")
    f=json.loads(raw,object_pairs_hook=_pairs)
    if (type(f) is not dict or set(f)!={"kind","id","bodyJson","mac"}
        or type(f["kind"]) is not str or type(f["id"]) is not str or not _HEX.fullmatch(f["id"])
        or type(f["bodyJson"]) is not str or type(f["mac"]) is not str or not _HEX.fullmatch(f["mac"])
        or not hmac.compare_digest(f["mac"],_mac(secret,["kouwen-schedule-owner-v1",f["kind"],f["id"],_hash(f["bodyJson"])]))):
        raise ValueError("invalid schedule frame")
    body=json.loads(f["bodyJson"],object_pairs_hook=_pairs)
    if type(body) is not dict:raise ValueError("invalid schedule body")
    return f["kind"],f["id"],body


class OfficialScheduleOwnerPort:
    """Trusted launcher supplies the *same* ordinary pair and RootOwner lock."""
    def __init__(self,ordinary,authority,owner,lock):
        if (type(ordinary) is not OfficialOrdinaryLink or type(authority) is not OfficialScheduleAuthority
                or authority.owner is not owner or not hasattr(lock,"__enter__")):
            raise ValueError("exact original owner required")
        self.ordinary,self.authority,self.owner,self.lock=ordinary,authority,owner,lock
        self.root,self.secret=ordinary.root,ordinary.secret
        self.path=self.root/"schedule-owner.sock"
        self._id=None;self._listener=self._peer=None
        self._send_lock=threading.Lock();self._state_lock=threading.Lock()
        self._closed=threading.Event();self._ready=threading.Event()
        self._seen=set();self._pending={};self._permits={};self._proofs={};self._results={};self._restore_queue={}

    def start(self):
        if self._closed.is_set() or self._listener is not None or not _kept_dir(self.root):return False
        try:
            listener=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
            try:
                listener.bind(str(self.path))
                st=self.path.lstat();self._id=(st.st_dev,st.st_ino);self.path.chmod(0o600)
                listener.listen(1);listener.settimeout(.2)
            except Exception:
                listener.close();raise
            self._listener=listener
            threading.Thread(target=self._serve,name="kw-official-schedule-owner",daemon=True).start()
            return True
        except OSError:
            self.close();return False

    def available(self):
        return self._ready.is_set() and not self._closed.is_set() and self.ordinary.available() is True

    def _send(self,kind,id,body):
        with self._send_lock:
            peer=self._peer
            if peer is None or self._closed.is_set():return False
            try:
                wire=_frame(self.secret,kind,id,body)
                if len(wire)>_CAP:return False
                peer.sendall(wire);return True
            except (OSError,ValueError,TypeError,UnicodeError):
                self._closed.set();return False

    def queue_create(self,permit):
        # Original Host calls under its real current approval/owner lock. No
        # automatic retry after any attempted command write.
        if (type(permit) is not SchedulePermit or not self.available() or
                not self.authority._ours(self.owner,permit)):return False
        id=secrets.token_hex(32)
        with self._state_lock:
            if permit.scope in self._permits:return False
            self._permits[permit.scope]=permit
            self._pending[id]=(permit.scope,"create")
        body=dict(op="create",scope=permit.scope,plan=json.loads(permit.request_json))
        if permit.version==2:body["version"]=2
        ok=self._send("command",id,body)
        if not ok:self.authority.create_unknown(self.owner,permit)
        return ok

    def queue_restore(self,permit,official_id,stored):
        if (type(permit) is not SchedulePermit or permit.version!=2 or
                not self.authority._ours(self.owner,permit)):return False
        with self._state_lock:
            if permit.scope in self._permits:return False
            self._permits[permit.scope]=permit
            self._restore_queue[permit.scope]=(official_id,stored)
        if self.available():self._flush_restore()
        return True

    def _flush_restore(self):
        if not self.available():return
        with self._state_lock:
            pending=tuple(self._restore_queue.items());self._restore_queue.clear()
        for scope,(official_id,stored) in pending:
            p=self._permits[scope]
            if not self.authority._ours(self.owner,p):continue
            token=secrets.token_hex(32)
            with self._state_lock:self._pending[token]=(scope,"restore")
            # Read the original actual row only; never create on resume.
            self._send("command",token,dict(op="restore",scope=scope,version=2,officialId=official_id,
                plan=json.loads(p.request_json),stored=stored))

    def queue_stop(self,permit):
        # The original local Stop is latched even if the IPC is broken.
        if type(permit) is not SchedulePermit or not self.authority._known(self.owner,permit):return False
        self.authority.stop(self.owner,permit)
        with self._state_lock:known=self._permits.get(permit.scope) is permit
        if not known or not self.available():return False
        id=secrets.token_hex(32)
        with self._state_lock:
            self._results.pop(permit.scope,None);self._pending[id]=(permit.scope,"stop")
        return self._send("command",id,dict(op="stop",scope=permit.scope))

    def result(self,permit):
        if not self.authority._known(self.owner,permit):return None
        with self._state_lock:return self._results.get(permit.scope)

    def _call(self,b):
        if type(b) is not dict or set(b)!={"op","scope","payload"} or type(b["scope"]) is not str or not _SCOPE.fullmatch(b["scope"]):
            return {"ok":False}
        with self._state_lock:p=self._permits.get(b["scope"])
        if p is None:return {"ok":False}
        op,payload=b["op"],b["payload"]
        with self.lock:
            if op=="take" and payload is None:
                plan=self.authority.take_create(self.owner,p)
                return {"ok":plan is not None,"plan":plan}
            if op=="bind" and type(payload) is dict:
                return {"ok":self.authority.bind_created(self.owner,p,payload)}
            if op=="restore" and p.version==2 and type(payload) is dict:
                return {"ok":self.authority.restore_record(self.owner,p,payload)}
            if op=="unknown" and type(payload) is bool:
                return {"ok":self.authority.create_unknown(self.owner,p)}
            if op=="consume" and type(payload) is dict:
                proof=self.authority.consume_delivery(self.owner,p,payload)
                if proof is not None:
                    key=(p.scope,proof.message_id,proof.session_id) if p.version==2 else p.scope
                    with self._state_lock:self._proofs[key]=proof
                return {"ok":proof is not None}
            if op=="settle" and type(payload) is dict and payload.get("kind")=="official-turn-end":
                if p.version==2:
                    if set(payload)!={"kind","reason","messageId","sessionId"}:return {"ok":False}
                    key=(p.scope,payload["messageId"],payload["sessionId"])
                else:
                    if set(payload)!={"kind","reason"}:return {"ok":False}
                    key=p.scope
                with self._state_lock:proof=self._proofs.get(key)
                ok=proof is not None and self.authority.settle(self.owner,proof,payload,verified=False)
                if ok and p.version==2:
                    with self._state_lock:self._proofs.pop(key,None)
                return {"ok":ok}
            if op=="current" and p.version==2 and type(payload) is dict and set(payload)=={"messageId","sessionId"}:
                key=(p.scope,payload["messageId"],payload["sessionId"])
                with self._state_lock:proof=self._proofs.get(key)
                return {"ok":proof is not None and self.authority.delivery_current(self.owner,proof)}
            if op=="abandon" and p.version==2 and type(payload) is dict and set(payload)=={"messageId","sessionId"}:
                key=(p.scope,payload["messageId"],payload["sessionId"])
                with self._state_lock:proof=self._proofs.get(key)
                ok=proof is not None and self.authority.abandon_delivery(self.owner,proof)
                if ok:
                    with self._state_lock:self._proofs.pop(key,None)
                return {"ok":ok}
            if op=="revoke" and payload is None:
                return {"ok":self.authority.stop(self.owner,p)}
        return {"ok":False}

    def _observe_leases(self):
        with self._state_lock:rows=tuple(self._proofs.items())
        for key,proof in rows:
            with self.lock:live=self.authority.delivery_current(self.owner,proof)
            if not live:
                with self._state_lock:self._proofs.pop(key,None)
                body=dict(scope=proof.schedule.scope,retired=True)
                if proof.schedule.version==2:body.update(messageId=proof.message_id,sessionId=proof.session_id)
                self._send("notice",secrets.token_hex(32),body)
        self._flush_restore()

    def _handle(self,kind,id,body):
        if kind=="call":
            if id in self._seen:return False
            self._seen.add(id)
            return self._send("reply",id,self._call(body))
        if kind=="result":
            if set(body)!={"scope","status","goalVerified"} or body["goalVerified"] is not False:return False
            if body["status"] not in ("created","restored","unknown","paused_future_only","no_future_timer","current_stop_unconfirmed"):return False
            with self._state_lock:
                p=self._pending.pop(id,None)
                if p is None or p[0]!=body["scope"]:return False
                self._results[p[0]]=body["status"]
            return True
        return False

    def _serve(self):
        try:
            peer=None
            while not self._closed.is_set():
                try:peer,_=self._listener.accept();break
                except socket.timeout:pass
            if peer is None or not self.ordinary._same_peer(peer):
                if peer is not None:peer.close()
                return
            self._peer=peer;peer.settimeout(.2)
            buf=bytearray();hello=None;end=time.monotonic()+5
            while not self._closed.is_set():
                if not self.ordinary._same_peer(peer) or not self.ordinary.available():return
                if not self._ready.is_set() and time.monotonic()>end:return
                try:chunk=peer.recv(8192)
                except socket.timeout:
                    if self._ready.is_set():self._observe_leases()
                    continue
                if not chunk:return
                buf.extend(chunk)
                if len(buf)>_CAP:return
                while b"\n" in buf:
                    i=buf.index(b"\n");raw=bytes(buf[:i]);del buf[:i+1]
                    kind,id,body=_decode(self.secret,raw)
                    if hello is None:
                        if kind!="hello" or body!={"pair":self.root.name}:return
                        if not self._send("ready",id,body):return
                        hello=id
                    elif not self._ready.is_set():
                        if kind!="bound" or id!=hello or body!={"pair":self.root.name}:return
                        self._ready.set()
                    elif not self._handle(kind,id,body):return
                if self._ready.is_set():self._observe_leases()
        except (OSError,RuntimeError,ValueError,TypeError,UnicodeError):
            pass
        finally:self.close()

    def close(self):
        self._closed.set();self._ready.clear()
        with self.lock:
            self.authority.close(self.owner)
            with self._state_lock:pending=tuple(self._pending.values());self._pending.clear()
            for scope,op in pending:
                if op=="create" and scope in self._permits:self.authority.create_unknown(self.owner,self._permits[scope])
        for s in (self._peer,self._listener):
            if s is not None:
                try:s.shutdown(socket.SHUT_RDWR)
                except OSError:pass
                s.close()
        try:
            st=self.path.lstat()
            if (st.st_dev,st.st_ino)==self._id:self.path.unlink()
        except OSError:pass
