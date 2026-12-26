"""One original Host-owned conversation ingress; models only propose.

No new archive, provider, credentials, renderer authority or DSH session for
plain replies. The trusted launcher supplies the selected model and permission
callbacks; this module does not discover a service or enable network/device use.
"""
from contextlib import closing
from dataclasses import dataclass,field
import sqlite3
import threading

from . import delegation,dsh_project
from .root_intent import RootIntent,RootProposal
from .session import Assistant,_append_recent_turn


@dataclass(frozen=True,slots=True,repr=False)
class _RootTurn:
    intent:RootIntent
    turn:object
    profile:Assistant
    epoch:int
    stamp:object
    previous:object
    voice:object
    explicit_new:bool


@dataclass(frozen=True,slots=True,repr=False)
class RootDispatch:
    """Private, one-use original Host proposal admission, never renderer data."""
    owner:object
    job:_RootTurn
    proposal:RootProposal
    fresh:bool

    def epoch_current(self):
        return self.owner._epoch_current(self.job)


class IndependentRootOwner:
    def __init__(self,host,model,*,authorized,authorize_dsh,share_recent=False,share_task=False):
        if (not all(callable(x) for x in (getattr(model,"available",None),getattr(model,"run",None),
                authorized,authorize_dsh)) or type(share_recent) is not bool or type(share_task) is not bool
                or not isinstance(host.assistant,Assistant)):
            raise ValueError("Exact local owner and selected model required")
        self.host,self.model=host,model
        self.profile,self.path,self.project=host.assistant,host.assistant.path,host.dsh_project
        self.authorized,self.authorize_dsh=authorized,authorize_dsh
        self.share_recent,self.share_task=share_recent,share_task
        self.active=self._dispatch=None
        self._last_reply=None
        self._dispatch_used=False
        self._last_voice=None
        self._closed=False

    def _owner_current(self):
        h=self.host
        try:
            return (not self._closed and not h._closing and h.assistant is self.profile
                and h.dsh_project==self.project and self.profile._profile_file_current(self.path)
                and self.authorized() is True)
        except Exception:return False

    def available(self):
        try:return self._owner_current() and self.model.available() is True
        except Exception:return False

    def can_accept(self):
        return self.active is None and self.host._local_reply is None and self.available()

    def close(self):
        self._closed=True

    def _epoch_current(self,job):
        try:
            if not self._owner_current() or not dsh_project.matches(self.path,self.project,job.stamp):return False
            with delegation._db(self.profile) as (db,_,__):
                return db.execute("SELECT epoch FROM chat_epoch WHERE k=1").fetchone()==(job.epoch,)
        except (ValueError,OSError,sqlite3.Error):return False

    def _task_current(self,job):
        h=self.host
        if h._dsh_task is not job.previous:return False
        t=job.intent.task
        # A previous unknown task never gains admission from a model reply.
        # Direct conversation remains independent of a failed DSH connection.
        if t is None:return True
        return (h._task_matches(t) and not h._dsh_paused
            and delegation.current(self.profile,t)
            and (job.intent.task_state!="completed" or h._dsh_completed is t))

    def _current_locked(self,job):
        h=self.host
        return (self.active is job and h._local_reply is job.turn and not job.turn.revoked
            and self._epoch_current(job) and self._task_current(job)
            and (job.voice is None or job.voice.current()))

    def _current(self,job):
        with self.host.lock:return self._current_locked(job)

    def submit(self,text,*,explicit_new=False,voice=None):
        """Called only under the existing actual Host input lock."""
        h=self.host
        if (not self.can_accept() or h.task is not None or h._external_active
            or type(text) is not str or not text.strip()
            or type(explicit_new) is not bool):return False
        if voice is not None:
            from .official_ordinary_voice import OrdinaryVoiceReceipt
            if (type(voice) is not OrdinaryVoiceReceipt or voice.controller is not h._ordinary_voice
                or voice.link is not h.dsh or voice.text!=text or not voice.current()):return False
            order=(voice.generation,voice.epoch,voice.ordinal)
            if self._last_voice is not None and order<=self._last_voice:return False
        from desktop.host import _LocalReply
        turn=_LocalReply()
        previous=h._dsh_task;selected=None;state=None
        try:
            stamp=dsh_project.revision(self.path,self.project)
            with delegation._db(self.profile) as (db,_,__):
                epoch=db.execute("SELECT epoch FROM chat_epoch WHERE k=1").fetchone()[0]
                rows=tuple(db.execute("SELECT role,body FROM recent ORDER BY id")) if self.share_recent else ()
                if (self.share_task and h._dsh_unknown_stop is None and h._task_matches(previous) and not h._dsh_paused
                        and delegation.current_in(self.profile,db,previous)):
                    selected=previous
                    state="completed" if h._dsh_completed is previous else "active"
            intent=RootIntent(turn.id,text,history=rows,task=selected,task_state=state,share_task=selected is not None)
            job=_RootTurn(intent,turn,self.profile,epoch,stamp,previous,voice,explicit_new)
        except (ValueError,OSError,sqlite3.Error,TypeError):return False
        if not self._epoch_current(job):return False
        if voice is not None:self._last_voice=order
        self._last_reply=None
        self.active=job;h._local_reply=turn
        h._reply_source=None;h.phase="thinking";h.detail="正在理解你的话。"
        threading.Thread(target=self._run,args=(job,),name="kw-root-intent",daemon=True).start()
        return True

    def reply_view(self,state):
        # A projection token is only an exact current reply notification,
        # never a task identifier or a receipt of external action.
        h=self.host;last=self._last_reply
        if (last is None or not self._owner_current() or h.phase!="done" or state.get("phase")!="done"
                or h.detail!=last[2] or state.get("detail")!=last[2]
                or h._reply_source!=last[3] or state.get("replySource")!=last[3]):return None
        return dict(id=last[0],status=last[1])

    def _publish_locked(self,job,proposal):
        # Reuse the original recent/chat_epoch transaction, never store a
        # second transcript or regard a model's description as action evidence.
        if not self._current_locked(job):return False
        if job.voice is not None and not job.voice.claim():return False
        try:
            with closing(sqlite3.connect(self.path.as_uri()+"?mode=rw",uri=True,timeout=0)) as db,db:
                db.execute("PRAGMA secure_delete=ON")
                db.execute("BEGIN IMMEDIATE")
                if (not self._owner_current() or db.execute("SELECT epoch FROM chat_epoch WHERE k=1").fetchone()!=(job.epoch,)
                    or delegation._project_stamp(db,self.project)!=job.stamp
                    or job.intent.task is not None and not delegation.current_in(self.profile,db,job.intent.task)):
                    return False
                _append_recent_turn(db,job.epoch,job.intent.text,proposal.message)
                if not self._owner_current():raise ValueError("owner replaced")
            return True
        except (ValueError,OSError,sqlite3.Error):return False

    def admit_dispatch(self,dispatch,*,prompt,source,fresh,task_goal):
        """Verified once by the original Host (not by the model or renderer)."""
        job=dispatch.job if type(dispatch) is RootDispatch else None
        if (dispatch is not self._dispatch or self._dispatch_used or job is None
                or dispatch.owner is not self or self.active is not job or self.host._local_reply is not None
                or job.turn.revoked or not self._epoch_current(job) or not self._task_current(job)
                or dispatch.proposal.origin is not job.intent or prompt!=job.intent.text or fresh is not dispatch.fresh
                or source!=("voice" if job.voice is not None else "text")
                or task_goal!=(dispatch.proposal.goal if fresh else None)):
            return False
        self._dispatch_used=True
        return True

    def _delegate_locked(self,job,proposal):
        h=self.host
        if (h._dsh_unknown_stop is not None or not self._current_locked(job)
                or self.authorize_dsh(job.intent,proposal) is not True):return False
        previous=job.previous;kind=proposal.kind
        # The existing DSH slot is single-foreground. Don't revive paused or
        # unknown effects, and don't claim parallel roots or active revision.
        # The official receipt and current original delegation must agree.
        followup=kind=="continue" and not job.explicit_new
        if followup:
            if job.intent.task is not previous or previous is None or job.intent.task_state!="completed":
                return False
        elif kind in ("delegate","independent"):
            if previous is not None and (job.intent.task is not previous or job.intent.task_state!="completed"):return False
            if not proposal.goal or len(proposal.goal)>2000:return False
        else:return False
        if not self._current_locked(job):return False
        dispatch=RootDispatch(self,job,proposal,not followup)
        self._dispatch=dispatch;self._dispatch_used=False
        h._local_reply=None
        try:
            # Keep the original complete input and voice receipt here.
            # The original private connector separately signs rootExecution
            # and dispatches the actual model-proposed goal to DSH.
            return h._ask_dsh_locked(job.intent.text,source="voice" if job.voice is not None else "text",
                fresh=dispatch.fresh,task_goal=proposal.goal if dispatch.fresh else None,
                voice_current=job.voice.current if job.voice is not None else None,root_dispatch=dispatch)
        finally:self._dispatch=None

    def _run(self,job):
        proposal=None
        try:
            with self.host.lock:
                if not self._current_locked(job):return
                job.turn.send_admitted=True
            result=self.model.run(job.intent,lambda:self._current(job))
            if (type(result) is dict and set(result)=={"kind","status","text"}
                    and result["kind"]=="root-model-text" and result["status"]=="completed"):
                proposal=job.intent.parse(result["text"])
        except Exception:
            proposal=None
        finally:
            h=self.host
            with h.lock:
                if self.active is not job:return
                try:
                    if not self._current_locked(job):
                        if h._local_reply is job.turn and not h._closing:
                            h.phase="done";h.detail="本轮已撤回或上下文已变更。";h._reply_source="local_chat_cancelled"
                        return
                    if type(proposal) is RootProposal and proposal.origin is job.intent:
                        if proposal.kind in ("reply","clarify") and self._publish_locked(job,proposal):
                            h.phase="done";h.detail=proposal.message
                            h._reply_source="local_chat" if proposal.kind=="reply" else "local_clarification"
                            self._last_reply=(job.turn.id,proposal.kind,proposal.message,h._reply_source)
                            return
                        if proposal.kind in ("delegate","continue","independent") and self._delegate_locked(job,proposal):
                            return
                    # Never pretend that unsupported action/memory/revision
                    # proposals were executed or send them via a fallback.
                    h.phase="error";h.detail="本轮能力或授权未核实，没有继续派发。";h._reply_source="local_validation_rejection"
                except Exception:
                    h.phase="error";h.detail="本轮未取得核实回执，不自动重试。";h._reply_source="local_validation_rejection"
                finally:
                    if h._local_reply is job.turn:h._local_reply=None
                    self.active=None
