"""Shared typed App→native control. No network, credentials, or task scheduler."""
from __future__ import annotations
import asyncio,json,logging
MAX_CONTROL=1024*1024
_MODES=frozenset(('dry-run','guide','background','drive'))
_EVENTS=frozenset(('consent_request','confirmation_request','ready','frame','guide_target','notice','task','say','label','result','error','stopped','first_decision','first_provider'))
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
def open_control(*,brain_url,mode,drive_selected=False,display=None,private=None):
    if not isinstance(brain_url,str) or not brain_url:raise ValueError('existing owner brain required')
    if mode not in _MODES:raise ValueError('unknown mode')
    if type(drive_selected) is not bool or (mode=='drive' and not drive_selected):raise ValueError('Drive requires actual GUI selection')
    if private is not None and not isinstance(private,str):raise ValueError('invalid selected app')
    if mode=='background' and not private:raise ValueError('background requires one selected app')
    if display is not None and (type(display) is not int or not 0<display<2**32):raise ValueError('invalid display')
    return {'kind':'open','selection':{'brain_url':brain_url,'mode':mode,'display':display,'private':private,'drive_selected':drive_selected}}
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
        self.stopped_observed=False;self._poll_lock=asyncio.Lock()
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
        self.ready=False;self.closed=True
        self.pending_consent=None;self.pending_confirmations.clear()
    async def start(self,**selection):
        if self.opened:raise RuntimeError('owner pipe generation already used')
        control=open_control(**selection)
        self.opened=True;self.closed=False
        await self._write(control)
    async def send(self,kind,data):
        if not self.ready or self.closed or self.stopping:raise RuntimeError('native owner not ready')
        await self._write(input_control(kind,data))
    async def consent_reply(self,request_id,accepted):
        if self.closed or self.stopping or type(accepted) is not bool or type(request_id) is not int or request_id!=self.pending_consent:return False
        await self._write({'kind':'consent','id':request_id,'accepted':accepted});self.pending_consent=None;return True
    async def confirmation_reply(self,request_id,approved):
        if not self.ready or self.closed or self.stopping or type(approved) is not bool or not isinstance(request_id,str) or request_id not in self.pending_confirmations:return False
        await self._write({'kind':'input','event':{'type':'confirmation','id':request_id,'approved':approved}})
        self.pending_confirmations.discard(request_id);return True
    async def begin_stop(self):
        if not self.opened or self.closed or self.stopping:return False
        self.ready=False;self.stopping=True;self.pending_consent=None;self.pending_confirmations.clear()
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
                if kind=='first_decision':
                    from .first_decision_ipc import strict_pairs,valid_reply_wire
                    event=json.loads(raw,object_pairs_hook=strict_pairs)
                    if set(event)!={'type','data'} or not valid_reply_wire(event['data']):
                        raise ValueError('invalid first decision owner receipt')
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
                    self.ready=True;self.pending_consent=None
                elif kind=='consent_request' and not self.stopping:
                    if type(event.get('id')) is not int:raise ValueError('invalid consent event')
                    self.pending_consent=event['id']
                elif kind=='confirmation_request' and not self.stopping:
                    if not isinstance(event.get('id'),str) or not event['id']:raise ValueError('invalid confirmation event')
                    self.pending_confirmations.add(event['id'])
                elif kind=='stopped':
                    self.stopped_observed=True;self._disconnected()
                if self.stopping and kind in ('consent_request','confirmation_request','guide_target'):return None
                if kind=='guide_target' and not self.ready:return None
            except Exception:
                self._disconnected();self.writer.close();raise
            try:self.on_event(event)
            except Exception:logging.getLogger(__name__).warning('native event presentation callback failed')
            return event
    async def close(self):
        # Ask native Stop first. EOF also stops the native owner if the control
        # could not be delivered. Do not manufacture a stopped/released event.
        try:await self.begin_stop()
        finally:
            self.writer.close()
            try:await self.writer.wait_closed()
            finally:self._disconnected()

