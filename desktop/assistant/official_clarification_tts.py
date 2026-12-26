"""One opt-in original Root clarification audio output; no text/provider files.

Trusted accepted Root receipt, original private official peer, actual local
speaker-start acknowledgement and separate original microphone self-output gate
are mandatory. A fixed outcome is not a claim of the user hearing every word.
"""
from contextlib import closing
import hashlib,importlib,json,os,re,secrets,socket,stat,threading,time
from .official_desktop_link import _json,_mac,_pairs
from .official_root_model import OfficialRootModelLink,_identity,_remove

_KIND='root-clarification-tts'
_DOMAIN='kouwen-root-clarification-tts'
_STATUSES=('not_admitted','withdrawn','unknown','stream_ended')
WORK_SPEECH_TEXT={'dsh_received': 'DSH 已接收这项任务，正在处理。', 'dsh_result': 'DSH 已返回本次任务结果，请在工作台查看。', 'dsh_unconfirmed': '这次没有得到 DSH 的确定结果。', 'visual_no_input': '这次还没有完成电脑操作。', 'visual_review': '这次的电脑操作结果需要你核对。', 'visual_observed': '已经查看当前桌面，没有执行电脑操作。', 'visual_unknown': '还没确认这次电脑操作是否成功，不会重复操作。', 'web_result': '查到了公开资料，结果已经显示。', 'web_empty': '这次没能查到可核对的资料。'}
def valid_work_receipt(r,request_id,text):
    return (type(r) is dict and set(r)=={"rootRequestId","taskId","revision","status"}
        and type(r["rootRequestId"]) is str and re.fullmatch(r"[a-f0-9]{24,64}",r["rootRequestId"]) is not None
        and r["rootRequestId"]!=request_id and type(r["taskId"]) is str and re.fullmatch(r"[a-f0-9]{32}",r["taskId"]) is not None
        and type(r["revision"]) is int and 0<r["revision"]<2**53 and type(r["status"]) is str
        and WORK_SPEECH_TEXT.get(r["status"])==text)

def _result(status):return {'kind':'clarification-tts','status':status}
def _hash(data):return hashlib.sha256(data).hexdigest()
def _frame(secret,g,kind,fields=None,*proof_fields):
    return {'kind':_KIND+'-'+kind,'nonce':g['nonce'],'requestId':g['requestId'],'textHash':g['textHash'],
        **(fields or {}),'proof':_mac(secret,[_DOMAIN+'-'+kind+'-v1',g['nonce'],g['requestId'],g['textHash'],*([g['receipt']] if 'receipt' in g else []),*proof_fields])}
def _yes(test):
    try:return test() is True
    except Exception:return False


class _PcmWire:
    def __init__(self,peer,current):
        self.peer,self.current=peer,current;self.buffer=bytearray()
    def _read(self,deadline):
        if not self.current() or deadline is not None and time.monotonic()>=deadline:raise RuntimeError('clarification retired')
        try:chunk=self.peer.recv(8192)
        except socket.timeout:return
        if not chunk:raise RuntimeError('clarification connection closed')
        self.buffer.extend(chunk)
    def control(self,deadline=None):
        while b'\n' not in self.buffer:
            if len(self.buffer)>4096:raise ValueError('clarification control too large')
            self._read(deadline)
        k=self.buffer.index(10)
        if k>4096:raise ValueError('clarification control too large')
        raw=bytes(self.buffer[:k]);del self.buffer[:k+1]
        row=json.loads(raw,object_pairs_hook=_pairs)
        if type(row) is not dict or not self.current():raise ValueError('clarification control invalid')
        return row
    def pcm(self,size,deadline=None):
        if type(size) is not int or not 0<size<=8192 or size%2:raise ValueError('clarification PCM invalid')
        while len(self.buffer)<size:self._read(deadline)
        if not self.current():raise RuntimeError('clarification retired')
        data=bytes(self.buffer[:size]);del self.buffer[:size]
        return data


