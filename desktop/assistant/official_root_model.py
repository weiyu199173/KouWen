"""Private independent-root model lane on the existing official ordinary pair.

No key lookup, network client, DSH task, provider selection or storage here.
The only disclosed data is the exact current Host RootIntent wire.
"""
import hashlib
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
from .root_intent import RootIntent

_CAP = 1048576
_HEX = re.compile(r"[a-f0-9]{64}\Z")


def _result(status):
    return {"kind": "root-model-text", "status": status}


def _ready(root, secret):
    try:
        fd = os.open(root / "root-model-ready.json", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        try:
            st = os.fstat(fd)
            if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or st.st_nlink != 1 or stat.S_IMODE(st.st_mode) != 0o600 or not 0 < st.st_size < 512:
                return False
            raw = json.loads(os.read(fd, 513), object_pairs_hook=_pairs)
            return raw == {"kind": "root-model-ready", "proof": _mac(secret, ["kouwen-root-model-ready-v1", root.name])}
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
        if b"\n" in buf:
            if buf.count(b"\n") != 1 or not buf.endswith(b"\n"):
                raise ValueError("extra root frame")
            obj = json.loads(bytes(buf[:-1]), object_pairs_hook=_pairs)
            if type(obj) is not dict:
                raise ValueError("invalid root frame")
            return obj
    raise RuntimeError("root scope retired")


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
            arm = dict(nonce=nonce, requestId=request_id, payloadHash=digest,
                       mac=_mac(secret, ["kouwen-root-model-grant-v1", *values]))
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
                    or ret["status"] not in ("completed","unknown","not_admitted")
                    or type(ret["text"]) is not str or not isinstance(ret["proof"], str)
                    or not _HEX.fullmatch(ret["proof"])
                    or (ret["status"] == "completed") != bool(ret["text"].strip())
                    or len(ret["text"].encode()) > 262144):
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
