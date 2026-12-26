"""Bounded, explicit local memory command transport in the selected original joint lane.

No model, new archive, provider key or new official task. The first known
original model receipt only selects its Session; a fresh user command signs
a new one-use memory scope. The official owner must separately attest that
its actual CommandRuntime/Agent/profile binding is ready.
"""
from dataclasses import dataclass
import hashlib,hmac,json,os,re,secrets,socket,stat,threading,time,unicodedata
from pathlib import Path
from .official_desktop_link import _Lines,_json,_mac,_pairs,_kept_dir

_READY=("epoch","taskId","revision","originalRequestId","sessionId","device","inode")
_SCOPE=("nonce","expiresAtMs","taskId","revision","requestId","sessionId","goalHash","device","inode")
_PAIR=("nonce","taskId","revision","requestId","sessionId")
_CMD=re.compile(r"cmd-[A-Za-z0-9_-]{1,128}\Z")
_STATUSES={"completed","rejected","not_admitted","unknown"}

def _read(path):
    try:fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    except OSError:return None
    try:
        s=os.fstat(fd)
        if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid() or s.st_nlink!=1 or stat.S_IMODE(s.st_mode)!=0o600 or not 0<s.st_size<=2048:return None
        raw=os.read(fd,2049)
        if len(raw)!=s.st_size:return None
        item=json.loads(raw,object_pairs_hook=_pairs)
        return item if type(item) is dict else None
    except (OSError,ValueError,TypeError):return None
    finally:os.close(fd)

def _signed(item,keys,secret,domain):
    return (type(item.get("mac")) is str and re.fullmatch(r"[a-f0-9]{64}",item["mac"]) is not None and
            hmac.compare_digest(item["mac"],_mac(secret,[domain,*[item[k] for k in keys]])))

@dataclass(frozen=True,slots=True,eq=False,repr=False)
class MemoryTicket:
    proof:object
    operation:str
    text:str
    grant:dict
    deadline:float

