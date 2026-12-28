"""Official Session submission metadata on the original keyed delegation.

Legacy foreground keeps its compatibility slot. Independent native targets
retain distinct original task/Session identities and exact prior receipts.

No second task runner, Session factory, provider, credentials, or network.
The installed paired carrier must implement the exact authenticated
describe/dispatch/current/consume boundary. Missing carrier is not readiness.
"""
from __future__ import annotations
from dataclasses import dataclass,field
from hashlib import sha256
import json,re,secrets,sqlite3,unicodedata,weakref
from . import delegation,dsh_project
from .task_table import ensure_keyed
from .persistent_interaction_consent import InteractionReceiver
from .first_decision_host import DshDispatchReceipt,HostFirstTicket,OfficialDshExecutionAdapter

_HEX32=re.compile(r"[0-9a-f]{32}\Z")
_HEX64=re.compile(r"[0-9a-f]{64}\Z")
_SESSION=re.compile(r"session-[0-9a-f]{32}\Z")
_MAX_INT=(1<<53)-1

def _token(v,cap=512):
    return type(v) is str and 0<len(v.encode("utf-8"))<=cap and not any(
        c.isspace() or unicodedata.category(c) in ("Cc","Cf","Cs") for c in v)
def _hex(v,pattern):return type(v) is str and pattern.fullmatch(v) is not None
def _int(v):return type(v) is int and 1<=v<=_MAX_INT
def _canonical(v):return json.dumps(v,ensure_ascii=True,sort_keys=True,separators=(",",":"),allow_nan=False)
def _scope_hash(v):return sha256(_canonical(v).encode()).hexdigest()

@dataclass(frozen=True,slots=True)
class OfficialDshConfiguration:
    # Actual paired owner's current configured workspace/agent/model, not
    # model output, old QA preset, arbitrary local path or copied credential.
    workspace_id:str
    workspace_path:str=field(repr=False)
    agent_preset:str
    provider:str
    model:str
    reasoning_effort:str|None
    configuration:str
    endpoint:str|None=None
    def __post_init__(self):
        if (not all(_token(x) for x in (self.workspace_id,self.agent_preset,self.provider,self.model))
                or self.agent_preset=="kouwen-native-text" or self.provider!="deepseek-official"
                or self.reasoning_effort is not None and not _token(self.reasoning_effort)
                or type(self.workspace_path) is not str or not self.workspace_path.startswith("/")
                or "\x00" in self.workspace_path or len(self.workspace_path.encode())>4096
                or not _hex(self.configuration,_HEX64)):
            raise ValueError("actual configured official execution owner required")
        if self.endpoint is not None:InteractionReceiver(self.provider,self.endpoint,self.configuration)
    def receiver_matches(self,scope):
        # Direct first brain and official D are separate recipients. Old
        # scope without explicitly reviewed D never authorizes a D post.
        receiver=getattr(scope,"dsh_receiver",None)
        return (type(receiver) is InteractionReceiver and self.endpoint is not None
                and (self.provider,self.endpoint,self.configuration)==
                    (receiver.provider,receiver.endpoint,receiver.configuration))

@dataclass(frozen=True,slots=True)
class OfficialDshPrior:
    task:delegation.Delegation=field(repr=False)
    session_ref:str
    created_at:int
    request_id:str
    goal_hash:str
    message_id:str
    configuration:str

def _table(db):
    # In the SAME original delegation transaction. Keep each prior exact
    # receipt/unknown, never replace it when an adjacent independent task or
    # later revision starts. slot=1 is only the legacy selected receipt.
    ensure_keyed(db,"dsh_official_first_submission",
        ("slot","task_id","revision","session_ref","request_id","goal_hash","configuration","scope_hash","state","proof"),
        """CREATE TABLE dsh_official_first_submission(
            slot INTEGER UNIQUE CHECK(slot IS NULL OR slot=1), task_id TEXT NOT NULL, revision INTEGER NOT NULL,
            session_ref TEXT NOT NULL, request_id TEXT NOT NULL UNIQUE, goal_hash TEXT NOT NULL,
            configuration TEXT NOT NULL, scope_hash TEXT NOT NULL, state TEXT NOT NULL,
            proof TEXT, PRIMARY KEY(task_id,revision))""",
        primary=("task_id","revision"),unique=(("slot",),("request_id",)))

