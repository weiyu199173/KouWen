"""Private independent-root model lane on the existing official ordinary pair.

No key lookup, network client, DSH task, provider selection or storage here.
The only disclosed data is the exact current Host RootIntent wire.
"""
from dataclasses import dataclass,field
import hashlib
import ipaddress
from urllib.parse import urlsplit,parse_qsl
import hmac
import json
import os
import re
import secrets
import socket
import stat
import threading
import time
from .official_desktop_link import _json, _mac, _pairs, _kept_dir
from .official_ordinary_link import OfficialOrdinaryLink
from .root_intent import RootIntent,ROOT_PAYLOAD_BYTES,ROOT_FRAME_BYTES,ROOT_PROPOSAL_FAILURES

_CAP = ROOT_FRAME_BYTES
_HEX = re.compile(r"[a-f0-9]{64}\Z")


def _result(status):
    return {"kind": "root-model-text", "status": status}


def _ready(root, secret,kind="root-model"):
    if kind not in ("root-model","root-web"):return False
    try:
        fd = os.open(root / (kind+"-ready.json"), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        try:
            st = os.fstat(fd)
            if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or st.st_nlink != 1 or stat.S_IMODE(st.st_mode) != 0o600 or not 0 < st.st_size < 512:
                return False
            raw = json.loads(os.read(fd, 513), object_pairs_hook=_pairs)
            return raw == {"kind": kind+"-ready", "proof": _mac(secret, ["kouwen-"+kind+"-ready-v1", root.name])}
        finally:
            os.close(fd)
    except (OSError, ValueError, TypeError):
        return False


def _identity(path):
    s = path.lstat()
    return s.st_dev, s.st_ino


def _remove(path, identity):
    try:
        if identity is not None and _identity(path) == identity:
            path.unlink()
    except OSError:
        pass


def _take(peer, valid, deadline=None):
    buf = bytearray()
    while valid() and (deadline is None or time.monotonic() < deadline):
        try:
            chunk = peer.recv(8192)
        except socket.timeout:
            continue
        if not chunk:
            raise RuntimeError("root connection closed")
        buf.extend(chunk)
        if len(buf) > _CAP:
            raise ValueError("root frame exceeds local envelope")
        if b"\n" in chunk:
            if buf.count(b"\n") != 1 or not buf.endswith(b"\n"):
                raise ValueError("extra root frame")
            obj = json.loads(bytes(buf[:-1]), object_pairs_hook=_pairs)
            if type(obj) is not dict:
                raise ValueError("invalid root frame")
            return obj
    raise RuntimeError("root scope retired")


@dataclass(frozen=True,slots=True,repr=False)
class RootWebReceipt:
    task_id:str
    revision:int
    status:str
    sources:tuple=field(default=(),repr=False)
    content:str=field(default="",repr=False)
    truncated:bool=False


def _public_url(value):
    try:
        if type(value) is not str or not value or len(value.encode())>2048 or any(ord(c)<32 or ord(c)==127 for c in value):return False
        u=urlsplit(value);h=u.hostname
        if u.scheme not in ("http","https") or not h or u.username or u.password or h=="localhost" or h.endswith((".localhost",".local")):return False
        try:
            addr=ipaddress.ip_address(h)
            if not addr.is_global:return False
        except ValueError:
            if "." not in h:return False
        return not any(k.casefold() in {"token","access_token","api_key","apikey","password","auth","authorization","signature","sig","credential","secret"} for k,_ in parse_qsl(u.query))
    except (ValueError,UnicodeError):return False


def _web_result(task,result):
    if type(result) is not dict or result.get("kind")!="root-web-result":return RootWebReceipt(task.task_id,task.revision,"unknown")
    status=result.get("status")
    if status in ("empty","not_admitted","unknown") and set(result)=={"kind","status"}:
        return RootWebReceipt(task.task_id,task.revision,status)
    if (status!="completed" or set(result) not in ({"kind","status","sources","truncated"},{"kind","status","sources","truncated","content"})
            or type(result["sources"]) is not list or not 1<=len(result["sources"])<=10 or type(result["truncated"]) is not bool):
        return RootWebReceipt(task.task_id,task.revision,"unknown")
    sources=[]
    for row in result["sources"]:
        if (type(row) is not dict or set(row)-{"url","title","snippet","summary","publishedAt"}
                or not _public_url(row.get("url")) or any(type(v) is not str or len(v)>800 for k,v in row.items() if k!="url")):
            return RootWebReceipt(task.task_id,task.revision,"unknown")
        sources.append(tuple(row.items()))
    content=result.get("content","")
    if type(content) is not str or len(content)>8192:return RootWebReceipt(task.task_id,task.revision,"unknown")
    return RootWebReceipt(task.task_id,task.revision,status,tuple(sources),content,result["truncated"])


class OfficialRootModelLink:
    """Separate cognitive lane; original DSH reservation and task unchanged."""

    def __init__(self, ordinary):
        if type(ordinary) is not OfficialOrdinaryLink:
            raise ValueError("exact original ordinary owner required")
        self.ordinary = ordinary
        self._lock = threading.Lock()
        self._spent = set()
        self._closed = False
        self._root_identity = _identity(ordinary.root)

    def available(self):
        try:
            return (not self._closed and self.ordinary.available() is True
                    and _kept_dir(self.ordinary.root)
                    and _identity(self.ordinary.root) == self._root_identity
                    and _ready(self.ordinary.root, self.ordinary.secret))
        except (OSError, ValueError, RuntimeError):
            return False

    def close(self):
        self._closed = True   # polling validity retires in-flight peer; no DSH shutdown

    def web_available(self):
        # Readiness says the original selected official seam is mounted, not
        # that any external provider has succeeded or permits a new recipient.
        return self.available() and _ready(self.ordinary.root,self.ordinary.secret,"root-web")

    def web_lookup(self,intent,proposal,task,current):
        from .root_intent import RootProposal
        from .delegation import Delegation
        if (type(intent) is not RootIntent or type(proposal) is not RootProposal or proposal.origin is not intent
                or proposal.kind!="web_lookup" or not intent.public_web or type(task) is not Delegation
                or type(proposal.query) is not str or task.goal!=proposal.query or not callable(current)):
            return None
        fail=lambda status:RootWebReceipt(task.task_id,task.revision,status)
        key="web:"+intent.request_id
        if not self._lock.acquire(blocking=False):return fail("not_admitted")
        root,secret=self.ordinary.root,self.ordinary.secret
        sockpath,grant=root/"root-model.sock",root/"root-model-grant.json"
        peer=listener=None;sock_id=grant_id=None;entered=False
        def live():
            try:return current() is True and self.web_available()
            except Exception:return False
        try:
            if not live() or key in self._spent:return fail("not_admitted")
            q=proposal.query
            arm=dict(kind="root-web",nonce=secrets.token_hex(32),requestId=secrets.token_hex(12),
                taskId=task.task_id,revision=task.revision,rootRequestId=intent.request_id,
                inputHash=hashlib.sha256(intent.text.encode()).hexdigest(),queryHash=hashlib.sha256(q.encode()).hexdigest())
            vals=list(arm.values());arm["mac"]=_mac(secret,["kouwen-root-web-grant-v1",*vals])
            self._spent.add(key)
            listener=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM);listener.bind(str(sockpath));sock_id=_identity(sockpath)
            sockpath.chmod(0o600);listener.listen(1);listener.settimeout(.2)
            fd=os.open(grant,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
            with os.fdopen(fd,"wb") as stream:
                st=os.fstat(stream.fileno());grant_id=st.st_dev,st.st_ino;stream.write(_json(arm))
            until=time.monotonic()+45
            while live() and time.monotonic()<until:
                try:peer,_=listener.accept();break
                except socket.timeout:pass
            if peer is None or not live() or not self.ordinary._same_peer(peer):return fail("not_admitted")
            peer.settimeout(.2)
            ready=dict(kind="root-web-task-ready",nonce=arm["nonce"],requestId=arm["requestId"],
                proof=_mac(secret,["kouwen-root-web-task-ready-v1",*vals]))
            if _take(peer,live,until)!=ready or not live() or not self.ordinary._same_peer(peer):return fail("not_admitted")
            entered=True
            peer.sendall(_json(dict(kind="root-web-query",nonce=arm["nonce"],requestId=arm["requestId"],query=q))+b"\n")
            r=_take(peer,live)
            if (set(r)!={"kind","nonce","requestId","resultJson","proof"} or r["kind"]!="root-web-result"
                    or r["nonce"]!=arm["nonce"] or r["requestId"]!=arm["requestId"] or type(r["resultJson"]) is not str
                    or type(r["proof"]) is not str or not _HEX.fullmatch(r["proof"])
                    or not hmac.compare_digest(r["proof"],_mac(secret,["kouwen-root-web-result-v1",arm["nonce"],arm["requestId"],hashlib.sha256(r["resultJson"].encode()).hexdigest()]))
                    or not live() or not self.ordinary._same_peer(peer)):return fail("unknown")
            return _web_result(task,json.loads(r["resultJson"],object_pairs_hook=_pairs))
        except (OSError,ValueError,TypeError,RuntimeError,UnicodeError):
            return fail("unknown" if entered else "not_admitted")
        finally:
            if peer is not None:
                try:peer.shutdown(socket.SHUT_RDWR)
                except OSError:pass
                peer.close()
            if listener is not None:listener.close()
            try:
                if _identity(root)==self._root_identity:
                    _remove(grant,grant_id);_remove(sockpath,sock_id)
            except OSError:pass
            self._lock.release()

    def run(self, intent, current):
        if type(intent) is not RootIntent or not callable(current):
            return _result("not_admitted")
        if not self._lock.acquire(blocking=False):
            return _result("not_admitted")
        peer = listener = None
        sock_id = grant_id = None
        entered = False
        root, secret = self.ordinary.root, self.ordinary.secret
        sockpath, grant = root / "root-model.sock", root / "root-model-grant.json"
        def live():
            try:
                return current() is True and self.available()
            except Exception:
                return False
        try:
            if not live() or intent.request_id in self._spent:
                return _result("not_admitted")
            wire = intent.wire()
            payload = _json(wire["payload"]).decode("utf-8")
            digest = hashlib.sha256(payload.encode()).hexdigest()
            nonce, request_id = secrets.token_hex(32), intent.request_id
            values = [nonce, request_id, digest]
            arm = dict(nonce=nonce, requestId=request_id, payloadHash=digest)
            domain="kouwen-root-model-grant-v1"
            if intent.visual_control is not None:
                rr,ih,gh,tid,rev=intent.visual_control
                control=dict(rootRequestId=rr,inputHash=ih,goalHash=gh,taskId=tid,revision=rev)
                values.append(control);arm["visualControl"]=control
                domain="kouwen-root-model-control-grant-v1"
            arm["mac"]=_mac(secret,[domain,*values])
            self._spent.add(request_id)
            listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            listener.bind(str(sockpath))
            sock_id = _identity(sockpath)
            sockpath.chmod(0o600)
            listener.listen(1)
            listener.settimeout(.2)
            fd = os.open(grant, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, "wb") as stream:
                st = os.fstat(stream.fileno())
                grant_id = st.st_dev, st.st_ino
                stream.write(_json(arm))
            until = time.monotonic() + 45  # transport startup only
            while live() and time.monotonic() < until:
                try:
                    peer, _ = listener.accept()
                    break
                except socket.timeout:
                    pass
            if peer is None or not live() or not self.ordinary._same_peer(peer):
                return _result("not_admitted")
            peer.settimeout(.2)
            hello = _take(peer, live, until)
            ready = {"kind":"root-model-task-ready", "nonce":nonce, "requestId":request_id,
                     "proof":_mac(secret, ["kouwen-root-model-task-ready-v1", *values])}
            if hello != ready or not live() or not self.ordinary._same_peer(peer):
                return _result("not_admitted")
            frame = _json({"kind":"root-model-input", "nonce":nonce,
                           "requestId":request_id, "payloadJson":payload}) + b"\n"
            if len(frame) > _CAP:
                return _result("not_admitted")
            entered = True
            peer.sendall(frame)
            ret = _take(peer, live)
            if (set(ret) != {"kind","nonce","requestId","status","text","proof"}
                    or ret["kind"] != "root-model-text" or ret["nonce"] != nonce or ret["requestId"] != request_id
                    or ret["status"] not in ("completed","unknown","not_admitted","context_window","provider_context_window","provider_output_cap","provider_auth","provider_quota","provider_rate_limit","provider_transport","provider_refusal","provider_configuration","provider_empty","provider_prepare_failed","provider_stream_failed",*ROOT_PROPOSAL_FAILURES)
                    or type(ret["text"]) is not str or not isinstance(ret["proof"], str)
                    or not _HEX.fullmatch(ret["proof"])
                    or (ret["status"] == "completed") != bool(ret["text"].strip())
                    or len(ret["text"].encode()) > ROOT_PAYLOAD_BYTES):
                return _result("unknown")
            d = hashlib.sha256(ret["text"].encode()).hexdigest()
            if not hmac.compare_digest(ret["proof"], _mac(secret, ["kouwen-root-model-result-v1", nonce, request_id, ret["status"], d])) or not live() or not self.ordinary._same_peer(peer):
                return _result("unknown")
            return {"kind":"root-model-text", "status":"completed", "text":ret["text"]} if ret["status"] == "completed" else _result(ret["status"])
        except (OSError, ValueError, TypeError, RuntimeError, UnicodeError):
            return _result("unknown" if entered else "not_admitted")
        finally:
            if peer is not None:
                try:
                    peer.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
                peer.close()
            if listener is not None:
                listener.close()
            try:
                if _identity(root) == self._root_identity:
                    _remove(grant, grant_id)
                    _remove(sockpath, sock_id)
            except OSError:
                pass
            self._lock.release()