class JointMemoryCommand:
    """Per launch, remember exactly one new fact then find it once. No retries."""
    def __init__(self,link,epoch,deadline,selected):
        self.link,self.epoch,self.deadline=link,epoch,deadline
        self.selected=selected
        self.state="waiting_owner";self.ticket=None
        self._cancel=threading.Event();self._socket_lock=threading.Lock()
        self._listener=self._peer=None

    def owner_ready(self,proof):
        if self._cancel.is_set() or proof is None or not _kept_dir(self.link.root) or not self.selected.current() or time.monotonic()>=self.deadline:return False
        r=proof.receipt;dev,ino=map(str,self.selected.identity)
        expected={"kind":"memory-owner-ready","epoch":self.epoch,"taskId":r.task_id,"revision":r.revision,
                  "originalRequestId":r.request_id,"sessionId":r.session_id,"device":dev,"inode":ino}
        item=_read(self.link.root/"memory-owner-ready.json")
        return (item is not None and set(item)==set(expected)|{"mac"} and all(item[k]==v for k,v in expected.items())
                and type(item["revision"]) is int and _signed(item,_READY,self.link.secret,"kouwen-memory-owner-ready-v1"))

    def observe(self,proof):
        if self.state=="waiting_owner" and self.owner_ready(proof):self.state="ready_remember"
        if self.state in ("ready_remember","ready_find") and not self.owner_ready(proof):self.state="unknown"
        return {"state":self.state,"available":self.state in ("ready_remember","ready_find")}

    def reserve(self,proof,text):
        op={"ready_remember":"remember","ready_find":"find"}.get(self.state)
        if op is None or not self.owner_ready(proof) or type(text) is not str or text!=text.strip() or len(text)>405 or re.search(r"[\x00-\x1f\x7f]",text):return None
        if op=="remember":
            m=re.fullmatch(r"(?:请|帮我)?记住([：:\s]*)(.*)",text)
            if m is None:return None
            explicit="：" in m[1] or ":" in m[1]
            body=(m[2] if explicit else re.sub(r"[。！？!?]+$","",m[2])).strip()
            if (not explicit and (re.search(r"[？?]",m[2]) or body in
                ("了","吗","么","了吗","了么","了没","了没有","了没有呢","没","没有","什么","了什么"))
                or not 1<=len(body)<=200 or not any(unicodedata.category(c)[0] in "LNS" for c in body)):return None
        else:
            m=(re.fullmatch(r"(?:请|帮我)?查找(?:并显示)?[：:]\s*(.+)",text) or
               re.fullmatch(r"(?:请)?你还记得(.+?)吗[？?]?",text))
            if m is None or not 2<=len(m[1].strip())<=100:return None
        remaining=min(90.,self.deadline-time.monotonic())
        if remaining<=1:return None
        r=proof.receipt;dev,ino=map(str,self.selected.identity)
        grant={"nonce":secrets.token_hex(32),"expiresAtMs":int(time.time()*1000+remaining*1000),
               "taskId":r.task_id,"revision":r.revision,"requestId":secrets.token_hex(12),"sessionId":r.session_id,
               "goalHash":hashlib.sha256(text.encode()).hexdigest(),"device":dev,"inode":ino}
        grant["mac"]=_mac(self.link.secret,["kouwen-memory-local-v1",*[grant[k] for k in _SCOPE]])
        ticket=MemoryTicket(proof,op,text,grant,time.monotonic()+remaining)
        self.ticket=ticket;self.state="remembering" if op=="remember" else "finding";return ticket

    def settle(self,ticket,result):
        if self.ticket is not ticket:return
        self.ticket=None
        if result=="completed":self.state="ready_find" if ticket.operation=="remember" else "complete"
        else:self.state="unknown"

    def cancel(self):
        self._cancel.set()
        if self.state not in ("complete","unknown"):self.state="closed"
        with self._socket_lock:
            for target in (self._peer,self._listener):
                if target is not None:
                    try:target.shutdown(socket.SHUT_RDWR)
                    except OSError:pass
                    try:target.close()
                    except OSError:pass

    def exchange(self,ticket,current):
        """Private actual peer, signed ready, one goal, actual M0 command receipt."""
        if type(ticket) is not MemoryTicket or self.ticket is not ticket or not callable(current):return "unknown"
        g=ticket.grant;secret=self.link.secret;root=self.link.root
        keys={k:g[k] for k in _PAIR}
        def valid():return not self._cancel.is_set() and time.monotonic()<ticket.deadline and self.selected.current() and current()
        grant_path,sock_path=root/"memory-grant.json",root/"memory.sock"
        listener=peer=None;owned={}
        def keep(path):
            st=path.lstat();owned[path]=(st.st_dev,st.st_ino)
        def send(item):
            peer.sendall(_json(item)+b"\n")
        try:
            if not valid() or not _kept_dir(root):return "unknown"
            if grant_path.exists() or grant_path.is_symlink() or sock_path.exists() or sock_path.is_symlink():return "unknown"
            listener=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
            listener.bind(str(sock_path));keep(sock_path);os.chmod(sock_path,0o600);listener.listen(1);listener.settimeout(.2)
            with self._socket_lock:
                if self._cancel.is_set():return "unknown"
                self._listener=listener
            # Publish only the signed metadata and hash, never the user's fact.
            tmp=root/"memory-grant.tmp"
            fd=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
            with os.fdopen(fd,"wb") as f:
                keep(tmp);f.write(_json(g));f.flush();os.fsync(f.fileno())
            if not valid() or grant_path.exists() or grant_path.is_symlink():return "unknown"
            os.rename(tmp,grant_path);owned[grant_path]=owned.pop(tmp)
            while valid():
                try:peer,_=listener.accept();break
                except socket.timeout:continue
            if peer is None or not valid() or not self.link._same_peer(peer):return "unknown"
            peer.settimeout(.2)
            with self._socket_lock:
                if self._cancel.is_set():return "unknown"
                self._peer=peer
            lines=_Lines(peer,lambda: valid() and self.link._same_peer(peer))
            r=lines.take(ticket.deadline)
            if (set(r)!=set(keys)|{"kind","mac"} or r["kind"]!="memory_ready" or
                any(type(r[k]) is not type(v) or r[k]!=v for k,v in keys.items()) or
                not _signed(r,_PAIR,secret,"kouwen-memory-ready-v1") or not valid()):return "unknown"
            # The exact current peer receives the explicitly chosen command once.
            send(dict(kind="memory_goal",**keys,goal=ticket.text,
                 mac=_mac(secret,["kouwen-memory-goal-v1",*[keys[k] for k in _PAIR],g["goalHash"]])))
            r=lines.take(ticket.deadline)
            extras=("status","modelPosts","commandId","text")
            if (set(r)!=set(keys)|{"kind","mac",*extras} or r["kind"]!="memory_receipt" or
                any(type(r[k]) is not type(v) or r[k]!=v for k,v in keys.items()) or
                r["status"] not in _STATUSES or type(r["modelPosts"]) is not int or r["modelPosts"]!=0 or
                not _signed(r,(*_PAIR,*extras),secret,"kouwen-memory-receipt-v1") or not valid()):return "unknown"
            if r["status"]!="completed":return r["status"]
            if type(r["commandId"]) is not str or not _CMD.fullmatch(r["commandId"]) or type(r["text"]) is not str or not 0<len(r["text"])<=1600:return "unknown"
            return "completed"
        except (OSError,RuntimeError,TypeError,ValueError,KeyError):return "unknown"
        finally:
            with self._socket_lock:self._listener=self._peer=None
            for target in (peer,listener):
                if target is not None:
                    try:target.close()
                    except OSError:pass
            # Only remove files this exchange actually created; never remove
            # foreign paths or an accidentally reused grant.
            for path,identity in owned.items():
                try:
                    st=path.lstat()
                    if (st.st_dev,st.st_ino)==identity:path.unlink()
                except OSError:pass
