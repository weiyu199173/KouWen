"""One explicit original Host text delegation to its paired official Desktop.

No key, alternative model runtime, owner cookie, device or external HTTP
client in this process. Only the installed companion's bounded local channel.
"""
from dataclasses import dataclass
from pathlib import Path
import hashlib,hmac,json,os,re,secrets,socket,stat,struct,threading,time

_MODEL="deepseek-flash"
_PROVIDER="deepseek-official"
_LIMIT=1024
_FIELDS=("nonce","expiresAtMs","taskId","revision","requestId","goalHash","provider","model","maxTokens","reasoningEffort")
_ID=re.compile(r"session-[0-9a-f]{32}\Z")
_TASK=re.compile(r"[a-f0-9]{32}\Z")
_REQUEST=re.compile(r"[a-f0-9]{24}\Z")
_HEX64=re.compile(r"[a-f0-9]{64}\Z")


def _json(value):return json.dumps(value,ensure_ascii=False,separators=(",",":")).encode("utf-8")
def _mac(key,values):return hmac.new(bytes.fromhex(key),_json(values),hashlib.sha256).hexdigest()
def _kept_dir(path):
    try:
        s=path.lstat()
        return path.is_absolute() and path.resolve()==path and stat.S_ISDIR(s.st_mode) and s.st_uid==os.getuid() and stat.S_IMODE(s.st_mode)==0o700
    except OSError:return False

def _pairs(pairs):
    result={}
    for k,v in pairs:
        if k in result:raise ValueError("Duplicate companion field")
        result[k]=v
    return result


class _Lines:
    def __init__(self,conn,valid):
        self.conn=conn;self.valid=valid;self.buffer=bytearray()
    def take(self,deadline):
        while self.valid() and time.monotonic()<deadline:
            i=self.buffer.find(b"\n")
            if i>=0:
                raw=bytes(self.buffer[:i]);del self.buffer[:i+1]
                if not 0<len(raw)<=24576:raise ValueError("Invalid companion line")
                value=json.loads(raw,object_pairs_hook=_pairs)
                if type(value) is not dict:raise ValueError("Invalid companion receipt")
                return value
            if len(self.buffer)>24576:raise ValueError("Oversize companion reply")
            try:chunk=self.conn.recv(4096)
            except socket.timeout:continue
            if not chunk:raise RuntimeError("Official companion disconnected")
            self.buffer.extend(chunk)
        raise RuntimeError("Companion scope expired")