def _row(db,task=None):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='dsh_official_first_submission'").fetchone():return None
    sql="""SELECT task_id,revision,session_ref,request_id,goal_hash,configuration,
                   scope_hash,state,proof FROM dsh_official_first_submission"""
    return (db.execute(sql+" WHERE slot=1").fetchone() if task is None else
            db.execute(sql+" WHERE task_id=? AND revision=?",(task.task_id,task.revision)).fetchone())

def _scope(ticket,goal,config,session_ref,prior,execution=None):
    b=ticket.binding
    target=b if execution is None else execution
    return dict(relation="new" if prior is None else None,profileRef=b.profile_ref,projectRef=b.project_ref,
        taskId=target.task_id,revision=target.revision,authorityEpoch=b.authority_epoch,ownerGeneration=b.owner_generation,
        requestId=b.request_id,goalHash=sha256(goal.encode()).hexdigest(),sessionId=session_ref,
        createdAt=None if prior is None else prior.created_at,workspaceId=config.workspace_id,
        workspacePath=config.workspace_path,agentPreset=config.agent_preset,provider=config.provider,
        model=config.model,reasoningEffort=config.reasoning_effort,configuration=config.configuration,
        prior=None if prior is None else dict(requestId=prior.request_id,goalHash=prior.goal_hash,
                                              revision=prior.task.revision))

def _proof(value,scope):
    return (type(value) is dict and set(value)=={"taskId","revision","requestId","goalHash","createdAt","messageId"}
            and all(value[k]==scope[k] for k in ("taskId","revision","requestId","goalHash"))
            and _hex(value["taskId"],_HEX32) and _int(value["revision"])
            and _hex(value["requestId"],_HEX32) and _hex(value["goalHash"],_HEX64)
            and _int(value["createdAt"]) and _token(value["messageId"])
            and (scope["createdAt"] is None or value["createdAt"]==scope["createdAt"]))