class _NativePcmOutput:
    """Actual optional PortAudio playback; instantiated only for accepted work.

    A short PCM write bounds ordinary local latency. The separate Stop watcher
    aborts the exact native stream even if playback/write/drain is blocked.
    Unknown native release is never evidence to re-enable microphone input.
    """
    def __init__(self):
        self._lock=threading.RLock();self._canceled=threading.Event();self._abort_done=threading.Event()
        self._stream=None;self._attempted=False;self._abort_started=False;self._abort_ok=False;self._known=None
        self._started=False;self._pending=bytearray();self._rate=0;self._current=None
        self.pcm_written=0;self._underflows=0;self._first_write=None;self._last_write=None
    def begin(self,rate,current):
        if not _yes(current) or self._canceled.is_set():return False
        try:sd=importlib.import_module('sounddevice')
        except Exception:return False # no driver call was attempted
        try:
            with self._lock:self._attempted=True
            stream=sd.RawOutputStream(samplerate=rate,channels=1,dtype='int16',blocksize=0,latency='high')
            with self._lock:self._stream=stream;self._rate=rate;self._current=current
            # Pre-open the physical sink before cloud synthesis admission;
            # starting it now would starve the driver while waiting for PCM.
            if self._canceled.is_set() or not _yes(current):self.abort();return False
            return True
        except Exception:
            self.abort();return False
    def _flush(self,data,current):
        with self._lock:
            stream=self._stream
            if stream is None or self._canceled.is_set() or not _yes(current):return False
            if not self._started:
                # Hold the local start/abort boundary until PortAudio either
                # starts or reports failure. No network work under this lock.
                self._started=True
                try:
                    stream.start()
                    if stream.active is not True:return False
                except Exception:return False
        if self._canceled.is_set() or not _yes(current):return False
        try:
            if self._first_write is None:self._first_write=time.monotonic()
            underflow=stream.write(data)
            self._last_write=time.monotonic()
            self.pcm_written+=len(data)
            if underflow is True:self._underflows+=1
            return not self._canceled.is_set() and _yes(current)
        except Exception:return False
    def write(self,data,current):
        with self._lock:
            if self._stream is None or self._canceled.is_set() or not _yes(current):return False
            if not self._started:
                self._pending.extend(data)
                # ~240ms of real PCM before playback, plus at most one
                # authenticated block. Short utterances flush at confirmed EOF.
                if len(self._pending)<max(2,int(self._rate*.24)*2):return True
                data=bytes(self._pending);self._pending.clear()
        return self._flush(data,current)
    def metrics(self):
        # Only numeric playback telemetry, never bytes, text or device IDs.
        return {'pcmBytes':self.pcm_written,'underflows':self._underflows,
                'expectedMs':int(1000*self.pcm_written/(2*self._rate)) if self._rate else 0,
                'writeMs':int(1000*(self._last_write-self._first_write)) if self._first_write is not None and self._last_write is not None else 0}
    def abort(self):
        self._canceled.set()
        with self._lock:
            stream=self._stream
            if stream is None or self._abort_started:return
            self._abort_started=True;started=self._started;self._pending.clear()
        try:
            if started:stream.abort()
            self._abort_ok=True
        except Exception:self._abort_ok=False
        finally:self._abort_done.set()
    def release(self,drain):
        # Called once by the native output worker, not by the renderer or
        # provider. Watcher may abort the driver concurrently to interrupt it.
        with self._lock:
            if self._known is not None:return self._known
            stream,attempted=self._stream,self._attempted
        if stream is None:
            self._known=not attempted;return self._known
        drained=False
        if drain is True and not self._canceled.is_set():
            try:
                with self._lock:pending=bytes(self._pending);self._pending.clear();current=self._current
                if pending and not self._flush(pending,current):raise RuntimeError('PCM flush failed')
                if self._started:stream.stop()
                drained=not self._canceled.is_set()
            except Exception:pass
        if not drained:self.abort()
        if self._abort_started and not self._abort_done.wait(2):
            # Never race close against an unconfirmed native abort.
            self._known=False;return False
        try:stream.close();closed=True
        except Exception:closed=False
        with self._lock:
            self._stream=None;self._known=closed and (drained or self._abort_ok)
            return self._known


