"""Explicit root-owned local memory, using the original M0 transaction.

A model proposal is not authority. The exact complete user utterance must
also express the operation and its literal target. No DSH Session, model
tool, archive, background memory search, or second database is created.
"""
from dataclasses import dataclass, field
import re
import sqlite3

from . import delegation
from .official_memory import ExistingMemoryAssistant, _body, _identity
from .root_intent import RootProposal
from .session import _memory_body_fits

KINDS=frozenset(("remember","recall","correct_memory","forget"))
_POLITE=r"(?:请(?:帮我)?|帮我|麻烦你)?\s*"
_NUMBER=re.compile(r"(?:第\s*)?([1-9][0-9]{0,8})\s*条(?:记忆)?")
_GENERIC=frozenset(("这个","这件事","刚才说的","上面的内容","之前的内容","以前的事",
                    "记忆","我的记忆","所有","全部","所有记忆","全部记忆","一切",
                    "all","all memory","everything","that","this"))
_QUESTION=frozenset(("了","吗","么","了吗","了么","了没","了没有","了没有呢","没","没有","什么","了什么"))
_RECENT=re.compile(r"(?:刚才|刚刚|最近)(?:核对的|找到的)?(?:那|这|一)?条(?:记忆)?")
_CHANGED="本轮记忆或档案已变更，请重新核对。没有自动重试。"
_UNKNOWN="本机记忆操作状态未确认，请重新查找核对；不会自动重试。"
_CLARIFY="请明确要保存、查找、修改或忘记的具体记忆；本轮没有更改记录。"


def _trim(s):
    return s.strip().rstrip("。！!.").strip()


def _specific(s):
    return (type(s) is str and s==s.strip() and 2<=len(s)<=100
            and s.casefold() not in _GENERIC and any(c.isalnum() for c in s)
            and not any(ord(c)<32 for c in s))


def _without_wrapper(s):
    s=_trim(s)
    s=re.sub(r"^(?:关于|记忆中(?:的)?)\s*","",s)
    return re.sub(r"(?:的)?(?:那|这)?条?记忆$","",s).strip()


@dataclass(frozen=True,slots=True,repr=False)
class _Action:
    op:str
    body:str|None=None
    query:str|None=None
    note_id:int|None=None
    recent:bool=False


def _target(raw,query,*,read=False):
    """Bind the model's literal selector to the expressly named user target."""
    raw=_trim(raw)
    if read:raw=raw.rstrip("？?").strip()
    number=_NUMBER.fullmatch(raw)
    if number:
        named=_NUMBER.fullmatch(query.strip()) if type(query) is str else None
        if query==raw or named and named[1]==number[1]:
            return dict(note_id=int(number[1]))
        return None
    if _RECENT.fullmatch(raw):
        return dict(recent=True) if query==raw or _RECENT.fullmatch(query) else None
    target=_without_wrapper(raw)
    if not _specific(query) or not _specific(target):return None
    if read:
        # A natural explicit recall ("你还记得我喜欢什么颜色吗")
        # may select a narrower literal search term, but not an unrelated
        # clause, a model paraphrase, or the complete database.
        if query not in target and query!=raw:return None
    elif query!=target and query!=raw:return None
    return dict(query=target if query==raw else query)


