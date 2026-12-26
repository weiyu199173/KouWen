"""Private official-process visual transport.

Only the actual selected root/native Task can bind this transport. The
original ObservedVisionModel and native frame/owner gate control every send.
The official process owns the credential, TLS socket and in-memory image;
Python receives only signed readiness and minimal model output.
"""
from dataclasses import dataclass
from email.message import Message
import hashlib,hmac,json,os,re,secrets,socket,stat,threading,time
from desktop.assistant import delegation
from desktop.assistant.official_root_model import OfficialRootModelLink,_identity,_remove,_take,_pairs
from desktop.assistant.official_desktop_link import _json,_mac
from desktop.assistant.root_intent import RootIntent,RootProposal

_FIXED="https://api.deepseek.com/chat/completions"

def _digest(body):return hashlib.sha256(body if type(body) is bytes else body.encode()).hexdigest()

class OfficialRootVisionLink:
    def __init__(self,root_model):
        if type(root_model) is not OfficialRootModelLink:raise ValueError("exact original root carrier required")
        self.root_model=root_model
        self.ordinary=root_model.ordinary
        self._lock=threading.Lock()

    def ready_status(self):
        if not self.root_model.available():return None
        root=self.ordinary.root
        try:
            fd=os.open(root/"root-visual-ready.json",os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
            try:
                st=os.fstat(fd)
                if not stat.S_ISREG(st.st_mode) or st.st_uid!=os.getuid() or st.st_nlink!=1 or stat.S_IMODE(st.st_mode)!=0o600 or not 0<st.st_size<512:return None
                obj=json.loads(os.read(fd,513),object_pairs_hook=_pairs)
                yes=obj.get("configured")
                if type(yes) is not bool or obj!={"kind":"root-visual-ready","configured":yes,
                    "proof":_mac(self.ordinary.secret,["kouwen-root-visual-ready-v1",root.name,yes])}:return None
                return yes
            finally:os.close(fd)
        except (OSError,ValueError,TypeError,AttributeError):return None

    def available(self):return self.ready_status() is True

    def bind(self,app,task,origin):
        if (type(origin) is not tuple or len(origin)!=2 or type(task) is not delegation.Delegation
                or type(origin[0]) is not RootIntent or type(origin[1]) is not RootProposal
                or origin[1].origin is not origin[0] or not origin[0].visual or origin[1].kind!="visual"
                or origin[1].goal!=task.goal or not delegation.current(app,task) or not self.available()):
            raise PermissionError("exact selected root visual goal required")
        return OfficialVisualReceiver(self,app,task,origin[0],origin[1])

@dataclass(eq=False,repr=False,frozen=True)
class OfficialVisualReceiver:
    link:OfficialRootVisionLink
    app:object
    task:delegation.Delegation
    intent:RootIntent
    proposal:RootProposal

    def model(self,stop,bound,owner_check):
        from desktop.control.model import VisionModel
        from .observed_vision import ObservedVisionModel
        if bound is not self.task or not self.link.available() or not delegation.current(self.app,bound):
            raise PermissionError("original visual task retired")
        transport=OfficialVisionTransport(self,stop.is_set)
        return ObservedVisionModel(VisionModel(provider="deepseek",effort="none",official_visual=transport),
                                   stop.is_set,bound,owner_check,1024)

class OfficialVisionTransport:
    """Exact selected-root adapter, only constructed inside the native capability."""
    def __init__(self,receiver,stopped):
        if type(receiver) is not OfficialVisualReceiver or not callable(stopped):raise ValueError("exact selected visual receiver required")
        self.receiver,self.stopped=receiver,stopped
        self.ordinal=0
    def live(self):
        r=self.receiver
        try:return (not self.stopped() and r.link.available() and delegation.current(r.app,r.task))
        except Exception:return False
    def connection(self,payload):
        if type(payload) is not bytes or not 0<len(payload)<=12*1024*1024 or self.ordinal>=2 or not self.live():
            raise PermissionError("original selected visual receipt retired")
        self.ordinal+=1
        return _OfficialConnection(self,payload,self.ordinal)

class _Reply:
    def __init__(self,body):
        self.status=200
        self.headers=Message();self.headers["Content-Type"]="application/json";self.headers["Content-Length"]=str(len(body))
        self.chunked=False;self.body=body
    def read(self,n):
        body,self.body=self.body[:n],b""
        return body
    def close(self):self.body=b""

class _OfficialConnection:
    def __init__(self,transport,payload,ordinal):
        self.transport,self.payload,self.ordinal=transport,payload,ordinal
        self.link=transport.receiver.link;self.root=self.link.ordinary.root
        self.secret=self.link.ordinary.secret
        self.sock=self.listener=None;self.auto_open=0;self._locked=False
        self._socket_id=self._grant_id=None;self._root_id=None;self._deadline=None
        self._arm=None;self._sent=False
        self.path=self.root/"root-visual.sock";self.grant=self.root/"root-visual-grant.json"
    def _live(self):
        try:return self.transport.live() and (self._root_id is None or self._root_id==_identity(self.root))
        except (OSError,ValueError):return False
    def _peer_current(self):
        return self._live() and self.sock is not None and self.link.ordinary._same_peer(self.sock)
    def connect(self):
        if self._locked or not self.link._lock.acquire(blocking=False):raise PermissionError("visual carrier busy")
        self._locked=True
        try:
            if not self._live():raise PermissionError("visual grant retired")
            self._root_id=_identity(self.root)
            r=self.transport.receiver;t=r.task
            a=dict(kind="root-visual",nonce=secrets.token_hex(32),requestId=secrets.token_hex(12),taskId=t.task_id,revision=t.revision,
                rootRequestId=r.intent.request_id,inputHash=_digest(r.intent.text),goalHash=_digest(t.goal),ordinal=self.ordinal,bodyHash=_digest(self.payload))
            self._fields=list(a.values());a["mac"]=_mac(self.secret,["kouwen-root-visual-grant-v1",*self._fields]);self._arm=a
            self.listener=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM);self.listener.bind(str(self.path));self._socket_id=_identity(self.path)
            self.path.chmod(0o600);self.listener.listen(1);self.listener.settimeout(.2)
            fd=os.open(self.grant,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
            with os.fdopen(fd,"wb") as stream:
                st=os.fstat(stream.fileno());self._grant_id=st.st_dev,st.st_ino;stream.write(_json(a))
            until=time.monotonic()+45
            while self._live() and time.monotonic()<until:
                try:self.sock,_=self.listener.accept();break
                except socket.timeout:pass
            if not self._peer_current():raise PermissionError("original official peer unavailable")
            self.sock.settimeout(.2)
            hello=dict(kind="root-visual-local-ready",nonce=a["nonce"],requestId=a["requestId"],
                proof=_mac(self.secret,["kouwen-root-visual-local-ready-v1",*self._fields]))
            if _take(self.sock,self._peer_current,until)!=hello or not self._peer_current():raise PermissionError("official peer denied")
            # Staging this one authorized image over the local private socket
            # cannot make an external API call. Node first prepares exact TLS.
            before=time.monotonic_ns()
            self.sock.settimeout(2)
            self.sock.sendall(_json(dict(kind="root-visual-body",nonce=a["nonce"],requestId=a["requestId"],payloadJson=self.payload.decode("utf-8")))+b"\n")
            self.sock.settimeout(.2)
            ready=_take(self.sock,self._peer_current,until);after=time.monotonic_ns()
            ns=ready.get("clockNs")
            if (type(ns) is not str or re.fullmatch(r"[0-9]{1,24}",ns) is None or not before<=int(ns)<=after
                    or ready!=dict(kind="root-visual-task-ready",nonce=a["nonce"],requestId=a["requestId"],clockNs=ns,
                       proof=_mac(self.secret,["kouwen-root-visual-task-ready-v1",*self._fields,ns]))
                    or not self._peer_current()):raise PermissionError("original shared monotonic clock or TLS readiness denied")
        except BaseException:
            self.close()
            raise
    def _short_current(self):
        # On one already authenticated connected Unix fd, the physical peer
        # cannot move to a different process. The original linked Stop
        # includes exact durable Task/run/owner veto. Do not repeat the initial
        # route readiness/store proof or query the same task two more times
        # inside the original 50ms non-waiting final transmit aperture.
        try:return (self.sock is not None and not self.transport.stopped()
                    and self._root_id==_identity(self.root))
        except (OSError,ValueError):return False
    def final_admission(self,deadline):
        # Only called by actual ObservedVisionModel.Guard, after both new
        # original owner response and native source frame observation.
        if (type(deadline) not in (int,float) or not time.monotonic()<deadline<=time.monotonic()+.05
                or not self._short_current() or self._deadline is not None):
            raise PermissionError("original native admission expired")
        self._deadline=str(int(deadline*1_000_000_000))
    def request(self,method,path,body,headers):
        if (self._sent or method!="POST" or path!="/chat/completions" or type(body) is not bytes or body!=self.payload
                or headers!={"Content-Type":"application/json"} or self._deadline is None or
                time.monotonic_ns()>=int(self._deadline) or not self._short_current()):
            raise PermissionError("fresh source send denied")
        a=self._arm;self._sent=True
        self.sock.sendall(_json(dict(kind="root-visual-send",nonce=a["nonce"],requestId=a["requestId"],deadlineNs=self._deadline,
            proof=_mac(self.secret,["kouwen-root-visual-send-v1",a["nonce"],a["requestId"],a["bodyHash"],self._deadline])))+b"\n")
        # No further image transfer follows the final short gate.
        self.payload=b""
    def getresponse(self):
        if not self._sent or not self._peer_current():raise PermissionError("visual receipt not authorized")
        a=self._arm
        r=_take(self.sock,self._peer_current)
        body=r.get("bodyJson")
        if (type(body) is not str or not 0<len(body.encode())<=65536
                or r!=dict(kind="root-visual-result",nonce=a["nonce"],requestId=a["requestId"],bodyJson=body,
                    proof=_mac(self.secret,["kouwen-root-visual-result-v1",a["nonce"],a["requestId"],_digest(body)]))
                or not self._peer_current()):raise PermissionError("unknown visual result")
        return _Reply(body.encode())
    def close(self):
        if self.sock is not None:
            try:self.sock.shutdown(socket.SHUT_RDWR)
            except OSError:pass
            self.sock.close();self.sock=None
        if self.listener is not None:self.listener.close();self.listener=None
        try:
            if self._root_id is not None and _identity(self.root)==self._root_id:
                _remove(self.grant,self._grant_id);_remove(self.path,self._socket_id)
        except OSError:pass
        self.payload=b""
        if self._locked:self._locked=False;self.link._lock.release()
