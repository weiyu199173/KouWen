"""Current Root speech settings select exactly one backend; never fallback."""
import hmac,json,os,stat,threading,time
from contextlib import closing
from .official_desktop_link import _mac,_pairs
from .official_root_model import OfficialRootModelLink,_identity
from .official_clarification_tts import OfficialClarificationTtsLink,_result,_yes
from .system_speech_tts import SystemSpeechDispatcher,SystemSpeechPreferences


class RootSpeechOutputLink:
    def __init__(self,root_model,*,system_factory=SystemSpeechDispatcher,cloud_factory=OfficialClarificationTtsLink):
        if type(root_model) is not OfficialRootModelLink:
            raise ValueError('exact original Root pairing required')
        self.model=root_model;self.ordinary=root_model.ordinary
        self.root=self.ordinary.root;self._identity=_identity(self.root)
        self._system=system_factory();self._cloud=cloud_factory(root_model)
        self._closed=threading.Event();self._lock=threading.Lock();self._spent=set()
        self.last_pcm_metrics=None

    def preferences(self):
        try:
            if self._closed.is_set() or self.model.available() is not True or _identity(self.root)!=self._identity:return None
            path=self.root/'root-speech-preferences.json'
            fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
            with closing(os.fdopen(fd,'rb')) as f:
                s=os.fstat(f.fileno())
                if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid() or s.st_nlink!=1 or stat.S_IMODE(s.st_mode)!=0o600 or not 0<s.st_size<1024:return None
                raw=f.read(1024)
            if len(raw)!=s.st_size:return None
            r=json.loads(raw,object_pairs_hook=_pairs)
            if type(r) is not dict or set(r)!={'kind','revision','mode','voice','systemVoice','rate','issuedMs','proof'} or r['kind']!='root-speech-preferences':return None
            p=SystemSpeechPreferences(r['revision'],r['mode'],r['voice'],r['systemVoice'],r['rate'])
            now=int(time.time()*1000)
            if not p.valid() or type(r['issuedMs']) is not int or not -500<=now-r['issuedMs']<=5000 or type(r['proof']) is not str:return None
            proof=_mac(self.ordinary.secret,['kouwen-root-speech-preferences-v1',self.root.name,p.revision,p.mode,p.voice,p.system_voice,p.rate,r['issuedMs']])
            if not hmac.compare_digest(r['proof'],proof) or _identity(path)!=(s.st_dev,s.st_ino) or _identity(self.root)!=self._identity:return None
            return p
        except (OSError,ValueError,TypeError,RuntimeError):return None

    def _available(self,p):
        return p is not None and (p.mode=='system' and self._system.available() is True or p.mode=='cloud' and self._cloud.available() is True)

    def available(self):
        return self._available(self.preferences())

    def close(self):
        self._closed.set();self._system.close();self._cloud.close()

    def run(self,requestId,text,current,stop,output_guard,*,progress=None,diagnostic=None,receipt=None):
        def denied():
            if callable(diagnostic):
                try:diagnostic('not_admitted')
                except Exception:pass
            return _result('not_admitted')
        if type(requestId) is not str or not self._lock.acquire(blocking=False):return denied()
        try:
            p=self.preferences();self.last_pcm_metrics=None
            if not self._available(p) or requestId in self._spent or not _yes(current):return denied()
            def live():return _yes(current) and self.preferences()==p
            if not live():return denied()
            self._spent.add(requestId)
            args=(requestId,text,live,stop,output_guard)
            kwargs=dict(progress=progress,diagnostic=diagnostic,receipt=receipt)
            if p.mode=='system':return self._system.run(*args,preferences=p,**kwargs)
            if p.mode=='cloud':
                result=self._cloud.run(*args,**kwargs)
                self.last_pcm_metrics=self._cloud.last_pcm_metrics
                return result
            return denied()
        finally:self._lock.release()
