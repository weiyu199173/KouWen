"""One explicit continuous natural-language DSH batch, optional public search.

No business intent classifier, fixed phrases, cities, model answers, or system
actions. The local gate binds the *same* accepted Host utterance/task revision.
Actual model/Search credentials and shared transport budgets belong solely to
PublicSearchRelay.
"""
from dataclasses import dataclass,field
import json
import re
import secrets
import threading
import time
import unicodedata
from urllib.parse import urlsplit
from .public_search_wire import PublicSearchContext,PublicSearchRelay,LocalSearchTLS


def query_allowed(value):
    """Only the Search tool has a public-content boundary.

    The user's ordinary complete model utterance is not subjected to this
    tool-only policy or to any weather/business grammar. Obvious private
    tokens/identifiers/local endpoints are not forwarded to Search.
    """
    if type(value) is not str or not value.strip() or len(value)>240 or any(ord(c)<32 or ord(c)==127 for c in value):
        return False
    if re.search(r'(?:密码|口令|密钥|验证码|令牌|私钥|api[ _-]?key|bearer|token|password|secret)\s*[:=：]\s*\S{4,}',value,re.I):
        return False
    if re.search(r'[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}|\b(?:sk|pk|ghp|gho|xox[baprs])-[A-Za-z0-9_-]+|\d{11,}|(?:file://|localhost|127\.0\.0\.1|/home/|/Users/|[A-Za-z]:\\)|(?:我的|本机|公司内部)(?:邮箱|账号|文件|密码|聊天|联系人|记录|密钥)',value,re.I):
        return False
    for url in re.findall(r'https?://[^\s，。！？]+',value,re.I):
        try:
            p=urlsplit(url)
            if p.username or p.password or p.query or p.fragment:return False
        except ValueError:return False
    return True


def local_task_label(goal):
    """Ephemeral current own-task title, with no recognizable private token."""
    if type(goal) is not str or not goal.strip():return ""
    if re.search(r'[\x00-\x1f\x7f]|(?:密码|口令|密钥|令牌|验证码|私钥|凭据|password|secret|bearer|api[ _-]?key|token|https?:|@|[A-Za-z0-9_-]{16,}|\d{8,})',goal,re.I):
        return ""
    # Check the whole untruncated goal; the first 20 characters can split
    # a recognizable private path or URI. This display filter neither
    # modifies the goal nor admits/rejects it for the model.
    if any(unicodedata.category(c) in ("Cc","Cf","Cs","Zl","Zp") for c in goal):
        return ""
    if re.search(r'(?:/(?:Users|home|root|tmp|etc|var|run|mnt|media|opt|private|Volumes|srv|workspace)/|~[/\\]|[A-Za-z]:[/\\]|\\\\|[A-Za-z][A-Za-z0-9+.-]*://|www\.|localhost|127\.0\.0\.1|身份证|银行卡)',goal,re.I):
        return ""
    value=" ".join(goal.split())
    return value[:20]+("…" if len(value)>20 else "")


def _unique(pairs):
    result={}
    for k,v in pairs:
        if k in result:raise ValueError('duplicate local goal key')
        result[k]=v
    return result


def _valid_goal(value, revised):
    # Content category is intentionally unrestricted. Exact shape and the
    # existing bounded complete ASR submission are all the Host needs.
    def complete(s):
        return type(s) is str and 0<len(s.strip())<=2000 and not any(ord(c)<32 or ord(c)==127 for c in s)
    if not complete(value):return False
    if not revised:return True
    try:
        x=json.loads(value,object_pairs_hook=_unique)
        return type(x) is dict and set(x)=={'原始目标（仅供理解，不再执行）','当前有效目标'} and all(complete(v) for v in x.values())
    except (ValueError,TypeError,RecursionError):return False


@dataclass(eq=False,slots=True)
class _Observation:
    # Content-free, max three in-memory observation slots. Never a grant.
    bound_ordinal:int|None=None
    worker_claimed:bool=False
    admitted:bool=False
    worker_finished:bool=False
    authority_revoked:bool=False
    worker_completion:str="not_observed"
    host_result:str="not_observed"
    failure:str="none"


