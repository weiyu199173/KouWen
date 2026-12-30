"""Shared typed App→native control. No network, credentials, or task scheduler."""
from __future__ import annotations
import asyncio,json,logging
MAX_CONTROL=1024*1024
_MODES=frozenset(('dry-run','guide','background','drive'))
_EVENTS=frozenset(('consent_request','direct_consent_request','confirmation_request','ready','frame','guide_target','notice','task','say','label','result','error','stopped','first_decision','first_provider','portal_diagnostic'))
def _utterance(value):
    if not isinstance(value,str) or not value or len(value)>128:raise ValueError('invalid utterance id')
    return value
def _task(value):
    if type(value) is int and value>0:value=str(value)
    if not isinstance(value,str) or not value.isascii() or not value.isdecimal() or value[0]=='0':raise ValueError('invalid native task id')
    return value
def input_control(kind,data):
    if not isinstance(data,dict):raise ValueError('invalid typed event data')
    if kind=='kouwen.first.v1':
        if type(data.get("v")) is int and data["v"]==2:
            from .multi_target_wire import valid_request_wire
        else:
            from .first_decision_ipc import valid_request_wire
        if not valid_request_wire(data):raise ValueError('invalid first decision control')
        event={'type':'first_decision','request':data}
    elif kind=='kouwen.first.provider.v1':
        from .keyless_provider_wire import valid_from_host
        if not valid_from_host(data):raise ValueError('invalid paired first provider control')
        event={'type':'first_provider','data':data}
    elif kind=='kouwen.capture.hint':
        if (set(data)!={'generation','ordinal','active'} or
                any(type(data[k]) is not int or not 0<data[k]<2**64 for k in ('generation','ordinal'))
                or type(data['active']) is not bool):raise ValueError('invalid capture hint')
        event={'type':'capture_hint',**data}
    elif kind=='input.text.append':
        event={'type':'text','text':data.get('text')}
    elif kind in ('kouwen.speech.start','kouwen.speech.end'):
        event={'type':'speech_start' if kind.endswith('.start') else 'speech_end','id':_utterance(data.get('id'))}
    elif kind=='kouwen.speech.transcript':
        revision,final=data.get('revision'),data.get('final')
        if type(revision) is not int or not 0<=revision<2**64 or type(final) is not bool:raise ValueError('invalid transcript revision')
        event={'type':'transcript','id':_utterance(data.get('id')),'revision':revision,'text':data.get('text'),'final':final,'correction_of':_task(data['correction_of']) if final and data.get('correction_of') is not None else None}
    elif kind=='kouwen.speech.cancel':
        scope,uid=data.get('scope'),data.get('id')
        if scope not in ('speech','playback','task'):raise ValueError('invalid cancellation scope')
        event={'type':'cancel','id':None if uid is None else (_task(uid) if scope=='task' else _utterance(uid)),'scope':scope}
    else:raise ValueError('unsupported upstream owner event')
    if 'text' in event and not isinstance(event['text'],str):raise ValueError('invalid request text')
    return {'kind':'input','event':event}
def _target_signature(value):
    return type(value) is str and len(value)==64 and all(c in "0123456789abcdef" for c in value)
def _direct_review(value):
    from .direct_first_provider import DirectFirstReceiver
    r=DirectFirstReceiver()
    if (type(value) is not dict or set(value) not in ({"receiver","scope_revision","screen","input"},
                                                    {"receiver","scope_revision","screen","input","target_signature"},
                                                    {"receiver","scope_revision","screen","input","target_signature","c2_focus"},
                                                    {"receiver","scope_revision","screen","input","target_signature","action_profile"})):return False
    if "c2_focus" in value and (value["c2_focus"] is not True
            or value["screen"]!="selected-display" or value["input"]!="selected-display"
            or not _target_signature(value["target_signature"])):return False
    from .native_key_nav import C3_KEY_NAV_PROFILE
    if "action_profile" in value and (type(value["action_profile"]) is not str or value["action_profile"] not in ("c3-goal-v1",C3_KEY_NAV_PROFILE)
            or value["screen"]!="selected-display" or value["input"]!="selected-display"
            or not _target_signature(value["target_signature"])):return False
    actual=value["receiver"]
    return (type(actual) is dict and set(actual)=={"provider","provider_name","endpoint","configuration","owner_generation"}
        and actual["provider"]==r.provider and actual["provider_name"]==r.provider_name
        and actual["endpoint"]==r.endpoint and actual["configuration"]==r.configuration
        and type(actual["owner_generation"]) is int and 0<actual["owner_generation"]<2**63
        and type(value["scope_revision"]) is int and 0<value["scope_revision"]<2**63
        and (value["screen"]=="none" and value["input"]=="none" and value.get("target_signature") is None
             or value["screen"]=="selected-display" and value["input"] in ("none","selected-display")
                and (value.get("target_signature") is None or _target_signature(value["target_signature"]))))
