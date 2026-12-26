"""Persistent native ordinary-chat pairing, distinct from P7 diagnostics."""
from pathlib import Path
import hashlib,hmac,json,os,secrets,socket,stat,threading,time
from .official_desktop_link import (OfficialDesktopLink,_AcceptedOfficialSession,_Lines,_json,_mac,_pairs,
    _kept_dir,_ID,_TASK,_REQUEST)

_FRAME_BYTES=32*1024*1024

def _ready(root,secret,*,memory=False):
    try:
        fd=os.open(root/("ordinary-memory-ready.json" if memory else "ordinary-ready.json"),os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        try:
            s=os.fstat(fd)
            if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid() or s.st_nlink!=1 or stat.S_IMODE(s.st_mode)!=0o600 or not 0<s.st_size<512:return False
            raw=os.read(fd,513)
            d=json.loads(raw,object_pairs_hook=_pairs)
            if memory:return d=={"kind":"ordinary-memory-ready","ready":True,
                "proof":_mac(secret,["kouwen-ordinary-memory-ready-v1",root.name,True])}
            return d=={"kind":"ordinary-ready","proof":_mac(secret,["kouwen-ordinary-ready-v1",root.name])}
        finally:os.close(fd)
    except (OSError,ValueError,TypeError):return False

class OfficialOrdinaryLink(OfficialDesktopLink):
    """One live original App, fresh signed task per explicit user entry.
    No model/effort/token/time/count policy is imposed on its official Chat.
    """
    def __init__(self,root,secret,process,*,fixture=False,owner_scope_current=None):
        super().__init__(root,secret,process,fixture=fixture)
        self._owner_closed=False;self._busy=False;self._reserved=False;self._last_official=None
        if owner_scope_current is not None and not callable(owner_scope_current):raise ValueError("Invalid selected workspace owner")
        self._owner_scope_current=owner_scope_current or (lambda:True)
        self._reserved_voice=self._handed_voice=None
        self._navigation_completion=None
    def available(self):
        from .dsh import DshGateway
        try:return not self._owner_closed and self._owner_scope_current() is True and _kept_dir(self.root) and not DshGateway._natural_leader_exited(self.process) and _ready(self.root,self.secret)
        except (OSError,RuntimeError,ValueError):return False
    def memory_available(self):return self.available() and _ready(self.root,self.secret,memory=True)
    def can_accept(self):
        with self._lock:return not self._busy and not self._reserved and self.available()
    def reserve(self):
        with self._lock:
            if self._busy or self._reserved or not self.available():return False
            self._cancel.clear();self._scope=None;self.used=True;self._reserved=True
            self._history_binding=self._accepted_session=None;self.session_id=None
            self._reserved_voice=self._handed_voice=None
            return True
    def reserve_voice(self,receipt):
        from .official_ordinary_voice import OrdinaryVoiceReceipt
        if type(receipt) is not OrdinaryVoiceReceipt or receipt.link is not self or not receipt.current():return False
        with self._lock:
            if self._busy or self._reserved or not self.available() or not receipt.claim():return False
            self._cancel.clear();self._scope=None;self.used=True;self._reserved=True
            self._history_binding=self._accepted_session=None;self.session_id=None
            self._reserved_voice=receipt;self._handed_voice=None
            return True
    def voice_handed_off(self,receipt):
        # Exact local wire handoff only, never proof of official acceptance.
        # Do not resurrect a local mic once the real task owns its own Stop.
        return receipt is not None and receipt is self._handed_voice
    def reset(self):
        super().reset()
        with self._lock:self._reserved=False;self._reserved_voice=None
    def close(self):
        with self._lock:self._owner_closed=True
        self.reset()
    def ask(self,owner,request_id,text,admit,*,task_id=None,revision=None,current=None,on_progress=None,root_dispatch=None,**other):
        if (other or not all(map(callable,[admit,current,on_progress])) or type(text) is not str
            or not text.strip() or text.strip()!=text or '\x00' in text or len(text.encode())>8000
            or not _TASK.fullmatch(task_id or '') or not _REQUEST.fullmatch(request_id or '') or type(revision) is not int or revision!=1):
            raise ValueError("Exact fresh ordinary task required")
        root_execution=None;goal=text
        if root_dispatch is not None:
            from .independent_root import RootDispatch
            from .root_intent import RootIntent,RootProposal
            # A separate signed envelope keeps the authenticated incoming
            # user input (and ASR's exact hash) distinct from the root
            # model's derived, actually admitted work goal.
            if (type(root_dispatch) is not RootDispatch or root_dispatch.owner.host.dsh is not self
                    or type(root_dispatch.job.intent) is not RootIntent or type(root_dispatch.proposal) is not RootProposal
                    or root_dispatch.proposal.origin is not root_dispatch.job.intent
                    or root_dispatch.job.intent.text!=text or root_dispatch.proposal.kind not in ("delegate","continue","independent")
                    or not _REQUEST.fullmatch(root_dispatch.job.intent.request_id)
                    or type(root_dispatch.proposal.goal) is not str or not root_dispatch.proposal.goal.strip()
                    or "\x00" in root_dispatch.proposal.goal or len(root_dispatch.proposal.goal.encode())>8000):
                raise ValueError("Exact admitted root execution required")
            goal=root_dispatch.proposal.goal
            root_execution=dict(requestId=root_dispatch.job.intent.request_id,inputHash=hashlib.sha256(text.encode()).hexdigest())
        with self._lock:
            if not self._reserved or self._busy or self._scope is not None or self._cancel.is_set():raise RuntimeError("No ordinary grant")
            voice=self._reserved_voice;self._reserved_voice=None
            if voice is not None and (voice.text!=text or not voice.current()):
                self._reserved=False;self._cancel.set();raise RuntimeError("Retired voice")
            self._busy=True;self._reserved=False;self._scope=(task_id,revision)
            previous=self._last_official
            resume=(previous[2] if previous is not None and previous[:2]==(task_id,revision) else None)
        def valid():return not self._owner_closed and not self._cancel.is_set() and self._owner_scope_current() is True and current() is True
        nonce=secrets.token_hex(32)
        arm=dict(nonce=nonce,taskId=task_id,revision=revision,requestId=request_id,goalHash=hashlib.sha256(goal.encode()).hexdigest(),
                 source="voice" if voice is not None else "text",speech=voice.reference if voice is not None else None,sessionId=resume)
        if root_execution is not None:
            arm["rootExecution"]=root_execution
        arm["mac"]=_mac(self.secret,["kouwen-ordinary-root-execution-v1" if root_execution is not None else "kouwen-ordinary-grant-v1",*arm.values()])
        sockpath=self.root/"ordinary.sock";grant=self.root/"ordinary-grant.json"
        listener=None;peer=None;owned_socket=False;owned_grant=False
        try:
            if not valid() or not self.available():raise RuntimeError("Ordinary owner retired")
            listener=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
            with self._lock:
                if self._cancel.is_set():raise RuntimeError("Retired")
                self._listener=listener
            listener.bind(str(sockpath));owned_socket=True;sockpath.chmod(0o600)
            listener.listen(1);listener.settimeout(.2)
            fd=os.open(grant,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600);owned_grant=True
            with os.fdopen(fd,"wb") as f:f.write(_json(arm))
            # Startup/transport handshake is bounded; no artificial task or session duration.
            until=time.monotonic()+45
            while valid() and time.monotonic()<until:
                try:peer,_=listener.accept();break
                except socket.timeout:continue
            if peer is None:raise RuntimeError("Ordinary companion unavailable")
            with self._lock:
                if self._cancel.is_set():peer.close();raise RuntimeError("Retired")
                self._peer=peer
            listener.close();peer.settimeout(.2)
            if not self._same_peer(peer):raise RuntimeError("Foreign official peer")
            lines=_Lines(peer,valid,max_line=_FRAME_BYTES)
            common=dict(taskId=task_id,revision=revision,requestId=request_id)
            proof=_mac(self.secret,["kouwen-ordinary-task-ready-v1",nonce,task_id,revision,request_id])
            if lines.take(until)!=dict(kind="ordinary-ready",nonce=nonce,proof=proof,**common):raise ValueError("Wrong ordinary ready")
            if not self._same_peer(peer) or not valid() or admit() is not True or not valid():raise RuntimeError("Retired")
            if voice is not None and not voice.current():raise RuntimeError("Retired audio before handoff")
            peer.sendall(_json(dict(kind="ordinary-goal",nonce=nonce,goal=goal,**common))+b"\n")
            if voice is not None:self._handed_voice=voice
            on_progress("handoff")
            sid=None;stage=0
            while valid():
                r=lines.take(float("inf"))
                if type(r.get("revision")) is not int or any(r.get(k)!=v for k,v in common.items()):raise ValueError("Wrong ordinary task receipt")
                kind=r.get("kind");session=r.get("sessionId");keys=set(common)|{"kind","sessionId"}
                if kind=="session" and sid is None and set(r)==keys and isinstance(session,str) and _ID.fullmatch(session):
                    if resume is not None and session!=resume:raise ValueError("Wrong existing official session")
                    sid=session;self.session_id=sid;continue
                if sid is None or session!=sid:raise RuntimeError("Unknown ordinary session")
                if kind=="progress" and set(r)==keys|{"stage"}:
                    if r["stage"]=="input_accepted" and stage==0:
                        stage=1
                        if self._same_peer(peer) and valid():
                            with self._lock:
                                binding=self._history_binding
                                if not self._cancel.is_set() and self._peer is peer and self._scope==(task_id,revision):
                                    observed=binding[2] if binding is not None and binding[0] is owner and binding[1]==request_id else None
                                    self._accepted_session=_AcceptedOfficialSession(self,owner,task_id,revision,request_id,sid,self.is_loopback_fixture,observed)
                        on_progress("sdk_received");continue
                    if r["stage"]=="model_step" and stage==1:
                        stage=2;on_progress("model_step");continue
                if (kind=="ordinary-memory-answer" and set(r)==keys|{"status","text","documented","modelPosts","commandId"}
                    and stage==0 and r["status"] in ("completed","rejected") and r["documented"] is True
                    and type(r["modelPosts"]) is int and r["modelPosts"]==0 and type(r["commandId"]) is str and r["commandId"]
                    and type(r["text"]) is str and r["text"].strip() and len(r["text"].encode())<=_FRAME_BYTES and valid()):
                    # A documented original native command result, not a
                    # model step or an accepted prompt association.
                    on_progress("text_formed")
                    if valid():
                        with self._lock:self._last_official=(task_id,revision,sid)
                        return r["text"]
                if (kind=="ordinary-answer" and set(r) in (keys|{"text","actualTerminal","queueIdleKnown"},keys|{"text","actualTerminal","queueIdleKnown","sessionTitle"})
                    and stage==2 and r["actualTerminal"] is True and r["queueIdleKnown"] is True
                    and type(r["text"]) is str and r["text"].strip() and len(r["text"].encode())<=_FRAME_BYTES and valid()):
                    on_progress("text_formed")
                    if valid():
                        from .official_ordinary_navigation import safe_title
                        with self._lock:
                            self._last_official=(task_id,revision,sid)
                            receipt=self._accepted_session
                            self._navigation_completion=(receipt,r["sessionTitle"] if safe_title(r.get("sessionTitle")) else None) if receipt is not None and "sessionTitle" in r else None
                        return r["text"]
                raise RuntimeError("Unconfirmed ordinary result")
            raise RuntimeError("Retired")
        finally:
            self.reset()
            if owned_socket:sockpath.unlink(missing_ok=True)
            if owned_grant:grant.unlink(missing_ok=True)
            with self._lock:self._busy=False

    def reset_task(self,task_id,revision):
        with self._lock:matches=self._scope==(task_id,revision)
        if matches:self.reset()
