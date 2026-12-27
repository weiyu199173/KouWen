"""Original Root's local Linux speech output via the system Speech Dispatcher.

One dedicated local SSIP Unix connection/message, local eSpeak NG only. The
public SSIP protocol avoids the installed Python client's documented early
callback-registration race and indefinite synchronous reply wait. No provider,
key, network socket, subprocess, global cancellation or automatic fallback.
The caller must already have the original accepted Root speech fact and its
real microphone self-output guard. No claim that a human heard the audio.
"""
from dataclasses import dataclass
import os,re,socket,stat,struct,threading,time,unicodedata
from pathlib import Path

from .official_clarification_tts import _result,_yes,valid_work_receipt


class _Retired(RuntimeError):pass
class _WireError(RuntimeError):pass
class _SSIPRejected(_WireError):
    def __init__(self,message,code=None):
        super().__init__(message);self.code=code


# Local filesystem socket only; never use SPEECHD_ADDRESS/HOST/PORT/SOCKET,
# a remote synthesizer, the system-wide socket, or start a daemon ourselves.
def _socket_path(runtime=None):
    try:
        root=Path(runtime if runtime is not None else os.environ.get('XDG_RUNTIME_DIR',''))
        if not root.is_absolute() or root.resolve(strict=True)!=root:return None
        def owned_dir(p,private=False):
            st=p.lstat()
            return (stat.S_ISDIR(st.st_mode) and st.st_uid==os.getuid() and
                    not st.st_mode&(0o077 if private else 0o022))
        d=root/'speech-dispatcher';p=d/'speechd.sock'
        if not owned_dir(root,True) or not owned_dir(d) or p.resolve(strict=True)!=p:return None
        st=p.lstat()
        if not stat.S_ISSOCK(st.st_mode) or st.st_uid!=os.getuid():return None
        return p
    except (OSError,ValueError,TypeError):return None


def _connect(path):
    if path is None or _socket_path(path.parent.parent)!=path:raise _WireError('local speech endpoint unavailable')
    before=path.lstat();s=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
    try:
        s.settimeout(.2);s.connect(str(path))
        pid,uid,_=struct.unpack('3i',s.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,struct.calcsize('3i')))
        after=path.lstat()
        if pid<=0 or uid!=os.getuid() or (before.st_dev,before.st_ino)!=(after.st_dev,after.st_ino) or _socket_path(path.parent.parent)!=path:
            raise _WireError('local speech peer unavailable')
        return s
    except Exception:
        s.close();raise


@dataclass(frozen=True,slots=True)
class SystemSpeechPreferences:
    revision:int
    mode:str
    voice:str
    system_voice:str
    rate:int

    def valid(self):
        return (type(self.revision) is int and 0<=self.revision<2**53 and self.mode in ('system','cloud','off') and
            self.voice in ('tide','stella') and self.system_voice in ('default','male1','female1') and
            type(self.rate) is int and -100<=self.rate<=100)


