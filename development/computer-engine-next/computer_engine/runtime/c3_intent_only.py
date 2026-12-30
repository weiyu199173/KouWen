"""Image-less C3 semantic decision on the SAME pinned direct provider.

An intent has no coordinate, action proposal, claim, frame lease or execution
method. Only the original Host can choose an eligible sealed final; scope
selection, physical retirement and subsequent fresh visual planning remain
its independent responsibilities. Never substitute after ambiguous POST.
"""
from __future__ import annotations
from dataclasses import dataclass,field
import asyncio,json,math,time
from freefall.types import Message
from freefall.providers.base import StreamTiming
from .direct_first_provider import DirectFirstDeepSeekProvider, NAME
from .multi_target_route import TargetSet
from .unified_route import (NATURAL_UTTERANCE, MAX_HEADER_BYTES, MAX_BODY_BYTES,
    MAX_GOAL_BYTES, _pairs, _nonfinite, _line, _body_ok)

CONTRACT=("现在没有可信当前画面，这不是用户撤销授权；本轮只理解完整用户意图，不得猜测或输出任何坐标和动作。"
    + NATURAL_UTTERANCE +
    "首行一个完整JSON对象，版本2。A: {\"v\":2,\"route\":\"A\",\"disposition\":\"ready\"} 后换行自然语言回答；"
    "不明确时 clarify。仅有 t1 原目标时可选 pause/end 表示暂停或结束该目标；不能说实际已执行。"
    "C: {\"v\":2,\"route\":\"C\",\"target\":\"已提供别名\",\"relation\":\"new|continue|revise\",\"goal\":\"完整目标\"} 后结束。"
    "只选表内关系，新指令替代旧目标时 new；继续/修改已有目标时 t1。"
    "即使暂时无画面，也保留清楚的电脑操作目标；不要求再次授权或再次说同一句。"
    "不称已经操作，不返回 proposal、命令、坐标或其它字段，不猜当前画面；上下文不是权限。历史同一对话中的用户话语、已确认回答和目标状态用于理解本轮指代、承接和省略；已有明确回答时不要无谓追问。不可复活旧动作；普通A只回答。")

@dataclass(frozen=True,slots=True,repr=False)
class IntentOnlyDecision:
    envelope:TargetSet=field(repr=False)
    route:str
    disposition:str|None=None
    answer:str|None=field(default=None,repr=False)
    alias:str|None=None
    relation:str|None=None
    goal:str|None=field(default=None,repr=False)


def _valid_envelope(e):
    return (type(e) is TargetSet and e.request.frame_identity is None
            and e.request.provider_name==NAME and e.request.source in ("voice","text")
            and len(e.targets)<=2
            and all((t.alias=="new" and t.allowed==frozenset({("C","new")}))
                 or (t.alias=="t1" and t.allowed<=frozenset({("C","continue"),("C","revise")}))
                for t in e.targets))


def parse_intent(envelope, raw):
    """Strictly parse one text-only terminal; not a native Decision/claim."""
    try:
        if not _valid_envelope(envelope) or type(raw) is not str:return None
        line,sep,body=raw.partition("\n");line=line.removesuffix("\r")
        if (not line.startswith("{") or not line.endswith("}")
                or len(line.encode())>MAX_HEADER_BYTES):return None
        o=json.loads(line,object_pairs_hook=_pairs,parse_constant=_nonfinite)
        if type(o) is not dict or type(o.get("v")) is not int or o["v"]!=2:return None
        if o.get("route")=="A":
            if set(o)!={"v","route","disposition"} or o["disposition"] not in ("ready","clarify","pause","end"):
                return None
            if o["disposition"] in ("pause","end") and envelope.target("t1") is None:return None
            if not sep or not body.strip() or len(body.encode())>MAX_BODY_BYTES or not _body_ok(body):return None
            return IntentOnlyDecision(envelope,"A",disposition=o["disposition"],answer=body)
        if o.get("route")!="C" or set(o)!={"v","route","target","relation","goal"} or body.strip():return None
        target=envelope.target(o["target"]) if type(o["target"]) is str else None
        if (target is None or type(o["relation"]) is not str or ("C",o["relation"]) not in target.allowed
                or not _line(o["goal"],MAX_GOAL_BYTES)):return None
        return IntentOnlyDecision(envelope,"C",alias=target.alias,relation=o["relation"],goal=o["goal"])
    except (TypeError,ValueError,UnicodeError,KeyError):return None


class IntentOnlyAttempt:
    """One exact full stream. No repeat on incomplete or ambiguous output."""
    def __init__(self,envelope,provider,*,current,max_tokens,now_ns=time.monotonic_ns,historical_context=""):
        if (not _valid_envelope(envelope) or type(provider) is not DirectFirstDeepSeekProvider
                or provider.name!=NAME or provider.strict_action_stream is not True
                or not callable(current) or not callable(now_ns) or type(max_tokens) is not int
                or not 1<=max_tokens<=16384 or provider._direct_effect or type(historical_context) is not str
                or len(historical_context.encode())>4096 or "\x00" in historical_context):
            raise ValueError("exact C3 text-intent receiver required")
        self.envelope,self.provider=envelope,provider
        self.current,self.now_ns,self.max_tokens=current,now_ns,max_tokens
        self.started=False;self.historical_context=historical_context
    def live(self):
        try:return self.current() is True and self.now_ns()<self.envelope.request.deadline_ns
        except Exception:return False
    async def run(self):
        if self.started or not self.live():return None
        self.started=True;provider=self.provider
        payload={"utterance":self.envelope.request.final_text,"authorized_context":self.envelope.model_context()}
        if self.historical_context:payload["historical_context"]=self.historical_context
        messages=[Message("system",CONTRACT),Message("user",json.dumps(payload,ensure_ascii=False,separators=(",",":"),allow_nan=False))]
        buf=[];size=0;timing=None;pending=None
        stream=provider.stream(messages,images=(),tools=(),max_tokens=self.max_tokens,full_completion=True)
        try:
            while self.live():
                pending=asyncio.create_task(anext(stream))
                while self.live():
                    done,_=await asyncio.wait((pending,),timeout=.025)
                    if done:break
                if not self.live():return None
                try:delta=pending.result()
                except StopAsyncIteration:
                    pending=None;t=provider.timing
                    marks=(t.request_start,t.headers_at,t.first_token_at,t.done_at)
                    if (timing is not t or type(t) is not StreamTiming or t.terminal_event is not True
                            or t.truncated is not False or t.cut_reason!="" or t.complete_body is not True
                            or t.full_completion_verified is not True
                            or not all(type(x) in (int,float) and math.isfinite(x) for x in marks)
                            or any(a>b for a,b in zip(marks,marks[1:])) or not self.live()):return None
                    return parse_intent(self.envelope,"".join(buf))
                pending=None
                if timing is None:timing=provider.timing
                if timing is not provider.timing or type(delta) is not str:return None
                size+=len(delta.encode())
                if size>MAX_HEADER_BYTES+MAX_BODY_BYTES+1:return None
                buf.append(delta)
        except asyncio.CancelledError:raise
        except Exception:return None
        finally:
            if pending is not None:
                pending.cancel();await asyncio.gather(pending,return_exceptions=True)
            await stream.aclose()
        return None
