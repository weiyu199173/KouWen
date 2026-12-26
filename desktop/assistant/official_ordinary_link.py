"""Persistent native ordinary-chat pairing, distinct from P7 diagnostics."""
from pathlib import Path
import hashlib,hmac,json,os,secrets,socket,sqlite3,stat,threading,time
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
    def __init__(self,root,secret,process,*,fixture=False,owner_scope_current=None,_parent=None):
        super().__init__(root,secret,process,fixture=fixture)
        self._owner_closed=False;self._busy=False;self._reserved=False;self._last_official=None
        if owner_scope_current is not None and not callable(owner_scope_current):raise ValueError("Invalid selected workspace owner")
        self._owner_scope_current=owner_scope_current or (lambda:True)
        self._parent=_parent
        if _parent is not None and (type(_parent) is not OfficialOrdinaryLink or _parent._parent is not None):raise ValueError("invalid parallel owner")
        self._reserved_voice=self._handed_voice=None
        self._navigation_completion=None
        self._wire_lock=threading.RLock();self._wire_common=None;self._wire_stage=0
        self._wire_pending=None;self._wire_retired=set();self._wire_owner=None;self._wire_valid=None;self._wire_progress=None
        self._host_wire_lock_bound=False
    def bind_host_wire_lock(self,lock):
        # One original Host's reentrant lock serializes its zero-wait
        # SQLite current/progress writes. Never hold it across network I/O.
        if type(lock) is not type(threading.RLock()) or self._host_wire_lock_bound or self._busy or self._reserved:return False
        self._wire_lock=lock;self._host_wire_lock_bound=True
        return True
    def available(self):
        from .dsh import DshGateway
        try:return not self._owner_closed and self._owner_scope_current() is True and _kept_dir(self.root) and not DshGateway._natural_leader_exited(self.process) and _ready(self.root,self.secret)
        except (OSError,RuntimeError,ValueError):return False
    def parallel_available(self):
        try:
            if self._parent is not None or not self.available():return False
            fd=os.open(self.root/"ordinary-parallel-ready.json",os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
            try:
                st=os.fstat(fd)
                if not stat.S_ISREG(st.st_mode) or st.st_uid!=os.getuid() or st.st_nlink!=1 or stat.S_IMODE(st.st_mode)!=0o600 or not 0<st.st_size<512:return False
                return json.loads(os.read(fd,513),object_pairs_hook=_pairs)=={"kind":"ordinary-parallel-ready","proof":_mac(self.secret,["kouwen-ordinary-parallel-ready-v1",self.root.name])}
            finally:os.close(fd)
        except (OSError,ValueError,TypeError):return False

    def parallel_link(self,lock):
        if not self.parallel_available():return None
        child=OfficialOrdinaryLink(self.root,self.secret,self.process,fixture=self.is_loopback_fixture,
            owner_scope_current=lambda:self.parallel_available(),_parent=self)
        return child if child.bind_host_wire_lock(lock) else None

    def _root_transport(self):return self._parent or self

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
        if type(receipt) is not OrdinaryVoiceReceipt or receipt.link is not self._root_transport() or not receipt.current():return False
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
    def amendable(self,task,request_id):
        with self._wire_lock:
            c=self._wire_common
            return (self._busy and not self._cancel.is_set() and self._peer is not None and self._wire_stage in (1,2)
                    and self._wire_pending is None and c==dict(taskId=task.task_id,revision=task.revision,requestId=request_id)
                    and isinstance(self.session_id,str) and _ID.fullmatch(self.session_id) is not None
                    and self._wire_valid is not None and self._wire_valid() is True)

    def prepare_amendment(self,task,request_id,owner,new_request,dispatch,transition):
        """Accepted local current input on the actual same duplex peer, not
        proof of remote dispatch. The caller holds the original Host lock.
        The wire lock prevents a reader from observing a half-revised CAS.
        """
        from .independent_root import RootDispatch
        from .official_ordinary_voice import OrdinaryVoiceReceipt
        from .task_history import Observation,_request_stamp
        transition_started=False
        try:
            job=dispatch.job
            if (type(dispatch) is not RootDispatch or dispatch.owner.host.dsh is not self._root_transport()
                or dispatch.proposal.origin is not job.intent or job.previous is not task
                or dispatch.proposal.kind not in ("continue","revise") or not callable(transition)
                or not _REQUEST.fullmatch(new_request) or new_request==request_id):return False
            goal=dispatch.proposal.goal;text=job.intent.text;voice=job.voice
            if (type(goal) is not str or not goal.strip() or goal.strip()!=goal or "\x00" in goal
                    or len(goal.encode())>8000 or type(text) is not str or not text):return False
            if voice is not None and (type(voice) is not OrdinaryVoiceReceipt or voice.link is not self._root_transport() or voice.text!=text or not voice.current()):return False
            mode="steer" if dispatch.proposal.kind=="revise" else "queue"
            with self._wire_lock:
                if not self.amendable(task,request_id) or self._wire_owner is not owner or not self._same_peer(self._peer):return False
                # Claim the original complete voice once, never re-transcribe.
                if voice is not None and not voice.claim():return False
                transition_started=True
                actual,ticket=transition(mode)
                if (actual is None or actual.task_id!=task.task_id or actual.revision!=task.revision+(mode=="steer")
                    or actual.backend_only is not task.backend_only):
                    self.reset();return False
                prior=dict(self._wire_common)
                common=dict(taskId=actual.task_id,revision=actual.revision,requestId=new_request)
                arm=dict(kind="ordinary-amend",nonce=secrets.token_hex(32),taskId=actual.task_id,priorRevision=task.revision,
                    revision=actual.revision,requestId=new_request,sessionId=self.session_id,mode=mode,
                    goalHash=hashlib.sha256(goal.encode()).hexdigest(),source="voice" if voice is not None else "text",
                    speech=voice.reference if voice is not None else None,
                    rootExecution=dict(requestId=job.intent.request_id,inputHash=hashlib.sha256(text.encode()).hexdigest()))
                arm["goal"]=goal
                arm["mac"]=_mac(self.secret,["kouwen-ordinary-active-amend-v1",*list(arm.values())[:-1]])
                self._wire_retired.add((prior["taskId"],prior["revision"],prior["requestId"]))
                self._wire_common=common;self._wire_stage=0;self._wire_pending=(mode,task.revision)
                peer=self._peer
                with self._lock:
                    self._scope=(actual.task_id,actual.revision);self._accepted_session=None
                    self._history_binding=((owner,new_request,ticket) if type(ticket) is Observation and ticket.task is actual
                        and ticket.official_request_stamp==_request_stamp(new_request) and ticket.kind=="text"
                        and ticket.receiver==("local_fixture" if self.is_loopback_fixture else "deepseek") else None)
            # No socket send under Host.lock. A new onset, Stop, or lost owner
            # after the local CAS retires this unsent/unknown input, no replay.
            def send_control():
                try:
                    with self._wire_lock:
                        if self._wire_common!=common or self._peer is not peer or self._wire_valid is None or not self._wire_valid() or not self._same_peer(peer):raise RuntimeError("retired amendment")
                        if voice is not None and not voice.current():raise RuntimeError("retired voice")
                    peer.sendall(_json(arm)+b"\n")
                    if voice is not None:self._handed_voice=voice
                    # Do not race a second Host history writer from this
                    # send worker. Actual signed acceptance proves handoff;
                    # the owning reader records handoff then sdk_received.
                except Exception:self.reset_task(actual.task_id,actual.revision)
            threading.Thread(target=send_control,name="kw-ordinary-amend",daemon=True).start()
            return True
        except (AttributeError,TypeError,ValueError,OSError,RuntimeError,sqlite3.Error):
            if transition_started:self.reset()
            return False

    def reset(self):
        super().reset()
        with self._wire_lock:
            self._wire_common=None;self._wire_stage=0;self._wire_pending=None;self._wire_retired.clear()
            self._wire_owner=None;self._wire_valid=None;self._wire_progress=None
        with self._lock:self._reserved=False;self._reserved_voice=None
    def close(self):
        with self._lock:self._owner_closed=True
        self.reset()
    def ask(self,owner,request_id,text,admit,*,task_id=None,revision=None,current=None,on_progress=None,root_dispatch=None,on_wire_progress=None,**other):
        if (other or not all(map(callable,[admit,current,on_progress])) or type(text) is not str
            or not text.strip() or text.strip()!=text or '\x00' in text or len(text.encode())>8000
            or not _TASK.fullmatch(task_id or '') or not _REQUEST.fullmatch(request_id or '') or type(revision) is not int or revision<1 or revision!=1 and root_dispatch is None):
            raise ValueError("Exact fresh ordinary task required")
        root_execution=None;goal=text
        if root_dispatch is not None:
            from .independent_root import RootDispatch
            from .root_intent import RootIntent,RootProposal
            # A separate signed envelope keeps the authenticated incoming
            # user input (and ASR's exact hash) distinct from the root
            # model's derived, actually admitted work goal.
            if (type(root_dispatch) is not RootDispatch or root_dispatch.owner.host.dsh is not self._root_transport()._root_transport()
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
        def valid():
            with self._wire_lock:return not self._owner_closed and not self._cancel.is_set() and self._owner_scope_current() is True and current() is True
        def emit_progress(stage,common):
            if callable(on_wire_progress):on_wire_progress(stage,common["requestId"])
            else:on_progress(stage)
        with self._wire_lock:
            self._wire_common=dict(taskId=task_id,revision=revision,requestId=request_id)
            self._wire_owner=owner;self._wire_valid=valid;self._wire_progress=emit_progress
            self._wire_stage=0;self._wire_pending=None;self._wire_retired.clear()
        nonce=secrets.token_hex(32)
        arm=dict(nonce=nonce,taskId=task_id,revision=revision,requestId=request_id,goalHash=hashlib.sha256(goal.encode()).hexdigest(),
                 source="voice" if voice is not None else "text",speech=voice.reference if voice is not None else None,sessionId=resume)
        if root_execution is not None:
            arm["rootExecution"]=root_execution
        arm["mac"]=_mac(self.secret,["kouwen-ordinary-root-execution-v1" if root_execution is not None else "kouwen-ordinary-grant-v1",*arm.values()])
        if self._parent is None:
            sockpath=self.root/"ordinary.sock";grant=self.root/"ordinary-grant.json"
        else:
            from .backend_registry import lane_names
            names=lane_names(task_id,request_id,nonce)
            if not names or root_execution is None:raise RuntimeError("unbound parallel task")
            sockpath=self.root/names["socket"];grant=self.root/names["grant"]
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
            emit_progress("handoff",common)
            sid=None
            while valid():
                r=lines.take(float("inf"))
                with self._wire_lock:
                    expected=self._wire_common
                    wire=(r.get("taskId"),r.get("revision"),r.get("requestId"))
                    if type(r.get("revision")) is not int or expected is None:raise ValueError("Wrong ordinary task receipt")
                    if wire in self._wire_retired:
                        if r.get("sessionId")!=sid:raise ValueError("Foreign retired session")
                        continue  # exact old reply never published after local admission
                    if any(r.get(k)!=v for k,v in expected.items()):raise ValueError("Wrong ordinary task receipt")
                    kind=r.get("kind");session=r.get("sessionId");keys=set(expected)|{"kind","sessionId"}
                    stage=self._wire_stage
                    if kind=="session" and sid is None and set(r)==keys and isinstance(session,str) and _ID.fullmatch(session):
                        if resume is not None and session!=resume:raise ValueError("Wrong existing official session")
                        sid=session;self.session_id=sid;continue
                    if sid is None or session!=sid:raise RuntimeError("Unknown ordinary session")
                    amendment=(kind=="ordinary-amend-accepted" and self._wire_pending is not None and
                        set(r)==keys|{"mode","priorRevision"} and (r["mode"],r["priorRevision"])==self._wire_pending)
                    if (amendment or kind=="progress" and set(r)==keys|{"stage"} and r["stage"]=="input_accepted" and self._wire_pending is None) and stage==0:
                        self._wire_stage=1;self._wire_pending=None
                        if self._same_peer(peer) and valid():
                            with self._lock:
                                binding=self._history_binding
                                if not self._cancel.is_set() and self._peer is peer and self._scope==(expected["taskId"],expected["revision"]):
                                    observed=binding[2] if binding is not None and binding[0] is owner and binding[1]==expected["requestId"] else None
                                    self._accepted_session=_AcceptedOfficialSession(self,owner,expected["taskId"],expected["revision"],expected["requestId"],sid,self.is_loopback_fixture,observed)
                        # Any received acceptance necessarily follows handoff,
                        # even if the separate local send thread was delayed.
                        progress_event="sdk_received";result=None
                    elif kind=="progress" and set(r)==keys|{"stage"} and r["stage"]=="model_step" and stage==1:
                        self._wire_stage=2;progress_event="model_step";result=None
                    elif (kind=="ordinary-memory-answer" and set(r)==keys|{"status","text","documented","modelPosts","commandId"}
                        and stage==0 and self._wire_pending is None and r["status"] in ("completed","rejected") and r["documented"] is True
                        and type(r["modelPosts"]) is int and r["modelPosts"]==0 and type(r["commandId"]) is str and r["commandId"]
                        and type(r["text"]) is str and r["text"].strip() and len(r["text"].encode())<=_FRAME_BYTES and valid()):
                        progression="text_formed";progress_event=progression;result=r["text"]
                    elif (kind=="ordinary-answer" and set(r) in (keys|{"text","actualTerminal","queueIdleKnown"},keys|{"text","actualTerminal","queueIdleKnown","sessionTitle"})
                        and stage==2 and r["actualTerminal"] is True and r["queueIdleKnown"] is True
                        and type(r["text"]) is str and r["text"].strip() and len(r["text"].encode())<=_FRAME_BYTES and valid()):
                        # Terminal receipt closes admission for further active
                        # control before publication, under the same lock.
                        self._wire_stage=3;progress_event="text_formed";result=r["text"]
                    else:raise RuntimeError("Unconfirmed ordinary result")
                if progress_event=="sdk_received":emit_progress("handoff",expected)
                emit_progress(progress_event,expected)
                if result is not None:
                    with self._wire_lock:
                        if self._wire_common==expected and valid():
                            from .official_ordinary_navigation import safe_title
                            with self._lock:
                                self._last_official=(expected["taskId"],expected["revision"],sid)
                                receipt=self._accepted_session
                                self._navigation_completion=(receipt,r["sessionTitle"] if safe_title(r.get("sessionTitle")) else None) if receipt is not None and "sessionTitle" in r else None
                            return result
            raise RuntimeError("Retired")
        finally:
            self.reset()
            if owned_socket:sockpath.unlink(missing_ok=True)
            if owned_grant:grant.unlink(missing_ok=True)
            with self._lock:self._busy=False

    def reset_task(self,task_id,revision):
        with self._lock:matches=self._scope==(task_id,revision)
        if matches:self.reset()
