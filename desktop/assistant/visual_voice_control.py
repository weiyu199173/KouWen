"""Same already-configured Root cognition during the exact active visual Task.

A truly complete current ASR receipt may ask the existing model whether the
user explicitly requests Stop. No keywords, second assistant, execution
proposal, or Session. Ordinary direct answers are held until this work
settles, without a second model call. All physical Stop remains original.
"""
from dataclasses import dataclass,field
from contextlib import closing
import secrets,sqlite3,hashlib,threading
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

@dataclass(frozen=True,slots=True,repr=False)
class VisualVoiceReplacement:
    answer:VisualVoiceAnswer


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
        if owner._original_freefall():
            # The original multilingual stop-word recognizer is already
            # authoritative for the active original computer session.
            from freefall.audio.utterance import clean_transcript,is_stop
            if is_stop(clean_transcript(receipt.text)):
                if not receipt.claim():return None
                owner._last_voice=_order(receipt)
                return host._stop_local_reply_locked(w.job.turn.id) is True
            matches=getattr(owner.visual,"matches_original_instant",None)
            enqueue=getattr(owner.visual,"enqueue_original_voice",None)
            if (callable(matches) and callable(enqueue)
                    and matches(owner.profile,w.task,clean_transcript(receipt.text)) is True
                    and enqueue(owner.profile,w.task,receipt.text,(w.job.intent,w.proposal),claim=receipt.claim,
                        current=lambda:_same_locked(host,owner,w,receipt)) is True):
                owner._last_voice=_order(receipt)
                return True
        try:
            with delegation._db(owner.profile) as (db,_,__):
                epoch=db.execute("SELECT epoch FROM chat_epoch WHERE k=1").fetchone()[0]
                stamp=delegation._project_stamp(db,owner.project)
            if (epoch!=w.job.epoch or stamp!=w.job.stamp):return None
            if w.proposal.origin is not w.job.intent or w.proposal.kind!="visual" or (w.job.intent.text if getattr(w.task,"native_only",False) else w.proposal.goal)!=w.task.goal:return None
            # Private local witness of the exact existing original visual
            # proposal. A new control recognition must not retire it or mint
            # a replacement execution. It never enters the model payload.
            # A directly recognized actual original instant never needed
            # a Root model execution claim. Its original lease is already
            # independent of the Root cognition registry.
            visual_control=(None if w.proposal.original_direct is not None else
                (w.job.intent.request_id,hashlib.sha256(w.job.intent.text.encode()).hexdigest(),
                 hashlib.sha256(w.proposal.goal.encode()).hexdigest(),w.task.task_id,w.task.revision))
            app_launch=False
            try:app_launch=owner.visual.app_launch_available() is True
            except Exception:pass
            intent=RootIntent(secrets.token_hex(12),receipt.text,task=w.task,task_state="active",
                share_task=True,visual=True,visual_control=visual_control,voice_reply=True,
                app_launch_available=app_launch,observe_only_available=owner._observation_only_supported(),
                parallel_tasks=owner.parallel.snapshot() if owner.parallel.available() else (),
                official_projection=owner.parallel.official_projection_available())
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
        if proposal.kind=="independent":
            from .independent_root import _RootTurn
            from desktop.host import _LocalReply
            job=_RootTurn(intent,_LocalReply(id=intent.request_id),owner.profile,epoch,stamp,w.task,receipt,True)
            accepted=owner.parallel.start_during_visual(job,proposal,w,lambda:_same_locked(host,owner,w,receipt))
            if accepted:owner._last_voice=_order(receipt)
            else:owner._root_diagnostic="visual_parallel_not_admitted"
            # This was the original explicit new objective. A declined
            # admission never secretly retries in a new Session later.
            return accepted is True
        if proposal.kind=="visual":
            if owner._original_freefall():
                # Do not automatically interrupt/recreate an original
                # computer task for a new actual user utterance. Existing
                # Session.start owns the original queue; preserve the literal.
                enqueue=getattr(owner.visual,"enqueue_original_voice",None)
                if callable(enqueue) and enqueue(owner.profile,w.task,receipt.text,(w.job.intent,w.proposal),
                    claim=receipt.claim,current=lambda:_same_locked(host,owner,w,receipt)) is True:
                    owner._last_voice=_order(receipt)
                    return True
                return VisualVoiceReplacement(VisualVoiceAnswer(owner,w,receipt,intent,proposal,epoch,stamp))
            # The actual selected control proposal requests replacing the
            # active visual direction. Do not use whole-desktop Stop or
            # retire liveness early; the real native worker first cancels
            # old proposals and confirms task-specific unbind.
            interrupt=getattr(owner.visual,"interrupt_task",None)
            if not callable(interrupt) or interrupt(owner.profile,w.task) is not True:
                owner._root_diagnostic="visual_change_not_admitted";return False
            owner._root_diagnostic="visual_change_settling"
            return VisualVoiceReplacement(VisualVoiceAnswer(owner,w,receipt,intent,proposal,epoch,stamp))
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
        owner.parallel.advance_dialogue_epoch(epoch,epoch+1)
        host.phase="done";host.detail=answer.proposal.message
        host._reply_source="local_chat" if answer.proposal.kind=="reply" else "local_clarification"
        owner._last_reply=(answer.intent.request_id,answer.proposal.kind,answer.proposal.message,host._reply_source)
        return True
    except (ValueError,OSError,sqlite3.Error):return False


