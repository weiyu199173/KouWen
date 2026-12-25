"""Private one-step experimental carrier, only on the authenticated official
pair fixture. No owner cookie, new task/Agent, provider, visual media transfer
or independently-granted permission. Existing private Host Scope is authority.
"""
from dataclasses import dataclass
import re
import secrets
import threading
import time

@dataclass(frozen=True,eq=False)
class VisualParent:
    host:object
    task:object
    turn:object
    owner:tuple
    selection:object

@dataclass(frozen=True,eq=False)
class VisualRequest:
    call_id:str
    decision:str

class ActiveVisualPair:
    def __init__(self,link,parent,peer,nonce,session,deadline):
        self.link,self.parent,self.peer=link,parent,peer
        self.nonce,self.session,self.deadline=nonce,session,deadline
        self.retired=threading.Event()
        self.attempt=self.scope=self.proof=self.request=self.claim=None
        self._received=threading.Event()
        self._lock=threading.Lock()
        self._send_lock=threading.Lock()
        self._cancelled=threading.Event()
        self.source_worker_finished=threading.Event()
        self.finished=False

    def current(self):
        p=self.parent;h=p.host
        # Short in-process veto; no Host lock, disk, socket read or provider.
        return (not self.retired.is_set() and not self.link._cancel.is_set()
                and self.link._visual_ticket is self and self.link._peer is self.peer
                and time.monotonic()<self.deadline and h.dsh is self.link
                and not h._closing and not h._dsh_paused and not p.turn.revoked
                and h._local_reply is p.turn and p.turn.send_admitted is True
                and h._dsh_task is p.task and h.assistant is p.owner[0]
                and h._visual_selection is p.selection)

    def for_host(self,h,task):
        return self.current() and self.parent.host is h and self.parent.task is task

    def bind_attempt(self,attempt):
        with self._lock:
            if (not self.current() or self.attempt is not None
                    or attempt.task is not self.parent.task or attempt.app is not self.parent.owner[0]
                    or attempt.selection is not self.parent.selection):
                return False
            self.attempt=attempt
            return True

    def bind_scope(self,attempt,scope):
        with self._lock:
            if (not self.current() or self.attempt is not attempt or self.scope is not None
                    or attempt.scope is not scope or scope.used is not True or scope.mode!="input"):
                return False
            self.scope=scope
            return True

    def scope_current(self):
        a,s=self.attempt,self.scope
        lane=self.parent.host._pet_preview
        if (not self.current() or self.source_worker_finished.is_set()
                or a is None or s is None or lane.attempt is not a or lane._platform is not s.provider
                or a.stop.is_set() or s.stop.is_set() or a.scope is not s or s.used is not True
                or s.mode!="input" or s.phase not in ("accepted","step","observation")
                or time.monotonic()>=min(s.active_until,s.page_until)):
            return False
        if self.proof is not None:
            view=s.linked_source_view(self.parent.owner[0],self.parent.task)
            if view is None or view.phase!="claimed" or view.claim is not self.claim:
                return False
        return self.current()

    def publish_ready(self,attempt,scope,screen,frame):
        with self._lock:
            view=scope.linked_source_view(self.parent.owner[0],self.parent.task,screen=screen)
            if (not self.scope_current() or self.attempt is not attempt or self.scope is not scope
                    or self.proof is not None or view is None or view.phase!="claimed"
                    or screen.frame is not frame or not frame.png):
                return False
            self.claim=view.claim
            self.proof=secrets.token_hex(16)
            return True

    def fields(self):
        p=self.parent
        return dict(taskId=p.task.task_id,revision=p.task.revision,requestId=p.turn.id,
                    sessionId=self.session,epoch=self.nonce)

    def _validate(self,frame,extra):
        common=self.fields()
        return (type(frame) is dict and set(frame)==set(common)|{"kind"}|extra
                and type(frame.get("revision")) is int
                and all(frame.get(k)==v for k,v in common.items()) and self.current())

    def send(self,kind,**extra):
        from .official_desktop_link import _json
        with self._send_lock:
            if not self.current():return False
            self.peer.sendall(_json(dict(kind=kind,**self.fields(),**extra))+b"\n")
            return True

    def receive(self,frame):
        """Only called by the original authenticated ask loop. No public RPC."""
        kind=frame.get("kind")
        if kind=="visual-status":
            if not self._validate(frame,set()):raise ValueError("Wrong visual pair")
            with self._lock:
                proof=(self.proof if self.scope_current() and self.request is None else None)
            if not self.send("visual-status",ready=proof is not None,proof=proof):
                raise RuntimeError("Visual scope retired")
            return
        if kind=="visual-click":
            if not self._validate(frame,{"proof","callId","decision"}):raise ValueError("Wrong visual request")
            with self._lock:
                if (not self.scope_current() or self.proof is None or self.request is not None
                        or type(frame["proof"]) is not str or not secrets.compare_digest(self.proof,frame["proof"])
                        or type(frame["callId"]) is not str or re.fullmatch(r"[a-f0-9]{24}",frame["callId"]) is None
                        or type(frame["decision"]) is not str or not 0<len(frame["decision"])<=4096):
                    raise PermissionError("Visual request has no current one-use scope")
                self.request=VisualRequest(frame["callId"],frame["decision"])
                self._received.set()
            return
        if kind=="visual-cancel":
            if not self._validate(frame,{"callId"}):raise ValueError("Wrong visual cancellation")
            with self._lock:
                if self.request is None or frame["callId"]!=self.request.call_id or self.finished:
                    raise ValueError("Unknown visual request")
                self._cancelled.set()
            return
        raise ValueError("Unrecognized visual frame")

    def wait_request(self,active):
        while self.scope_current() and active():
            if self._received.wait(.05):
                return self.request if self.scope_current() and active() else None
        return None

    def request_current(self,request):
        return (self.scope_current() and self.request is request and not self._cancelled.is_set()
                and not self.finished)

    def finish(self,request,status,readback,source_closed):
        # Known terminal from the original source context only. No goal success
        # or second tool slot, even on normal driver return and fresh frame.
        with self._lock:
            if (self.finished or self.request is not request or request is None
                    or status not in ("unverified","input_outcome_unknown","stopped","stale_review","pending_previous_input","interrupted")
                    or type(readback) is not bool or type(source_closed) is not bool):return False
            self.finished=True
        return self.send("visual-result",callId=request.call_id,outcome=status,
                         readbackAvailable=readback,sourceClosed=source_closed,goalVerified=False)

    def note_source_finished(self,attempt,scope):
        # Local worker completion, not evidence of physical release.
        if self.attempt is attempt and self.scope is scope:
            self.source_worker_finished.set()

    def close(self):
        self.retired.set();self._cancelled.set();self._received.set()