class OfficialDesktopLink:
    """Interface expected by the original Host's text-only delegation lane."""
    is_loopback_fixture=False
    is_team_fixture=False
    is_team_mode=False
    restarted=False
    def __init__(self,root,secret,process,*,fixture=False):
        self.root=Path(root);self.secret=secret;self.process=process
        if not _kept_dir(self.root) or not _HEX64.fullmatch(secret):raise ValueError("Invalid private pairing")
        self.is_loopback_fixture=fixture is True
        self._lock=threading.Lock();self._cancel=threading.Event();self._listener=self._peer=None
        self._scope=None;self.used=False;self.session_id=None;self.model_posts=0
    def _same_peer(self,peer):
        from .dsh import DshGateway
        try:
            pid,uid,_=struct.unpack("3i",peer.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
            leader=self.process.pid
            return (pid>0 and pid!=leader and uid==os.getuid() and not DshGateway._natural_leader_exited(self.process)
                    and os.getpgid(leader)==os.getsid(leader)==leader and os.getpgid(pid)==os.getsid(pid)==leader)
        except (OSError,RuntimeError,ValueError):return False
    def reserve(self):
        with self._lock:
            if self.used or self._cancel.is_set():return False
            self.used=True;return True
    def reset(self):
        # Revoke this local channel, NOT the running official Desktop or other
        # user sessions. No network or shared process signal.
        with self._lock:
            self._cancel.set();targets=(self._listener,self._peer);self._listener=self._peer=None
        for target in targets:
            if target is not None:
                try:target.shutdown(socket.SHUT_RDWR)
                except OSError:pass
                try:target.close()
                except OSError:pass
    def reset_task(self,task_id,revision):
        with self._lock:matches=self._scope==(task_id,revision)
        if matches:self.reset()
    def ask(self,owner,request_id,text,admit,*,task_id=None,revision=None,current=None,on_progress=None,**other):
        if (other or not callable(admit) or not callable(current) or not callable(on_progress)
                or type(text) is not str or not 0<len(text)<=2000 or text.strip()!=text or "\x00" in text
                or not _TASK.fullmatch(task_id or "") or not _REQUEST.fullmatch(request_id or "") or revision!=1):
            raise ValueError("Exact one fresh text task required")
        with self._lock:
            if not self.used or self._scope is not None or self._cancel.is_set():raise RuntimeError("No companion text grant")
            self._scope=(task_id,revision)
        def valid():return not self._cancel.is_set() and current() is True
        if not valid():raise RuntimeError("Retired")
        nonce=secrets.token_hex(32);deadline=time.monotonic()+65
        arm={"nonce":nonce,"expiresAtMs":int(time.time()*1000)+90000,"taskId":task_id,"revision":revision,
             "requestId":request_id,"goalHash":hashlib.sha256(text.encode()).hexdigest(),"provider":_PROVIDER,"model":_MODEL,
             "maxTokens":_LIMIT,"reasoningEffort":"off"}
        arm["mac"]=_mac(self.secret,["kouwen-grant-v2",*(arm[k] for k in _FIELDS)])
        listener=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
        try:
            with self._lock:
                if self._cancel.is_set():raise RuntimeError("Retired")
                self._listener=listener
            listener.bind(str(self.root/"bridge.sock"));(self.root/"bridge.sock").chmod(0o600)
            listener.listen(1);listener.settimeout(.2)
            # The grant is published only after actual local task acceptance,
            # contains no raw text, and is authenticated per launch.
            fd=os.open(self.root/"grant.tmp",os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
            with os.fdopen(fd,"wb") as stream:stream.write(_json(arm))
            os.replace(self.root/"grant.tmp",self.root/"grant.json")
            peer=None
            while valid() and time.monotonic()<deadline:
                try:peer,_=listener.accept();break
                except socket.timeout:continue
            if peer is None:raise RuntimeError("Official companion not ready")
            with self._lock:
                if self._cancel.is_set():peer.close();raise RuntimeError("Retired")
                self._peer=peer
            listener.close();peer.settimeout(.2)
            if not self._same_peer(peer):raise RuntimeError("Foreign official peer")
            lines=_Lines(peer,valid)
            ready=lines.take(deadline)
            expected={"kind":"ready","taskId":task_id,"revision":revision,"requestId":request_id,"nonce":nonce,
                      "protocol":"kouwen-text-v2","proof":_mac(self.secret,["kouwen-ready-v2",nonce,task_id,revision,request_id])}
            if set(ready)!=set(expected) or any(ready[k]!=expected[k] for k in expected):raise ValueError("Wrong companion ready")
            if not self._same_peer(peer) or not valid() or admit() is not True or not valid():raise RuntimeError("Retired")
            peer.sendall(_json(dict(kind="goal",nonce=nonce,taskId=task_id,revision=revision,requestId=request_id,goal=text))+b"\n")
            on_progress("handoff")
            session=None;stage=0
            while valid():
                r=lines.take(deadline)
                if any(r.get(k)!=v for k,v in (("taskId",task_id),("revision",revision),("requestId",request_id))):
                    raise ValueError("Wrong companion task receipt")
                kind=r.get("kind");sid=r.get("sessionId")
                common={"taskId","revision","requestId","kind","sessionId"}
                if kind=="session" and session is None and set(r)==common and isinstance(sid,str) and _ID.fullmatch(sid):
                    session=sid;self.session_id=sid;continue
                if session is None or sid!=session:raise ValueError("Wrong official session receipt")
                if kind=="progress" and set(r)==common|{"stage"}:
                    if r["stage"]=="input_accepted" and stage==0:stage=1;on_progress("sdk_received");continue
                    if r["stage"]=="model_step" and stage==1:stage=2;on_progress("model_step");continue
                if (kind=="answer" and set(r)==common|{"text","actualTerminal","queueIdleKnown","modelPosts"}
                    and r["actualTerminal"] is True and r["queueIdleKnown"] is True and type(r["modelPosts"]) is int and r["modelPosts"]==1
                    and stage==2 and type(r["text"]) is str and r["text"].strip() and len(r["text"].encode())<=16384 and valid()):
                    self.model_posts=1;on_progress("text_formed")
                    if valid():return r["text"]
                raise RuntimeError("Unconfirmed official companion result")
            raise RuntimeError("Retired")
        finally:
            self.reset()