class _SSIP:
    """Small official SSIP framing only; do not implement a TTS engine.

    Each response/event is complete and validated. No notification callback
    can race an after-SPEAK registration (the old Python API registers late).
    """
    _MAX_REPLY=65536
    def __init__(self,peer):self.peer=peer;self.buf=bytearray();self.events=[];self.partial_code=None;self.partial_rows=[];self.partial_size=0
    def send(self,data):
        if type(data) is not bytes or len(data)>65536:raise _WireError('speech frame invalid')
        self.peer.sendall(data)
    def _line(self,deadline,current):
        while b'\r\n' not in self.buf:
            if not _yes(current):raise _Retired('speech retired')
            if time.monotonic()>=deadline:raise TimeoutError('speech deadline')
            if len(self.buf)>self._MAX_REPLY:raise _WireError('speech response too large')
            try:data=self.peer.recv(4096)
            except socket.timeout:continue
            if not data:raise _WireError('speech connection lost')
            self.buf.extend(data)
        n=self.buf.index(b'\r\n')
        if n>self._MAX_REPLY:raise _WireError('speech response too large')
        raw=bytes(self.buf[:n]);del self.buf[:n+2];return raw
    def frame(self,deadline,current):
        while True:
            r=self._line(deadline,current);self.partial_size+=len(r)
            if self.partial_size>self._MAX_REPLY or len(r)<4 or not r[:3].isdigit() or r[3:4] not in (b'-',b' '):raise _WireError('speech reply malformed')
            c=int(r[:3]);value=r[4:].decode('utf-8','strict')
            if self.partial_code is not None and self.partial_code!=c:raise _WireError('speech reply mixed')
            self.partial_code=c
            if r[3:4]==b' ':
                row=(c,tuple(self.partial_rows),value);self.partial_code=None;self.partial_rows=[];self.partial_size=0
                return row
            self.partial_rows.append(value)
    def queue_event(self,row):
        if len(self.events)>=16:raise _WireError('unexpected speech events')
        self.events.append(row)
    def reply(self,deadline,current):
        while True:
            row=self.frame(deadline,current)
            if row[0]//100==7:self.queue_event(row)
            else:return row
    def command(self,command,current,*,seconds=2):
        if not _yes(current):raise _Retired('speech retired')
        if type(command) is not str or not command.isascii() or '\r' in command or '\n' in command:raise _WireError('invalid trusted command')
        self.send(command.encode('ascii')+b'\r\n')
        row=self.reply(time.monotonic()+seconds,current)
        if row[0]//100!=2:raise _SSIPRejected('system speech refused setup',row[0])
        return row
    def event(self,deadline,current):
        if self.events:return self.events.pop(0)
        return self.frame(deadline,current)


def _positive_id(s):
    return int(s) if type(s) is str and re.fullmatch(r'(?:0|[1-9][0-9]{0,17})',s) else None


def _language(text,command):
    # SSIP LIST SYNTHESIS_VOICES accepts a language filter. Full eSpeak NG
    # variant catalogs can exceed the bounded reply parser (and are wasteful
    # per short utterance). Query only the language we actually need.
    han=any('\u2e80'<=c<='\u9fff' or '\uf900'<=c<='\ufaff' for c in text)
    if han:tags=('cmn','zh-cn','zh','zh-hans','yue')
    elif any('LATIN' in unicodedata.name(c,'') for c in text):tags=('en','en-us','en-gb')
    else:return None
    def selected(voices):
        available=[]
        for row in voices:
            parts=row.split('\t')
            if len(parts)>=2 and re.fullmatch(r'[A-Za-z]{2,3}(?:[-_][A-Za-z0-9]{1,8})*',parts[1]):
                available.append((parts[1].lower().replace('_','-'),parts[1]))
        # An actual exact preferred language beats the first arbitrary dialect
        # in a long catalog, e.g. English US before en-029.
        for want in tags:
            for value,actual in available:
                if value==want:return actual
        for want in tags:
            for value,actual in available:
                if value.startswith(want+'-'):return actual
        return None
    legacy=False
    for tag in tags:
        try:language=selected(command('LIST SYNTHESIS_VOICES '+tag)[1])
        except _SSIPRejected as exc:
            # SSIP 3xx includes CANT LIST VOICES: try the next language alias.
            # An older parser which rejects the optional filter may only
            # implement the unfiltered form. Try it once, still bounded.
            group=exc.code//100 if exc.code is not None else None
            if group==5:legacy=True;break
            if group==4:legacy=True;continue
            if group==3:continue
            raise
        if language is not None:return language
    if legacy:
        language=selected(command('LIST SYNTHESIS_VOICES')[1])
        if language is not None:return language
    raise _SSIPRejected('requested system language unavailable')