def _direct_evidence(value,review,display):
    return (type(value) is dict and set(value)=={"review","session","display","source","target_signature"}
        and _direct_review(value["review"]) and value["review"]==review
        and type(value["session"]) is str and 0<len(value["session"])<=128
        and not any(ord(c)<32 or ord(c)==127 for c in value["session"])
        and value["target_signature"]==review["target_signature"]
        and (review["screen"]=="none" and value["display"] is None and display is None and value["source"]=="none"
                and value["target_signature"] is None
             or review["screen"]=="selected-display" and type(value["display"]) is int and 0<value["display"]<2**32
                and (value["source"]=="x11" and display==value["display"] and _target_signature(value["target_signature"])
                     or value["source"]=="wayland" and display is None and value["target_signature"] is None)))
def open_control(*,brain_url,mode,drive_selected=False,display=None,private=None,direct_review=None):
    if not isinstance(brain_url,str) or not brain_url:raise ValueError('existing owner brain required')
    if mode not in _MODES:raise ValueError('unknown mode')
    if type(drive_selected) is not bool or (mode=='drive' and not drive_selected):raise ValueError('Drive requires actual GUI selection')
    if private is not None and not isinstance(private,str):raise ValueError('invalid selected app')
    if mode=='background' and not private:raise ValueError('background requires one selected app')
    if display is not None and (type(display) is not int or not 0<display<2**32):raise ValueError('invalid display')
    selection={'brain_url':brain_url,'mode':mode,'display':display,'private':private,'drive_selected':drive_selected}
    if direct_review is not None:
        if (not _direct_review(direct_review) or private is not None
                or mode!=("dry-run" if direct_review["screen"]=="none" else
                          "drive" if direct_review["input"]=="selected-display" else "guide")
                or direct_review["screen"]=="none" and (display is not None or drive_selected)
                or (display is None)!=(direct_review.get("target_signature") is None)):
            raise ValueError("actual reviewed direct receiver/range and selected display witness required")
        selection["direct_review"]=json.loads(json.dumps({**direct_review,"target_signature":direct_review.get("target_signature")},allow_nan=False))
    return {'kind':'open','selection':selection}