@dataclass(eq=False,slots=True)
class _Grant:
    scope:tuple
    token:str=field(repr=False)
    goal:str=field(repr=False)
    current:object=field(repr=False)
    bound_ordinal:int
    root_first_ordinal:int
    worker_claimed:bool=False
    admitted:bool=False
    retired:bool=False
    completed:bool=False
    revoked:bool=False
    root_epoch:int=1
    observation:_Observation|None=field(default=None,repr=False)


class NaturalDshAccess:
    """A trusted one-time capability, not a CLI/global or browser grant.

    Fixture requires an owned TLS endpoint and the reserved fake upstream
    key. A real batch requires an independently confirmed exact model/search
    scope and a key in the caller's private memory, never the SDK environment.
    """
    def __init__(self,api_key,*,deadline,fixture=None,confirmed=False,search_allowed=False,max_turns=3,allow_new_roots=False,confirmed_new_roots=False):
        if (type(search_allowed) is not bool or type(max_turns) is not int or not 1<=max_turns<=3
                or type(allow_new_roots) is not bool or type(confirmed_new_roots) is not bool
                or confirmed_new_roots is not (fixture is None and allow_new_roots)
                or confirmed_new_roots and confirmed is not True):
            raise ValueError('invalid bounded DSH capability')
        if fixture is not None and type(fixture) is not LocalSearchTLS:raise ValueError('exact TLS fixture required')
        self.real=fixture is None
        self.search_allowed=search_allowed
        self.max_turns=max_turns
        self.allow_new_roots=allow_new_roots
        self.confirmed_new_roots=confirmed_new_roots
        self._seen_requests=set()
        self._deadline=deadline
        self._lock=threading.Lock();self._local=threading.local()
        self._active=None;self._last=None;self._bindings=0;self._closed=False;self._outcome=None
        self._outcomes={"text":0,"search":0,"unverified":0}
        self._observations=[]
        self._root_epoch=1;self._roots=set();self._sealed=False;self._successor=None
        self._relay=PublicSearchRelay(api_key,self.context,confirmed=confirmed,deadline=deadline,
                                      fixture=fixture,max_turns=max_turns,allow_new_roots=allow_new_roots,
                                      confirmed_new_roots=confirmed_new_roots)

    @property
    def port(self):
        return self._relay.port

    def __enter__(self):
        self._relay.__enter__();return self

    def retire_batch(self):
        """Immediately veto all remaining authority of this exact batch."""
        # Pure local retirement: no callbacks or waiting for the relay.
        with self._lock:
            self._closed=True
            if self._active is not None:
                self._active.retired=self._active.revoked=True
                if self._active.observation is not None:self._active.observation.authority_revoked=True
            self._successor=None

    def __exit__(self,*exc):
        # Retirement and closing are one local transaction in both modes.
        # Neither a concurrent Host reservation nor an old-root seal may
        # mint a ticket during potentially delayed relay shutdown.
        self.retire_batch()
        self._relay.__exit__(*exc)

    def report(self):
        wire=self._relay.report()
        with self._lock:
            return {**wire,"bound_turns":self._bindings,"completed_text":self._outcomes["text"],
                    "completed_source_receipts":self._outcomes["search"],"unverified_source_receipts":self._outcomes["unverified"]}

    def _note_host_accept(self):
        """Called only at the original Host's already-committed acceptance."""
        with self._lock:
            if len(self._observations)>=3:return None
            slot=_Observation()
            self._observations.append(slot)
            return slot

    def _note_host_terminal(self,slot,result,failure="none"):
        # Observational only. Reject unknown values rather than report them.
        if (type(slot) is not _Observation or result not in ("accepted","failed","discarded")
                or failure not in ("none","local_binding_unavailable","timeout_observed","unconfirmed",
                                   "sdk_credentials","sdk_quota","sdk_rate_limited","sdk_connection")):return
        with self._lock:
            if slot in self._observations and slot.host_result=="not_observed":
                slot.host_result=result
                slot.failure=failure

    def termination_diagnostics(self):
        """Local QA snapshot only, no identifiers, callbacks, content or I/O.

        No observation is an admission, delivery, remote-cancellation or
        charge receipt. The two independently locked snapshots are not a
        global transaction; an in-flight result may still be unobserved.
        """
        with self._lock:
            closed=self._closed
            slots=[dict(bound_ordinal=s.bound_ordinal,worker_claimed=s.worker_claimed,
                        admitted=s.admitted,worker_finished=s.worker_finished,
                        authority_revoked=s.authority_revoked,worker_completion=s.worker_completion,
                        host_result=s.host_result,failure=s.failure) for s in self._observations]
        wire=self._relay.termination_observations()
        for slot in slots:
            slot["wire"]=wire.get(slot["bound_ordinal"])
        return dict(schema=1,batch_closed=closed,slots=slots)

    def _record_outcome(self,t,kind):
        with self._lock:
            if not self._current_local(t) or t.completed:raise ValueError('retired DSH reply')
            t.completed=True;self._outcome=(t.scope[:2],kind);self._outcomes[kind]+=1
            if t.observation is not None:t.observation.worker_completion=kind

    def _current_local(self,t,admitted=True):
        return (not self._closed and self._active is t and not t.retired and time.monotonic()<self._deadline
                and (not admitted or t.admitted))

    def _current(self,t,admitted=True):
        with self._lock:
            if not self._current_local(t,admitted):return False
        try:live=t.current() is True
        except Exception:live=False
        with self._lock:return live and self._current_local(t,admitted)

    def context(self,token):
        with self._lock:
            t=self._active
            if t is None or not self._current_local(t) or not isinstance(token,str) or not secrets.compare_digest(t.token,token):
                return None
        if not self._current(t):return None
        return PublicSearchContext(t.scope,t.token,t.goal,lambda:self._current(t),query_allowed,
            search_allowed=self.search_allowed,root_epoch=t.root_epoch,
            bound_ordinal=t.bound_ordinal,root_first_ordinal=t.root_first_ordinal)

    def has_turn_budget(self):
        with self._lock:
            return not self._closed and time.monotonic()<self._deadline and self._bindings<self.max_turns

    def seal_root(self,scope):
        """One opaque successor proof after the original Host's exact ended root.

        Only the trusted continuous owner calls this after accepted terminal +
        actual standby, or confirmed local Stop. No page/model can mint it.
        It closes same-root admission; it does not prove remote cancellation
        or reset either the model/search budget or local binding budget.
        """
        if (not self.allow_new_roots or type(scope) is not tuple or len(scope)!=2
                or type(scope[0]) is not str or not re.fullmatch(r'[0-9a-f]{32}',scope[0])
                or type(scope[1]) is not int or scope[1]<1):return None
        with self._lock:
            if (self._closed or time.monotonic()>=self._deadline or self._bindings>=self.max_turns
                    or self._active is not None and not self._active.retired):return None
            if self._last is not None and (self._last[0]!=scope[0] or self._last[1]>scope[1]):
                # A locally created successor may have been stopped before
                # binding any model turn. Only the prior still-sealed root
                # can remain the predecessor of the next actual admission.
                if not self._sealed or self._successor is None or scope[0] in self._roots:return None
            self._sealed=True
            self._successor=object()  # replace any older wake/session proof
            return self._successor

    def reserve_local(self,text,scope,request_id,current,*,accepted,successor=None,observation=None):
        """Consume an exact accepted local turn, not a worker or send permit.

        The trusted original Host invokes this under its acceptance lock,
        after the same delegation is committed. A later speech veto cannot
        refund a locally accepted turn. Check acceptance before taking the
        capability lock; the separate current witness is used before any
        worker claim/admission, never as a reason to revive retired work.
        """
        if (not callable(current) or not callable(accepted) or accepted() is not True
                or type(scope) is not tuple or len(scope)!=2
            or type(scope[0]) is not str or not re.fullmatch(r'[a-f0-9]{32}',scope[0])
            or type(scope[1]) is not int or not 1<=scope[1]<2**53
            or type(request_id) is not str or not re.fullmatch(r'[a-f0-9]{24}',request_id) or self.port is None):
            raise ValueError('exact current natural-language turn required')
        with self._lock:
            old=self._last
            same_root=old is not None and scope[0]==old[0] and scope[1]==old[1]+1
            initial=old is None and scope[1]==1 and not self._sealed and successor is None
            next_root=(self.allow_new_roots and self._sealed and self._successor is not None
                       and successor is self._successor and scope[1]==1 and scope[0] not in self._roots)
            if (self._closed or time.monotonic()>=self._deadline or self._bindings>=self.max_turns
                    or request_id in self._seen_requests
                    or not (initial or same_root and not self._sealed and successor is None or next_root)):
                raise ValueError('outside this explicitly bounded DSH batch')
            if self._active is not None and not self._active.retired:raise ValueError('prior voice revision not retired')
            if not _valid_goal(text,same_root):raise ValueError('unconfirmed complete natural-language turn')
            if next_root:
                self._sealed=False;self._successor=None
                if old is not None:self._root_epoch+=1
            # Internal, already-consumed local binding position. The original
            # sequential-revision / successor checks above, not the SDK or
            # model, establish the first binding of this exact root. A turn
            # withdrawn before entering the relay still spends this ordinal.
            ordinal=self._bindings+1
            t=_Grant((*scope,request_id),'kw-search-'+secrets.token_urlsafe(36),text,current,
                     ordinal,ordinal-scope[1]+1,root_epoch=self._root_epoch)
            # Do not condition authorization, consumption or worker identity
            # on the optional diagnostic slot.
            if (type(observation) is _Observation and observation in self._observations
                    and observation.bound_ordinal is None):
                observation.bound_ordinal=ordinal
                t.observation=observation
            self._roots.add(scope[0])
            self._seen_requests.add(request_id)
            self._bindings+=1;self._last=scope;self._active=t;self._outcome=None
            return t

    def claim_worker(self,t,text,scope,request_id,current):
        """One exact opaque local ticket may be adopted by its worker only."""
        if (type(t) is not _Grant or type(scope) is not tuple or len(scope)!=2
                or t.scope!=(*scope,request_id) or t.goal!=text or t.current is not current
                or not self._current(t,False)):
            return False
        with self._lock:
            prior=getattr(self._local,'ticket',None)
            if (not self._current_local(t,False) or t.worker_claimed
                    or prior is not None and not prior.retired):
                return False
            t.worker_claimed=True
            if t.observation is not None:t.observation.worker_claimed=True
            self._local.ticket=t
            return True

    def bind(self,text,scope,request_id,current,*,successor=None):
        """Legacy private worker entry: consume and claim on this thread."""
        t=self.reserve_local(text,scope,request_id,current,accepted=current,successor=successor)
        if not self.claim_worker(t,text,scope,request_id,current):
            self.finish(t)
            raise ValueError('retired natural-language grant')
        return t

    def launch_config(self):
        t=getattr(self._local,'ticket',None)
        with self._lock:
            if t is None or not t.worker_claimed or not self._current_local(t,False) or self.port is None:
                raise ValueError('retired natural-language grant')
            return dict(searchPort=self.port,token=t.token,searchAllowed=self.search_allowed)

    def admit(self,t):
        if type(t) is not _Grant or getattr(self._local,'ticket',None) is not t or not self._current(t,False):return False
        with self._lock:
            if not self._current_local(t,False) or t.admitted:return False
            t.admitted=True
            if t.observation is not None:t.observation.admitted=True
            return True

    def complete(self,t,answer):
        if not self._current(t) or type(answer) is not str or not answer.strip():
            raise ValueError('retired or incomplete DSH reply')
        receipt=self._relay.receipt(t.scope)
        if not self._current(t):raise ValueError('retired DSH reply')
        if receipt is None:
            self._record_outcome(t,"text")
            # Natural creative/explanatory/planning answers need no query.
            # A textual claim by itself never proves any external effect.
            return ("本轮仅 DSH 文字答复或计划，未取得公开查询回执，未操作电脑。\n"+answer)
        urls={s['url'] for s in receipt['sources']}
        cited=set(re.findall(r'https?://[^\s)\]<>，。！？]+',answer))
        matched=bool(cited) and cited<=urls
        self._record_outcome(t,'search' if matched else 'unverified')
        lines=[]
        for s in receipt['sources']:
            lines.append("• "+s.get("title",s["url"])+" — "+s["url"]+
                ("\n  "+s["summary"] if s.get("summary") else "\n  "+s["snippet"] if s.get("snippet") else "")+
                (" ("+s["publishedAt"]+")" if s.get("publishedAt") else ""))
        label=("DeepSeek Search API 已返回本轮公开来源" if self.real else "本机合成 Search API 来源（并非实际互联网查询）")
        text=(("DSH 模型整理（来源内容和结论仍需核对）：\n"+answer) if matched else
            "DSH 未给出与本轮实际来源一致的可核对引文；不采用未经核实的结论。")
        return text+"\n"+label+"；实际查询："+receipt["query"]+"。\n"+"\n".join(lines)

    def outcome(self,scope):
        with self._lock:
            return self._outcome[1] if self._outcome is not None and self._outcome[0]==scope else None

    def observation_current(self,scope,request_id,*,terminal=False):
        """Local acceptance gate under the original Host lock.

        A normal worker finish retires the send ticket but may leave one
        completed terminal observation. Independent revoke/close never does.
        No Host/source callback is called while the capability lock is held.
        """
        with self._lock:
            t=self._active
            return bool(t is not None and t.scope==(*scope,request_id)
                        and not self._closed and not t.revoked and t.admitted
                        and time.monotonic()<self._deadline
                        and (t.completed if terminal else not t.retired and not t.completed))

    def budget_observation(self, scope, request_id, *, terminal):
        """Display-only fact for the exact current original Host text ticket.

        A normally completed ticket remains observable. An already committed
        reservation may be read before the worker claims it, but no claim,
        send or permission is established here. Revoked/closed/unknown
        tickets are NOT a zero-counter observation. The aggregate includes
        accounted earlier turns of this batch, not their reply/cost content.
        """
        if type(terminal) is not bool or type(scope) is not tuple or len(scope)!=2:return None
        def exact(t):
            return (t is not None and self._active is t and t.scope==(*scope,request_id)
                    and not self._closed and not t.revoked and time.monotonic()<self._deadline
                    and (t.completed and t.admitted if terminal else not t.retired and not t.completed))
        with self._lock:
            t=self._active
            if not exact(t):return None
        if not terminal and not self._current(t,False):return None
        # Keep callbacks outside both locks; this is the original relay's
        # content-free metadata only, not an authorization operation.
        with self._lock:
            if not exact(t):return None
            wire=self._relay.budget_observation(search_allowed=self.search_allowed)
            if wire is None:return None
            return {**wire,"maxTurns":self.max_turns,"boundTurns":self._bindings}

    def revoke(self,scope=None,*,request_id=None):
        with self._lock:
            t=self._active
            if (t is not None and (scope is None or t.scope[:2]==scope)
                    and (request_id is None or t.scope[2]==request_id)):
                t.retired=True;t.revoked=True
                if t.observation is not None:t.observation.authority_revoked=True

    def finish(self,t):
        with self._lock:
            t.retired=True
            if t.observation is not None:t.observation.worker_finished=True
        if getattr(self._local,'ticket',None) is t:self._local.ticket=None