class OfficialFirstDshOwner:
    """Exact actual original Host task -> official paired Session reservation.

    describe() returns the current authenticated configured official service;
    dispatch(scope,goal,still_current) invokes the single existing carrier.
    Carrier must ask authoritative_reservation and consume at its actual
    original official owner boundary; a receipt without that local one-use
    CAS remains unknown. No Session may be created before reserve commits.
    """
    def __init__(self,host,*,describe,dispatch,grant_current,target_current=None):
        if (not all(callable(x) for x in (describe,dispatch,grant_current))
                or target_current is not None and not callable(target_current)):
            raise ValueError("actual official DSH carrier required")
        self.host=host;self._describe=describe;self._dispatch=dispatch;self._grant=grant_current
        self._target_current=target_current
        self._pending=None # one in-flight paired submission, independent actual Sessions after receipt

    def configuration(self):
        try:
            x=self._describe()
            return x if type(x) is OfficialDshConfiguration else None
        except Exception:return None

    def _prior(self,t):
        h=self.host
        try:
            with delegation._db(h.assistant) as (db,_,__):
                row=_row(db,t)
                if (row is None or row[:2]!=(t.task_id,t.revision) or row[7]!="submitted"
                        or not delegation.current_in(h.assistant,db,t)):return None
                return self._prior_row(t,row)
        except (OSError,ValueError,TypeError,sqlite3.Error):return None

    @staticmethod
    def _prior_row(t,row):
        # Exact prior proof remains durable; no raw workspace path/context
        # or prompt retained. Unknown next revisions never adopt older proof.
        if row is None or row[:2]!=(t.task_id,t.revision) or row[7]!="submitted":return None
        proof=json.loads(row[8]);scope=dict(taskId=row[0],revision=row[1],
            requestId=row[3],goalHash=row[4],createdAt=None)
        if (not _proof(proof,scope) or not _hex(row[2],_SESSION)
                or not _hex(row[3],_HEX32) or not _hex(row[4],_HEX64)
                or not _hex(row[5],_HEX64) or not _hex(row[6],_HEX64)):return None
        return OfficialDshPrior(t,row[2],proof["createdAt"],row[3],row[4],proof["messageId"],row[5])

    def prior(self):
        with self.host.lock:
            h=self.host;t=h._dsh_task
            if not h._task_matches(t) or h._dsh_paused:return None
            return self._prior(t)

    def prior_task(self,task_id):
        # Actual original local creator only, never resurrect persisted
        # unknown/restarted tasks or select by model-supplied raw ID.
        with self.host.lock:
            h=self.host;t=delegation.native_owned(h.assistant,h.dsh_project,task_id)
            return None if t is None else self._prior(t)

    def native_priors(self):
        with self.host.lock:
            h=self.host
            return tuple(p for t in delegation.native_owned_tasks(h.assistant,h.dsh_project)
                         if (p:=self._prior(t)) is not None)

    def can_select(self,prior=None):
        with self.host.lock:
            h=self.host;c=self.configuration()
            if h._closing or c is None or self._pending is not None:return False
            if prior is None:
                # No implicit eviction of a prior, paused, unknown or legacy
                # foreground delegation. An explicit scoped Stop/review is
                # required first, never a fixed new-session fallback.
                return h._dsh_task is None
            return type(prior) is OfficialDshPrior and self.prior()==prior and c.configuration==prior.configuration

    def can_select_target(self,prior=None):
        with self.host.lock:
            h=self.host;c=self.configuration()
            if h._closing or c is None or self._pending is not None or self._target_current is None:return False
            # Explicit authentic fresh target may coexist with other
            # sessions; no reuse or implicit eviction of their task rows.
            if prior is None:return True
            return (type(prior) is OfficialDshPrior and prior.task.native is True
                    and self.prior_task(prior.task.task_id)==prior and c.configuration==prior.configuration)

    def _local_current(self,ticket,task,scope,config,current,claim):
        h=self.host
        try:
            if claim is None:
                owner=h._task_matches(task) and h._dsh_paused is False
            else:
                owner=(delegation.native_owned(h.assistant,h.dsh_project,task.task_id)==task
                       and self._target_current(ticket,claim,task) is True)
            return (self._grant(ticket) is True and current() is True and owner
                    and h.assistant is ticket.profile and h.dsh_project==ticket.project
                    and self.configuration()==config and config.receiver_matches(ticket.scope)
                    and delegation.current(h.assistant,task)
                    and scope["taskId"]==task.task_id and scope["revision"]==task.revision)
        except Exception:return False

    def authoritative_reservation(self,scope):
        # Only the already authenticated original paired carrier calls this.
        with self.host.lock:
            p=self._pending
            if p is None or type(scope) is not dict or p[2]!=scope:return False
            ticket,task,expected,config,current,claim=p
            if not self._local_current(ticket,task,expected,config,current,claim):return False
            try:
                with delegation._db(ticket.profile) as (db,_,__):
                    row=_row(db,task)
                    return (row is not None and row[:2]==(task.task_id,task.revision)
                            and row[6]==_scope_hash(scope) and row[7] in ("reserved","consumed")
                            and delegation.current_in(ticket.profile,db,task))
            except (OSError,ValueError,sqlite3.Error):return False

    def consume(self,scope):
        # Original Host one-use CAS, synchronous at actual official enqueue
        # authorization. No request ID/deadline rewrite or retry.
        with self.host.lock:
            if not self.authoritative_reservation(scope):return False
            ticket,task,expected,config,current,claim=self._pending
            try:
                with delegation._db(ticket.profile,write=True) as (db,_,__):
                    if not delegation.current_in(ticket.profile,db,task):return False
                    n=db.execute("""UPDATE dsh_official_first_submission SET state='consumed'
                        WHERE task_id=? AND revision=? AND request_id=? AND scope_hash=? AND state='reserved'""",
                        (task.task_id,task.revision,expected["requestId"],_scope_hash(expected))).rowcount
                    return n==1
            except (OSError,ValueError,sqlite3.Error):return False

    def _finish(self,ticket,task,scope,status,proof):
        # Record only actual local receipt/unknown. This observation never
        # reactivates a superseded/revoked task or grants future execution.
        try:
            with delegation._db(ticket.profile,write=True) as (db,_,__):
                row=_row(db,task)
                if (row is None or row[:2]!=(task.task_id,task.revision)
                        or row[6]!=_scope_hash(scope) or row[7] not in ("reserved","consumed")):
                    return False
                if status=="submitted" and row[7]!="consumed":return False
                db.execute("""UPDATE dsh_official_first_submission SET state=?,proof=?
                     WHERE task_id=? AND revision=? AND request_id=? AND scope_hash=?""",
                     (status,_canonical(proof) if proof is not None else None,
                       task.task_id,task.revision,scope["requestId"],_scope_hash(scope)))
                return True
        except (OSError,ValueError,TypeError,sqlite3.Error):return False

    def _native_liveness(self,ticket,task_id):
        # Reuse the original per-task Host-life witness. Selecting a
        # neighboring task is not a Stop. Profile/project retirement or
        # original Host shutdown stops this creator's fresh attestations.
        ref=weakref.ref(self.host);profile=ticket.profile;project=ticket.project
        def ready(actual_id,revision):
            h=ref()
            if h is None or actual_id!=task_id or not h.lock.acquire(blocking=False):return False
            try:
                if h._closing or h.assistant is not profile or h.dsh_project!=project:return False
                if revision is None:return True
                t=delegation.native_owned(profile,project,task_id)
                return t is not None and t.revision==revision
            finally:h.lock.release()
        return ready

    def _reserve(self,ticket,goal,relation,session_ref,current,claim=None):
        h=self.host
        if type(ticket) is not HostFirstTicket:return None
        b=ticket.binding;execution=None;keyed=claim is not None
        if keyed:
            from computer_engine.runtime.multi_target_route import TargetClaim
            if (type(claim) is not TargetClaim or claim.request_binding is not b
                    or claim.proposal.decision.binding is not b
                    or claim.proposal.route!="D" or claim.proposal.relation!=relation
                    or claim.target is None or claim.target!=claim.proposal.envelope.target(claim.proposal.alias)
                    or ("D",relation) not in claim.target.allowed
                    or claim.proposal.decision.goal!=goal or claim.execution is None
                    or self._target_current is None):
                return None
            execution=claim.execution
        target=b if execution is None else execution
        with h.lock:
            c=self.configuration()
            if (self._pending is not None or c is None or current() is not True or self._grant(ticket) is not True
                    or h.assistant is not ticket.profile or h.dsh_project!=ticket.project
                    or not c.receiver_matches(ticket.scope)
                    or not _hex(target.task_id,_HEX32) or not _hex(b.request_id,_HEX32)
                    or type(goal) is not str or not goal.strip() or len(goal)>2000
                    or relation not in ("new","continue","revise")
                    or keyed and self._target_current(ticket,claim,None) is not True):return None
            prior=None if relation=="new" else (
                self.prior_task(target.task_id) if keyed else self.prior())
            selectable=self.can_select_target if keyed else self.can_select
            if relation=="new":
                if session_ref is not None or target.dsh_session_ref is not None or target.revision!=1 or not selectable():return None
                ref="session-"+secrets.token_hex(16)
            else:
                if (prior is None or not selectable(prior) or session_ref!=prior.session_ref
                        or target.dsh_session_ref!=prior.session_ref or target.task_id!=prior.task.task_id
                        or target.revision!=prior.task.revision+1
                        or keyed and target.prior_revision!=prior.task.revision):return None
                ref=prior.session_ref
            scope=_scope(ticket,goal,c,ref,prior,execution);scope["relation"]=relation
            def reserve_in(db,task):
                if (task.task_id,task.revision,task.native)!=(target.task_id,target.revision,keyed):return False
                _table(db)
                # Same transaction as original actual delegation. A new
                # candidate session ID may never belong to another task.
                rows=db.execute("SELECT DISTINCT task_id FROM dsh_official_first_submission WHERE session_ref=?",(ref,)).fetchall()
                if prior is None and rows or any(r[0]!=task.task_id for r in rows):return False
                if prior is not None and self._prior_row(prior.task,_row(db,prior.task))!=prior:return False
                # Legacy selected metadata pointer only; preserve prior
                # proof/unknown rows for exact independent reconciliation.
                if not keyed:db.execute("UPDATE dsh_official_first_submission SET slot=NULL WHERE slot=1")
                db.execute("""INSERT INTO dsh_official_first_submission VALUES
                    (?,?,?,?,?,?,?,?,'reserved',NULL)""",
                    (None if keyed else 1,task.task_id,task.revision,ref,b.request_id,scope["goalHash"],
                      c.configuration,_scope_hash(scope)))
                return True
            try:
                if prior is None:
                    stamp=dsh_project.revision(ticket.profile.path,ticket.project)
                    task=delegation.start(ticket.profile,ticket.project,goal,source=b.source,
                          expected_stamp=stamp,expected_predecessor=None,
                          can_tick=self._native_liveness(ticket,target.task_id) if keyed else h._dsh_liveness_probe(),
                          _reserved_task_id=target.task_id,_reserve_in=reserve_in,_native=keyed)
                else:
                    task=delegation.revise(ticket.profile,prior.task,goal,source=b.source,
                          _execution_revision=target.revision,_relation=relation,_reserve_in=reserve_in)
            except (OSError,ValueError,TypeError,sqlite3.Error):
                # Revision CAS may latch the old exact revision. No reset of
                # another task/Session or replay of a candidate.
                return None
            if not keyed:
                h._dsh_task,h._dsh_profile,h._dsh_paused=task,ticket.profile,False
                h._dsh_speech=h._dsh_taken=h._dsh_completed=None
            # Keyed task lives in the ORIGINAL delegation/Host-life rows;
            # don't overwrite the unrelated selected foreground pointer.
            self._pending=(ticket,task,scope,c,current,claim)
            return self._pending

    async def run(self,ticket,goal,relation,session_ref,current,*,_claim=None):
        p=self._reserve(ticket,goal,relation,session_ref,current,_claim)
        if p is None:return DshDispatchReceipt("not_admitted")
        ticket,task,scope,c,current,claim=p;ref=scope["sessionId"]
        status="unknown"
        try:
            if not self.authoritative_reservation(scope):
                status="not_admitted";return DshDispatchReceipt(status,ref)
            raw=await self._dispatch(json.loads(_canonical(scope)),goal,
                     lambda:self.authoritative_reservation(scope),admit=self.consume)
            if (type(raw) is not dict or set(raw)!={"status","session_ref","proof"}
                    or raw["status"] not in ("submitted","unknown","not_admitted")
                    or raw["session_ref"] not in (None,ref)):
                return DshDispatchReceipt("unknown",ref)
            if raw["status"]=="submitted":
                if raw["session_ref"]!=ref or not _proof(raw["proof"],scope) or not self.authoritative_reservation(scope):
                    return DshDispatchReceipt("unknown",ref)
                if not self._finish(ticket,task,scope,"submitted",raw["proof"]):
                    return DshDispatchReceipt("unknown",ref)
                status="submitted"
                return DshDispatchReceipt("submitted",ref)
            if raw["proof"] is not None:return DshDispatchReceipt("unknown",ref)
            status=raw["status"]
            return DshDispatchReceipt(status,ref)
        except Exception:
            return DshDispatchReceipt("unknown",ref)
        finally:
            with self.host.lock:
                if status!="submitted":self._finish(ticket,task,scope,status,None)
                if self._pending is p:self._pending=None

    async def run_target(self,ticket,claim,current):
        """Actual independent target submission; explicit v2 capability only.

        Existing in-process typed claim is the same one original completed
        request, never a new Binding. Authenticated wire integration must
        attest an equivalent exact original claim and current target permit.
        """
        from computer_engine.runtime.multi_target_route import TargetClaim
        if (type(claim) is not TargetClaim or claim.proposal.route!="D" or claim.execution is None
                or self._target_current is None or not callable(current)):
            return DshDispatchReceipt("not_admitted")
        return await self.run(ticket,claim.proposal.decision.goal,claim.proposal.relation,
                              claim.execution.dsh_session_ref,current,_claim=claim)

    def adapter(self):
        # No implicit direct use of the older one-shot gateway.ask().
        return OfficialDshExecutionAdapter(
          new=lambda t,g,s,c:self.run(t,g,"new",s,c),
          continue_=lambda t,g,s,c:self.run(t,g,"continue",s,c),
          revise=lambda t,g,s,c:self.run(t,g,"revise",s,c),
          current=self._grant)

    def stop_local(self,task_id,revision):
        # Exact local revocation only. A pending/active actual Session
        # Stop needs its own authenticated original owner receipt.
        h=self.host
        with h.lock:
            # Exact actual local keyed owner, not the selected legacy
            # foreground pointer or another Session. No global reset.
            native=delegation.native_owned(h.assistant,h.dsh_project,task_id,live=False)
            if native is not None and native.revision==revision:
                delegation.revoke(h.assistant,native)
                return False # official active Stop still unknown
            t=h._dsh_task
            if not h._task_matches(t) or (t.task_id,t.revision)!=(task_id,revision):return False
            h._dsh_paused=True
            stopped=delegation.revoke(h.assistant,t)
            # Do not close/reset the whole paired application and don't
            # advertise an external Stop proved by this DB operation.
            h.phase,h.detail="error","本机已阻断该委托；未确认原 DSH 执行停止，请核对。"
            # Keep the exact paused/unknown foreground reference until
            # actual reconciliation. It cannot silently create a successor
            # while the previous official execution may still be active.
            return False

    def retire_native_owned(self,profile,project):
        # Original local shutdown/profile retirement only; no external
        # completion/Stop claim. Do not enumerate or adopt other processes'
        # persisted tasks. Each exact creator gets its own veto.
        for task in delegation.native_owned_tasks(profile,project,live=False):
            delegation.revoke(profile,task)
