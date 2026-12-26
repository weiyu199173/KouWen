"""One independent Root, separately owned original official background jobs.

The primary foreground delegation and physical lease remain untouched. Each
additional explicitly independent DSH objective receives the original SQLite
profile's exact backend-only task, its own authenticated transport, history
observation and native Stop veto. No second scheduler or Agent engine.
"""
from dataclasses import dataclass,field,replace
import sqlite3
import threading
import secrets

from . import backend_registry,delegation,dsh_project,task_history

@dataclass(eq=False,slots=True)
class _Lane:
    name:str
    task:object
    link:object
    owner:tuple
    epoch:int
    request:str
    ticket:object
    voice:object
    events:list=field(default_factory=lambda:["accepted"])
    receipt:object=None
    status:str="active"
    revoked:bool=False
    admitted:bool=False
    title:str|None=None

class RootParallel:
    def __init__(self,root):
        self.root=root;self.lanes={};self.number=0;self.closed=False
    def available(self):
        from .official_ordinary_link import OfficialOrdinaryLink
        h=self.root.host
        return not self.closed and type(h.dsh) is OfficialOrdinaryLink and h._dsh_text_only and h.dsh.parallel_available()
    def _context_current(self,lane):
        r=self.root
        try:
            if self.closed or lane.revoked or self.lanes.get(lane.name) is not lane or not r._owner_current():return False
            with delegation._db(r.profile) as (db,_,__):
                return (db.execute("SELECT epoch FROM chat_epoch WHERE k=1").fetchone()==(lane.epoch,)
                     and delegation.text_current_in(r.profile,db,lane.task))
        except (OSError,ValueError,sqlite3.Error):return False
    def snapshot(self):
        return tuple((n,l.task,l.status) for n,l in self.lanes.items()
                     if l.status in ("active","completed") and self._context_current(l))
    def public_briefs_locked(self):
        from .official_ordinary_navigation import safe_title,parallel_view_locked
        rows=[]
        if not self.root._owner_current():return rows
        try:
            with delegation._db(self.root.profile) as (db,_,__):
                current_epoch=db.execute("SELECT epoch FROM chat_epoch WHERE k=1").fetchone()
        except (OSError,ValueError,sqlite3.Error):return rows
        for l in self.lanes.values():
            if l.ticket is None or current_epoch!=(l.epoch,) or not self._context_current(l) and l.status not in ("stopped","unknown"):continue
            row=dict(taskId=l.task.task_id,revision=l.task.revision,turn=l.ticket.turn,status=l.status,title=l.title if safe_title(l.title) else None,available=False)
            if l.status=="completed":
                nav=parallel_view_locked(self.root.host,row)
                if nav is not None:row.update(title=nav["title"],available=nav["available"])
            rows.append(row)
        return rows
    def _tick(self,task_id,revision):
        h=self.root.host
        if not h.lock.acquire(blocking=False):return False
        try:
            l=next((l for l in self.lanes.values() if l.task.task_id==task_id),None)
            return l is not None and not l.revoked and not self.closed and (revision is None or l.task.revision==revision and self._context_current(l))
        finally:h.lock.release()
    def _wire_current(self,l):
        with self.root.host.lock:
            return (l.status=="active" and self._context_current(l)
                  and (l.voice is None or l.link.voice_handed_off(l.voice) or l.voice.current()))
    def _new_ticket(self,l):
        h=self.root.host;h._native_text_serial+=1
        return task_history.begin(self.root.profile,l.task,h._native_text_serial,kind="text",receiver=h._dsh_text_receiver,official_request_id=l.request)
    def _reserve(self,l):
        return l.link.reserve() if l.voice is None else l.link.reserve_voice(l.voice)
    def start(self,job,proposal):
        r=self.root;h=r.host
        if not self.available() or not r._current_locked(job) or proposal.origin is not job.intent or proposal.kind not in ("independent","delegate") or r.authorize_dsh(job.intent,proposal) is not True:return False
        if not proposal.goal or len(proposal.goal)>2000:return False
        # Only an actually requested new objective while the old one is
        # running, or when an owned parallel job is selected. Never silently
        # create a successor for an unknown or amended original task.
        fence=r._physical_fence()
        if fence is False:return False
        if job.detached_backend is not None:
            if not r._active_ordinary() or proposal.kind!="independent":return False
        elif not self.lanes:
            # Migration was never permission to restore prior work. After a
            # restart an explicitly new ordinary objective can use a fresh
            # lane if the original historical physical fence still exists.
            try:
                with delegation._db(r.profile) as (db,_,__):
                    if fence is None or not backend_registry.is_many(db):return False
            except (OSError,ValueError,sqlite3.Error):return False
        return self._start_authorized(job,proposal,fence,lambda:r._current_locked(job))

    def start_during_visual(self,job,proposal,w,current):
        # The original foreground task keeps its native authority. A new
        # explicitly independent objective enters only the separate backend
        # registry and official Session lane, never the foreground slot.
        r=self.root;h=r.host
        if (not self.available() or not callable(current) or current() is not True
                or r.work is not w or r.active is not w.job or h._local_reply is not w.job.turn
                or job.previous is not w.task or job.intent.task is not w.task
                or job.intent.visual_control is None or job.voice is None
                or job.voice.text!=job.intent.text or proposal.origin is not job.intent
                or proposal.kind!="independent" or not proposal.goal or len(proposal.goal)>2000
                or r.authorize_dsh(job.intent,proposal) is not True):return False
        fence=r._physical_fence()
        if fence is not None:return False
        return self._start_authorized(job,proposal,fence,current)

    def advance_dialogue_epoch(self,old,new):
        # Only a caller's exact already-committed local append may advance
        # active independent jobs. A memory Forget or arbitrary epoch change
        # must still invalidate them. Host.lock serializes actual wire gates.
        r=self.root
        if type(old) is not int or type(new) is not int or new!=old+1 or not r._owner_current():return False
        try:
            with delegation._db(r.profile) as (db,_,__):
                if db.execute("SELECT epoch FROM chat_epoch WHERE k=1").fetchone()!=(new,):return False
                for l in self.lanes.values():
                    if l.epoch==old and (l.status in ("active","completed") and not l.revoked and
                        delegation.text_current_in(r.profile,db,l.task)):
                        l.epoch=new
            return True
        except (OSError,ValueError,sqlite3.Error):return False

    def _start_authorized(self,job,proposal,fence,current):
        r=self.root;h=r.host
        if current() is not True:return False
        if any(l.status in ("unknown","stopped") and proposal.goal.strip() in (l.task.goal.strip(),l.task.original_goal.strip()) for l in self.lanes.values()):return False
        if task_history.retired_visual_goal(r.profile,r.project,proposal.goal,job.intent.text):return False
        link=h.dsh.parallel_link(h.lock)
        if link is None:return False
        try:
            task=backend_registry.start(r.profile,r.project,proposal.goal,source="voice" if job.voice else "text",
                root_request_id=job.intent.request_id,expected_stamp=job.stamp,expected_chat_epoch=job.epoch,
                physical_fence=fence,current=current,can_tick=self._tick)
            self.number+=1;name="p"+str(self.number)
            lane=_Lane(name,task,link,(r.profile,r.path,r.project,job.stamp),job.epoch,secrets.token_hex(12),None,job.voice)
            self.lanes[name]=lane
            if not self._reserve(lane):raise ValueError("parallel input changed")
            lane.ticket=self._new_ticket(lane)
            if lane.ticket is None or not link.bind_history_observation(lane.owner,task,lane.request,lane.ticket):raise ValueError("parallel history not current")
            from .independent_root import RootDispatch
            dispatch=RootDispatch(r,job,proposal,True,True,fence)
            self._spawn(lane,dispatch)
            return True
        except (OSError,ValueError,sqlite3.Error,RuntimeError):
            if "lane" in locals():self.stop_lane(lane)
            elif "task" in locals():delegation.revoke(r.profile,task)
            link.close();return False
    def _spawn(self,l,dispatch):
        threading.Thread(target=self._ask,args=(l,dispatch),name="kw-parallel-dsh",daemon=True).start()
    def _persist(self,l):
        return task_history.append(self.root.profile,l.ticket,l.events,official_session=l.receipt)
    def _ask(self,l,dispatch):
        def current():return self._wire_current(l)
        def admit():
            with self.root.host.lock:
                if not current() or l.admitted:return False
                l.admitted=True;return True
        def progress(stage,request):
            with self.root.host.lock:
                if not current() or request!=l.request or stage not in ("handoff","sdk_received","model_step","text_formed"):return
                if stage in l.events:return
                if stage=="sdk_received":l.receipt=l.link.accepted_session(l.owner,l.task.task_id,l.task.revision,l.request)
                l.events.append(stage);self._persist(l)
        try:
            answer=l.link.ask(l.owner,l.request,dispatch.job.intent.text,admit,task_id=l.task.task_id,revision=l.task.revision,current=current,
                 on_progress=lambda stage:progress(stage,l.request),on_wire_progress=progress,root_dispatch=dispatch)
        except Exception:answer=None
        with self.root.host.lock:
            if not current():return
            if (type(answer) is str and answer.strip() and l.receipt is not None and l.events[-1:]==["text_formed"]):
                l.events.append("reply")
                if self._persist(l):
                    l.status="completed"
                    fact=l.link._navigation_completion
                    l.title=fact[1] if fact and fact[0] is l.receipt else None
                    return
            l.events[-1:]=["failed"] if l.events[-1:]==["reply"] else l.events[-1:]+["failed"]
            self._persist(l);l.status="unknown";l.revoked=True;l.link.close();delegation.close_owned(self.root.profile,l.task)
    def stop_lane(self,l):
        if self.lanes.get(l.name) is not l or l.status!="active":return False
        l.revoked=True
        # The exact local withdrawal is known separately from effects; stop
        # closes only the already authenticated official lane's own socket.
        l.link.close()
        known=delegation.revoke(self.root.profile,l.task)
        if known and l.ticket is not None:task_history.stopped(self.root.profile,l.ticket)
        l.status="stopped" if known else "unknown"
        return known
    def control(self,job,proposal):
        r=self.root
        witness=next((x for x in job.intent.parallel_tasks if x[0]==proposal.target),None)
        l=self.lanes.get(proposal.target)
        if (witness is None or l is None or l.task is not witness[1] or l.status!=witness[2]
                or not r._current_locked(job) or not self._context_current(l)):return False
        if proposal.kind=="stop_parallel":
            if job.voice is not None and not job.voice.claim():return False
            return self.stop_lane(l)
        if proposal.kind not in ("continue_parallel","revise_parallel") or r.authorize_dsh(job.intent,proposal) is not True:return False
        # Normalize only the transport action. Model carrier recorded the
        # exact current derived goal hash under the corresponding action.
        kind="continue" if proposal.kind=="continue_parallel" else "revise"
        from .independent_root import RootDispatch
        from .root_intent import RootProposal
        intro=replace(job,previous=l.task)
        p=RootProposal(job.intent,kind,goal=proposal.goal)
        d=RootDispatch(r,intro,p,False,True,r._physical_fence())
        if l.status=="completed":
            if kind!="continue" or not delegation.text_allow_followup(r.profile,l.task,expected_chat_epoch=job.epoch):return False
            l.voice=job.voice;l.request=secrets.token_hex(12)
            if not self._reserve(l):return False
            l.status="active";l.admitted=False;l.events=["accepted"];l.receipt=None;l.title=None;l.ticket=self._new_ticket(l)
            if l.ticket is None or not l.link.bind_history_observation(l.owner,l.task,l.request,l.ticket):
                self.stop_lane(l);return False
            self._spawn(l,d);return True
        old=l.task;request=l.request;new_request=secrets.token_hex(12)
        def advance(mode):
            if not r._current_locked(job) or not self._context_current(l) or l.task is not old:raise ValueError("parallel task changed")
            actual=delegation.revise_active_text(r.profile,old,proposal.goal,source="voice" if job.voice else "text",expected_stamp=job.stamp,expected_chat_epoch=job.epoch) if mode=="steer" else old
            if l.ticket is not None:task_history.superseded_text(r.profile,l.ticket,actual)
            l.task=actual;l.request=new_request;l.voice=job.voice;l.events=["accepted"];l.receipt=None;l.ticket=self._new_ticket(l)
            if l.ticket is None:raise ValueError("parallel amendment history not current")
            return actual,l.ticket
        return l.link.prepare_amendment(old,request,l.owner,new_request,d,advance)
    def close(self):
        for l in tuple(self.lanes.values()):
            if l.status=="active":self.stop_lane(l)
            else:
                l.link.close();delegation.close_owned(self.root.profile,l.task)
        self.closed=True