def encode_control(control):
    raw=json.dumps(control,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf-8')
    if len(raw)>MAX_CONTROL:raise ValueError('native control envelope too large')
    return raw+b'\n'
class NativePipeOwner:
    """One parent-owned pair of inherited streams, one computer-owner generation.

    send means local pipe submission only. Task success comes from native
    TaskUpdated/command results, not from writing this pipe. EOF is not proof
    of successful release. App keeps its existing normal DSH/microphone paths.
    """
    def __init__(self,reader,writer,*,on_event=lambda event:None):
        self.reader,self.writer,self.on_event=reader,writer,on_event
        self.opened=False;self.ready=False;self.closed=True;self.stopping=False
        self.pending_consent=None;self.pending_confirmations=set()
        self._direct_review=None;self._direct_display=None;self._direct_pending=None;self._direct_approved=None
        self.stopped_observed=False;self._poll_lock=asyncio.Lock()
        self._portal_diagnostic=None
        self.first_reply_wire_rejected=0 # numeric local wire boundary only
    async def _write(self,control):
        # One owner event loop: a whole line is written before yielding, with
        # no task scheduler. Stop can write while another drain is waiting.
        raw=encode_control(control)
        try:self.writer.write(raw);await self.writer.drain()
        except Exception:
            self._disconnected()
            self.writer.close()
            raise
    def _disconnected(self):
        self.ready=False;self.closed=True;self._portal_diagnostic=None
        self.pending_consent=None;self.pending_confirmations.clear();self._direct_pending=None;self._direct_approved=None
    async def start(self,**selection):
        if self.opened:raise RuntimeError('owner pipe generation already used')
        control=open_control(**selection)
        self._direct_review=control["selection"].get("direct_review");self._direct_display=control["selection"]["display"]
        self.opened=True;self.closed=False
        await self._write(control)
    async def send(self,kind,data):
        if not self.ready or self.closed or self.stopping:raise RuntimeError('native owner not ready')
        await self._write(input_control(kind,data))
    async def consent_reply(self,request_id,accepted):
        if self._direct_review is not None or self.closed or self.stopping or type(accepted) is not bool or type(request_id) is not int or request_id!=self.pending_consent:return False
        await self._write({'kind':'consent','id':request_id,'accepted':accepted});self.pending_consent=None;return True
    async def direct_consent_reply(self,request_id,evidence,accepted,*,current):
        # A positive answer must consume this exact actual native/brain
        # evidence and the private reviewed activation's current witness.
        # A legacy naked consent response cannot authorize direct mode.
        p=self._direct_pending
        if (self.closed or self.stopping or p is None or type(request_id) is not int or request_id!=p[0]
                or type(accepted) is not bool or not _direct_evidence(evidence,self._direct_review,self._direct_display)
                or evidence!=p[1] or not callable(current)):return False
        try:
            if accepted and current() is not True:return False
        except Exception:return False
        self._direct_pending=None
        # Reserve the exact typed receipt before yielding to drain; Ready
        # may race that drain but cannot precede the native receipt itself.
        self._direct_approved=p[1] if accepted else None
        await self._write({"kind":"direct_consent","id":request_id,"accepted":accepted,"evidence":p[1]})
        return not self.closed and not self.stopping
    @property
    def direct_evidence(self):
        # Read-only copy of the actual selected native target after Ready
        # matched the same authenticated child and accepted typed Gate.
        e=self._direct_approved
        return json.loads(json.dumps(e)) if e is not None and self.ready and not self.closed and not self.stopping else None
    @property
    def portal_diagnostic(self):
        """Read-only latest nonsecret timing report; never visual authority."""
        if not self.ready or self.closed or self.stopping or self._portal_diagnostic is None:return None
        return json.loads(json.dumps(self._portal_diagnostic))
    async def confirmation_reply(self,request_id,approved):
        if not self.ready or self.closed or self.stopping or type(approved) is not bool or not isinstance(request_id,str) or request_id not in self.pending_confirmations:return False
        await self._write({'kind':'input','event':{'type':'confirmation','id':request_id,'approved':approved}})
        self.pending_confirmations.discard(request_id);return True
    async def begin_stop(self):
        if not self.opened or self.closed or self.stopping:return False
        self.ready=False;self.stopping=True;self._portal_diagnostic=None;self.pending_consent=None;self.pending_confirmations.clear();self._direct_pending=None;self._direct_approved=None
        await self._write({'kind':'stop'});return True
    async def poll(self):
        async with self._poll_lock:
            try:raw=await self.reader.readline()
            except Exception:
                self._disconnected();self.writer.close();raise
            if not raw:self._disconnected();return False
            try:
                if not self.opened:raise ValueError('native event before open')
                if len(raw)>MAX_CONTROL+1 or not raw.endswith(b'\n'):raise ValueError('invalid native event frame')
                event=json.loads(raw)
                if not isinstance(event,dict) or event.get('type') not in _EVENTS:raise ValueError('invalid native event')
                kind=event['type']
                if kind=='portal_diagnostic':
                    from .first_decision_ipc import strict_pairs
                    from .portal_report import validate_portal_report
                    event=json.loads(raw,object_pairs_hook=strict_pairs)
                    if set(event)!={'type','data'}:raise ValueError('invalid local Portal report envelope')
                    if not self.ready or self.stopping:return None
                    e=self.direct_evidence
                    if self._direct_review is not None and (e is None or e["source"]!="wayland"):
                        raise ValueError("Portal report does not belong to the actual selected owner")
                    self._portal_diagnostic=validate_portal_report(event["data"])
                    return None  # local QA only; never UI/first-model event
                if kind=='first_decision':
                    from .first_decision_ipc import strict_pairs
                    try:
                        event=json.loads(raw,object_pairs_hook=strict_pairs)
                        data=event.get('data')
                        if type(data) is dict and type(data.get("v")) is int and data["v"]==2:
                            from .multi_target_wire import valid_reply_wire
                        else:
                            from .first_decision_ipc import valid_reply_wire
                        if set(event)!={'type','data'} or not valid_reply_wire(data):
                            raise ValueError('invalid first decision owner receipt')
                    except Exception:
                        self.first_reply_wire_rejected+=1
                        raise # same original whole-channel fail-closed behavior
                    if not self.ready or self.stopping:return None
                if kind=='first_provider':
                    from .first_decision_ipc import strict_pairs
                    from .keyless_provider_wire import valid_from_brain
                    event=json.loads(raw,object_pairs_hook=strict_pairs)
                    if set(event)!={'type','data'} or not valid_from_brain(event['data']):
                        raise ValueError('invalid paired first provider request')
                    if not self.ready or self.stopping:return None
                if kind=='ready':
                    if self.stopping:return None # older ready must not reopen after user stop
                    if self.ready or not isinstance(event.get('session'),str) or not event['session']:raise ValueError('invalid ready event')
                    if self._direct_review is not None and (self._direct_approved is None or event["session"]!=self._direct_approved["session"]):
                        raise ValueError("direct typed recipient/target review not confirmed")
                    self.ready=True;self.pending_consent=None
                elif kind=='consent_request' and not self.stopping:
                    if self._direct_review is not None or type(event.get('id')) is not int:raise ValueError('invalid consent event')
                    self.pending_consent=event['id']
                elif kind=='direct_consent_request' and not self.stopping:
                    from .first_decision_ipc import strict_pairs
                    event=json.loads(raw,object_pairs_hook=strict_pairs)
                    if (self._direct_review is None or self._direct_pending is not None or self._direct_approved is not None
                            or self.ready or set(event)!={"type","id","evidence"} or type(event["id"]) is not int
                            or not 0<event["id"]<2**64 or not _direct_evidence(event["evidence"],self._direct_review,self._direct_display)):
                        raise ValueError("invalid direct recipient/target review")
                    self._direct_pending=(event["id"],json.loads(json.dumps(event["evidence"])))
                elif kind=='confirmation_request' and not self.stopping:
                    if not isinstance(event.get('id'),str) or not event['id']:raise ValueError('invalid confirmation event')
                    self.pending_confirmations.add(event['id'])
                elif kind=='stopped':
                    self.stopped_observed=True;self._disconnected()
                if self.stopping and kind in ('consent_request','direct_consent_request','confirmation_request','guide_target'):return None
                if kind=='guide_target' and not self.ready:return None
            except Exception:
                self._disconnected();self.writer.close();raise
            try:self.on_event(event)
            except Exception:logging.getLogger(__name__).warning('native event presentation callback failed')
            return event
    async def consume_closed_c3_stop_receipt(self):
        """Read only the terminal exact event from the original retired pipe.
        Caller verifies the actual child has exited. No new authority, no
        re-opening a task, no callback to the old Host or raw log retention.
        """
        try:
            if self.stopped_observed:return True
            from .native_key_nav import C3_KEY_NAV_PROFILE
            if not self.opened or not self.closed or type(self._direct_review) is not dict or self._direct_review.get("action_profile") not in ("c3-goal-v1",C3_KEY_NAV_PROFILE):return False
            from .first_decision_ipc import strict_pairs
            async with self._poll_lock:
                for _ in range(64):
                    raw=await asyncio.wait_for(self.reader.readline(),.15)
                    if not raw:return False
                    if len(raw)>MAX_CONTROL+1 or not raw.endswith(b"\n"):return False
                    try:event=json.loads(raw,object_pairs_hook=strict_pairs)
                    except (ValueError,UnicodeError):continue
                    if type(event) is dict and set(event)=={"type"} and event["type"]=="stopped":
                        self.stopped_observed=True
                        return True
        except asyncio.CancelledError:raise
        except Exception:return False
        return False

    async def close(self):
        # Ask native Stop first. EOF also stops the native owner if the control
        # could not be delivered. Do not manufacture a stopped/released event.
        try:await self.begin_stop()
        finally:
            self.writer.close()
            try:await self.writer.wait_closed()
            finally:self._disconnected()

