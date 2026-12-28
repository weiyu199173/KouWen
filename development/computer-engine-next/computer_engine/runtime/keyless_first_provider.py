"""Keyless first-only text provider on the original native owner Session.

No HTTP client, key, extra Brain, provider fallback, image or input.
The one provider request is relayed on the original authenticated owner
pipe and same official Desktop link; the original FirstDecisionAttempt
alone parses/claims A/D. This cannot mint the actual owner authority.
"""
from __future__ import annotations
import asyncio,json,time
from dataclasses import dataclass
from freefall.providers.openai_compatible import OpenAICompatibleProvider
from freefall.providers.base import ProviderError,StreamTiming
from . import keyless_provider_wire as wire
from .first_decision_ipc import OwnerReservation,valid_header,text_hash,hex64
from .first_decision import FirstDecisionAttempt

def _denied():return ProviderError("Unconfirmed paired official first model")

@dataclass(slots=True)
class _Pending:
    provider:object
    header:dict
    reserved:dict
    queue:asyncio.Queue
    seq:int=0
    total:int=0
    end:bool=False
    failed:bool=False

class BrainFirstProviderRelay:
    """Bound by trusted startup to the one existing ComputerSession."""
    def __init__(self,session):
        from .session import ComputerSession
        if not isinstance(session,ComputerSession) or session.owner is not True:raise ValueError("actual native owner required")
        self.session=session;self._pending=None;self.closed=False
    def _ticket(self,p):
        s=self.session;lane=s._first_ipc
        if (self.closed or s.owner is not True or s.closing or s.stopping
                or s._first_provider_relay is not self or lane is None):return None
        return lane.keyless_provider_ticket(p,p.header["request_id"])
    def _live(self,entry):
        try:
            t=self._ticket(entry.provider)
            return (self._pending is entry and not entry.failed and t is not None and
                    t[0]==entry.header and t[1]==entry.reserved)
        except Exception:return False
    def retire(self):
        self.closed=True
        if self._pending is not None:self._pending.failed=True
    def receive(self,value):
        if not wire.valid_from_host(value):return False
        e=self._pending
        if e is None or not wire.same_ticket(value,e.reserved):return False
        if not self._live(e) or e.end or value["seq"]!=e.seq+1:
            e.failed=True;return False
        if value["op"]=="delta":
            e.total+=len(value["text"].encode())
            if e.total>16384:e.failed=True;return False
        else:e.end=True
        e.seq=value["seq"]
        try:e.queue.put_nowait(dict(value))
        except asyncio.QueueFull:e.failed=True;return False
        return True

    async def stream(self,provider,system,text,max_tokens):
        ticket=self._ticket(provider)
        if (ticket is None or self._pending is not None or type(provider) is not OfficialPairedTextProvider
                or provider.relay is not self or not self.session.owner):raise _denied()
        h,reserved=ticket
        if (h!=provider.header or h["want_frame"] is not False or reserved["frame_hash"] is not None
                or reserved["max_tokens"]!=max_tokens):raise _denied()
        try:
            obj=json.loads(text)
            if (type(obj) is not dict or set(obj) not in ({"utterance"},{"utterance","authorized_context"})
                    or text_hash(obj["utterance"])!=h["text_hash"]
                    or text_hash(obj.get("authorized_context",""),4096)!=h["context_hash"]
                    or not h["context_allowed"] and obj.get("authorized_context","")):raise _denied()
        except Exception:raise _denied() from None
        e=_Pending(provider,h,reserved,asyncio.Queue(maxsize=64));self._pending=e
        request=wire.envelope(reserved,"request",configuration=provider.configuration,
                              max_tokens=max_tokens,system=system,text=text)
        terminal=False
        try:
            if not self._live(e) or not wire.valid_from_brain(request):raise _denied()
            await self.session.emit(wire.EVENT,**request)
            while self._live(e):
                try:value=await asyncio.wait_for(e.queue.get(),.025)
                except asyncio.TimeoutError:continue
                if not self._live(e):raise _denied()
                if value["op"]=="delta":yield value["text"]
                elif value["op"]=="terminal" and value["reason"]=="stop" and e.total>0 and e.queue.empty():
                    terminal=True;return
                else:raise _denied()
            raise _denied()
        finally:
            if self._pending is e:self._pending=None
            if not terminal and self.session.owner and not self.session.closing and not self.closed:
                # Local veto immediate. Best effort exact withdraw; never
                # close the other microphone or accepted DSH task.
                try:await self.session.emit(wire.EVENT,**wire.envelope(reserved,"withdraw"))
                except Exception:pass