def _explicit(intent,proposal):
    """Small permission check, not a second conversational classifier.

    Use the existing M0 command semantics: explicit saves (including a
    trailing imperative), explicit lookup, and one precise edit/deletion.
    Unclear or interrogative writes are refused. The official model still
    supplies the semantic proposal; it cannot manufacture the user evidence.
    """
    s=intent.text.strip()
    if (type(proposal) is not RootProposal or proposal.origin is not intent
            or proposal.kind not in KINDS or not _memory_body_fits(s)
            or any(ord(c)<32 or ord(c)==127 for c in s)):return None
    k=proposal.kind
    if k=="remember":
        if not _body(proposal.fact):return None
        m=re.fullmatch(_POLITE+r"(?:记住|记下来|记下|记一下)([：:\s]*)(.+)",s)
        if not m:
            m=re.fullmatch(r"(.+?)[，,。；;]\s*"+_POLITE+r"(?:记住|记下来|记一下)[。！!]?",s)
            if m:
                body=m[1].strip()
                return _Action("remember",body=proposal.fact) if (
                    body not in _GENERIC and not any(c in body for c in "？?")
                    and proposal.fact in (body,_trim(body))) else None
            m=re.fullmatch(r"(?:please\s+)?remember(?: that)?\s+(.+)",s,re.I)
            if m and not any(c in m[1] for c in "?？") and not m[1].lower().startswith(("when ","how ","what ","to ")):
                return _Action("remember",body=proposal.fact) if proposal.fact in (m[1].strip(),_trim(m[1])) else None
            return None
        sep,body=m.groups();body=body.strip()
        explicit=":" in sep or "：" in sep
        if not explicit and (any(c in s for c in "？?") or _trim(body) in _QUESTION
                or body.rstrip("。！!").endswith(("了吗","了没有","吗","么","记得"))):
            return None
        if not body or body in _GENERIC or _trim(body) in _QUESTION:return None
        allowed=(body,) if explicit else (body,_trim(body))
        return _Action("remember",body=proposal.fact) if proposal.fact in allowed else None
    if type(proposal.query) is not str or not proposal.query:return None
    if k=="recall":
        m=re.fullmatch(r"(?:你)?(?:还)?记得(.+?)吗[？?]?",s)
        if m:raw=m[1]
        else:
            m=re.fullmatch(_POLITE+r"(?:查找并显示|查找|找出|查看|回忆)(?:一下)?\s*(.+)",s)
            if m and ("记忆" in m[1] or "记住" in m[1] or "以前保存" in m[1] or "之前保存" in m[1] or s.startswith("查找并显示")):
                raw=re.sub(r"^(?:我(?:的)?记忆(?:里|中)?|记忆(?:里|中)?|我(?:以前|之前)(?:保存|记住)的)\s*[：:]?\s*","",m[1])
                raw=raw.lstrip("：: ").strip()
            else:
                m=re.fullmatch(r"(?:do you (?:still )?remember|recall (?:my )?saved (?:memory|fact) about)\s+(.+?)[?]?",s,re.I)
                if not m:return None
                raw=m[1]
        target=_target(raw,proposal.query,read=True)
        if not target or target.get("recent"):return None
        return _Action("find",**target)
    # A question about deletion/correction cannot authorize a write.
    if any(c in s for c in "?？") or s.rstrip("。！!").endswith(("吗","么","行不行","好不好","可不可以")):
        return None
    if k=="correct_memory":
        if not _body(proposal.fact):return None
        m=re.fullmatch(_POLITE+r"(?:把|将)\s*(.+?)\s*(?:改成|改为|更正为|更新为|换成)\s*[：:]?\s*(.+)",s)
        if m:
            if "记忆" not in m[1] and not _RECENT.fullmatch(m[1]):return None
        else:
            m=re.fullmatch(r"(?:please\s+)?(?:correct|change|update) (?:my )?saved (?:memory|note) about (.+?) to[: ]+(.+)",s,re.I)
            if not m:return None
        if proposal.fact not in (m[2].strip(),_trim(m[2])):return None
        target=_target(m[1],proposal.query)
        return _Action("correct",body=proposal.fact,**target) if target else None
    if k=="forget":
        m=re.fullmatch(_POLITE+r"(?:忘记|忘掉|删除记忆(?:中(?:的)?)?|删除关于)\s*(.+)",s)
        if not m:
            m=re.fullmatch(r"(?:please\s+)?(?:forget|delete) (?:my )?saved (?:memory|note) about (.+)",s,re.I)
            if not m:return None
        target=_target(m[1],proposal.query)
        return _Action("forget",**target) if target else None
    return None


class _Retired(ValueError):pass


@dataclass(frozen=True,slots=True,repr=False)
class _View:
    note_id:int
    stamp:tuple
    body:str=field(repr=False)


@dataclass(frozen=True,slots=True,repr=False)
class _Outcome:
    message:str
    status:str="reply"
    view:_View|None=None


