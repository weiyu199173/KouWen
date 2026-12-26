"""Existing independent root's explicit long-task admission and local feedback.

The original owner/model understands the goal. One real native confirmation
authorizes the exact future plan before the same private official Schedule
port accepts it. No model is called here, no application or clock is opened,
and no foreground task is replaced to manufacture a schedule.
"""
from contextlib import closing
from dataclasses import dataclass,field
from datetime import datetime,timezone
import json,secrets,sqlite3,time
from pathlib import Path
from zoneinfo import ZoneInfo
from .official_schedule_authority import OfficialScheduleAuthority,_utc
from .official_schedule_port import OfficialScheduleOwnerPort
from .root_intent import RootProposal
from .session import _append_recent_turn
from . import delegation,dsh_project,schedule_plan as rules


def system_zone():
    """Only the actual system-configured timezone, never a guessed locale."""
    try:
        p=Path("/etc/localtime").resolve(strict=True)
        name=str(p.relative_to("/usr/share/zoneinfo"))
        ZoneInfo(name);return name
    except (OSError,ValueError,KeyError):return None


@dataclass(eq=False,frozen=True,slots=True,repr=False)
class _Approval:
    job:object
    proposal:RootProposal
    session_id:str
    expires_ms:int
    allow_restart:bool=False
    plan_json:str|None=field(default=None,repr=False)


