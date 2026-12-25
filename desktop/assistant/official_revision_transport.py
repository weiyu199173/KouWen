"""Actual private Unix control side of the explicit isolated dual-final mode.

No filesystem-only task admission, no real Key/API, and no fallback to a
different transport. The original Host must own the single pairing and
commit its exact revision before asking. The actual OS peer is verified
with the existing companion process-group rule and one-use HMAC.
"""
from queue import Queue,Empty
from threading import Event,Lock,Thread
import hmac,socket,time
from .official_desktop_link import OfficialDesktopLink,_Lines,_json,_mac,_kept_dir,_ID
from .official_voice_revision_pair import RevisionSpeechPair,RevisionVoiceTicket


class RevisionSocketTransport:
    def __init__(self,pair,*,fixture_only):
        if (fixture_only is not True or type(pair) is not RevisionSpeechPair or not pair._approval.revision_fixture
                or pair._approval.real or not _kept_dir(pair.root)):
            raise ValueError('Explicit isolated owned dual-final pairing required')
        self.pair=pair;self.closed=Event();self.unknown=Event()
        self._lock=Lock();self._wire=Lock();self._listener=self._peer=None;self._tickets={};self._frames={}
        self._onset_receipt=Queue(1);self._reader=None;self._onset_sent=False;self._session_id=None
    def _current(self):
        return not self.closed.is_set() and self.pair._alive() and _kept_dir(self.pair.root)
    def _peer_current(self):
        return self._current() and self._peer is not None and OfficialDesktopLink._same_peer(self.pair,self._peer)
    def _close(self,unknown):
        with self._lock:
            if self.closed.is_set():return
            if unknown:self.unknown.set()
            self.closed.set();socks=(self._listener,self._peer);self._listener=self._peer=None
        for s in socks:
            if s is not None:
                try:s.shutdown(socket.SHUT_RDWR)
                except OSError:pass
                s.close()
        if unknown:self.pair.reset()
    def close(self):self._close(False)
    def _send(self,record,current):
        b=_json(record)+b'\n'
        with self._wire:
            if not 0<len(b)<=24576 or current() is not True or not self._peer_current():raise RuntimeError('Exact control scope retired')
            s=self._peer
            if s is None:raise RuntimeError('Exact control peer retired')
            s.sendall(b) # unknown writes never retry
    def _read(self,lines):
        try:
            while self._peer_current():
                r=lines.take(self.pair._approval.deadline)
                with self._lock:
                    t=self._tickets.get(r.get('revision'));q=self._frames.get(r.get('revision'))
                if (t is None or q is None or (r.get('taskId'),r.get('revision'),r.get('requestId'))!=(self.pair.task_id,t.revision,t.request_id)
                        or type(r.get('sessionId')) is not str or not _ID.fullmatch(r['sessionId'])):raise RuntimeError('Foreign control receipt')
                kind=r.get('kind');base={'kind','taskId','revision','requestId','sessionId'}
                if kind=='onset-ack' and t.revision==1 and set(r)==base and self._onset_sent:
                    self._onset_receipt.put_nowait(r);continue
                if not (kind=='session' and set(r)==base
                        or kind=='progress' and set(r)==base|{'stage'} and r['stage'] in ('sdk_received','model_step')
                        or kind=='answer' and set(r)==base|{'result'}):
                    raise RuntimeError('Unknown control receipt')
                # Receipts are bounded and routed by the exact original task
                # ticket even when its consumer has been locally vetoed.
                q.put_nowait(r)
        except Exception:
            pass
        finally:
            if not self.closed.is_set():self._close(True)
    def _connect(self,t,current):
        listener=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
        with self._lock:
            if self.closed.is_set() or self._listener is not None or self._peer is not None:listener.close();raise RuntimeError('Retired')
            self._listener=listener
        path=self.pair.root/'revision-control.sock'
        listener.bind(str(path));path.chmod(0o600);listener.listen(1);listener.settimeout(.2)
        if not self.pair.publish_task_offer(t):raise RuntimeError('Task offer unavailable')
        peer=None
        while self._current() and current() and time.monotonic()<t.deadline:
            try:peer,_=listener.accept();break
            except socket.timeout:continue
        if peer is None:raise RuntimeError('Exact official control peer unavailable')
        with self._lock:
            if self.closed.is_set():peer.close();raise RuntimeError('Retired')
            self._peer=peer
        listener.close();peer.settimeout(.2)
        if not self._peer_current():raise RuntimeError('Foreign official control peer')
        lines=_Lines(peer,self._peer_current);g=t.grant()
        expected={'kind':'revision-ready','batchId':self.pair.batch_id,'taskId':self.pair.task_id,'requestId':t.request_id,
            'proof':_mac(self.pair.secret,['kouwen-revision-control-ready-v1',self.pair.batch_id,t.pair.task_id,t.revision,t.request_id,g['nonce']])}
        r=lines.take(t.deadline)
        if (set(r)!=set(expected) or any(r[k]!=expected[k] for k in expected if k!='proof') or
                type(r['proof']) is not str or not hmac.compare_digest(r['proof'],expected['proof']) or not self._peer_current()):
            raise RuntimeError('Unconfirmed exact official control peer')
        self._reader=Thread(target=self._read,args=(lines,),name='xk-revision-control',daemon=True);self._reader.start()
    def submit(self,t,current,progress,bind_session):
        if type(t) is not RevisionVoiceTicket or t.pair is not self.pair or not self.pair.task_current(t) or current() is not True:return None
        q=Queue(4)
        with self._lock:
            if self.closed.is_set() or t.revision in self._tickets or t.revision==2 and not self._onset_sent:return None
            self._tickets[t.revision]=t;self._frames[t.revision]=q
        try:
            if t.revision==1:self._connect(t,current)
            elif not self.pair.publish_task_offer(t):raise RuntimeError('Second task offer unavailable')
            self._send({'kind':'first' if t.revision==1 else 'second','speech':t.receipt.request.offer(),
                        'final':t.receipt.final(),'task':t.offer()},current)
            progress('handoff')
            stage=0;sid=None
            while current() and self.pair.task_current(t) and self._peer_current() and time.monotonic()<t.deadline:
                try:r=q.get(timeout=.05)
                except Empty:continue
                kind=r['kind']
                if kind=='session' and stage==0 and bind_session(r['sessionId']):
                    sid=r['sessionId']
                    with self._lock:
                        if self._session_id is not None and self._session_id!=sid:raise RuntimeError('Foreign official session')
                        self._session_id=sid
                    stage=1;continue
                if r['sessionId']!=sid:raise RuntimeError('Foreign official session')
                if kind=='progress' and ((stage==1 and r['stage']=='sdk_received') or (stage==2 and r['stage']=='model_step')):
                    stage+=1;progress(r['stage']);continue
                if kind=='answer' and stage==3:return r['result']
                raise RuntimeError('Reordered official receipt')
            if self.unknown.is_set():raise RuntimeError('Official effect unconfirmed')
            if t.revision==1 and self.pair.onset_current(self.pair._owner,t):return None
            raise RuntimeError('Official effect unconfirmed')
        except Exception:
            self._close(True);raise
    def onset(self,offer):
        try:
            with self._lock:
                t=self._tickets.get(1)
                if self.closed.is_set() or self._onset_sent or t is None:return False
                self._onset_sent=True
            valid=lambda:self.pair.onset_current(self.pair._owner,t)
            if not valid() or not self.pair.publish_onset_offer(offer):raise RuntimeError('Unconfirmed onset')
            self._send({'kind':'onset','onset':offer},valid)
            end=min(self.pair._approval.deadline,time.monotonic()+5)
            while valid() and self._peer_current() and time.monotonic()<end:
                try:r=self._onset_receipt.get(timeout=.05)
                except Empty:continue
                if valid() and r['requestId']==t.request_id and self._session_id is not None and r['sessionId']==self._session_id:return True
                raise RuntimeError('Foreign onset acknowledgement')
        except Exception:pass
        self._close(True);return False