class RootMemory:
    """The original selected Assistant profile; only current-root local calls."""
    def __init__(self,owner):
        self.owner=owner
        self.view=None           # one current, disclosed note/CAS only; no snapshot archive
        self.display=None        # same currently published bubble, no new UI
        self.display_project=None

    def _gate(self,job,db,stage):
        o=self.owner;h=o.host;t=job.intent.task
        epoch=db.execute("SELECT epoch FROM chat_epoch WHERE k=1").fetchone()
        allowed=((job.epoch,),(job.epoch+1,)) if stage=="write_commit" else ((job.epoch,),)
        if (not o._owner_current() or o.active is not job or h._local_reply is not job.turn
                or job.turn.revoked or o._previous() is not job.previous
                or job.voice is not None and not job.voice.current()
                or epoch not in allowed or delegation._project_stamp(db,o.project)!=job.stamp):
            raise _Retired("root memory retired")
        if t is not None:
            if (not delegation.text_current_in(o.profile,db,t)
                    or job.intent.task_state=="completed" and not o._known_previous(t)):
                raise _Retired("selected local task retired")
        return True

    @staticmethod
    def _read_stamp(result):
        stamp=result.get("stamp")
        if (type(stamp) is not list or len(stamp)!=2 or type(stamp[0]) is not int or stamp[0]<0
                or type(stamp[1]) is not str or not re.fullmatch(r"[a-f0-9]{64}",stamp[1])):
            return None
        return stamp[0],bytes.fromhex(stamp[1])

    def finish_locked(self,job,proposal):
        """No lock release or service call between the original Host and M0.
        The same DB write lock fences root admission, note/metadata and epoch.
        """
        o=self.owner
        old=self.view;self.view=None
        action=_explicit(job.intent,proposal)
        if not action:return _Outcome(_CLARIFY,"clarify")
        if not o._current_locked(job):return _Outcome(_CHANGED,"error")
        if job.voice is not None and not job.voice.claim():
            return _Outcome("本次语音已变更，没有执行记忆操作。","error")
        write=action.op!="find"
        try:
            ident=_identity(o.path)
            if ident!=o.profile._opened_file_id:raise _Retired("profile replaced")
            app=ExistingMemoryAssistant(o.path,ident,_root_gate=lambda db,stage:self._gate(job,db,stage))
            if action.op=="remember":
                r=app.mutate("remember",body=action.body)
            elif action.op=="find":
                r=app.query(query=action.query,note_id=action.note_id,reveal=True)
                if not o._current_locked(job):raise _Retired("read retired")
                if r.get("status")=="missing":return _Outcome("没有找到匹配的已保存记忆。")
                stamp=self._read_stamp(r)
                matches=r.get("matches")
                if r.get("status")!="found" or stamp is None or stamp[0]!=job.epoch or type(matches) is not int or matches<=0:
                    return _Outcome("当前记忆无法核对；本轮未显示正文。","error")
                if matches!=1:return _Outcome("找到多条匹配记忆。请进一步明确要查哪条；没有显示正文。","clarify")
                fact=r.get("fact");ids=r.get("ids")
                if (type(fact) is not dict or type(ids) is not list or len(ids)!=1 or
                        fact.get("id")!=ids[0] or type(ids[0]) is not int or ids[0]<=0
                        or type(fact.get("text")) is not str or not _memory_body_fits(fact["text"])
                        or fact.get("source") not in (None,"explicit_local_save","explicit_local_correction")
                        or type(fact.get("truncated")) is not bool):
                    return _Outcome("当前记忆内容无法核对；未显示正文。","error")
                source={"explicit_local_save":"明确本机保存","explicit_local_correction":"明确本机更正",None:"来源未知"}[fact["source"]]
                data=re.sub(r"[\x00-\x08\x0b-\x1f\x7f\u202a-\u202e\u2066-\u2069]","�",fact["text"])
                message=f"第 {ids[0]} 条记忆（{source}，仅本机资料）：\n"+data
                if fact["truncated"]:message+="\n（内容超过当前本机传输容量，仅显示开头；原记忆未截断。）"
                view=_View(ids[0],stamp,message)
                self.view=view
                # This result deliberately NEVER enters recent/cloud context.
                return _Outcome(message,view=view)
            else:
                if action.note_id is not None or action.recent:
                    if (old is None or old.stamp[0]!=job.epoch
                            or action.note_id is not None and old.note_id!=action.note_id):
                        return _Outcome("请先在当前对话查找并核对要更正或忘记的那条记忆。","clarify")
                    note_id,stamp=old.note_id,old.stamp
                else:
                    found=app.query(query=action.query,reveal=False)
                    if found.get("status")=="missing":return _Outcome("没有找到匹配的记忆，未更改。","clarify")
                    stamp=self._read_stamp(found)
                    if found.get("status")!="found" or stamp is None or stamp[0]!=job.epoch:
                        return _Outcome("当前记忆无法核对，未更改。","error")
                    if found.get("matches")!=1:
                        return _Outcome("匹配多条记忆，请明确是哪条，未更改。","clarify")
                    ids=found.get("ids")
                    if type(ids) is not list or len(ids)!=1 or type(ids[0]) is not int or ids[0]<=0:
                        return _Outcome("当前记忆无法核对，未更改。","error")
                    note_id=ids[0]
                r=app.mutate(action.op,body=action.body,note_id=note_id,stamp=stamp)
            # Note writes legitimately advance the original dialogue epoch.
            # The committed M0 response is the authority, not model prose.
            if not o._owner_current():return _Outcome(_UNKNOWN,"error")
            status=r.get("status")
            if status=="stale":return _Outcome(_CHANGED,"clarify")
            if status=="unchanged":return _Outcome("原本机记忆已有相同内容，没有改动。")
            if status=="saved" and type(r.get("id")) is int and r["id"]>0:
                verb="更正" if action.op=="correct" else "保存"
                return _Outcome(f"已在原本机记忆库{verb}第 {r['id']} 条。")
            if status=="deleted" and action.op=="forget" and r.get("id")==note_id:
                return _Outcome(f"已忘记第 {note_id} 条本机记忆。此前官工作台会话历史不会自动删除。")
            if status=="missing":return _Outcome("原记忆已不存在，没有更改。","clarify")
            if status=="unknown":return _Outcome(_UNKNOWN,"error")
            return _Outcome("本机记忆未能完成，请核对具体内容。","clarify")
        except _Retired:return _Outcome(_CHANGED,"error")
        except (OSError,ValueError,sqlite3.Error,OverflowError):
            return _Outcome(_UNKNOWN if write else "无法核对当前本机记忆；未显示正文。","error")

    def publish_locked(self,job,result):
        if result.view is None:
            self.display=None
            return
        self.display=result.view
        self.display_project=job.stamp
        h=self.owner.host
        h._published_memory_source=(self.owner.profile,self.owner.path,result.message)

    def _valid_display(self,view):
        o=self.owner;h=o.host
        if (view is not self.display or h.phase!="done" or h.detail is not view.body
                or not o._owner_current()):return False
        try:
            with delegation._db(o.profile) as (db,_,__):
                return (db.execute("SELECT epoch FROM chat_epoch WHERE k=1").fetchone()==(view.stamp[0],)
                        and delegation._project_stamp(db,o.project)==self.display_project)
        except (OSError,ValueError,sqlite3.Error):return False

    def refresh_locked(self):
        view=self.display
        if view is None:return None
        if self._valid_display(view):return view
        self.display=None;self.view=None
        h=self.owner.host
        if h.detail is view.body:
            h.phase="error";h.detail="本机记忆已变更或暂无法核对，请重新查找。"
            h._reply_source=None
            h._published_memory_source=None
            self.owner._last_reply=None
        return None

    def guard_snapshot_locked(self,state,sampled):
        # Drop a stale read captured during the original unlocked snapshot.
        # Never replace a new, unrelated current reply or expose old facts.
        view=next((v for v in (sampled,self.display)
                   if v is not None and state.get("detail") is v.body),None)
        if view is not None and not self._valid_display(view):
            self.refresh_locked()
            state.update(phase="error",detail="本机记忆已变更或暂无法核对，请重新查找。",replySource=None)
            state.pop("independentRootReply",None)
