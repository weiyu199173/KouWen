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
def _result(status):return {'kind':'clarification-tts','status':status}
def _hash(data):return hashlib.sha256(data).hexdigest()
def _frame(secret,g,kind,fields=None,*proof_fields):
    return {'kind':_KIND+'-'+kind,'nonce':g['nonce'],'requestId':g['requestId'],'textHash':g['textHash'],
        **(fields or {}),'proof':_mac(secret,[_DOMAIN+'-'+kind+'-v1',g['nonce'],g['requestId'],g['textHash'],*proof_fields])}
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
    def begin(self,rate,current):
        if not _yes(current) or self._canceled.is_set():return False
        try:sd=importlib.import_module('sounddevice')
        except Exception:return False # no driver call was attempted
        try:
            with self._lock:self._attempted=True
            stream=sd.RawOutputStream(samplerate=rate,channels=1,dtype='int16',blocksize=0,latency='low')
            with self._lock:self._stream=stream
            if self._canceled.is_set() or not _yes(current):self.abort();return False
            stream.start()
            if not _yes(current) or self._canceled.is_set():self.abort();return False
            return stream.active is True
        except Exception:
            self.abort();return False
    def write(self,data,current):
        with self._lock:stream=self._stream
        if stream is None or self._canceled.is_set() or not _yes(current):return False
        try:
            # PortAudio's return value indicates an underflow; it is not a
            # claim about the listener hearing the audio. Never repeat bytes.
            stream.write(data)
            return not self._canceled.is_set() and _yes(current)
        except Exception:return False
    def abort(self):
        self._canceled.set()
        with self._lock:
            stream=self._stream
            if stream is None or self._abort_started:return
            self._abort_started=True
        try:stream.abort();self._abort_ok=True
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
            try:stream.stop();drained=not self._canceled.is_set()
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
        self._spent=set()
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
    def run(self,requestId,text,current,stop,output_guard,*,progress=None):
        if (type(requestId) is not str or not re.fullmatch(r'[a-f0-9]{24,64}',requestId) or type(text) is not str
                or not text.strip() or not callable(current) or progress is not None and not callable(progress) or not isinstance(stop,threading.Event)
                or not all(callable(getattr(output_guard,k,None)) for k in ('begin_self_output','self_output_current','end_self_output'))
                or stop.is_set() or not _yes(current) or not self.available() or not self._lock.acquire(blocking=False)):
            return _result('not_admitted')
        token=None;listener=peer=sink=None;socket_identity=grant_identity=None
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
            self._spent.add(requestId)
            watch=threading.Thread(target=watchdog,daemon=True);watch.start()
            g={'kind':_KIND,'nonce':secrets.token_hex(32),'requestId':requestId,'textHash':_hash(text.encode('utf-8'))}
            fields=list(g.values());g['mac']=_mac(self._secret,[_DOMAIN+'-grant-v1',*fields])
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
            send('start')
            seq=0;total=0;begun=False;ended=False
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
                    token=output_guard.begin_self_output()
                    if token is None:
                        status='not_admitted' if live() else 'withdrawn';break
                    if not live():raise RuntimeError('clarification retired')
                    sink=self._factory();known_drained=False
                    if not live() or sink.begin(rate,live) is not True or not live():raise RuntimeError('clarification output unavailable')
                    begun=True;send('begin-ack',None,rate,voice);continue
                if begun and not ended and kind==_KIND+'-pcm':
                    n,size,digest=row.get('seq'),row.get('bytes'),row.get('hash')
                    if (type(n) is not int or n!=seq+1 or type(size) is not int or not 0<size<=8192 or size%2 or
                      type(digest) is not str or not re.fullmatch(r'[0-9a-f]{64}',digest) or row!=_frame(self._secret,g,'pcm',{'seq':n,'bytes':size,'hash':digest},n,size,digest)):
                        raise ValueError('clarification PCM header unverified')
                    data=wire.pcm(size)
                    if _hash(data)!=digest or not live() or sink.write(data,live) is not True or not live():
                        raise RuntimeError('clarification stream interrupted')
                    seq=n;total+=size
                    if seq==1 and progress is not None:
                        # The actual output driver positively accepted PCM;
                        # this is not evidence that the listener heard it.
                        try:progress('pcm_submitted')
                        except Exception:pass
                    send('pcm-ack',{'seq':seq},seq,digest);continue
                if begun and not ended and kind==_KIND+'-end' and total and row==_frame(self._secret,g,'end',{'seq':seq},seq):
                    known_drained=sink.release(True) is True
                    if not known_drained or not live():raise RuntimeError('clarification output release unverified')
                    ended=True;send('end-ack',{'seq':seq},seq);continue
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
            self._active_stop=None;self._lock.release()
        return _result(status)