class OfficialClarificationTtsLink:
    def __init__(self,root_model,*,output_factory=_NativePcmOutput):
        if type(root_model) is not OfficialRootModelLink or not callable(output_factory):
            raise ValueError('exact original official Root audio pairing required')
        self.model=root_model;self.ordinary=root_model.ordinary;self.root=self.ordinary.root
        self._root_id=_identity(self.root);self._secret=self.ordinary.secret
        self._factory=output_factory;self._lock=threading.Lock();self._closed=threading.Event();self._active_stop=None
        self._spent=set();self.last_pcm_metrics=None
    def _owned(self):
        try:return not self._closed.is_set() and self.model.available() is True and self._root_id==_identity(self.root)
        except Exception:return False
    def available(self):
        if not self._owned():return False
        try:
            fd=os.open(self.root/(_KIND+'-ready.json'),os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
            with closing(os.fdopen(fd,'rb')) as f:
                st=os.fstat(f.fileno())
                if not stat.S_ISREG(st.st_mode) or st.st_uid!=os.getuid() or st.st_nlink!=1 or stat.S_IMODE(st.st_mode)!=0o600 or not 0<st.st_size<512:return False
                raw=f.read(513);row=json.loads(raw,object_pairs_hook=_pairs)
            return row=={'kind':_KIND+'-ready','configured':True,'proof':_mac(self._secret,[_DOMAIN+'-ready-v1',self.root.name,True])}
        except (OSError,ValueError,TypeError):return False
    def close(self):
        self._closed.set()
        if self._active_stop is not None:self._active_stop.set()
    def run(self,requestId,text,current,stop,output_guard,*,progress=None,diagnostic=None,receipt=None):
        # Optional local fixed-stage telemetry; no text, IDs, voice, provider
        # metadata, audio bytes or errors enter this callback. It grants no
        # authority and is never used as proof that the listener heard audio.
        def report(stage):
            if callable(diagnostic):
                try:diagnostic(stage)
                except Exception:pass
        if (type(requestId) is not str or not re.fullmatch(r'[a-f0-9]{24,64}',requestId) or type(text) is not str
                or not text.strip() or receipt is not None and not valid_work_receipt(receipt,requestId,text) or not callable(current) or progress is not None and not callable(progress)
                or diagnostic is not None and not callable(diagnostic) or not isinstance(stop,threading.Event)
                or not all(callable(getattr(output_guard,k,None)) for k in ('begin_self_output','self_output_current','end_self_output'))
                or stop.is_set() or not _yes(current) or not self.available() or not self._lock.acquire(blocking=False)):
            report('not_admitted');return _result('not_admitted')
        token=None;listener=peer=sink=None;socket_identity=grant_identity=None;self.last_pcm_metrics=None
        path=self.root/(_KIND+'.sock');grant=self.root/(_KIND+'-grant.json')
        status='not_admitted';done=threading.Event();retire=threading.Event();self._active_stop=retire;watch=None
        known_drained=True
        def live():
            return (not retire.is_set() and not stop.is_set() and self._owned() and _yes(current)
                and (token is None or _yes(lambda:output_guard.self_output_current(token))))
        def watchdog():
            while not done.wait(.025):
                if live():continue
                retire.set()
                try:
                    if peer is not None:peer.shutdown(socket.SHUT_RDWR)
                except OSError:pass
                if sink is not None:sink.abort()
                return
        try:
            if requestId in self._spent:return _result('not_admitted')
            # Keep the normal microphone path live while authenticating the
            # peer and preparing the selected original provider. No output or
            # synthesis can begin before the later signed begin acknowledgement.
            if not live():return _result('not_admitted')
            self._spent.add(requestId);report('local_admitted')
            watch=threading.Thread(target=watchdog,daemon=True);watch.start()
            g={'kind':_KIND,'nonce':secrets.token_hex(32),'requestId':requestId,'textHash':_hash(text.encode('utf-8'))}
            if receipt is not None:g['receipt']=dict(receipt)
            fields=list(g.values());g['mac']=_mac(self._secret,[_DOMAIN+('-work-grant-v1' if receipt is not None else '-grant-v1'),*fields])
            listener=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM);listener.bind(str(path));socket_identity=_identity(path)
            path.chmod(0o600);listener.listen(1);listener.settimeout(.15)
            fd=os.open(grant,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
            with closing(os.fdopen(fd,'wb')) as f:
                st=os.fstat(f.fileno());grant_identity=st.st_dev,st.st_ino;f.write(_json(g))
            until=time.monotonic()+15 # local peer handshake only; no utterance/time quota
            while live() and time.monotonic()<until:
                try:peer,_=listener.accept();break
                except socket.timeout:pass
            if peer is None or not live() or not self.ordinary._same_peer(peer):raise RuntimeError('clarification peer unavailable')
            peer.settimeout(.15)
            wire=_PcmWire(peer,lambda:live() and self.ordinary._same_peer(peer))
            def send(kind,fields=None,*args):
                if not wire.current():raise RuntimeError('clarification retired')
                peer.sendall(_json(_frame(self._secret,g,kind,fields,*args))+b'\n')
            if wire.control(until)!=_frame(self._secret,g,'local-ready'):raise ValueError('clarification peer unverified')
            report('peer_verified');send('start');report('preparing')
            seq=0;total=0;begun=False;ended=False;reported_pcm=False
            def actual_pcm_progress():
                nonlocal reported_pcm
                if reported_pcm or sink is None:return
                if getattr(sink,'pcm_written',total)<=0:return
                reported_pcm=True;report('pcm_submitted')
                if progress is not None:
                    try:progress('pcm_submitted')
                    except Exception:pass
            status='unknown'
            while live():
                row=wire.control()
                kind=row.get('kind')
                if not begun and kind==_KIND+'-begin':
                    rate=row.get('sampleRate');voice=row.get('voice')
                    if (type(rate) is not int or rate<=0 or voice not in ('tide','stella') or
                      row!=_frame(self._secret,g,'begin',{'sampleRate':rate,'channels':1,'encoding':'pcm-s16le','voice':voice},rate,1,'pcm-s16le',voice)):
                        raise ValueError('clarification audio format unverified')
                    if not live():raise RuntimeError('clarification retired')
                    report('sink_starting');token=output_guard.begin_self_output()
                    if token is None:
                        status='not_admitted' if live() else 'withdrawn';break
                    if not live():raise RuntimeError('clarification retired')
                    sink=self._factory();known_drained=False
                    if not live() or sink.begin(rate,live) is not True or not live():raise RuntimeError('clarification output unavailable')
                    begun=True;report('sink_started');send('begin-ack',None,rate,voice);continue
                if begun and not ended and kind==_KIND+'-pcm':
                    n,size,digest=row.get('seq'),row.get('bytes'),row.get('hash')
                    if (type(n) is not int or n!=seq+1 or type(size) is not int or not 0<size<=8192 or size%2 or
                      type(digest) is not str or not re.fullmatch(r'[0-9a-f]{64}',digest) or row!=_frame(self._secret,g,'pcm',{'seq':n,'bytes':size,'hash':digest},n,size,digest)):
                        raise ValueError('clarification PCM header unverified')
                    data=wire.pcm(size)
                    if _hash(data)!=digest or not live() or sink.write(data,live) is not True or not live():
                        raise RuntimeError('clarification stream interrupted')
                    seq=n;total+=size
                    actual_pcm_progress()
                    send('pcm-ack',{'seq':seq},seq,digest);continue
                if begun and not ended and kind==_KIND+'-end' and total and row==_frame(self._secret,g,'end',{'seq':seq},seq):
                    known_drained=sink.release(True) is True
                    if known_drained:actual_pcm_progress()
                    if not known_drained or not live():raise RuntimeError('clarification output release unverified')
                    ended=True;report('speaker_drained');send('end-ack',{'seq':seq},seq);continue
                if kind==_KIND+'-result':
                    received=row.get('status')
                    if received not in _STATUSES or row!=_frame(self._secret,g,'result',{'status':received},received):
                        raise ValueError('clarification result unverified')
                    status=received if received!='stream_ended' or ended and known_drained else 'unknown';break
                raise ValueError('clarification control unverified')
            else:status='withdrawn'
        except Exception:
            status='withdrawn' if not live() else 'unknown'
        finally:
            done.set()
            if sink is not None and not known_drained:
                # Abort exact output, then only actual positively closed
                # driver state can release the self-audio suppression gate.
                try:sink.abort();known_drained=sink.release(False) is True
                except Exception:known_drained=False
            if sink is not None and not known_drained:report('output_release_unknown')
            if sink is not None and callable(getattr(sink,'metrics',None)):
                try:self.last_pcm_metrics=sink.metrics()
                except Exception:pass
            if peer is not None:
                try:peer.shutdown(socket.SHUT_RDWR)
                except OSError:pass
                peer.close()
            if listener is not None:listener.close()
            try:
                if _identity(self.root)==self._root_id:_remove(grant,grant_identity);_remove(path,socket_identity)
            except OSError:pass
            if watch is not None:watch.join(.3)
            if token is not None:
                # Controller may transiently defer the actual source boundary.
                # Retry only the exact already-confirmed local release metadata.
                try:
                    released=output_guard.end_self_output(token,known_drained)
                    until=time.monotonic()+.02
                    while known_drained and released is not True and time.monotonic()<until:
                        time.sleep(.004);released=output_guard.end_self_output(token,True)
                    if released is not True and status=='stream_ended':status='unknown'
                except Exception:
                    if status=='stream_ended':status='unknown'
            self._active_stop=None;self._lock.release();report(status)
        return _result(status)