class OfficialPairedTextProvider(OpenAICompatibleProvider):
    """One original owner reservation's transport adapter, not another model."""
    NAME="dsh-official:deepseek-flash"
    supports_images=False
    supports_audio_in=False
    strict_action_stream=True
    def __init__(self,relay,header,configuration):
        if (type(relay) is not BrainFirstProviderRelay or not valid_header(header)
                or header["want_frame"] is not False or header["provider_name"]!=self.NAME
                or not hex64(configuration)):raise ValueError("actual paired text reservation required")
        # The upstream constructor stores attributes/StreamTiming only.
        # No API key and no HTTP call or transport created. All HTTP methods
        # are unavailable below; the actual official Node provider owns it.
        super().__init__("deepseek-flash",None,"https://api.deepseek.com/anthropic",
                         vendor="dsh-official",think_off=True)
        if self.name!=self.NAME or not hasattr(self.timing,"full_completion_verified"):
            raise ValueError("prepared first completion contract required")
        self.relay,self.header,self.configuration=relay,dict(header),configuration
        self._used=False
    def headers(self):raise _denied()
    async def stream(self,messages,images=(),tools=(),max_tokens=1024,*,full_completion=False):
        if (self._used or full_completion is not True or images or tools or type(max_tokens) is not int
                or len(messages)!=2 or [m.role for m in messages]!=["system","user"]
                or any(type(m.content) is not str for m in messages)):raise _denied()
        self._used=True;self.timing=StreamTiming()
        t=self.timing
        source=self.relay.stream(self,messages[0].content,messages[1].content,max_tokens)
        complete=False
        try:
            async for delta in source:
                if type(delta) is not str or not delta:raise _denied()
                if t.first_token_at is None:
                    # Conservative local relay observation: real response
                    # headers necessarily precede the authenticated text
                    # delta. Do not present this as exact remote HTTP timing.
                    t.mark_headers();t.mark_token()
                yield delta
            if t.first_token_at is None:raise _denied()
            complete=True
        finally:
            await source.aclose();t.mark_done()
            if complete:
                t.terminal_event=True;t.complete_body=True;t.full_completion_verified=True
            else:t.cut_reason="unconfirmed_paired_stream"

def keyless_reservation(session,relay,header,*,configuration,max_tokens,context_allowed,
                        current,authority,finish,now_ns):
    """Trusted original owner prepare hook, never called by renderer/IPC alone.

    current(header,binding_or_none) and authority(binding) come from the
    actual original selected owner and live grant. An absent/false one
    produces no reservation. No provider permission is created here.
    """
    if (relay is not session._first_provider_relay or relay.session is not session
            or not callable(current) or not callable(authority) or not callable(finish) or not callable(now_ns)
            or type(max_tokens) is not int or not 1<=max_tokens<=16384 or type(context_allowed) is not bool
            or not valid_header(header) or header["want_frame"] is not False
            or current(dict(header),None) is not True):return None
    header=dict(header)
    try:provider=OfficialPairedTextProvider(relay,header,configuration)
    except Exception:return None
    def check(h,b):
        return (h==header and relay is session._first_provider_relay and not relay.closed and
                session.owner is True and current(h,b) is True)
    def owner_current(b,p,s,brain,space,cap,verbs):
        return p is provider and s is session and brain is None and cap==max_tokens and not verbs and check(dict(header),b)
    def make(b,context,stop,consume,on_route,on_text):
        return FirstDecisionAttempt(b,provider,session=session,verbs=frozenset(),
            reserve_once=consume,authority=authority,owner_current=owner_current,now_ns=now_ns,
            stop=stop,max_tokens=max_tokens,minimal_context=context,context_allowed=context_allowed,
            on_route=on_route,on_text=on_text)
    return OwnerReservation(provider,session,None,max_tokens,context_allowed,check,authority,make,finish)
