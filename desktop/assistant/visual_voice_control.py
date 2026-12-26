"""Same already-configured Root cognition during the exact active visual Task.

A truly complete current ASR receipt may ask the existing model whether the
user explicitly requests Stop. No keywords, second assistant, execution
proposal, or Session. Ordinary direct answers are held until this work
settles, without a second model call. All physical Stop remains original.
"""
from dataclasses import dataclass,field
from contextlib import closing
import secrets,sqlite3,hashlib
from . import delegation
from .root_intent import RootIntent,RootProposal
from .session import _append_recent_turn

@dataclass(frozen=True,slots=True,repr=False)
class VisualVoiceAnswer:
    owner:object
    work:object
    receipt:object
    intent:RootIntent
    proposal:RootProposal
    epoch:int
    stamp:str|None

def _order(receipt):
    return (receipt.generation,receipt.epoch,receipt.ordinal)

def _same_locked(host,owner,w,receipt):
    return ((owner._last_voice is None or _order(receipt)>owner._last_voice) and host._independent_root is owner and owner.work is w and w.kind=="visual"
        and w.status=="running" and host._local_reply is w.job.turn and owner.share_task
        and receipt is host._visual_voice_pending and receipt.current()
        and owner._work_current_locked(w))

def interpret_visual_voice(host,owner,w,receipt):
    """Only a same-current-task stop_candidate can touch the original Stop.
    Return True if exact Stop accepted, a held direct answer, or None. No
    other proposal creates work or alters a Task in this private lane.
    """
    with host.lock:
        if not _same_locked(host,owner,w,receipt):return None
        try:
            with delegation._db(owner.profile) as (db,_,__):
                epoch=db.execute("SELECT epoch FROM chat_epoch WHERE k=1").fetchone()[0]
                stamp=delegation._project_stamp(db,owner.project)
            if (epoch!=w.job.epoch or stamp!=w.job.stamp):return None
            if w.proposal.origin is not w.job.intent or w.proposal.kind!="visual" or w.proposal.goal!=w.task.goal:return None
            # Private local witness of the exact existing original visual
            # proposal. A new control recognition must not retire it or mint
            # a replacement execution. It never enters the model payload.
            visual_control=(w.job.intent.request_id,hashlib.sha256(w.job.intent.text.encode()).hexdigest(),
                hashlib.sha256(w.task.goal.encode()).hexdigest(),w.task.task_id,w.task.revision)
            intent=RootIntent(secrets.token_hex(12),receipt.text,task=w.task,task_state="active",
                share_task=True,visual=True,visual_control=visual_control)
        except (ValueError,TypeError,OSError,sqlite3.Error):return None
    def current():
        with host.lock:return _same_locked(host,owner,w,receipt)
    try:
        result=owner.model.run(intent,current)
        if (type(result) is not dict or set(result)!={"kind","status","text"}
                or result["kind"]!="root-model-text" or result["status"]!="completed"):return None
        proposal=intent.parse(result["text"])
        if type(proposal) is not RootProposal or proposal.origin is not intent:return None
    except Exception:return None
    with host.lock:
        if not _same_locked(host,owner,w,receipt):return None
        if proposal.kind=="stop_candidate":
            # The genuine current user utterance and selected current task
            # are authority. The model never supplies a task id or Stop key.
            if not receipt.claim():return None
            owner._last_voice=_order(receipt)
            return host._stop_local_reply_locked(w.job.turn.id) is True
        if proposal.kind in ("reply","clarify"):
            return VisualVoiceAnswer(owner,w,receipt,intent,proposal,epoch,stamp)
        # Amendments/additional work still wait for the original task's
        # normal settlement. Never apply them as a blind physical replay.
        return None

def publish_visual_voice_answer_locked(host,answer,receipt):
    """The same original model text, not a second call or effect receipt.
    Only when the exact previous visual task has settled and local idle.
    """
    if type(answer) is not VisualVoiceAnswer:return False
    owner=answer.owner
    if (host._independent_root is not owner or owner.work is not answer.work
            or host._local_reply is not None or owner.active is not None or answer.receipt is not receipt
            or answer.proposal.origin is not answer.intent or not owner._owner_current() or not receipt.current()
            or answer.work.status=="running" or answer.proposal.kind not in ("reply","clarify")
            or owner._last_voice is not None and _order(receipt)<=owner._last_voice):return False
    if not receipt.claim():return False
    owner._last_voice=_order(receipt)
    try:
        with closing(sqlite3.connect(owner.path.as_uri()+"?mode=rw",uri=True,timeout=0)) as db,db:
            db.execute("PRAGMA secure_delete=ON");db.execute("BEGIN IMMEDIATE")
            # The only accepted context advance is the exact same visual
            # work's own committed terminal fact. No other edit, Forget,
            # newer request or later database change may rebase this answer.
            appended=answer.work.terminal_dialogue_epoch
            epoch=answer.epoch+1 if (answer.work.job.epoch==answer.epoch and appended==answer.epoch+1) else answer.epoch
            if (not owner._owner_current() or db.execute("SELECT epoch FROM chat_epoch WHERE k=1").fetchone()!=(epoch,)
                    or delegation._project_stamp(db,owner.project)!=answer.stamp):return False
            _append_recent_turn(db,epoch,answer.intent.text,answer.proposal.message,retain_full=True)
            if not owner._owner_current():raise ValueError("owner replaced")
        host.phase="done";host.detail=answer.proposal.message
        host._reply_source="local_chat" if answer.proposal.kind=="reply" else "local_clarification"
        owner._last_reply=(answer.intent.request_id,answer.proposal.kind,answer.proposal.message,host._reply_source)
        return True
    except (ValueError,OSError,sqlite3.Error):return False