def publish_visual_voice_replacement_locked(host,replacement,receipt):
    """Reuse the actual completed current control proposal, never call a
    second model or restart an unknown previous physical action."""
    if type(replacement) is not VisualVoiceReplacement:return False
    a=replacement.answer;owner=a.owner;old=a.work;portal=delegation.is_original_portal_task(old.task)
    if (type(a) is not VisualVoiceAnswer or host._independent_root is not owner or owner.work is not old
            or host._local_reply is not None or owner.active is not None or a.receipt is not receipt
            or not (owner._portal_owner_current() if portal else owner._owner_current()) or not receipt.current()
            or a.proposal.origin is not a.intent or a.proposal.kind!="visual"
            or old.status=="running" or not old.released or old.revoked
            or not portal and (old.terminal_dialogue_epoch!=a.epoch+1 or not getattr(old.task,"native_only",False) and owner._previous() is not old.task)
            or owner._last_voice is not None and _order(receipt)<=owner._last_voice):return False
    try:
        if portal:
            recovery=None
        else:
            with delegation._db(owner.profile) as (db,_,__):
                if (db.execute("SELECT epoch FROM chat_epoch WHERE k=1").fetchone()!=(old.terminal_dialogue_epoch,)
                        or delegation._project_stamp(db,owner.project)!=a.stamp):return False
            fence=None if getattr(old.task,"native_only",False) else owner._physical_fence()
            yes,_,recovery=owner._visual_selection(fence)
            if yes is not True:return False
        from .independent_root import _RootTurn
        from desktop.host import _LocalReply
        job=_RootTurn(a.intent,_LocalReply(id=a.intent.request_id),owner.profile,a.epoch if portal else old.terminal_dialogue_epoch,
            a.stamp,None if portal else owner._previous() if getattr(old.task,"native_only",False) else old.task,receipt,True,visual_recovery=recovery,visual_replacement_of=old)
        owner.active=job;host._local_reply=job.turn;owner._stop_clarification_locked();owner._last_reply=None
        owner._last_root_input_id=job.turn.id;owner._spoken_work_facts.clear()
        work=owner._begin_work_locked(job,a.proposal)
        if work is None:
            owner._publish_blocked_locked(job,owner._blocked_message(job,a.proposal))
            owner.active=None;host._local_reply=None
            return False
        owner._last_voice=_order(receipt)
        threading.Thread(target=owner._perform_work,args=(work,),name="kw-root-visual-replacement",daemon=True).start()
        return True
    except (OSError,ValueError,sqlite3.Error):
        if "job" in locals() and owner.active is job:
            owner.active=None
            if host._local_reply is job.turn:host._local_reply=None
        return False
