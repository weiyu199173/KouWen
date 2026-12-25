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
_DIAGNOSTIC_STAGES=(
    "goal_decode","workspace_validate","workspace_create","workspace_identity",
    "session_create","created_session_id","created_workspace_membership","created_preset",
    "agent_resolve","agent_identity","model_select","session_list","follow_open",
    "follow_identity","session_publish","route_recheck","prompt_dispatch","prompt_receipt",
    "observe_events","terminal_idle","answer_publish")
_DIAGNOSTIC_FIELDS=("stage","terminal","promptInvoked","promptAccepted","preparedRequests",
                    "llmStreams","preparedWire","ownedPostAttempts","fenceIntact","requestGate","streamGate")
_REQUEST_GATES=("not_reached","scope_denied","original_prepare","original_failed","scope_retired","provider_denied",
                "model_denied","reasoning_denied","route_denied","admitted")
_STREAM_GATES=("not_reached","scope_denied","identity_denied","provider_denied","model_denied","token_denied",
               "reasoning_denied","purpose_denied","signal_denied","tools_denied","system_denied","media_denied",
               "tool_history_denied","messages_denied","goal_denied","message_size_denied","wire_fence_denied",
               "route_or_current_denied","admitted")

def checked_diagnostic(receipt,previous=None):
    # Already authenticated exact task channel. Never treat these local
    # counters as the official provider's billing/request receipt.
    if set(receipt)!=set(_DIAGNOSTIC_FIELDS)|{"kind","taskId","revision","requestId"} or receipt.get("kind")!="diagnostic":
        raise ValueError("Unknown diagnostic fields")
    d={k:receipt[k] for k in _DIAGNOSTIC_FIELDS}
    if d["stage"] not in _DIAGNOSTIC_STAGES or any(type(d[k]) is not bool for k in ("terminal","promptInvoked","promptAccepted","fenceIntact")):
        raise ValueError("Unknown diagnostic shape")
    if d["requestGate"] not in _REQUEST_GATES or d["streamGate"] not in _STREAM_GATES:
        raise ValueError("Unknown gate reason")
    counts=[d[k] for k in ("preparedRequests","llmStreams","preparedWire","ownedPostAttempts")]
    if any(type(x) is not int or x not in (0,1) for x in counts) or counts!=sorted(counts,reverse=True):
        raise ValueError("Unknown diagnostic counts")
    if not d["promptInvoked"] and (d["promptAccepted"] or any(counts)):
        raise ValueError("Uninvoked prompt contradiction")
    if previous is not None:
        if previous["terminal"] or _DIAGNOSTIC_STAGES.index(d["stage"])<_DIAGNOSTIC_STAGES.index(previous["stage"]):
            raise ValueError("Reordered diagnostic")
        if any(previous[k]>d[k] for k in ("promptInvoked","promptAccepted","preparedRequests","llmStreams","preparedWire","ownedPostAttempts")):
            raise ValueError("Diagnostic count regressed")
    return d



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
    def __init__(self,root,secret,process,*,fixture=False,voice_preview=False,visual_fixture=False):
        self.root=Path(root);self.secret=secret;self.process=process
        if not _kept_dir(self.root) or not _HEX64.fullmatch(secret):raise ValueError("Invalid private pairing")
        if (type(voice_preview) is not bool or type(visual_fixture) is not bool
                or visual_fixture and (fixture is not True or voice_preview)):
            raise ValueError("Invalid companion preview mode")
        self.visual_fixture=visual_fixture
        self._visual_parent=self._visual_ticket=None
        self.is_loopback_fixture=fixture is True
        self.voice_preview=voice_preview
        self._lock=threading.Lock();self._cancel=threading.Event();self._listener=self._peer=None
        self._scope=None;self.used=False;self.session_id=None;self.model_posts=0;self.diagnostic=None
        self._voice_approval=self._voice_owner=None
        self._speech_listener=self._speech_peer=None;self._speech_used=False
        self._voice_receipt=self._voice_task_ticket=None
    def bind_visual_host(self,host,task,turn,owner):
        # Original accepted LocalReply before its ask worker starts. Binding
        # is not a Scope grant, nor permission to construct an actual device.
        from desktop.assistant.official_visual_pair import VisualParent
        with self._lock:
            if (not self.visual_fixture or self._cancel.is_set() or not self.used
                    or self._scope is not None or self._visual_parent is not None
                    or not host._dsh_paired_visual_fixture or host.dsh is not self
                    or host._dsh_task is not task or host._local_reply is not turn
                    or host.assistant is not owner[0] or task.revision!=1):
                return False
            self._visual_parent=VisualParent(host,task,turn,owner,host._visual_selection)
            return True

    def visual_for(self,host,task):
        ticket=self._visual_ticket
        return ticket if ticket is not None and ticket.for_host(host,task) else None

    def bind_voice_approval(self,approval,owner):
        from .ordinary_audio_consent import OrdinaryAudioApproval
        with self._lock:
            if (not self.voice_preview or self._cancel.is_set() or self.used or self._voice_approval is not None
                    or type(approval) is not OrdinaryAudioApproval or not approval.official_desktop
                    or approval.real is self.is_loopback_fixture or approval._desktop_link is not self
                    or approval._owner is not owner or type(owner) is not object):return False
            self._voice_approval,self._voice_owner=approval,owner
            return True
    def voice_approval_current(self,approval,owner):
        # Identity only. The original approval owns its local veto/deadline.
        # Actual text/ASR wire boundaries retain their own cancellation.
        return (self.voice_preview and self._voice_approval is approval and self._voice_owner is owner)

    def wait_voice_provider(self,timeout=45.):
        """Read only this paired launch's availability fact, never a grant."""
        if not self.voice_preview or not _kept_dir(self.root):return None
        deadline=time.monotonic()+min(45.,max(0.,timeout))
        path=self.root/"speech-provider-status.json"
        while not self._cancel.is_set() and time.monotonic()<deadline:
            try:
                fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
            except FileNotFoundError:
                self._cancel.wait(.10);continue
            except OSError:return None
            try:
                s=os.fstat(fd)
                if (not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid() or s.st_nlink!=1
                        or stat.S_IMODE(s.st_mode)!=0o600 or not 0<s.st_size<=512):return None
                body=os.read(fd,513)
                if len(body)!=s.st_size:return None
                item=json.loads(body,object_pairs_hook=_pairs)
                if (type(item) is not dict or set(item)!={"kind","ready","proof"}
                        or item["kind"]!="speech-provider-status" or type(item["ready"]) is not bool
                        or not isinstance(item["proof"],str)):return None
                expected=_mac(self.secret,["kouwen-speech-provider-status-v1",item["ready"]])
                if not hmac.compare_digest(item["proof"],expected) or self._cancel.is_set():return None
                return item["ready"]
            except (OSError,ValueError,TypeError):return None
            finally:os.close(fd)
        return None

    def _same_peer(self,peer):
        from .dsh import DshGateway
        try:
            pid,uid,_=struct.unpack("3i",peer.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
            leader=self.process.pid
            return (pid>0 and pid!=leader and uid==os.getuid() and not DshGateway._natural_leader_exited(self.process)
                    and os.getpgid(leader)==os.getsid(leader)==leader and os.getpgid(pid)==os.getsid(pid)==leader)
        except (OSError,RuntimeError,ValueError):return False
    def can_accept(self):
        """Local unused one-shot grant; never evidence of provider readiness."""
        with self._lock:return not self.voice_preview and not self.used and not self._cancel.is_set()
    def reserve(self):
        with self._lock:
            if self.voice_preview or self.used or self._cancel.is_set():return False
            self.used=True;return True
    def reserve_voice(self,receipt):
        from .ordinary_asr_official import OrdinaryAudioTranscript
        with self._lock:
            if (not self.voice_preview or self.used or self._cancel.is_set()
                    or type(receipt) is not OrdinaryAudioTranscript or receipt is not self._voice_receipt
                    or receipt.final is not True):return False
            self.used=True;return True
    def bind_voice_task(self,task_id,revision,request_id):
        from .official_desktop_speech import OfficialVoiceTaskTicket
        with self._lock:
            if (not self.voice_preview or not self.used or self._cancel.is_set() or self._voice_receipt is None
                    or self._voice_task_ticket is not None or not _TASK.fullmatch(task_id or "")
                    or type(revision) is not int or revision!=1 or not _REQUEST.fullmatch(request_id or "")):return None
            self._voice_task_ticket=OfficialVoiceTaskTicket(self,(task_id,revision,request_id),
                hashlib.sha256(self._voice_receipt.text.encode()).hexdigest())
            return self._voice_task_ticket
    def reset(self):
        # Revoke this local channel, NOT the running official Desktop or other
        # user sessions. No network or shared process signal.
        with self._lock:
            self._cancel.set();targets=(self._listener,self._peer,self._speech_listener,self._speech_peer)
            if self._visual_ticket is not None:self._visual_ticket.close()
            self._listener=self._peer=self._speech_listener=self._speech_peer=None
            self._voice_receipt=None
        for target in targets:
            if target is not None:
                try:target.shutdown(socket.SHUT_RDWR)
                except OSError:pass
                try:target.close()
                except OSError:pass
    def reset_task(self,task_id,revision):
        with self._lock:matches=self._scope==(task_id,revision)
        if matches:self.reset()
    def _prepare_ask(self,owner,request_id,text,admit,*,task_id=None,revision=None,current=None,on_progress=None,**other):
        if (other or not callable(admit) or not callable(current) or not callable(on_progress)
                or type(text) is not str or not 0<len(text)<=2000 or text.strip()!=text or "\x00" in text
                or not _TASK.fullmatch(task_id or "") or not _REQUEST.fullmatch(request_id or "") or revision!=1):
            raise ValueError("Exact one fresh text task required")
        with self._lock:
            if not self.used or self._scope is not None or self._cancel.is_set():raise RuntimeError("No companion text grant")
            if self.voice_preview:
                ticket=self._voice_task_ticket
                if (ticket is None or ticket.scope!=(task_id,revision,request_id)
                        or ticket.goal_hash!=hashlib.sha256(text.encode()).hexdigest()):raise RuntimeError("No exact speech task grant")
            if self.visual_fixture:
                p=self._visual_parent
                if (p is None or p.owner is not owner or p.task.task_id!=task_id
                        or p.task.revision!=revision or p.turn.id!=request_id):
                    raise RuntimeError("Missing exact visual fixture parent")
            self._scope=(task_id,revision)
        def valid():return not self._cancel.is_set() and current() is True
        if not valid():raise RuntimeError("Retired")
        nonce=secrets.token_hex(32);deadline=time.monotonic()+65
        arm={"nonce":nonce,"expiresAtMs":int(time.time()*1000)+90000,"taskId":task_id,"revision":revision,
             "requestId":request_id,"goalHash":hashlib.sha256(text.encode()).hexdigest(),"provider":_PROVIDER,"model":_MODEL,
             "maxTokens":_LIMIT,"reasoningEffort":"off"}
        arm["mac"]=_mac(self.secret,["kouwen-grant-v2",*(arm[k] for k in _FIELDS)])
        return valid,nonce,deadline,arm
    def ask(self,owner,request_id,text,admit,*,task_id=None,revision=None,current=None,on_progress=None,**other):
        valid,nonce,deadline,arm=self._prepare_ask(owner,request_id,text,admit,task_id=task_id,
            revision=revision,current=current,on_progress=on_progress,**other)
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
            return self._serve_peer(peer,valid,nonce,deadline,task_id,revision,request_id,text,
                                    admit,on_progress,self._same_peer)
        finally:
            self._finish_ask()

    def _finish_ask(self):
        # Only the ask worker uses this. Local Stop/reset itself always
        # closes immediately and never awaits a Host/SQLite/device lock.
        # Avoid racing our own text-failure projection with the scoped
        # input receipt after revoking the actual pair. Unknown completion
        # stays unknown; no retry or claim of physical release.
        ticket=self._visual_ticket
        self.reset()
        if self.visual_fixture and ticket is not None and ticket.scope is not None:
            ticket.source_worker_finished.wait(2.5)

    def _serve_peer(self,peer,valid,nonce,deadline,task_id,revision,request_id,text,admit,on_progress,peer_current):
        """Original post-connect handshake/receipt loop; private authenticated transport only."""
        if not peer_current(peer):raise RuntimeError("Foreign official peer")
        lines=_Lines(peer,valid)
        ready=lines.take(deadline)
        expected={"kind":"ready","taskId":task_id,"revision":revision,"requestId":request_id,"nonce":nonce,
                  "protocol":"kouwen-text-v2","proof":_mac(self.secret,["kouwen-ready-v2",nonce,task_id,revision,request_id])}
        if set(ready)!=set(expected) or any(ready[k]!=expected[k] for k in expected):raise ValueError("Wrong companion ready")
        if not peer_current(peer) or not valid() or admit() is not True or not valid():raise RuntimeError("Retired")
        peer.sendall(_json(dict(kind="goal",nonce=nonce,taskId=task_id,revision=revision,requestId=request_id,goal=text))+b"\n")
        on_progress("handoff")
        session=None;stage=0
        while valid():
            r=lines.take(deadline)
            if any(r.get(k)!=v for k,v in (("taskId",task_id),("revision",revision),("requestId",request_id))):
                raise ValueError("Wrong companion task receipt")
            kind=r.get("kind");sid=r.get("sessionId")
            if kind=="diagnostic":
                self.diagnostic=checked_diagnostic(r,self.diagnostic)
                continue
            common={"taskId","revision","requestId","kind","sessionId"}
            if kind=="session" and session is None and set(r)==common and isinstance(sid,str) and _ID.fullmatch(sid):
                session=sid;self.session_id=sid;continue
            if session is None or sid!=session:raise ValueError("Wrong official session receipt")
            if kind=="progress" and set(r)==common|{"stage"}:
                if r["stage"]=="input_accepted" and stage==0:stage=1;on_progress("sdk_received");continue
                if r["stage"]=="model_step" and stage==1:
                    stage=2;on_progress("model_step")
                    if self.visual_fixture:
                        from .official_visual_pair import ActiveVisualPair
                        if not peer_current(peer) or not valid():raise RuntimeError("Retired visual parent")
                        with self._lock:
                            if self._cancel.is_set() or self._peer is not peer or self._visual_ticket is not None:
                                raise RuntimeError("Retired visual peer")
                            self._visual_ticket=ActiveVisualPair(self,self._visual_parent,peer,nonce,session,deadline)
                    continue
            if self.visual_fixture and kind in ("visual-status","visual-click","visual-cancel"):
                ticket=self._visual_ticket
                if stage!=2 or ticket is None or not peer_current(peer) or not valid():
                    raise RuntimeError("No active visual pair")
                ticket.receive(r)
                continue
            if self.visual_fixture and kind=="answer":
                # No independent goal verifier / actual provider acceptance
                # exists in this fixture. Never promote a text answer to
                # verified computer work or add a model request.
                raise RuntimeError("Visual fixture has no goal verification")
            if (kind=="answer" and set(r)==common|{"text","actualTerminal","queueIdleKnown","modelPosts"}
                and r["actualTerminal"] is True and r["queueIdleKnown"] is True and type(r["modelPosts"]) is int and r["modelPosts"]==1
                and stage==2 and type(r["text"]) is str and r["text"].strip() and len(r["text"].encode())<=16384 and valid()):
                self.model_posts=1;on_progress("text_formed")
                if valid():return r["text"]
            raise RuntimeError("Unconfirmed official companion result")
        raise RuntimeError("Retired")
