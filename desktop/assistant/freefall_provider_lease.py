"""Actual original Root/Freefall task's private official credential transport.

A trusted native caller opens this only after its own current OS permission
and actual Task admission. The original Freefall provider receives a
short-lived LOCAL token and loopback URL, never the user's official key.
No model/planner/commands are implemented here.
"""
from __future__ import annotations
import hashlib,hmac,json,os,re,secrets,select,socket,stat,threading,time
from urllib.parse import urlsplit
from . import delegation
from .official_desktop_link import _json,_mac,_pairs,_kept_dir
from .official_root_model import OfficialRootModelLink,_identity,_remove,_take
from .root_intent import RootIntent,RootProposal

_KIND="root-freefall-provider";_DOMAIN="kouwen-"+_KIND

def _yes(fn):
    try:return fn() is True
    except Exception:return False

def _digest(t):return hashlib.sha256(t.encode("utf-8")).hexdigest()

def freefall_provider_failure_reason(exc):
    """Only exact fixed native lease failures, never raw exception detail."""
    if type(exc) not in (RuntimeError,PermissionError,ValueError):
        return "provider_socket_unconfirmed" if isinstance(exc,OSError) else "provider_bind"
    fixed={
        "current actual Freefall task and native scope required":"provider_owner_unconfirmed",
        "original Freefall scope already active":"provider_claim_unconfirmed",
        "Freefall scope retired":"provider_scope_retired",
        "Freefall official peer not verified":"provider_peer_unconfirmed",
        "Freefall readiness not verified":"provider_ready_unconfirmed",
        "Freefall scope binding not verified":"provider_claim_unconfirmed",
        "Freefall local recipient not verified":"provider_authorization_unconfirmed",
        "Freefall local recipient override present":"provider_authorization_unconfirmed",
        "Freefall config already issued":"provider_claim_unconfirmed",
        "explicit original Freefall decider required":"provider_authorization_unconfirmed",
        "actual original instant input required":"provider_authorization_unconfirmed",
        "actual original typed input required":"provider_authorization_unconfirmed",
        "actual original voice input required":"provider_authorization_unconfirmed",
    }
    return fixed.get(str(exc),"provider_socket_unconfirmed" if isinstance(exc,OSError) else "provider_bind")