def _safe_text(text):
    if type(text) is not str or not text.strip() or any(unicodedata.category(c) in ('Cc','Cf','Cs') and c not in '\n\t' for c in text):return False
    # Preserve the original short-speech privacy admission; never speak a
    # raw credential/link/path or silently truncate a committed answer.
    if re.search(r'(密码|口令|密钥|令牌|验证码|私钥|凭据|身份证|银行卡|password|secret|bearer|api[ _-]?key|token|https?:|file:|@|\b(?:sk|pk|ghp|gho|xox[baprs])-|[A-Za-z0-9_-]{16,}|\d{8,}|/Users/|/home/|/tmp/|[A-Za-z]:[\\/])',text,re.I):return False
    try:return len(text.encode('utf-8'))<=60000
    except UnicodeError:return False


class SystemSpeechDispatcher:
    def __init__(self,*,endpoint=_socket_path,connect=_connect):
        # Trusted construction/fixture injection only, never a renderer or
        # request option. Production uses the fixed local Unix endpoint.
        self._endpoint=endpoint;self._connect=connect;self._lock=threading.Lock()
        self._closed=threading.Event();self._spent=set()

    def available(self):
        try:return not self._closed.is_set() and self._endpoint() is not None
        except Exception:return False

    def close(self):self._closed.set()

    def run(self,requestId,text,current,stop,output_guard,*,preferences,progress=None,diagnostic=None,receipt=None):
        def report(stage):
            if callable(diagnostic):
                try:diagnostic(stage)
                except Exception:pass
        if (type(requestId) is not str or re.fullmatch(r'[a-f0-9]{24,64}',requestId) is None or not _safe_text(text)
                or receipt is not None and not valid_work_receipt(receipt,requestId,text)
                or type(preferences) is not SystemSpeechPreferences or not preferences.valid() or preferences.mode!='system'
                or not callable(current) or not isinstance(stop,threading.Event)
                or progress is not None and not callable(progress) or diagnostic is not None and not callable(diagnostic)
                or not all(callable(getattr(output_guard,name,None)) for name in ('begin_self_output','self_output_current','end_self_output'))
                or stop.is_set() or not _yes(current) or not self.available() or not self._lock.acquire(blocking=False)):
            report('not_admitted');return _result('not_admitted')
        peer=None;token=None;possible=False;complete_send=False;known=True;status='not_admitted';wire=None
        client_id=message_id=None;started=False;terminal=None
        def live():return (not self._closed.is_set() and not stop.is_set() and _yes(current) and
                (token is None or _yes(lambda:output_guard.self_output_current(token))))
        # Strict message/client pair, events for other clients cannot establish
        # begin or terminal. Exactly one own utterance per dedicated connection.
        def consume(row):
            nonlocal started,terminal,known
            code,rows,_=row
            if code not in (701,702,703,704,705) or len(rows)!=2:return
            if (_positive_id(rows[0])!=message_id or _positive_id(rows[1])!=client_id):return
            if code==701 and not started and terminal is None:
                started=True;report('system_started')
                if live() and progress is not None:
                    try:progress('system_started')
                    except Exception:pass
            elif code in (702,703) and terminal is None:
                terminal=code;known=True;report('speaker_drained')
        def cancel_own():
            nonlocal message_id
            # Only after the complete text delimiter was positively written;
            # otherwise a command could be interpreted as speech payload.
            if not possible or not complete_send or known or wire is None:return
            try:
                wire.send(b'CANCEL SELF\r\n')
                until=time.monotonic()+2;early=[]
                # A delayed actual queuing ACK may precede CANCEL's ACK. Only
                # this same connection's positive 225 assigns the original
                # exact ID; a cancellation ACK alone never proves drain.
                while time.monotonic()<until and terminal is None:
                    row=wire.event(until,lambda:True)
                    if row[0]==225 and message_id is None:
                        if len(row[1])!=1 or (message_id:=_positive_id(row[1][0])) is None:break
                        for ev in early:consume(ev)
                        early.clear()
                    elif message_id is None and row[0]//100==7:
                        if len(early)>=16:break
                        early.append(row)
                    else:consume(row)
            except Exception:pass
        try:
            if requestId in self._spent or not live():return _result('not_admitted')
            self._spent.add(requestId);report('local_admitted')
            path=self._endpoint()
            if path is None:return _result('not_admitted')
            peer=self._connect(path);wire=_SSIP(peer);report('peer_verified');report('preparing')
            cmd=lambda c:wire.command(c,live)
            cmd('SET SELF CLIENT_NAME unknown:kouwen:short-reply')
            client=cmd('HISTORY GET CLIENT_ID');client_id=_positive_id(client[1][0]) if len(client[1])==1 else None
            if client_id is None:raise _WireError('system speech client invalid')
            if 'espeak-ng' not in cmd('LIST OUTPUT_MODULES')[1]:raise _SSIPRejected('local eSpeak NG unavailable')
            cmd('SET SELF OUTPUT_MODULE espeak-ng')
            if cmd('GET OUTPUT_MODULE')[1]!=('espeak-ng',):raise _SSIPRejected('local output not confirmed')
            cmd('SET SELF PRIORITY text');cmd('SET SELF SSML_MODE off')
            cmd('SET SELF RATE '+str(preferences.rate))
            language=_language(text,cmd)
            if language is not None:cmd('SET SELF LANGUAGE '+language)
            if preferences.system_voice!='default':cmd('SET SELF VOICE_TYPE '+preferences.system_voice)
            for event in ('BEGIN','END','CANCEL'):cmd('SET SELF NOTIFICATION '+event+' on')
            if not live():raise _Retired('speech retired')
            report('sink_starting');token=output_guard.begin_self_output()
            if token is None:return _result('not_admitted')
            if not live():raise _Retired('speech retired')
            # Send no content until the original output guard positively bars
            # the microphone. Plain text, strict dot-line escape; never SSML.
            if cmd('SPEAK')[0]!=230:raise _WireError('system speech admission malformed')
            if not live():raise _Retired('speech retired')
            escaped='\r\n'.join('.'+line if line.startswith('.') else line for line in text.split('\n'))
            possible=True;known=False;wire.send(escaped.encode('utf-8')+b'\r\n.\r\n');complete_send=True
            # A bounded transport ACK wait stays distinct from speech length.
            # If Stop arrived during this tiny handshake, cancel immediately
            # after obtaining the exact message identity.
            ack=wire.reply(time.monotonic()+2,lambda:True)
            if ack[0]!=225 or len(ack[1])!=1 or (message_id:=_positive_id(ack[1][0])) is None:raise _WireError('system speech acknowledgement unverified')
            # No automatic repeat. If the service never starts, cancel only
            # this queued utterance. Active narration has a generous watchdog
            # proportional to the *accepted* literal, not a model budget.
            queued_until=time.monotonic()+5
            speaking_until=None
            while terminal is None and live():
                deadline=speaking_until if started else queued_until
                if started and speaking_until is None:
                    speaking_until=time.monotonic()+max(20,len(text)*2+10);deadline=speaking_until
                consume(wire.event(deadline,live))
            if terminal==702 and started and live():status='stream_ended'
            elif terminal==703 or not live():status='withdrawn'
            else:status='unknown'
        except _Retired:status='withdrawn'
        except Exception:status='unknown' if possible else ('withdrawn' if not live() else 'not_admitted')
        finally:
            if possible and not known:cancel_own()
            if peer is not None:
                try:peer.close()
                except Exception:pass
            if token is not None:
                if not known:report('output_release_unknown')
                try:
                    released=output_guard.end_self_output(token,known)
                    until=time.monotonic()+.02
                    while known and released is not True and time.monotonic()<until:
                        time.sleep(.004);released=output_guard.end_self_output(token,True)
                    if released is not True and status=='stream_ended':status='unknown'
                except Exception:
                    if status=='stream_ended':status='unknown'
            self._lock.release();report(status)
        return _result(status)
