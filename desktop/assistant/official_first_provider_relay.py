"""Exact original native first provider request -> paired OfficialOwnerAccess.

This never parses routes or creates a Brain. It relays actual verified model
deltas back to the sole original Brain FirstDecisionAttempt on the same
authenticated owner pipe. Current and admission come from Host's real turn
ledger and durable selected model scope, not a provider wire label.
"""
from __future__ import annotations
import asyncio,threading,json
from dataclasses import dataclass
from computer_engine.runtime import keyless_provider_wire as wire
from computer_engine.runtime.first_decision_ipc import digest
from computer_engine.runtime.first_decision import no_frame_first_prompt
from .official_owner_access import OfficialOwnerAccess

@dataclass(slots=True,repr=False)
class _Transfer:
    turn:object
    request:dict
    stop:threading.Event
    seq:int=0
    task:object=None

class OfficialFirstProviderRelay:
    def __init__(self,ingress,access):
        from .first_decision_host import HostFirstIngress
        if (type(ingress) is not HostFirstIngress or type(access) is not OfficialOwnerAccess
                or access.link is not ingress.gateway):raise ValueError("actual paired first provider required")
        self.ingress,self.access=ingress,access
        self.active=None;self.closed=False

    def _current(self,r):
        i=self.ingress;t=r.turn
        try:
            with i.host.lock:
                return (not self.closed and self.active is r and not r.stop.is_set()
                        and i.authoritative_reservation(t.header) is True and i._live(t)
                        and t.provider_started and t.reserved is not None and t.request_sent
                        and not t.accepted and t.header["want_frame"] is False
                        and wire.same_ticket(r.request,t.reserved)
                        and t.ticket.scope.model_receiver.configuration==r.request["configuration"])
        except Exception:return False

    def _admit(self,r):
        i=self.ingress;t=r.turn
        with i.host.lock:
            if not self._current(r) or t.provider_admitted:return False
            t.provider_admitted=True
            return True

    def _withdraw(self,r):
        r.stop.set()
        self.access.retire(r.request["request_id"],op="first")

    def on_event(self,generation,event):
        if type(event) is not dict or event.get("type")!="first_provider":return False
        i=self.ingress
        if generation!=i.generation or set(event)!={"type","data"} or not wire.valid_from_brain(event["data"]):return True
        v=dict(event["data"])
        with i.host.lock:
            t=i._turns.get(v["request_id"])
            if (t is None or t.reserved is None or not wire.same_ticket(v,t.reserved)
                    or v["header_hash"]!=digest(t.header)):return True
            if v["op"]=="withdraw":
                r=self.active
                if r is not None and r.turn is t:
                    r.stop.set()
                    try:i.loop.call_soon_threadsafe(self._withdraw,r)
                    except RuntimeError:pass
                return True
            if (self.closed or self.active is not None or t.provider_started or t.accepted
                    or not t.request_sent or t.header["want_frame"] is not False or t.reserved["frame_hash"] is not None
                    or i.authoritative_reservation(t.header) is not True
                    or v["max_tokens"]!=t.reserved["max_tokens"]
                    or v["configuration"]!=t.ticket.scope.model_receiver.configuration):
                return True
            expected={"utterance":t.ticket.binding.final_text}
            if t.ticket.selection.context:expected["authorized_context"]=t.ticket.selection.context
            if (v["system"]!=no_frame_first_prompt() or
                    v["text"]!=json.dumps(expected,ensure_ascii=False,separators=(",",":"),allow_nan=False)):
                return True
            # Spend exact original local transport request once. The actual
            # signed peer admission will consume provider_admitted separately.
            t.provider_started=True
            r=_Transfer(t,v,threading.Event());self.active=r
        try:i.loop.call_soon_threadsafe(self._start,r)
        except RuntimeError:self._withdraw(r)
        return True

    def _start(self,r):
        if not self._current(r):
            self._withdraw(r)
            with self.ingress.host.lock:
                if self.active is r:self.active=None
            return
        r.task=asyncio.create_task(self._serve(r))

    async def _send(self,r,op,**data):
        if not self._current(r):raise RuntimeError("paired first owner retired")
        r.seq+=1
        message=wire.envelope(r.turn.reserved,op,seq=r.seq,**data)
        if not wire.valid_from_host(message):raise ValueError("invalid paired first delta")
        await self.ingress.pipe.send(wire.EVENT,message)

    async def _serve(self,r):
        i=self.ingress;t=r.turn;v=r.request
        terminal=False
        # Blocking inherited OfficialOwnerAccess only in existing owner's
        # worker, never while Host lock is held or in the native event poller.
        def work():
            completed=False
            def deliver(op,**data):
                if not self._current(r):raise RuntimeError("retired paired first")
                f=asyncio.run_coroutine_threadsafe(self._send(r,op,**data),i.loop)
                try:f.result(timeout=max(.025,min(2.,(t.ticket.binding.deadline_ns-i._now())/1e9)))
                except Exception:f.cancel();raise
            stream=self.access.first_stream(t.header,configuration=v["configuration"],
                owner_provider_name=t.header["provider_name"],max_tokens=v["max_tokens"],
                system=v["system"],text=v["text"],current=lambda:self._current(r),admit=lambda:self._admit(r))
            try:
                for part in stream:
                    if part["kind"]=="delta" and not completed:deliver("delta",text=part["text"])
                    elif part=={"kind":"finish","reason":"stop"} and not completed:completed=True
                    else:raise RuntimeError("invalid paired first terminal")
                # Wait for actual signed Node terminal and transport
                # exhaustion. Do not send an invented model completion.
                if not completed or not self._current(r):raise RuntimeError("unknown paired first terminal")
                deliver("terminal",reason="stop")
                return True
            finally:stream.close()
        try:terminal=await asyncio.to_thread(work)
        except asyncio.CancelledError:
            self._withdraw(r);raise
        except Exception:
            if self._current(r):
                try:await self._send(r,"error",status="unknown" if t.provider_admitted else "not_admitted")
                except Exception:pass
        finally:
            if not terminal:self._withdraw(r)
            with i.host.lock:
                if self.active is r:self.active=None
    def close(self):
        self.closed=True
        if self.active is not None:self._withdraw(self.active)