class OfficialFreefallProviderLink:
    """Current official pairing metadata, not permission to open a device."""
    def __init__(self,model):
        if type(model) is not OfficialRootModelLink:raise ValueError("exact original official root model required")
        self.model=model;self.ordinary=model.ordinary;self.root=self.ordinary.root
        self._root_id=_identity(self.root);self._lock=threading.Lock()

    def available(self):
        try:
            if not self.model.available() or _identity(self.root)!=self._root_id:return False
            fd=os.open(self.root/(_KIND+"-ready.json"),os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
            try:
                st=os.fstat(fd)
                if not stat.S_ISREG(st.st_mode) or st.st_uid!=os.getuid() or st.st_nlink!=1 or stat.S_IMODE(st.st_mode)!=0o600 or not 0<st.st_size<512:return False
                obj=json.loads(os.read(fd,513),object_pairs_hook=_pairs)
                return obj=={"kind":_KIND+"-ready","configured":True,"proof":_mac(self.ordinary.secret,[_DOMAIN+"-ready-v1",self.root.name,True])}
            finally:os.close(fd)
        except (OSError,ValueError,TypeError):return False

    def bind(self,app,task,origin,stop,current):
        if (type(task) is not delegation.Delegation or type(origin) is not tuple or len(origin)!=2
                or type(origin[0]) is not RootIntent or type(origin[1]) is not RootProposal
                or origin[1].origin is not origin[0] or origin[1].kind!="visual"
                or (origin[0].text if getattr(task,"native_only",False) else origin[1].goal)!=task.goal
                or not origin[0].visual or not isinstance(stop,threading.Event) or not callable(current)
                or not _yes(current) or not delegation.current(app,task) or not self.available()):
            raise PermissionError("current actual Freefall task and native scope required")
        if not self._lock.acquire(blocking=False):raise RuntimeError("original Freefall scope already active")
        lease=FreefallProviderLease(self,app,task,origin,stop,current)
        try:lease.open();return lease
        except BaseException:lease.close();raise

class FreefallProviderLease:
    def __init__(self,link,app,task,origin,stop,current):
        self.link,self.app,self.task,self.origin,self.stop,self.owner_current=link,app,task,origin,stop,current
        self.root=link.root;self.secret=link.ordinary.secret
        self.path=self.root/(_KIND+".sock");self.grant=self.root/(_KIND+"-grant.json")
        self.listener=self.peer=None;self.socket_id=self.grant_id=None;self.address=self.bearer=None
        self._retired=threading.Event();self._lock=threading.Lock();self._watch=None;self._env_name=None;self._declared_decider=None

    def _scope(self):
        # Initial bind has already verified the actual current journal. Once
        # admitted, original provider/WS lifetime is the exact local native
        # owner + real OS scope, not concurrent memory DB read availability.
        # This cannot authorize a frame, device input, or replay.
        if self.task.native_only is True:
            lifetime=getattr(self.owner_current,"native_lifetime",self.owner_current)
            owned=delegation.native_lifetime_current(self.app,self.task) and _yes(lifetime)
        else:owned=_yes(self.owner_current) and delegation.current(self.app,self.task)
        return (not self._retired.is_set() and not self.stop.is_set() and owned
            and self.link.model.available() and _kept_dir(self.root) and _identity(self.root)==self.link._root_id)

    def current(self):
        try:return (self.address is not None and self.peer is not None and self._scope()
                    and self.link.ordinary._same_peer(self.peer)
                    and _identity(self.path)==self.socket_id and _identity(self.grant)==self.grant_id
                    and (self._env_name is None or os.environ.get(self._env_name)==self.bearer and not os.environ.get("FREEFALL_DEEPSEEK_BASE_URL")))
        except (OSError,ValueError,RuntimeError):return False

    def open(self):
        if not self._scope():raise RuntimeError("Freefall scope retired")
        t=self.task;i,p=self.origin
        g=dict(kind=_KIND,nonce=secrets.token_hex(32),requestId=secrets.token_hex(12),taskId=t.task_id,revision=t.revision,
               rootRequestId=i.request_id,inputHash=_digest(i.text),goalHash=_digest(p.goal if getattr(t,"native_only",False) else t.goal))
        direct=p.original_direct
        if direct is not None:
            # Actual trusted local user literal recognized by the original
            # instant parser, not a self-attributed model result.
            from freefall import instant
            from freefall.audio.utterance import clean_transcript
            if (type(direct) is not tuple or len(direct)!=2 or direct[0] not in ("text","voice")
                    or t.goal!=i.text or i.voice_partial
                    or instant.match(clean_transcript(i.text) if direct[0]=="voice" else i.text,platform="linux") is None):
                raise PermissionError("actual original instant input required")
            if direct[0]=="text":
                if direct[1] is not None or t.source!="text":raise PermissionError("actual original typed input required")
                speech=None
            else:
                ref=direct[1]
                if (t.source!="voice" or type(ref) is not tuple or len(ref)!=5 or ref[4]!=g["inputHash"]):
                    raise PermissionError("actual original voice input required")
                speech=dict(zip(("epoch","ordinal","nonce","requestId","goalHash"),ref))
            g["direct"]=dict(source=direct[0],speech=speech)
        values=list(g.values());g["mac"]=_mac(self.secret,[_DOMAIN+"-grant-v1",*values])
        self.listener=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
        self.listener.bind(str(self.path));self.socket_id=_identity(self.path);self.path.chmod(0o600)
        self.listener.listen(1);self.listener.settimeout(.2)
        fd=os.open(self.grant,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,"wb") as out:
            st=os.fstat(out.fileno());self.grant_id=(st.st_dev,st.st_ino);out.write(_json(g))
        until=time.monotonic()+45 # handshake only, not an inference or task budget
        def valid():
            try:return self._scope() and self.peer is not None and self.link.ordinary._same_peer(self.peer) and _identity(self.path)==self.socket_id and _identity(self.grant)==self.grant_id
            except (OSError,ValueError,RuntimeError):return False
        while self._scope() and time.monotonic()<until:
            try:peer,_=self.listener.accept()
            except socket.timeout:continue
            if not self.link.ordinary._same_peer(peer):peer.close();continue
            self.peer=peer;break
        if self.peer is None or not valid():raise RuntimeError("Freefall official peer not verified")
        self.peer.settimeout(.2)
        common=dict(nonce=g["nonce"],requestId=g["requestId"])
        want=dict(kind=_KIND+"-ready-to-open",**common,proof=_mac(self.secret,[_DOMAIN+"-ready-to-open-v1",*values]))
        if _take(self.peer,valid,until)!=want or not valid():raise RuntimeError("Freefall readiness not verified")
        self.peer.sendall(_json(dict(kind=_KIND+"-open",**common,proof=_mac(self.secret,[_DOMAIN+"-open-v1",*values])))+b"\n")
        a=_take(self.peer,valid,until)
        if type(a) is not dict or set(a)!={"kind","nonce","requestId","address","bearer","model","proof"} or a["kind"]!=_KIND+"-binding" or any(a[k]!=v for k,v in common.items()) or a["model"]!="deepseek-flash":
            raise RuntimeError("Freefall scope binding not verified")
        address,bearer=a["address"],a["bearer"]
        if type(address) is not str or re.fullmatch(r"http://127\.0\.0\.1:[1-9][0-9]{0,4}",address) is None or not 1<=urlsplit(address).port<=65535 or type(bearer) is not str or re.fullmatch(r"[0-9a-f]{64}",bearer) is None or type(a["proof"]) is not str or not hmac.compare_digest(a["proof"],_mac(self.secret,[_DOMAIN+"-binding-v1",*values,address,bearer,a["model"]])):
            raise RuntimeError("Freefall local recipient not verified")
        self.address,self.bearer=address,bearer
        if not self.current():raise RuntimeError("Freefall scope retired")
        self._watch=threading.Thread(target=self._watch_current,name="kw-original-freefall-provider-lease",daemon=True);self._watch.start()
        return self

    def _watch_current(self):
        while not self._retired.wait(.05):
            try:
                if not self.current():break
                peer=self.peer
                if peer is None or select.select([peer],[],[],0)[0]:break # no extra frames; EOF also retires
            except (OSError,ValueError,RuntimeError):break
        self.close()

    def original_config(self,*,data_dir,decider):
        """Initial configured original DeepSeek scope; no model substitution.

        The first integrated route receives the existing sealed spoken text.
        Original Freefall's full STT/live/other model settings remain in its
        upstream source; they require their actual selected provider scopes,
        not this single-recipient credential transport.
        """
        from freefall.config import Config
        if not self.current() or decider not in ("local","structured:deepseek:deepseek-flash"):
            raise PermissionError("explicit original Freefall decider required")
        if os.environ.get("FREEFALL_DEEPSEEK_BASE_URL"):raise PermissionError("Freefall local recipient override present")
        with self._lock:
            if self._retired.is_set() or self._env_name is not None:raise RuntimeError("Freefall config already issued")
            name="KOUWEN_FREEFALL_LOCAL_"+secrets.token_hex(16).upper()
            os.environ[name]=self.bearer;self._env_name=name
            config=Config(provider="deepseek:deepseek-flash",decider=decider,
                dry_run=False,stt="off",stt_early="off",live_provider="",grounder="",
                log_sessions=False,app_notes=False,data_dir=str(data_dir),
                key_envs={"deepseek":[name]},base_urls={"deepseek":self.address},
                named=frozenset(("provider","decider","stt","base_urls","key_envs")))
            if config.base_url("deepseek")!=self.address or config.api_key("deepseek")!=self.bearer:
                raise PermissionError("Freefall local recipient not verified")
            self._declared_decider=decider
            return config

    def recipient_current(self,created,source_current):
        # Original Session reports the exact hosted recipients before any
        # frame. Our proxy is loopback at the Freefall layer but the official
        # DeepSeek service does receive protected images; never use its
        # screen_local claim to imply this recipient stays on-device.
        return (self.current() and _yes(source_current) and type(created) is dict
            and created.get("brain")=="freefall/0.2" and type(created.get("session")) is str and bool(created["session"])
            and created.get("provider")=="deepseek:deepseek-flash"
            and self._declared_decider is not None and created.get("decider")==self._declared_decider
            and created.get("stt")=="off" and "missing_key_env" not in created)

    def close(self):
        with self._lock:
            if self._retired.is_set():return
            self._retired.set();peer,listener=self.peer,self.listener;self.peer=self.listener=None
            env=self._env_name
            if env is not None and os.environ.get(env)==self.bearer:os.environ.pop(env,None)
            self._env_name=None;self.address=self.bearer=None
        for s in (peer,listener):
            if s is not None:
                try:s.shutdown(socket.SHUT_RDWR)
                except OSError:pass
                try:s.close()
                except OSError:pass
        _remove(self.path,self.socket_id);_remove(self.grant,self.grant_id);self.link._lock.release()