class RootSchedule:
    def __init__(self,root,ordinary,present,*,port_factory=OfficialScheduleOwnerPort,zone=None):
        if not callable(present) or not callable(port_factory):raise ValueError("native schedule approval required")
        self.root,self.host,self.present=root,root.host,present
        self.zone=zone if zone is not None else system_zone()
        self.approval=None;self._plans=[];self._feedback=None;self._review_job=None;self._brief_ids={};self._brief_cache={};self._brief_checked=0.
        self.authority=OfficialScheduleAuthority(root.profile,root,approve=self._authorize,
            current=root._owner_current,verify_result=lambda *_:False)
        self.port=port_factory(ordinary,self.authority,root,self.host.lock)

    def start(self):
        if not self.port.start():return False
        candidates=self.authority.restoration_candidates(self.root)
        for permit,id,stored in candidates:
            p=json.loads(permit.request_json)
            self._plans.append((p["title"],permit));self._brief_ids[permit.scope]=secrets.token_hex(12)
            if hasattr(self.port,"queue_restore"):self.port.queue_restore(permit,id,stored)
        return True

    def clock(self):
        if not self.root._owner_current() or not (self.port.available() or self._plans):return None
        return (datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00","Z"),self.zone)

    def _cheap_current(self,job):
        h=self.host
        return (self.root.active is job and h._local_reply is job.turn and not job.turn.revoked
                and self.root._previous() is job.previous and self.root._owner_current())

    def review(self,job,p):
        # Called outside the original Host lock; native UI responds on its
        # owner thread, so Stop or profile replacement can still intervene.
        if (type(p) is not RootProposal or p.origin is not job.intent or p.kind!="schedule" or
                not self.root._current(job) or not self.port.available()):return None
        plan=None
        if p.schedule_timing is not None:
            try:
                timing=json.loads(p.schedule_timing);choice=json.loads(p.schedule_target)
                selected=None
                if choice["kind"]=="session":
                    matches=[self.authority.selected_session(self.root,q) for title,q in self._plans if title==choice["title"]]
                    matches={s for s in matches if s is not None}
                    if len(matches)!=1:return None
                    selected=matches.pop()
                plan={"title":p.title,"prompt":p.goal,"timing":timing,"target":rules.official_target(choice,selected)}
            except (ValueError,TypeError,KeyError,OSError):return None
        with self.host.lock:
            if not self.root._current_locked(job):return None
            self._review_job=job
            self.host.phase="awaiting_approval"
            self.host.detail="已理解这项长期任务，请确认执行时间和授权截止。"
        try:answer=self.present(p,lambda:self.root._current(job) and self.port.available())
        except Exception:return None
        finally:
            with self.host.lock:
                if self._review_job is job:self._review_job=None
        restart=False
        if plan is None:
            expires=answer
            if type(expires) is not int or not _utc(p.at)<expires<2**53:return None
        else:
            if not rules.exact(answer,("expiresMs","allowRestart")) or type(answer["allowRestart"]) is not bool:return None
            expires=answer["expiresMs"];restart=answer["allowRestart"]
            if type(expires) is not int or not time.time()*1000<expires<2**53:return None
        with self.host.lock:
            if not self.root._current_locked(job) or not self.port.available():return None
            a=_Approval(job,p,"session-"+secrets.token_hex(16),expires,restart,
                        json.dumps(plan,ensure_ascii=False,separators=(",",":")) if plan is not None else None)
            self.approval=a
            return a

    def withdraw_review_locked(self,reply_id):
        # Original reply Stop did not allow awaiting_approval. Only this exact
        # native schedule confirmation extends that local withdrawal, never
        # another operation, old page, or already-created schedule.
        j=self._review_job;h=self.host
        if (j is None or self.root.active is not j or h._local_reply is not j.turn
                or j.turn.revoked or h.phase!="awaiting_approval" or type(reply_id) is not str or j.turn.id!=reply_id):
            return False
        j.turn.revoked=True
        h.phase="stopping";h.detail="已撤回这次长期任务确认，未创建计划。"
        return True

    def _authorize(self,who,task,a,raw,expires,restart):
        if (who is not self.root or type(a) is not _Approval or self.approval is not a
                or not self._cheap_current(a.job) or task.goal!=a.proposal.goal or
                expires!=a.expires_ms or restart is not a.allow_restart):return False
        if a.plan_json is not None:return json.loads(raw)==json.loads(a.plan_json)
        expected={"title":a.proposal.title,"prompt":a.proposal.goal,
                  "timing":{"kind":"at","at":a.proposal.at},
                  "target":{"kind":"session","sessionId":a.session_id}}
        return json.loads(raw)==expected

    def _append(self,job,message):
        # The same original recent conversation, no second history store.
        try:
            with closing(sqlite3.connect(self.root.path.as_uri()+"?mode=rw",uri=True,timeout=0)) as db,db:
                db.execute("PRAGMA secure_delete=ON");db.execute("BEGIN IMMEDIATE")
                if (not self._cheap_current(job) or db.execute("SELECT epoch FROM chat_epoch WHERE k=1").fetchone()!=(job.epoch,)
                        or delegation._project_stamp(db,self.root.project)!=job.stamp):
                    return False
                _append_recent_turn(db,job.epoch,job.intent.text,message)
            return True
        except (ValueError,OSError,sqlite3.Error):return False

    def finish_locked(self,job,p,a):
        """Return local user-visible evidence, not a claim of task success."""
        if (type(p) is not RootProposal or p.origin is not job.intent or
            not self.root._current_locked(job)):return None
        if p.kind=="schedule":
            if not self.port.available():return None
            if type(a) is not _Approval or a is not self.approval or a.job is not job or a.proposal is not p:
                return None
            if job.voice is not None and not job.voice.claim():return None
            try:
                approved=json.loads(a.plan_json) if a.plan_json is not None else None
                permit=self.authority.prepare_independent(self.root,project=self.root.project,
                    source="voice" if job.voice is not None else "text",stamp=job.stamp,
                    previous=job.previous,epoch=job.epoch,session_id=a.session_id,title=p.title,
                    prompt=p.goal,at=p.at,expires_ms=a.expires_ms,approval=a,
                    root_current=lambda:self._cheap_current(job),timing=approved["timing"] if approved else None,
                    target=approved["target"] if approved else None,allow_restart=a.allow_restart)
            finally:self.approval=None
            if permit is None:return None
            self._plans.append((p.title,permit));self._brief_ids[permit.scope]=secrets.token_hex(12)
            accepted=self.port.queue_create(permit)
            message=("已确认长期任务，正在等待官方创建回执。" if accepted else
                     "长期任务本机已登记，未确认官方创建，不自动重试。")
            self._append(job,message)
            self._feedback=(job.turn.id,permit,message,"create")
            return message
        if p.kind=="stop_schedule":
            matches=[permit for title,permit in self._plans if title==p.title
                     and self.authority.local_status(self.root,permit) not in ("revoked","settled")]
            if len(matches)!=1:return None
            if job.voice is not None and not job.voice.claim():return None
            permit=matches[0];accepted=self.port.queue_stop(permit);self._brief_checked=0.
            message=("已撤回这项长期任务的本机授权，等待官方后续停止核对。" if accepted else
                     "已撤回这项长期任务的本机授权，未确认官方停止，请在官方自动化核对。")
            self._append(job,message)
            self._feedback=(job.turn.id,permit,message,"stop") if accepted else None
            return message
        return None

    def refresh_locked(self):
        # Only the original currently visible reply can receive a later
        # receipt. A newer user turn or different result is never overwritten.
        f=self._feedback;h=self.host
        if f is None:return
        id,permit,previous,op=f
        last=self.root._last_reply
        if (last is None or last[0]!=id or h.detail!=previous or h.phase!="done"
                or self.root.active is not None or not self.root._owner_current()):
            self._feedback=None;return
        state=self.port.result(permit)
        if op=="create":
            if state=="created":
                message="长期任务已在官方自动化中创建，尚未执行。"
                self._feedback=(id,permit,message,"observe")
            elif state=="unknown":
                message="未确认官方创建，未自动重试。请在官方自动化核对。"
                self._feedback=None
            else:return
        elif op=="observe":
            live=self.authority.local_status(self.root,permit)
            if live=="delivered" and previous!="长期任务已送达官方会话，结果待核对。":
                message="长期任务已送达官方会话，结果待核对。"
                self._feedback=(id,permit,message,"observe")
            elif live=="active" and previous=="长期任务已送达官方会话，结果待核对。":
                message="官方长期任务本轮已结束，后续仍由官方计划调度。"
                self._feedback=(id,permit,message,"observe")
            elif live=="settled":
                message="官方长期任务本轮已结束，实际结果仍待核对。";self._feedback=None
            elif live=="revoked":
                message="长期任务本机授权已撤回，官方停止状态仍需核对。";self._feedback=None
            else:return
        else:
            if state=="paused_future_only":message="已暂停未来调度；已开始的工作仍需核对。"
            elif state=="no_future_timer":message="已撤回本机授权，官方无后续定时；已发任务结果仍需核对。"
            elif state in ("unknown","current_stop_unconfirmed"):message="本机授权已撤回，官方停止仍待核对。"
            else:return
            self._feedback=None
        h.detail=message;self.root._last_reply=(id,"reply",message,h._reply_source)

    def public_briefs_locked(self):
        # At most three recent local-display-only observations. No task/plan
        # capability, official Session ID, scope token, raw prompt or claims
        # of verified effects. The official Automation remains the full list.
        if not self.root._owner_current():return []
        now=time.monotonic()
        if now-self._brief_checked>=.4:
            self._brief_checked=now
            for title,p in self._plans[-3:]:
                status=self.authority.local_status(self.root,p)
                old=self._brief_cache.get(p.scope)
                if status in ("prepared","creating","active","delivered","settled","creation_unknown","revoked","unknown") and (old is None or old["status"]!=status):
                    self._brief_cache[p.scope]={"id":self._brief_ids[p.scope],"title":title,"status":status,
                        "serial":1 if old is None else old["serial"]+1,"goalVerified":False}
        return [dict(self._brief_cache[p.scope]) for _,p in self._plans[-3:] if p.scope in self._brief_cache]

    def close(self):self.port.close()
